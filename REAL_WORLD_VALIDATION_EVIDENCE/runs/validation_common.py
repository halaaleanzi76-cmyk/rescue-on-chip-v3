"""Shared helpers for the B (measured-data) validation runs. Imports the REAL engines unchanged."""
from __future__ import annotations

import json
import math
import platform
import sys
from pathlib import Path

import numpy as np
from scipy.stats import t as student_t

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
API = HERE.parents[1] / "artifacts" / "api-server"
sys.path.insert(0, str(API))

from simulation.engine import MODEL_VERSION as SIM_VERSION, flow_ul_min  # noqa: E402
from simulation.engine import rect_resistance_si as _engine_rect_resistance_si  # noqa: E402
from vascular.contracts import (  # noqa: E402
    VascularNetwork, VascularNode, VascularSegment, VascularSolveInput)
from vascular.solver import MODEL_VERSION as VASC_VERSION, solve_network  # noqa: E402

PA_PER_MMHG = 133.322387415  # conventional mm Hg (same constant as vascular/solver.py)
PA_PER_MBAR = 100.0


def mu_water_pa_s(t_c: float) -> float:
    """Kestin, Sokolov & Wakeham (1978) correlation as tabulated in the CRC Handbook (0-150 C)."""
    d = 20.0 - t_c
    log_ratio = d / (t_c + 96.0) * (1.2364 - 1.37e-3 * d + 5.7e-6 * d * d)
    return 1.0016e-3 * 10 ** log_ratio


def rho_water_kg_m3(t_c: float) -> float:
    """Kell (1975) density of air-free water at 1 atm, 0-150 C."""
    t = t_c
    num = (999.83952 + 16.945176 * t - 7.9870401e-3 * t**2 - 46.170461e-6 * t**3
           + 105.56302e-9 * t**4 - 280.54253e-12 * t**5)
    return num / (1 + 16.879850e-3 * t)


def single_segment_network(radius_m: float, length_m: float) -> VascularNetwork:
    """One rigid straight tube between an inlet and an outlet node, using the engine's own contract."""
    a, b = (0.0, 0.0, 0.0), (length_m, 0.0, 0.0)
    return VascularNetwork(
        network_version="validation-single-tube",
        tissue_scope="In-vitro rigid tube used for comparison with published measurements.",
        inlet_node_id="in", outlet_node_id="out",
        nodes=[VascularNode(node_id="in", role="inlet", position_m=a),
               VascularNode(node_id="out", role="outlet", position_m=b)],
        segments=[VascularSegment(segment_id="tube", start_node_id="in", end_node_id="out",
                                  vessel_class="capillary", length_m=length_m, radius_m=radius_m,
                                  start_position_m=a, end_position_m=b,
                                  geometry_basis="Published geometry of the measured device.")],
        geometry_note="Single segment.", physical_assumptions=["Rigid, Poiseuille."])


def vascular_flow_ul_min(p_pa: float, radius_m: float, length_m: float, mu: float) -> float:
    res = solve_network(single_segment_network(radius_m, length_m),
                        VascularSolveInput(boundary_mode="fixed_pressure", inlet_pressure_pa=p_pa,
                                           outlet_pressure_pa=0.0, viscosity_pa_s=mu))
    return res.inlet_flow_ul_min


def vascular_dp_pa(q_ul_min: float, radius_m: float, length_m: float, mu: float) -> float:
    res = solve_network(single_segment_network(radius_m, length_m),
                        VascularSolveInput(boundary_mode="fixed_inlet_flow", inlet_flow_ul_min=q_ul_min,
                                           outlet_pressure_pa=0.0, viscosity_pa_s=mu))
    return res.inlet_pressure_pa - res.outlet_pressure_pa


def rect_resistance_si(w, h, mu, length, nmax=201):
    """Exact laminar resistance of a rectangular duct (Fourier series; Bruus, Theoretical Microfluidics, 2008).

    S2 used this as an independent REFERENCE, written here before the engine had a rectangular option.
    Since engine bench-1.2.0 the series lives in the engine (simulation.engine.rect_resistance_si) and is
    imported from there, so there is one implementation; the same arithmetic, moved unchanged. The default
    of 100 odd terms (nmax=201) is kept so S2 and V reproduce their recorded numbers. Because the engine
    now contains this formula, agreement between the engine's rectangular path and this reference is not
    independent evidence (see README, addendum 2026-12-01)."""
    return _engine_rect_resistance_si(w, h, mu, length, nmax=nmax)


def error_stats(rel_errors) -> dict:
    e = np.asarray(rel_errors, dtype=float)
    n = len(e)
    out = {"n": n, "bias": float(e.mean()), "mae": float(np.abs(e).mean()),
           "rmse": float(np.sqrt((e**2).mean())), "max_abs": float(np.abs(e).max())}
    if n >= 2:
        se = float(e.std(ddof=1) / math.sqrt(n))
        w = float(student_t.ppf(0.975, n - 1) * se)
        out.update({"sd": float(e.std(ddof=1)), "bias_ci95": [out["bias"] - w, out["bias"] + w]})
    return out


def provenance() -> dict:
    import scipy
    return {"simulation_engine": SIM_VERSION, "vascular_engine": VASC_VERSION,
            "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__}


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def read_csv_rows(path: Path) -> list[dict]:
    import csv
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    return list(csv.DictReader(lines))
