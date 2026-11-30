# 14 — Test results summary

| Experiment | Result | Verdict |
| --- | --- | --- |
| A Segmentation (real DIAS test, 20 seq.) | Dice 0.621 (CI 0.569–0.662) vs best classical 0.450 | PARTIAL (better than baselines, below 0.80) |
| B TPAI controlled curves | 6/7 checks | PARTIAL (noise check fails at 5 % curve noise) |
| C Guardrail (TEST-2, 520 cases) | confident incorrect 2.1 % vs 33.5 % without guardrail; coverage 51.0 % | PASS |
| D Mechanism identifiability | non-identifiable pairs reproduced; platform reports indeterminate | PASS (falsification) |
| E Digital twin numerics | max error 5.1e-04 | PASS |
| F Baseline comparison | see below | TPAI does not beat Δarrival |
| G Ablation | guardrail adds value; TPAI ≈ ΔTTP; DSA→twin link removed | — |
| H Latency (512×512×30, laptop CPU) | warm compute median 1.87 s, p95 2.52 s (100 runs, after the output-identical threading speed-up); real DIAS 800×800×6 median 2.77 s; HTTP end-to-end median 4.47 s, p95 5.91 s; cold start 3.97 s; RSS 253 MB. Previous run: median 3.18 s, p95 3.81 s | PASS for compute (< 3 s); HTTP end-to-end is above 3 s |
| I Blind unseen cases (30, real frontend) | 30 cases: 29 correct, 11 abstained (1 of them answerable), 0 confident wrong | PASS (0 confident errors) |

## TPAI vs simpler metrics (TEST-2, answerable cases with a computable score)
| Score | AUROC | 95 % CI |
| --- | --- | --- |
| TPAI | 0.982 | [0.969, 0.992] |
| ΔTTP | 0.980 | [0.966, 0.992] |
| Δarrival | 0.998 | [0.995, 1.000] |
| |log AUC ratio| | 0.892 | [0.856, 0.925] |
| ΔMTT | 0.867 | [0.825, 0.905] |

TPAI does **not** outperform the single feature Δarrival on these synthetic data (the generator's dominant effect is a delay).
Development-data weights were re-derived on a harder development set after TEST-1 (finding T3); TPAI remained comparable
to ΔTTP and below Δarrival. It is kept as an interpretable composite, not as an innovation claim.
