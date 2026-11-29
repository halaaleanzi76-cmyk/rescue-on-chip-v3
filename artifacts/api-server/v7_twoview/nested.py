"""V7: the single pre-registered nested cross-validation (docs/v7/00_V7_PREREGISTRATION.md).

    python -m v7_twoview.nested      # refuses to run twice (results file exists)
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from v6_onesided import features as F
from v6_onesided.fit import FEATS as V6F, auroc, cluster

ROOT = Path(__file__).resolve().parents[3]
EV6, EV7 = ROOT / "docs" / "v6" / "evidence", ROOT / "docs" / "v7" / "evidence"
RESULT = EV7 / "nested_cv_results.json"
POOR = {"T0", "T1", "T2A"}
TK = ["transit_delay", "washout_ratio", "width_ratio", "stasis", "retention", "tissue_decay_censored",
      "arterial_decay_censored"]
MODELS = {f"logistic_C{c}": ("logistic", c) for c in (0.01, 0.1, 1.0)}
MODELS.update({f"gbt_d{d}_n{n}": ("gbt", (d, n)) for d in (2, 3) for n in (100, 300)})
MODELS["rf_500_leaf5"] = ("rf", None)
FSETS = ("F1", "F2", "F3")


def make(kind, p):
    if kind == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(C=p, class_weight="balanced", max_iter=5000))
    if kind == "gbt":
        return GradientBoostingClassifier(max_depth=p[0], n_estimators=p[1], learning_rate=0.05, subsample=0.8, random_state=0)
    return RandomForestClassifier(n_estimators=500, min_samples_leaf=5, class_weight="balanced", random_state=0, n_jobs=1)


def load():
    grades = {n: F.NAME.search(n).group(2) for n in zipfile.ZipFile(F.ZIP).namelist() if F.NAME.search(n)}
    runs = {}
    for split in ("dev", "test"):
        for l in (EV6 / f"{split}_features.jsonl").read_text(encoding="utf-8").splitlines():
            if l.strip():
                r = json.loads(l)
                runs[r["file"]] = r
    tr = {}
    tp = EV7 / "transit_features.jsonl"
    for l in (tp.read_text(encoding="utf-8").splitlines() if tp.exists() else []):
        if l.strip():
            r = json.loads(l)
            tr[r["file"]] = r                                    # last line per run wins
    inj = {}
    for f, r in runs.items():
        key = (r["case"], r.get("phase"))
        d = inj.setdefault(key, {"case": r["case"], "phase": r.get("phase"), "grade": grades[f]})
        t = tr.get(f, {})
        d[r["view"]] = {"v6": [r.get(k) for k in V6F],
                        "tr": [t.get(k) if t.get("status") == "ok" else None for k in TK] + [float(t.get("status") != "ok")],
                        "frames": r["frames"]}
    rows = [d for d in inj.values() if "C" in d and "S" in d]
    for d in rows:
        d["y"] = int(d["grade"] in POOR)
        d["cl"] = cluster(d["case"])
        d["logframes"] = float(np.mean([np.log(d["C"]["frames"]), np.log(d["S"]["frames"])]))
    return sorted(rows, key=lambda d: (d["case"], str(d["phase"])))


def _num(a):
    return np.array([[np.nan if v is None else float(v) for v in row] for row in a], float)


class Imp:
    def fit(self, X):
        self.med = np.nanmedian(X, 0)
        self.med[np.isnan(self.med)] = 0.0
        return self

    def __call__(self, X):
        X = X.copy()
        for j in range(X.shape[1]):
            X[np.isnan(X[:, j]), j] = self.med[j]
        return X


def design(rows, fs):
    if fs == "F2":
        return _num([d["C"]["v6"] + d["S"]["v6"] for d in rows])
    if fs == "F3":
        return _num([d["C"]["v6"] + d["S"]["v6"] + d["C"]["tr"] + d["S"]["tr"] for d in rows])
    raise ValueError(fs)


def fit_predict(fs, mname, tr_rows, te_rows):
    kind, p = MODELS[mname]
    if fs == "F1":                       # per-view model (view_S feature tells the views apart), late fusion by mean
        Xtr = _num([d[v]["v6"] for d in tr_rows for v in ("C", "S")])
        ytr = np.array([d["y"] for d in tr_rows for _ in (0, 1)])
        imp = Imp().fit(Xtr)
        m = make(kind, p).fit(imp(Xtr), ytr)
        out = []
        for rows in (te_rows, tr_rows):
            pc = m.predict_proba(imp(_num([d["C"]["v6"] for d in rows])))[:, 1]
            ps = m.predict_proba(imp(_num([d["S"]["v6"] for d in rows])))[:, 1]
            out.append((pc + ps) / 2)
        return out
    Xtr, Xte = design(tr_rows, fs), design(te_rows, fs)
    imp = Imp().fit(Xtr)
    m = make(kind, p).fit(imp(Xtr), np.array([d["y"] for d in tr_rows]))
    return m.predict_proba(imp(Xte))[:, 1], m.predict_proba(imp(Xtr))[:, 1]


def v6_design(tr_rows, te_rows):
    Xtr = _num([d["S"]["v6"] for d in tr_rows])
    imp = Imp().fit(Xtr)
    m = make("gbt", (2, 300)).fit(imp(Xtr), np.array([d["y"] for d in tr_rows]))
    return m.predict_proba(imp(_num([d["S"]["v6"] for d in te_rows])))[:, 1]


def boot(scores: dict, y, cl, n=2000, seed=7):
    rng = np.random.default_rng(seed)
    ucl = np.unique(cl)
    idx = {c: np.flatnonzero(cl == c) for c in ucl}
    out = {k: [] for k in scores}
    out["delta_v7_minus_v6"] = []
    for _ in range(n):
        ii = np.concatenate([idx[c] for c in rng.choice(ucl, len(ucl))])
        a = {k: auroc(s[ii], y[ii]) for k, s in scores.items()}
        for k, v in a.items():
            out[k].append(v)
        out["delta_v7_minus_v6"].append(a["v7"] - a["v6_design"])
    return {k: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))] for k, v in out.items()}


def main() -> None:
    smoke = "--smoke" in sys.argv          # code check on PERMUTED labels, 1 repeat, nothing written
    if RESULT.exists() and not smoke:
        sys.exit("V7 nested CV already run; refusing to run again.")
    rows = load()
    y = np.array([d["y"] for d in rows]); cl = np.array([d["cl"] for d in rows]); lf = np.array([d["logframes"] for d in rows])
    if smoke:
        y = np.random.default_rng(12345).permutation(y)
        for d, yy in zip(rows, y):
            d["y"] = int(yy)
    n = len(rows)
    print(f"injections {n}  poor {y.sum()}  clusters {len(np.unique(cl))}  smoke={smoke}", flush=True)
    S7, S6, SF, SA = (np.zeros((5, n)) for _ in range(4))
    chosen = []
    for rep in range(1 if smoke else 5):
        outer = StratifiedGroupKFold(5, shuffle=True, random_state=rep)
        for k, (tr, te) in enumerate(outer.split(np.zeros(n), y, cl)):
            trr, ter = [rows[i] for i in tr], [rows[i] for i in te]
            inner = list(StratifiedGroupKFold(5, shuffle=True, random_state=100 + rep).split(np.zeros(len(tr)), y[tr], cl[tr]))
            best, best_auc, table = None, -1.0, {}
            for fs in FSETS:
                for mn in MODELS:
                    aucs = []
                    for itr, iva in inner:
                        pte, _ = fit_predict(fs, mn, [trr[i] for i in itr], [trr[i] for i in iva])
                        aucs.append(auroc(pte, y[tr][iva]))
                    table[f"{fs}|{mn}"] = float(np.mean(aucs))
                    if table[f"{fs}|{mn}"] > best_auc:
                        best, best_auc = (fs, mn), table[f"{fs}|{mn}"]
            pte, ptr = fit_predict(*best, trr, ter)
            S7[rep, te] = pte
            slope = LinearRegression().fit(lf[tr, None], ptr).coef_[0]            # frame-count trend, training part only
            SA[rep, te] = pte - slope * lf[te]
            S6[rep, te] = v6_design(trr, ter)
            fc = make("logistic", 1.0).fit(lf[tr, None], y[tr])
            SF[rep, te] = fc.predict_proba(lf[te, None])[:, 1]
            chosen.append({"repeat": rep, "fold": k, "selected": f"{best[0]}|{best[1]}", "inner_auroc": round(best_auc, 4),
                           "outer_auroc": round(auroc(pte, y[te]), 4)})
            print(chosen[-1], flush=True)
    if smoke:
        print("smoke OK (permuted labels; AUROC should be near 0.5):", round(auroc(S7[0], y), 3))
        return
    scores = {"v7": S7.mean(0), "v6_design": S6.mean(0), "frame_count_alone": SF.mean(0), "v7_frame_trend_removed": SA.mean(0)}
    point = {k: auroc(s, y) for k, s in scores.items()}
    per_repeat = {k: [auroc(s[r], y) for r in range(5)] for k, s in
                  {"v7": S7, "v6_design": S6, "frame_count_alone": SF, "v7_frame_trend_removed": SA}.items()}
    ci = boot(scores, y, cl)
    delta = point["v7"] - point["v6_design"]
    verdict = "IMPROVEMENT SUPPORTED" if ci["delta_v7_minus_v6"][0] > 0 else "NOT SUPPORTED"
    out = {"protocol": "docs/v7/00_V7_PREREGISTRATION.md", "n_injections": n, "n_poor": int(y.sum()),
           "n_clusters": int(len(np.unique(cl))), "auroc": point, "ci95": ci, "delta_v7_minus_v6": delta,
           "per_repeat_auroc": per_repeat, "verdict": verdict, "selected_per_fold": chosen,
           "oof_scores": [{"case": d["case"], "phase": d["phase"], "y": int(d["y"]), "v7": float(s)} for d, s in zip(rows, scores["v7"])]}
    EV7.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("n_injections", "n_poor", "auroc", "ci95", "delta_v7_minus_v6", "verdict")}, indent=1))


if __name__ == "__main__":
    main()
