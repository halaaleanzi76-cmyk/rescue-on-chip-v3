# TPAI v2 — learned component weights: pre-registered plan

Written and committed **before TPAI v2 is fitted and before the TEST-4 set exists**. Research Use Only. Synthetic only.
TPAI v1 (fixed weights, frozen config v4-frozen-3) stays as reported: TEST-2 AUROC 0.982 vs Δarrival alone 0.998.

## Why
TPAI v1 averages five asymmetry components with fixed weights, so weaker components (AUC, wash-in, MTT ratios) dilute the
strongest one (arrival delay). TPAI v2 keeps the same five components (`v4/tpai.py`, unchanged extraction) and learns their
weights from development data.

## Data
- Development (fit only): the existing synthetic caches `dev` (seeds 10000+), `devhard` (20000+) and `dev3` (30000+),
  cases with an expected answer (POSITIVE / NEGATIVE) and successful extraction.
- **TEST-4 (new):** the TEST-2 13-category design with seeds **80000+**, generated only after TPAI v2 is frozen; scored once.

## Method (fixed now)
Features: the five TPAI components d1–d5 (missing → development median). Standardised; L2 logistic regression (C = 1.0,
class_weight balanced). TPAI v2 = predicted probability of impairment (0–1). No hyper-parameter search. Coefficients,
scaler and medians are hashed and committed before TEST-4 is generated.

## Endpoints (TEST-4, answerable cases with successful extraction)
- AUROC of TPAI v2, TPAI v1 and |Δarrival| alone; paired bootstrap (2000 resamples) of AUROC(TPAI v2) − AUROC(Δarrival).
- **Superior** if the 95 % CI of the difference is above 0. **Non-inferior** if its lower bound is above −0.01.
  Otherwise "inferior / not shown". Reported as is.
- Secondary: AUROC difference TPAI v2 − TPAI v1.

## Stated in advance
Δarrival alone already reaches 0.998 on synthetic data, so superiority is unlikely (ceiling); the realistic aim is
non-inferiority while keeping a multi-component index. Synthetic results are not clinical evidence.
