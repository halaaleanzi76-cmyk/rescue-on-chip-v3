"""Build the DICOM studies that the simulated cath lab sends to the simulated hospital PACS. Research Use Only.

Each study is ONE multi-frame X-ray angiography object (XA Image Storage, Explicit VR Little Endian, 16-bit,
uncompressed), the same form a real C-arm sends after a run. Pixel values are kept exactly (synthetic cases) or
mapped linearly with Rescale Slope / Intercept (real AmTICIS run), so the platform reads back the same numbers.

    python demo/hospital_sim/make_studies.py                 # the three synthetic cases
    python demo/hospital_sim/make_studies.py --real 0065_T0  # also wrap one real AmTICIS lateral run (local only)

The real run is NOT modified and NOT committed (AmTICIS is CC BY-NC-ND 4.0, stored outside the repository):
it is written to studies/local/, which is git-ignored, and shown with its credit line.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
API = ROOT / "artifacts" / "api-server"
OUT = HERE / "studies"
AMTICIS_ZIP = ROOT.parent / "rescue-on-chip-data" / "AmTICIS_download" / "AmTICIS.zip"
XA_SOP = "1.2.840.10008.5.1.4.1.1.12.1"
AMTICIS_CREDIT = ("AmTICIS dataset (Xu W et al., Med Image Anal 2025, doi:10.1016/j.media.2025.103508; "
                  "Zenodo 17790966), CC BY-NC-ND 4.0, shown unmodified")

SYNTHETIC = {
    "case1": dict(patient="SIMULATION^HEALTHY", pid="SIM-0001", view="AP",
                  title_ar="حالة ١: تروية سليمة", title_en="Case 1: good perfusion"),
    "case2": dict(patient="SIMULATION^IMPAIRED", pid="SIM-0002", view="AP",
                  title_ar="حالة ٢: ضعف تروية", title_en="Case 2: impaired perfusion"),
    "case3": dict(patient="SIMULATION^MOTION", pid="SIM-0003", view="AP",
                  title_ar="حالة ٣: حركة المريض", title_en="Case 3: patient motion"),
}


def _pixels(frames: np.ndarray):
    f = np.asarray(frames)
    if np.issubdtype(f.dtype, np.integer) and f.min() >= 0 and f.max() <= 65535:
        return f.astype("<u2"), 1.0, 0.0
    f = f.astype(np.float64)
    lo, hi = float(f.min()), float(f.max())
    slope = (hi - lo) / 65535.0 or 1.0
    return np.round((f - lo) / slope).astype("<u2"), slope, lo


def write_study(frames, frame_time_ms: float, path: Path, *, patient: str, pid: str, view: str,
                subtracted: bool, series: str, institution: str = "Simulated Hospital (demo)",
                study_uid: str | None = None, series_number: int = 1) -> None:
    px, slope, inter = _pixels(frames)
    now = dt.datetime.now()
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = XA_SOP
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds = Dataset()
    ds.file_meta = meta
    ds.SOPClassUID, ds.SOPInstanceUID = XA_SOP, meta.MediaStorageSOPInstanceUID
    ds.StudyInstanceUID, ds.SeriesInstanceUID = study_uid or generate_uid(), generate_uid()
    ds.Modality = "XA"
    ds.PatientName, ds.PatientID, ds.PatientSex, ds.PatientBirthDate = patient, pid, "O", ""
    ds.StudyDate = ds.SeriesDate = ds.ContentDate = now.strftime("%Y%m%d")
    ds.StudyTime = ds.SeriesTime = ds.ContentTime = now.strftime("%H%M%S")
    ds.AccessionNumber, ds.StudyID, ds.SeriesNumber, ds.InstanceNumber = pid.replace("-", ""), "1", series_number, 1
    ds.StudyDescription = "Post-thrombectomy cerebral DSA (SIMULATION, Research Use Only)"
    ds.SeriesDescription = series
    ds.InstitutionName, ds.Manufacturer, ds.ManufacturerModelName = institution, "Rescue-on-Chip", "Cath-lab simulator"
    ds.ImageType = ["DERIVED", "PRIMARY", "SUBTRACTION"] if subtracted else ["ORIGINAL", "PRIMARY", "SINGLE PLANE"]
    ds.ViewPosition = view                      # AP = frontal, LL = lateral
    ds.SamplesPerPixel, ds.PhotometricInterpretation = 1, "MONOCHROME2"
    ds.Rows, ds.Columns = int(px.shape[1]), int(px.shape[2])
    ds.BitsAllocated, ds.BitsStored, ds.HighBit, ds.PixelRepresentation = 16, 16, 15, 0
    ds.NumberOfFrames = int(px.shape[0])
    ds.FrameTime = f"{frame_time_ms:g}"
    ds.FrameIncrementPointer = (0x0018, 0x1063)
    ds.RescaleSlope, ds.RescaleIntercept = f"{slope:.10g}", f"{inter:.10g}"
    ds.PixelData = px.tobytes()
    path.parent.mkdir(parents=True, exist_ok=True)
    ds.save_as(path, enforce_file_format=True)


def build_synthetic() -> list[dict]:
    idx = {c["id"]: c for c in json.loads((API / "v4" / "cases" / "index.json").read_text(encoding="utf-8"))}
    out = []
    for cid, info in SYNTHETIC.items():
        z = np.load(API / "v4" / "cases" / f"{cid}.npz")
        ft = float(np.median(np.diff(z["times"]))) * 1000.0
        path = OUT / f"{cid}.dcm"
        write_study(z["frames"], ft, path, patient=info["patient"], pid=info["pid"], view=info["view"],
                    subtracted=False, series=idx[cid]["title"])
        out.append({"id": cid, "file": path.relative_to(HERE).as_posix(), "data": "SYNTHETIC",
                    "title_ar": info["title_ar"], "title_en": info["title_en"], "credit": None,
                    "frames": int(z["frames"].shape[0]), "frame_time_ms": ft})
    return out


def build_real(stem: str) -> dict:
    """Both projections of one real injection (lateral first: it is the one played on the cath-lab monitor)."""
    sys.path.insert(0, str(API))
    from v4_eval.amticis import read_nifti          # same reader (and orientation) the V6/V7 studies used
    study_uid, files, n_frames = generate_uid(), [], 0
    for k, (v, pos, label) in enumerate((("S", "LL", "lateral"), ("C", "AP", "frontal"))):
        with zipfile.ZipFile(AMTICIS_ZIP) as z, z.open(f"AmTICIS/{stem}_{v}_anon.nii.gz") as fh:
            frames = read_nifti(gzip.decompress(fh.read())).astype(np.float32)
        path = OUT / "local" / f"real_{label}.dcm"
        write_study(frames, 250.0, path, patient="AMTICIS^PUBLIC^DATASET", pid=f"AMTICIS-{stem.split('_')[0]}",
                    view=pos, subtracted=True, series=f"AmTICIS {stem} {label} (public research data, unmodified)",
                    institution="Public research dataset (AmTICIS)", study_uid=study_uid, series_number=k + 1)
        files.append(path.relative_to(HERE).as_posix())
        n_frames = n_frames or int(frames.shape[0])
        frames = None
    return {"id": "real_v7", "file": files[0], "files": files, "data": "REAL (public dataset)",
            "title_ar": "حالة ٤: صورة حقيقية بالمنظرين", "title_en": "Case 4: real run, both views",
            "credit": AMTICIS_CREDIT, "source_run": stem, "frames": n_frames, "frame_time_ms": 250.0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", help="AmTICIS case stem for the real lateral run, e.g. 0065_T0")
    a = ap.parse_args()
    studies = build_synthetic()
    if a.real:
        studies.append(build_real(a.real))
        (OUT / "local").mkdir(parents=True, exist_ok=True)
    (OUT / "index.json").write_text(json.dumps(studies, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in studies:
        print(f"{s['id']:8s} {s['frames']:3d} frames  {s['file']}")


if __name__ == "__main__":
    main()
