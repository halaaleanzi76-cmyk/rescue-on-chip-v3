"""Microvascular Transit Score (MTS): a DSA-based no-reflow INDICATOR from a single post-thrombectomy run.

Built on published angiographic markers of tissue no-reflow / microvascular failure: delayed tissue (capillary-phase)
transit and slow washout after recanalization (DSA-NRP, arXiv 2506.17501: decay time, peak slope, plateau duration;
Singer et al., Clin Neuroradiol 2026: prolonged microvascular transit time on parametric colour coding; Ji et al.,
JNIS 2023: prolonged microcirculation time). Indicator-dilution basis: Meier & Zierler 1954 (MTT = volume / flow).

Core marker (chosen on development + synthetic data, see docs/v6/05_NOREFLOW_INDICATOR.md):
  retention      normalised tissue signal minus normalised arterial signal at 3 arterial FWHM after the arterial peak
                 (contrast still held in tissue after it has left the feeding artery = slow microvascular transit).
                 Time is measured in arterial-bolus widths, so the frame rate cancels and long acquisitions do not
                 change it (unlike end-of-run washout, which is censored in most real runs).
Auxiliary (reported, not scored): transit_delay, washout_ratio, width_ratio, stasis.
MTS = z-score of retention against well-reperfused runs (mTICI 3, development clusters only); with both projections of
the same injection, the two z-scores are averaged (higher reliability).

NOT validated against perfusion imaging (no public dataset pairs DSA with a no-reflow reference). Validated here only
(a) on synthetic runs with known microvascular impairment and (b) for agreement between the two views of the same
real injection. Research Use Only. Does not change features.py or the frozen V6 model.

    python -m v6_onesided.noreflow reference   # dev clusters only: markers for all dev runs + mTICI-3 reference stats
"""
from __future__ import annotations

import gzip
import json
import sys
import zipfile

import numpy as np
from scipy import ndimage

from v4 import vision
from v6_onesided import features as F
from v6_onesided import infer

MARKERS = ["retention"]
REF = F.EV / "noreflow_reference.json"


def curves(frames: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict]:
    """Arterial and reperfused-tissue time curves with the same preprocessing as V6 features."""
    T = frames.shape[0]
    if T < 6:
        raise ValueError("fewer than 6 frames")
    step = int(np.ceil(max(frames.shape[1:]) / 512))
    f, notes = infer.to_amticis_convention(np.asarray(frames)[:, ::step, ::step])   # downsample first: less memory
    fov = F.fov_mask(f)
    if fov.sum() < 5000:
        raise ValueError("field of view too small")
    L = np.log(np.clip(f, 1, None))
    S = np.stack(vision.pmap(lambda Lk: ndimage.gaussian_filter(Lk, 12) - Lk, L))
    S -= np.median(S[:, fov], axis=1)[:, None, None]
    S = vision.gaussian_nd(S, (0.6, 1.0, 1.0))
    S[:, ~fov] = 0.0
    mop = S.max(0)
    seg, _, _ = vision.segment_mop(mop, None, S)
    seg &= fov
    S0 = S[:2]
    noise = float(np.std((S0 - ndimage.gaussian_filter(S0, (0, 6, 6)))[:, fov])) or 1e-6
    dil = ndimage.binary_dilation(seg, iterations=2)
    tissue = fov & ~dil & (mop > 3 * noise)
    if seg.sum() < 20 or tissue.sum() < 50:
        raise ValueError("not enough opacified vessel or tissue")
    vals = np.sort(mop[seg])[::-1]
    art = seg & (mop >= vals[max(5, int(0.01 * vals.size)) - 1])
    a, p = S[:, art].mean(1), S[:, tissue].mean(1)
    a, p = a - np.median(a[:2]), p - np.median(p[:2])
    return a, p, {"notes": notes, "tissue_px": int(tissue.sum()), "frames": int(T)}


def _fwhm(x: np.ndarray, k: int) -> int:
    lo = k
    while lo > 0 and x[lo - 1] >= 0.5:
        lo -= 1
    hi = k
    while hi < len(x) - 1 and x[hi + 1] >= 0.5:
        hi += 1
    return hi - lo + 1


def _decay(x: np.ndarray, k: int) -> tuple[int, bool]:
    after = np.flatnonzero(x[k:] <= 0.1)
    return (int(after[0]), False) if after.size else (len(x) - k, True)     # censored: lower bound


def markers(a: np.ndarray, p: np.ndarray) -> dict:
    if a.max() <= 0 or p.max() <= 0:
        raise ValueError("no positive arterial or tissue signal")
    a, p = a / a.max(), p / p.max()
    ka, kp = int(np.argmax(a)), int(np.argmax(p))
    fa, fp = _fwhm(a, ka), _fwhm(p, kp)
    da, ca = _decay(a, ka)
    dp, cp = _decay(p, kp)
    kk = min(len(a) - 1, ka + int(round(3 * fa)))
    return {"retention": float(p[kk] - a[kk]), "retention_frame_reached": bool(ka + int(round(3 * fa)) <= len(a) - 1),
            "transit_delay": (kp - ka) / max(fa, 1), "washout_ratio": dp / max(da, 1), "width_ratio": fp / max(fa, 1),
            "stasis": float(p[-1] - a[-1]), "tissue_decay_censored": cp, "arterial_decay_censored": ca}


def score(m: dict, ref: dict) -> dict:
    z = {k: (m[k] - ref[k]["median"]) / (ref[k]["iqr"] / 1.349 + 1e-9) for k in MARKERS}
    mts = float(np.mean(list(z.values())))
    pct = float(np.mean(np.array(ref["mts_reference"]) <= mts) * 100)
    return {"mts": mts, "z": z, "percentile_vs_good_reperfusion": pct}


def measure_pair(frames_frontal: np.ndarray | None, frames_lateral: np.ndarray | None) -> dict:
    """Both projections of the same injection: average the z-scores (Spearman-Brown: higher reliability)."""
    outs = {k: measure(f) for k, f in (("frontal", frames_frontal), ("lateral", frames_lateral)) if f is not None}
    if not outs:
        raise ValueError("no frames supplied")
    ref = json.loads(REF.read_text(encoding="utf-8"))
    mts = float(np.mean([o["mts"] for o in outs.values()]))
    return {"per_view": outs, "mts": mts, "views_used": list(outs),
            "percentile_vs_good_reperfusion": float(np.mean(np.array(ref["mts_reference"]) <= mts) * 100)}


def measure(frames: np.ndarray) -> dict:
    """Platform entry point: MTS for one run, with interpretation text."""
    ref = json.loads(REF.read_text(encoding="utf-8"))
    a, p, info = curves(frames)
    m = markers(a, p)
    s = score(m, ref)
    return {**m, **s, **info, "interpretation":
            f"Tissue transit is slower than in {s['percentile_vs_good_reperfusion']:.0f} % of well-reperfused reference runs. "
            "Higher = more like microvascular no-reflow (slow tissue transit and washout). Indicator based on published "
            "DSA markers; not validated against perfusion imaging."}


def reference():
    """Development clusters only. Markers for every dev run; robust stats on mTICI-3 runs define the reference."""
    z = zipfile.ZipFile(F.ZIP)
    rows = []
    for n in F.runs("dev"):
        mt = F.NAME.search(n)
        if mt.group(2) != "T3":
            continue                                   # reference = well-reperfused runs only
        rec = {"file": n, "case": mt.group(1), "grade": mt.group(2), "view": mt.group(3), "phase": mt.group(4)}
        try:
            a, p, info = curves(F.read_nifti(gzip.decompress(z.read(n))))
            rec.update(markers(a, p)); rec.update(info); rec["status"] = "ok"
        except Exception as e:                       # noqa: BLE001
            rec.update(status="failed", error=f"{type(e).__name__}: {e}")
        rows.append(rec)
        if len(rows) % 50 == 0:
            print(len(rows), flush=True)
    ok = [r for r in rows if r["status"] == "ok"]
    t3 = ok
    ref = {k: {"median": float(np.median([r[k] for r in t3])),
               "iqr": float(np.subtract(*np.percentile([r[k] for r in t3], [75, 25]))) or 1.0} for k in MARKERS}
    ref["mts_reference"] = [score(r, {**ref, "mts_reference": [0.0]})["mts"] for r in t3]
    ref["n_reference_runs"] = len(t3)
    ref["source"] = "AmTICIS development clusters, mTICI 3 runs (both views)"
    REF.write_text(json.dumps(ref, indent=1), encoding="utf-8")
    (F.EV / "noreflow_reference_runs.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    print("reference runs", len(t3), "ok", len(ok), "failed", len(rows) - len(ok))


if __name__ == "__main__":
    {"reference": reference}[sys.argv[1]]()
