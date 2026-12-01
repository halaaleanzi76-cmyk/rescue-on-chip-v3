"""Ranking metrics used to report the screening model (precision@k, enrichment@k, bootstrap intervals)."""
import unittest

import numpy as np

from research.training import RANKING_K, _bootstrap_ci95, _metrics, precision_at_k, ranking_metrics


class RankingMetrics(unittest.TestCase):
    def test_precision_at_k_without_ties_is_the_plain_top_k_fraction(self):
        rng = np.random.default_rng(0)
        y = rng.integers(0, 2, 200)
        s = rng.permutation(200).astype(float)
        for k in (1, 5, 10, 20, 200):
            top = np.argsort(-s)[:k]
            self.assertAlmostEqual(precision_at_k(y, s, k), y[top].mean(), places=12)

    def test_ties_at_the_cutoff_are_shared_and_order_does_not_matter(self):
        y = np.array([1, 0, 1, 0, 0])
        s = np.array([0.9, 0.8, 0.8, 0.8, 0.1])
        self.assertAlmostEqual(precision_at_k(y, s, 2), (1 + 1 / 3) / 2)
        rng = np.random.default_rng(1)
        for _ in range(20):
            perm = rng.permutation(5)
            self.assertAlmostEqual(precision_at_k(y[perm], s[perm], 2), (1 + 1 / 3) / 2)

    def test_enrichment_is_precision_over_prevalence(self):
        y = np.r_[np.ones(10), np.zeros(90)]
        s = np.linspace(1, 0, 100)
        r = ranking_metrics(y, s)
        self.assertEqual(r["test_prevalence"], 0.1)
        for k in RANKING_K:
            self.assertAlmostEqual(r["enrichment_at_k"][str(k)], r["precision_at_k"][str(k)] / 0.1)

    def test_bootstrap_is_seeded_and_brackets_the_point_estimate(self):
        rng = np.random.default_rng(2)
        y = (rng.random(157) < 0.07).astype(int)
        s = (y * 0.3 + rng.random(157)) / 1.3  # scores in [0, 1], as from predict_proba
        a, b = _bootstrap_ci95(y, s, 0.5), _bootstrap_ci95(y, s, 0.5)
        self.assertEqual(a, b)
        self.assertEqual(a["resamples"], 2000)
        m = _metrics(y, s, 0.5, float(y.mean()))
        lo, hi = m["bootstrap_pr_auc_ci95"]
        self.assertLess(lo, m["pr_auc_average_precision"])
        self.assertGreater(hi, m["pr_auc_average_precision"])
        for key in ("precision", "recall_sensitivity", "pr_auc_average_precision", "roc_auc"):
            self.assertIn(key, m)  # existing keys are kept


if __name__ == "__main__":
    unittest.main()
