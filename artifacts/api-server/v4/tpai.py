"""Engine 2 — Temporal Perfusion Asymmetry Index (TPAI), a reproducible research index in [0, 1].

For each territory curve c(t) (baseline-subtracted DSA signal, vessel + parenchyma combined) we compute:
  P    peak value                         TTP  time to peak (parabolic sub-frame interpolation)
  AT   arrival time (first crossing of 0.1 P, linear interpolation)
  WIS  wash-in slope = max dc/dt          AUC  area under c over the acquired window (trapezoid)
  MTT  first-moment transit proxy = int t c dt / int c dt - AT
  WO   wash-out completeness = 1 - c(t_end) / P
Asymmetry components (affected A vs reference R; the later-peaking side is A):
  d1 = |TTP_A - TTP_R| / 2 s      d2 = |AT_A - AT_R| / 1 s     d3 = |ln(AUC_A / AUC_R)| / ln 2
  d4 = |ln(WIS_A / WIS_R)| / ln 2  d5 = |MTT_A - MTT_R| / 2 s
  TPAI = 1 - exp(-(sum_i w_i d_i) / sum_i w_i)        (weights w from config, chosen on development data only)
Missing data: a component is missing if a feature is undefined (no peak / flat curve). If more than 2 of 5 are missing,
TPAI is undefined (the guardrail abstains); otherwise weights are renormalised over the available components.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

CONFIG = Path(__file__).resolve().parent / "config.json"
SCALES = {"d1_ttp": 2.0, "d2_arrival": 1.0, "d3_auc": math.log(2), "d4_washin": math.log(2), "d5_mtt": 2.0}


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def features(t: np.ndarray, c: np.ndarray) -> dict:
    t, c = np.asarray(t, float), np.asarray(c, float)
    if c.size >= 5:                       # temporal smoothing (sigma = 1 frame) — added after Experiment B finding B2
        from scipy.ndimage import gaussian_filter1d
        c = gaussian_filter1d(c, 1.0, mode="nearest")
    c = c - np.median(c[:2])
    P = float(c.max()) if c.size else 0.0
    out = {"P": P, "TTP": None, "AT": None, "WIS": None, "AUC": None, "MTT": None, "WO": None}
    if c.size < 4 or P <= 0:
        return out
    k = int(np.argmax(c))
    if 0 < k < len(c) - 1:
        y0, y1, y2 = c[k - 1], c[k], c[k + 1]
        den = y0 - 2 * y1 + y2
        off = 0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0
        out["TTP"] = float(t[k] + np.clip(off, -1, 1) * np.median(np.diff(t)))
    else:
        out["TTP"] = float(t[k])
    above = np.flatnonzero(c >= 0.1 * P)
    if above.size:
        j = above[0]
        out["AT"] = float(t[j] if j == 0 else t[j - 1] + (0.1 * P - c[j - 1]) / (c[j] - c[j - 1] + 1e-12) * (t[j] - t[j - 1]))
    out["WIS"] = float(np.max(np.diff(c) / np.diff(t)))
    cp = np.clip(c, 0, None)
    area = float(np.trapezoid(cp, t))
    out["AUC"] = area
    if area > 0 and out["AT"] is not None:
        out["MTT"] = float(np.trapezoid(t * cp, t) / area - out["AT"])
    out["WO"] = float(1 - c[-1] / P)
    return out


def territory_curve(curves: dict, side: str) -> np.ndarray:
    v, p = np.array(curves[side]["vessel"]), np.array(curves[side]["parenchyma"])
    return v + 2.0 * p                      # parenchymal phase weighted up: it carries the microvascular information


def compute(t, curves: dict, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    w = cfg["tpai_weights"]
    fl, fr = features(t, territory_curve(curves, "left")), features(t, territory_curve(curves, "right"))
    # affected = later time-to-peak (ties: lower AUC)
    if fl["TTP"] is not None and fr["TTP"] is not None and abs(fl["TTP"] - fr["TTP"]) > 1e-9:
        aff = "left" if fl["TTP"] > fr["TTP"] else "right"
    else:
        aff = "left" if (fl["AUC"] or 0) < (fr["AUC"] or 0) else "right"
    A, R = (fl, fr) if aff == "left" else (fr, fl)
    comps = {}
    def ok(*xs): return all(x is not None and np.isfinite(x) for x in xs)
    comps["d1_ttp"] = abs(A["TTP"] - R["TTP"]) / SCALES["d1_ttp"] if ok(A["TTP"], R["TTP"]) else None
    comps["d2_arrival"] = abs(A["AT"] - R["AT"]) / SCALES["d2_arrival"] if ok(A["AT"], R["AT"]) else None
    comps["d3_auc"] = abs(math.log(A["AUC"] / R["AUC"])) / SCALES["d3_auc"] if ok(A["AUC"], R["AUC"]) and A["AUC"] > 0 and R["AUC"] > 0 else None
    comps["d4_washin"] = abs(math.log(A["WIS"] / R["WIS"])) / SCALES["d4_washin"] if ok(A["WIS"], R["WIS"]) and A["WIS"] > 0 and R["WIS"] > 0 else None
    comps["d5_mtt"] = abs(A["MTT"] - R["MTT"]) / SCALES["d5_mtt"] if ok(A["MTT"], R["MTT"]) else None
    avail = {k: v for k, v in comps.items() if v is not None}
    missing = [k for k, v in comps.items() if v is None]
    value = None
    if len(missing) <= 2 and sum(w[k] for k in avail) > 0:
        s = sum(w[k] * v for k, v in avail.items()) / sum(w[k] for k in avail)
        value = float(1 - math.exp(-s))
    return {"tpai": value, "affected_side": aff, "components": comps, "missing": missing,
            "features": {"left": fl, "right": fr}, "weights": w}


def reference_validity(t, curves: dict, aff: str, q: dict, cfg: dict | None = None) -> tuple[bool, list[str]]:
    """Is the contralateral territory a usable reference? (No valid reference => abstain; no unvalidated fallback.)"""
    cfg = cfg or load_config()
    ref = "right" if aff == "left" else "left"
    reasons = []
    fr = features(t, territory_curve(curves, ref)); fa = features(t, territory_curve(curves, aff))
    noise = q.get("noise_sd", 1.0) + 1e-9
    # Both territories must be opacified: a non-filling territory (occlusion, one-sided injection) has no valid
    # comparison and is not a no-reflow pattern (fix for Experiment B finding B1).
    if min(fr["P"], fa["P"]) / noise < cfg["ref_min_snr"] or fr["TTP"] is None or fa["TTP"] is None:
        reasons.append("One territory is not adequately opacified (contralateral filling absent, too faint, or non-filling territory); no valid comparison.")
    va, vr = curves[aff]["vessel_px"], curves[ref]["vessel_px"]
    ratio = (va + 1) / (vr + 1)
    if not (cfg["ref_area_ratio"][0] <= ratio <= cfg["ref_area_ratio"][1]):
        reasons.append(f"Vessel extent differs too much between territories (ratio {ratio:.2f}); sides are not comparable.")
    if fr["WO"] is not None and fr["WO"] < cfg["min_washout"]:
        reasons.append("Contrast has not washed out of the reference territory within the acquisition.")
    return len(reasons) == 0, reasons


def simple_metrics(t, curves: dict) -> dict:
    """Simpler single-feature baselines for comparison with TPAI."""
    fl, fr = features(t, territory_curve(curves, "left")), features(t, territory_curve(curves, "right"))
    g = lambda k: (abs(fl[k] - fr[k]) if fl[k] is not None and fr[k] is not None else None)
    lr = lambda k: (abs(math.log(fl[k] / fr[k])) if fl[k] and fr[k] and fl[k] > 0 and fr[k] > 0 else None)
    return {"delta_ttp_s": g("TTP"), "delta_arrival_s": g("AT"), "log_auc_ratio": lr("AUC"), "delta_mtt_s": g("MTT")}
