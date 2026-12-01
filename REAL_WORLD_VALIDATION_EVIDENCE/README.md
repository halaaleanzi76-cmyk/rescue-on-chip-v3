# REAL_WORLD_VALIDATION_EVIDENCE: index and results

> **What this is.** Computational reproductions of **other groups' published laboratory measurements**, run through the **unchanged** Rescue-on-Chip engines. **No new laboratory experiment was performed by this project.** No measured number was invented, and failures are reported as failures.

The folder has three kinds of evidence. They are kept separate and one is never used as evidence for another:

| | Kind | Where | Verdict |
|---|---|---|---|
| **A** | **Verification**: the code solves its own equations correctly (analytic Poiseuille, series/parallel, mass balance, washout, tracer) | `EVIDENCE_REPORT.md` and `results/` (earlier suite, `runs/run_verification.py`); plus `outputs/V_verification/` (this round) | ✅ PASS. This round: 11/11 analytic checks, worst relative error 5×10⁻⁶ (rectangular reference series) and ≤4×10⁻¹⁶ for the engines |
| **B** | **Validation**: agreement with independent **measured** data | `protocols/`, `sources/extracted/`, `runs/run_S*.py`, `outputs/S*/` (this round) | **S1 PASS**, **S2 FAIL** (details below) |
| **C** | Clinical validation | `EVIDENCE_REPORT.md` | Not performed, and not possible with these engines |

The B statement in `EVIDENCE_REPORT.md` ("independent empirical validation is not currently possible") was written before this search. It is now **partly superseded**: B is possible and was done for the Poiseuille flow law (single straight tube). It remains not done for the network, washout and tracer parts (see "Not validated" below).

---

## B results (pre-registered; protocols hashed before running, see `protocols/PREREGISTRATION.sha256`)

### S1: Poiseuille (1846), glass capillary, water, 10 °C → **PASS**
*Data:* Poiseuille's raw efflux runs for tube A (D̄ = 141.1 µm, L = 100.5 mm, P = 386–773 mm Hg). Also his 7-tube constant K'' and his temperature law K''(T), 0–45 °C. These are public-domain 1846 data, as transcribed in Sutera & Skalak, *Annu. Rev. Fluid Mech.* 25:1 (1993).
*Engine:* `simulation.engine.flow_ul_min` (the flow law inside `simulate()`), cross-checked with a single-segment `vascular.solver` run (identical to 2×10⁻¹⁶). **No fitted parameter.** Viscosity comes from independent reference data (Kestin et al. / CRC).

| Test | Result | Pre-registered limit | Verdict |
|---|---|---|---|
| S1-a: 3 raw tube-A points | errors +0.23 %, +0.25 %, +0.28 %. Bias +0.25 % (95 % CI +0.18 to +0.32 %), RMSE 0.25 % | every \|e\| ≤ 5.83 % and \|bias\| ≤ 5.83 % (k = 2 input tolerance, dominated by the D⁴ sensitivity to the tube diameter) | **PASS** |
| S1-b: K'' at 10 °C (7 tubes) | engine 2503.9 vs measured 2495.2 → +0.35 % | ≤ 5.83 % | **PASS** (not blind, see protocol §7) |
| S1-c: K''(T), 1–45 °C (Poiseuille's own fit) | max \|e\| 0.81 %, mean bias +0.37 % | ≤ 5.83 % | **PASS** |

*Discrepancy:* the small, consistent +0.25 % bias matches in size the stated ambiguity of "mm Hg at 10 °C" vs conventional mm Hg (−0.18 %) plus the reference-viscosity tolerance. It was **not** tuned away. Re ≤ 53, and the entrance length is ≤ 0.45 % of L, so the assumptions hold.
*Limits:* one tube for the raw points; 19th-century metrology; S1-c tests Poiseuille's fit, not raw data. The inputs (≈103 kPa, 100.5 mm) lie **outside `ExperimentInput`'s allowed range** (pressure ≤ 10 kPa, length ≤ 100 mm), so the flow function was called directly rather than through the full `simulate()` API.

### S2: Büker et al. (Metrology 2026), rigid 50 × 50 µm square TOPAS channel, water, 20 °C → **FAIL**
*Data:* RISE/IPQ measured flow vs Δp, Tables 3–4 (MIC pressure controller, 3 points; Cetoni syringe pump, 5 points), with their GUM budget (U = 7.2 % / 6.1 %, 95 %). doi:10.3390/metrology6040090.
*Engine:* the engines only know **circular** tubes, so the square channel has to be entered as a radius. Two standard mappings were pre-registered.

| | Resistance (mbar·h/mL) | vs measured MIC / Cetoni | En (MIC / Cetoni) | Verdict (En ≤ 1 both) |
|---|---|---|---|---|
| Measured, through-origin slope | 507.8 (MIC) · 513.6 (Cetoni) | — | — | — |
| **M1** engine, r = D_h/2 = 25.0 µm | 725.5 | **+42.9 % / +41.3 %** | 3.58 / 3.66 | **FAIL** |
| **M2** engine, equal-area r = 28.2 µm | 447.5 | **−11.9 % / −12.9 %** | 1.28 / 1.52 | **FAIL** |
| Rectangular-duct series (**reference, not in the engine**) | 506.7 | −0.2 % / −1.3 % | ≤ 0.2 | agrees |

Pointwise Δp (descriptive): M1 MAE 40 / 43 mbar, M2 MAE 14 / 17 mbar (MIC / Cetoni). Full tables are in `outputs/S2_buker2026/`.
*Reason for failure:* this is a **model-form limitation, not a numerical bug**. A circular-tube formula cannot represent a square duct (square-duct fRe = 56.9 vs 64 for a circle). The data are good: the exact rectangular formula matches them within 1.4 %. The outcome was predictable from theory, and the protocol says so.
*What would fix it (for the engine owners, not done here):* add a rectangular cross-section (w, h) option using the series already in `runs/validation_common.py::rect_resistance_si`, then re-run S2 unchanged.

### Addendum 2026-12-01: engine rectangular option, S2 re-run and S2-R (post-hoc)
*Engine change:* `bench-1.2.0` adds a rectangular cross-section (`cross_section`, `channel_width_um`, `channel_height_um`). The duct series now lives in the engine (`simulation/engine.py::rect_resistance_si`, 1000 odd terms by default); `runs/validation_common.py` imports it from there and keeps its own default of 100 odd terms, so S2 and V reproduce their recorded numbers (re-run checked 2026-12-01). One implementation; the engine imports nothing from this folder. Circular stays the default; the circular path reproduces `bench-1.0.2` bit for bit.
*S2 re-run, script unchanged:* `run_S2_buker2026.py` maps the square channel onto a circular radius (M1, M2) by design, so it cannot use the new option. Re-running it gives the same numbers as above (largest relative difference 1e-13, from library versions) and the same verdict: **S2 FAIL**. The pre-registered outputs in `outputs/S2_buker2026/` were left as committed; the re-run copy is in `benchmarks/S2_rerun_v4/`.
*S2-R (`runs/run_S2R_posthoc_rect_engine.py` → `outputs/S2R_posthoc_rect/`), **post-hoc, not pre-registered**:* the same channel, data and En ≤ 1 rule through the engine's rectangular path. It agrees (see the output file), but the outcome was known before running, because the engine uses the same series as S2's reference. It shows the engine can now express the geometry; it is **not** independent evidence and does **not** change S2's verdict. The series is verified separately against the square-duct fRe of Shah & London and the parallel-plate limit (validation suite, category A).

*`results/` is the record of the earlier suite* (`validation-suite-1.0.0`, run 2026-11-29, written before this search, so it still says B NOT_POSSIBLE). It is kept unchanged as that historical record. The current suite (`validation-suite-1.3.0`, B FAIL 1/2) runs live at `/api/validation/run`, and its snapshot is `benchmarks/v4_after.json`. Running `runs/run_verification.py` rewrites `results/`; restore it with `git checkout -- REAL_WORLD_VALIDATION_EVIDENCE/results` unless the record is meant to be replaced. Its `.sha256` is the hash of the LF text; on Windows the file is written with CRLF, so hash it after normalising line endings.

### Not validated against measured data (explicit)
| Engine part | Why |
|---|---|
| Vascular **multi-branch** flow distribution | No in-scope dataset with usable numbers could be obtained. Best candidate: Guermonprez et al. 2015 (ladder network), but the full text was not machine-retrievable. The solver is validated only as a single segment (S1, S2) and verified for series, parallel and bridge networks. |
| Dead-volume **washout** | No open dataset with measured outflow concentration vs time and an independently known dead volume and flow. |
| Two-compartment **permeability tracer** | Published permeabilities are themselves fitted with the same compartment model, and permeability is an engine **input**, so comparing would be circular. |
| Prescribed **pressure transients** | These are user-prescribed relaxations, not predictions. Validation needs the user's own controller measurements. |

Full search log with accepted and rejected studies, licenses and reasons: `sources/VALIDATION_SEARCH_LOG.md`.

---

## Reproduce
```powershell
.venv\Scripts\python.exe REAL_WORLD_VALIDATION_EVIDENCE\runs\run_S1_poiseuille1846.py
```
```powershell
.venv\Scripts\python.exe REAL_WORLD_VALIDATION_EVIDENCE\runs\run_S2_buker2026.py
```
```powershell
.venv\Scripts\python.exe REAL_WORLD_VALIDATION_EVIDENCE\runs\run_V_series_parallel.py
```
Requires numpy, scipy, pydantic (project venv) and matplotlib (`pip install -r requirements-validation.txt` at the repository root). Engines: `bench-1.0.2`, `vascular-poiseuille-network-0.1.0`. The outputs are deterministic, and checksums are in `outputs/SHA256SUMS.txt`.

## Licensing of data in this folder
Only numeric values are stored, each with a citation. No third-party PDF or article file was added in this round. The 1846 data are public domain. For the 2026 MDPI article, the table values are cited, and the raw data are "available on request" from the authors.

---

## ملخص بالعربي
- هذي **إعادة حساب** لقياسات مخبرية نشرتها فرق أخرى، شغّلناها على المحرّكات بدون أي تعديل. **ما سوّينا تجربة مخبرية جديدة.**
- **S1 (بوازوي 1846، أنبوب زجاجي): نجح.** خطأ المحرك 0.23–0.28% بدون أي معايرة، والحد المسجّل مسبقاً ±5.8%.
- **S2 (قناة مربعة صلبة 50×50 ميكرون، 2026): فشل.** المحرك يعامل القنوات كأنابيب دائرية، فطلع الخطأ +42% أو −12% حسب طريقة التحويل. السبب حدّ في شكل النموذج، مو خلل حسابي. الصيغة المستطيلة الصحيحة تطابق القياس ضمن 1.4%.
- الشبكة المتفرعة والغسل والنفاذية: **ما لقينا بيانات مقاسة مناسبة ومتاحة**، فما تُعتبر متحقَّقاً منها مقابل الواقع.
