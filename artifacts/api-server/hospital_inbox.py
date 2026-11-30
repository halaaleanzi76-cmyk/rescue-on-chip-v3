"""Hospital inbox: the platform's own DICOM receiver (Research Use Only).

The platform listens as a DICOM node (AE title RESCUE_NODE, port 11112 by default). When a hospital PACS sends a study
(C-STORE), the runs of the same study are grouped for a moment (so the frontal and lateral projections arrive together),
then analysed with exactly the same code as a dashboard upload (`v4_analyze_upload`: V4, plus V6 per view and V7 when
both projections are present). The dashboard lists the inbox and opens each result.

Disable with RESCUE_DICOM_PORT=0.
"""
from __future__ import annotations

import base64
import io
import threading
import time
import uuid
from typing import Callable

AE_TITLE = "RESCUE_NODE"
SETTLE_S = 1.5
VIEW = {"LL": "S", "RL": "S", "LAT": "S", "LATERAL": "S", "AP": "C", "PA": "C"}

_lock = threading.Lock()
_items: dict[str, dict] = {}
_pending: dict[str, dict] = {}
_analyze: Callable[[dict], dict] | None = None
_status = {"listening": False, "port": None, "ae_title": AE_TITLE, "error": None}


def _run_payload(dicom_bytes: bytes, ds) -> dict:
    image_type = [str(x).upper() for x in (getattr(ds, "ImageType", []) or [])]
    return {"kind": "dicom", "files": [{"name": "run.dcm", "data_b64": base64.b64encode(dicom_bytes).decode()}],
            "view": VIEW.get(str(getattr(ds, "ViewPosition", "") or "").upper()),
            "presubtracted": "SUBTRACTION" in image_type}


def _work(item_id: str, payload: dict) -> None:
    t0 = time.time()
    try:
        out = _analyze(payload)
        with _lock:
            _items[item_id].update(status="done", result=out, analysed_s=round(time.time() - t0, 1),
                                   color=out.get("color"), headline=out.get("headline"),
                                   v7_band=(out.get("v7") or {}).get("band"), v6_band=(out.get("v6") or {}).get("band"))
    except Exception as exc:  # noqa: BLE001 - shown in the inbox
        with _lock:
            _items[item_id].update(status="failed", error=f"{type(exc).__name__}: {exc}")


def _flush(study_uid: str) -> None:
    with _lock:
        st = _pending.get(study_uid)
        if not st or time.time() - st["last"] < SETTLE_S - 0.05:
            return
        _pending.pop(study_uid)
    runs = st["runs"]
    lateral = next((r for r in runs if r["payload"]["view"] == "S"), None)
    frontal = next((r for r in runs if r["payload"]["view"] == "C"), None)
    if lateral and frontal:
        main, payload = lateral, dict(lateral["payload"])
        payload["second_view"] = frontal["payload"]
    else:
        main, payload = runs[0], dict(runs[0]["payload"])
    payload["data_type"] = f"HOSPITAL PACS ({st['calling_aet']}) — simulation environment"
    item_id = uuid.uuid4().hex[:12]
    with _lock:
        _items[item_id] = {"id": item_id, "status": "analyzing", "received_at": st["first"], "calling_aet": st["calling_aet"],
                           "patient": main["patient"], "patient_id": main["patient_id"], "study": main["study"],
                           "institution": main["institution"], "runs": len(runs),
                           "views": sorted({r["payload"]["view"] or "?" for r in runs}), "study_uid": study_uid}
    threading.Thread(target=_work, args=(item_id, payload), daemon=True).start()


def _on_store(event):
    from pydicom.filewriter import dcmwrite
    ds = event.dataset
    ds.file_meta = event.file_meta
    buf = io.BytesIO()
    dcmwrite(buf, ds, enforce_file_format=True)
    uid, now = str(getattr(ds, "StudyInstanceUID", uuid.uuid4().hex)), time.time()
    run = {"payload": _run_payload(buf.getvalue(), ds), "patient": str(getattr(ds, "PatientName", "")),
           "patient_id": str(getattr(ds, "PatientID", "")), "study": str(getattr(ds, "StudyDescription", "")),
           "institution": str(getattr(ds, "InstitutionName", ""))}
    with _lock:
        st = _pending.setdefault(uid, {"first": now, "runs": [], "calling_aet": event.assoc.requestor.ae_title})
        st["runs"].append(run)
        st["last"] = now
    threading.Timer(SETTLE_S, _flush, args=(uid,)).start()
    return 0x0000


def start(analyze: Callable[[dict], dict], port: int = 11112) -> None:
    """Start the receiver in the background. Never raises: a failure is reported by status()."""
    global _analyze
    _analyze = analyze
    if not port:
        return
    try:
        from pydicom.uid import ExplicitVRLittleEndian, ImplicitVRLittleEndian
        from pynetdicom import AE, evt
        from pynetdicom.sop_class import XRayAngiographicImageStorage
        ae = AE(ae_title=AE_TITLE)
        ae.add_supported_context(XRayAngiographicImageStorage, [ExplicitVRLittleEndian, ImplicitVRLittleEndian])
        ae.start_server(("127.0.0.1", port), block=False, evt_handlers=[(evt.EVT_C_STORE, _on_store)])
        _status.update(listening=True, port=port)
    except Exception as exc:  # noqa: BLE001
        _status.update(listening=False, port=port, error=f"{type(exc).__name__}: {exc}")


def status() -> dict:
    return dict(_status)


def list_items() -> list[dict]:
    with _lock:
        return sorted(({k: v for k, v in it.items() if k != "result"} for it in _items.values()),
                      key=lambda x: x["received_at"], reverse=True)


def get(item_id: str) -> dict | None:
    with _lock:
        it = _items.get(item_id)
        return dict(it) if it else None
