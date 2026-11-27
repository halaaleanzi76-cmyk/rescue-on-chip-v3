"""Engine 3 — uncertainty-aware quality and reliability guardrail.

Produces a DATA RELIABILITY score (0–100) and an issue/abstain decision with human-readable reasons.
The score expresses how trustworthy the input and the computed features are. It is NOT a diagnostic probability.

Sub-scores in [0, 1] (1 = good), combined by a weighted geometric mean:
  timing      frame count, frame rate, gaps (missing frames)
  motion      residual rigid shift after correction
  snr         peak vessel signal / background noise
  passage     wash-out completeness of the territory curves
  segment     segmentation stability (Dice between two scale sets) and plausible vessel fraction
  reference   validity of the contralateral reference territory
  ood         similarity of global descriptors to the development distribution (Mahalanobis distance)
Hard stops (always abstain): unreadable input, < 8 usable frames, TPAI undefined, invalid reference, OOD.
"""
from __future__ import annotations

import math

import numpy as np

WEIGHTS = {"timing": 1.0, "motion": 1.0, "snr": 1.5, "passage": 1.0, "segment": 1.0, "reference": 1.5, "ood": 1.5}


def descriptors(q: dict) -> np.ndarray:
    return np.array([q.get("tubularity", 0), q.get("vessel_fraction", 0), q.get("seg_stability_dice", 0),
                     math.log(max(q.get("snr", 1e-3), 1e-3))])


def evaluate(seq_issues, times, ext: dict, tp: dict | None, ref_ok: bool | None, ref_reasons, cfg: dict) -> dict:
    reasons, hard = [], []
    sub = {}
    t = np.asarray(times, float)
    n = len(t)
    # timing / missing frames
    if n < cfg["min_frames"]:
        hard.append(f"Only {n} usable frames (minimum {cfg['min_frames']}).")
    dts = np.diff(t) if n > 1 else np.array([1.0])
    med = float(np.median(dts)) if dts.size else 1.0
    gaps = int((dts > 1.8 * med).sum()) if dts.size else 0
    fps = 1 / med if med > 0 else 0
    s = 1.0
    if not (cfg["fps_range"][0] <= fps <= cfg["fps_range"][1]):
        s *= 0.4; reasons.append(f"Frame rate {fps:.1f}/s is outside the supported range.")
    if gaps:
        s *= max(0.2, 1 - 0.12 * gaps); reasons.append(f"{gaps} gap(s) in the frame sequence (missing frames).")
    if gaps >= cfg["max_gaps"]:
        hard.append(f"Too many missing frames ({gaps} gaps).")
    if ext.get("quality", {}).get("bad_frames", 0):
        s *= 0.6; reasons.append(f"{ext['quality']['bad_frames']} blank or corrupted frame(s) were excluded.")
        if ext["quality"]["bad_frames"] >= cfg["max_bad_frames"]:
            hard.append("Several corrupted frames.")
    sub["timing"] = s
    for msg in seq_issues:
        reasons.append(msg)
    if not ext.get("ok"):
        hard.append(ext.get("reason", "Vascular extraction failed."))
        return _finish(sub, reasons, hard, cfg)
    q = ext["quality"]
    sub["motion"] = float(np.clip(1 - (q["max_shift_px"] - cfg["motion_ok_px"]) / (cfg["motion_bad_px"] - cfg["motion_ok_px"]), 0, 1))
    if q["max_shift_px"] > cfg["motion_ok_px"]:
        reasons.append(f"Patient/table motion detected (up to {q['max_shift_px']:.1f} px, corrected rigidly).")
    if q["max_shift_px"] >= cfg["motion_bad_px"]:
        hard.append("Motion too large for reliable subtraction.")
    sub["snr"] = float(np.clip((math.log(max(q["snr"], 1e-3)) - math.log(cfg["snr_bad"])) / (math.log(cfg["snr_good"]) - math.log(cfg["snr_bad"])), 0, 1))
    if q["snr"] < cfg["snr_good"]:
        reasons.append(f"Low contrast-to-noise ratio ({q['snr']:.1f}).")
    if q["snr"] < cfg["snr_bad"]:
        hard.append("Contrast-to-noise ratio too low.")
    # Passage: the REFERENCE territory must complete its passage (acquisition long enough); the affected territory may
    # wash out late (that delay is the finding) but its peak must lie inside the window so timing is not censored.
    wref, peak_ok = 0.0, False
    if tp:
        aff = tp["affected_side"]; ref = "right" if aff == "left" else "left"
        wref = tp["features"][ref]["WO"] if tp["features"][ref]["WO"] is not None else 0.0
        ta, tend = tp["features"][aff]["TTP"], float(t[-1]) if n else 0.0
        peak_ok = ta is not None and ta <= tend - 2 * med
    sub["passage"] = float(np.clip((wref - 0.1) / (cfg["min_washout"] - 0.1 + 1e-9), 0, 1))
    if wref < cfg["min_washout"]:
        reasons.append("Incomplete contrast passage in the reference territory: the acquisition ends before wash-out.")
        if wref < cfg["min_washout"] * 0.5:
            hard.append("Acquisition too short: contrast has not passed through the reference territory.")
    if tp and not peak_ok:
        hard.append("Peak opacification of the affected territory is not inside the acquisition window (timing censored).")
    vf_ok = cfg["vessel_fraction"][0] <= q["vessel_fraction"] <= cfg["vessel_fraction"][1]
    sub["segment"] = float(np.clip((q["seg_stability_dice"] - 0.5) / 0.4, 0, 1)) * (1.0 if vf_ok else 0.3)
    if q["seg_stability_dice"] < 0.7:
        reasons.append(f"Vessel segmentation is unstable (stability Dice {q['seg_stability_dice']:.2f}).")
    if not vf_ok:
        reasons.append(f"Implausible vessel extent ({100 * q['vessel_fraction']:.1f} % of the image).")
    # OOD: Mahalanobis distance of global descriptors to development distribution
    mu, icov = np.array(cfg["ood_mean"]), np.array(cfg["ood_icov"])
    d = descriptors(q) - mu
    md = float(math.sqrt(max(d @ icov @ d, 0)))
    sub["ood"] = float(np.clip(1 - (md - cfg["ood_ok"]) / (cfg["ood_max"] - cfg["ood_ok"]), 0, 1))
    if md > cfg["ood_max"]:
        hard.append("Input does not resemble a cerebral DSA run seen during development (out-of-distribution).")
    elif md > cfg["ood_ok"]:
        reasons.append("Input is unusual compared with development data.")
    if ref_ok is not None:
        sub["reference"] = 1.0 if ref_ok else 0.0
        if not ref_ok:
            hard.extend(ref_reasons)
    if tp is not None and tp["tpai"] is None:
        hard.append("Temporal features could not be computed for both territories.")
    out = _finish(sub, reasons, hard, cfg)
    out["ood_distance"] = md
    return out


def _finish(sub, reasons, hard, cfg):
    tot = sum(WEIGHTS[k] for k in sub) or 1.0
    score = 100 * math.exp(sum(WEIGHTS[k] * math.log(max(v, 1e-3)) for k, v in sub.items()) / tot) if sub else 0.0
    if hard:
        score = min(score, 39.0)
    abstain = bool(hard) or score < cfg["reliability_threshold"]
    if not hard and abstain:
        hard = [f"Overall data reliability {score:.0f}/100 is below the issuing threshold ({cfg['reliability_threshold']})."]
    return {"reliability": round(float(score), 1), "subscores": {k: round(float(v), 3) for k, v in sub.items()},
            "abstain": abstain, "abstain_reasons": hard, "warnings": reasons}
