# 17 — Novelty and prior-art report

Scope: targeted literature search (web search + verification of every bibliographic record through PubMed E-utilities or the publisher). Not a systematic review and not a patentability or freedom-to-operate opinion. Claims about each paper are at abstract level.

## Verified references
| # | Reference (first author, title, journal, year, DOI) | What it already does |
| --- | --- | --- |
| R1 | Singer L. Detection of Microvascular Failure After Thrombectomy Directly in the Angio-Suite Using Parametric Color Coding. *Clin Neuroradiol* 2026. doi:10.1007/s00062-025-01557-w (PMID 40828188) | Parametric colour-coded DSA after recanalization; prolonged microvascular transit time predicts microvascular failure |
| R2 | Song Z. Association between Angiography-Based Hemodynamic Features and Futile Recanalization in Patients with Acute Ischemic Stroke. *AJNR* 2026. doi:10.3174/ajnr.A9072 (PMID 41887745) | Quantitative DSA time-to-peak features after thrombectomy vs futile recanalization |
| R3 | Ji Y. Effect of prolonged microcirculation time after thrombectomy on the outcome of acute stroke. *J Neurointerv Surg* 2023. doi:10.1136/jnis-2022-019566 (PMID 36418160) | DSA time parameters (TTP, circulation time) immediately after thrombectomy vs 90-day outcome |
| R4 | Nicolini E. No-reflow phenomenon in acute ischemic stroke: an angiographic evaluation. *Neurol Sci* 2023. doi:10.1007/s10072-023-06879-6 (PMID 37353724) | Angiographic capillary-phase score (modified capillary index) to identify no-reflow |
| R5 | Su R. autoTICI: Automatic Brain Tissue Reperfusion Scoring on 2D DSA Images of Acute Ischemic Stroke Patients. *IEEE Trans Med Imaging* 2021. doi:10.1109/TMI.2021.3077113 (PMID 33939611) | Automatic DSA phase separation, vessel/perfusion segmentation, quantitative reperfusion score |
| R6 | van der Sluijs PM. Assessment of automated TICI scoring during endovascular treatment in patients with an ischemic stroke. *J Neurointerv Surg* 2025. doi:10.1136/jnis-2024-021892 (PMID 39019506) | Registry validation of automated reperfusion scoring |
| R7 | Liu W. DIAS: A dataset and benchmark for intracranial artery segmentation in DSA sequences. *Med Image Anal* 2024. doi:10.1016/j.media.2024.103247 (PMID 38941857) | Public DSA vessel-segmentation benchmark (used here) |
| R8 | Frangi AF, Niessen WJ, Vincken KL, Viergever MA. Multiscale vessel enhancement filtering. MICCAI 1998, LNCS 1496:130–137. doi:10.1007/BFb0056195 | Hessian vesselness (used in Engine 1) |
| R9 | Geifman Y, El-Yaniv R. Selective Classification for Deep Neural Networks. NeurIPS 2017 (arXiv:1705.08500) | Risk–coverage framework for abstention / selective prediction |
| R10 | Meier P, Zierler KL. On the theory of the indicator-dilution method for measurement of blood flow and volume. *J Appl Physiol* 1954. doi:10.1152/jappl.1954.6.12.731 (PMID 13174454) | Central volume principle (flow = volume / transit time), used by the twin input |
| R11 | Ng FC et al. (no-reflow negates benefit of thrombectomy) *Stroke* 2025, PMID 40160088 — verified in an earlier session | Clinical significance of tissue-level no-reflow |
| R12 | DSA-NRP: No-Reflow Prediction from Angiographic Perfusion Dynamics in Stroke EVT (arXiv:2506.17501, preprint, not peer-reviewed; bibliographic details not verified beyond the arXiv page) | Machine-learning prediction of no-reflow from intra-procedural DSA dynamics — the closest competitor |

## Comparison matrix
| Approach | Purpose | Capabilities | Limitations (per abstracts) | Rescue-on-Chip V4 |
| --- | --- | --- | --- | --- |
| Parametric colour-coded / quantitative DSA (R1–R3; commercial syngo iFlow) | timing maps after recanalization | rTTP, transit times, outcome association | vendor software, no abstention, no mechanism layer | implements comparable timing features on open code; **adds** abstention and reference validation |
| Capillary index score (R4) | visual no-reflow identification | capillary-phase grading | visual, needs external validation | automated, but **no** clinical labels to compare |
| autoTICI (R5–R6) | reperfusion extent score | phase separation, perfusion segmentation, validated vs eTICI | extent, not timing asymmetry or mechanism | narrower: timing asymmetry; no eTICI validation |
| DSA-NRP (R12) | predict no-reflow | ML on DSA dynamics | preprint | similar aim; V4 has **no** clinical training labels |
| Selective prediction (R9) | abstain when unsure | risk–coverage | generic | applied, with domain-specific stop rules |
| Cerebral hemodynamic digital twins (reviews found; not cited as verified) | flow simulation | 0D–3D, patient-specific | identifiability, calibration | 0D, explicit non-identifiability, range across hypotheses |

## Assessment
- **Component novelty: none claimed.** Temporal DSA features, vesselness segmentation, selective prediction and Poiseuille network twins all exist.
- **TPAI**: a composite of known timing features. On the synthetic held-out test it did **not** outperform the single feature ΔTTP (see `14_TEST_RESULTS.md`). It is not a defensible innovation by itself.
- **Strongest defensible claim (integration, not invention):** an open, uncertainty-aware pipeline that (1) refuses to output a result when the evidence is unreliable, (2) refuses to infer blood- vs vessel-associated mechanism from DSA alone and requires independent evidence (linking the angiography workflow to the Rescue-on-Chip crossover assay), and (3) simulates hypothetical interventions as a range across mechanism hypotheses that DSA cannot distinguish. The measurable added value of the integration is the reduction of confident incorrect outputs (see `07_GUARDRAIL_VALIDATION.md`), not better detection.
- **Unresolved novelty questions**: no patent search was done; DSA-NRP and commercial quantitative-DSA tools may already include quality control; the evidence-gated mechanism layer has not been compared with any existing clinical decision-support system.
- "World's first" or similar claims are **not supported**.
