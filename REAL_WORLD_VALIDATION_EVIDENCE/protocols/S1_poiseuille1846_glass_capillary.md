# Protocol S1: Poiseuille (1846) glass capillary, water, pressure → flow

**Status:** pre-registered. Written and hashed (see `PREREGISTRATION.sha256`) **before** any engine run for this study.
**Type:** VALIDATION (agreement with independent laboratory measurements made by another group, here Poiseuille in 1838–1846). Not a new experiment.

## 1. Question
Does the engine's Hagen–Poiseuille flow function, `simulation.engine.flow_ul_min` (the function `simulate()` uses for every flow it reports), predict the measured efflux rate of water through a rigid glass capillary from geometry, pressure and a reference viscosity alone, **with no fitted parameter**?

## 2. Data (see `sources/extracted/`)
* **S1-a (primary, raw):** tube A, full length L = 100.5 mm. Three runs at P = 385.870, 739.114 and 773.443 mm Hg. Efflux volume 13.34085 cm³ took 3505.75, 1830.75 and 1750.00 s. T = 10 °C.
* **S1-b (secondary, aggregate):** Poiseuille's constant K'' = 2495.224 (mg/s)/(mm Hg·mm³) at 10 °C, from seven tubes standardised to 775 mm Hg, 25 mm and 500 s.
* **S1-c (tertiary, derived):** Poiseuille's temperature fit K''(T) = 1836.7(1 + 0.033679 T + 0.00022099 T²), 0.3–45 °C. Evaluated at T = 1, 5, 10, …, 45 °C.

All data are **held out**. Nothing is calibrated.

## 3. Parameter mapping (fixed before running)
| Engine input | Value | Basis |
|---|---|---|
| radius | D̄/2. Each end gets the geometric mean √(Dmax·Dmin) (Poiseuille's own "equal-area ellipse" rule), and D̄ is the arithmetic mean of the two ends | Poiseuille's own convention |
| length | 100.5 mm | measured |
| channels | 1 | single tube |
| pressure | mm Hg × 133.322387415 Pa (conventional mm Hg) | |
| viscosity μ(T) | Kestin–Sokolov–Wakeham correlation as given in the CRC Handbook: log10(μ/μ20) = (20−T)/(T+96)·[1.2364 − 1.37e-3(20−T) + 5.7e-6(20−T)²], μ20 = 1.0016 mPa·s | independent reference data |
| measured Q | V / t (cm³ → µL, s → min) | |
| K'' (model) | Obtained from the engine itself: K_model = flow_ul_min(1 mmHg in Pa, r = 0.5 mm, μ(T), L = 1 mm, 1) [µL/min] × ρ_w(T) [mg/µL] / 60, so that Q_mg/s = K·P_mmHg·D⁴_mm/L_mm | Conversion only; ρ_w(T) from Kell (1975) |

For S1-b and S1-c the engine is exercised with D = 1 mm, L = 1 mm, P = 1 mm Hg at each T (pure unit conversion of the same formula).

**Engine path:** `flow_ul_min(P_Pa, r_m, μ_Pa·s, L_m, 1)`. Cross-check: for points with P ≤ 100 kPa (the `VascularSolveInput` limit), a single-segment `vascular.solver.solve_network` run must give the same flow (≤1e-9 relative).
Note: these inputs fall outside `ExperimentInput`'s validated range (pressure ≤ 10 kPa, length ≤ 100 mm). So the full `simulate()` cannot be called with them. We call its flow function directly. This is recorded as a scope limitation, not a bug.

## 4. Metrics
* Per-point relative error e = (Q_model − Q_meas)/Q_meas
* Bias (mean e), MAE (mean |e|), RMSE of e, max |e|
* 95 % Student-t CI of the mean e (n = 3, df = 2)
* S1-b: relative error of K_model vs 2495.224. S1-c: max and mean |relative error| over the T grid

## 5. Error budget for the model inputs (standard values, relative to Q)
| Source | u | Basis |
|---|---|---|
| Diameter (tube non-circularity and reading): Q ∝ D⁴ | 4 × (half-range of the 4 diameters)/√3/D̄ | uniform |
| Viscosity from temperature: thermometer divisions 0.2 °C → ±0.1 °C | abs(d ln μ/dT) × 0.1 K / √3, computed in script | uniform |
| Viscosity correlation | 0.5 % | stated accuracy class of reference correlations near ambient |
| Pressure unit ("mm Hg at 10 °C" vs conventional): 0.18 % | 0.18 %/√3 | uniform |
| Length ±1/20 mm, time ±0.25 s, volume ±0.5 mg | computed (all < 0.05 %) | uniform |

Combined u_c is the root-sum-square, and U = 2·u_c (≈95 %).

## 6. Acceptance criteria (pre-registered)
* **S1-a PASS** if every |e| ≤ U **and** |bias| ≤ U. Justification: for a no-fit prediction, the normalised error En = |e|/U ≤ 1 is the GUM/ISO 17043 convention. The measured-Q side is negligible here (time and volume < 0.05 %), so U is dominated by the geometry inputs.
* **S1-b PASS** if |e_K| ≤ U (same U, since the seven tubes had similar diameter-measurement methods).
* **S1-c PASS** if max |e| ≤ U over 1–45 °C.
* Any other outcome is reported as **FAIL**, with the measured discrepancy.

## 7. Disclosures (honesty about what was seen before pre-registration)
* The author of this protocol had read in the review that Poiseuille's data follow the D⁴ law, and had seen the value K'' = 2495.224. A rough mental estimate of the S1-b comparison was made while reading (it suggested agreement within about 1 %). S1-b is therefore **not blind**. S1-a (raw tube-A points) and S1-c had not been computed.
* The criteria above do not depend on that estimate. U is fixed by the input budget only.

## 8. Limitations known in advance
Non-circular, slightly tapered tubes. 19th-century metrology. The tube-A runs were part of Poiseuille's "first series", which he kept (only shorter tubes showed entrance deviations). Inertial entrance length ≈ 0.06·Re·D is checked in the script and must be < 1 % of L.
