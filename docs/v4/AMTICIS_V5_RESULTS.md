# V5 one-sided reperfusion index on real patients (AmTICIS) — results

Pre-registered (`AMTICIS_V5_PREREGISTRATION.md`, amendment 1), model frozen on TRAIN (sha `b95be6dd…`, commit a7b4179),
TEST scored once. 411 frontal runs, 0 failures. TRAIN 300 runs (154 poor); TEST 111 runs from unseen patient clusters.

| Analysis (TEST) | n (poor / good) | AUROC | 95 % CI (patient-cluster bootstrap) | Pre-registered verdict |
| --- | --- | --- | --- | --- |
| **Primary: poor (T0–T2A) vs good (T2B–T3)** | 111 (54 / 57) | **0.588** | 0.475 – 0.697 | **NOT SUPPORTED** |
| Secondary: T2A vs T2B/T3 (T0, T1 removed) | 74 (17 / 57) | 0.670 | 0.552 – 0.780 | neither rule met (above chance, below 0.70) |

Single features on TEST (direction fixed on TRAIN):
| Feature | AUROC | 95 % CI |
| --- | --- | --- |
| lateral/medial vessel density (MCA vs ACA side) | 0.643 | 0.542 – 0.743 |
| blush extent | 0.568 | 0.456 – 0.673 |
| parenchymal delay (frames) | 0.541 | 0.433 – 0.647 |
| distal vessel ratio | 0.528 | 0.413 – 0.640 |
| parenchymal / arterial area | 0.470 | 0.361 – 0.586 |

In-sample TRAIN AUROC was 0.716; the drop to 0.588 on unseen patients is the expected optimism of in-sample figures.

## Interpretation (stated plainly)
- On real post-/peri-thrombectomy angiograms, the pre-registered one-sided index **did not reliably separate poor from good
  reperfusion**. This is a negative real-patient result and is reported as such.
- Weak signals exist: the MCA-vs-ACA vessel-density ratio (0.64) and the T2A-vs-T2B+ boundary (0.67) are above chance but
  below the 0.70 target. These are hypotheses for a future, separately pre-registered study — they were not tuned on TEST.
- Likely reasons (not tested here): unknown and variable frame rate (timing features in frames), segmentation trained on a
  different dataset (Dice 0.62), simple hand-crafted features vs deep models used by the dataset authors, mixed pre- and
  post-treatment runs inside the T0 group.
- Nothing here changes the V4 platform or its frozen configuration.
