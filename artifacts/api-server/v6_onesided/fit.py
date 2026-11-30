"""V6: select model by cluster-grouped CV on development data, freeze, score TEST once.
Pre-registered: docs/v6/00_V6_PREREGISTRATION.md

    python -m v6_onesided.fit cv       # development only: CV AUROC for every candidate (repeatable)
    python -m v6_onesided.fit freeze   # pick by the pre-registered rule, fit on all development runs, write frozen/
    python -m v6_onesided.fit test     # requires frozen/ and test_features.jsonl; scores ONCE -> docs/v6/evidence/test_results.json
"""
from __future__ import annotations

import hashlib
import json
import pickle
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from v5_amticis import fit as v5fit
from v6_onesided import features as F

EV = F.EV
FROZEN = F.FROZEN
POOR = {"T0", "T1", "T2A"}
FEATS = ["view_S", "vessel_frac", "skeleton_density", "endpoint_density", "hull_frac", "vessel_top_reach",
         "vessel_centroid_height", "blush2", "blush3", "blush5", "grid_min", "grid_mean", "grid_cv", "grid_empty",
         "upper_lower_vessel_ratio", "cov_peak", "cov_auc", "cov_late", "ttp_iqr", "ttp_late_frac", "paren_delay",
         "paren_art_auc", "cov_peak_after_art"]   # "frames" removed: acquisition length, not perfusion (shortcut risk)
CANDIDATES = {f"logistic_C{c}": ("logistic", c) for c in (0.01, 0.1, 1.0)}
CANDIDATES.update({f"gbt_d{d}_n{n}": ("gbt", (d, n)) for d in (2, 3) for n in (100, 300)})


def auroc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, int)
    p, n = s[y == 1], s[y == 0]
    if not len(p) or not len(n):
        return float("nan")
    return float((np.sum(p[:, None] > n[None]) + 0.5 * np.sum(p[:, None] == n[None])) / (len(p) * len(n)))


def cluster(case: str) -> int:
    return v5fit.cluster_of(int(case), v5fit.phases())


def load(path: Path, grades: dict | None = None):
    R = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in R:
        if grades is not None:
            r["grade"] = grades[r["file"]]
        r["y"] = int(r["grade"] in POOR)
        r["cl"] = cluster(r["case"])
    return R


def matrix(rows, med):
    X = np.array([[r.get(k) if r.get(k) is not None else np.nan for k in FEATS] for r in rows], float)
    for j in range(X.shape[1]):
        X[np.isnan(X[:, j]), j] = med[j]
    return X


def model(kind, p):
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(C=p, class_weight="balanced", max_iter=5000))
    return GradientBoostingClassifier(max_depth=p[0], n_estimators=p[1], learning_rate=0.05, subsample=0.8, random_state=0)


def dev_rows():
    R = [r for r in load(EV / "dev_features.jsonl") if r["status"] == "ok"]
    return R


def cv():
    R = dev_rows()
    y = np.array([r["y"] for r in R]); g = np.array([r["cl"] for r in R])
    res = {}
    for name, (kind, p) in CANDIDATES.items():
        scores = []
        for tr, va in GroupKFold(5).split(R, y, g):
            med = np.nanmedian(np.array([[R[i].get(k) if R[i].get(k) is not None else np.nan for k in FEATS] for i in tr], float), 0)
            m = model(kind, p).fit(matrix([R[i] for i in tr], med), y[tr])
            scores.append(auroc(m.predict_proba(matrix([R[i] for i in va], med))[:, 1], y[va]))
        res[name] = {"cv_auroc_mean": float(np.mean(scores)), "folds": [round(s, 3) for s in scores]}
    singles = {k: auroc([r.get(k) if r.get(k) is not None else np.nan for r in R], y) for k in FEATS}
    singles = {k: round(max(v, 1 - v), 3) for k, v in singles.items() if v == v}
    out = {"n_dev": len(R), "n_poor": int(y.sum()), "candidates": res, "single_feature_auroc_dev_unsigned": singles}
    (EV / "dev_cv.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return out


def freeze():
    if (FROZEN / "FROZEN_SHA256").exists():
        sys.exit("Already frozen; refusing to overwrite.")
    out = cv()
    best = max(out["candidates"].items(),
               key=lambda kv: (round(kv[1]["cv_auroc_mean"], 3), kv[0].startswith("logistic")))[0]
    kind, p = CANDIDATES[best]
    R = dev_rows()
    med = np.nanmedian(np.array([[r.get(k) if r.get(k) is not None else np.nan for k in FEATS] for r in R], float), 0)
    m = model(kind, p).fit(matrix(R, med), np.array([r["y"] for r in R]))
    FROZEN.mkdir(parents=True, exist_ok=True)
    (FROZEN / "model.pkl").write_bytes(pickle.dumps(m))
    meta = {"selected": best, "cv_auroc_mean": out["candidates"][best]["cv_auroc_mean"], "features": FEATS,
            "impute_median": med.tolist(), "model_pkl_sha256": hashlib.sha256((FROZEN / "model.pkl").read_bytes()).hexdigest(),
            "features_py_sha256": hashlib.sha256(Path(F.__file__).read_bytes()).hexdigest()}
    (FROZEN / "model.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    (FROZEN / "FROZEN_SHA256").write_text(hashlib.sha256((FROZEN / "model.json").read_bytes()).hexdigest() + "\n")
    print("FROZEN", json.dumps(meta, indent=1))


def boot(s, y, cl, n=2000, seed=7):
    s, y, cl = np.asarray(s, float), np.asarray(y, int), np.asarray(cl)
    u = np.unique(cl); rng = np.random.default_rng(seed); idx = {c: np.flatnonzero(cl == c) for c in u}
    st = []
    for _ in range(n):
        ii = np.concatenate([idx[c] for c in rng.choice(u, len(u))])
        a = auroc(s[ii], y[ii])
        if a == a:
            st.append(a)
    return [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))]


def verdict(n, n1, n0, a, ci):
    if n < 30 or n1 < 10 or n0 < 10:
        return "INCONCLUSIVE"
    if a >= 0.70 and ci[0] > 0.50:
        return "SUPPORTED"
    if ci[0] <= 0.50:
        return "NOT SUPPORTED"
    return "NEITHER RULE MET (reported as is)"


def test():
    outp = EV / "test_results.json"
    if outp.exists():
        sys.exit("TEST already scored once; refusing to re-score.")
    meta = json.loads((FROZEN / "model.json").read_text(encoding="utf-8"))
    assert hashlib.sha256((FROZEN / "model.json").read_bytes()).hexdigest() == (FROZEN / "FROZEN_SHA256").read_text().strip()
    assert hashlib.sha256((FROZEN / "model.pkl").read_bytes()).hexdigest() == meta["model_pkl_sha256"]
    assert hashlib.sha256(Path(F.__file__).read_bytes()).hexdigest() == meta["features_py_sha256"], "features.py changed after freeze"
    m = pickle.loads((FROZEN / "model.pkl").read_bytes())
    grades = {n: F.NAME.search(n).group(2) for n in zipfile.ZipFile(F.ZIP).namelist() if F.NAME.search(n)}
    R = load(EV / "test_features.jsonl", grades)
    med = np.array(meta["impute_median"])
    res = {"frozen_sha256": (FROZEN / "FROZEN_SHA256").read_text().strip(), "selected_model": meta["selected"],
           "dev_cv_auroc": meta["cv_auroc_mean"], "n_failed": sum(r["status"] != "ok" for r in R)}
    for label, view, keep in (("primary_S_poor_vs_good", "S", lambda r: True),
                              ("secondary_S_T2A_vs_T2Bplus", "S", lambda r: r["grade"] not in ("T0", "T1")),
                              ("secondary_C_poor_vs_good", "C", lambda r: True)):
        rows = [r for r in R if r["status"] == "ok" and r["view"] == view and keep(r)]
        y = np.array([int(r["grade"] in POOR) for r in rows]); cl = [r["cl"] for r in rows]
        s = m.predict_proba(matrix(rows, med))[:, 1] if rows else np.array([])
        a = auroc(s, y); ci = boot(s, y, cl) if rows else [None, None]
        res[label] = {"n": len(rows), "n_poor": int(y.sum()), "n_good": int(len(y) - y.sum()), "auroc": a, "ci95": ci,
                      "verdict": verdict(len(rows), int(y.sum()), int(len(y) - y.sum()), a, ci)}
    outp.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"cv": cv, "freeze": freeze, "test": test}[sys.argv[1]]()
