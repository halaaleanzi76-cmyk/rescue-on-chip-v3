# 22 — Final report (English)

Research Use Only. Not clinically validated or approved. Every number links to evidence in `docs/v4/evidence/`,
`docs/v5_answer/` or a commit.

**Final verdict: PARTIALLY READY.** **Score: 80 / 100** (innovation criterion excluded at the team's request).

1. **What changed?** V3 provided the Rescue-on-Chip research tools. V4 adds a DSA upload dashboard with four engines:
   vessel extraction, the TPAI index, a reliability guardrail that issues or abstains, and a digital twin. Results use a
   four-colour output. The UI is fully bilingual, including backend messages. The original infrastructure is preserved.
2. **What is V4?** A software research prototype that quantifies left/right temporal asymmetry of contrast flow after
   recanalization. It abstains when the data do not support a reliable call, and it states that the mechanism (blood vs
   vessel) cannot be determined from DSA.
3. **Does it work?** As software, yes: 37 E2E tests passed, 0 suites failed, and 30 blind uploads went through the real
   UI. As a patient-level detector, it is not yet shown to work.
4. **Functional components:** upload; DICOM input (uncompressed, compressed and one-file-per-frame) and image sequences; log subtraction; segmentation; TPAI;
   guardrail; twin; viewer; simulation; bilingual UI; the one-sided reperfusion grade (V6) inside the dashboard. V5-answer is available as a research add-on through the API only.
5. **Real DSA tested:**
   - 80 DIAS sequences, 20 of them for segmentation testing. Patient independence cannot be verified.
   - 822 AmTICIS runs (411 frontal, 411 lateral) with mTICI grades, clustered by patient using the before/middle/after rule.
6. **Synthetic tests:** 520 cases in the final TEST-2 (1570 across all sets), plus 520 new cases in TEST-3 for V5-answer.
7. **Segmentation:** V4 hybrid 0.62 → final pre-registered ensemble **Dice 0.767 (95 % CI 0.748–0.785) on the official DIAS test split, statistically comparable to the best published result (VSS-Net 0.782, inside our CI); two experts on another centre's DSA agree at 0.82**. The 0.80 aim was not met.
8. **TPAI:**
   - Synthetic: AUROC 0.982 (v1); 0.9997 for TPAI v2 on the new TEST-4.
   - Real patients: INCONCLUSIVE, because only 6 frontal runs were issued.
   - V6 (a new one-sided method) was SUPPORTED on unseen patients: AUROC 0.722 (CI 0.618–0.810). Caveat: frame count alone 0.70; V6 adjusted for it 0.69 (post-hoc).
   - V7 (both views of the same injection) IMPROVED on this: AUROC 0.77 [0.73–0.82], pre-registered nested cross-validation on 411 injections / 331 patients, +0.07 [0.03–0.10] over the one-view design; frame count alone 0.61, V7 with its trend removed 0.77. Cross-validated, single centre.
9. **TPAI vs simpler metrics:** v1 no gain (Δarrival 0.998); the pre-registered v2 ties Δarrival on a new set (0.9997 each): non-inferior, not superior.
10. **Guardrail:** confident errors fell from 33.5 % to 2.1 % (synthetic). V5-answer reached 0.4 % on TEST-3.
11. **Coverage and abstention:**
    - V4 on synthetic data: 51 % coverage, 49 % abstention; 100 % of unanswerable inputs refused.
    - Unilateral AmTICIS runs: 98.5 % abstention.
    - V5-answer: 91.9 % of answerable cases answered.
12. **Blood vs vessel?** Not from DSA alone.
13. **Evidence:** in Experiment D, different mechanisms produced identical images, and all 80 cases came out GRAY
    "mechanism indeterminate".
14. **When the mechanism is not identifiable:** the result is GRAY, "Perfusion impairment suspected — mechanism
    indeterminate", with reasons.
15. **Is the twin computational?** Yes. It is a 0D Newtonian network solved numerically, with no hard-coded outputs.
16. **Twin error:** at most 5 × 10⁻⁴ (< 0.05 %).
17. **Latency:** compute median 1.87 s, p95 2.52 s (100 runs, 512×512×30, laptop CPU, no GPU), so under the 3 s target; real DIAS 800×800 median 2.77 s; HTTP end-to-end median 4.47 s (includes transfer and preview images); cold start 3.97 s.
18. **Strongest result:** the first pre-registered positive real-patient result: V6 separated poor from good reperfusion on 111 unseen patients' runs (AUROC 0.722), and using both views (V7) raised this to 0.77 in pre-registered cross-validation on 411 injections. Also, the guardrail cut confident errors from 33.5 % to 2.1 %. On out-of-scope real data it
    abstained on 98.5 % of runs, with reasons.
19. **Strongest defensible innovation claim:** integration and safety design rather than new components: an
    confidence-graded DSA pipeline that abstains, an explicit "mechanism indeterminate" output, and a twin that links
    findings to hypotheses testable on Rescue-on-Chip (`17_NOVELTY_AND_PRIOR_ART_REPORT.md`).
20. **Unsupported:** no-reflow detection in real patients (V6 grades reperfusion extent, not no-reflow), TPAI superiority over simpler metrics, mechanism discrimination, and any
    treatment-response value of the twin.
21. **Three biggest weaknesses:**
    1. Real-patient evidence is single-centre: V6 AUROC 0.722 held-out, V7 0.77 cross-validated (both in the dashboard), no external centre yet; V4 INCONCLUSIVE, V5 NOT SUPPORTED.
    2. TPAI shows no gain over Δarrival.
    3. Segmentation improved to 0.72 but is below 0.80 and not yet wired into the frozen V4 pipeline. The 22 AmTICIS runs that passed the guardrail were all POSITIVE.
22. **Ready for a student medical hackathon?** Partially. It is live-demoable and scientifically honest, but clinical
    evidence is missing.
23. **Score:** 80 / 100 (`20_HACKATHON_READINESS_REPORT.md`).
24. **What would prevent first place:** "Does it work on patients?", no TPAI gain, segmentation below target, and
    competitors with private clinical data.
25. **Poster:**
    - Full text: `23_POSTER_CONTENT_EN.md` and `24_POSTER_CONTENT_AR.md`.
    - Short versions: `25_POSTER_SHORT_VERSION_EN.md` and `26_POSTER_SHORT_VERSION_AR.md`.
    - Headline numbers: 2.1 % confident errors (vs 33.5 %), 100 % of unanswerable inputs refused, 0 / 30 blind errors,
      Dice 0.767 (comparable to the best published 0.782), 98.5 % correct abstention on out-of-scope real runs, V7 AUROC 0.77 on real patients (two views, cross-validated; V6 0.72 held-out), 1.87 s.
