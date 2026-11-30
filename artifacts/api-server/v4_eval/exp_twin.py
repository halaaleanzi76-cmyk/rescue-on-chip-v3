"""Experiment E — digital twin validation against analytic solutions and an INDEPENDENT dense solver.

1. Single-tube Hagen–Poiseuille (analytic) vs the platform solver on a one-segment network.
2. Full default network: independent nodal-analysis solver written here (numpy dense Laplacian) vs the platform solver.
3. Mass conservation at every junction; global inflow = outflow.
4. Pressure–flow linearity, viscosity–flow (Q ~ 1/mu), radius–flow (Q ~ r^4 for uniform scaling).
5. Calibration accuracy (grid interpolation) vs exact solver evaluation; Monte-Carlo convergence of the scenario range.
6. Physical consistency: more dilation / clearance / viscosity reduction never lowers simulated flow.
Run:  python -m v4_eval.exp_twin
"""
import json
import math
from pathlib import Path

import numpy as np

from v4 import twin
from vascular.contracts import VascularNetwork, VascularNode, VascularSegment, VascularSolveInput
from vascular.solver import solve_network

EV = Path(__file__).resolve().parents[3] / "docs" / "v4" / "evidence"


def independent_flow(net, mu=0.0012, p_in=1000.0, p_out=0.0, radius_scale=1.0):
    nodes = [n.node_id for n in net.nodes]; idx = {n: i for i, n in enumerate(nodes)}
    G = np.zeros((len(nodes), len(nodes)))
    for s in net.segments:
        g = math.pi * (s.radius_m * radius_scale) ** 4 / (8 * mu * s.length_m)
        a, b = idx[s.start_node_id], idx[s.end_node_id]
        G[a, a] += g; G[b, b] += g; G[a, b] -= g; G[b, a] -= g
    fixed = {idx[net.inlet_node_id]: p_in, idx[net.outlet_node_id]: p_out}
    free = [i for i in range(len(nodes)) if i not in fixed]
    p = np.zeros(len(nodes))
    for i, v in fixed.items():
        p[i] = v
    rhs = -G[np.ix_(free, list(fixed))] @ np.array(list(fixed.values()))
    p[free] = np.linalg.solve(G[np.ix_(free, free)], rhs)
    q_in = 0.0
    for s in net.segments:
        g = math.pi * (s.radius_m * radius_scale) ** 4 / (8 * mu * s.length_m)
        if s.start_node_id == net.inlet_node_id:
            q_in += g * (p[idx[s.start_node_id]] - p[idx[s.end_node_id]])
        if s.end_node_id == net.inlet_node_id:
            q_in += g * (p[idx[s.end_node_id]] - p[idx[s.start_node_id]])
    return q_in * 1e9 * 60


def run():
    res = {}
    # 1. analytic single tube
    r, L, mu, dp = 25e-6, 1e-3, 0.0012, 1000.0
    net1 = VascularNetwork(network_version="t", tissue_scope="t", inlet_node_id="a", outlet_node_id="b",
                           nodes=[VascularNode(node_id="a", role="inlet", position_m=(0, 0, 0)), VascularNode(node_id="b", role="outlet", position_m=(L, 0, 0))],
                           segments=[VascularSegment(segment_id="s", start_node_id="a", end_node_id="b", vessel_class="capillary", length_m=L, radius_m=r,
                                                     start_position_m=(0, 0, 0), end_position_m=(L, 0, 0), geometry_basis="test")],
                           geometry_note="t", physical_assumptions=["t"])
    q_an = math.pi * r ** 4 * dp / (8 * mu * L) * 1e9 * 60
    q_sv = solve_network(net1, VascularSolveInput(inlet_pressure_pa=dp, viscosity_pa_s=mu)).inlet_flow_ul_min
    res["analytic_tube_rel_error"] = abs(q_sv - q_an) / q_an
    # 2. independent solver on the full network
    q_ind = independent_flow(twin.NET)
    res["independent_solver_rel_error"] = abs(twin.Q_BASE - q_ind) / q_ind
    # 3. mass conservation
    sol = solve_network(twin.NET, VascularSolveInput())
    res["max_junction_residual_rel"] = float(sol.max_normalized_mass_balance_residual)
    # 4. relationships
    q1 = twin.flow(); q_mu2 = twin.flow(visc=2.0)
    res["viscosity_halving_error"] = abs(q_mu2 / q1 - 0.5) / 0.5
    p2 = solve_network(twin.NET, VascularSolveInput(inlet_pressure_pa=2000)).inlet_flow_ul_min
    res["pressure_linearity_error"] = abs(p2 / sol.inlet_flow_ul_min - 2.0) / 2.0
    q_r = independent_flow(twin.NET, radius_scale=1.1)
    res["radius_scaling_error_r4"] = abs(q_r / q_ind - 1.1 ** 4) / 1.1 ** 4
    # 5. calibration accuracy (interpolated grid vs exact solver) over a range of target flows
    errs = []
    for target in np.linspace(0.3, 0.95, 14):
        for m in ("constriction", "obstruction"):
            st = twin._calibrate(m, float(target))
            errs.append(abs(twin.flow(**st) / twin.Q_BASE - target) / target)
    res["calibration_max_rel_error"] = float(max(errs))
    a = twin.simulate(0.6, {}, n_mc=60, seed=1)["uncertainty_range"]; b = twin.simulate(0.6, {}, n_mc=240, seed=2)["uncertainty_range"]
    res["mc_range_change_60_vs_240_samples"] = [abs(a[0] - b[0]), abs(a[1] - b[1])]
    # 6. physical consistency (monotone responses)
    mono = []
    for key in ("viscosity_reduction", "dilation", "obstruction_clearance"):
        vals = [twin.simulate(0.6, {"viscosity_reduction": 0, "dilation": 0, "obstruction_clearance": 0, key: x}, n_mc=20)["relative_improvement"] for x in (0, 0.1, 0.2, 0.3)]
        mono.append({"parameter": key, "improvements": vals, "monotone_non_decreasing": all(y >= x - 1e-9 for x, y in zip(vals, vals[1:]))})
    res["monotonicity"] = mono
    zero = twin.simulate(0.6, {"viscosity_reduction": 0, "dilation": 0, "obstruction_clearance": 0}, n_mc=20)
    res["no_intervention_improvement"] = zero["relative_improvement"]
    numeric = [v for k, v in res.items() if k.endswith("error") or k.endswith("_rel") or k == "max_junction_residual_rel"]
    numeric = [v for v in numeric if isinstance(v, (int, float)) and v == v]
    res["max_reference_error"] = float(max(numeric))
    res["target_below_5pct_met"] = res["max_reference_error"] < 0.05
    (EV / "exp_E_twin.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "monotonicity"}, indent=1, default=float))
    print([m["monotone_non_decreasing"] for m in mono])


if __name__ == "__main__":
    run()
