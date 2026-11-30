"""Auditable, uncalibrated hydraulic + tracer calculations, not a disease model."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import numpy as np
import scipy
import pandas as pd
from scipy.integrate import cumulative_trapezoid, solve_ivp
from scipy.stats import t as student_t
from .config import ExperimentInput
from .rheology import FIT_DIAMETER_RANGE_UM, REFERENCE as RHEOLOGY_REFERENCE, relative_apparent_viscosity

# 1.0.2: canonical float defaults in the fingerprint payload (numerics unchanged from 1.0.1).
# 1.1.0: optional Fåhræus–Lindqvist apparent viscosity (hematocrit, use_fahraeus_lindqvist; off by default).
# 1.2.0: optional rectangular cross-section (cross_section, channel_width_um, channel_height_um).
#        With both options at their defaults every numerical output equals 1.0.2
#        (checked against benchmarks/v4_baseline.json by scripts/engine_regression.py).
MODEL_VERSION = "bench-1.2.0"
EVIDENCE_RUNS = Path(__file__).resolve().parents[3] / "REAL_WORLD_VALIDATION_EVIDENCE" / "runs" / "validation_common.py"
_rect = None
# Odd-term count of the duct series: 1000 terms keep the truncation error below 1e-12 (checked in the
# validation suite against 10,000 terms); the evidence default of 100 terms leaves about 1e-10.
RECT_SERIES_NMAX = 2001


def rect_resistance_si(w, h, mu, length, nmax=RECT_SERIES_NMAX):
    """Exact laminar resistance of one rectangular duct [Pa·s/m³].

    One implementation only: this delegates to rect_resistance_si in
    REAL_WORLD_VALIDATION_EVIDENCE/runs/validation_common.py (Fourier series, Bruus 2008), the
    function the S2 study and the V verification already use. Loaded on first use, because that
    module itself imports this engine."""
    global _rect
    if _rect is None:
        spec = importlib.util.spec_from_file_location("validation_common", EVIDENCE_RUNS)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _rect = module.rect_resistance_si
    return _rect(w, h, mu, length, nmax=nmax)
METHODS = ["stop_flow", "pressure_controlled", "equalized"]
LABELS = {"stop_flow": "Stop-flow selector", "pressure_controlled": "Pressure-controlled", "equalized": "Proposed equalization"}


def flow_ul_min(pressure, radius_m, viscosity_pa_s, length_m, channels):
    return np.asarray(pressure) * math.pi * radius_m**4 * channels / (8 * viscosity_pa_s * length_m) * 6e10


def viscosity_pa_s(c: ExperimentInput, medium_pa_s: float, radius_m: float) -> float:
    """Viscosity used in Poiseuille's law for a tube of this radius.

    Off: the configured (Newtonian) viscosity, returned unchanged. On: plasma viscosity × η_rel(D, H)
    from Pries et al. 1992 (in vitro), evaluated at this tube's own diameter."""
    if not c.use_fahraeus_lindqvist:
        return medium_pa_s
    return medium_pa_s * relative_apparent_viscosity(2e6 * radius_m, c.hematocrit)


def simulate(c: ExperimentInput):
    rng = np.random.default_rng(c.seed)
    r, length, plasma_mu = c.radius_um * 1e-6, c.length_mm * 1e-3, c.viscosity_mpas * 1e-3
    mu = viscosity_pa_s(c, plasma_mu, r)  # nominal channel; identical to the configured value when the option is off
    rect = c.cross_section == "rectangular"
    if rect:
        w, h = c.channel_width_um * 1e-6, c.channel_height_um * 1e-6
        r_one = rect_resistance_si(w, h, mu, length)  # one channel; scales as size**-4 at fixed aspect ratio

        def nominal_flow(pressure):
            return np.asarray(pressure) * c.channels / r_one * 6e10

        def chip_flow(pressure, size_factor, viscosity_, channels):
            return np.asarray(pressure) * channels / (r_one * viscosity_ / mu / size_factor**4) * 6e10
    else:
        def nominal_flow(pressure):
            return flow_ul_min(pressure, r, mu, length, c.channels)
    baseline = float(nominal_flow(c.pressure_pa))
    # Dense around valve events; exact event samples prevent peak underestimation.
    time = np.unique(np.r_[np.linspace(0, c.duration_s, 601), c.switch_s,
                          c.switch_s + c.stop_duration_s,
                          c.switch_s + np.linspace(0, min(10, c.duration_s-c.switch_s), 501)])
    x = time - c.switch_s
    switched = x >= 0
    traces, metrics = [], []
    for method in METHODS:
        tau = c.regulated_tau_s if method != "equalized" else c.equalized_tau_s
        wait = c.equalization_s if method == "equalized" else (c.regulated_wait_s if method == "pressure_controlled" else 0)
        residual = c.offset_pct / 100 * math.exp(-wait / tau)
        p = np.full_like(time, c.pressure_pa)
        if method == "stop_flow":
            stop = switched & (x < c.stop_duration_s)
            p[stop] = 0
            recovered = x >= c.stop_duration_s
            p[recovered] = c.pressure_pa * (1 + residual * np.exp(-(x[recovered]-c.stop_duration_s)/tau))
        else:
            p[switched] = c.pressure_pa * (1 + residual * np.exp(-x[switched]/tau))
        q = nominal_flow(p)
        # Viscosity changes as old perfusate washes out; concentration is solved
        # by first-order mixed-volume mass balance using positive through-flow.
        def washout(ti, state):
            # Integrating log concentration avoids stiffness at very high Q/V.
            # Evaluate valve events exactly, without interpolating across jumps.
            old = math.exp(min(float(state[0]), 0))
            elapsed = ti-c.switch_s
            if method == "stop_flow" and elapsed < c.stop_duration_s:
                local_pressure = 0
            else:
                elapsed -= c.stop_duration_s if method == "stop_flow" else 0
                local_pressure = c.pressure_pa*(1+residual*math.exp(-elapsed/tau))
            base_q = float(nominal_flow(local_pressure))
            mix_ratio = old + (1-old) * c.altered_viscosity_ratio
            return [-max(base_q, 0) / (60*c.dead_volume_ul*mix_ratio)]
        integration_start = c.switch_s + (c.stop_duration_s if method == "stop_flow" else 0)
        active = time >= integration_start
        sol = solve_ivp(washout, (integration_start, c.duration_s), [0.0],
                        t_eval=time[active], rtol=1e-7, atol=1e-10, max_step=0.1)
        if not sol.success:
            raise RuntimeError("Tracer solver did not converge: " + sol.message)
        carry = np.ones_like(time)
        carry[active] = np.exp(np.minimum(sol.y[0], 0))
        q = q / (carry + (1-carry) * c.altered_viscosity_ratio)
        deviation = float(np.max(np.abs(p[switched]/c.pressure_pa-1))*100)
        passed = np.flatnonzero(switched & (carry <= 0.05))
        flush = cumulative_trapezoid(np.where(switched, np.maximum(q,0),0)/60, time, initial=0)
        metrics.append({
            "method": method, "label": LABELS[method], "peak_deviation_pct": deviation,
            "pressure_target_met": deviation <= 5 + 1e-10,
            "carryover_pct": float(carry[-1]*100), "carryover_target_met": bool(carry[-1] <= 0.05),
            "washout_s": float(time[passed[0]]-c.switch_s) if len(passed) else None,
            "flush_volume_ul": float(flush[-1]),
            "interruption_s": c.stop_duration_s if method == "stop_flow" else 0,
            "reversal_detected": bool(np.any(q < 0)),
        })
        for ti, pi, qi, ci in zip(time, p, q, carry):
            traces.append({"method": method, "time_s": float(ti), "pressure_pa": float(pi),
                           "flow_ul_min": float(qi), "carryover_pct": float(ci*100)})

    # Independently sampled chip geometry in the full 2x2. No synthetic efficacy data.
    arms, chips = [], []
    sigma = math.sqrt(math.log1p((c.radius_cv_pct/100)**2))
    smallest_diameter_um = math.inf
    for fluid in [0, 1]:
        for vessel in [0, 1]:
            arm = f"F{fluid}V{vessel}"
            # The F1 multiplier scales the suspending medium; the red-cell factor is applied per tube below.
            medium = plasma_mu * (c.altered_viscosity_ratio if fluid else 1)
            viscosity = mu * (c.altered_viscosity_ratio if fluid else 1)
            radius_factor = 1-c.narrowing_pct/100 if vessel else 1
            open_channels = c.channels * (1-c.occlusion_pct/100 if vessel else 1)
            for replicate in range(c.replicates):
                chip_scale = math.exp(float(rng.normal(-sigma*sigma/2, sigma)))
                chip_r = r * chip_scale
                # Hypothetical geometric reversal, explicitly not a drug response law.
                rescue_radius = radius_factor + (1-radius_factor)*c.rescue_fraction
                rescue_channels = open_channels + (c.channels-open_channels)*c.rescue_fraction
                if c.use_fahraeus_lindqvist:
                    mu_vehicle = viscosity_pa_s(c, medium, chip_r*radius_factor)
                    mu_rescued = viscosity_pa_s(c, medium, chip_r*rescue_radius)
                    smallest_diameter_um = min(smallest_diameter_um, 2e6*chip_r*min(radius_factor, rescue_radius))
                else:
                    mu_vehicle = mu_rescued = viscosity
                if rect:  # chip variability and narrowing scale width and height together
                    vehicle = float(chip_flow(c.pressure_pa, chip_scale*radius_factor, mu_vehicle, open_channels))
                    rescued = float(chip_flow(c.pressure_pa, chip_scale*rescue_radius, mu_rescued, rescue_channels))
                else:
                    vehicle = float(flow_ul_min(c.pressure_pa, chip_r*radius_factor, mu_vehicle, length, open_channels))
                    rescued = float(flow_ul_min(c.pressure_pa, chip_r*rescue_radius, mu_rescued, length, rescue_channels))
                perm = c.permeability_um_s * (c.injury_permeability_ratio if vessel else 1)
                chips.append({"arm": arm, "fluid": fluid, "vessel": vessel, "replicate": replicate+1,
                              "radius_um": chip_r*1e6 if not rect else chip_scale*c.channel_width_um*c.channel_height_um/(c.channel_width_um+c.channel_height_um),
                              "flow_ul_min": vehicle, "rescue_flow_ul_min": rescued,
                              "permeability_um_s": perm})
            values = np.array([z["flow_ul_min"] for z in chips if z["arm"] == arm])
            rescue = np.array([z["rescue_flow_ul_min"] for z in chips if z["arm"] == arm])
            se = float(values.std(ddof=1)/math.sqrt(c.replicates))
            width = float(student_t.ppf(0.975, c.replicates-1)*se)
            arms.append({"arm": arm, "label": ("Altered" if fluid else "Reference")+" fluid / "+("Injured" if vessel else "Healthy")+" vessel",
                         "fluid": fluid, "vessel": vessel, "n": c.replicates,
                         "mean_flow_ul_min": float(values.mean()), "ci_low": float(values.mean()-width),
                         "ci_high": float(values.mean()+width), "rescue_flow_ul_min": float(rescue.mean()),
                         "normalized_flow_pct": float(values.mean()/baseline*100),
                         "permeability_um_s": c.permeability_um_s*(c.injury_permeability_ratio if vessel else 1)})
    means = {a["arm"]: a["mean_flow_ul_min"] for a in arms}
    contrasts = [
        {"name": "Perfusate main effect", "value": ((means["F1V0"]+means["F1V1"])-(means["F0V0"]+means["F0V1"]))/2},
        {"name": "Vessel main effect", "value": ((means["F0V1"]+means["F1V1"])-(means["F0V0"]+means["F1V0"]))/2},
        {"name": "Interaction (difference-in-differences)", "value": means["F1V1"]-means["F1V0"]-means["F0V1"]+means["F0V0"]},
    ]
    # Continuous donor supply, two well-mixed compartments, concentration normalized.
    tracer = []
    if rect:
        area = 2*(w+h)*length*c.channels  # all four walls
        lumen_volume = w*h*length*c.channels
    else:
        area = 2*math.pi*r*length*c.channels
        lumen_volume = math.pi*r*r*length*c.channels
    receiver_volume = c.receiver_volume_ul*1e-9
    t_eval = np.linspace(0,c.duration_s,121)
    for injured in [False, True]:
        permeability = c.permeability_um_s*1e-6*(c.injury_permeability_ratio if injured else 1)
        conductance = permeability*area
        q_si = baseline/6e10
        def transport(_, state):
            donor, receiver = state
            flux = conductance*(donor-receiver)
            return [(q_si*(1-donor)-flux)/lumen_volume, flux/receiver_volume]
        sol = solve_ivp(transport,(0,c.duration_s),[0,0],t_eval=t_eval,rtol=1e-7,atol=1e-10,method="LSODA")
        if not sol.success:
            raise RuntimeError("Barrier transport solver failed.")
        for ti, cd, ca in zip(sol.t,sol.y[0],sol.y[1]):
            tracer.append({"condition": "injured" if injured else "healthy", "time_s": float(ti),
                           "donor_fraction": float(cd), "receiver_fraction": float(ca)})
    if rect:
        d_h = 2*w*h/(w+h)
        reynolds = 1000 * (baseline/6e10/(w*h*c.channels)) * d_h/mu
        wall_shear = c.pressure_pa*d_h/(4*length)  # perimeter-averaged: ΔP·A/(P_wet·L)
        resistance = r_one/c.channels
    else:
        reynolds = 1000 * (baseline/6e10/(math.pi*r*r*c.channels)) * 2*r/mu
        wall_shear = c.pressure_pa*r/(2*length)
        resistance = 8*mu*length/(math.pi*r**4*c.channels)
    assumptions = [
        "Proposal §§5–9 specifies experimental design and provisional ≤5% pressure/carryover targets, but contains no calibrated equations or measured datasets.",
        "Hagen–Poiseuille flow: straight rigid circular, identical parallel channels; incompressible Newtonian fluid, no-slip laminar flow. Not an RBC/capillary or thrombotic model.",
        "Pressure transients are user-prescribed exponential RC relaxations, not a solved manifold geometry or measured controller performance. Equalization attenuates offset by exp(−wait/τ); a comparator may be equally good or better.",
        "Washout is a perfectly mixed dead-volume model: dC_old/dt = −Q_positive C_old/V_dead. Viscosity is linearly mixed. Backflow is flagged but reverse-flow composition is not resolved.",
        "2×2 arms are independent virtual chips with seeded lognormal radius variation only. Student-t intervals quantify assumed simulation variability, not biological evidence, statistical power or mixed-effects batch analysis.",
        "Injury is user-assumed radius narrowing, loss of open channels and a prescribed permeability multiplier. No injury induction, cell viability, BBB damage or clinical response is predicted.",
        "Rescue is an optional assumed reversal of geometry (0–1), not therapeutic efficacy. Permeability is held unchanged by rescue; barrier preservation cannot be inferred.",
        "Barrier traces solve two well-mixed compartments with continuous donor supply and prescribed permeability, common reference geometry/flow. They do not correct real assay data for pressure, filtration, binding or photobleaching.",
        "Pressure targets are checked on one deterministic nominal switch per topology, not the proposal's ≥95% of experimentally successful switches. Carryover is assessed at the configured run end; flush volume is reported.",
        "All defaults except proposal endpoint targets and illustrative six chips per arm are engineering assumptions requiring laboratory calibration. Not for diagnosis, patient connection or treatment.",
        f"Planned barrier criterion only: injury-matched reference permeability × (1 + {c.barrier_margin_pct:g}%) = {c.permeability_um_s*c.injury_permeability_ratio*(1+c.barrier_margin_pct/100):.6g} µm/s. This user-selected margin is reported for experimental planning, not evaluated as a biological rescue outcome.",
    ]
    warnings = []
    if any(m["reversal_detected"] for m in metrics):
        warnings.append("Backflow detected: washout estimates exclude reverse transport and are not valid for experimental interpretation.")
    if reynolds >= 1:
        warnings.append("Reynolds number ≥1. Check low-Re modeling assumptions and entrance effects.")
    if c.rescue_fraction > 0:
        warnings.append("Rescue benefit is imposed by your geometric reversal input; it is not an efficacy prediction. Barrier outcome is not established.")
    if c.radius_cv_pct == 0:
        warnings.append("Zero radius variability produces zero-width synthetic intervals, not certainty about experiments.")
    if not all(m["carryover_target_met"] for m in metrics):
        warnings.append("At least one topology has not reached 5% carryover by the configured run end.")
    if rect:
        assumptions[1] = (
            "Rectangular channels: exact steady laminar resistance of a straight rigid w × h duct (Fourier series, Bruus 2008), "
            "identical parallel channels; incompressible Newtonian fluid, no slip. Width and height scale together under chip "
            "variability and narrowing. Wall shear is the perimeter average ΔP·D_h/(4L); Reynolds number uses the hydraulic "
            "diameter. The tracer exchange area is all four walls. Not an RBC/capillary or thrombotic model.")
    # Every key is always present (None when not applicable), so the stored record, the API response
    # (contracts.Rheology / ChannelGeometry) and the JSON report are the same document.
    rheology = {"model": "newtonian_constant", "viscosity_used_mpas": c.viscosity_mpas, "reference": None,
                "plasma_viscosity_mpas": None, "hematocrit": None, "nominal_diameter_um": None,
                "relative_apparent_viscosity": None, "smallest_arm_diameter_um": None, "fit_diameter_range_um": None}
    if c.use_fahraeus_lindqvist:
        eta = mu / plasma_mu
        rheology = {"model": "pries_1992_in_vitro_apparent_viscosity", "reference": RHEOLOGY_REFERENCE,
                    "plasma_viscosity_mpas": c.viscosity_mpas, "hematocrit": c.hematocrit,
                    "nominal_diameter_um": 2*c.radius_um, "relative_apparent_viscosity": eta,
                    "viscosity_used_mpas": mu*1e3, "smallest_arm_diameter_um": smallest_diameter_um,
                    "fit_diameter_range_um": list(FIT_DIAMETER_RANGE_UM)}
        assumptions.append(
            "Fåhræus–Lindqvist option: viscosity is plasma viscosity × the relative apparent viscosity of a red-cell suspension "
            "in a tube of each channel's own diameter at the given discharge haematocrit (Pries et al. 1992, in-vitro glass-tube fit). "
            "Steady flow, uniform haematocrit; no phase separation at bifurcations, no endothelial surface layer, no plasma skimming.")
        if smallest_diameter_um < FIT_DIAMETER_RANGE_UM[0] or 2*c.radius_um > FIT_DIAMETER_RANGE_UM[1]:
            warnings.append("Fåhræus–Lindqvist correction evaluated outside the 3.3–1978 µm diameter range of its fit; apparent viscosity there is an extrapolation.")
    payload = c.model_dump()
    fingerprint = hashlib.sha256((MODEL_VERSION+json.dumps(payload,sort_keys=True,separators=(",",":"))).encode()).hexdigest()
    return {"config": payload, "model_version": MODEL_VERSION, "fingerprint": fingerprint,
            "baseline_flow_ul_min": baseline, "reynolds_number": float(reynolds),
            "viscosity_used_mpas": rheology["viscosity_used_mpas"], "rheology": rheology,
            "geometry": ({"cross_section": "rectangular", "radius_um": None, "width_um": c.channel_width_um,
                          "height_um": c.channel_height_um, "hydraulic_diameter_um": d_h*1e6, "aspect_ratio": max(w, h)/min(w, h)} if rect else
                         {"cross_section": "circular", "radius_um": c.radius_um, "width_um": None, "height_um": None,
                          "hydraulic_diameter_um": 2*c.radius_um, "aspect_ratio": None}),
            "wall_shear_pa": wall_shear,
            "resistance_pa_s_m3": resistance,
            "metrics": metrics, "traces": traces, "arms": arms, "replicates": chips,
            "contrasts": contrasts, "tracer": tracer, "assumptions": assumptions, "warnings": warnings,
            "software": {"numpy": np.__version__, "scipy": scipy.__version__, "pandas": pd.__version__}}
