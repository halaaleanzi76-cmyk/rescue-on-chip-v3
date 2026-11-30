"""Engine 4 — computational digital twin (0D Poiseuille microvascular network), reusing the platform's validated solver.

Uses vascular.graph.build_default_network + vascular.solver.solve_network (mass-conserving resistor network).
Mechanism parameters: blood viscosity factor, capillary constriction (radius reduction), microvascular obstruction
(fraction of capillary segments occluded).

What is defensible from DSA: under the central volume principle (flow = volume / transit time) and the ASSUMPTION that
territory blood volume is unchanged, the relative flow of the affected territory can be ESTIMATED as
q_rel ~ MTT_reference / MTT_affected. That single number does not identify the mechanism: viscosity, constriction and
obstruction can all produce it. The twin therefore calibrates EACH mechanism hypothesis to the same q_rel, applies the
hypothetical intervention, and reports the RANGE across hypotheses and parameter uncertainty.

This is a hypothetical research simulation. It does not predict treatment response, does not select drugs or doses,
and says nothing about blood–brain barrier safety.
"""
from __future__ import annotations

import math

import numpy as np

from vascular.contracts import VascularSolveInput
from vascular.graph import build_default_network
from vascular.solver import solve_network

MU0 = 0.0012
NET = build_default_network()
CAP = [s.segment_id for s in NET.segments if s.vessel_class == "capillary"]
CAP_R = {s.segment_id: s.radius_m for s in NET.segments if s.vessel_class == "capillary"}


def _occlusion_plan():
    """Order in which capillaries can be fully occluded without disconnecting any node (checked on the real solver)."""
    plan = []
    for sid in CAP:
        try:
            solve_network(NET, VascularSolveInput(occluded_segment_ids=plan + [sid]))
            plan.append(sid)
        except ValueError:
            continue
    return plan


OCC_PLAN = _occlusion_plan()


def flow(visc=1.0, constriction=0.0, obstruction=0.0) -> float:
    """Inlet flow (uL/min). obstruction in [0,1] = fraction of the occludable capillary set blocked; the fractional
    remainder is applied to the next capillary as a conductance loss (radius^4 scaling)."""
    x = obstruction * len(OCC_PLAN)
    k = int(np.floor(x))
    occl = OCC_PLAN[:k]
    radii = {}
    if constriction:
        radii = {sid: CAP_R[sid] * (1 - constriction) * 1e6 for sid in CAP if sid not in occl}
    if k < len(OCC_PLAN) and x - k > 1e-9:
        sid = OCC_PLAN[k]
        base_r = radii.get(sid, CAP_R[sid] * 1e6)
        radii[sid] = base_r * max(1 - (x - k), 1e-3) ** 0.25
    r = solve_network(NET, VascularSolveInput(viscosity_pa_s=MU0 * visc, radius_overrides_um=radii, occluded_segment_ids=occl))
    return float(r.inlet_flow_ul_min)


Q_BASE = flow()


_GRID = np.linspace(0.0, 0.95, 191)
_CURVES = {}


def _curve(key: str):
    """Relative flow vs mechanism magnitude, computed once with the real solver (monotone decreasing)."""
    if key not in _CURVES:
        _CURVES[key] = np.array([flow(**{key: float(x)}) for x in _GRID]) / Q_BASE
    return _CURVES[key]


def _calibrate(mech: str, q_rel: float) -> dict:
    """Mechanism magnitude reproducing q_rel: exact for viscosity (flow ~ 1/viscosity), interpolated on the solver
    curve for constriction / obstruction."""
    if mech == "viscosity":
        return {"visc": 1.0 / max(q_rel, 1e-3)}
    key = "constriction" if mech == "constriction" else "obstruction"
    c = _curve(key)
    q = float(np.clip(q_rel, c.min() + 1e-9, 1.0))
    return {key: float(np.interp(q, c[::-1], _GRID[::-1]))}


def simulate(q_rel_estimate: float | None, intervention: dict, n_mc: int = 60, seed: int = 7) -> dict:
    """intervention: {"viscosity_reduction": 0..0.5, "dilation": 0..0.5, "obstruction_clearance": 0..1}"""
    rng = np.random.default_rng(seed)
    # Experiment G (TEST-2): the DSA-derived relative-flow estimate (MTT ratio) had MAE 0.43 vs 0.13 for a constant
    # assumption, so imaging is NOT connected to the twin by default. The baseline flow is an ASSUMED scenario range
    # (uniform 0.4–0.8 of normal) unless a caller explicitly supplies a value.
    scenario = q_rel_estimate is None or not math.isfinite(q_rel_estimate)
    if scenario:
        q_rel_estimate = 0.6
        q_status = "assumed scenario range 0.4–0.8 of normal (DSA-derived estimate not validated: MAE 0.43 vs 0.13 for a constant)"
    else:
        q_rel_estimate = float(np.clip(q_rel_estimate, 0.15, 1.0))
        q_status = "user-supplied value (not validated)"
    vr, dl, oc = intervention.get("viscosity_reduction", 0.15), intervention.get("dilation", 0.10), intervention.get("obstruction_clearance", 0.30)
    per_mech, samples = {}, []
    for mech in ("viscosity", "constriction", "obstruction"):
        vals = []
        for i in range(n_mc if mech != "viscosity" else 1):
            q = (rng.uniform(0.4, 0.8) if (scenario and i) else q_rel_estimate * (1 + (rng.normal(0, 0.10) if i else 0)))
            q = float(np.clip(q, 0.15, 1.0))
            st = _calibrate(mech, q)
            visc = st.get("visc", 1.0) * (1 - vr)
            cons = max(0.0, 1 - (1 - st.get("constriction", 0.0)) * (1 + dl)) if "constriction" in st else 0.0
            obs = st.get("obstruction", 0.0) * (1 - oc)
            q_after = flow(visc=visc, constriction=cons, obstruction=obs) / Q_BASE
            vals.append((q, q_after))
            if mech == "viscosity":
                # viscosity hypothesis: Monte Carlo in closed form (flow ~ 1/viscosity), still via the solver for i=0
                for _ in range(n_mc - 1):
                    qq = float(np.clip(rng.uniform(0.4, 0.8) if scenario else q_rel_estimate * (1 + rng.normal(0, 0.10)), 0.15, 1.0))
                    vals.append((qq, min(1.0, qq / (1 - vr)) if vr < 1 else 1.0))
        arr = np.array(vals)
        rel = (arr[:, 1] - arr[:, 0]) / arr[:, 0]
        per_mech[mech] = {"baseline_rel_flow": float(np.median(arr[:, 0])), "simulated_rel_flow": float(np.median(arr[:, 1])),
                          "relative_improvement": float(np.median(rel)), "range": [float(np.percentile(rel, 5)), float(np.percentile(rel, 95))]}
        samples.extend(rel.tolist())
    samples = np.array(samples)
    base_flow = q_rel_estimate * Q_BASE
    med = float(np.median(samples))
    return {
        "baseline_flow_ul_min": base_flow, "simulated_flow_ul_min": base_flow * (1 + med),
        "normal_flow_ul_min": Q_BASE, "relative_improvement": med,
        "uncertainty_range": [float(np.percentile(samples, 5)), float(np.percentile(samples, 95))],
        "per_mechanism": per_mech, "intervention": {"viscosity_reduction": vr, "dilation": dl, "obstruction_clearance": oc},
        "parameter_status": {
            "affected_relative_flow": q_status, "territory_blood_volume": "assumed unchanged",
            "mechanism_magnitudes": "calibrated per hypothesis to the same relative flow (not identifiable from DSA)",
            "network_geometry": "assumed idealised network (platform default)", "intervention_effects": "hypothetical user inputs",
            "flows": "simulated (Poiseuille network solver)"},
        "assumptions": [
            "0D Newtonian Poiseuille network; no pulsatility, autoregulation, collaterals or non-Newtonian rheology.",
            "Baseline relative flow is an assumed scenario range (0.4–0.8 of normal); it is not estimated from the angiogram.",
            "Mechanism magnitudes are not identifiable from DSA: results are shown as a range across hypotheses.",
            "Hypothetical simulation only: not a prediction of treatment response, drug choice, dose or barrier safety."],
    }
