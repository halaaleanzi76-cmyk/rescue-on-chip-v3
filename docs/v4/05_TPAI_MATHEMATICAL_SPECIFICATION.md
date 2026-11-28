# 05 — TPAI: Temporal Perfusion Asymmetry Index (mathematical specification)

Implementation: `artifacts/api-server/v4/tpai.py`. Frozen configuration: `v4/config.json` version **v4-frozen-3**
(SHA-256 `cf5dea4c2a4922affe51c561d3b77410a39fb43f4dca626a2824c05ef34455ac`, commit `4f45464`).

TPAI is a reproducible **research index** of temporal contrast-flow asymmetry between two territories. It is not a
perfusion measurement, not a diagnosis and not a probability.

## 1. Input curves
For each hemispheric territory (image left / right of the detected midline, upper 62 % of the image) the signal is the
mean log-subtracted opacification over the vessel mask `v(t)` and over a parenchymal ROI (non-vessel pixels above the
60th percentile of maximum opacification) `p(t)`. The territory curve is

    c(t) = v(t) + 2 · p(t)

(the parenchymal phase is weighted because it carries the microvascular information). Curves are smoothed with a
Gaussian of σ = 1 frame (added after Experiment B finding B2) and baseline-corrected by the median of the first 2 frames.

## 2. Features per territory
| Symbol | Definition |
| --- | --- |
| P | max c(t) |
| TTP | time of the maximum, refined by parabolic interpolation over the 3 samples around the peak |
| AT | first time c(t) ≥ 0.1·P (linear interpolation) |
| WIS | max over t of Δc/Δt |
| AUC | ∫ max(c,0) dt over the acquisition (trapezoid rule) |
| MTT | ∫ t·max(c,0) dt / AUC − AT (first-moment transit proxy) |
| WO | 1 − c(t_end)/P (wash-out completeness) |

## 3. Asymmetry components
Affected side A = territory with the later TTP (ties: lower AUC). Reference R = the other territory.

    d1 = |TTP_A − TTP_R| / 2 s
    d2 = |AT_A − AT_R| / 1 s
    d3 = |ln(AUC_A / AUC_R)| / ln 2
    d4 = |ln(WIS_A / WIS_R)| / ln 2
    d5 = |MTT_A − MTT_R| / 2 s

Normalisation constants (2 s, 1 s, ln 2) were fixed a priori (physiologically meaningful unit changes), not fitted.

## 4. Index

    TPAI = 1 − exp( − Σ_i w_i d_i / Σ_i w_i ),     TPAI ∈ [0, 1)

Expected behaviour: 0 for identical curves; strictly increasing in every |d_i|; saturates towards 1; each component of
size 1 (e.g. a 2 s TTP difference alone) gives 1 − e^(−w_1/Σw).

## 5. Weights (development data only)
w_i ∝ max(Cohen's d_i, 0) between impaired and normal development cases (DEV seeds 10000–10339 clean + DEV-HARD seeds
20000–20159), normalised to sum 1:

| d1_ttp | d2_arrival | d3_auc | d4_washin | d5_mtt |
| --- | --- | --- | --- | --- |
| 0.2222 | 0.2877 | 0.1692 | 0.1783 | 0.1426 |

## 6. Threshold
Youden's J maximised on the same development data: **threshold = 0.0728**. The held-out test sets were never used.

## 7. Missing data
A component is missing if a needed feature is undefined (flat curve, no peak, non-positive AUC or WIS). If more than 2
of 5 components are missing, TPAI is undefined and the guardrail abstains. Otherwise weights are renormalised over the
available components.

## 8. Reference-territory validation (no unvalidated fallback)
The comparison is issued only if: both territories reach peak SNR ≥ 3 (both opacified; fix B1), both TTPs are defined,
the vessel-extent ratio between sides lies in [0.4, 2.5], the reference territory washes out (WO ≥ 0.35), and the
affected peak lies inside the acquisition window (fix T1). No alternative reference has been independently validated,
so when the contralateral reference fails the system **abstains**.

## 9. Sensitivity (Experiment B, frozen configuration)
Monotone in delay, signal loss and transit prolongation; symmetric curves give ~0; invalid reference detected.
Known weakness: curve noise of 5 % of the peak (unsmoothed) can exceed the threshold (see `15_FAILURE_CASES.md`).

## 10. Comparison with simpler metrics
See `14_TEST_RESULTS.md` (TEST-2): TPAI is compared with ΔTTP, Δarrival, |log AUC ratio| and ΔMTT on the same cases.
