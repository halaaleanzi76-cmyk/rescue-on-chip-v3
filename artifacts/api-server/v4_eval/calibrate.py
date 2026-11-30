"""Stage 2 on the DEVELOPMENT set only: choose TPAI weights/threshold, OOD statistics, reliability threshold, and the
thresholds of the simple baselines. Writes the FROZEN v4/config.json + docs/v4/evidence/calibration.json.

Rules: the TEST and BLIND sets are not read here.
Run:  python -m v4_eval.calibrate
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from v4 import analyze, guardrail, tpai

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "docs" / "v4" / "evidence" / "cache"
CFG = Path(__file__).resolve().parents[1] / "v4" / "config.json"
COMPS = ["d1_ttp", "d2_arrival", "d3_auc", "d4_washin", "d5_mtt"]


def youden(scores, labels):
    s, y = np.asarray(scores, float), np.asarray(labels, bool)
    best = (0.0, None)
    for thr in np.unique(s):
        j = (s[y] >= thr).mean() + (s[~y] < thr).mean() - 1
        if j > best[0]:
            best = (float(j), float(thr))
    return best


def auroc(scores, labels):
    s, y = np.asarray(scores, float), np.asarray(labels, bool)
    pos, neg = s[y], s[~y]
    if not len(pos) or not len(neg):
        return float("nan")
    return float((np.sum(pos[:, None] > neg[None]) + 0.5 * np.sum(pos[:, None] == neg[None])) / (len(pos) * len(neg)))


def outcomes(cases, cfg, use_guardrail=True):
    return [analyze.decide([], c["times_in"], c["ext"], cfg, None, use_guardrail) for c in cases]


def risk_cov(cases, outs):
    issued = [(c, o) for c, o in zip(cases, outs) if o["outcome"] != "ABSTAIN"]
    wrong = sum(1 for c, o in issued if c["expected"] == "ABSTAIN" or o["outcome"] != c["expected"])
    n = len(cases)
    return {"coverage": len(issued) / n, "selective_risk": (wrong / len(issued)) if issued else 0.0, "confident_incorrect_rate": wrong / n}


def main():
    dev = json.loads((CACHE / "dev.json").read_text(encoding="utf-8"))
    hard = json.loads((CACHE / "devhard.json").read_text(encoding="utf-8")) if (CACHE / "devhard.json").exists() else []
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    cfg["tpai_weights"] = {k: 1.0 for k in COMPS}
    clean = [c for c in dev if c["category"] in ("clean_normal", "clean_impaired") and c["ext"]["ok"]]
    weight_set = clean + [c for c in hard if c["ext"]["ok"]]          # weights/threshold: easy + hard development data
    labels = [c["expected"] == "POSITIVE" for c in weight_set]
    # 1. TPAI component effect sizes (Cohen's d) on development data -> weights
    comps = {k: [] for k in COMPS}
    for c in weight_set:
        tp = tpai.compute(np.array(c["ext"]["times"]), c["ext"]["curves"], cfg)
        for k in COMPS:
            comps[k].append(tp["components"][k] if tp["components"][k] is not None else np.nan)
    eff = {}
    for k in COMPS:
        v = np.array(comps[k]); y = np.array(labels)
        a, b = v[y & ~np.isnan(v)], v[~y & ~np.isnan(v)]
        sp = math.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2)) if len(a) > 1 and len(b) > 1 else 1
        eff[k] = float((a.mean() - b.mean()) / (sp + 1e-12))
    w = {k: max(eff[k], 0.0) for k in COMPS}
    tot = sum(w.values()) or 1.0
    cfg["tpai_weights"] = {k: round(w[k] / tot, 4) for k in COMPS}
    tp_scores = [tpai.compute(np.array(c["ext"]["times"]), c["ext"]["curves"], cfg)["tpai"] for c in weight_set]
    tp_scores = [s if s is not None else 0.0 for s in tp_scores]
    j, thr = youden(tp_scores, labels)
    cfg["tpai_threshold"] = round(thr, 4)
    # simple baselines (same development data)
    base = {}
    for key in ("delta_ttp_s", "delta_arrival_s", "log_auc_ratio", "delta_mtt_s"):
        vals = [tpai.simple_metrics(np.array(c["ext"]["times"]), c["ext"]["curves"])[key] for c in weight_set]
        vals = [v if v is not None else 0.0 for v in vals]
        jj, tt = youden(vals, labels)
        base[key] = {"threshold": tt, "youden_j_dev": jj, "auroc_dev": auroc(vals, labels)}
    # 2. OOD statistics from clean development cases
    D = np.array([guardrail.descriptors(c["ext"]["quality"]) for c in clean])
    mu = D.mean(0); cov = np.cov(D.T) + np.eye(D.shape[1]) * 1e-4
    icov = np.linalg.inv(cov)
    md = np.sqrt(np.einsum("ij,jk,ik->i", D - mu, icov, D - mu))
    cfg["ood_mean"], cfg["ood_icov"] = mu.tolist(), icov.tolist()
    cfg["ood_ok"] = round(float(np.percentile(md, 99)), 3)
    cfg["ood_max"] = round(float(2.0 * np.percentile(md, 99)), 3)
    # 3. reliability threshold: maximise coverage subject to selective risk <= 5 % on the full development set
    grid = []
    for rt in range(30, 91, 5):
        c2 = copy.deepcopy(cfg); c2["reliability_threshold"] = rt
        r = risk_cov(dev + hard, outcomes(dev + hard, c2))
        grid.append({"reliability_threshold": rt, **r})
    ok = [g for g in grid if g["selective_risk"] <= 0.05]
    pick = max(ok, key=lambda g: g["coverage"]) if ok else min(grid, key=lambda g: g["selective_risk"])
    cfg["reliability_threshold"] = pick["reliability_threshold"]
    cfg["version"] = "v4-frozen-3"
    cfg["status"] = "FROZEN — calibrated on development data only (synthetic seeds 10000–19999 + 20000–29999); test2/blind not used"
    cfg["baseline_thresholds"] = {k: v["threshold"] for k, v in base.items()}
    CFG.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    sha = hashlib.sha256(CFG.read_bytes()).hexdigest()
    report = {"config_sha256": sha, "n_dev_cases": len(dev), "n_dev_clean": len(clean), "cohens_d": eff,
              "weights": cfg["tpai_weights"], "tpai_threshold": cfg["tpai_threshold"], "tpai_youden_j_dev": j,
              "tpai_auroc_dev": auroc(tp_scores, labels), "baselines_dev": base, "ood": {"ok": cfg["ood_ok"], "max": cfg["ood_max"]},
              "reliability_grid_dev": grid, "reliability_threshold": cfg["reliability_threshold"]}
    (ROOT / "docs" / "v4" / "evidence" / "calibration.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("config_sha256", "weights", "tpai_threshold", "tpai_auroc_dev", "reliability_threshold")}, indent=1))
    print("baselines dev AUROC:", {k: round(v["auroc_dev"], 3) for k, v in base.items()})
    print("reliability grid:", [(g["reliability_threshold"], round(g["coverage"], 2), round(g["selective_risk"], 3)) for g in grid])


if __name__ == "__main__":
    main()
