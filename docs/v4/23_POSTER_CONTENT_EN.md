# Rescue-on-Chip V4 — Poster content (English)

All numbers are measured results from `docs/v4/evidence/`. Synthetic and real-image results are labelled.

## 1. Title
**Rescue-on-Chip V4: A Confidence-Graded Angiographic Perfusion Analysis and Digital-Twin Platform for Post-Recanalization No-Reflow Research**

## 2. Tagline
**Recanalization is not reperfusion — every input gets a result: a finding with a stated confidence, or the exact reason the input cannot support one.**

## 3. Medical problem (≈ 65 words)
Mechanical thrombectomy can reopen a blocked brain artery, yet downstream tissue may stay under-perfused. In a pooled
analysis of thrombectomy trials, patients with tissue-level no-reflow despite full angiographic recanalization had
outcomes similar to unsuccessful thrombectomy (Ng et al., *Stroke* 2025). The causes — microvascular obstruction,
constriction, altered blood rheology, or mixtures — are hard to separate, so better characterisation of persistent
impairment matters for research and future therapy.

## 4. Existing gap (≈ 50 words)
Quantitative angiography can map contrast timing after recanalization, but research tools rarely state when an angiogram
is unreliable, and they can suggest causes that the images cannot actually resolve. Researchers need open methods that
quantify temporal asymmetry, refuse to answer on unreliable data, and keep imaging findings separate from mechanism hypotheses.

## 5. Proposed solution (≈ 85 words)
Rescue-on-Chip V4 analyses a digital subtraction angiography (DSA) run end-to-end. It extracts vessels automatically,
builds hemispheric contrast–time curves and computes TPAI, a 0–1 index of temporal perfusion asymmetry. A reliability
guardrail scores data quality (0–100) and abstains with a plain-language reason when the evidence is insufficient.
Results appear as one of four colours: green (no substantial abnormality), gray (insufficient data, or impairment with
mechanism indeterminate), and red/yellow (vessel- or blood-associated hypothesis — shown only with independent non-DSA
evidence). A 0D digital twin simulates hypothetical interventions as a range across mechanisms.

## 6. Innovation (defensible statements only)
1. **Evidence-gated output**: the system refuses to issue a result when the angiogram is unreliable, and it never infers
   blood- vs vessel-associated mechanism from DSA alone.
2. **Measured falsification**: we showed that different mechanisms can produce bit-identical angiograms, and the platform
   reports "mechanism indeterminate" instead of guessing.
3. **Bridge to the lab**: red/yellow require independent evidence such as the original Rescue-on-Chip crossover assay,
   linking angiography to a biological validation pathway.
4. **Open, reproducible pipeline** with frozen configurations, pre-registered decision rules and a full evidence package.

## 7. Methodology (poster workflow)
**DSA input → Vessel extraction → TPAI → Reliability guardrail → Result + Digital twin**
1. *DSA input* — DICOM or image sequence is read, ordered in time and motion-corrected.
2. *Vessel extraction* — Hessian features and a pixel classifier trained on real DSA (DIAS) segment the vessels.
3. *TPAI* — arrival, time-to-peak, wash-in, area and transit features are compared between territories.
4. *Reliability guardrail* — quality, motion, passage, reference validity and out-of-distribution checks decide: issue or abstain.
5. *Result + Digital twin* — four-colour result; a 0D Poiseuille network simulates hypothetical interventions with ranges of possible outcomes.

## 8. Validation and results (headline metrics)
| Metric | Value | Data |
| --- | --- | --- |
| **Confident incorrect outputs** | **2.1 %** with V4 vs 33.5 % without guardrail | 520 held-out synthetic cases (independent generator) |
| **Unanswerable inputs refused** | **100 %** (corrupted, truncated, no reference, out-of-distribution) | same |
| **Vessel segmentation on real DSA** | **Dice 0.767 (95 % CI 0.748–0.785) on the official DIAS test split, statistically comparable to the best published result (VSS-Net 0.782, inside our CI); two experts on another centre's DSA agree at 0.82**; classical 0.41 | 20 real DIAS sequences |
| **Digital-twin numerical error** | **< 0.05 %** vs analytic and independent solvers | reference problems |
| Coverage / sensitivity / specificity (issued) | 51 % / 98.6 % / 92.7 % | 520 synthetic cases |
| Processing time | 1.87 s median, 2.52 s p95 (compute) | 512 × 512 × 30-frame DSA, laptop CPU |
Real patients (822 AmTICIS runs, pre-registered, scored once): V4 abstained on 98.5 % of frontal runs (unilateral
injections have no left/right reference), so its test was INCONCLUSIVE. The one-sided V5 index was NOT SUPPORTED (AUROC 0.588).
V6 one-sided grading (new method, pre-registered, frozen before testing, scored once on 111 unseen patients'
lateral runs): mTICI poor vs good AUROC 0.722 (95 % CI 0.618–0.810), SUPPORTED; T2A vs T2B+ 0.747; frontal 0.708.
Caveat: acquisition length alone scores 0.70; adjusted for it, V6 scores 0.69 (post-hoc). Moderate, single-centre; grades reperfusion extent, not no-reflow; runs inside the dashboard for subtracted runs.
**V7 two-view grading** (frontal + lateral runs of the same injection; pre-registered nested cross-validation on 411
injections / 331 patients, run once): **AUROC 0.77 (95 % CI 0.73–0.82)**, +0.07 (0.03–0.10) over the one-view design in the
same folds, SUPPORTED; frame count alone 0.61, V7 with its trend removed 0.77. Cross-validated (not held-out or external),
single centre; runs in the dashboard and the live hospital demo.
V5-answer layer (synthetic TEST-3, 520 new cases, frozen before generation): a result for 91.9 % of answerable cases
(V4: 71.4 %), confident errors 0.4 % (V4: 1.7 %), 0 of 150 invalid inputs given a finding. Synthetic only; it is not
evidence of real-patient performance (real-patient one-sided index: NOT SUPPORTED, AUROC 0.588).
Detection results are synthetic. Clinical validation was not performed.

## 9. Comparative advantage
| | Conventional timing analysis (ΔTTP) | Rescue-on-Chip V4 |
| --- | --- | --- |
| Confident incorrect outputs (synthetic test) | 33.7 % | **2.1 %** |
| Refuses unreliable / unanswerable inputs | No (0 %) | **Yes (100 %)** |
| States when mechanism cannot be determined | No | **Yes** |
| Hypothetical intervention simulation with ranges of possible outcomes | No | **Yes** |
| Detection AUROC (synthetic) | 0.980 | TPAI v2 0.9997 (ties Δarrival; v1 0.982) |

## 10. Potential impact (≈ 50 words)
V4 could help post-recanalization perfusion research by flagging abnormal contrast-flow patterns, refusing to over-interpret
poor data, and turning findings into explicit, testable mechanism hypotheses. It is a hypothesis-generation and
research-workflow tool; it has not been shown to change patient outcomes.

## 11. Feasibility and scalability
Software-only, runs on a standard laptop CPU without internet. Reads uncompressed and compressed DICOM and image sequences. Web interface
in English and Arabic. Hospital integration (PACS, regulatory work) is future work and not implemented.

## 12. Limitations and future work
- Clinical validation not performed; detection validated on synthetic data only.
- Mechanism (blood vs vessel) is not identifiable from DSA alone.
- Real data limited to 60 labelled + 60 unlabelled short DIAS clips; segmentation Dice 0.767, comparable to the best published 0.782 (aim 0.80 not met).
- TPAI did not outperform the simpler arrival-time difference.
- On 822 real AmTICIS runs, V4 correctly refused most one-sided runs, but 22 that passed were all called positive; V5 was not supported.
- V6 graded reperfusion on unseen real patients (AUROC 0.72; 0.69 after adjusting for acquisition length); with both views, V7 reaches 0.77 (cross-validated, 411 injections; 0.77 after removing the frame-count trend). Single centre; both run inside the dashboard.
- Next: bilateral reperfusion-graded DSA, post-procedural perfusion imaging as reference, and the Rescue-on-Chip
  crossover assay as the biological pathway for mechanism hypotheses.

## 13. Conclusion (≈ 40 words)
Rescue-on-Chip V4 is a working, open research prototype that analyses real angiography files, quantifies temporal
asymmetry, and gives every input either a finding with a stated confidence or the exact reason it cannot. In held-out
synthetic tests it cut confident errors from one in three to about one in fifty.

## 14. References
See `29_POSTER_REFERENCES.md`.
