# Vessel segmentation v3 (larger U-Net, longer training, test-time augmentation) — pre-registered plan

Written and committed **before any v3 model is trained**. Research Use Only.

## Context (stated in advance)
- v2 (small U-Net, 45 min CPU training) scored **Dice 0.719 [0.698, 0.740]** on the DIAS test split (scored once).
- Published DIAS benchmark (Liu et al., *Med Image Anal* 2024, Table II): best fully supervised method VSS-Net 0.782;
  plain U-Net 0.770. The team's aim is 0.80, which is above every published result.
- **Disclosure:** the DIAS test split was already used once for v2 (and earlier for the V4 hybrid). v3 is designed and
  selected on the training and validation splits only; the test split is read once more, for v3 only, after the freeze.

## Data
Same as v2: training split (30 sequences) for fitting, validation split (10) for every choice, test split (20) once.

## Method (fixed now)
- Inputs per sequence at the V4 working resolution: v2's three channels (minimum-intensity projection of raw frames,
  max and temporal SD of the pre-subtracted opacification S), plus (4) the mean raw frame and (5) the frame of minimum
  intensity's index normalised to [0, 1] per pixel (time of maximum opacification); each standardised per sequence.
- Model: U-Net, 4 levels, **32** base channels, BCE + Dice loss, AdamW (lr 1e-3, weight decay 1e-4), cosine decay;
  random 256 × 256 crops, flips, 90° rotations, light intensity jitter; batch 4. Fixed seed. At most 400 epochs or
  **150 minutes** of CPU time; checkpoint with the best validation Dice kept.
- Prediction: average of 8 flips/rotations (test-time augmentation). Threshold chosen on validation from
  {0.3, 0.4, 0.5, 0.6, 0.7}.
- Freeze: weights + threshold + SHA-256 committed before the test split is read.

## Endpoint
Mean per-sequence Dice on the 20 test sequences with a 95 % bootstrap CI, same scoring code as v2.
Reported as is, against: v2 0.719, published best 0.782, team aim 0.80. "Better than v2" only if the CI lower bound
exceeds 0.719.

## Amendment 1 — 2026-11-29 19:20 (before the test split was read; nothing frozen yet)
Training stopped at epoch 45 after 49.6 minutes when the laptop slept / the session ended; the process did not survive.
The best-validation checkpoint (validation Dice 0.763 at epoch 40, threshold 0.5, no TTA) was saved. Training resumes from
that checkpoint with a fresh AdamW optimiser for the **remaining** time budget (150 − 49.6 ≈ 100 minutes), the cosine
learning-rate schedule continuing from where it stopped. Selection rules, threshold choice, TTA and the single test read
are unchanged. The machine is kept awake for the rest of the run.
