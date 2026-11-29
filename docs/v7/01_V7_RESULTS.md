# V7 — results: two-view reperfusion grading (pre-registered nested cross-validation, run once)

Protocol: `00_V7_PREREGISTRATION.md` (commit f72e315, before any V7 feature or fit). Raw output:
`evidence/nested_cv_results.json`. Research Use Only.

## Verdict: **IMPROVEMENT SUPPORTED** (cross-validated, single centre)

| 411 injections (208 poor), 331 patients | AUROC | 95 % CI (patient-cluster bootstrap) |
| --- | --- | --- |
| **V7 (two views)** | **0.774** | 0.730 – 0.817 |
| V6 design (lateral only), same folds | 0.705 | 0.654 – 0.756 |
| **Δ V7 − V6 design** | **+0.069** | **+0.034 – +0.104** |
| V7 with the frame-count trend removed | 0.767 | 0.720 – 0.811 |
| Frame count alone | 0.614 | 0.558 – 0.669 |

Per repeat (5 independent fold assignments), V7: 0.756, 0.731, 0.765, 0.781, 0.757 (mean 0.758); V6 design:
0.688–0.703. The headline 0.774 uses each injection's score averaged over the 5 repeats (as pre-registered); the
per-repeat mean, **0.76**, is the more conservative single-model figure and should be quoted when one number is given.

## What the inner loops chose
25 outer folds: late fusion of the two views with gradient boosting in 24 of 25 (F1 gbt depth 2: 13, depth 3: 7,
random forest 2, logistic 1, gbt 100 trees 1); the transit markers (F3) were selected once. **The gain comes from
using both views of the same injection, not from the new transit markers.**

## Reading
- Using the frontal and lateral runs together raises AUROC by about 0.07 over the one-view V6 design, and the CI of the
  difference excludes 0.
- The acquisition-length concern is much smaller at the injection level: frame count alone scores 0.61, and removing
  its trend from V7 leaves 0.77.
- The V6 design scores 0.705 in cross-validation, close to its held-out 0.722, which supports the CV estimate as
  realistic for this centre.

## Limits (state with the number)
- **Cross-validated, not held-out.** The TEST runs were already scored by V6, so V7 was estimated by nested CV over all
  patients; every injection was scored by a model that never saw that patient. It is not an external validation.
- **Single centre** (AmTICIS). Other scanners and protocols are untested.
- **Needs both views** (frontal + lateral) of the same injection; one-view runs still use V6.
- **mTICI is reperfusion extent, not tissue no-reflow.** V7 does not detect no-reflow.
- 117 of 822 runs had no transit markers (not enough opacified tissue, or < 6 frames); flagged and imputed as
  pre-registered. This affects F3 only, which was almost never selected.

## Deviations from the protocol
None. The `--smoke` check on permuted labels gave AUROC 0.481 before the real run.
