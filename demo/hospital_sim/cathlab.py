"""Simulated cath-lab C-arm (DICOM modality). Research Use Only.

It "acquires" a run frame by frame at the run's own frame rate (the live screen shows each frame as it comes),
then sends the finished run to the hospital PACS with a standard DICOM C-STORE, exactly as a real C-arm does.
It never talks to Rescue-on-Chip directly: the PACS forwards the run.

    python demo/hospital_sim/cathlab.py case1
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

from datetime import datetime

from pydicom import dcmread
from pydicom.uid import generate_uid
from pynetdicom import AE
from pynetdicom.sop_class import XRayAngiographicImageStorage

HERE = Path(__file__).resolve().parent


def notify(url: str | None, kind: str, **data) -> None:
    if not url:
        return
    body = json.dumps({"kind": kind, **data}).encode()
    try:
        urllib.request.urlopen(urllib.request.Request(url + "/event", body, {"Content-Type": "application/json"}),
                               timeout=2).read()
    except OSError:
        pass                                    # the live screen is optional; the DICOM path does not depend on it


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("study")
    ap.add_argument("--pacs-host", default="127.0.0.1")
    ap.add_argument("--pacs-port", type=int, default=4243)
    ap.add_argument("--pacs-aet", default="HOSPITAL_PACS")
    ap.add_argument("--aet", default="CATHLAB_01")
    ap.add_argument("--notify", default="http://127.0.0.1:8100")
    ap.add_argument("--speed", type=float, default=1.0, help=">1 plays the acquisition faster than real time")
    a = ap.parse_args()

    studies = {s["id"]: s for s in json.loads((HERE / "studies" / "index.json").read_text(encoding="utf-8"))}
    st = studies[a.study]
    ds = dcmread(HERE / st["file"])
    n, ft = int(ds.NumberOfFrames), float(ds.FrameTime) / 1000.0

    notify(a.notify, "acquisition_start", study=a.study, frames=n, frame_time_ms=ft * 1000, station=a.aet)
    for i in range(n):
        notify(a.notify, "frame", study=a.study, index=i)
        time.sleep(ft / a.speed)
    notify(a.notify, "acquisition_end", study=a.study)

    # Every acquisition is a new study, as on a real C-arm: fresh UIDs and time stamps. (A PACS ignores a re-sent
    # instance it already holds, so replaying a case with the old UIDs would never be forwarded.)
    now = datetime.now()
    ds.StudyInstanceUID, ds.SeriesInstanceUID = generate_uid(), generate_uid()
    ds.SOPInstanceUID = ds.file_meta.MediaStorageSOPInstanceUID = generate_uid()
    ds.StudyDate = ds.SeriesDate = ds.ContentDate = now.strftime("%Y%m%d")
    ds.StudyTime = ds.SeriesTime = ds.ContentTime = now.strftime("%H%M%S")

    ae = AE(ae_title=a.aet)
    ae.add_requested_context(XRayAngiographicImageStorage, ds.file_meta.TransferSyntaxUID)
    t0 = time.time()
    assoc = ae.associate(a.pacs_host, a.pacs_port, ae_title=a.pacs_aet)
    if not assoc.is_established:
        notify(a.notify, "send_failed", study=a.study, reason=f"PACS {a.pacs_aet} at {a.pacs_host}:{a.pacs_port} refused or is not running")
        print("Association with the PACS failed")
        return 1
    status = assoc.send_c_store(ds)
    assoc.release()
    ok = bool(status) and status.Status == 0x0000
    notify(a.notify, "sent_to_pacs" if ok else "send_failed", study=a.study, sent_at=t0,
           sop_instance_uid=str(ds.SOPInstanceUID), status=f"0x{status.Status:04X}" if status else "none",
           bytes=len(ds.PixelData))
    print("C-STORE", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
