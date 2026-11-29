"""V7: freeze the two-view model on all 411 injections with the pre-registered selection rule
(docs/v7/00_V7_PREREGISTRATION.md: inner 5-fold StratifiedGroupKFold over all data, seed 100, best mean AUROC).

    python -m v7_twoview.freeze      # refuses to overwrite an existing freeze
"""
from __future__ import annotations

import hashlib
import json
import pickle
import sys
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

from v6_onesided import features as F6
from v7_twoview import nested as N

FROZEN = Path(__file__).resolve().parent / "frozen"
CUTS = (0.70, 0.30)          # same display cut-offs as V6 (not tuned on V7)


def main() -> None:
    if (FROZEN / "FROZEN_SHA256").exists():
        sys.exit("V7 already frozen; refusing to overwrite.")
    rows = N.load()
    y = np.array([d["y"] for d in rows]); cl = np.array([d["cl"] for d in rows])
    folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=100).split(np.zeros(len(rows)), y, cl))
    table = {}
    for fs in N.FSETS:
        for mn in N.MODELS:
            aucs = [N.auroc(N.fit_predict(fs, mn, [rows[i] for i in tr], [rows[i] for i in va])[0], y[va]) for tr, va in folds]
            table[f"{fs}|{mn}"] = float(np.mean(aucs))
            print(fs, mn, round(table[f"{fs}|{mn}"], 4), flush=True)
    fs, mn = max(table, key=table.get).split("|")
    kind, p = N.MODELS[mn]
    if fs == "F1":
        X = N._num([d[v]["v6"] for d in rows for v in ("C", "S")])
        yy = np.array([d["y"] for d in rows for _ in (0, 1)])
    else:
        X, yy = N.design(rows, fs), y
    imp = N.Imp().fit(X)
    model = N.make(kind, p).fit(imp(X), yy)
    blob = pickle.dumps({"feature_set": fs, "model_name": mn, "model": model, "impute_median": imp.med.tolist(),
                         "v6_features": N.V6F, "transit_keys": N.TK})
    FROZEN.mkdir(exist_ok=True)
    (FROZEN / "model.pkl").write_bytes(blob)
    oof = json.loads(N.RESULT.read_text(encoding="utf-8"))
    s = np.array([o["v7"] for o in oof["oof_scores"]]); yo = np.array([o["y"] for o in oof["oof_scores"]])
    bands = {"poor_leaning": s >= CUTS[0], "borderline": (s < CUTS[0]) & (s >= CUTS[1]), "good_leaning": s < CUTS[1]}
    meta = {"selected": f"{fs}|{mn}", "selection_cv_auroc": table[f"{fs}|{mn}"], "selection_table": table,
            "n_injections": len(rows), "cuts": CUTS,
            "band_poor_fraction_oof": {k: (float(yo[m].mean()) if m.any() else None) for k, m in bands.items()},
            "band_share_oof": {k: float(m.mean()) for k, m in bands.items()},
            "performance": {"nested_cv_auroc": oof["auroc"]["v7"], "nested_cv_ci95": oof["ci95"]["v7"],
                            "per_repeat_mean": float(np.mean(oof["per_repeat_auroc"]["v7"])),
                            "frame_trend_removed": oof["auroc"]["v7_frame_trend_removed"],
                            "frame_count_alone": oof["auroc"]["frame_count_alone"],
                            "v6_design_same_folds": oof["auroc"]["v6_design"], "delta_ci95": oof["ci95"]["delta_v7_minus_v6"],
                            "evidence": "docs/v7/01_V7_RESULTS.md"},
            "model_pkl_sha256": hashlib.sha256(blob).hexdigest(),
            "v6_features_py_sha256": hashlib.sha256(Path(F6.__file__).read_bytes()).hexdigest()}
    mb = json.dumps(meta, indent=1).encode()
    (FROZEN / "model.json").write_bytes(mb)
    (FROZEN / "FROZEN_SHA256").write_text(hashlib.sha256(mb).hexdigest())
    print("frozen", meta["selected"], json.dumps(meta["band_poor_fraction_oof"]), json.dumps(meta["band_share_oof"]))


if __name__ == "__main__":
    main()
