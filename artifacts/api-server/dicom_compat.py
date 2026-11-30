"""Compressed-DICOM front end for the Rescue-on-Chip loaders. Research Use Only.

The frozen V4 loader (v4/io_seq.py) reads only uncompressed DICOM. Angiography systems and PACS often export
compressed DICOM (JPEG Baseline, JPEG Lossless, JPEG-LS, JPEG 2000, RLE) or one file per frame. This module
decodes any of those with pydicom + GDCM and rewrites the series as ONE uncompressed multiframe DICOM
(Explicit VR Little Endian), which the unchanged V4 loader then reads. v4/ is not modified.

    normalize_payload(payload) -> payload   # same {"kind", "files": [{"name", "data_b64"}], ...} contract
"""
from __future__ import annotations

import base64
import io

import numpy as np

UNCOMPRESSED_TS = {"1.2.840.10008.1.2", "1.2.840.10008.1.2.1"}


class ConversionError(ValueError):
    pass


def _is_dicom(b: bytes) -> bool:
    return len(b) >= 132 and b[128:132] == b"DICM"


def _needs_conversion(files: list[tuple[str, bytes]]) -> bool:
    dicoms = [b for _, b in files if _is_dicom(b)]
    if not dicoms:
        return False
    if len(dicoms) > 1:                      # one file per frame -> merge into a multiframe
        return True
    import pydicom
    ds = pydicom.dcmread(io.BytesIO(dicoms[0]), stop_before_pixels=True)
    return str(ds.file_meta.TransferSyntaxUID) not in UNCOMPRESSED_TS


def _frames(ds) -> np.ndarray:
    try:
        arr = ds.pixel_array                  # decodes via GDCM / pydicom's own handlers
    except Exception as exc:                  # noqa: BLE001 - surface the real decoder message
        raise ConversionError(f"Compressed pixel data could not be decoded ({ds.file_meta.TransferSyntaxUID}): {exc}") from exc
    if arr.ndim == 2:
        arr = arr[None]
    if arr.ndim == 4:
        raise ConversionError("Colour DICOM is not supported (expected monochrome angiography).")
    return arr


def _frame_times_ms(ds, n: int) -> list[float] | None:
    ftv = getattr(ds, "FrameTimeVector", None)
    if ftv is not None and len(ftv) >= n:
        return [float(x) for x in ftv[:n]]
    ft = getattr(ds, "FrameTime", None)
    if ft:
        return [0.0] + [float(ft)] * (n - 1)
    return None


def _merge(datasets) -> tuple[np.ndarray, list[float] | None, object]:
    """Single multiframe, or several single-frame files ordered by acquisition."""
    if len(datasets) == 1:
        ds = datasets[0]
        fr = _frames(ds)
        return fr, _frame_times_ms(ds, len(fr)), ds

    def key(ds):
        for attr in ("AcquisitionTime", "ContentTime"):
            v = getattr(ds, attr, None)
            if v:
                s = str(v).split(".")
                hh, mm, ss = int(s[0][:2] or 0), int(s[0][2:4] or 0), int(s[0][4:6] or 0)
                frac = float("0." + s[1]) if len(s) > 1 and s[1] else 0.0
                return (0, hh * 3600 + mm * 60 + ss + frac, int(getattr(ds, "InstanceNumber", 0) or 0))
        return (1, 0.0, int(getattr(ds, "InstanceNumber", 0) or 0))

    datasets = sorted(datasets, key=key)
    frames = [_frames(ds) for ds in datasets]
    shapes = {f.shape[1:] for f in frames}
    if len(shapes) != 1:
        raise ConversionError("DICOM files in the series have different image sizes.")
    stack = np.concatenate(frames, axis=0)
    keys = [key(ds) for ds in datasets]
    times = None
    if all(k[0] == 0 for k in keys) and len({k[1] for k in keys}) == len(keys):
        t = np.array([k[1] for k in keys])
        times = [0.0] + list(np.diff(t) * 1000.0)
    return stack, times, datasets[0]


def _write_uncompressed(frames: np.ndarray, times_ms: list[float] | None, ref) -> bytes:
    from pydicom.dataset import Dataset, FileMetaDataset
    from pydicom.uid import ExplicitVRLittleEndian, generate_uid

    arr = frames
    signed = arr.dtype.kind == "i"
    if arr.dtype.itemsize > 2 or arr.dtype.kind == "f":
        lo, hi = float(arr.min()), float(arr.max())
        arr = ((arr - lo) / (hi - lo + 1e-12) * 65535).astype(np.uint16); signed = False
    elif arr.dtype.itemsize == 1:
        arr = arr.astype(np.int16 if signed else np.uint16)
    arr = np.ascontiguousarray(arr.astype("<i2" if signed else "<u2"))
    n, rows, cols = arr.shape
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = getattr(ref, "SOPClassUID", "1.2.840.10008.5.1.4.1.1.12.1")
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    ds = Dataset()
    ds.file_meta = meta
    ds.SOPClassUID = meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.Modality = getattr(ref, "Modality", "XA")
    ds.SeriesDescription = str(getattr(ref, "SeriesDescription", "") or "")
    ds.Rows, ds.Columns, ds.NumberOfFrames = rows, cols, n
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = str(getattr(ref, "PhotometricInterpretation", "MONOCHROME2"))
    ds.BitsAllocated, ds.BitsStored, ds.HighBit = 16, 16, 15
    ds.PixelRepresentation = 1 if signed else 0
    for attr in ("RescaleSlope", "RescaleIntercept"):
        if hasattr(ref, attr):
            setattr(ds, attr, getattr(ref, attr))
    if times_ms:
        ds.FrameTimeVector = [f"{x:.3f}" for x in times_ms]
    ds.PixelData = arr.tobytes()
    buf = io.BytesIO()
    ds.save_as(buf, enforce_file_format=True)
    return buf.getvalue()


def normalize_payload(payload: dict) -> tuple[dict, dict | None]:
    """Returns (payload for the V4 loader, conversion info or None). Non-DICOM payloads pass through unchanged."""
    files = [(f["name"], base64.b64decode(f["data_b64"])) for f in payload.get("files", [])]
    if not files or not _needs_conversion(files):
        return payload, None
    import pydicom
    dss = []
    for name, b in files:
        if not _is_dicom(b):
            continue
        try:
            dss.append(pydicom.dcmread(io.BytesIO(b)))
        except Exception as exc:  # noqa: BLE001
            raise ConversionError(f"{name}: not a readable DICOM file ({exc}).") from exc
    src_ts = sorted({str(ds.file_meta.TransferSyntaxUID) for ds in dss})
    frames, times, ref = _merge(dss)
    out = _write_uncompressed(frames, times, ref)
    new = dict(payload)
    new["kind"] = "dicom"
    new["files"] = [{"name": "converted.dcm", "data_b64": base64.b64encode(out).decode()}]
    info = {"source_transfer_syntax": src_ts, "source_files": len(dss), "frames": int(frames.shape[0]),
            "frame_timing": "from DICOM" if times else "missing (loader will assume a frame rate)"}
    return new, info
