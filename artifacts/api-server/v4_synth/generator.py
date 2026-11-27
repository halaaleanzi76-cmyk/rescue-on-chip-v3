"""Independent synthetic DSA generator (SYNTHETIC DATA — never real patients).

Deliberately independent of the V4 inference code (no imports from v4/): it uses its own forward model so that the
analysis is not tested against its own assumptions (avoids the "inverse crime").

Forward model
- Geometry: frontal-view, two hemispheric branching trees fed by a midline trunk; a diffuse parenchymal "blush" per
  hemisphere. Ground-truth vessel mask = all tree pixels.
- Hemodynamics (own lumped computation, not the platform's solver): each hemisphere's microvascular bed has
  resistance R = 8 mu L / (pi r^4 n_open) relative to normal; relative flow q = 1 / R_rel; parenchymal blood volume
  v = n_open r^2 (relative); mean transit time MTT = MTT0 * v / q (central volume principle).
- Contrast: arterial input = gamma variate; vessel pixel signal = AIF delayed by path length / velocity; parenchyma =
  AIF convolved with exp(-t/MTT) residue, scaled by v; impaired side also gets an arrival delay ~ (1/q - 1).
- Image formation: I = I0 * B(x) * exp(-k * iodine) with smooth "bone" background B, quantum + electronic noise.
- Perturbations: motion, dropped frames, truncated passage, low contrast, high noise, one-sided filling (invalid
  reference), corrupted frames, out-of-distribution images.
"""
from __future__ import annotations

import math
import struct
from dataclasses import dataclass, asdict

import numpy as np
from scipy import ndimage

H = W = 256
FPS = 4.0
T_FRAMES = 40


@dataclass
class CaseSpec:
    seed: int
    impaired: bool = False
    side: str = "left"              # affected hemisphere (image left)
    mechanism: str = "none"         # none | viscosity | constriction | obstruction | mixed
    severity: float = 0.0           # 0..1
    noise: float = 1.0              # noise multiplier
    contrast: float = 1.0           # iodine dose multiplier
    motion_px: float = 0.0          # translation applied from mid-sequence
    drop_frames: int = 0
    truncate_at: int | None = None  # keep only first N frames
    one_sided: bool = False         # contralateral hemisphere not opacified (no valid reference)
    corrupted: bool = False
    ood: str | None = None          # None | "noise" | "texture" | "blank"
    mech_param: float = 0.0         # mechanism-specific magnitude (for identifiability)


def _gamma(t, t0, alpha=3.0, beta=0.9):
    x = np.clip(t - t0, 0, None)
    y = x ** alpha * np.exp(-x / beta)
    return y / (y.max() + 1e-12)


def _hemo(spec: CaseSpec):
    """Own microvascular calculation -> (relative flow q, relative volume v) for the affected bed."""
    if not spec.impaired:
        return 1.0, 1.0
    s, m = spec.severity, spec.mechanism
    mu, r, n = 1.0, 1.0, 1.0
    if m == "viscosity":
        mu = 1.0 + 2.0 * s
    elif m == "constriction":
        r = 1.0 - 0.35 * s
    elif m == "obstruction":
        n = 1.0 - 0.6 * s
    elif m == "mixed":
        mu, r = 1.0 + 1.0 * s, 1.0 - 0.18 * s
    elif m == "custom":  # used by the identifiability study: (mu, r, n) supplied through mech_param tuple
        mu, r, n = spec.mech_param
    R_rel = mu / (r ** 4 * n)
    return 1.0 / R_rel, n * r ** 2


def _draw_segment(acc, dist_map, x0, y0, x1, y1, width, d0, d1):
    yy, xx = np.mgrid[0:H, 0:W]
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy + 1e-9
    t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / L2, 0, 1)
    px, py = x0 + t * dx, y0 + t * dy
    d = np.hypot(xx - px, yy - py)
    prof = np.clip(width / 2 + 0.5 - d, 0, 1)
    upd = prof > acc
    acc[upd] = prof[upd]
    dist_map[upd] = (d0 + t * (d1 - d0))[upd]


def _tree(rng):
    acc = np.zeros((H, W)); dist = np.full((H, W), np.nan)
    side_map = np.zeros((H, W), int)
    segs = []
    cx = W / 2 + rng.normal(0, 3)
    segs.append((cx, H - 5, cx, H * 0.62, 7.0, 0.0, 1.0, 0))

    def grow(x, y, ang, length, width, d, depth, side):
        if depth == 0 or width < 1.0:
            return
        x1, y1 = x + length * math.cos(ang), y - length * math.sin(ang)
        segs.append((x, y, x1, y1, width, d, d + length / 60.0, side))
        for da in (-0.45, 0.42):
            grow(x1, y1, ang + da + rng.normal(0, 0.12), length * rng.uniform(0.62, 0.8), width * 0.72, d + length / 60.0,
                 depth - 1, side)

    grow(cx, H * 0.62, math.pi * 0.78 + rng.normal(0, 0.05), 42, 5.0, 1.0, 5, 1)   # image-left hemisphere
    grow(cx, H * 0.62, math.pi * 0.22 + rng.normal(0, 0.05), 42, 5.0, 1.0, 5, 2)   # image-right hemisphere
    for (x0, y0, x1, y1, w, d0, d1, s) in segs:
        before = acc.copy()
        _draw_segment(acc, dist, x0, y0, x1, y1, w, d0, d1)
        side_map[(acc > before) & (s > 0)] = s
    dist = np.nan_to_num(dist, nan=0.0)
    return acc, dist, side_map


def generate(spec: CaseSpec) -> dict:
    rng = np.random.default_rng(spec.seed)
    t = np.arange(T_FRAMES) / FPS
    vessel_prof, dist, side_map = _tree(rng)
    gt_mask = vessel_prof > 0.5
    yy, xx = np.mgrid[0:H, 0:W]
    # parenchymal blush regions (one per hemisphere)
    blush = {}
    for s, cxh in ((1, W * 0.30), (2, W * 0.70)):
        g = np.exp(-(((xx - cxh) / 48) ** 2 + ((yy - H * 0.35) / 55) ** 2))
        blush[s] = g * (1 - gt_mask)
    aif_t0 = 1.5 + rng.uniform(-0.2, 0.2)
    aif = _gamma(t, aif_t0)
    q_aff, v_aff = _hemo(spec)
    aff = 1 if spec.side == "left" else 2
    iod = np.zeros((T_FRAMES, H, W))
    for s in (1, 2):
        affected = spec.impaired and s == aff
        q, v = (q_aff, v_aff) if affected else (1.0, 1.0)
        if spec.one_sided and s != aff:
            continue                                   # contralateral not opacified
        extra = (1.0 / q - 1.0) * 1.2 if affected else 0.0
        vm = (side_map == s) | ((side_map == 0) & (s == 1))
        # vessels: delayed bolus per path length
        for k, tk in enumerate(t):
            delay = dist * 0.5 + extra * np.clip(dist - 1.0, 0, None)
            iod[k][vm] += (vessel_prof * _gamma(tk - delay, aif_t0)[...] if False else
                           vessel_prof * np.interp(tk - delay, t, aif, left=0, right=0))[vm]
        mtt = 2.5 * v / q
        resid = np.exp(-t / mtt)
        tissue = np.convolve(aif, resid)[:T_FRAMES] * (t[1] - t[0])
        tissue = np.interp(t - 0.8 - extra, t, tissue, left=0, right=0)
        iod += 0.32 * v * tissue[:, None, None] * blush[s][None] / (tissue.max() + 1e-9) * (tissue.max() / 2.5)
    iod *= spec.contrast
    # image formation
    # realistic raw background: skull ring + facial/bone texture (multiplicative transmission 0.45..1.0)
    r_ell = np.hypot((xx - W / 2) / (W * 0.46), (yy - H * 0.45) / (H * 0.50))
    skull = np.exp(-((r_ell - 1.0) / 0.06) ** 2)
    tex = ndimage.gaussian_filter(rng.random((H, W)), 6); tex = (tex - tex.mean()) / (tex.std() + 1e-9)
    low = ndimage.gaussian_filter(rng.random((H, W)), 30); low = (low - low.mean()) / (low.std() + 1e-9)
    bone = np.clip(0.85 - 0.35 * skull + 0.05 * tex + 0.08 * low - 0.15 * (yy > H * 0.8), 0.35, 1.05)
    I0 = 3000.0
    frames = I0 * bone[None] * np.exp(-0.9 * iod)
    frames = rng.poisson(np.clip(frames, 1, None) / 4.0) * 4.0 + rng.normal(0, 12 * spec.noise, frames.shape)
    frames += rng.normal(0, 25 * (spec.noise - 1), frames.shape) if spec.noise > 1 else 0
    if spec.motion_px:
        for k in range(T_FRAMES // 2, T_FRAMES):
            frames[k] = ndimage.shift(frames[k], (spec.motion_px * 0.6, spec.motion_px), order=1, mode="nearest")
    times = t.copy()
    keep = np.ones(T_FRAMES, bool)
    if spec.drop_frames:
        idx = rng.choice(np.arange(6, T_FRAMES - 4), spec.drop_frames, replace=False)
        keep[idx] = False
    frames, times = frames[keep], times[keep]
    if spec.truncate_at:
        frames, times = frames[: spec.truncate_at], times[: spec.truncate_at]
    if spec.corrupted:
        frames[len(frames) // 3: len(frames) // 3 + 4] = 0.0
        frames[len(frames) // 2] = np.nan
    if spec.ood == "noise":
        frames = rng.normal(2000, 400, frames.shape)
    elif spec.ood == "texture":
        base = ndimage.gaussian_filter(rng.random((H, W)), 3) * 4000
        frames = np.stack([np.roll(base, k * 3, axis=1) + rng.normal(0, 30, (H, W)) for k in range(len(times))])
    elif spec.ood == "blank":
        frames = np.full(frames.shape, 1500.0) + rng.normal(0, 5, frames.shape)
    frames = np.clip(np.nan_to_num(frames, nan=0.0), 0, 65535).astype(np.uint16)
    if spec.ood is None and spec.corrupted is False:
        pass
    truth = {
        "impaired": bool(spec.impaired), "side": spec.side if spec.impaired else None, "mechanism": spec.mechanism,
        "severity": spec.severity, "q_affected": q_aff, "v_affected": v_aff,
        "should_abstain": bool(spec.one_sided or spec.corrupted or spec.ood or (spec.truncate_at and spec.truncate_at < 16)
                                or spec.noise >= 6 or abs(spec.motion_px) >= 8 or spec.drop_frames >= 8 or spec.contrast <= 0.15),
    }
    return {"frames": frames, "times": times, "gt_mask": gt_mask, "truth": truth, "spec": asdict(spec) | {"mech_param": list(spec.mech_param) if isinstance(spec.mech_param, tuple) else spec.mech_param},
            "provenance": "SYNTHETIC — generated by v4_synth.generator (no patient data)"}


# ---------------------------------------------------------------- minimal DICOM writer (uncompressed, explicit VR LE)
def write_dicom(path, frames: np.ndarray, times: np.ndarray, description="SYNTHETIC DSA - NOT A PATIENT"):
    def el(group, elem, vr, value: bytes):
        if len(value) % 2:
            value += b"\x00" if vr in ("OB", "UI") else b" "
        if vr in ("OB", "OW", "SQ", "UN", "UT"):
            return struct.pack("<HH2sHI", group, elem, vr.encode(), 0, len(value)) + value
        return struct.pack("<HH2sH", group, elem, vr.encode(), len(value)) + value
    ts = b"1.2.840.10008.1.2.1"
    meta_body = el(0x0002, 0x0001, "OB", b"\x00\x01") + el(0x0002, 0x0002, "UI", b"1.2.840.10008.5.1.4.1.1.12.1") + \
        el(0x0002, 0x0003, "UI", b"2.25.1234567890") + el(0x0002, 0x0010, "UI", ts)
    meta = el(0x0002, 0x0000, "UL", struct.pack("<I", len(meta_body))) + meta_body
    T, Hh, Ww = frames.shape
    dt_ms = float(np.median(np.diff(times)) * 1000) if len(times) > 1 else 250.0
    body = (el(0x0008, 0x0060, "CS", b"XA") + el(0x0008, 0x103E, "LO", description.encode()) +
            el(0x0010, 0x0010, "PN", b"SYNTHETIC^PHANTOM") +
            el(0x0018, 0x1063, "DS", f"{dt_ms:.3f}".encode()) +
            el(0x0028, 0x0002, "US", struct.pack("<H", 1)) + el(0x0028, 0x0004, "CS", b"MONOCHROME2") +
            el(0x0028, 0x0008, "IS", str(T).encode()) + el(0x0028, 0x0010, "US", struct.pack("<H", Hh)) +
            el(0x0028, 0x0011, "US", struct.pack("<H", Ww)) + el(0x0028, 0x0100, "US", struct.pack("<H", 16)) +
            el(0x0028, 0x0101, "US", struct.pack("<H", 16)) + el(0x0028, 0x0103, "US", struct.pack("<H", 0)) +
            el(0x7FE0, 0x0010, "OW", frames.astype("<u2").tobytes()))
    with open(path, "wb") as f:
        f.write(b"\x00" * 128 + b"DICM" + meta + body)
