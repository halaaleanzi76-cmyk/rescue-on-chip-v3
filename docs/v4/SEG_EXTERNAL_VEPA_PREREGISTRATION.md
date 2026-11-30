# External validation of the frozen vessel segmenters on the UCLA cerebral DSA set (Vepa et al., WACV 2022): pre-registered plan

Written and committed **before the dataset is downloaded or any of its images is opened**. Research Use Only.

## Data
- Source: `github.com/arvindmvepa/dsa-vessel-seg` (`data/dsa`), released with Vepa et al., *WACV* 2022 (UCLA).
  No licence is stated in the repository; the data are used only for non-commercial research evaluation, are kept
  outside our repository, are not redistributed, and the paper is cited.
- Listing seen before download (GitHub API, file names and sizes only): `test/images` 32 PNG, `test/gt` 32 `.npy`,
  `test/gt_second_ann` 32 `.npy` (second annotator), `train/*` 96 + 96.
- **Only the 32 test images and their annotations are used.** The training split is not used for anything.
- These are **single cerebral DSA images, not sequences**, from a different centre (USA) than DIAS (China).

## Models (all frozen before this plan; no retraining, no threshold change)
1. Segmentation v3 (frozen, SHA `088104c8…`, threshold 0.4).
2. Segmentation v4 ensemble (frozen, threshold 0.4).
3. V4 hybrid (Frangi + ExtraTrees, the platform default) as the baseline.

Single-image adaptation (fixed now): the image is treated as a sequence of 8 identical frames, so every input channel is
computed exactly as in DIAS; temporal channels are therefore uninformative (constant). Intensities are used as stored;
polarity is checked once from the image statistics (vessels must be darker than the background, as in DIAS) and the
image is inverted if not. Ground truth: `.npy` arrays binarised at > 0.5.

## Endpoints (each model scored once)
- Mean per-image Dice vs annotator 1 (`gt`), with a 95 % bootstrap CI (2000 resamples, by image).
- Secondary: Dice vs annotator 2 (`gt_second_ann`), and **human inter-annotator Dice** (annotator 1 vs annotator 2) as
  the reference ceiling.
- No target is set. Results are reported as they are, with the stated domain gap (single frame, different scanner,
  centre and annotation protocol).
