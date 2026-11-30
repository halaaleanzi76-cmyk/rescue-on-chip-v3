# V6 — one-sided (unilateral injection) reperfusion grading on real AmTICIS runs: pre-registered protocol

Written and committed **before any V6 feature is computed on any run** and before any AmTICIS lateral (S) run of a
TEST patient is opened. Research Use Only. Separate from the V4 frozen study and the V5 study, which stay as reported.

## Why V6
Real post-thrombectomy DSA is usually a unilateral injection, so V4's left/right comparison has no reference (V4
abstained on 395/411 lateral and 405/411 frontal AmTICIS runs). The pre-registered V5 one-sided index failed on frontal
TEST runs (AUROC 0.588, NOT SUPPORTED). V6 is a new, view-agnostic method that does not rely on left/right image halves.

## Data and split (fixed now)
- Source: AmTICIS (822 NIfTI runs: 411 frontal `C`, 411 lateral `S`; S and C share case numbers, 411/411).
- Patient clusters: the V5 rule (V5 amendment 1: `before → middle → after` consecutive cases form one cluster).
  Clusters with any frontal run in the authors' TRAIN list, or linked to one, are **TRAIN**; the rest are **TEST**.
  Counts verified (no labels read for TEST): S runs of TEST clusters 111, S of TRAIN clusters 300, C of TRAIN clusters
  300; 0 clusters in both.
- **Development data:** C and S runs of TRAIN clusters only (600 runs). Labels of these runs may be used freely,
  including cross-validation grouped by cluster.
- **Primary TEST:** S runs of TEST clusters (111 runs). Never opened, never featurised, until the model is frozen.
- **Secondary TEST:** C runs of TEST clusters (111). Disclosed: these were already scored once by V5 (a different
  method), and V5's per-feature TEST AUROCs are public in `docs/v4/evidence/v5_results.json`. V6 design did not use them.

## Label (as V5)
mTICI from filenames. Poor = T0, T1, T2A; good = T2B, T2C, T3. mTICI grades reperfusion extent; it is **not** a no-reflow
reference standard.

## Method (development rules fixed now; details may change on development data only)
1. Pre-processing as V5 (log-opacification, V4 hybrid vessel segmentation, unchanged model). No left/right halves.
2. View-agnostic features from the run, for example: field-of-view brain mask; vessel area and skeleton/branch-end
   density; territory reached (convex hull of vessels / field of view); parenchymal blush coverage at fixed noise
   multiples; regional coverage on a 3 × 3 grid (minimum cell, fraction of empty cells, inequality); timing spread of
   opacified pixels (arrival / time-to-peak in frame units); parenchymal-to-arterial area ratio; a view indicator.
3. Candidate models: standardised L2 logistic regression (C ∈ {0.01, 0.1, 1}) and gradient-boosted trees (fixed small
   grid). **Selection rule:** highest mean AUROC in 5-fold cross-validation grouped by patient cluster on development
   data; ties → the simpler model (logistic).
4. Freeze: model, scaler, imputation medians and code hash written to `v6_onesided/frozen/` and committed before TEST.

## Endpoints (TEST scored once; no re-scoring)
- **Primary:** AUROC for poor vs good on S TEST runs; 95 % bootstrap CI by patient cluster (2000 resamples).
  SUPPORTED: AUROC ≥ 0.70 and CI lower bound > 0.50 (≥ 30 runs, ≥ 10 per class). NOT SUPPORTED: CI includes 0.50.
  INCONCLUSIVE: too few runs.
- Secondary: (a) T2A vs T2B/T2C/T3 on S TEST, same rules; (b) poor vs good on C TEST (disclosed above);
  (c) cross-validated development AUROC reported next to TEST AUROC (expected optimism).
- Runs that cannot be read or have < 4 frames are counted as failures (no other exclusion).

## Disclosures made in advance
(a) V4's frozen outputs on S runs were already compared descriptively with S labels (395/411 abstained; 16 issued, all
POSITIVE). This is a summary of a different, frozen method, not a fit. (b) Before V4 amendment 2, a few raw frames were
viewed to fix orientation, possibly including S files; no labels were involved. (c) The V6 designer knows V5's public
frontal results (best single V5 feature: lateral_medial_ratio, TEST AUROC 0.64).

## Limitations stated in advance
Run-level labels; patient identity only from the case-number rule; unknown, possibly variable frame rate; single-centre
dataset; mTICI is a visual grade with inter-rater variability; mTICI ≠ no-reflow.

## Freeze (committed before any TEST run was featurised)
- Development features: 600/600 runs extracted, 0 failures (`docs/v6/evidence/dev_features.jsonl`).
- Change made on development data before freezing: the feature `frames` (acquisition length) was removed. Alone it
  separated the classes (dev AUROC 0.59), which is an acquisition property, not perfusion, so it was treated as a
  shortcut risk. Cross-validated AUROC with it 0.758, without it 0.729.
- Selected by the pre-registered rule: gradient-boosted trees, depth 2, 300 trees; development CV AUROC 0.729
  (folds 0.712, 0.763, 0.648, 0.745, 0.776). All candidates in `docs/v6/evidence/dev_cv.json`.
- Frozen files: `artifacts/api-server/v6_onesided/frozen/` (model.pkl, model.json, FROZEN_SHA256). The TEST
  feature extraction and the scoring script refuse to run if these or `features.py` change.
