# 20 — Hackathon readiness report

Research Use Only. Not clinically validated or approved. Every number below links to a file in `docs/v4/evidence/`,
`docs/v5_answer/` or a commit.

## Verdict: **PARTIALLY READY**
The prototype works end to end on real files: upload, analysis, four-colour result, simulation, Arabic and English. Its
safety behaviour is measured. On real patients, a new one-sided method (V6) graded reperfusion on unseen patients with
AUROC 0.72 (pre-registered, scored once): the first positive real-patient result. Using both views of the same injection
(V7, pre-registered nested cross-validation on 411 injections) raised this to **AUROC 0.77** [0.73–0.82], a supported
+0.07 over the one-view design. Both run inside the dashboard and the live hospital demo (frozen, hash-checked). Limits:
single centre, V7 is cross-validated rather than externally tested, no no-reflow labels exist; V4 was INCONCLUSIVE and V5
NOT SUPPORTED on the same data.

## Score (evidence-based, out of 100)
The "innovation" criterion is **excluded from all scores at the team's request**. Innovation is presented descriptively
(poster section and `17_NOVELTY_AND_PRIOR_ART_REPORT.md`). The remaining five criteria are rescaled to 100. Judges may still score
innovation themselves.

| Criterion | Score | Evidence |
| --- | --- | --- |
| Interface and design | 8/10 | bilingual RTL UI; Arabic text for all backend messages (`v4-backend-ar.ts`); screenshots and demo `docs/v4/screenshots/`, `docs/v4/video/` |
| Working functionality | 9/10 | 37 E2E passed, 0 suites failed (`logs/v4_test_all.log`); 30 blind uploads through the real UI; V6 one-sided and V7 two-view grades integrated (E2E on real AmTICIS runs); live hospital demo: cath-lab simulator → Orthanc PACS → platform, 4 cases end to end (`demo/hospital_sim`) |
| Scientific safety | 8/10 | confident errors 33.5 % → 2.1 % (synthetic); 100 % of unanswerable inputs refused; 98.5 % refusal on out-of-scope real runs, but the 22 runs it issued were all POSITIVE (−1) |
| Real-world evidence | 8/10 | segmentation Dice 0.767 [0.748, 0.785] on real DIAS, statistically comparable to the best published 0.782 (was 0.62); three pre-registered real-patient studies on AmTICIS: V4 INCONCLUSIVE, V5 NOT SUPPORTED, **V6 SUPPORTED (AUROC 0.722 on unseen patients)**; but acquisition length alone scores 0.70 and V6 adjusted for it 0.69 (post-hoc); **V7 two-view IMPROVEMENT SUPPORTED: AUROC 0.77 [0.73–0.82] cross-validated on 411 injections, frame-trend removed 0.77, frame count alone 0.61**; single centre, not externally tested, not no-reflow |
| Speed | 7/10 | `13_BENCHMARK_RESULTS.json`: compute median 1.87 s, p95 2.52 s (< 3 s); HTTP end-to-end median 4.47 s |
| **Total** | **40/50 = 80/100** | |

Earlier assessments in this round: 66/100 with innovation, 70/100 without it, 72/100 after the speed-up (before V6), 76/100 with V6 as a separate script (same five criteria, before the real-patient studies and the speed-up). V7 strengthens real-world evidence within the 8/10 band (it is still single-centre and cross-validated); a 9 needs an external centre.

## What changed during this round
| Area | Change | Evidence |
| --- | --- | --- |
| Speed | threaded, output-identical pipeline (1.88× faster under load; bit-identical on 36 inputs) | `evidence/speedup2_verification.json` |
| Arabic | every backend headline, reason, assumption and parameter status translated; the result card no longer mixes languages | `e2e/v4.spec.ts` (Arabic test) |
| Viewer | opens paused on the peak-opacification frame | dashboard |
| Real patients | V4 frozen study (822 runs) and V5 one-sided study (411 frontal runs, train/test by patient cluster), both pre-registered and scored once | `AMTICIS_V4_RESULTS.md`, `AMTICIS_V5_RESULTS.md` |
| Always-answer research add-on | V5-answer (API `/api/v5/*`) gives every answerable input a result with a confidence tier: 91.9 % answered vs V4 71.4 %; confident errors 0.4 % vs 1.7 % (synthetic) | `docs/v5_answer/01_TEST3_RESULTS.md` |

## Requirement status
| Requirement | Status |
| --- | --- |
| Upload a real DSA file and get a result | PASS |
| Four engines (vessels, TPAI, guardrail, twin) | PASS |
| Four-colour output including GRAY "mechanism indeterminate" | PASS |
| Segmentation Dice ≥ 0.80 on real DSA | PARTIAL: 0.767 [0.748, 0.785], statistically comparable to the best published 0.782; 0.80 not met (human inter-annotator 0.82) |
| TPAI better than simpler metrics | v2 NON-INFERIOR (ties Δarrival, 0.9997); not superior |
| Guardrail reduces confident errors | PASS (synthetic) |
| Mechanism identification from DSA | FAIL by design (not identifiable); reported as GRAY: PASS |
| Digital twin numerically accurate | PASS (max error 5e-4) |
| Processing < 3 s | PASS for compute (p95 2.52 s); HTTP end-to-end 4.47 s |
| Detection on real patients | BLOCKED for no-reflow (no labels). Reperfusion grading (mTICI): V6 PASS, AUROC 0.722 held-out; V7 two-view PASS, AUROC 0.77 cross-validated; both shown in the dashboard |
| Bilingual UI, Research Use Only labelling | PASS |
| Original Rescue-on-Chip infrastructure preserved | PASS |

## What would stop a first place
1. A judge asks "does it work on patients?" The honest answer is "yes for reperfusion grading: 0.77 with both views (cross-validated, 411 injections) and 0.72 held-out with one view; not shown for no-reflow". Prepare answer 16a/16b in
   `31_JUDGING_PREPARATION_EN.md`.
2. TPAI, the named index, is not better than the simpler arrival-time difference.
3. Segmentation is below target (0.62).
4. Strong competitors with large private clinical datasets.
