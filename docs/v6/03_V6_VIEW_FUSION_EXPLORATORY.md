# V6 — frontal + lateral view fusion (EXPLORATORY, post-hoc; TEST had already been scored once)

Question: does combining the two views of the same run raise accuracy, as in the AmTICIS authors' cross-view fusion
(CVFSNet, Medical Image Analysis 2025)? No model was refitted. The fusion rule was chosen on development data only:
average of the frozen per-view V6 scores for the frontal (C) and lateral (S) run of the same case and phase.

| | Development (300 pairs, out-of-fold) | TEST (111 pairs) |
| --- | --- | --- |
| Frontal only | 0.743 | 0.708 |
| Lateral only | 0.699 | 0.722 |
| Maximum of the two | 0.749 | — (not used) |
| **Mean of the two (rule chosen on development)** | **0.759** | **0.744** [0.646 – 0.830] |
| Mean, frame-count trend removed (slope from development) | — | **0.726** [0.626 – 0.810] |
| Frame count alone | — | 0.694 |

## Reading
- Fusing both views raises AUROC by about 0.02–0.04 over a single view, on development and on TEST.
- After fusion the image signal clearly exceeds the acquisition-length proxy (0.726 vs 0.694), which answers part of
  the confound concern in `02_V6_POSTHOC_CONFOUND_CHECK.md`.
- **Status: exploratory.** TEST had already been used for the pre-registered single-view result, so this number is
  not a pre-registered confirmation. It must be confirmed on new data (external centre or prospective).
- Raw numbers: `evidence/fusion_posthoc.json`.
