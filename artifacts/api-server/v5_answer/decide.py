"""Rescue-on-Chip V5-answer: always return a result, with an explicit confidence tier. Research Use Only.

V5-answer is a layer ON TOP of the frozen V4 pipeline. It never edits V4. Every output still contains the unchanged
V4 decision (`v4`), so the V4 abstention stays visible next to the V5 answer.

Output kinds
  ANSWER          the imaging finding (impairment likely / not likely) with a calibrated probability and a tier:
                    HIGH      the probability is far from 0.5 and the data are reliable
                    MODERATE  a usable answer, but with a lower expected accuracy (stated)
                    LOW       best estimate only; the limiting factors are listed and a repeat acquisition is advised
  INPUT_REPORT    the input itself does not contain the information (unreadable, too short, no valid reference
                  territory, not a cerebral DSA run). The result is a specific report of what is wrong and how to fix
                  it. No perfusion finding is invented.
The probability is calibrated on synthetic development data only. It is NOT a clinical probability.
Mechanism (blood- vs vessel-associated) is never inferred from DSA alone (unchanged from V4).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from v4 import analyze, tpai

CONFIG = Path(__file__).resolve().parent / "config.json"

# V4 hard stops that mean the input does not contain the answer (-> INPUT_REPORT). All other V4 abstention reasons
# (motion, missing frames, low contrast, low reliability score) lower the tier instead of withholding the answer.
INPUT_STOPS = {
    "frames": ("usable frames", "Acquire a longer run (at least 8 frames covering arterial to venous phase)."),
    "short": ("Acquisition too short", "Extend the acquisition until contrast has washed out of both hemispheres."),
    "censored": ("timing censored", "Extend the acquisition so the peak opacification of both territories is captured."),
    "reference": ("territory is not adequately opacified", "Bilateral comparison needs contralateral filling; use a bilateral injection or a one-sided analysis."),
    "extent": ("Vessel extent differs too much", "Check the projection and field of view; both hemispheres must be comparable."),
    "washout_ref": ("washed out of the reference", "Extend the acquisition until contrast has washed out of the reference territory."),
    "ood": ("out-of-distribution", "The input does not look like a cerebral DSA run; check the file and series selected."),
    "corrupted": ("corrupted frames", "Re-export the series; several frames are blank or corrupted."),
    "features": ("could not be computed", "Re-export the series; time-density curves could not be measured."),
    "extract": ("extraction", "Re-export the series; vessels could not be extracted."),
}

FEATURES = ["delta_arrival_s", "delta_ttp_s", "log_auc_ratio", "delta_mtt_s", "tpai"]


def load_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def feature_vector(ext: dict, cfg4: dict) -> tuple[np.ndarray | None, dict]:
    if not ext.get("ok"):
        return None, {}
    t = np.array(ext["times"])
    sm = tpai.simple_metrics(t, ext["curves"])
    tp = tpai.compute(t, ext["curves"], cfg4)
    raw = {**sm, "tpai": tp["tpai"]}
    if any(raw[k] is None for k in FEATURES):
        return None, raw
    return np.array([raw[k] for k in FEATURES], float), raw


def probability(x: np.ndarray, cfg: dict) -> float:
    z = (x - np.array(cfg["scaler_mean"])) / np.array(cfg["scaler_scale"])
    s = float(z @ np.array(cfg["coef"]) + cfg["intercept"])
    return 1 / (1 + math.exp(-s))


def _input_stops(v4: dict) -> list[tuple[str, str, str]]:
    """(key, V4 reason, fix) for every V4 abstention reason that is an input stop."""
    out = []
    if v4["outcome"] != "ABSTAIN":
        return out
    for r in v4["abstain_reasons"]:
        for key, (needle, fix) in INPUT_STOPS.items():
            if needle.lower() in r.lower():
                out.append((key, r, fix)); break
    return out


def _censored_delay(ext: dict, v4: dict) -> float | None:
    """Lower bound (s) on the affected-territory delay when its peak is after the acquisition window."""
    det = v4.get("tpai_detail") or {}
    if not det:
        return None
    aff = det["affected_side"]; ref = "right" if aff == "left" else "left"
    tr = det["features"][ref]["TTP"]
    t = ext["times"]
    return None if tr is None else float(t[-1] - tr)


TIER_ORDER = ["LOW", "MODERATE", "HIGH"]


def tier(p: float, reliability: float, cfg: dict, cap: str = "HIGH") -> str:
    margin = abs(p - 0.5)
    th = cfg["tiers"]
    if margin >= th["high_margin"] and reliability >= th["high_reliability"]:
        t = "HIGH"
    elif margin >= th["moderate_margin"] and reliability >= th["moderate_reliability"]:
        t = "MODERATE"
    else:
        t = "LOW"
    return TIER_ORDER[min(TIER_ORDER.index(t), TIER_ORDER.index(cap))]


def decide(issues, times, ext: dict, cfg4: dict, cfg: dict | None = None, evidence: dict | None = None) -> dict:
    cfg = cfg or load_config()
    v4 = analyze.decide(issues, times, ext, cfg4, evidence)
    v4_view = {"outcome": v4["outcome"], "color": v4["color"], "headline": v4["headline"],
               "abstain_reasons": v4["abstain_reasons"], "reliability": v4["reliability"], "config_version": v4["config_version"]}
    stops = _input_stops(v4)
    keys = {k for k, _, _ in stops}
    x, raw = feature_vector(ext, cfg4)
    q = ext.get("quality") or {}
    path, cap = "features", "HIGH"
    if v4["outcome"] == "ABSTAIN":
        cap = "MODERATE"                                   # any V4 stop reason: never HIGH
    if keys == {"censored"}:
        path, cap = "censored", "MODERATE"                 # reference passage complete, affected still filling
    elif keys == {"ood"} and cfg4["motion_ok_px"] < q.get("max_shift_px", 0) <= cfg["ood_motion_max_px"]:
        keys, cap = set(), "LOW"                           # descriptor shift explained by measured motion
    if path != "censored" and (keys or x is None):
        key, reason, fix = stops[0] if stops else ("features", "Time-density features could not be computed.", INPUT_STOPS["features"][1])
        if key == "ood" and any("Motion too large" in r for r in v4["abstain_reasons"]):
            reason = (f"Severe motion ({q.get('max_shift_px', 0):.0f} px) or a non-DSA input: the image no longer matches a "
                      "cerebral DSA run, so a perfusion finding would not be reliable.")
            fix = "Repeat the acquisition with head immobilisation; if motion was not present, check that the correct series was exported."
        return {"kind": "INPUT_REPORT", "finding": None, "probability": None, "tier": None,
                "headline": "Input does not contain the information needed for a perfusion finding",
                "problem": reason, "how_to_fix": fix, "all_reasons": v4["abstain_reasons"], "v4": v4_view,
                "mechanism": v4["mechanism"], "config_version": cfg["version"], "research_use_only": True}
    if path == "censored":
        lb = _censored_delay(ext, v4)
        if lb is None or lb < cfg["censored_min_delay_s"]:
            return {"kind": "INPUT_REPORT", "finding": None, "probability": None, "tier": None,
                    "headline": "Input does not contain the information needed for a perfusion finding",
                    "problem": stops[0][1], "how_to_fix": stops[0][2], "all_reasons": v4["abstain_reasons"], "v4": v4_view,
                    "mechanism": v4["mechanism"], "config_version": cfg["version"], "research_use_only": True}
        det = v4["tpai_detail"]
        hl = (f"Perfusion impairment likely — moderate confidence; affected territory still filling at the end of the run "
              f"(delay at least {lb:.1f} s versus the reference)")
        if not v4["mechanism"]["supported"]:
            hl += "; mechanism indeterminate from DSA alone"
        return {"kind": "ANSWER", "finding": "POSITIVE", "probability": None, "tier": "MODERATE", "basis": "censored_delay",
                "delay_lower_bound_s": round(lb, 2), "expected_accuracy_dev": cfg["censored_expected_accuracy"],
                "headline": hl, "limitations": [r for _, r, _ in stops] + v4["warnings"],
                "advice": "A longer acquisition would give the full delay.", "affected_territory": det["affected_side"],
                "features": raw, "v4": v4_view, "mechanism": v4["mechanism"], "config_version": cfg["version"], "research_use_only": True}
    p = probability(x, cfg)
    tr = tier(p, v4["reliability"], cfg, cap)
    positive = p >= 0.5
    limits = [r for r in (v4["abstain_reasons"] + v4["warnings"]) if "below the issuing threshold" not in r]
    exp_acc = cfg["tier_expected_accuracy"][tr]
    basis = "features"
    headline = ("Perfusion impairment likely" if positive else "No substantial perfusion asymmetry") + f" — {tr.lower()} confidence"
    if positive and not v4["mechanism"]["supported"]:
        headline += "; mechanism indeterminate from DSA alone"
    advice = {"HIGH": None,
              "MODERATE": "Interpret with the listed limitations.",
              "LOW": "Best estimate only. Repeat or improve the acquisition before relying on it."}[tr]
    return {"kind": "ANSWER", "finding": "POSITIVE" if positive else "NEGATIVE", "probability": round(p, 4), "tier": tr, "basis": basis, "tier_cap": cap,
            "expected_accuracy_dev": exp_acc, "headline": headline, "limitations": limits, "advice": advice,
            "affected_territory": (v4["tpai_detail"] or {}).get("affected_side") if positive else None,
            "features": raw, "v4": v4_view, "mechanism": v4["mechanism"], "config_version": cfg["version"],
            "research_use_only": True}


def run(seq, evidence: dict | None = None):
    """Full pipeline: frozen V4 run (unchanged) + V5-answer layer on the same extraction."""
    out4, ext = analyze.run(seq, evidence)
    cfg4 = tpai.load_config()
    v5 = decide(seq.issues, seq.times, ext, cfg4, evidence=evidence)
    return v5, out4, ext
