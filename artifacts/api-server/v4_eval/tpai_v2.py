"""TPAI v2 — learned component weights (pre-registered: docs/v4/TPAI_V2_PREREGISTRATION.md, commit d31e5e9). SYNTHETIC.

    python -m v4_eval.tpai_v2 freeze   # fit on dev / devhard / dev3 caches only; refuses if already frozen
    python -m v4_eval.tpai_v2 make4    # generate TEST-4 (seeds 80000+); refuses unless frozen
    python -m v4_eval.tpai_v2 test     # score TEST-4 once; refuses if already scored
"""
import dataclasses
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from v4 import tpai
from v4_eval import synth_sets

ROOT = Path(__file__).resolve().parents[3]
EV = ROOT / "docs" / "v4" / "evidence"
CACHES = [EV / "cache" / "dev.json", EV / "cache" / "devhard.json", ROOT / "docs" / "v5_answer" / "cache" / "dev3.json"]
TEST4 = EV / "cache" / "test4.json"
MODEL = Path(__file__).resolve().parents[1] / "v4" / "tpai_v2.json"
RES = EV / "tpai_v2_test4_results.json"
COMPS = ["d1_ttp", "d2_arrival", "d3_auc", "d4_washin", "d5_mtt"]


def rows(path):
    out = []
    for c in json.loads(Path(path).read_text(encoding="utf-8")):
        if c["expected"] not in ("POSITIVE", "NEGATIVE") or not c["ext"].get("ok"):
            continue
        t = np.array(c["ext"]["times"])
        comp = tpai.compute(t, c["ext"]["curves"])
        sm = tpai.simple_metrics(t, c["ext"]["curves"])
        out.append({"y": int(c["truth"]["impaired"]), "comps": [comp["components"].get(k) for k in COMPS],
                    "v1": comp["tpai"], "darr": sm.get("delta_arrival_s"), "cat": c["category"], "seed": c["seed"]})
    return out


def X(rs, med):
    a = np.array([[np.nan if v is None else v for v in r["comps"]] for r in rs], float)
    for j in range(a.shape[1]):
        a[np.isnan(a[:, j]), j] = med[j]
    return a


def score(m, rs):
    z = (X(rs, m["median"]) - np.array(m["mean"])) / np.array(m["sd"])
    return 1 / (1 + np.exp(-(z @ np.array(m["coef"]) + m["intercept"])))


def auroc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, int)
    p, n = s[y == 1], s[y == 0]
    return float(((p[:, None] > n).sum() + 0.5 * (p[:, None] == n).sum()) / (len(p) * len(n)))


def freeze():
    from sklearn.linear_model import LogisticRegression
    if MODEL.exists():
        sys.exit("Already frozen.")
    rs = [r for p in CACHES for r in rows(p)]
    raw = np.array([[np.nan if v is None else v for v in r["comps"]] for r in rs], float)
    med = np.nanmedian(raw, 0).tolist()
    A = X(rs, med); mu, sd = A.mean(0), A.std(0) + 1e-12; y = np.array([r["y"] for r in rs])
    lr = LogisticRegression(C=1.0, class_weight="balanced", max_iter=5000).fit((A - mu) / sd, y)
    m = {"components": COMPS, "median": med, "mean": mu.tolist(), "sd": sd.tolist(), "coef": lr.coef_[0].tolist(),
         "intercept": float(lr.intercept_[0]), "n_dev": len(rs), "n_dev_impaired": int(y.sum()),
         "preregistration": "docs/v4/TPAI_V2_PREREGISTRATION.md (d31e5e9)"}
    m["dev_auroc_in_sample"] = auroc(score(m, rs), y)
    m["sha256"] = hashlib.sha256(json.dumps({k: v for k, v in m.items()}, sort_keys=True).encode()).hexdigest()
    MODEL.write_text(json.dumps(m, indent=1), encoding="utf-8")
    print(json.dumps(m, indent=1))


def make4():
    assert MODEL.exists(), "freeze TPAI v2 first"
    if TEST4.exists():
        sys.exit("TEST-4 already generated.")
    items = [(cat, exp, dataclasses.replace(spec, seed=80000 + k)) for k, (cat, exp, spec) in enumerate(synth_sets.specs("test2"))]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=int(os.environ.get("T4_WORKERS", "2"))) as ex:
        res = list(ex.map(synth_sets._run, items, chunksize=2))
    TEST4.write_text(json.dumps(res), encoding="utf-8")
    print("TEST-4", len(res), "cases", round(time.time() - t0), "s")


def test():
    if RES.exists():
        sys.exit("TEST-4 already scored once.")
    m = json.loads(MODEL.read_text(encoding="utf-8"))
    sha = m.pop("sha256")
    assert hashlib.sha256(json.dumps(m, sort_keys=True).encode()).hexdigest() == sha, "model changed after freeze"
    rs = rows(TEST4)
    y = np.array([r["y"] for r in rs]); v2 = score(m, rs)
    v1 = np.array([r["v1"] if r["v1"] is not None else 0.0 for r in rs])
    da = np.array([abs(r["darr"]) if r["darr"] is not None else 0.0 for r in rs])
    rng = np.random.default_rng(3); diff, diff1 = [], []
    for _ in range(2000):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() == y[i].max():
            continue
        diff.append(auroc(v2[i], y[i]) - auroc(da[i], y[i])); diff1.append(auroc(v2[i], y[i]) - auroc(v1[i], y[i]))
    ci = [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))]
    ci1 = [float(np.percentile(diff1, 2.5)), float(np.percentile(diff1, 97.5))]
    verdict = "SUPERIOR" if ci[0] > 0 else "NON-INFERIOR" if ci[0] > -0.01 else "INFERIOR / NOT SHOWN"
    res = {"n": len(rs), "n_impaired": int(y.sum()), "auroc_tpai_v2": auroc(v2, y), "auroc_tpai_v1": auroc(v1, y),
           "auroc_delta_arrival": auroc(da, y), "diff_v2_minus_darr_ci95": ci, "verdict_vs_delta_arrival": verdict,
           "diff_v2_minus_v1_ci95": ci1, "model_sha256": sha, "synthetic": True}
    RES.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"freeze": freeze, "make4": make4, "test": test}[sys.argv[1]]()
