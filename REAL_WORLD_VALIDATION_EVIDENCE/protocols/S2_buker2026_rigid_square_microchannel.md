# Protocol S2: rigid polymer (TOPAS) square microchannel, water, flow → pressure drop (Büker et al., Metrology 2026)

**Status:** pre-registered. Written and hashed (see `PREREGISTRATION.sha256`) **before** any engine run for this study.
**Type:** VALIDATION against independent measurements by RISE (Sweden) and IPQ (Portugal). This is a computational reproduction of their published numbers, not a new experiment.

## 1. Question
The engines model every channel as a **circular** tube (`flow_ul_min` and the vascular solver both use πr⁴/8μL). Organ-on-chip devices use **rectangular** channels. If a user enters a square microchannel through the engines' circular `radius` input with a standard geometric mapping, does the predicted hydraulic resistance agree with the measured one within the stated measurement tolerances?

## 2. Data (see `sources/extracted/S2_buker2026_channel2.csv` and `S2_buker2026_error_budget.json`)
Channel no. 2: nominal 50 µm × 50 µm, L = 40 mm, rigid TOPAS, water at 20.0 ± 0.5 °C.
* MIC system: 3 non-zero flow points, plus zero.
* Cetoni system: 5 non-zero flow points, plus zero.

All points are **held out**. Nothing is calibrated, and no parameter is tuned to the data.

## 3. Parameter mapping (fixed before running)
| Item | Value |
|---|---|
| μ | 1.0016 mPa·s (water, 20 °C, same correlation as S1) |
| length | 40 mm |
| channels | 1 |
| **M1 (primary)** radius | hydraulic-diameter convention r = D_h/2 = (2wh/(w+h))/2 = 25.0 µm |
| **M2 (secondary)** radius | equal-area convention r = √(wh/π) = 28.21 µm |
| Reference (NOT an engine result) | exact rectangular-duct series (Boussinesq/Bruus), computed independently in the script, for context only |

**Engine paths.** (a) `simulation.engine.flow_ul_min` gives the model resistance R = ΔP/Q. (b) A single-segment `vascular.solver.solve_network` in `fixed_inlet_flow` mode, at each measured reference flow, gives the predicted Δp. Paths (a) and (b) must agree to ≤ 1e-9 relative (consistency check).

## 4. Metrics
* Measured R_meas = slope of Δp vs Q by least squares **through the origin** (the authors' main estimator), computed here from the table values, per system.
* Relative error of R_model vs R_meas.
* Normalised error En = |R_model − R_meas| / √(U_meas² + U_model²). U_meas = 6.1 % (Cetoni) or 7.2 % (MIC), from the authors' GUM budget (95 %). U_model = 6.7 % (k = 2, the authors' ±1 µm width/height, ±0.1 mm length and ±0.5 K budget, which applies equally to the mapped radius because R ∝ size⁻⁴ in both models).
* Pointwise, on the non-zero flows: predicted Δp at the measured reference flow vs measured Δp. Reported as MAE (mbar), RMSE (mbar), bias (mbar) and per-point relative error, with and without the lowest-flow point. The authors attribute the lowest-flow excess to a zero offset; that point is kept in the primary pointwise metrics.

## 5. Acceptance criteria (pre-registered)
* **S2-M1 PASS** if En ≤ 1 for **both** MIC and Cetoni. Otherwise **FAIL**.
* **S2-M2 PASS/FAIL** by the same rule, reported separately.
* The pointwise metrics are descriptive only and do not change PASS/FAIL. Justification: the slope is the quantity whose 95 % tolerance the authors evaluated. Point values at 0.025 mL/h are dominated by a pressure zero offset of a few mbar.

## 6. Disclosures (what was known before pre-registration)
* The protocol author had read the paper's conclusion that the **rectangular** theory agrees with both measurements (En < 1), and the authors' per-point deviations from their rectangular theory.
* From textbook duct theory, the circular mappings are expected to be biased: about +40 % resistance for M1 and about −10 % for M2 relative to an exact square duct. The outcome of this test is therefore **largely predictable from theory**. Its value is a documented, quantitative statement of an engine scope limitation using real measured data, not a blind test.

## 7. Limitations
Single channel and a single chip. The cross-section was not measured (nominal dimensions only). Moulding draft angle: the authors estimate +21 % / −15 % if the nominal width is the top or bottom width. The meander's Dean effect is negligible (< 0.1 %) per the authors. The engines have no rectangular cross-section option, so a PASS would require a geometry the engine cannot express directly.
