# 08 — Digital twin validation (Experiment E)

Engine 4 reuses the platform's 0D Poiseuille network solver (`vascular/solver.py`, 18 segments).

| Reference problem | Observed error |
| --- | --- |
| Single tube vs analytic Hagen–Poiseuille | 1.16e-16 (relative) |
| Full network vs independent dense nodal solver written for this test | 1.49e-12 |
| Mass conservation, worst junction | 9.76e-13 |
| Viscosity ×2 → flow ×0.5 | 0.00e+00 |
| Pressure ×2 → flow ×2 | 0.00e+00 |
| All radii ×1.1 → flow ×1.1⁴ | 1.49e-12 |
| Mechanism calibration (grid interpolation vs exact solve), worst case | 5.13e-04 |
| Monte-Carlo range change, 60 vs 240 samples | 2.8e-17, 5.6e-04 |
| No intervention → improvement | 0.0 |

**Maximum error on predefined reference problems: 5.13e-04 — target < 5 %: PASS.**
Monotonicity (more viscosity reduction / dilation / clearance never lowers flow): True, True, True.

## What the twin is not
- Not patient-specific: geometry is an idealised network; parameters are not identifiable from DSA.
- The DSA-derived relative-flow estimate was **removed** as an input after Experiment G (MAE 0.43 vs 0.13 for a constant
  assumption); the baseline is an assumed scenario range 0.4–0.8 of normal, labelled as assumed in the UI.
- Not a treatment-response prediction, drug or dose recommendation, or barrier-safety claim.
