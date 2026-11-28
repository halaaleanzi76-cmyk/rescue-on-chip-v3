"""V5 fit-on-TRAIN, freeze, score TEST once (pre-registered: docs/v4/AMTICIS_V5_PREREGISTRATION.md).

    python -m v5_amticis.fit freeze     # fits on TRAIN only, saves + hashes model -> evidence/v5_model.json
    python -m v5_amticis.fit test       # refuses unless the frozen model exists; scores TEST once -> evidence/v5_results.json
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
EV = ROOT / "docs" / "v4" / "evidence"
FEAT = EV / "v5_features.jsonl"
MODEL = EV / "v5_model.json"
RES = EV / "v5_results.json"
F = ["blush_extent", "distal_vessel_ratio", "lateral_medial_ratio", "parenchymal_delay", "parenchymal_arterial_auc"]
POOR, GOOD = {"T0", "T1", "T2A"}, {"T2B", "T2C", "T3"}


SPLIT = Path(r"C:\Users\huawei\Downloads\rescue-on-chip-data\AmTICIS_download\train_val_split.json")
_PH = None


def phases():
    """case number -> phase ('before'/'middle'/'after'/None) for all frontal runs in the authors' split file."""
    global _PH
    if _PH is None:
        import re
        pat = re.compile(r"(\d{4})_T[0-3][ABC]?_C(?:#(before|middle|after))?_anon")
        d = json.loads(SPLIT.read_text(encoding="utf-8"))["CORONAL_VIEW"]
        _PH = {int(m.group(1)): m.group(2) for k in d for x in d[k] if (m := pat.search(x))}
    return _PH


def cluster_of(case: int, ph: dict) -> int:
    """Amendment 1: 'middle'/'after' joins case-1 if case-1 is 'before' or 'middle' (chained)."""
    c = case
    while ph.get(c) in ("middle", "after") and ph.get(c - 1) in ("before", "middle"):
        c -= 1
    return c


def cluster(r):
    return cluster_of(int(r["case"]), phases())


def load():
    R = [json.loads(l) for l in FEAT.read_text(encoding="utf-8").splitlines() if l.strip()]
    train_clusters = {cluster(r) for r in R if r["official_split"] == "train"}
    for r in R:
        r["set"] = "train" if (r["official_split"] == "train" or cluster(r) in train_clusters) else "test"
        r["y"] = 1 if r["grade"] in POOR else 0
    return R


def matrix(rows, med):
    X = np.array([[r.get(k) if r.get(k) is not None else np.nan for k in F] for r in rows], float)
    for j in range(len(F)):                      # missing -> TRAIN median (fixed at freeze)
        X[np.isnan(X[:, j]), j] = med[j]
    return X


def auroc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, int)
    p, n = s[y == 1], s[y == 0]
    if not len(p) or not len(n):
        return None
    return float(((p[:, None] > n[None]).sum() + 0.5 * (p[:, None] == n[None]).sum()) / (len(p) * len(n)))


def boot(s, y, cl, n=2000, seed=7):
    rng = np.random.default_rng(seed); s, y, cl = map(np.asarray, (s, y, cl))
    ids = np.unique(cl); idx = {c: np.flatnonzero(cl == c) for c in ids}; v = []
    for _ in range(n):
        t = np.concatenate([idx[c] for c in rng.choice(ids, len(ids))])
        a = auroc(s[t], y[t])
        if a is not None:
            v.append(a)
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def verdict(n, n1, n0, a, ci):
    if n < 30 or n1 < 10 or n0 < 10:
        return "INCONCLUSIVE"
    if a >= 0.70 and ci[0] > 0.50:
        return "SUPPORTED"
    if ci[0] <= 0.50 <= ci[1]:
        return "NOT SUPPORTED"
    return "NEITHER RULE MET (reported as is)"


def freeze():
    from sklearn.linear_model import LogisticRegression
    R = [r for r in load() if r["status"] == "ok"]
    tr = [r for r in R if r["set"] == "train"]
    med = [float(np.nanmedian([r[k] for r in tr if r.get(k) is not None])) for k in F]
    X = matrix(tr, med); y = np.array([r["y"] for r in tr])
    mu, sd = X.mean(0), X.std(0) + 1e-12
    m = LogisticRegression(C=1.0, class_weight="balanced", max_iter=1000).fit((X - mu) / sd, y)
    # single-feature directions fixed from TRAIN (sign so that higher score = poorer reperfusion)
    dirs = [1 if (auroc(X[:, j], y) or 0.5) >= 0.5 else -1 for j in range(len(F))]
    model = {"features": F, "train_median": med, "mean": mu.tolist(), "sd": sd.tolist(),
             "coef": m.coef_[0].tolist(), "intercept": float(m.intercept_[0]), "single_feature_direction": dirs,
             "n_train": len(tr), "n_train_poor": int(y.sum()),
             "train_auroc_in_sample": auroc(m.decision_function((X - mu) / sd), y)}
    body = json.dumps(model, sort_keys=True)
    model["sha256"] = hashlib.sha256(body.encode()).hexdigest()
    MODEL.write_text(json.dumps(model, indent=1), encoding="utf-8")
    print(json.dumps(model, indent=1))


def test():
    assert MODEL.exists(), "freeze first"
    if RES.exists():
        sys.exit("TEST already scored once; refusing to re-score (see v5_results.json).")
    m = json.loads(MODEL.read_text(encoding="utf-8"))
    sha = m.pop("sha256"); assert hashlib.sha256(json.dumps(m, sort_keys=True).encode()).hexdigest() == sha, "model changed"
    R = load()
    te_all = [r for r in R if r["set"] == "test"]
    te = [r for r in te_all if r["status"] == "ok"]
    X = matrix(te, m["train_median"]); Z = (X - np.array(m["mean"])) / np.array(m["sd"])
    score = Z @ np.array(m["coef"]) + m["intercept"]
    y = np.array([r["y"] for r in te]); cl = [cluster(r) for r in te]
    a = auroc(score, y); ci = boot(score, y, cl)
    res = {"model_sha256": sha, "n_test_runs": len(te_all), "n_failed": len(te_all) - len(te),
           "primary": {"n": len(te), "n_poor": int(y.sum()), "n_good": int(len(y) - y.sum()), "auroc": a, "ci95": ci,
                       "verdict": verdict(len(te), int(y.sum()), int(len(y) - y.sum()), a, ci)}}
    keep = np.array([r["grade"] not in ("T0", "T1") for r in te])
    a2 = auroc(score[keep], y[keep]); ci2 = boot(score[keep], y[keep], np.array(cl)[keep])
    res["secondary_T2A_vs_T2Bplus"] = {"n": int(keep.sum()), "n_poor": int(y[keep].sum()), "n_good": int(keep.sum() - y[keep].sum()),
                                       "auroc": a2, "ci95": ci2,
                                       "verdict": verdict(int(keep.sum()), int(y[keep].sum()), int(keep.sum() - y[keep].sum()), a2, ci2)}
    res["single_features"] = {}
    for j, k in enumerate(F):
        s = X[:, j] * m["single_feature_direction"][j]
        res["single_features"][k] = {"auroc": auroc(s, y), "ci95": boot(s, y, cl)}
    res["test_grades"] = {g: int(sum(r["grade"] == g for r in te)) for g in sorted({r["grade"] for r in te})}
    RES.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"freeze": freeze, "test": test}[sys.argv[1]]()
