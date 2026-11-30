# 16 — Adversarial audit

**Disclosure:** these are structured review passes performed by the same AI agent that built the system, switching to a
reviewer role. They are **not** independent external reviewers. No medical expert, statistician or judge reviewed this work.

## Software integrity review
| Check | Finding | Status |
| --- | --- | --- |
| Hard-coded results / overlays | Dashboard values come from `/api/v4/*`; overlays are PNGs rendered from the computed mask and time-to-peak map of the uploaded input. Blind cases run through the real upload path (Experiment I). | PASS |
| Disconnected UI | Simulation values come from the solver (`/api/v4/simulate`); changing a slider changes the result (E2E test). | PASS |
| Shared decision logic | API, calibration and evaluation call the same `analyze.decide()`. | PASS |
| Fixture leakage | Demo cases are synthetic and labelled; their ground truth is stored separately and not read by the engines. | PASS |
| Silent fallback | Unreadable or corrupt DICOM (compressed DICOM is now converted, and the response reports the source format in `input_conversion`), missing frames, no reference → explicit abstention reason. | PASS |

## Statistical review
| Check | Finding | Status |
| --- | --- | --- |
| Tuning on the test set | Weights/thresholds set on DEV (+DEV-HARD). Freezes committed before test generation: `d7c3479` (v1), `0e0d09f` (v2), `4f45464` (v3). | PASS |
| Repeated testing | TEST-1 was used once with v2; failures led to fixes; the final numbers come from the NEW TEST-2 set evaluated once with v3. TEST-1 numbers are reported, not hidden. | PASS |
| Label error in an evaluation set | 21 TEST-1 `noise_low` cases were labelled positive although the generator never impaired them (bug in `synth_sets.py`). Corrected from the generator's own truth field **after** seeing results; disclosed. TEST-2 had no relabelling. | DISCLOSED |
| Evaluation-script bug | Division by zero when disabling OOD for method C; crashed before any metric was computed; fixed. | DISCLOSED |
| Independence | Synthetic perturbations are not independent patients; DIAS patient IDs unavailable. Confidence intervals are bootstrap over cases/sequences, not patients. | LIMITATION |
| Cherry-picking | All categories reported, including those where V4 abstains on everything (large motion) or still errs. | PASS |
| Easy development data | First DEV set gave AUROC 1.0 for every metric, so its weights carried no information (finding T3) → DEV-HARD added. | DISCLOSED |

## Imaging review
| Check | Finding | Status |
| --- | --- | --- |
| Vessels vs perfusion | UI and docs state that segmentation is not a tissue-perfusion measurement. | PASS |
| Raw vs subtracted input | Auto-detection failed on development data → input mode must be declared. A wrong declaration degrades results. | LIMITATION |
| Real-data segmentation | Dice 0.62 on 20 real sequences, below the 0.80 target. | FAIL vs target |
| Real-data timing analysis | DIAS clips (4–14 frames, arterial phase) are always refused; TPAI has **no** real-image validation. | BLOCKED (no suitable labelled real data) |

## Numerical model review
| Check | Finding | Status |
| --- | --- | --- |
| Solver accuracy | ≤ 5e-4 relative error on reference problems; mass residual ~1e-12. | PASS |
| Identifiability | Twin parameters are not identifiable from DSA; results shown as a range across hypotheses. | PASS |
| DSA → twin input | DSA-derived relative flow had MAE 0.43 vs 0.13 for a constant (Experiment G) → removed; baseline is an assumed range. | FIXED |
| C-DeltaR engine limitation (previous work) | `t_pre` does not affect the pre-switch equilibrium in the experimental switching model (independent audit finding, confirmed). Not used in V4. | DOCUMENTED |

## Medical-claim review
| Claim | Supported? |
| --- | --- |
| Detects no-reflow in patients | **No** — no clinical labels; synthetic validation only. |
| Distinguishes blood- vs vessel-associated mechanisms from DSA | **No** — Experiment D shows structural non-identifiability; the UI says "mechanism indeterminate". |
| Reliability score = probability of correctness | **No** — data-quality score; not calibrated. |
| Simulation predicts treatment response / safety | **No** — hypothetical scenario range. |
| Reduces confident incorrect outputs vs no guardrail (synthetic) | **Yes** — 33.5 % → 2.1 % on TEST-2. |

## Novelty review
See `17_NOVELTY_AND_PRIOR_ART_REPORT.md`. Component novelty: none. TPAI does not beat Δarrival. Defensible claim: the
confidence-graded, evidence-gated integration.

## Hackathon-judge review (simulated)
Strengths: working live demo on uploaded files; unusually honest evidence; clear refusal behaviour.
Likely attacks: "all synthetic", "TPAI is just ΔTTP", "segmentation 0.62", "51 % coverage", "similar tools exist (iFlow,
DSA-NRP)". Answers prepared in `30/31_JUDGING_PREPARATION_*.md`.
