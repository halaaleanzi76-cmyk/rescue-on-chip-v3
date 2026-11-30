# V5-answer — always return a result, with an honest confidence tier (protocol, written before TEST-3 exists)

Research Use Only. All numbers below are **synthetic development data**. No clinical claim.

## What changes vs V4
V4 withholds a result in 49 % of TEST-2 cases. 150 of those 255 have no valid answer (corrupted, truncated, no
reference territory, not a DSA run); 105 were answerable cases that V4 held back (motion, missing frames, noise, timing
censored, low reliability score).

V5-answer is a layer on top of the frozen V4 pipeline (`v4/` and `v4/config.json` untouched, SHA unchanged). Every
input now gets one of two results:

| Result | When | What the user sees |
| --- | --- | --- |
| **ANSWER** + tier HIGH / MODERATE / LOW | the input contains timing information for both territories | finding, calibrated probability (synthetic), tier, expected accuracy of that tier on development data, the limiting factors |
| **INPUT REPORT** | the input does not contain the information (unreadable, too short, no contralateral filling, not a DSA run) | the exact problem and how to fix the acquisition. No perfusion finding is invented |

The unchanged V4 decision is always shown next to the V5 result (`v4` field), so the V4 abstention stays visible.
Mechanism (blood- vs vessel-associated) is still never inferred from DSA alone.

## Rules (fixed now)
1. Probability: logistic regression on Δarrival, ΔTTP, |log AUC ratio|, ΔMTT, TPAI (standardised, L2, C = 1), fitted on
   development data only.
2. Tier: HIGH if |p − 0.5| ≥ high_margin and V4 reliability ≥ high_reliability; MODERATE with the lower pair; else LOW.
   Thresholds by grid search on development data: HIGH error ≤ 2 %, MODERATE error ≤ 10 %.
3. Caps: any V4 stop reason that is not an input stop → tier at most MODERATE. A V4 "out-of-distribution" stop that is
   explained by measured motion (1.5 px < shift ≤ 20 px) and is the only stop → answer, tier at most LOW.
4. **Censored delay (new evidence):** if the only V4 stop is "affected-territory peak after the acquisition window" while
   the reference territory completed its passage, the affected territory is still filling when the reference has washed
   out. V5 answers POSITIVE (MODERATE) and reports the delay as a **lower bound** (t_end − TTP_reference ≥ 0.5 s).
5. Input stops (→ INPUT REPORT): < 8 frames, acquisition too short, no contralateral filling, vessel extent not
   comparable, reference not washed out, out-of-distribution, ≥ 3 corrupted frames, features not computable.

## Development results (V4 dev + devhard, 500 cases; draft before dev3)
| Output | n | accuracy |
| --- | --- | --- |
| ANSWER HIGH | 353 | 99.2 % |
| ANSWER MODERATE | 6 | 100 % |
| ANSWER LOW | 42 | 66.7 % (best estimate, labelled as such) |
| Censored-delay ANSWER | 31 | 100 % (0 on unanswerable cases) |
| INPUT REPORT | 68 | 60 unanswerable + 8 answerable |

Answers given on unanswerable development cases: 0.
Known weakness: mild impairment (severity 0.10–0.35) is often called negative (LOW or MODERATE tier).

## Steps still to run (in this order; each blocked until the machine is free of the AmTICIS jobs)
1. `python -m v5_answer.make_test3 dev3`: 160 extra development cases (missing frames, large motion, mixed, noisy
   impaired, mild, normal; seeds 30000+).
2. `python -m v5_answer.calibrate v5-answer-frozen-1` → write the SHA-256 to `v5_answer/FROZEN_SHA256`; commit (freeze).
3. Only then: `python -m v5_answer.make_test3 test3` (seeds 70000+, same 13-category design as TEST-2; refuses to run
   if the config hash differs) and evaluate **once**.

## Primary TEST-3 endpoints (fixed now)
- HIGH-tier error rate (the "confident incorrect" analogue). Target ≤ 3 %, compared with V4's 2.1 % on TEST-2.
- Fraction of all cases answered at HIGH tier (V4 coverage on TEST-2: 51 %).
- Fraction of answerable cases that receive an ANSWER (any tier). Target ≥ 95 %.
- Answers on unanswerable cases, by tier. Any HIGH-tier answer on an unanswerable case counts as a confident error.
- Accuracy per tier with 95 % bootstrap CI, and whether the development accuracies hold.
TEST-3 results are reported as they come out, including if a target is missed.

## Freeze — v5-answer-frozen-1 (committed before TEST-3 was generated)
Config SHA-256: `81b61932927fa758bdd6ad08d987c822cdec351af98242abe1b3aebdc66726f6` (`v5_answer/FROZEN_SHA256`).
Calibrated on V4 dev + devhard + dev3 (660 synthetic cases). Tiers: HIGH |p−0.5| ≥ 0.30; MODERATE ≥ 0.25; else LOW.

| Output (development data) | n | accuracy |
| --- | --- | --- |
| ANSWER HIGH | 420 | 99.3 % |
| ANSWER MODERATE | 27 | 96.3 % |
| ANSWER LOW | 59 | 71.2 % |
| Censored-delay ANSWER | 50 | 100 % (0 on unanswerable) |
| INPUT REPORT | 104 | 60 unanswerable + 44 answerable |

Decision made on development data before freezing: 35 of the 44 answerable INPUT REPORTs are large-motion runs (measured
shift > 20 px) whose image descriptors overlap genuinely non-DSA inputs (textures with registration shift ≈ 117 px).
Answering them would also answer non-DSA inputs, so they stay INPUT REPORTs. The message now names severe motion as the
likely cause and asks for a repeat acquisition.
