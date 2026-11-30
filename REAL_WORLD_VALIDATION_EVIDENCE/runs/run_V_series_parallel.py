"""VERIFICATION (not validation): analytical checks that support S1/S2.
No measured data are used here. These checks only show that the engines solve their own equations correctly
and that the independent rectangular reference used in S2 is implemented correctly.
(The broader verification suite lives in runs/run_verification.py -> results/.)
Run: .venv\\Scripts\\python.exe REAL_WORLD_VALIDATION_EVIDENCE\\runs\\run_V_series_parallel.py
"""
from __future__ import annotations

import math

from validation_common import (ROOT, VascularNetwork, VascularNode, VascularSegment, VascularSolveInput, flow_ul_min,
                               provenance, rect_resistance_si, solve_network, write_json)

OUT = ROOT / "outputs" / "V_verification"
MU = 1.0e-3
checks = []


def check(name, value, reference, tol):
    rel = abs(value - reference) / abs(reference)
    checks.append({"check": name, "value": value, "reference": reference, "rel_error": rel, "tolerance": tol,
                   "pass": rel <= tol})


# 1. Analytical Hagen-Poiseuille at the S1 and S2 operating points
for label, p, r, L in (("S1 tube A, 773 mmHg", 773.443 * 133.322387415, 70.56e-6, 100.5e-3),
                       ("S2 M1, 200 mbar", 2e4, 25e-6, 40e-3)):
    check(f"flow_ul_min vs pi r^4 dP/(8 mu L): {label}", float(flow_ul_min(p, r, MU, L, 1)),
          math.pi * r**4 * p / (8 * MU * L) * 6e10, 1e-12)


# 2. Series and parallel combinations in the vascular solver
def net(segs, nodes):
    nn = [VascularNode(node_id=n, role=("inlet" if n == "in" else "outlet" if n == "out" else "junction"),
                       position_m=(float(i), 0.0, 0.0)) for i, n in enumerate(nodes)]
    ss = [VascularSegment(segment_id=f"s{i}", start_node_id=a, end_node_id=b, vessel_class="capillary", length_m=L,
                          radius_m=r, start_position_m=(0.0, 0.0, 0.0), end_position_m=(1.0, 0.0, 0.0),
                          geometry_basis="analytic test") for i, (a, b, r, L) in enumerate(segs)]
    return VascularNetwork(network_version="v", tissue_scope="test", inlet_node_id="in", outlet_node_id="out", nodes=nn,
                           segments=ss, geometry_note="test", physical_assumptions=["test"])


def R(r, L):
    return 8 * MU * L / (math.pi * r**4)


series = [("in", "j1", 30e-6, 5e-3), ("j1", "j2", 20e-6, 3e-3), ("j2", "out", 40e-6, 8e-3)]
res = solve_network(net(series, ["in", "j1", "j2", "out"]), VascularSolveInput(inlet_pressure_pa=1000, viscosity_pa_s=MU))
check("series of 3 tubes: total flow vs dP / sum(R)", res.inlet_flow_m3_s, 1000 / sum(R(r, L) for *_, r, L in series), 1e-9)
parallel = [("in", "out", 30e-6, 5e-3), ("in", "out", 20e-6, 3e-3), ("in", "out", 40e-6, 8e-3)]
res = solve_network(net(parallel, ["in", "out"]), VascularSolveInput(inlet_pressure_pa=1000, viscosity_pa_s=MU))
check("parallel of 3 tubes: total flow vs dP * sum(1/R)", res.inlet_flow_m3_s, 1000 * sum(1 / R(r, L) for *_, r, L in parallel), 1e-9)
for seg, (_, _, r, L) in zip(res.segments, parallel):
    check(f"parallel branch {seg.segment_id} flow split", seg.flow_rate_m3_s, 1000 / R(r, L), 1e-9)
# Wheatstone-type bridge: mass balance residual
bridge = [("in", "a", 30e-6, 5e-3), ("in", "b", 25e-6, 4e-3), ("a", "b", 15e-6, 2e-3), ("a", "out", 20e-6, 6e-3),
          ("b", "out", 35e-6, 7e-3)]
res = solve_network(net(bridge, ["in", "a", "b", "out"]), VascularSolveInput(inlet_pressure_pa=1000, viscosity_pa_s=MU))
checks.append({"check": "bridge network: max normalised junction mass-balance residual",
               "value": res.max_normalized_mass_balance_residual, "reference": 0.0,
               "rel_error": res.max_normalized_mass_balance_residual, "tolerance": 1e-12,
               "pass": res.max_normalized_mass_balance_residual <= 1e-12})
out_flow = sum(s.flow_rate_m3_s for s in res.segments if s.end_node_id == "out")
check("bridge network: inlet flow equals outlet flow", out_flow, res.inlet_flow_m3_s, 1e-12)

# 3. The independent rectangular reference used in S2
check("rect series, square duct vs Shah & London fRe = 56.908 -> R a^4/(mu L) = fRe/2",
      rect_resistance_si(1.0, 1.0, 1.0, 1.0), 56.908 / 2, 1e-3)
check("rect series, w/h = 1000: tends to 12 mu L/(w h^3) (1-0.63 h/w)",
      rect_resistance_si(1000.0, 1.0, 1.0, 1.0), 12 / (1000 * (1 - 0.630 / 1000)), 1e-4)

summary = {"type": "VERIFICATION (analytical, no measured data)", "checks": checks,
           "all_pass": all(c["pass"] for c in checks), "provenance": provenance()}
write_json(OUT / "V_series_parallel_results.json", summary)
for c in checks:
    print(("PASS" if c["pass"] else "FAIL"), f"{c['rel_error']:.2e}", c["check"])
print("ALL PASS" if summary["all_pass"] else "SOME FAILED")
