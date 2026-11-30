"""S2: Buker et al. (Metrology 2026) rigid 50x50 um TOPAS channel vs engines. Follows protocols/S2_buker2026_rigid_square_microchannel.md.
Run: .venv\\Scripts\\python.exe REAL_WORLD_VALIDATION_EVIDENCE\\runs\\run_S2_buker2026.py
"""
from __future__ import annotations

import csv
import json
import math

import numpy as np

from validation_common import (PA_PER_MBAR, ROOT, error_stats, flow_ul_min, mu_water_pa_s, provenance,
                               read_csv_rows, rect_resistance_si, vascular_dp_pa, write_json)

OUT = ROOT / "outputs" / "S2_buker2026"
OUT.mkdir(parents=True, exist_ok=True)
SRC = ROOT / "sources" / "extracted"
rows = read_csv_rows(SRC / "S2_buker2026_channel2.csv")
budget = json.loads((SRC / "S2_buker2026_error_budget.json").read_text(encoding="utf-8"))

W = H = 50e-6
L = 40e-3
MU = mu_water_pa_s(20.0)
U_MODEL = budget["theory_geometry_viscosity_expanded_k2_relative"]["w_h_uncorrelated"]
U_MEAS = budget["measured_resistance_expanded_95pct_relative"]
UL_MIN_PER_ML_H = 1e3 / 60


def to_mbar_h_ml(r_si: float) -> float:
    # dp[mbar] = R_si * Q[m3/s] / 100 ; Q[m3/s] = Q[mL/h] * 1e-6/3600
    return r_si * 1e-6 / 3600 / PA_PER_MBAR


mappings = {"M1_hydraulic_diameter": (2 * W * H / (W + H)) / 2, "M2_equal_area": math.sqrt(W * H / math.pi)}
r_rect = to_mbar_h_ml(rect_resistance_si(W, H, MU, L))

results = {"study": "S2 Buker et al. 2026 rigid square microchannel", "protocol": "protocols/S2_buker2026_rigid_square_microchannel.md",
           "inputs": {"w_um": 50, "h_um": 50, "L_mm": 40, "mu_mPa_s": MU * 1e3, "calibrated_parameters": []},
           "reference_rectangular_series_mbar_h_per_mL": r_rect, "systems": {}, "provenance": provenance()}
point_rows = []
for system in ("MIC", "Cetoni"):
    pts = [r for r in rows if r["system"] == system]
    q = np.array([float(r["ref_flow_mL_h"]) for r in pts])
    dp = np.array([float(r["dp_mbar"]) for r in pts])
    r_meas = float((q * dp).sum() / (q * q).sum())  # LSQ through origin
    sys_out = {"R_measured_mbar_h_per_mL": r_meas, "U_meas": U_MEAS[system],
               "reference_rect_vs_measured_rel": (r_rect - r_meas) / r_meas,
               "reference_rect_En": abs(r_rect - r_meas) / math.sqrt((U_MEAS[system] * r_meas) ** 2 + (U_MODEL * r_rect) ** 2),
               "mappings": {}}
    for name, rad in mappings.items():
        # Path (a): simulation.engine.flow_ul_min -> resistance
        q_ul_min_at_1pa = float(flow_ul_min(1.0, rad, MU, L, 1))
        r_si = 1.0 / (q_ul_min_at_1pa / 6e10)
        r_model = to_mbar_h_ml(r_si)
        en = abs(r_model - r_meas) / math.sqrt((U_MEAS[system] * r_meas) ** 2 + (U_MODEL * r_model) ** 2)
        # Path (b): vascular solver, fixed inlet flow at each measured non-zero flow
        rel_pts, abs_pts, cons = [], [], []
        for qi, dpi in zip(q, dp):
            if qi <= 0:
                continue
            dp_vasc = vascular_dp_pa(qi * UL_MIN_PER_ML_H, rad, L, MU) / PA_PER_MBAR
            dp_eng = r_model * qi
            cons.append(abs(dp_vasc / dp_eng - 1))
            rel_pts.append((dp_vasc - dpi) / dpi)
            abs_pts.append(dp_vasc - dpi)
            point_rows.append({"system": system, "mapping": name, "radius_um": rad * 1e6, "ref_flow_mL_h": qi,
                               "dp_measured_mbar": dpi, "dp_vascular_mbar": dp_vasc, "dp_flow_ul_min_mbar": dp_eng,
                               "dp_rect_reference_mbar": r_rect * qi, "rel_error": (dp_vasc - dpi) / dpi})
        abs_pts = np.array(abs_pts)
        pointwise = {"all": {**error_stats(rel_pts), "mae_mbar": float(np.abs(abs_pts).mean()),
                             "rmse_mbar": float(np.sqrt((abs_pts**2).mean())), "bias_mbar": float(abs_pts.mean())},
                     "excluding_lowest_flow": error_stats(rel_pts[1:])}
        sys_out["mappings"][name] = {"radius_um": rad * 1e6, "R_model_mbar_h_per_mL": r_model,
                                     "rel_error": (r_model - r_meas) / r_meas, "En": en,
                                     "pass": bool(en <= 1), "pointwise": pointwise,
                                     "vascular_vs_flow_ul_min_max_rel_diff": max(cons)}
    results["systems"][system] = sys_out

for name in mappings:
    ok = all(results["systems"][s]["mappings"][name]["pass"] for s in ("MIC", "Cetoni"))
    results[f"verdict_{name}"] = "PASS" if ok else "FAIL"
results["verdict_reference_rectangular_series_not_engine"] = (
    "agrees (En<=1 both systems)" if all(results["systems"][s]["reference_rect_En"] <= 1 for s in ("MIC", "Cetoni"))
    else "disagrees")

write_json(OUT / "S2_results.json", results)
with open(OUT / "S2_pointwise.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(point_rows[0]))
    w.writeheader(); w.writerows(point_rows)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
qq = np.linspace(0, 0.47, 50)
colors = {"M1_hydraulic_diameter": "#d1495b", "M2_equal_area": "#edae49"}
for name, rad in mappings.items():
    r_model = results["systems"]["MIC"]["mappings"][name]["R_model_mbar_h_per_mL"]
    ax[0].plot(qq, r_model * qq, color=colors[name], label=f"Engine, {name} (r={rad*1e6:.1f} µm)")
ax[0].plot(qq, r_rect * qq, "k--", lw=1, label="Rectangular-duct series (reference, not engine)")
for system, mk in (("MIC", "o"), ("Cetoni", "s")):
    pts = [r for r in rows if r["system"] == system]
    ax[0].scatter([float(r["ref_flow_mL_h"]) for r in pts], [float(r["dp_mbar"]) for r in pts], marker=mk,
                  facecolor="none", edgecolor="#2a6fdb", s=45, label=f"Measured ({system})")
ax[0].set_xlabel("Reference flow (mL/h)"); ax[0].set_ylabel("Δp (mbar)")
ax[0].set_title("S2: 50×50 µm × 40 mm rigid TOPAS channel, water 20 °C"); ax[0].legend(fontsize=7)
labels, vals, errs = [], [], []
for system in ("MIC", "Cetoni"):
    s = results["systems"][system]
    labels.append(f"Measured\n{system}"); vals.append(s["R_measured_mbar_h_per_mL"]); errs.append(s["U_meas"] * s["R_measured_mbar_h_per_mL"])
for name in mappings:
    rm = results["systems"]["MIC"]["mappings"][name]["R_model_mbar_h_per_mL"]
    labels.append(name.replace("_", "\n", 1)); vals.append(rm); errs.append(U_MODEL * rm)
labels.append("Rect. series\n(reference)"); vals.append(r_rect); errs.append(U_MODEL * r_rect)
ax[1].bar(range(len(vals)), vals, yerr=errs, capsize=4,
          color=["#2a6fdb", "#2a6fdb", colors["M1_hydraulic_diameter"], colors["M2_equal_area"], "#999999"])
ax[1].set_xticks(range(len(vals))); ax[1].set_xticklabels(labels, fontsize=8)
ax[1].set_ylabel("Hydraulic resistance (mbar·h/mL)"); ax[1].set_title("Resistance with 95 % tolerance bars")
fig.tight_layout(); fig.savefig(OUT / "S2_buker2026.png", dpi=150)

for system in ("MIC", "Cetoni"):
    s = results["systems"][system]
    print(system, "R_meas=%.1f" % s["R_measured_mbar_h_per_mL"], "rect ref rel=%.2f%%" % (100 * s["reference_rect_vs_measured_rel"]),
          {n: ("R=%.1f" % m["R_model_mbar_h_per_mL"], "err=%.1f%%" % (100 * m["rel_error"]), "En=%.2f" % m["En"]) for n, m in s["mappings"].items()})
print({k: v for k, v in results.items() if k.startswith("verdict")})
