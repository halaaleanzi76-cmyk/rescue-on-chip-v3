"""Rescue-on-Chip V4 orchestrator: input -> Engine 1 -> Engine 2 -> Engine 3 -> colour decision. Research Use Only.

Colour logic
  GRAY   abstain (insufficient / unreliable data)  OR  impairment suspected with mechanism indeterminate
         ("Perfusion impairment suspected — mechanism indeterminate" is shown explicitly; the abnormality is not hidden)
  GREEN  issued result, TPAI below the development-set threshold
  RED    impairment suspected AND independent evidence supports a vessel-associated mechanism
  YELLOW impairment suspected AND independent evidence supports a blood-associated mechanism
DSA alone is never used to assign RED or YELLOW. Independent evidence = measurements outside the angiogram
(e.g. a Rescue-on-Chip crossover assay or a measured relative blood viscosity), supplied explicitly by the user.

`decide()` is the single decision function used by the API, the calibration and the evaluation scripts.
"""
from __future__ import annotations

import time

import numpy as np

from v4 import guardrail, io_seq, tpai, vision


def mechanism_from_evidence(ev: dict | None, cfg: dict) -> dict:
    """Mechanism hypothesis from INDEPENDENT (non-DSA) evidence only."""
    if not ev or (ev.get("relative_blood_viscosity") is None and ev.get("crossover_recovery_ratio") is None):
        return {"hypothesis": "indeterminate", "supported": False,
                "reason": "No independent evidence supplied. DSA timing alone cannot separate blood-associated from vessel-associated mechanisms (see identifiability report)."}
    rv = ev.get("relative_blood_viscosity")          # measured, 1.0 = normal
    xr = ev.get("crossover_recovery_ratio")          # flow with reference fluid / flow with patient blood on the same chip
    blood = (rv is not None and rv >= cfg["mech_viscosity_min"]) and (xr is None or xr >= cfg["mech_crossover_min"])
    vessel = (rv is not None and rv < cfg["mech_viscosity_normal_max"]) and (xr is not None and xr < cfg["mech_crossover_vessel_max"])
    if blood and not vessel:
        return {"hypothesis": "blood-associated", "supported": True,
                "reason": f"Independent evidence: relative viscosity {rv:.2f}" + (f", crossover recovery {xr:.2f}" if xr is not None else "") + "."}
    if vessel and not blood:
        return {"hypothesis": "vessel-associated", "supported": True,
                "reason": f"Independent evidence: normal viscosity {rv:.2f} and no recovery with reference fluid ({xr:.2f})."}
    return {"hypothesis": "indeterminate", "supported": False, "reason": "Independent evidence is incomplete or contradictory."}


def decide(issues, times, ext: dict, cfg: dict, evidence: dict | None = None, use_guardrail: bool = True) -> dict:
    tp, ref_ok, ref_reasons = None, None, []
    if ext.get("ok"):
        t = np.array(ext["times"])
        tp = tpai.compute(t, ext["curves"], cfg)
        ref_ok, ref_reasons = tpai.reference_validity(t, ext["curves"], tp["affected_side"], ext["quality"], cfg)
    g = guardrail.evaluate(issues, ext.get("times", times), ext, tp, ref_ok, ref_reasons, cfg)
    mech = mechanism_from_evidence(evidence, cfg)
    abstain = g["abstain"] if use_guardrail else (tp is None or tp["tpai"] is None)
    if abstain:
        color, headline, finding = "GRAY", "Insufficient data — no result issued", "not assessed"
    elif tp["tpai"] < cfg["tpai_threshold"]:
        color, headline, finding = "GREEN", "No substantial perfusion-related abnormality detected", "no substantial asymmetry"
    else:
        finding = "perfusion impairment suspected"
        if mech["supported"] and mech["hypothesis"] == "vessel-associated":
            color, headline = "RED", "Perfusion impairment suspected — vessel-associated hypothesis supported"
        elif mech["supported"] and mech["hypothesis"] == "blood-associated":
            color, headline = "YELLOW", "Perfusion impairment suspected — blood-associated hypothesis supported"
        else:
            color, headline = "GRAY", "Perfusion impairment suspected — mechanism indeterminate"
    q_rel = None
    if tp and tp["tpai"] is not None:
        fa = tp["features"][tp["affected_side"]]; fr = tp["features"]["right" if tp["affected_side"] == "left" else "left"]
        if fa["MTT"] and fr["MTT"] and fa["MTT"] > 0:
            q_rel = float(min(1.0, fr["MTT"] / fa["MTT"]))
    return {
        "color": color, "headline": headline, "imaging_finding": finding,
        "outcome": "ABSTAIN" if abstain else ("NEGATIVE" if finding == "no substantial asymmetry" else "POSITIVE"),
        "tpai": None if not tp else tp["tpai"], "tpai_threshold": cfg["tpai_threshold"],
        "affected_territory": (tp["affected_side"] if (tp and finding == "perfusion impairment suspected") else None),
        "reliability": g["reliability"], "reliability_subscores": g["subscores"], "abstain": abstain,
        "abstain_reasons": g["abstain_reasons"] if abstain else [], "warnings": g["warnings"],
        "mechanism": mech, "estimated_relative_flow": q_rel,
        "tpai_detail": tp and {k: tp[k] for k in ("components", "missing", "features", "weights", "affected_side")},
        "simple_metrics": tpai.simple_metrics(np.array(ext["times"]), ext["curves"]) if ext.get("ok") else None,
        "ood_distance": g.get("ood_distance"), "config_version": cfg["version"], "research_use_only": True,
    }


def run(seq: io_seq.Sequence, evidence: dict | None = None, cfg: dict | None = None):
    cfg = cfg or tpai.load_config()
    t0 = time.perf_counter()
    ext = vision.extract(seq.frames, seq.times, presubtracted=bool(seq.metadata.get("presubtracted", False)))
    t1 = time.perf_counter()
    out = decide(seq.issues, seq.times, ext, cfg, evidence)
    t2 = time.perf_counter()
    out.update({
        "curves": ext.get("curves"), "times": ext.get("times"), "quality": ext.get("quality"),
        "timing_ms": {"extraction": round(1000 * (t1 - t0), 1), "indices_guardrail": round(1000 * (t2 - t1), 1),
                      "total_compute": round(1000 * (t2 - t0), 1)},
        "input": {"source": seq.source, "frames": int(seq.frames.shape[0]), "size": list(seq.frames.shape[1:]),
                  "metadata": {k: v for k, v in seq.metadata.items() if k != "names"}},
    })
    return out, ext
