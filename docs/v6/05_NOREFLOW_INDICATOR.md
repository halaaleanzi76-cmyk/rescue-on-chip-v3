# Microvascular Transit Score (MTS) — a DSA no-reflow indicator (development report)

Research Use Only. Code: `artifacts/api-server/v6_onesided/noreflow.py` (separate from the frozen V6 model; `features.py`
and `frozen/` unchanged).

## Why
mTICI (what V6 grades) measures how much of the territory is reperfused. Tissue no-reflow is different: the artery and
territory are open, but blood moves slowly or not at all through the microvessels. Published work measured this from
DSA through delayed tissue transit and slow washout: DSA-NRP (UCLA; decay time, peak slope and plateau were its top
markers; reference ≥ 15 % rCBF/rCBV reduction on MR perfusion), Singer et al. (prolonged microvascular transit on
parametric colour-coded DSA), Ji et al. (prolonged microcirculation time and outcome). Physical basis: indicator-dilution
theory, where mean transit time = volume / flow (Meier & Zierler 1954).

## What MTS measures
From one post-thrombectomy run: the arterial curve (brightest 1 % of vessel pixels) and the curve of the opacified
tissue outside vessels. **Retention** = normalised tissue signal minus normalised arterial signal **three arterial-bolus
widths after the arterial peak**: how much contrast the tissue still holds after the feeding artery has emptied.
Measuring time in bolus widths cancels the frame rate. Measuring at a fixed point after the arterial peak, rather than at
the end of the run, keeps acquisition length out of it. That matters because end-of-run washout was cut off in most real
runs and would reintroduce the frame-count confound. MTS = z-score of retention against well-reperfused development runs
(mTICI 3). With both projections of the same injection, the two z-scores are averaged.

## How the marker was chosen (development and synthetic data only; no TEST run used)
Five candidate markers were tried on 76 development frontal + lateral pairs (same injection, two projections).
**Cross-view agreement** (Spearman) is used as a reliability check: the same physiology should give the same value.

| Candidate | Agreement between views (real, dev) | Synthetic: impaired vs normal AUROC | Synthetic: correlation with true tissue flow |
| --- | --- | --- | --- |
| **retention (3 bolus widths)** | **0.46** | **0.826** | **−0.687** (less flow → more retention, as physics predicts) |
| half-maximum arrival delay | 0.36 | 0.340 (wrong direction) | +0.475 (wrong direction) |
| rise-time ratio | 0.28 | — | — |
| peak-slope ratio | 0.29 | — | — |
| peak-time delay | 0.25 | — | — |

Synthetic set: 60 one-sided runs from the independent generator (30 with microvascular impairment of four mechanisms and
severity 0.2–0.95, 30 normal), converted to DSA by log-subtraction of the pre-contrast frames, as an angiography system
does. Raw rows: `evidence/noreflow_synthetic_validation.json`. Development pilot: `evidence/noreflow_marker_pilot_dev.json`.

## What this shows and what it does not
- **Shows:** under the physics of indicator dilution (synthetic), MTS tracks microvascular impairment
  (AUROC 0.83, ρ = −0.69 with true flow). On real AmTICIS images the measurement is reproducible between projections only
  moderately (ρ = 0.46 for one view; the two-view average has an expected reliability of about 0.63 by Spearman-Brown).
- **Does not show:** that MTS detects tissue no-reflow in patients. No public dataset pairs DSA with a perfusion
  reference. Real-patient validation is Study B in `04_EXTERNAL_VALIDATION_AND_OUTCOME_PLAN.md`, with the pre-specified
  reference ≥ 15 % rCBF/rCBV reduction, or Tmax > 6 s.
- The reference distribution comes from mTICI-3 runs, some of which will themselves have no-reflow (about 20–30 % in the
  literature). The percentile is therefore relative to "typical well-reperfused runs", not to healthy tissue.

## Correct wording for the platform and the poster
"No-reflow indicator (microvascular transit score), built on published angiographic markers; tracks microvascular
impairment in simulation; validation against perfusion imaging in patients is the next study." Not: "measures no-reflow".

## Reference and failure rate (development clusters, mTICI 3 runs, both views)
- 186 mTICI-3 development runs processed; **164 usable** (reference median retention 0.736, IQR 0.395).
- Not computable: 19 runs with too little opacified tissue outside vessels, 1 run with fewer than 6 frames
  (**20 / 186 = 11 %**). 2 more runs failed for machine-memory reasons only (very large 1024 × 1024 images).
- The platform reports "indicator not computable" with the reason in those cases.
- Files: `evidence/noreflow_reference.json`, `evidence/noreflow_reference_runs.jsonl`.
