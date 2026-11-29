# Vessel segmentation v4 — temporal-input U-Net ensemble: pre-registered plan (final attempt)

Written and committed **before any v4 member is trained**. Research Use Only.

## Context (stated in advance)
- v2: test Dice 0.719. v3: test Dice **0.761 [0.741, 0.779]** (validation 0.783 with TTA).
- Published best on the official DIAS split: VSS-Net 0.782, which reads the full 2D+time sequence (Liu et al. 2024).
  v3 reads only five summary channels, so it misses contrast-transit information; v4 addresses that.
- Team aim: 0.80. **This is the final attempt.** Whatever the result, it is reported as is and no further model is
  scored on the DIAS test split.
- **Disclosure:** this is the **third** read of the DIAS test split (v2, v3, v4). All v4 choices use training and
  validation data only.

## Method (fixed now)
- Input per sequence (V4 working resolution): v3's five channels + the pre-subtracted opacification S resampled to
  **8 frames** by linear interpolation in time (as in the DIAS paper), each frame standardised per sequence: 13 channels.
- Members: **3** U-Nets (4 levels, 32 base channels; same loss, optimiser, augmentation and cosine schedule as v3),
  seeds 20261201, 20261202, 20261203; each trained on the training split for at most **140 minutes** CPU time, keeping
  its best validation-Dice checkpoint.
- Ensemble: mean probability of the 3 v4 members **and the frozen v3** (4 models), each with 8-way test-time augmentation.
- Threshold: chosen on validation from {0.3, 0.4, 0.5, 0.6, 0.7} for the ensemble.
- Freeze: all member weights, threshold and SHA-256 values committed before the test split is read.

## Endpoint
Mean per-sequence Dice on the 20 test sequences with a 95 % bootstrap CI (same code as v2/v3). Reported against v3
0.761, published best 0.782 and the aim 0.80. "Better than v3" only if the CI lower bound exceeds 0.761.
