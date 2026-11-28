# V5 — one-sided (intra-hemispheric) reperfusion index on real patients: pre-registered plan

Written and committed BEFORE any V5 feature is computed on any AmTICIS run. Separate from the V4 frozen study
(`AMTICIS_PREREGISTRATION.md`), which continues unchanged and is reported as pre-registered.

## Why V5
AmTICIS runs are unilateral injections, so V4's left/right comparison has no valid reference (expected and observed:
V4 abstains). V5 uses references **inside the injected hemisphere**, as published quantitative-DSA work does
(e.g. ICA-to-parenchyma timing; Song et al., AJNR 2026): no contralateral filling is needed.

## Label and question
mTICI from filenames. Poor reperfusion = T0, T1, T2A; good = T2B, T2C, T3. mTICI grades reperfusion extent; it is
**not** a no-reflow reference. Question: does a one-sided DSA index separate poor from good reperfusion on unseen patients?

## Data split (frontal view "C" only; the authors' split file covers only this view)
- Starting point: authors' `train_val_split.json` (train 261, val 150).
- Leakage fix: consecutive `#before`/`#after` runs (case numbers n and n+1) are treated as one patient cluster.
  Any val run whose cluster also has a run in train is **moved to train**. TEST = the remaining val runs.
- Runs in the zip that are not in the split file are not used.

## Features (fixed now; computed identically for every run, frame units because frame rate is unknown)
Image prep: NIfTI → frames transposed (V4 amendment 2) → stride-downsampled to ≤ 512 px → opacification
S = smooth(log I, σ=12) − log I per frame, median-centred (V4's declared-pre-subtracted path) → light smoothing →
maximum-opacification image → V4 hybrid vessel segmentation (unchanged model).
Injected side = image half (about the image centre column) with more vessel pixels. Region of interest = upper 60 % rows
of the injected half; medial / lateral = inner / outer half of it.
1. `blush_extent`: fraction of ROI pixels outside dilated vessels whose peak opacification exceeds 3 × background noise.
2. `distal_vessel_ratio`: vessel pixels in ROI / vessel pixels in the whole injected half.
3. `lateral_medial_ratio`: vessel density lateral / medial ((n_lat + 1) / (n_med + 1)).
4. `parenchymal_delay`: frame of peak parenchymal (ROI non-vessel) curve − frame of peak arterial curve (top 1 % brightest
   vessel pixels in the lower 40 % rows of the injected half).
5. `parenchymal_arterial_auc`: area of parenchymal curve / area of arterial curve.
Model: standardised features → logistic regression (L2, C = 1.0, class_weight balanced), fitted on TRAIN only;
no hyper-parameter search. Model coefficients and scaler are saved and hashed before TEST is scored.

## Evaluation (TEST, scored once)
- Primary: AUROC of the model for poor vs good; 95 % bootstrap CI by patient cluster (2000 resamples).
  SUPPORTED: AUROC ≥ 0.70 and CI lower bound > 0.50 (≥ 30 runs, ≥ 10 per class). NOT SUPPORTED: CI includes 0.50.
  INCONCLUSIVE: too few runs.
- Secondary (harder, clinically central boundary): T2A vs T2B/T2C/T3 only (T0/T1 removed), same rules.
- Secondary: each single feature's AUROC on TEST (direction fixed from TRAIN).
- Runs that cannot be read or have < 4 frames are counted and reported as failures (no other exclusion).

## Limitations stated in advance
Run-level labels; no patient IDs beyond the before/after rule; unknown and possibly variable frame rate; single centre
dataset; mTICI is a visual grade with inter-rater variability; mTICI ≠ no-reflow.

## Amendment 1 — 2026-11-28 16:05 (before any V5 feature was compared with any label)
Feature extraction stopped at run 47 on a filename phase not anticipated: `#middle` (8 frontal runs). Inspection of the
case-number sequence shows multi-run patients as consecutive numbers `before` (n) → `middle` (n+1) → `after` (n+2).
Patient-cluster rule replaced: a run whose phase is `middle` or `after` joins the cluster of case n−1 **if** case n−1 is
`before` or `middle`; otherwise it starts its own cluster. Phases are read from the authors' split file for all frontal
runs. The leakage fix and bootstrap use this rule. The filename parser now accepts `middle`, and parsing is inside the
per-run error handling. Features already computed for runs 0–46 are unchanged (same code).
