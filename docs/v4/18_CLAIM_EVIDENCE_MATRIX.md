# 18 — Claim–evidence matrix

Status: PASS / PARTIAL / FAIL / BLOCKED. Evidence files are in `docs/v4/evidence/`.

| # | Claim | Evidence | Status |
| --- | --- | --- | --- |
| 1 | The platform analyses an uploaded DSA run and computes its outputs from that input | E2E `e2e/v4.spec.ts` (upload test); blind run through the frontend (`blind_results.json`, screenshots) | PASS |
| 2 | Reads uncompressed DICOM multiframe and image sequences | `v4/io_seq.py`; DICOM round-trip test; demo DICOMs | PASS. Compressed DICOM (JPEG, JPEG Lossless, JPEG-LS, JPEG 2000, RLE) and one-file-per-frame series are converted by `dicom_compat.py` (pydicom + GDCM) before the unchanged loader; RLE result identical to the uncompressed original on demo case 2 |
| 3 | Vessel segmentation on real DSA | V4 hybrid 0.62 → v2 0.719 → v3 0.761 → **v4 ensemble 0.767 [0.748, 0.785]** on the official DIAS test split (each pre-registered and frozen before its single test read; three reads of the test split in total, disclosed; `seg_v4_test_results.json`). Best published on the same split: VSS-Net 0.782, inside our CI. Human inter-annotator Dice on the UCLA set: 0.819 [0.800, 0.840] (`vepa_human_interannotator.json`) | PASS: statistically comparable to the best published result; 0.80 aim not met. The frozen V4 pipeline still uses the hybrid until re-validated |
| 4 | TPAI is a reproducible index in [0,1] with documented equations | `05_TPAI_MATHEMATICAL_SPECIFICATION.md`; `exp_B_tpai_curves.json` | PASS |
| 5 | TPAI behaves as expected on controlled curves | Experiment B: 6/7 checks | PARTIAL (noise at 5 %) |
| 6 | TPAI outperforms simpler temporal metrics | TPAI v1: TEST-2 0.982 vs Δarrival 0.998. **TPAI v2 (learned weights, pre-registered d31e5e9, frozen cf16303, new TEST-4 scored once): 0.9997 = Δarrival 0.9997** (difference CI −0.0004 to 0.0003); better than v1 (0.991, difference CI 0.003–0.016) (`tpai_v2_test4_results.json`) | NON-INFERIOR, not superior (synthetic; ceiling). FAIL for "outperforms" |
| 7 | The guardrail reduces confident incorrect outputs | TEST-2: 33.5 % → 2.1 % (520 synthetic cases) | PASS (synthetic) |
| 8 | The guardrail refuses unanswerable inputs | TEST-2: 100 % of corrupted / truncated / no-reference / OOD cases refused | PASS (synthetic) |
| 9 | The system still issues useful results | coverage 51 %; clean normal 60/60 issued correctly | PARTIAL |
| 10 | Detects persistent perfusion impairment in patients | no no-reflow labels exist. Proxy study on 822 real AmTICIS runs (mTICI): V4 INCONCLUSIVE, 6 of 411 frontal runs issued (`AMTICIS_V4_RESULTS.md`); V5 one-sided index NOT SUPPORTED, AUROC 0.588, 95 % CI 0.475–0.697 (`AMTICIS_V5_RESULTS.md`); V6 SUPPORTED, see claim 23 | BLOCKED (no-reflow) |
| 11 | Distinguishes blood- vs vessel-associated mechanism from DSA | Experiment D: identical images for different mechanisms | FAIL (by design the platform does not claim it) |
| 12 | Reports ambiguity when mechanism is not identifiable | Experiment D: 80/80 GRAY "mechanism indeterminate" | PASS |
| 13 | Digital twin is computational and numerically accurate | Experiment E: max error 5e-4 | PASS |
| 14 | Twin predicts treatment response | — | NOT CLAIMED |
| 15 | Processing in under 3 s | `13_BENCHMARK_RESULTS.json`: compute median 1.87 s, p95 2.52 s; HTTP end-to-end median 4.47 s | PASS (compute) / PARTIAL (end-to-end) |
| 16 | Bilingual Arabic / English interface | E2E RTL test | PASS |
| 17 | Original Rescue-on-Chip infrastructure preserved | tags `v3-baseline-*`; previous tools in Research Workspace; baseline tests 0 failures | PASS |
| 18 | Novel components | `17_NOVELTY_AND_PRIOR_ART_REPORT.md` | NOT CLAIMED |
| 19 | Clinically validated / approved | — | NOT CLAIMED (Research Use Only) |
| 20 | The guardrail abstains on real data outside its scope (unilateral injections) | AmTICIS: 405/411 frontal and 395/411 lateral runs abstained, with stated reasons; but the 22 issued runs were all POSITIVE, including 12 graded T3 | PARTIAL |
| 22 | Every input gets a result: a tiered finding or an input report (V5-answer) | `docs/v5_answer/01_TEST3_RESULTS.md`: 91.9 % of answerable cases answered (target 95 %), HIGH-tier error 0.8 %, 0/150 invalid inputs given a finding (synthetic) | PARTIAL (coverage target not met; synthetic) |
| 23 | Grades reperfusion (mTICI poor vs good) from a single unilateral DSA run on unseen real patients | `docs/v6/01_V6_TEST_RESULTS.md` (pre-registered 3b29767, frozen 5b93d9e, scored once 175c65f): lateral TEST AUROC 0.722 [0.618, 0.810]; T2A vs T2B+ 0.747 [0.608, 0.864]; frontal 0.708 [0.607, 0.799] | PASS (moderate, single centre; mTICI ≠ no-reflow; frame count alone 0.70; V6 adjusted for frame count 0.69 (post-hoc, `docs/v6/02_V6_POSTHOC_CONFOUND_CHECK.md`): V6's added value over acquisition length is modest). In the dashboard since this round: uploads give bit-identical scores to the frozen TEST scoring (`v6_bridge.py`, `e2e/v6.spec.ts`) |
| 24 | Computes a literature-based no-reflow indicator (Microvascular Transit Score) | `docs/v6/05_NOREFLOW_INDICATOR.md`: synthetic impaired vs normal AUROC 0.826, ρ −0.687 with true tissue flow; real dev cross-view agreement 0.46 | PARTIAL (synthetic + reliability only; not validated against perfusion imaging; patient no-reflow detection stays BLOCKED, claim 10) |
| 25 | Frontal + lateral fusion improves one-sided grading | `docs/v6/03`: TEST 0.744 [0.646, 0.830]; 0.726 after frame-count adjustment | EXPLORATORY (TEST already used; fixed as primary for external validation) — superseded by claim 26 |
| 26 | Two-view grading (V7) is more accurate than one-view V6 on real patients | `docs/v7/01_V7_RESULTS.md` (pre-registered f72e315, run once e44c2c5, frozen 13d91d0): nested CV on 411 injections / 331 patients, AUROC 0.774 [0.730, 0.817] (per-repeat mean 0.76) vs V6 design 0.705 in the same folds; Δ +0.069 [0.034, 0.104]; frame-trend removed 0.767; frame count alone 0.614 | PASS (cross-validated, not held-out or external; single centre; needs both views; mTICI ≠ no-reflow). In the dashboard (second-view upload) and the live demo (`e2e/v7.spec.ts`) |
| 21 | Pre-registered real-patient evaluation (frozen before scoring, test scored once) | commits 58f615c → 265c928 → b0780cc; SHA checks in `v4_eval/amticis.py` and `v5_amticis/fit.py` | PASS |
