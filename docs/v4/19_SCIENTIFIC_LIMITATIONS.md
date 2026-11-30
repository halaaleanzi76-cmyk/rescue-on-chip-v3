# 19 — Scientific limitations

1. **No clinical validation.** No patient outcome, no no-reflow reference standard (CT/MR perfusion), no reader study.
2. **Detection performance is synthetic.** All TPAI / guardrail performance numbers come from an independent synthetic
   generator. Its contrast dynamics (gamma-variate input, exponential residue, path delay) are simplifications of real
   cerebral angiography. Real-world performance is unknown.
3. **Real data are limited.** DIAS provides 60 labelled + 60 unlabelled short arterial-phase clips; no patient IDs; no
   reperfusion or no-reflow labels; no frame timing. Real-image validation covers segmentation only.
4. **Segmentation.** The pre-registered ensemble reaches Dice 0.767 (95 % CI 0.748–0.785) on the official DIAS test split,
   statistically comparable to the best published result (0.782). The test split was read three times (v2, v3, v4), each
   pre-registered; it is now closed. Not yet wired into the frozen V4 pipeline (that needs re-validation downstream).
5. **TPAI does not beat Δarrival.** v1 0.982 vs 0.998; the pre-registered v2 (learned weights) ties it on a new set
   (0.9997 vs 0.9997): non-inferior, not superior. Synthetic data are at the ceiling, so superiority cannot be shown here.
6. **Coverage 51 %.** Large motion, missing frames and short acquisitions are refused; this is safe but limits usefulness.
7. **Mechanism is not identifiable from DSA** (Experiment D). RED / YELLOW require independent non-DSA evidence, whose
   thresholds (viscosity ≥ 1.2, crossover recovery ≥ 1.15) are illustrative, not clinically validated.
8. **Territories are image halves.** The midline split is a simplification of arterial territories; overlapping vessels in
   a single projection are not separated.
9. **Input mode must be declared** (raw vs already subtracted); auto-detection failed on development data.
10. **Digital twin** is a 0D Newtonian idealised network: no pulsatility, autoregulation, collaterals, non-Newtonian
    rheology or patient-specific geometry; it says nothing about treatment response, drug choice or barrier safety.
11. **Compressed DICOM** is now converted to an uncompressed multiframe (`dicom_compat.py`, pydicom + GDCM) before analysis. Lossless
    formats give identical results on the demo case; lossy JPEG changes pixel values slightly and was checked on one case only.
12. **Self-review only.** The adversarial audit was not performed by independent experts.
13. **Real-patient proxy studies did not show discrimination.** On 822 AmTICIS runs (unilateral injections, mTICI labels):
    V4 abstained on 98.5 % of frontal runs, so the test was INCONCLUSIVE. The 6 issued frontal runs and 16 issued lateral runs
    were all POSITIVE, including complete-reperfusion (T3) runs. The one-sided V5 index was NOT SUPPORTED on held-out patients
    (AUROC 0.588). mTICI is a reperfusion-extent grade, not a no-reflow reference.
15. **V6 (one-sided grading) is moderate and narrow.** On unseen patients it separates mTICI poor from good reperfusion
    (AUROC 0.722, CI 0.618–0.810), but: single centre; mTICI is reperfusion extent, not no-reflow; AUROC 0.72 is not enough
    for an individual decision; acquisition length was removed as an input, yet post-hoc it alone scores 0.70 on TEST (poor runs are longer: 35 vs 26
    frames), and V6 adjusted for it scores 0.69 (lateral) / 0.68 (frontal). So V6 has image signal beyond acquisition length,
    but only modestly more; with standardised acquisition expect about 0.68–0.69. Image size was not checked. In the dashboard it runs only on runs declared already subtracted with a declared projection, because it was
    developed only on such runs; on other scanners its behaviour is unknown. Large real runs take tens of seconds in total
    (mostly the V4 stage; V6 itself about 1 s).
16. **V7 (two-view grading) is cross-validated, not externally tested.** Using the frontal and lateral runs together reaches
    AUROC 0.77 [0.73–0.82] (per-repeat mean 0.76) on 411 injections, +0.07 over the one-view V6 design in the same folds
    (`docs/v7/01_V7_RESULTS.md`). But: the TEST runs had already been used by V6, so this is a nested cross-validation over
    all patients of one centre, not a held-out or external result; it needs both projections of the same injection;
    mTICI is reperfusion extent, not no-reflow. The frame-count concern is smaller at injection level (frame count alone
    0.61; V7 with its trend removed 0.77). Confirmation on another centre is the next required step.
14. **No unilateral-injection check.** V4 relies on the out-of-distribution and opacification checks to refuse one-sided runs;
    an explicit check is needed.

## Future validation pathway
- Done: pre-registered plausibility study on AmTICIS (results above, items 13–14).
- A bilateral (aortic-arch or both-carotid) DSA dataset with reperfusion labels, so that V4's left/right comparison is valid.
- Retrospective study with post-procedural perfusion imaging as the no-reflow reference, with patient-level splits.
- The original **Rescue-on-Chip** crossover assay as the biological pathway to test blood- vs vessel-associated hypotheses
  that DSA cannot resolve (independent evidence input of the mechanism layer).
