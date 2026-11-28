# V5-answer — TEST-3 results (scored once, frozen config v5-answer-frozen-1)

Research Use Only. **Synthetic** held-out set: 520 cases, seeds 70000+, generated after the freeze (commit `b2a4bea`),
same 13-category design as V4 TEST-2. Config SHA-256 `81b61932…726f6`, checked by the scoring script.
Raw rows: `test3_results.rows.json`. Summary: `test3_results.json`.

## Pre-registered endpoints
| Endpoint | Target | Result | Verdict |
| --- | --- | --- | --- |
| HIGH-tier error rate | ≤ 3 % | **0.8 %** (2 / 248) [95 % CI 0.0–2.1 %] | MET |
| Answers on unanswerable cases | none at HIGH | **0 of 150** at any tier (all received an INPUT REPORT) | MET |
| Answerable cases that receive an ANSWER (any tier) | ≥ 95 % | **91.9 %** (340 / 370) | **NOT MET** |
| Fraction of all cases answered at HIGH tier | report (V4 coverage 51 %) | **47.7 %** | not higher than V4 coverage |
| Tier accuracies hold vs development | report | HIGH 99.2 % (dev 99.3 %) · MODERATE 100 % (dev 96.3 %) · LOW 77.8 % (dev 71.2 %) · censored delay 45 / 45 | held |

## Same TEST-3 cases, V4 vs V5-answer
| | V4 (frozen-3) | V5-answer |
| --- | --- | --- |
| Answerable cases with a result | 71.4 % | **91.9 %** |
| Answerable cases with a correct result | 68.9 % | **89.7 %** |
| Confident errors (V4 issued + wrong / V5 HIGH + wrong), per all cases | 1.7 % (9) | **0.4 %** (2) |
| Unanswerable inputs given a perfusion finding | 0 | 0 |

## Where it still fails
- **Mild impairment** (severity 0.10–0.30): all 8 wrong answers are in this category, all are missed impairments
  (called NEGATIVE). 6 were labelled LOW tier (presented as best estimate only), **2 were HIGH tier**: these are the
  only confident errors.
- **Large motion**: 24 / 30 still get an INPUT REPORT (severe-motion wording). This is the main reason the ≥ 95 % target
  was missed. Decided before freezing: their descriptors overlap non-DSA inputs, so answering them would also answer
  non-DSA files.
- Moving answers out of V4 abstention mostly landed in MODERATE (missing frames 22, mixed mechanism 17, clean impaired
  16), not HIGH. So the HIGH-tier share is not larger than V4 coverage.

## What can be claimed
On synthetic held-out data, V5-answer gives a result to 92 % of answerable cases (V4: 71 %). Confident errors are lower
than V4 on the same cases (0.4 % vs 1.7 %). It gave no perfusion finding on any of the 150 unanswerable inputs. The
coverage target of 95 % was not met. No real-patient or clinical validation; the real-data AmTICIS study of a separate
one-sided V5 index was NOT SUPPORTED (AUROC 0.588), which is a reminder that synthetic performance does not transfer
automatically.
