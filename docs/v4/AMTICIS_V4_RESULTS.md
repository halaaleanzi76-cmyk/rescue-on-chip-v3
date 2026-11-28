# V4 frozen pipeline on real patients (AmTICIS) — results

Pre-registered plan: `AMTICIS_PREREGISTRATION.md` (amendments 1–4, all committed before the analysis was run).
Configuration: **v4-frozen-3**, SHA `cf5dea4c…455ac` (checked at start). Each run was analysed once, without tuning.
Raw per-run output: `evidence/amticis_runs.jsonl` (822 lines). Statistics: `evidence/amticis_results.json`.

## Data
AmTICIS (Zenodo 17790966; Xu W et al., *Med Image Anal* 2025). There are 822 DSA runs: 411 frontal (C) and 411 lateral (S),
each with an expert mTICI grade. The injections are **unilateral**, the runs are already subtracted, and no frame rate is
given (4 frames/s was assumed, as pre-registered). The label is mTICI poor (T0/T1/T2A) vs good (T2B/T2C/T3). mTICI grades
reperfusion extent; it is **not** a no-reflow reference. Unreadable files: 0.

## Outcomes

| View | Runs | Abstained (GRAY) | Issued | Issued by grade |
| --- | --- | --- | --- | --- |
| Frontal (primary) | 411 | 405 (98.5 %) | 6, all POSITIVE | T0 2, T2A 2, T3 2 |
| Lateral (descriptive) | 411 | 395 (96.1 %) | 16, all POSITIVE | T0 2, T1 2, T2A 1, T2B 1, T3 10 |

Most frequent abstention reasons (frontal; a run can have several reasons):

| Reason | Runs |
| --- | --- |
| Out-of-distribution (does not resemble the development DSA) | 374 |
| One territory not opacified (no contralateral filling) | 157 |
| Affected-territory peak outside the acquisition (timing censored) | 145 |
| No washout of the reference territory | 134 |
| Low contrast-to-noise | 86 |
| Acquisition too short | 79 |
| Motion too large | 74 |

Median compute time per run: 6.3 s. These are larger, longer runs than the benchmark input, analysed under concurrent
load.

## Pre-registered tests (frontal)

| Test | n (poor / good) | AUROC | 95 % CI | Verdict |
| --- | --- | --- | --- | --- |
| Q2 primary: TPAI | 6 (4 / 2) | 0.25 | 0.00–0.75 | **INCONCLUSIVE** (fewer than 30 runs) |
| Q3: Δarrival | 6 (4 / 2) | 0.13 | 0.00–0.60 | INCONCLUSIVE |
| Q3: ΔTTP | 6 (4 / 2) | 0.00 | — | INCONCLUSIVE |

## Interpretation
1. **The expected result occurred.** V4 compares left with right. In a unilateral injection the reference hemisphere does
   not fill, so V4 has no valid comparison. The guardrail refused 98.5 % of these runs and gave the stated reasons. It did
   not guess.
2. **The guardrail is not perfect on out-of-scope data.** Six frontal runs and 16 lateral runs passed every check and were
   all called POSITIVE, including 2 frontal and 10 lateral T3 (complete reperfusion) runs. These are outputs the platform
   should not have issued. A future guardrail should refuse when the injection is detected as unilateral, instead of
   relying on the out-of-distribution score and the opacification check.
3. **V4's discriminative value on real patients is untested,** not disproven. The data contain too few issued runs to
   measure it. A bilateral (aortic arch or both carotid) DSA dataset with reperfusion labels is needed.
4. The one-sided V5 index, which was designed for unilateral runs, was tested separately and was **NOT SUPPORTED**
   (AUROC 0.588, 95 % CI 0.475–0.697; `AMTICIS_V5_RESULTS.md`).
