# 31 — Judging preparation (English)

Use only measured numbers. If unsure, say "we have not measured that".

## 30-second pitch
Opening a blocked brain artery does not always restore blood flow to the tissue — this is called no-reflow. Rescue-on-Chip V4
analyses the angiogram right after the procedure, measures whether contrast flows later or weaker on one side, and — most
importantly — refuses to answer when the images are not reliable. In 520 held-out synthetic tests it cut confident wrong
answers from 34 % to 2 %. It is a research prototype, not a medical device.

## 60-second pitch
Thrombectomy can reopen the artery, yet some patients still have poor tissue perfusion, and they do as badly as if the
procedure had failed. Rescue-on-Chip V4 takes the angiography file, extracts the vessels with a model trained on real
angiograms, compares contrast timing between the two hemispheres, and a reliability guardrail decides whether a result can
be issued. If impairment is suspected, we do not pretend to know the cause: angiography alone cannot separate blood from
vessel causes — we proved different causes can give identical images. A digital twin then simulates hypothetical treatments
as a range. Result: confident errors 2.1 % versus 33.5 % without the guardrail; segmentation Dice 0.767 on real DSA (comparable to the best published 0.782).

## Three-minute presentation (structure)
1. **0:00 Problem (30 s)** — recanalization ≠ reperfusion; Ng et al., Stroke 2025.
2. **0:30 What we built (40 s)** — live demo: Case 1 green, Case 2 gray "mechanism indeterminate", Case 3 abstains with reasons.
3. **1:10 How it works (30 s)** — five-step workflow.
4. **1:40 Evidence (50 s)** — 2.1 % vs 33.5 %; 100 % refusal of unanswerable inputs; Dice 0.767 real (≈ best published 0.782); twin error < 0.05 %; frozen settings before testing.
5. **2:30 Honesty and next step (30 s)** — synthetic detection, TPAI did not beat arrival time, no clinical validation; next: real reperfusion-graded data and the Rescue-on-Chip assay.

## Simple-English version (for non-native speakers)
"After we open the artery, the brain tissue sometimes still does not get blood. Our software looks at the X-ray video of the
vessels. It checks if the dye arrives late on one side. If the video is bad, the software says: I cannot answer. In our tests
this reduced wrong confident answers from 34 out of 100 to 2 out of 100. The tests were with computer-made videos. We still
need real patient data."

## Live demonstration script
1. Open http://localhost:5173 (English). Point at the "Research Use Only" badge.
2. Case 1 → GREEN. Show the viewer: play, frame slider, Original/Processed, vessel overlay, contrast-flow map.
3. Case 2 → GRAY "Perfusion impairment suspected — mechanism indeterminate". Explain why not red/yellow.
4. Press SIMULATE TREATMENT → baseline, simulated, improvement and range; open "Assumptions".
5. Case 3 → GRAY with the reasons ("acquisition too short").
6. Case 4 → YELLOW only because synthetic independent evidence was supplied (open the evidence panel).
7. Upload `docs/v4/demo_inputs/case1_SYNTHETIC.dcm` to show real file processing.

## Backup plan (no internet)
Everything runs on localhost; internet is not needed. If the laptop fails: show `docs/v4/screenshots/` and the blind-test
screenshots; keep the poster metrics in memory.

## Thirty difficult questions
1. **What is genuinely new?** — Not the components. The integration: a pipeline that refuses unreliable answers and never infers blood- vs vessel cause from angiography alone, with measured proof that it matters (2.1 % vs 33.5 % confident errors).
2. **Why better than conventional quantitative DSA?** — Detection is not better (AUROC similar). It is safer: it refuses unreliable inputs (100 %) and separates findings from hypotheses.
3. **How do you distinguish no-reflow from other causes?** — We cannot fully. The reference-territory check refuses non-filling territories (occlusion, one-sided injection); residual distal emboli and incomplete recanalization are not separated — stated as a limitation.
4. **How do you distinguish blood- vs vessel-associated mechanisms?** — Not from DSA. We showed different mechanisms give identical images. Red/yellow appear only with independent evidence, e.g. the Rescue-on-Chip crossover assay.
5. **What is TPAI?** — A 0–1 index combining differences in arrival time, time to peak, wash-in, area and transit between hemispheres; weights from development data only.
6. **How was TPAI validated?** — Controlled curves (6/7 checks) and 520 held-out synthetic cases. It did not outperform arrival-time difference. No real-image validation yet.
7. **How many real patients?** — 20 real DSA sequences for segmentation testing (plus 60 unlabelled clips). Patient IDs are not available, so we cannot count patients.
8. **Synthetic or real?** — Segmentation: real. Detection and guardrail: synthetic. Clinical: none.
9. **How do you prevent confident wrong outputs?** — Hard stop rules (frames, motion, passage, reference, out-of-distribution) plus a reliability threshold set on development data.
10. **What does the reliability score mean?** — Data quality 0–100. Not a probability of being correct.
11. **How accurate is the digital twin?** — Numerically < 0.05 % error vs analytic and independent solvers. Physiologically not validated.
12. **Does the simulation predict treatment response?** — No. Hypothetical scenario range only.
13. **Why no clinical validation?** — Out of hackathon scope; needs labelled patient data and ethics approval. We separated the evidence types clearly.
14. **Strongest result?** — Confident errors 33.5 % → 2.1 % on 520 held-out cases, with frozen settings.
15. **Greatest limitations?** — real-patient grading is single-centre (V7 0.77 cross-validated, V6 0.72 held-out) and not yet externally tested, no-reflow is not yet proven in patients, segmentation 0.72 is below 0.80, and TPAI ties Δarrival rather than beating it.
16. **Next step toward translation?** — A bilateral reperfusion-graded DSA dataset, then a retrospective study with post-procedural perfusion imaging and patient-level splits.
16a. **Did you test it on real patients?** — Yes, on 822 AmTICIS runs, with the plan committed before running and the test set scored once. V4 refused 98.5 % of frontal runs because the injections are one-sided and there is no reference hemisphere; that is the guardrail working, so the test was inconclusive. The 22 runs it did issue were all positive, which shows the guardrail still needs an explicit one-sided check. Our one-sided index V5 was not supported (AUROC 0.588). We report both as they are.
16c. **Why does V4 refuse so often?** — V5-answer now gives every input a result: a finding with a HIGH / MODERATE / LOW confidence tier, or an input report that names the exact problem and fix. On 520 new synthetic cases it answered 92 % of answerable cases (V4: 71 %) with fewer confident errors (0.4 % vs 1.7 %) and gave no finding on any of 150 invalid inputs. This is synthetic only.
16d. **Is your segmentation as good as the best published?** — On the official DIAS test split we score Dice 0.767 (95 % CI 0.748–0.785); the best published method scores 0.782, inside our interval, so there is no statistically significant difference. Two experts drawing the same vessels agree at about 0.82, so no method should be expected far above that.
16b. **So it doesn't work on real patients?** — V4 itself hasn't been shown to detect anything on real patients, and we say that plainly. A new one-sided method, V6, was pre-registered, frozen and then scored once on 111 unseen patients: it separates poor from good reperfusion with AUROC 0.72 (95 % CI 0.62–0.81). Honestly, in this dataset acquisition length alone scores 0.70, and V6 adjusted for it scores 0.69, so its gain over that proxy is modest. That is moderate, single-centre, and about reperfusion extent, not no-reflow; it now runs inside the dashboard: when V4 cannot compare the two sides, V6 gives the one-sided grade beside it. Using both views of the same injection (V7, pre-registered nested cross-validation on 411 injections / 331 patients) raises this to AUROC 0.77 (0.73–0.82), a supported +0.07 over one view; there, acquisition length alone scores only 0.61 and V7 with its trend removed stays at 0.77. Cross-validated, not externally tested. What was shown is that it does not issue confident results on data it can't analyse: 98.5 % refusal with stated reasons.
17. **Why should you win?** — Working prototype on real files, measured safety benefit, and scientific honesty about what is and is not proven.
18. **Why does coverage matter / why only 51 %?** — It refuses bad inputs by design; on clean cases it answers all normal cases correctly. Improving motion handling would raise coverage.
19. **Did you tune on the test set?** — No. Settings were frozen and committed before each test; a new test set was used after fixes.
20. **What failed during development?** — The guardrail first refused the abnormal cases themselves (fixed and re-tested on new data); a label bug in our own test set (disclosed).
21. **Is this similar to iFlow or autoTICI?** — Yes in timing/perfusion measurement; they are validated clinically, we are not. Our difference is abstention and the evidence-gated mechanism layer.
22. **Why not deep learning?** — Small labelled data, no GPU; a hybrid classical model was more reliable. Deep learning is future work.
23. **What about different scanners and frame rates?** — Out-of-distribution checks refuse unusual inputs; multi-vendor testing not done.
24. **How long does it take?** — See benchmark (median and p95 on a 512×512×30 run on a laptop CPU).
25. **Can it work in the angio suite?** — Technically software-only, but no PACS integration or regulatory approval.
26. **Why four colours?** — To separate the imaging finding, the mechanism hypothesis and data quality at a glance.
27. **What if the doctor ignores the gray result?** — Gray explicitly says impairment is suspected when it is; it does not hide findings.
28. **How is this linked to the original Rescue-on-Chip chip?** — The chip's crossover assay is the independent evidence that could support blood vs vessel hypotheses.
29. **Commercial path?** — Research software first; regulatory pathway (SFDA documents drafted) only after clinical validation.
30. **What would change your conclusion?** — If real data showed TPAI does not track perfusion, or the guardrail refuses most real cases, we would redesign the index and thresholds.
