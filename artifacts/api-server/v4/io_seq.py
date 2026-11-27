"""Input handling for Rescue-on-Chip V4: DICOM multiframe (uncompressed), image sequences, NPZ. Research Use Only.

The DICOM reader is a deliberately small, dependency-free parser for the uncompressed transfer syntaxes
(Implicit VR Little Endian 1.2.840.10008.1.2, Explicit VR Little Endian 1.2.840.10008.1.2.1). Compressed DICOM
(JPEG, JPEG-LS, JPEG 2000, RLE) is NOT decoded: it is rejected with an explicit reason so the guardrail abstains.
"""
from __future__ import annotations

import base64
import io
import re
import struct
from dataclasses import dataclass, field

import numpy as np

UNCOMPRESSED = {"1.2.840.10008.1.2": "implicit", "1.2.840.10008.1.2.1": "explicit"}
LONG_VR = {b"OB", b"OW", b"OF", b"SQ", b"UT", b"UN", b"OD", b"OL", b"UC", b"UR", b"OV"}


@dataclass
class Sequence:
    frames: np.ndarray              # (T, H, W) float64
    times: np.ndarray               # seconds
    source: str
    metadata: dict = field(default_factory=dict)
    issues: list = field(default_factory=list)   # input-level problems for the guardrail


class InputError(ValueError):
    pass


def _read_dicom(data: bytes) -> Sequence:
    if len(data) < 132 or data[128:132] != b"DICM":
        raise InputError("Not a DICOM Part-10 file (missing 'DICM' preamble).")
    pos, n = 132, len(data)
    tags, ts = {}, None
    explicit = True
    while pos + 8 <= n:
        group, elem = struct.unpack_from("<HH", data, pos)
        if group != 0x0002 and ts is not None:
            explicit = UNCOMPRESSED[ts] == "explicit"
        if group == 0x0002 or explicit:
            vr = data[pos + 4:pos + 6]
            if vr in LONG_VR:
                length = struct.unpack_from("<I", data, pos + 8)[0]; hdr = 12
            else:
                length = struct.unpack_from("<H", data, pos + 6)[0]; hdr = 8
        else:
            vr = None
            length = struct.unpack_from("<I", data, pos + 4)[0]; hdr = 8
        pos += hdr
        if length == 0xFFFFFFFF:                    # undefined length (sequence / encapsulated pixel data)
            if (group, elem) == (0x7FE0, 0x0010):
                raise InputError("Encapsulated (compressed) pixel data is not supported by this prototype.")
            end = data.find(b"\xfe\xff\xdd\xe0", pos)   # sequence delimitation item
            pos = (end + 8) if end >= 0 else n
            continue
        value = data[pos:pos + length]
        pos += length
        tags[(group, elem)] = (vr, value)
        if (group, elem) == (0x0002, 0x0010):
            ts = value.rstrip(b"\x00 ").decode(errors="ignore")
            if ts not in UNCOMPRESSED:
                raise InputError(f"Transfer syntax {ts} (compressed or unsupported) cannot be decoded by this prototype.")

    def s(tag, default=None):
        v = tags.get(tag)
        return v[1].rstrip(b"\x00 ").decode(errors="ignore") if v else default

    def us(tag, default=None):
        v = tags.get(tag)
        return struct.unpack_from("<H", v[1])[0] if v and len(v[1]) >= 2 else default

    rows, cols = us((0x0028, 0x0010)), us((0x0028, 0x0011))
    if not rows or not cols or (0x7FE0, 0x0010) not in tags:
        raise InputError("DICOM without image pixel data or dimensions.")
    nframes = int(re.sub(r"[^0-9]", "", s((0x0028, 0x0008), "1") or "1") or 1)
    bits = us((0x0028, 0x0100), 16)
    spp = us((0x0028, 0x0002), 1)
    signed = us((0x0028, 0x0103), 0) == 1
    if spp != 1:
        raise InputError("Colour DICOM is not supported (expected monochrome angiography).")
    dtype = {8: np.int8 if signed else np.uint8, 16: "<i2" if signed else "<u2"}.get(bits)
    if dtype is None:
        raise InputError(f"Unsupported BitsAllocated={bits}.")
    raw = np.frombuffer(tags[(0x7FE0, 0x0010)][1], dtype=dtype)
    need = nframes * rows * cols
    if raw.size < need:
        raise InputError("Pixel data shorter than Rows x Columns x NumberOfFrames.")
    frames = raw[:need].reshape(nframes, rows, cols).astype(np.float64)
    slope, inter = float(s((0x0028, 0x1053), "1") or 1), float(s((0x0028, 0x1052), "0") or 0)
    frames = frames * slope + inter
    if s((0x0028, 0x0004), "MONOCHROME2") == "MONOCHROME1":
        frames = frames.max() - frames
    meta = {"modality": s((0x0008, 0x0060)), "transfer_syntax": ts, "rows": rows, "cols": cols, "frames": nframes,
            "bits": bits, "description": s((0x0008, 0x103E))}
    issues = []
    ftv = s((0x0018, 0x1065))
    ft = s((0x0018, 0x1063))
    if ftv:
        dts = np.array([float(x) for x in ftv.split("\\") if x.strip()]) / 1000.0
        times = np.cumsum(np.r_[0.0, dts[1:nframes]]) if len(dts) >= nframes else np.arange(nframes) * float(np.median(dts))
    elif ft:
        times = np.arange(nframes) * float(ft) / 1000.0
    else:
        times = np.arange(nframes) * 0.25
        issues.append("No frame timing in DICOM (Frame Time / Frame Time Vector); 4 frames/s assumed.")
    if meta["modality"] not in (None, "XA", "XRF", "RF"):
        issues.append(f"Modality '{meta['modality']}' is not X-ray angiography.")
    return Sequence(frames, times, "dicom", meta, issues)


def _read_images(files: list[tuple[str, bytes]], fps: float | None) -> Sequence:
    from PIL import Image
    def key(name):
        nums = re.findall(r"\d+", name)
        return (int(nums[-1]) if nums else 0, name)
    files = sorted(files, key=lambda f: key(f[0]))
    arrs = []
    for name, b in files:
        im = Image.open(io.BytesIO(b))
        arrs.append(np.asarray(im.convert("I;16") if im.mode in ("I;16", "I") else im.convert("L"), dtype=np.float64))
    shapes = {a.shape for a in arrs}
    if len(shapes) != 1:
        raise InputError("Image sequence frames have different sizes.")
    issues = [] if fps else ["No frame rate supplied for the image sequence; 4 frames/s assumed."]
    fps = fps or 4.0
    return Sequence(np.stack(arrs), np.arange(len(arrs)) / fps, "images", {"frames": len(arrs), "names": [f[0] for f in files]}, issues)


def _read_npz(b: bytes) -> Sequence:
    z = np.load(io.BytesIO(b), allow_pickle=False)
    return Sequence(z["frames"].astype(np.float64), z["times"].astype(np.float64), "npz", {"frames": int(z["frames"].shape[0])}, [])


def load(payload: dict) -> Sequence:
    """payload: {"kind": "dicom"|"images"|"npz", "files": [{"name", "data_b64"}], "fps"?: float}"""
    files = [(f["name"], base64.b64decode(f["data_b64"])) for f in payload.get("files", [])]
    if not files:
        raise InputError("No file supplied.")
    kind = payload.get("kind") or ("dicom" if files[0][1][128:132] == b"DICM" else "npz" if files[0][0].endswith(".npz") else "images")
    if kind == "dicom":
        seq = _read_dicom(files[0][1])
    elif kind == "npz":
        seq = _read_npz(files[0][1])
    else:
        seq = _read_images(files, payload.get("fps"))
    if payload.get("presubtracted") is not None:
        seq.metadata["presubtracted"] = bool(payload["presubtracted"])
    order = np.argsort(seq.times, kind="stable")
    if not np.all(order == np.arange(len(order))):
        seq.issues.append("Frames were not in temporal order; re-ordered by acquisition time.")
        seq.frames, seq.times = seq.frames[order], seq.times[order]
    return seq
