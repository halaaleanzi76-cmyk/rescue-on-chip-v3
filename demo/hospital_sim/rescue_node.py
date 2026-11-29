"""Rescue-on-Chip hospital node + live demo screen. Research Use Only, simulation environment.

  * DICOM receiver (C-STORE SCP, AE title RESCUE_NODE, port 11112). The hospital PACS (Orthanc) forwards every
    new run here automatically; nobody uploads a file.
  * Each received run is analysed by the UNCHANGED platform API (POST /api/v4/analyze, which also runs the frozen
    V6 one-sided grade), so the demo shows exactly what the platform does.
  * Watches the PACS (Orthanc REST /changes) so the screen can show when the run is stored in the archive.
  * Serves the live screen at http://127.0.0.1:8100 (cath-lab cine, PACS step, result for the physician).

    python demo/hospital_sim/rescue_node.py
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import numpy as np
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydicom import dcmread
from pydicom.filewriter import dcmwrite
from pydicom.uid import ExplicitVRLittleEndian, ImplicitVRLittleEndian
from pynetdicom import AE, evt
from pynetdicom.sop_class import XRayAngiographicImageStorage

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
API_URL = os.environ.get("RESCUE_API", "http://127.0.0.1:8000")
ORTHANC_URL = os.environ.get("ORTHANC_URL", "http://127.0.0.1:8043")
NODE_PORT = int(os.environ.get("NODE_PORT", "8100"))
SCP_PORT = int(os.environ.get("SCP_PORT", "11112"))
SCP_AET = "RESCUE_NODE"

app = FastAPI(title="Rescue-on-Chip hospital node (simulation)")
_lock = threading.Lock()
_events: list[dict] = []
_frames_cache: dict[str, list[bytes]] = {}
_player: subprocess.Popen | None = None


# ------------------------------------------------------------------ events
def emit(kind: str, **data) -> None:
    with _lock:
        _events.append({"seq": len(_events) + 1, "t": time.time(), "kind": kind, **data})


def studies() -> dict:
    p = HERE / "studies" / "index.json"
    return {s["id"]: s for s in json.loads(p.read_text(encoding="utf-8"))} if p.exists() else {}


# ------------------------------------------------------------------ Arabic text (same map the dashboard uses)
def _load_ar() -> dict:
    ts = (ROOT / "artifacts" / "rescue-lab" / "src" / "lib" / "v4-backend-ar.ts").read_text(encoding="utf-8")
    pat = r"(?:'((?:[^'\\]|\\.)+)'|\b([A-Za-z_]\w*))\s*:\s*'((?:[^'\\]|\\.)+)'"
    return {m.group(1) or m.group(2): m.group(3) for m in re.finditer(pat, ts)}


AR = _load_ar()


def ar(s: str | None) -> str | None:
    return None if s is None else AR.get(s, s)


V6_AR = {
    "poor_leaning": "النمط يميل إلى تروية ضعيفة (mTICI 0–2a)",
    "borderline": "النمط في المنطقة الوسطى بين التروية الجيدة والضعيفة",
    "uncertain": "النمط في المنطقة الوسطى بين التروية الجيدة والضعيفة",
    "good_leaning": "النمط يميل إلى تروية جيدة (mTICI 2b–3)",
}
SIDE_AR = {"left": "الجهة اليسرى", "right": "الجهة اليمنى"}


def tier(rel: float | None) -> tuple[str, str]:
    if rel is None:
        return "—", "—"
    pct = rel if rel > 1 else rel * 100                        # the API reports reliability in percent
    label = ("عالية", "high") if pct >= 80 else ("متوسطة", "medium") if pct >= 60 else ("منخفضة", "low")
    return f"{label[0]} ({pct:.0f}٪)", f"{label[1]} ({pct:.0f}%)"


def summarize(out: dict) -> dict:
    """Turn the platform's answer into the physician card. Wording follows the evidence: V4 = bilateral perfusion
    asymmetry (validated on synthetic data); V6 = reperfusion extent (mTICI) from one side, AUROC 0.72 on real data."""
    v6 = out.get("v6") or {}
    finding, side = out.get("imaging_finding"), out.get("affected_territory")
    rel = out.get("reliability")
    t_ar, t_en = tier(rel)
    card = {"engine": "V4", "confidence_ar": t_ar, "confidence_en": t_en, "reliability": rel,
            "reasons_ar": [ar(r) for r in out.get("abstain_reasons") or []],
            "warnings_ar": [ar(w) for w in out.get("warnings") or []],
            "mechanism_ar": ar((out.get("mechanism") or {}).get("hypothesis")), "raw_headline": out.get("headline")}
    if v6.get("available"):
        band = v6.get("band")
        card.update(engine="V6", state={"poor_leaning": "red", "good_leaning": "green"}.get(band, "amber"),
                    title_ar=V6_AR.get(band, band), title_en=v6.get("headline"),
                    score=v6.get("score_poor_reperfusion"), confidence_ar="متوسطة (AUROC 0.72)",
                    confidence_en="moderate (AUROC 0.72)",
                    note_ar=("تقييم مدى التروية من حقن جهة واحدة (V6، نموذج مجمّد). على 111 مريضاً جديداً: AUROC 0.72. "
                             "عدد الإطارات وحده يعطي 0.70، وبعد ضبطه 0.69. إشارة بحثية، وليست قراراً فردياً."),
                    v4_note_ar="المقارنة بين نصفي الدماغ (V4) لا تنطبق على حقن من جهة واحدة.")
    elif finding == "perfusion impairment suspected":
        card.update(state="red", title_ar=f"يُشتبه بقصور في التروية — {SIDE_AR.get(side, '')}".rstrip(" —"),
                    title_en=f"Perfusion impairment suspected ({side} territory)")
    elif finding == "no substantial asymmetry":
        card.update(state="green", title_ar="لم يُرصد خلل جوهري مرتبط بالتروية",
                    title_en="No substantial perfusion-related abnormality")
    else:
        card.update(state="amber", title_ar="جودة التصوير لا تسمح بنتيجة موثوقة — يُنصح بإعادة التصوير",
                    title_en="Acquisition quality too low for a reliable result — repeat the run",
                    confidence_ar="—", confidence_en="—")
    return card


# ------------------------------------------------------------------ analysis
def analyse(dicom_bytes: bytes, ds, received_at: float) -> None:
    view = str(getattr(ds, "ViewPosition", "") or "")
    subtracted = "SUBTRACTION" in [str(x).upper() for x in (getattr(ds, "ImageType", []) or [])]
    payload = {"kind": "dicom", "files": [{"name": "run.dcm", "data_b64": base64.b64encode(dicom_bytes).decode()}],
               "view": {"LL": "S", "RL": "S", "LAT": "S", "AP": "C", "PA": "C"}.get(view.upper()),
               "presubtracted": subtracted, "data_type": "SIMULATION (DICOM forwarded by the hospital PACS)"}
    emit("analysis_start", patient=str(ds.PatientName), view=view, subtracted=subtracted)
    try:
        req = urllib.request.Request(API_URL + "/api/v4/analyze", json.dumps(payload).encode(),
                                     {"Content-Type": "application/json"})
        out = json.loads(urllib.request.urlopen(req, timeout=300).read())
    except Exception as exc:                                    # noqa: BLE001 - shown on screen
        emit("analysis_failed", reason=f"{type(exc).__name__}: {exc}")
        return
    out.pop("preview", None)
    emit("result", patient=str(ds.PatientName), card=summarize(out), seconds_since_received=round(time.time() - received_at, 1),
         timing_ms=out.get("timing_ms"), raw={k: out.get(k) for k in ("color", "headline", "imaging_finding", "outcome",
                                                                       "reliability", "affected_territory", "tpai")},
         v6=out.get("v6"))


def on_store(event):
    ds = event.dataset
    ds.file_meta = event.file_meta
    buf = io.BytesIO()
    dcmwrite(buf, ds, enforce_file_format=True)
    t = time.time()
    emit("received_from_pacs", calling_aet=event.assoc.requestor.ae_title, patient=str(ds.PatientName),
         frames=int(getattr(ds, "NumberOfFrames", 1)), sop_instance_uid=str(ds.SOPInstanceUID))
    threading.Thread(target=analyse, args=(buf.getvalue(), ds, t), daemon=True).start()
    return 0x0000


def start_scp() -> None:
    ae = AE(ae_title=SCP_AET)
    ae.add_supported_context(XRayAngiographicImageStorage, [ExplicitVRLittleEndian, ImplicitVRLittleEndian])
    ae.start_server(("127.0.0.1", SCP_PORT), block=False, evt_handlers=[(evt.EVT_C_STORE, on_store)])


# ------------------------------------------------------------------ PACS watcher (Orthanc REST)
def _get(url: str, timeout: float = 2.0):
    return json.loads(urllib.request.urlopen(url, timeout=timeout).read())


def watch_pacs() -> None:
    last = None
    while True:
        try:
            if last is None:
                last = _get(ORTHANC_URL + "/changes?last")["Last"]
            ch = _get(f"{ORTHANC_URL}/changes?since={last}&limit=100")
            for c in ch["Changes"]:
                if c["ChangeType"] == "NewInstance":
                    tags = _get(f"{ORTHANC_URL}/instances/{c['ID']}/simplified-tags")
                    emit("stored_in_pacs", orthanc_id=c["ID"], patient=tags.get("PatientName"),
                         institution=tags.get("InstitutionName"), study=tags.get("StudyDescription"))
            last = ch["Last"]
        except OSError:
            last = None if last is None else last
        time.sleep(0.4)


# ------------------------------------------------------------------ HTTP
@app.get("/")
def page():
    return FileResponse(HERE / "live.html", media_type="text/html; charset=utf-8")


@app.get("/api/studies")
def list_studies():
    return list(studies().values())


@app.get("/api/events")
def events(since: int = 0):
    with _lock:
        return [e for e in _events if e["seq"] > since]


@app.post("/event")
async def event_in(req: Request):
    body = await req.json()
    emit(body.pop("kind", "event"), **body)
    return {"ok": True}


@app.post("/api/play/{study}")
def play(study: str, speed: float = 1.0):
    global _player
    if study not in studies():
        raise HTTPException(404, "Unknown study")
    if _player and _player.poll() is None:
        raise HTTPException(409, "An acquisition is already running")
    emit("reset", study=study)
    _player = subprocess.Popen([sys.executable, str(HERE / "cathlab.py"), study, "--speed", str(speed),
                                "--notify", f"http://127.0.0.1:{NODE_PORT}"], cwd=str(HERE))
    return {"started": study}


@app.get("/api/frame/{study}/{i}")
def frame(study: str, i: int):
    s = studies().get(study)
    if not s:
        raise HTTPException(404, "Unknown study")
    if study not in _frames_cache:
        from PIL import Image
        ds = dcmread(HERE / s["file"])
        f = ds.pixel_array.astype(np.float32)
        if f.ndim == 2:
            f = f[None]
        step = max(1, int(np.ceil(max(f.shape[1:]) / 512)))
        f = f[:, ::step, ::step]
        lo, hi = np.percentile(f, [0.5, 99.5])
        g = np.clip((f - lo) / max(hi - lo, 1e-6), 0, 1)
        if s.get("display_invert"):
            g = 1 - g
        pngs = []
        for fr in (g * 255).astype(np.uint8):
            b = io.BytesIO()
            Image.fromarray(fr).save(b, "PNG")
            pngs.append(b.getvalue())
        _frames_cache[study] = pngs
    pngs = _frames_cache[study]
    if not 0 <= i < len(pngs):
        raise HTTPException(404, "No such frame")
    return Response(pngs[i], media_type="image/png", headers={"Cache-Control": "max-age=3600"})


@app.get("/api/health")
def health():
    def ok(url):
        try:
            urllib.request.urlopen(url, timeout=1.5).read()
            return True
        except OSError:
            return False
    pacs = ok(ORTHANC_URL + "/system")
    return JSONResponse({"pacs": pacs, "platform": ok(API_URL + "/api/healthz"), "node": True,
                         "pacs_ui": ORTHANC_URL + "/ui/app/" if pacs else None})


def main() -> None:
    start_scp()
    threading.Thread(target=watch_pacs, daemon=True).start()
    print(f"Rescue node: DICOM {SCP_AET}@127.0.0.1:{SCP_PORT}, live screen http://127.0.0.1:{NODE_PORT}")
    uvicorn.run(app, host="127.0.0.1", port=NODE_PORT, log_level="warning")


if __name__ == "__main__":
    main()
