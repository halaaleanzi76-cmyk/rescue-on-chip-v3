# V6 — post-hoc acquisition-confound check (NOT pre-registered; done after TEST was scored)

Question raised in review: could V6 be detecting acquisition differences rather than reperfusion?
The frozen model was not changed; nothing here alters the pre-registered results in `01_V6_TEST_RESULTS.md`.

## Frame count is strongly related to the grade in AmTICIS
| | mean frames, poor (T0–T2A) | mean frames, good (T2B–T3) |
| --- | --- | --- |
| Development (600 runs) | 31.8 | 28.5 |
| TEST lateral (111) | 35.3 | 25.7 |
| TEST frontal (111) | 34.5 | 26.5 |

Poorly reperfused runs are longer. A plausible clinical reason is that operators keep acquiring to watch slow or late
filling, but this is an acquisition choice, not an image measurement.

## Does V6 add image information beyond frame count? (TEST)
| | Lateral (S) | Frontal (C) |
| --- | --- | --- |
| V6 (pre-registered) | 0.722 | 0.708 |
| Frame count alone (logistic fitted on development, applied to TEST) | 0.703 | 0.675 |
| **V6 score with the frame-count trend removed** (slope from development) | **0.694** [0.588 – 0.782] | **0.683** [0.580 – 0.776] |
| Frame count + V6 combined (fitted on development) | 0.735 | 0.711 |
| V6 within frame-count tertiles (short / middle / long) | 0.65 / 0.76 / 0.72 | 0.59 / 0.69 / 0.78 |

Correlation of V6 score with frame count: 0.31 (lateral), 0.26 (frontal), even though frame count is not a V6 input.

## Interpretation
- V6 carries image information that is **independent of acquisition length**: after removing the frame-count trend it
  still separates poor from good reperfusion (0.69 lateral, 0.68 frontal; CI lower bounds above 0.5).
- But on this dataset **frame count alone is almost as predictive** (0.70 lateral). So V6's added value over a trivial
  acquisition proxy is modest, and part of its score tracks acquisition length.
- In a dataset where acquisition length is standardised, V6 performance is expected near the residual estimate
  (≈ 0.68–0.69), not 0.72. This is post-hoc and must be confirmed prospectively.
- Image size was not stored in the feature records, so it could not be checked here.
