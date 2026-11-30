# External validation, no-reflow reference and patient-outcome plan

Research Use Only. What has to happen next for three claims that cannot be proven from public data:
(1) works at other hospitals, (2) measures tissue no-reflow, (3) improves patient outcomes.

## Why public data is not enough (searched 2026-11-29)
- AmTICIS (the only public DSA dataset with reperfusion grades) is already used: V6 was developed and tested on it.
- DIAS (public) has vessel masks only.
- No public dataset pairs post-thrombectomy DSA with a no-reflow reference (perfusion CT/MRI). The closest study
  (DSA-NRP, UCLA, 39 patients, MR-perfusion reference) did not release images, and its code link returned 404.
- Proving an effect on patient outcomes needs a clinical study; no dataset can show it.

## Principle: bring the code to the data
The frozen V6 model and the no-reflow indicator run locally (`v6_onesided/infer.py`, `v6_onesided/noreflow.py`). A
partner hospital runs them inside its own network on de-identified DICOM; only summary results leave the site. No patient
images are transferred, which simplifies ethics and data-protection review (Saudi PDPL).

## Study A — external validation (retrospective, months)
- **Site:** a Saudi comprehensive stroke centre. Natural first choice: King Abdulaziz Medical City (Ministry of National
  Guard Health Affairs), affiliated with KSAU-HS, the hackathon host; ethics through its research centre (KAIMRC).
- **Patients:** consecutive thrombectomy patients with a final DSA run (frontal and/or lateral).
- **Reference:** mTICI by two blinded readers (consensus).
- **Frozen model, pre-registered before any run is analysed.** Primary endpoint: AUROC poor (0–2a) vs good (2b–3);
  SUPPORTED if AUROC ≥ 0.70 and the lower 95 % CI bound > 0.50.
- **Fixed now:** when both projections of the same injection exist, the score is the **mean of the frontal and lateral
  V6 scores** (rule chosen on AmTICIS development data; exploratory AmTICIS TEST 0.744, `03_V6_VIEW_FUSION_EXPLORATORY.md`).
  When only one projection exists, its single-view score is used. Study A is where the fusion result gets confirmed or refuted.
- **Size:** about 100 patients (≈ 40 per class) gives a 95 % CI half-width of about ±0.10 around AUROC 0.72.
- **Pre-specified acquisition check:** AUROC of frame count alone, and V6 with the frame-count trend removed.

## Study B — no-reflow reference (retrospective/prospective, months)
- **Patients:** thrombectomy patients with successful recanalization (mTICI 2b–3) and perfusion imaging within 24 h
  (CT perfusion or MR perfusion), as done routinely in many centres.
- **No-reflow reference (pre-specified):** ≥ 15 % reduction of rCBF/rCBV in the infarct region versus the
  contralateral side (definition used by Ng et al., Stroke 2025, and DSA-NRP); sensitivity analysis with Tmax > 6 s.
- **Index test:** the Microvascular Transit Score (MTS) from the final DSA run, computed before perfusion images are read.
- **Size:** with no-reflow prevalence ≈ 20–30 %, about 100–120 patients give 25–30 no-reflow events.
- **Endpoint:** AUROC of MTS for no-reflow; secondary: added value over mTICI alone.

## Study C — patient outcomes (staged, years)
1. **Prognostic (retrospective, with A/B):** do platform outputs predict 90-day mRS 0–2 after adjusting for age,
   NIHSS, occlusion site and mTICI?
2. **Silent prospective study:** the platform runs at the end of every thrombectomy; clinicians do not see it. Measures
   real-world accuracy, failure rate and time to result.
3. **Interventional study (only if 1–2 are positive):** for example, randomise whether the treating team sees the
   result (and acts with closer monitoring or early perfusion imaging) or not; outcome 90-day mRS. Only this stage can
   show that the platform improves outcomes.

## Email drafts (to be sent by the team, not by Claude)
See `docs/hackathon/02_PARTNER_EMAILS.md`.
