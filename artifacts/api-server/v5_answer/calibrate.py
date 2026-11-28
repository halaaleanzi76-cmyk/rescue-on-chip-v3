"""Calibrate V5-answer on DEVELOPMENT data only (V4 dev + devhard caches, plus dev3 if present). Never reads TEST-2,
the blind set or TEST-3.

1. Logistic regression (standardised features, L2, C = 1) on answerable dev cases -> probability of impairment.
2. Tier thresholds: grid search on dev.
     HIGH      largest coverage with error <= 2 %   (error = wrong finding, or any answer on an unanswerable case)
     MODERATE  largest additional coverage with error <= 10 % within the MODERATE band
3. Writes v5_answer/config.json and prints its SHA-256 (the freeze hash).

Run:  python -m v5_answer.calibrate [freeze-label]
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from v4 import tpai
from v5_answer import decide as D

ROOT = Path(__file__).resolve().parents[3]
V4C = ROOT / "docs" / "v4" / "evidence" / "cache"
V5C = ROOT / "docs" / "v5_answer" / "cache"
DEV_FILES = [V4C / "dev.json", V4C / "devhard.json", V5C / "dev3.json"]


def load_dev():
    cases = []
    for f in DEV_FILES:
        if f.exists():
            for c in json.loads(f.read_text(encoding="utf-8")):
                if c["expected"] != "ABSTAIN":          # label from generator truth (same correction as V4 evaluate)
                    c["expected"] = "POSITIVE" if c["truth"]["impaired"] else "NEGATIVE"
                cases.append(c)
    return cases


_BASE = {}


def outcomes(cases, cfg4, cfg):
    """decide() once per case (cached); tiers re-derived cheaply for each grid point."""
    rows = []
    for c in cases:
        k = (c["seed"], c["category"])
        if k not in _BASE:
            _BASE[k] = D.decide([], c["times_in"], c["ext"], cfg4, cfg)
        o = dict(_BASE[k])
        if o["kind"] == "ANSWER":
            if o.get("basis") == "features":
                o["tier"] = D.tier(o["probability"], o["v4"]["reliability"], cfg, o["tier_cap"])
        rows.append((c, o))
    return rows


def err_of(c, o):
    return c["expected"] == "ABSTAIN" or o["finding"] != c["expected"]


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else "v5-answer-frozen-1"
    cfg4 = tpai.load_config()
    cases = load_dev()
    X, y = [], []
    for c in cases:
        if c["expected"] == "ABSTAIN":
            continue
        x, _ = D.feature_vector(c["ext"], cfg4)
        if x is not None:
            X.append(x); y.append(c["expected"] == "POSITIVE")
    X, y = np.array(X), np.array(y)
    sc = StandardScaler().fit(X)
    lr = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(X), y)
    cfg = {"version": label,
           "status": ("FROZEN" if "frozen" in label else "DRAFT (not frozen; TEST-3 refuses to run on it)") + " — calibrated on synthetic development data only (V4 dev 10000+, devhard 20000+, dev3 30000+ if present); "
                     "TEST-2, blind and TEST-3 not used",
           "features": D.FEATURES, "scaler_mean": sc.mean_.tolist(), "scaler_scale": sc.scale_.tolist(),
           "coef": lr.coef_[0].tolist(), "intercept": float(lr.intercept_[0]),
           "tiers": {"high_margin": 0.45, "high_reliability": 30, "moderate_margin": 0.3, "moderate_reliability": 0},
           "tier_expected_accuracy": {"HIGH": None, "MODERATE": None, "LOW": None},
           "ood_motion_max_px": 20.0, "censored_min_delay_s": 0.5, "censored_expected_accuracy": None, "n_dev": len(cases), "n_dev_fit": int(len(y))}
    # grid search tiers
    best_h = None
    for hm in np.arange(0.30, 0.50, 0.01):
        for hr in range(0, 75, 5):
            cfg["tiers"].update(high_margin=float(hm), high_reliability=hr, moderate_margin=0.0, moderate_reliability=0)
            rows = [(c, o) for c, o in outcomes(cases, cfg4, cfg) if o["kind"] == "ANSWER"]
            hi = [(c, o) for c, o in rows if o["tier"] == "HIGH" and o.get("basis") == "features"]
            if not hi:
                continue
            e = sum(err_of(c, o) for c, o in hi) / len(hi)
            if e <= 0.02 and (best_h is None or len(hi) > best_h[0]):
                best_h = (len(hi), float(hm), hr, e)
    _, hm, hr, _ = best_h
    best_m = None
    for mm in np.arange(0.0, hm, 0.01):
        for mr in range(0, 75, 5):
            cfg["tiers"].update(high_margin=hm, high_reliability=hr, moderate_margin=float(mm), moderate_reliability=mr)
            rows = [(c, o) for c, o in outcomes(cases, cfg4, cfg) if o["kind"] == "ANSWER" and o["tier"] == "MODERATE" and o.get("basis") == "features"]
            if not rows:
                continue
            e = sum(err_of(c, o) for c, o in rows) / len(rows)
            if e <= 0.10 and (best_m is None or len(rows) > best_m[0]):
                best_m = (len(rows), float(mm), mr, e)
    if best_m:
        cfg["tiers"].update(moderate_margin=best_m[1], moderate_reliability=best_m[2])
    else:
        cfg["tiers"].update(moderate_margin=hm, moderate_reliability=hr)
    rows = outcomes(cases, cfg4, cfg)
    summary = {}
    for t in ("HIGH", "MODERATE", "LOW"):
        r = [(c, o) for c, o in rows if o["kind"] == "ANSWER" and o["tier"] == t and o.get("basis") == "features"]
        acc = (1 - sum(err_of(c, o) for c, o in r) / len(r)) if r else None
        cfg["tier_expected_accuracy"][t] = None if acc is None else round(acc, 3)
        summary[t] = {"n": len(r), "accuracy": acc}
    cz = [(c, o) for c, o in rows if o.get("basis") == "censored_delay"]
    cfg["censored_expected_accuracy"] = round(1 - sum(err_of(c, o) for c, o in cz) / len(cz), 3) if cz else None
    summary["censored_delay"] = {"n": len(cz), "accuracy": cfg["censored_expected_accuracy"],
                                 "on_unanswerable": sum(c["expected"] == "ABSTAIN" for c, _ in cz)}
    summary["INPUT_REPORT"] = {"n": sum(o["kind"] == "INPUT_REPORT" for _, o in rows),
                               "on_answerable": sum(o["kind"] == "INPUT_REPORT" and c["expected"] != "ABSTAIN" for c, o in rows)}
    D.CONFIG.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    sha = hashlib.sha256(D.CONFIG.read_bytes()).hexdigest()
    print(json.dumps({"tiers": cfg["tiers"], "dev_summary": summary, "sha256": sha}, indent=1, default=str))


if __name__ == "__main__":
    main()
