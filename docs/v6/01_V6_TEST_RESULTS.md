# V6 one-sided reperfusion grading — TEST results on real patients (scored once)

Research Use Only. Pre-registration: `00_V6_PREREGISTRATION.md` (commit `3b29767`, before any V6 feature was computed).
Freeze: commit `5b93d9e` (frozen SHA-256 `7f5c07ae…9934`), before any TEST run was featurised. Raw output:
`evidence/test_results.json`. TEST runs featurised: 222 / 222, 0 failures.

## Results
| Endpoint | n (poor / good) | AUROC | 95 % CI (patient-cluster bootstrap) | Verdict |
| --- | --- | --- | --- | --- |
| **Primary:** poor (T0–T2A) vs good (T2B–T3), **lateral (S) TEST runs** | 111 (54 / 57) | **0.722** | 0.618 – 0.810 | **SUPPORTED** |
| Secondary: T2A vs T2B/T2C/T3, lateral TEST runs | 74 (17 / 57) | 0.747 | 0.608 – 0.864 | SUPPORTED |
| Secondary: poor vs good, frontal (C) TEST runs (disclosed: already scored by V5) | 111 (54 / 57) | 0.708 | 0.607 – 0.799 | SUPPORTED |

Development cross-validated AUROC was 0.729; TEST came out at 0.722 (lateral) and 0.708 (frontal), so the
development estimate held. On the same frontal TEST runs, the earlier pre-registered V5 index scored 0.588
(NOT SUPPORTED).

## What this means
- First pre-registered positive result of the platform **on real patient angiograms**: from a single unilateral DSA
  run, without a contralateral reference, V6 separates poor from good reperfusion better than chance, on unseen patients.
- It also separates T2A from T2B and better (the clinically central boundary), on unseen patients.

## What it does not mean
- mTICI grades **reperfusion extent**; it is not a no-reflow reference standard. V6 grades reperfusion extent, not
  tissue no-reflow.
- AUROC 0.72 is moderate: useful as a research signal, not accurate enough for an individual clinical decision.
- Single-centre dataset, run-level labels, patient identity only from the case-number rule.
- The model is a statistical combination of image features; it does not explain mechanism.
- Not clinically validated; not a medical device.
