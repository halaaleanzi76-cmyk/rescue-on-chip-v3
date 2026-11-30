"""S1: Poiseuille (1846) glass capillary vs engine flow_ul_min. Follows protocols/S1_poiseuille1846_glass_capillary.md.
Run: .venv\\Scripts\\python.exe REAL_WORLD_VALIDATION_EVIDENCE\\runs\\run_S1_poiseuille1846.py
"""
from __future__ import annotations

import csv
import json
import math

import numpy as np

from validation_common import (PA_PER_MMHG, ROOT, error_stats, flow_ul_min, mu_water_pa_s, provenance,
                               read_csv_rows, rho_water_kg_m3, vascular_flow_ul_min, write_json)

OUT = ROOT / "outputs" / "S1_poiseuille1846"
OUT.mkdir(parents=True, exist_ok=True)
SRC = ROOT / "sources" / "extracted"

# ---- Inputs exactly as pre-registered ----
rows = read_csv_rows(SRC / "S1_poiseuille1846_tubeA.csv")
laws = json.loads((SRC / "S1_poiseuille1846_summary_laws.json").read_text(encoding="utf-8"))
exit_d = (0.1395, 0.1415)
entr_d = (0.1405, 0.1430)
d_exit, d_entr = math.sqrt(exit_d[0] * exit_d[1]), math.sqrt(entr_d[0] * entr_d[1])
d_mean_mm = (d_exit + d_entr) / 2
r_m = d_mean_mm / 2 * 1e-3
L_m = 100.5e-3
T = 10.0
mu = mu_water_pa_s(T)

# ---- Error budget (relative standard values on Q) ----
all_d = np.array(exit_d + entr_d)
u_d_rel = (all_d.max() - all_d.min()) / 2 / math.sqrt(3) / d_mean_mm
h = 1e-3
dlnmu_dT = (math.log(mu_water_pa_s(T + h)) - math.log(mu_water_pa_s(T - h))) / (2 * h)
budget = {
    "diameter (x4)": 4 * u_d_rel,
    "viscosity from temperature (+/-0.1 K)": abs(dlnmu_dT) * 0.1 / math.sqrt(3),
    "viscosity correlation": 0.005,
    "pressure unit mmHg@10C vs conventional": 0.0018 / math.sqrt(3),
    "length (+/-0.05 mm)": 0.05 / 100.5 / math.sqrt(3),
    "time (+/-0.25 s on >=1750 s)": 0.25 / 1750 / math.sqrt(3),
    "volume (+/-0.5 mg on 13.34 g)": 0.5e-3 / 13.34085 / math.sqrt(3),
}
u_c = math.sqrt(sum(v * v for v in budget.values()))
U = 2 * u_c

# ---- S1-a raw tube-A points ----
table = []
for row in rows:
    p_pa = float(row["pressure_mmHg"]) * PA_PER_MMHG
    q_meas = float(row["efflux_volume_cm3"]) * 1e3 / (float(row["efflux_time_s"]) / 60)  # uL/min
    q_model = float(flow_ul_min(p_pa, r_m, mu, L_m, 1))
    q_vasc = vascular_flow_ul_min(p_pa, r_m, L_m, mu) if p_pa <= 100_000 else None
    v = q_model / 6e10 / (math.pi * r_m**2)
    re = rho_water_kg_m3(T) * v * 2 * r_m / mu
    table.append({"point": row["point_id"], "pressure_mmHg": float(row["pressure_mmHg"]), "pressure_pa": p_pa,
                  "q_measured_ul_min": q_meas, "q_engine_ul_min": q_model, "q_vascular_ul_min": q_vasc,
                  "rel_error": (q_model - q_meas) / q_meas, "En": abs((q_model - q_meas) / q_meas) / U,
                  "reynolds": re, "entrance_length_fraction_of_L": 0.06 * re * 2 * r_m / L_m})
stats_a = error_stats([t["rel_error"] for t in table])
cons = [abs(t["q_vascular_ul_min"] / t["q_engine_ul_min"] - 1) for t in table if t["q_vascular_ul_min"] is not None]
pass_a = all(abs(t["rel_error"]) <= U for t in table) and abs(stats_a["bias"]) <= U


# ---- S1-b and S1-c: Poiseuille's constant K'' via the engine itself (D=1 mm, L=1 mm, P=1 mmHg) ----
def k_engine(t_c: float) -> float:
    q_ul_min = float(flow_ul_min(PA_PER_MMHG, 0.5e-3, mu_water_pa_s(t_c), 1e-3, 1))
    return q_ul_min * rho_water_kg_m3(t_c) * 1e-3 / 60  # uL/min -> mg/s ; 1 kg/m3 = 1e-3 mg/uL


k10_model = k_engine(10.0)
k10_meas = laws["K2_at_10C"]
e_b = (k10_model - k10_meas) / k10_meas
pass_b = abs(e_b) <= U
fit = laws["K2_temperature_fit"]
temps = [1.0] + [float(x) for x in range(5, 46, 5)]
tc_rows = []
for tc in temps:
    k_fit = fit["K1"] * (1 + fit["A"] * tc + fit["A2"] * tc * tc)
    k_mod = k_engine(tc)
    tc_rows.append({"T_C": tc, "K2_poiseuille_fit": k_fit, "K2_engine": k_mod, "rel_error": (k_mod - k_fit) / k_fit,
                    "mu_mPa_s": mu_water_pa_s(tc) * 1e3})
stats_c = error_stats([r["rel_error"] for r in tc_rows])
pass_c = stats_c["max_abs"] <= U

summary = {
    "study": "S1 Poiseuille 1846 glass capillary (validation against independent historical measurements)",
    "protocol": "protocols/S1_poiseuille1846_glass_capillary.md",
    "inputs": {"d_mean_mm": d_mean_mm, "radius_um": r_m * 1e6, "length_mm": 100.5, "T_C": T, "mu_mPa_s": mu * 1e3,
               "rho_kg_m3": rho_water_kg_m3(T), "calibrated_parameters": []},
    "error_budget_relative_standard": budget, "u_c": u_c, "U_k2": U,
    "S1a_tubeA": {"points": table, "stats": stats_a, "verdict": "PASS" if pass_a else "FAIL",
                  "vascular_vs_engine_max_rel_diff": max(cons) if cons else None},
    "S1b_K10": {"K2_measured": k10_meas, "K2_engine": k10_model, "rel_error": e_b, "En": abs(e_b) / U,
                "verdict": "PASS" if pass_b else "FAIL"},
    "S1c_K_of_T": {"rows": tc_rows, "stats": stats_c, "verdict": "PASS" if pass_c else "FAIL"},
    "provenance": provenance(),
}
write_json(OUT / "S1_results.json", summary)
with open(OUT / "S1a_tubeA_comparison.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(table[0]))
    w.writeheader(); w.writerows(table)
with open(OUT / "S1c_K_vs_temperature.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(tc_rows[0]))
    w.writeheader(); w.writerows(tc_rows)

# ---- Plots ----
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(1, 2, figsize=(10, 4))
pp = np.linspace(0, 800, 50)
ax[0].plot(pp, flow_ul_min(pp * PA_PER_MMHG, r_m, mu, L_m, 1), color="#2a6fdb", label="Engine (no fit)")
ax[0].fill_between(pp, flow_ul_min(pp * PA_PER_MMHG, r_m, mu, L_m, 1) * (1 - U),
                   flow_ul_min(pp * PA_PER_MMHG, r_m, mu, L_m, 1) * (1 + U), color="#2a6fdb", alpha=0.15,
                   label=f"Input tolerance band (±{U*100:.1f} %, k=2)")
ax[0].scatter([t["pressure_mmHg"] for t in table], [t["q_measured_ul_min"] for t in table], color="#d1495b", zorder=3,
              label="Poiseuille 1846, tube A (measured)")
ax[0].set_xlabel("Pressure (mm Hg)"); ax[0].set_ylabel("Flow (µL/min)")
ax[0].set_title("S1-a: glass capillary D=141 µm, L=100.5 mm, 10 °C"); ax[0].legend(fontsize=8)
ax[1].plot([r["T_C"] for r in tc_rows], [r["K2_poiseuille_fit"] for r in tc_rows], "o", color="#d1495b",
           label="Poiseuille's fit K''(T)")
ax[1].plot([r["T_C"] for r in tc_rows], [r["K2_engine"] for r in tc_rows], "-", color="#2a6fdb",
           label="Engine with μ(T) reference data")
ax[1].scatter([10], [k10_meas], marker="s", color="black", zorder=3, label="K'' at 10 °C (7 tubes)")
ax[1].set_xlabel("Temperature (°C)"); ax[1].set_ylabel("K'' (mg/s per mmHg·mm³)")
ax[1].set_title("S1-b/c: Poiseuille constant vs temperature"); ax[1].legend(fontsize=8)
fig.tight_layout(); fig.savefig(OUT / "S1_poiseuille1846.png", dpi=150)

print(json.dumps({k: (v["verdict"] if isinstance(v, dict) and "verdict" in v else None) for k, v in summary.items()
                  if k.startswith("S1")}, indent=1))
print("S1-a errors %:", [round(t["rel_error"] * 100, 3) for t in table], "U %:", round(U * 100, 3))
print("S1-b err %:", round(e_b * 100, 3), " S1-c max %:", round(stats_c["max_abs"] * 100, 3))
