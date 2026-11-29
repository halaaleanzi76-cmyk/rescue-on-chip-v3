# Vessel segmentation v2 (small U-Net) — pre-registered plan

Written and committed **before any v2 model is trained or any v2 prediction is made**. Research Use Only.
The current V4 hybrid segmenter (Dice 0.62 on the DIAS test split, `06_SEGMENTATION_VALIDATION.md`) stays as reported.

## Data (DIAS, CC BY 4.0; kept outside the repository)
- Training: the official `training` split (30 labelled sequences). Augmentation allowed.
- Model selection (epoch, threshold): the official `validation` split (10 sequences) only.
- Test: the official `test` split (20 sequences), **scored once** after the model is frozen. Disclosed: these 20 test
  sequences were already used to score the V4 hybrid segmenter; they were never used to train or tune anything, and are
  not used for v2 training or selection.

## Method (fixed now)
- Inputs per sequence, at the V4 working resolution (`vision.downsample`, max side 1024): (1) minimum-intensity
  projection of the raw frames, (2) maximum opacification of the V4 pre-subtracted opacification `S`, (3) temporal standard
  deviation of `S`; each channel standardised per sequence.
- Model: small U-Net (4 levels, 16 base channels), binary cross-entropy + Dice loss, Adam (lr 1e-3), random 256 × 256 crops
  with flips and 90° rotations, CPU only, fixed seed. At most 60 epochs or 45 minutes; the checkpoint with the best
  validation Dice is kept.
- Threshold: chosen on validation from {0.3, 0.4, 0.5, 0.6, 0.7}.
- Freeze: weights + threshold + SHA-256 committed before the test split is read.

## Endpoint
Mean per-sequence Dice on the 20 test sequences with a 95 % bootstrap CI (2000 resamples, by sequence), same scoring
code as Experiment A (`v4_eval/dias.scores`, full-resolution labels).
- Target met: Dice ≥ 0.80. Improvement claimed only if the CI lower bound exceeds 0.62 (the V4 hybrid mean).
- Otherwise reported as is. The V4 hybrid stays the platform default unless v2 is better on test.

## Limitations stated in advance
20 test sequences, no patient IDs, single public dataset; Dice on vessels is not a perfusion measure.
