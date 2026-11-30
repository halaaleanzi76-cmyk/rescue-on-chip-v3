# V7 — pre-registration: two-view reperfusion grading, nested cross-validation on all AmTICIS patients

Written and committed **before** the transit features below are computed and **before** any V7 model is fitted or
scored. Research Use Only.

## Why V7
V6 (frozen, `docs/v6/00_V6_PREREGISTRATION.md`) grades mTICI poor (T0–T2A) vs good (T2B–T3) from one lateral run:
held-out TEST AUROC 0.722 [0.618–0.810], 111 runs. An exploratory, post-hoc fusion of the two views reached 0.744
(`docs/v6/03_V6_VIEW_FUSION_EXPLORATORY.md`). V7 asks whether using **both views of the same injection**, plus
**tissue-transit timing markers**, raises accuracy, measured honestly.

## Data and unit
- AmTICIS (Zenodo 17790966, CC BY-NC-ND 4.0), all 822 runs = 411 injections (case + phase), each with a frontal (C)
  and a lateral (S) run, development (600 runs) and TEST (222 runs) together.
- **Unit of analysis: the injection** (one score per case + phase). Label: grade in the file name, poor = T0/T1/T2A.
- Patients are grouped by the V5/V6 cluster rule (`v5_amticis.fit.cluster_of`, amendment 1): runs of the same patient
  never fall on both sides of a split.

## Why cross-validation, and what it is not
The TEST runs were already scored once by V6 (and their frontal views by V5), so a second "held-out" test on them would
not be independent. Instead every injection is scored by a model that never saw that patient, with all model choices
made inside the training folds (nested CV). This estimates performance on new patients **from the same centre**; it is
**not** an external validation and is reported as "cross-validated", never as a held-out test. The V6 held-out 0.722
stays the reference held-out result.

Disclosed prior looks: TEST labels and V6 TEST scores have been seen (V6 results, confound check, fusion exploratory);
the fusion idea was examined on TEST before this protocol. No V7 choice below was tuned on any AmTICIS result beyond those
documents.

## Features (frame count is NOT an input anywhere)
- **V6 features**: the 23 frozen V6 features per run, read from `docs/v6/evidence/{dev,test}_features.jsonl` (already
  computed, unchanged).
- **Transit markers** (new, computed label-blind by `v7_twoview/transit.py` with the existing
  `v6_onesided.noreflow.curves/markers` code): transit_delay, washout_ratio, width_ratio, stasis, retention,
  tissue_decay_censored, arterial_decay_censored. Runs where they fail get missing values (median-imputed in the
  training fold) plus a failure flag.

Candidate feature sets:
| id | description |
| --- | --- |
| F1 | per-view model on V6 features; injection score = mean of the two view scores (late fusion) |
| F2 | V6 features of both views side by side (early fusion; 46 features) |
| F3 | F2 + transit markers of both views |

Candidate models: logistic regression (standardised, balanced, C ∈ {0.01, 0.1, 1}); gradient boosting (depth ∈ {2, 3},
trees ∈ {100, 300}, learning rate 0.05, subsample 0.8); random forest (500 trees, min leaf 5, balanced). 3 × 7 = 21
(feature set, model) candidates.

## Nested cross-validation (run once)
- Outer: 5-fold `StratifiedGroupKFold` (groups = patient cluster), shuffled, repeated with seeds 0–4.
- Inner (outer-training part only): 5-fold `StratifiedGroupKFold`, seed 100 + repeat; the candidate with the highest mean
  inner AUROC is refitted on the whole outer-training part and scores the outer-test part.
- Each injection gets 5 out-of-fold scores (one per repeat); its final score is their mean.

## Outcomes
- **Primary:** injection-level AUROC of V7 (repeat-averaged out-of-fold scores), 95 % CI by patient-cluster bootstrap
  (2000 resamples).
- **Comparator, same folds:** the V6 design (V6 features, lateral run only, gradient boosting depth 2 / 300 trees, as
  frozen) refitted in each outer-training part. Paired ΔAUROC (V7 − V6 design) with cluster-bootstrap CI.
- **Confound checks, same folds:** frame count alone (logistic on the mean log frame count of the two runs);
  V7 score with the frame-count trend removed (linear slope of V7 score on mean log frames, estimated on the
  outer-training part's in-sample scores, removed from the outer-test scores).
- Also reported: which candidates the inner loops selected; lateral-only and frontal-only AUROC of V7's selected models
  are not computed (V7 is two-view by design).

## Decision rule
- **IMPROVEMENT SUPPORTED** if the ΔAUROC CI lower bound is above 0.
- **NOT SUPPORTED** otherwise. The result is reported either way, with the confound checks, in
  `docs/v7/01_V7_RESULTS.md` and `docs/v7/evidence/nested_cv_results.json`.
- V7 enters the dashboard only if supported, and is then frozen on all 411 injections with the same selection rule
  (inner CV over all data); its displayed accuracy is the cross-validated estimate with its confound checks.

## Code
`artifacts/api-server/v7_twoview/transit.py` (features, label-blind) and `artifacts/api-server/v7_twoview/nested.py`
(the single nested-CV run). Both committed with this document before being run. Before the real run, the code is
checked once with `--smoke` (labels randomly permuted, one repeat, nothing written; expected AUROC ≈ 0.5). Bug fixes
after this commit are allowed only if they do not change the protocol, and are listed in the results document.
Counts at registration (no outcome computed): 411 injections with both views, 208 poor, 331 patient clusters.
