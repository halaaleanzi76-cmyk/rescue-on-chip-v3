# 27 — Poster layout guide (A0 portrait or 48 × 36 in landscape)

## Grid (landscape, 3 columns)
| Row | Left column | Centre column | Right column |
| --- | --- | --- | --- |
| Header (full width) | Title + tagline + "Research Use Only" badge | | logos / team |
| 1 | **Problem** (65 words) + one figure: open artery vs non-perfused tissue (simple schematic) | **Workflow diagram** (5 boxes: DSA → Vessels → TPAI → Guardrail → Result + Twin) | **Four-colour result legend** (green / gray / red / yellow, one line each) |
| 2 | **Gap** (50 words) | **Dashboard screenshot** (Case 2: gray "mechanism indeterminate" + viewer) | **Big numbers** (see below) |
| 3 | **Solution** (85 words) | **Risk–coverage chart** (`evidence/fig_risk_coverage.png`) | **Comparison table** (conventional vs V4) |
| 4 | **Innovation** (4 bullets) | **Identifiability figure**: two different mechanisms → identical DSA → "mechanism indeterminate" | **Limitations + next steps** |
| Footer | **Conclusion** (40 words) | QR code to the demo video / repository | **References** (8, small font) |

## Numbers in large typography (pick 4)
1. **2.1 %** confident errors (vs 33.5 %)
2. **100 %** unanswerable inputs refused
3. **0 / 30** errors on blind cases through the real interface
4. **Dice 0.62** on real DSA (label "20 real sequences")
Put the data type under every number (synthetic / real). Do not enlarge TPAI AUROC — it did not beat the baseline.

## Charts to include
- Risk–coverage (`fig_risk_coverage.png`)
- Segmentation overlay best/median example (`evidence/segmentation_examples/`)
- Optional: baseline AUROC bars (`fig_baseline_auroc.png`) only if you explain that TPAI ≈ simpler metrics.

## Screenshots to include
- Dashboard with Case 2 (gray, mechanism indeterminate) — main screenshot.
- Simulation panel after SIMULATE TREATMENT.
- Case 3 abstention with reasons (small).

## Remove to avoid clutter
- Equations of TPAI (keep in the handout), confusion matrices, per-category tables, C-DeltaR and mechanism-fingerprinting
  side studies, development history. Keep them in the evidence package for questions.

## Style
Palette of the platform: navy #10243A, teal #087F8C / #24B6B7, white background; result colours green #1E8E4E,
gray #6B7C8F, red #C0392B, yellow #D4A017. Fonts: Inter (EN), IBM Plex Sans Arabic or Tajawal (AR).
