# 06 — Segmentation validation (Experiment A)

**Data:** DIAS (CC BY 4.0, doi:10.5281/zenodo.11401368), official test split — 20 REAL DSA sequences, never used for training or threshold selection.
Patient identifiers are not provided, so independence by patient cannot be verified (official split used unchanged).
**Model:** hybrid — engineered Hessian/intensity features + ExtraTrees classifier trained on the DIAS training split
(30 sequences), probability threshold chosen on the validation split (10 sequences); frozen before the test split was read.

| Method | Dice (mean) | Dice 95 % CI (bootstrap over sequences) | IoU | Precision | Recall | Dice median | Dice range |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V4 hybrid (Frangi features + ExtraTrees) | 0.621 | [0.569, 0.662] | 0.458 | 0.711 | 0.592 | 0.651 | 0.298–0.740 |
| Classical Frangi (best dev setting) | 0.409 | [0.333, 0.488] | 0.273 | 0.461 | 0.380 | 0.362 | 0.142–0.717 |
| Otsu on max-opacification | 0.256 | [0.190, 0.328] | 0.157 | 0.453 | 0.198 | 0.209 | 0.068–0.600 |
| Top-10 % intensity | 0.450 | [0.375, 0.528] | 0.307 | 0.408 | 0.528 | 0.411 | 0.156–0.739 |

**Verdict vs the 0.80 engineering target: FAIL (not met).** The hybrid method is clearly better than the classical
baselines on real images, but its Dice is below 0.80. No deep network was trained (no GPU; small labelled set).

Representative overlays (teal = correct, orange = false positive, red = missed): `evidence/segmentation_examples/`.

## Development history (honest record)
- Classical Frangi + Otsu on development data: Dice ≈ 0.20; best classical setting ≈ 0.51 (DIAS dev).
- Automatic raw-vs-subtracted detection was attempted and found NOT separable on development data → the input mode must
  be declared (DICOM default raw; DIAS declared subtracted).
- Hybrid model: validation Dice 0.658 at 400 px, 0.671 at full resolution (chosen).

## Synthetic images
On the synthetic generator the DIAS-trained model reaches lower Dice (domain shift; see raw results column
`seg_dice_synthetic`). Vessel segmentation visualises opacified vessels; it is **not** a tissue-perfusion measurement.

## Full pipeline on real DIAS clips
All 80 real sequences (20 test + 60 unlabelled; 4–14 frames, arterial phase only) → ABSTAIN 80,
NEGATIVE 0, POSITIVE 0. Main reasons: fewer than 8 usable frames; contrast passage incomplete.
This is the intended behaviour: these clips do not contain a full contrast passage, so no timing result is issued.
