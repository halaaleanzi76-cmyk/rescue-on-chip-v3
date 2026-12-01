"""S2-R (POST-HOC, NOT PRE-REGISTERED): the S2 channel through the engine's rectangular cross-section option.

Same data, same constants and the same acceptance rule as protocols/S2_buker2026_rigid_square_microchannel.md
(En <= 1 for both measuring systems, U_model = 6.7 %), applied to the engine path that did not exist when S2
was pre-registered: simulate(ExperimentInput(cross_section="rectangular", ...)), engine >= bench-1.2.0.

Disclosures, recorded in the output:
* Not pre-registered. Written after S2 failed and after the engine gained the option S2's report recommended.
* The outcome was known before running: the engine's rectangular path calls the same rect_resistance_si
  that S2 used as its reference, which already agreed with the measurements. This run therefore shows that
  the engine now expresses the geometry; it is NOT independent evidence beyond S2's reference comparison.
  The series itself is verified separately against literature limits (square-duct fRe 56.908, parallel plates).
* It does not change S2's pre-registered verdict (FAIL for M1 and M2), which stands.

Run: .venv\\Scripts\\python.exe REAL_WORLD_VALIDATION_EVIDENCE\\runs\\run_S2R_posthoc_rect_engine.py
"""
from __future__ import annotations

import json
import math

import numpy as np

from validation_common import ROOT, mu_water_pa_s, provenance, read_csv_rows, write_json

from simulation.config import ExperimentInput  # noqa: E402  (validation_common puts the API on sys.path)
from simulation.engine import simulate  # noqa: E402

OUT = ROOT / "outputs" / "S2R_posthoc_rect"
SRC = ROOT / "sources" / "extracted"
rows = read_csv_rows(SRC / "S2_buker2026_channel2.csv")
budget = json.loads((SRC / "S2_buker2026_error_budget.json").read_text(encoding="utf-8"))
U_MODEL = budget["theory_geometry_viscosity_expanded_k2_relative"]["w_h_uncorrelated"]
U_MEAS = budget["measured_resistance_expanded_95pct_relative"]
W_UM = H_UM = 50.0
L_MM = 40.0
MU = mu_water_pa_s(20.0)


def to_mbar_h_ml(r_si: float) -> float:
    return r_si * 1e-6 / 3600 / 100.0


cfg = ExperimentInput(cross_section="rectangular", channel_width_um=W_UM, channel_height_um=H_UM, length_mm=L_MM,
                      channels=1, viscosity_mpas=MU * 1e3, radius_cv_pct=0, replicates=3)
run = simulate(cfg)
r_model = to_mbar_h_ml(run["resistance_pa_s_m3"])

systems = {}
for system in ("MIC", "Cetoni"):
    pts = [r for r in rows if r["system"] == system]
    q = np.array([float(r["ref_flow_mL_h"]) for r in pts])
    dp = np.array([float(r["dp_mbar"]) for r in pts])
    r_meas = float((q * dp).sum() / (q * q).sum())  # LSQ through origin, as in S2
    en = abs(r_model - r_meas) / math.sqrt((U_MEAS[system] * r_meas) ** 2 + (U_MODEL * r_model) ** 2)
    nz = q > 0
    systems[system] = {"R_model_mbar_h_per_mL": r_model, "R_measured_mbar_h_per_mL": r_meas, "U_meas_rel": U_MEAS[system],
                       "rel_error": (r_model - r_meas) / r_meas, "En": en, "pass": bool(en <= 1),
                       "pointwise_dp_mae_mbar": float(np.abs(r_model * q[nz] - dp[nz]).mean())}

s2 = json.loads((ROOT / "outputs" / "S2_buker2026" / "S2_results.json").read_text(encoding="utf-8"))
result = {
    "id": "S2-R", "study": "S2", "title": "S2 channel through the engine's rectangular cross-section option",
    "preregistered": False, "posthoc": True, "counts_toward_B": False,
    "independent_of_S2_reference": False,
    "disclosure": [
        "Not pre-registered: written after S2 failed and after the engine gained the rectangular option.",
        "Outcome known before running: the engine calls the same rect_resistance_si that S2 used as its reference.",
        "Shows that the engine can now express the geometry; it is not independent evidence beyond S2's reference.",
        "S2's pre-registered verdict (FAIL for M1 and M2) is unchanged.",
    ],
    "engine_path": "simulation.engine.simulate(ExperimentInput(cross_section='rectangular'))",
    "inputs": {"w_um": W_UM, "h_um": H_UM, "L_mm": L_MM, "mu_mPa_s": MU * 1e3, "calibrated_parameters": []},
    "rule": "En <= 1 for both systems (S2 protocol section 5)", "tolerance_En": 1.0, "U_model": U_MODEL,
    "engine_fRe_square": 2 * run["resistance_pa_s_m3"] * (W_UM * 1e-6) ** 4 / (MU * L_MM * 1e-3),
    "engine_vs_S2_reference_rel_diff": r_model / s2["reference_rectangular_series_mbar_h_per_mL"] - 1,
    "systems": systems,
    "verdict": "PASS" if all(s["pass"] for s in systems.values()) else "FAIL",
    "provenance": {**provenance(), "engine_model_version": run["model_version"]},
}
write_json(OUT / "S2R_posthoc_results.json", result)
for k, v in systems.items():
    print(k, "R_model=%.1f R_meas=%.1f err=%+.2f%% En=%.2f" % (v["R_model_mbar_h_per_mL"], v["R_measured_mbar_h_per_mL"], 100 * v["rel_error"], v["En"]))
print("verdict (post-hoc):", result["verdict"], "| engine vs S2 reference:", result["engine_vs_S2_reference_rel_diff"])
