"""«سيرفر المستشفى» — the hospital server page (simulation environment, Research Use Only).

A web console on top of the hospital PACS (Orthanc), the way a PACS administrator sees it:
  * worklist of the studies in the archive (from Orthanc's REST API), with thumbnails;
  * an auto-routing rule: every new angiography study, once complete (Orthanc "StableStudy"), is sent by Orthanc
    to the Rescue-on-Chip platform with a DICOM C-STORE (destination "rescue" = RESCUE_NODE on the platform);
  * a manual "Send to Rescue-on-Chip" button per study (the same Orthanc C-STORE);
  * a simulated cath-lab C-arm that acquires a run and stores it in the archive.
Results appear in the platform's own dashboard (inbox "Received from hospital"), not on this page.

    python demo/hospital_sim/hospital_server.py      # http://127.0.0.1:8100
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response

HERE = Path(__file__).resolve().parent
ORTHANC = os.environ.get("ORTHANC_URL", "http://127.0.0.1:8043")
PLATFORM_API = os.environ.get("RESCUE_API", "http://127.0.0.1:8000")
PLATFORM_UI = os.environ.get("RESCUE_UI", "http://localhost:5173")
PORT = int(os.environ.get("HOSPITAL_PORT", "8100"))
DEST = "rescue"                                   # Orthanc DicomModalities entry for the platform

app = FastAPI(title="Hospital server (simulation)")
_lock = threading.Lock()
_state = {"auto_forward": True}
_routes: dict[str, dict] = {}                     # orthanc study id -> {status, at, mode, error}
_arrived: dict[str, float] = {}                   # orthanc study id -> first seen
_acq = {"study": None, "frame": 0, "frames": 0, "state": "idle", "t": 0.0}
_player: subprocess.Popen | None = None


def _get(path: str, timeout: float = 3.0):
    return json.loads(urllib.request.urlopen(ORTHANC + path, timeout=timeout).read())


def _post(path: str, body: dict, timeout: float = 120.0):
    req = urllib.request.Request(ORTHANC + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read() or b"{}")


def forward(study_id: str, mode: str) -> None:
    with _lock:
        if _routes.get(study_id, {}).get("status") == "sending":
            return
        _routes[study_id] = {"status": "sending", "at": time.time(), "mode": mode}
    try:
        _post(f"/modalities/{DEST}/store", {"Resources": [study_id], "Synchronous": True})
        with _lock:
            _routes[study_id].update(status="sent", done_at=time.time())
    except Exception as exc:  # noqa: BLE001 - shown in the worklist
        with _lock:
            _routes[study_id].update(status="failed", error=f"{type(exc).__name__}: {exc}")


def watch() -> None:
    """Auto-routing rule: forward each new study once Orthanc marks it stable (all its runs received)."""
    last = None
    while True:
        try:
            if last is None:
                last = _get("/changes?last")["Last"]
            ch = _get(f"/changes?since={last}&limit=100")
            for c in ch["Changes"]:
                if c["ChangeType"] == "NewStudy":
                    _arrived.setdefault(c["ID"], time.time())
                elif c["ChangeType"] == "StableStudy" and _state["auto_forward"] and c["ID"] not in _routes:
                    threading.Thread(target=forward, args=(c["ID"], "auto"), daemon=True).start()
            last = ch["Last"]
        except OSError:
            pass
        time.sleep(0.5)


def _up(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=1.5).read()
        return True
    except OSError:
        return False


@app.get("/")
def page():
    return FileResponse(HERE / "hospital.html", media_type="text/html; charset=utf-8")


@app.get("/api/state")
def state():
    receiver = None
    try:
        receiver = json.loads(urllib.request.urlopen(PLATFORM_API + "/api/hospital/inbox", timeout=1.5).read())["receiver"]
    except (OSError, ValueError, KeyError):
        pass
    return {"auto_forward": _state["auto_forward"], "pacs": _up(ORTHANC + "/system"), "platform_receiver": receiver,
            "platform_ui": PLATFORM_UI, "pacs_ui": ORTHANC + "/ui/app/", "acquisition": dict(_acq)}


@app.post("/api/auto/{flag}")
def set_auto(flag: str):
    _state["auto_forward"] = flag == "on"
    return {"auto_forward": _state["auto_forward"]}


@app.get("/api/studies")
def studies():
    try:
        rows = _get("/studies?expand")
    except OSError:
        return []
    out = []
    for s in rows:
        m, p = s.get("MainDicomTags", {}), s.get("PatientMainDicomTags", {})
        series = []
        for sid in s.get("Series", []):
            try:
                se = _get(f"/series/{sid}")
                series.append({"id": sid, "description": se["MainDicomTags"].get("SeriesDescription", ""),
                               "instance": (se.get("Instances") or [None])[0]})
            except OSError:
                pass
        out.append({"id": s["ID"], "patient": p.get("PatientName", ""), "patient_id": p.get("PatientID", ""),
                    "description": m.get("StudyDescription", ""), "institution": m.get("InstitutionName", ""),
                    "date": m.get("StudyDate", ""), "time": m.get("StudyTime", ""), "series": series,
                    "arrived": _arrived.get(s["ID"]), "route": _routes.get(s["ID"])})
    out.sort(key=lambda x: (x["arrived"] or 0, x["date"] + x["time"]), reverse=True)
    return out


@app.post("/api/forward/{study_id}")
def manual_forward(study_id: str):
    threading.Thread(target=forward, args=(study_id, "manual"), daemon=True).start()
    return {"sending": study_id}


@app.get("/api/thumb/{instance_id}")
def thumb(instance_id: str):
    try:
        frames = _get(f"/instances/{instance_id}/frames")
        k = len(frames) * 2 // 3 if frames else 0                 # a late frame: contrast is visible
        png = urllib.request.urlopen(f"{ORTHANC}/instances/{instance_id}/frames/{k}/preview", timeout=5).read()
    except OSError as exc:
        raise HTTPException(404, str(exc))
    return Response(png, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


@app.get("/api/cases")
def cases():
    p = HERE / "studies" / "index.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


@app.post("/api/acquire/{case}")
def acquire(case: str, speed: float = 1.0):
    global _player
    if _player and _player.poll() is None:
        raise HTTPException(409, "The C-arm is already acquiring")
    _acq.update(study=case, frame=0, frames=0, state="starting", t=time.time())
    _player = subprocess.Popen([sys.executable, str(HERE / "cathlab.py"), case, "--speed", str(speed),
                                "--notify", f"http://127.0.0.1:{PORT}"], cwd=str(HERE))
    return {"acquiring": case}


@app.post("/event")
async def cathlab_event(req: Request):
    e = await req.json()
    k = e.get("kind")
    if k == "acquisition_start":
        _acq.update(study=e.get("study"), frames=e.get("frames", 0), frame=0, state="acquiring", t=time.time())
    elif k == "frame":
        _acq.update(frame=e.get("index", 0) + 1)
    elif k == "acquisition_end":
        _acq.update(state="sending")
    elif k == "sent_to_pacs":
        _acq.update(state="stored", t=time.time())
    elif k == "send_failed":
        _acq.update(state="failed", error=e.get("reason"))
    return {"ok": True}


def main() -> None:
    threading.Thread(target=watch, daemon=True).start()
    print(f"Hospital server page: http://127.0.0.1:{PORT}")
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
