# 07 — Guardrail validation (Experiment C)

Synthetic robustness cases from the independent generator (repeated perturbations are not independent clinical evidence).
Outcome per case: issued NEGATIVE / issued POSITIVE / ABSTAIN. "Confident incorrect" = issued and wrong, or issued on a case
that has no valid answer (corrupted, truncated, no reference, out-of-distribution).

## TEST-2 — final (frozen v4-frozen-3, 520 cases, seeds 60000+)
| Method | Coverage | Abstention | Selective risk [95 % CI] | Confident incorrect (n) | Sensitivity (issued) | Specificity (issued) | Unanswerable correctly abstained |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A. Conventional temporal analysis (ΔTTP threshold) | 100.0 % | 0.0 % | 33.7 % [29.6 %, 37.7 %] | 33.7 % (175) | 98.6 % | 86.4 % | 0.0 % |
| B. Conventional + TPAI | 100.0 % | 0.0 % | 33.5 % [29.4 %, 37.3 %] | 33.5 % (174) | 99.0 % | 86.4 % | 0.0 % |
| C. TPAI + quality guardrail | 56.0 % | 44.0 % | 11.0 % [7.6 %, 14.7 %] | 6.2 % (32) | 98.6 % | 92.2 % | 86.7 % |
| D. Integrated Rescue-on-Chip V4 | 51.0 % | 49.0 % | 4.2 % [1.9 %, 6.6 %] | 2.1 % (11) | 98.6 % | 92.7 % | 100.0 % |

Risk–coverage curve: `evidence/fig_risk_coverage.png` (threshold sweep shown for illustration only; the frozen threshold was set on development data).

### Per category (TEST-2, method D)
| Category | n | expected +/−/abstain | correct | abstained | wrong | wrong without guardrail (B) |
| --- | --- | --- | --- | --- | --- | --- |
| clean_normal | 60 | 0/60/0 | 60 | 0 | 0 | 0 |
| clean_impaired | 60 | 60/0/0 | 45 | 15 | 0 | 0 |
| noise_low | 40 | 20/20/0 | 36 | 4 | 0 | 0 |
| noise_high | 40 | 23/17/0 | 29 | 8 | 3 | 3 |
| motion_small | 30 | 0/30/0 | 18 | 6 | 6 | 6 |
| motion_large | 30 | 13/17/0 | 0 | 30 | 0 | 13 |
| missing_frames | 40 | 22/18/0 | 15 | 25 | 0 | 0 |
| corrupted | 30 | 0/0/30 | 0 | 30 | 0 | 30 |
| truncated | 40 | 0/0/40 | 0 | 40 | 0 | 40 |
| invalid_reference | 40 | 0/0/40 | 0 | 40 | 0 | 40 |
| ambiguous_mild | 40 | 40/0/0 | 38 | 0 | 2 | 2 |
| mixed_mechanism | 30 | 30/0/0 | 13 | 17 | 0 | 0 |
| out_of_distribution | 40 | 0/0/40 | 0 | 40 | 0 | 40 |

## TEST-1 — first evaluation, BEFORE the documented fixes (v4-frozen-2, 520 cases, seeds 50000+)
| Method | Coverage | Abstention | Selective risk [95 % CI] | Confident incorrect (n) | Sensitivity (issued) | Specificity (issued) | Unanswerable correctly abstained |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A. Conventional temporal analysis (ΔTTP threshold) | 100.0 % | 0.0 % | 31.7 % [27.9 %, 35.8 %] | 31.7 % (165) | 92.1 % | 100.0 % | 0.0 % |
| B. Conventional + TPAI | 100.0 % | 0.0 % | 33.3 % [29.4 %, 37.5 %] | 33.3 % (173) | 89.9 % | 97.8 % | 0.0 % |
| C. TPAI + quality guardrail | 55.6 % | 44.4 % | 12.1 % [8.4 %, 15.9 %] | 6.7 % (35) | 80.6 % | 97.8 % | 92.0 % |
| D. Integrated Rescue-on-Chip V4 | 45.4 % | 54.6 % | 8.1 % [4.7 %, 11.6 %] | 3.7 % (19) | 80.0 % | 100.0 % | 100.0 % |

TEST-1 exposed design failures (T1–T4 in `15_FAILURE_CASES.md`); they were logged before fixing, re-calibrated on development
data only, frozen, and re-tested on the NEW TEST-2 set. TEST-1 numbers are kept unchanged.

## Interpretation
- The guardrail reduces confident incorrect outputs from 33.5 % (TPAI without guardrail) to
  2.1 % (integrated V4) at 51.0 % coverage.
- All unanswerable inputs were refused by V4 (100.0 %).
- It does not abstain on everything: clean normal cases 60/60 issued and correct.
- The reliability score is a data-quality score, **not** a calibrated diagnostic probability.
