# 15 — Failure cases

## Remaining confident incorrect outputs on TEST-2 (method D, frozen v4-frozen-3): 11 of 520
| Seed | Category | Expected | Output |
| --- | --- | --- | --- |
| 60160 | noise_high | NEGATIVE | POSITIVE |
| 60167 | noise_high | NEGATIVE | POSITIVE |
| 60170 | noise_high | NEGATIVE | POSITIVE |
| 60200 | motion_small | NEGATIVE | POSITIVE |
| 60210 | motion_small | NEGATIVE | POSITIVE |
| 60211 | motion_small | NEGATIVE | POSITIVE |
| 60217 | motion_small | NEGATIVE | POSITIVE |
| 60220 | motion_small | NEGATIVE | POSITIVE |
| 60222 | motion_small | NEGATIVE | POSITIVE |
| 60413 | ambiguous_mild | POSITIVE | NEGATIVE |
| 60416 | ambiguous_mild | POSITIVE | NEGATIVE |

Pattern: false positives under high noise or small motion (TPAI just above the 0.073 threshold) and missed very mild
impairment (severity 0.10–0.17). Raw inputs can be regenerated from the seed with `v4_synth.generator`.

## Failures found during development (logged before fixing)
- **B1** — invalid_reference_detected: a territory with NO opacification was labelled 'affected' and the opacified side was accepted as reference Cause: affected-side rule fell back to AUC comparison with missing features; reference validity only checked the reference side. Fix: reference validity now requires BOTH territories to be adequately opacified (peak SNR) and both peaks to be defined.
- **B2** — noise_only_stays_below_threshold: curve noise SD 2 % of peak produced TPAI 0.151 > threshold 0.142 (false positive) Cause: features (time to peak, wash-in slope) computed on unsmoothed curves; threshold set on easy development data. Fix: temporal Gaussian smoothing (sigma = 1 frame) before feature extraction; threshold re-calibrated on DEVELOPMENT data (new freeze v4-frozen-2).
- **T1** — guardrail abstained on 28/60 clean impaired, 23/30 mixed-mechanism cases: 'incomplete contrast passage': guardrail abstained on 28/60 clean impaired, 23/30 mixed-mechanism cases: 'incomplete contrast passage' Cause: wash-out completeness was required in BOTH territories; delayed wash-out in the affected territory is itself the impairment signature. Fix: require complete passage in the REFERENCE territory (acquisition long enough) and a peak inside the window in the affected territory; truncated runs (both incomplete) still abstain.
- **T2** — 22/30 small-motion (2-5 px) cases abstained as out-of-distribution: 22/30 small-motion (2-5 px) cases abstained as out-of-distribution Cause: integer-pixel phase correlation on contrast-changing frames left sub-pixel misregistration artefacts after subtraction. Fix: register on high-pass filtered frames against the mask with sub-pixel (parabolic) peak refinement.
- **T3** — TPAI AUROC 0.992 vs ΔTTP 1.000 on answerable test cases; TPAI did not outperform the simpler baseline: TPAI AUROC 0.992 vs ΔTTP 1.000 on answerable test cases; TPAI did not outperform the simpler baseline Cause: weights were derived on an easy development set (AUROC 1.0 for every metric) so they carried no information. Fix: add a harder DEVELOPMENT set (mild severity, high noise; seeds 20000+) and re-derive weights there; evaluate on a NEW test set (seeds 60000+).
- **T4** — 21 'noise_low' test cases were labelled POSITIVE without impairment in the generator: 21 'noise_low' test cases were labelled POSITIVE without impairment in the generator Cause: evaluation-set labelling bug in synth_sets.py (not a system error). Fix: expected outcome derived from generator truth; synth_sets fixed.

## Known open weaknesses
- Experiment B: 5 % curve noise can push TPAI above threshold.
- Segmentation Dice 0.62 on real DSA (target 0.80).
- Coverage 51.0 %: large motion, missing frames and short acquisitions are refused.
