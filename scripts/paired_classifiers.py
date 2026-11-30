"""Paired comparison of two production classifier factories over repeated scaffold folds.

    .venv\\Scripts\\python.exe scripts\\paired_classifiers.py [old] [new] [out.json]

Design: StratifiedGroupKFold(n_splits=5, shuffle=True) by Bemis-Murcko scaffold, split seeds 0-7
-> 40 folds over the full fixed dataset. Both models come from research.training._classifier_factories()
with their own fixed random_state. Per fold: test PR-AUC (average precision) and enrichment@10.
Statistics: Wilcoxon signed-rank on the paired PR-AUC differences, fraction of folds the new model wins,
and a seeded percentile bootstrap (2000) of the mean paired difference.

Caveat (stated in the output): folds from different split seeds reuse the same compounds, so the 40
differences are not independent. The p-value and the fold-bootstrap interval are optimistic.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "artifacts" / "api-server"))

import numpy as np  # noqa: E402
from scipy.stats import wilcoxon  # noqa: E402
from sklearn.metrics import average_precision_score  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402

from research.dataset import fetch_dataset, prepare_dataset, sha256_bytes  # noqa: E402
from research.training import SEED, _classifier_factories, build_features, precision_at_k  # noqa: E402

SPLIT_SEEDS = range(8)
N_SPLITS = 5


def main(old: str, new: str, out: Path) -> None:
    t0 = time.perf_counter()
    content, _ = fetch_dataset(force=False)
    frame, _ = prepare_dataset(content)
    X, y, groups, *_ = build_features(frame)
    factories = _classifier_factories()
    folds = []
    for split_seed in SPLIT_SEEDS:
        splitter = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=split_seed)
        for fold, (tr, te) in enumerate(splitter.split(X, y, groups)):
            row = {"split_seed": split_seed, "fold": fold, "test_n": int(len(te)), "test_actives": int(y[te].sum())}
            prevalence = float(y[te].mean())
            for name in (old, new):
                model = factories[name]()
                model.fit(X[tr], y[tr])
                score = model.predict_proba(X[te])[:, 1]
                row[f"{name}_pr_auc"] = float(average_precision_score(y[te], score))
                row[f"{name}_enrichment_at_10"] = precision_at_k(y[te], score, 10) / prevalence
            folds.append(row)
            print(split_seed, fold, round(row[f"{old}_pr_auc"], 3), round(row[f"{new}_pr_auc"], 3), flush=True)
    a = np.array([f[f"{old}_pr_auc"] for f in folds])
    b = np.array([f[f"{new}_pr_auc"] for f in folds])
    d = b - a
    rng = np.random.default_rng(SEED)
    boot = [float(d[rng.integers(0, len(d), len(d))].mean()) for _ in range(2000)]
    w = wilcoxon(b, a, alternative="two-sided")

    def enrich(name):
        e = np.array([f[f"{name}_enrichment_at_10"] for f in folds])
        return {"mean": float(e.mean()), "median": float(np.median(e)), "p2_5": float(np.percentile(e, 2.5)),
                "p97_5": float(np.percentile(e, 97.5)), "fraction_folds_above_random": float((e > 1).mean())}

    doc = {
        "design": {"splitter": "StratifiedGroupKFold by scaffold", "n_splits": N_SPLITS, "split_seeds": list(SPLIT_SEEDS),
                   "n_folds": len(folds), "model_seed": SEED, "old": old, "new": new,
                   "dataset_sha256": sha256_bytes(content),
                   "dependence_caveat": "Folds from different split seeds share compounds; they are not independent "
                                        "samples. Treat the p-value and the fold-bootstrap CI as optimistic."},
        "pr_auc": {"old_mean": float(a.mean()), "new_mean": float(b.mean()), "mean_paired_difference": float(d.mean()),
                   "bootstrap_ci95_difference": [float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))],
                   "wilcoxon_statistic": float(w.statistic), "wilcoxon_p_two_sided": float(w.pvalue),
                   "fraction_folds_new_wins": float((d > 0).mean()), "ties": int((d == 0).sum())},
        "enrichment_at_10": {old: enrich(old), new: enrich(new)},
        "wall_s": round(time.perf_counter() - t0, 1),
        "folds": folds,
    }
    out.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(doc["pr_auc"], indent=1))


if __name__ == "__main__":
    args = sys.argv[1:]
    main(args[0] if args else "random_forest", args[1] if len(args) > 1 else "extra_trees",
         Path(args[2]) if len(args) > 2 else ROOT / "benchmarks" / "v4_paired_classifiers.json")
