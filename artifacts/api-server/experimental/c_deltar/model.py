"""Experimental lumped-hydraulic switching model: B (fair) vs original C vs C-DeltaR.

SEPARATE FROM THE PUBLISHED ENGINE. Nothing here imports or modifies simulation/engine.py; the original
A/B/C equations and baseline results stay exactly as they are. This module exists to test, not to assume,
whether matching the bypass hydraulic resistance (C-DeltaR) reduces switching disturbances.

Circuit (gauge pressures, Pa; flows, m^3/s; chip outlet and bypass waste at 0 Pa):

    P_O,src --R_L--(p_O, C_L)--[valve O]--+
                                          (p_in, C_in)--R_chip(t)--> outlet
    P_N,src --R_L--(p_N, C_L)--[valve N]--+
                       |
                       +--[bypass valve]--R_b--> waste        (only C and C-DeltaR)

Node equations (mass conservation, rigid fluid, lumped compliance):
    C_L  dp_O/dt  = G_LO (P_O,src - p_O) - G_vO (p_O - p_in)
    C_L  dp_N/dt  = G_LN (P_N,src - p_N) - G_vN (p_N - p_in) - G_b p_N
    C_in dp_in/dt = G_vO (p_O - p_in) + G_vN (p_N - p_in) - G_chip(t) p_in
Valves change conductance smoothly over t_valve (cosine ramp); a closed valve keeps a leak conductance.
Old-fluid fraction: mixed tanks for the valve-to-chip dead volume and the chip lumen; chip resistance follows
the local viscosity. Inertance is neglected (Re << 1 at these scales) - an assumption, listed in the report.

Topologies (all non-A designs get the SAME post-switch PI controller on the chip-inlet pressure):
    A     stop-flow selector: break-before-make, no equalization, open-loop sources (as in the proposal).
    B     pressure-controlled: N line pre-pressurized while stagnant until |p_N - p_in| <= eps_p, then PI.
    B_FF  B plus ideal feed-forward of the line pressure drop (a strong, well-tuned comparator).
    C     original equalization manifold: N fluid pre-flows to waste through a FIXED bypass (R_b = k_b R_chip,nominal)
          until |p_N - p_in| <= eps_p; bypass closes as the valve switches; then PI.
    C_DR  C-DeltaR: identical to C except R_b is trimmed in situ to the measured downstream resistance
          (R_valve + R_chip, with the new fluid in the bypass) within tolerance eps_r.
    IDEAL reference: chip-inlet pressure held exactly at target, instantaneous switch (defines "no artefact").
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np
from scipy.integrate import solve_ivp

MODEL_VERSION = "cdeltar-0.1.0"
TOPOLOGIES = ["A", "B", "B_FF", "C", "C_DR"]
LABELS = {"A": "A · stop-flow", "B": "B · pressure-controlled (fair)", "B_FF": "B+FF · ideal feed-forward",
          "C": "C · original equalization (fixed bypass)", "C_DR": "C-DeltaR · resistance-matched bypass",
          "IDEAL": "ideal switch"}


@dataclass(frozen=True)
class Params:
    # Operating point and fluid (same reference values as the published engine defaults).
    p_target: float = 1000.0          # Pa, chip-inlet set point
    mu_old: float = 1.2e-3            # Pa s
    visc_ratio: float = 1.0           # new/old viscosity (published engine uses 1.8 for the altered fluid)
    # Chip geometry (engine defaults) -> R_chip = 8 mu L / (pi r^4 n)
    r_chip_m: float = 25e-6
    l_chip_m: float = 0.01
    channels: int = 16
    chip_r_scale: float = 1.0         # actual/nominal chip resistance (injury, chip-to-chip variability)
    # Fluidic network - ASSUMPTIONS (measurable on a bench), expressed relative to nominal R_chip.
    r_line_rel: float = 0.5
    r_valve_open_rel: float = 0.02
    r_valve_closed_rel: float = 1e4
    c_in: float = 1e-13               # m^3/Pa, chip + inlet tubing compliance
    c_line: float = 5e-14             # m^3/Pa, each supply line
    v_dead_m3: float = 0.1e-9         # valve-to-chip dead volume (engine default 0.1 uL)
    # Valve and procedure
    t_valve: float = 0.05             # s, valve transition time
    t_stop: float = 1.5               # s, A only (engine default)
    offset: float = 0.25              # A only: source mismatch without equalization (engine default 25 %)
    eps_p: float = 0.005              # relative pressure-equalization residual (sensor accuracy)
    eps_r: float = 0.05               # C-DeltaR resistance-trim tolerance (relative)
    k_bypass: float = 0.25            # original C: R_b / nominal R_chip (proposal gives no value: assumption)
    t_pre: float = 5.0                # s, equal pre-switch preparation budget for every design
    # Equalization reference: "valve" = |p_N - p_in| across the switching valve (proposal wording for C);
    # "upstream" = p_N matched to p_O, the active line's node upstream of its valve (C-DeltaR's rule).
    eq_ref_b: str = "valve"
    eq_ref_c: str = "valve"
    eq_ref_cdr: str = "upstream"
    # Post-switch controller (identical for B, B_FF, C, C_DR)
    controller: bool = True
    kp: float = 1.0
    ki: float = 5.0                   # 1/s
    tau_act: float = 0.02             # s, pressure-actuator lag
    # Timing / numerics
    t_switch: float = 1.0
    t_end: float = 60.0
    rtol: float = 1e-8

    @property
    def r_chip_nominal(self) -> float:
        return 8 * self.mu_old * self.l_chip_m / (math.pi * self.r_chip_m ** 4 * self.channels)

    @property
    def v_chip_m3(self) -> float:
        return math.pi * self.r_chip_m ** 2 * self.l_chip_m * self.channels


def ramp(t: float, t0: float, dur: float) -> float:
    if t <= t0:
        return 0.0
    if t >= t0 + dur:
        return 1.0
    return 0.5 - 0.5 * math.cos(math.pi * (t - t0) / dur)


@dataclass
class Circuit:
    """Resolved resistances / conductances and pre-switch operating point for one topology."""
    topology: str
    p: Params
    R_chip0: float = 0.0
    R_LO: float = 0.0
    R_LN: float = 0.0
    R_vo_old: float = 0.0
    R_vo_new: float = 0.0
    R_vc: float = 0.0
    R_b: float = math.inf
    P_O_src: float = 0.0
    P_N_eq: float = 0.0
    P_N_ss: float = 0.0
    y0: list = field(default_factory=list)
    q_target: float = 0.0
    q_bypass_pre: float = 0.0


def build(topology: str, p: Params, eps_p_sign: float = 1.0) -> Circuit:
    c = Circuit(topology, p)
    Rn = p.r_chip_nominal
    c.R_chip0 = Rn * p.chip_r_scale                      # chip filled with old fluid
    c.R_LO = p.r_line_rel * Rn
    c.R_LN = p.r_line_rel * Rn * p.visc_ratio            # N line carries the new fluid
    c.R_vo_old = p.r_valve_open_rel * Rn
    c.R_vo_new = p.r_valve_open_rel * Rn * p.visc_ratio
    c.R_vc = p.r_valve_closed_rel * Rn
    if topology == "C":
        c.R_b = p.k_bypass * Rn * p.visc_ratio           # fixed hardware, new fluid in it
    elif topology == "C_DR":
        c.R_b = (c.R_vo_new + c.R_chip0) * (1 + p.eps_r)  # trimmed to the measured downstream resistance
    c.q_target = p.p_target / c.R_chip0

    # Pre-switch steady state: O feeds the chip, N is closed (stagnant, or flowing through the bypass).
    G = lambda r: 0.0 if math.isinf(r) else 1.0 / r
    gLO, gLN, gvO, gvN, gb = G(c.R_LO), G(c.R_LN), G(c.R_vo_old), G(c.R_vc), G(c.R_b)
    gch = G(c.R_chip0)
    A = np.array([[gLO + gvO, 0, -gvO], [0, gLN + gvN + gb, -gvN], [-gvO, -gvN, gvO + gvN + gch]])

    def nodes(PO, PN):
        return np.linalg.solve(A, np.array([gLO * PO, gLN * PN, 0.0]))

    e1, e2 = nodes(1.0, 0.0), nodes(0.0, 1.0)            # superposition (linear network)
    if topology == "A":
        # p_in = P*, P_N = P_O (1 + offset)
        M = np.array([[e1[2], e2[2]], [-(1 + p.offset), 1.0]])
        rhs = np.array([p.p_target, 0.0])
    else:
        # p_in = P*, p_N = p_ref (1 + eps), p_ref = p_in (across the valve) or p_O (upstream), within sensor accuracy
        k = 1 + eps_p_sign * p.eps_p
        ref = {"B": p.eq_ref_b, "B_FF": p.eq_ref_b, "C": p.eq_ref_c, "C_DR": p.eq_ref_cdr}[topology]
        j = 2 if ref == "valve" else 0
        M = np.array([[e1[2], e2[2]], [e1[1] - k * e1[j], e2[1] - k * e2[j]]])
        rhs = np.array([p.p_target, 0.0])
    c.P_O_src, c.P_N_eq = np.linalg.solve(M, rhs)
    pO, pN, pin = nodes(c.P_O_src, c.P_N_eq)
    c.q_bypass_pre = pN * gb
    # Source pressure the N line needs once it alone feeds the chip (used by the ideal feed-forward of B_FF).
    c.P_N_ss = p.p_target * (c.R_LN + c.R_vo_new + c.R_chip0) / c.R_chip0
    # state: pO pN pin s_dead s_chip I P_act | V_srcO V_srcN V_chip_out V_bypass V_backN V_backO
    c.y0 = [pO, pN, pin, 1.0, 1.0, 0.0, c.P_N_eq, 0, 0, 0, 0, 0, 0]
    return c


def _rhs(t, y, c: Circuit):
    p = c.p
    pO, pN, pin, sd, sc, I, Pact = y[:7]
    ts, tv = p.t_switch, p.t_valve
    gopen_old, gopen_new, gclosed = 1 / c.R_vo_old, 1 / c.R_vo_new, 1 / c.R_vc
    fO = ramp(t, ts, tv)
    fN = ramp(t, ts + (p.t_stop if c.topology == "A" else 0.0), tv)
    gvO = gclosed + (gopen_old - gclosed) * (1 - fO)
    gvN = gclosed + (gopen_new - gclosed) * fN
    if math.isinf(c.R_b):
        gb = 0.0
    else:
        gb = gclosed + (1 / c.R_b - gclosed) * (1 - fO)  # bypass closes together with the switch
    mu_rel = sc + (1 - sc) * p.visc_ratio
    gch = 1 / (c.R_chip0 * mu_rel)

    # N source: constant (A, or before the switch), else PI on the chip-inlet pressure + actuator lag.
    active = c.topology != "A" and p.controller and t >= ts
    e = p.p_target - pin
    base = c.P_N_ss if (c.topology == "B_FF" and t >= ts) else c.P_N_eq
    u = base + (p.kp * e + p.ki * I if active else 0.0)
    PNsrc = Pact if c.topology != "A" else c.P_N_eq

    qLO = (c.P_O_src - pO) / c.R_LO
    qLN = (PNsrc - pN) / c.R_LN
    qvO = gvO * (pO - pin)
    qvN = gvN * (pN - pin)
    qb = gb * pN
    qch = gch * pin

    dpO = (qLO - qvO) / p.c_line
    dpN = (qLN - qvN - qb) / p.c_line
    dpin = (qvO + qvN - qch) / p.c_in
    fwdO, fwdN, back = max(qvO, 0.0), max(qvN, 0.0), max(-qch, 0.0)
    dsd = (fwdO * (1 - sd) + fwdN * (0 - sd) + back * (sc - sd)) / p.v_dead_m3
    dsc = (max(qch, 0.0) * (sd - sc) + back * (1 - sc)) / p.v_chip_m3
    dI = e if active else 0.0
    dPact = (u - Pact) / p.tau_act if c.topology != "A" else 0.0
    return [dpO, dpN, dpin, dsd, dsc, dI, dPact, qLO, qLN, qch, qb, max(-qvN, 0.0) * sd, max(-qvO, 0.0)]


def _events(p: Params, topology: str) -> list[float]:
    ev = [p.t_switch]
    if topology == "A":
        ev.append(p.t_switch + p.t_stop)
    return ev


def _segments(p: Params, topology: str) -> list[tuple[float, float, float]]:
    """Integration segments: very fine steps only around valve movements, moderate during the transient."""
    fine_end = min(p.t_end, max(_events(p, topology)) + p.t_valve + 3.0)
    cuts = {0.0, p.t_end, fine_end}
    for e in _events(p, topology):
        cuts |= {min(e, p.t_end), min(e + p.t_valve + 0.05, p.t_end)}
    cuts = sorted(cuts)
    segs = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b - a <= 0:
            continue
        near_valve = any(e <= a < e + p.t_valve + 0.05 for e in _events(p, topology))
        if a < p.t_switch:
            h = 0.05
        elif near_valve:
            h = min(p.t_valve / 10, 0.005)
        elif a < fine_end:
            h = 0.005
        else:
            h = 0.25
        segs.append((a, b, h))
    return segs


def _grid(p: Params, topology: str = "C") -> np.ndarray:
    pts = [np.linspace(0, p.t_switch, 21)]
    for e in _events(p, topology):
        pts.append(np.linspace(e, min(e + p.t_valve, p.t_end), 101))
    fine_end = min(p.t_end, max(_events(p, topology)) + p.t_valve + 3.0)
    pts += [np.linspace(p.t_switch, fine_end, 3001), np.linspace(fine_end, p.t_end, 571)]
    g = np.unique(np.concatenate(pts))
    return g[(g >= 0) & (g <= p.t_end)]


def simulate(topology: str, p: Params, eps_p_sign: float = 1.0) -> dict:
    """Simulate one switch. Returns time series and metrics (SI internally, reported in practical units)."""
    if topology == "IDEAL":
        return _ideal(p)
    c = build(topology, p, eps_p_sign)
    t_eval = _grid(p, topology)
    segments = _segments(p, topology)
    y = np.array(c.y0, dtype=float)
    T, Y = [], []
    atol = np.array([1e-6, 1e-6, 1e-6, 1e-9, 1e-9, 1e-9, 1e-6] + [1e-18] * 6)
    for a, b, hmax in segments:
        # Always end each segment exactly at b so the next segment starts from the true state at b.
        te = np.unique(np.r_[t_eval[(t_eval >= a) & (t_eval <= b)], b])
        sol = solve_ivp(_rhs, (a, b), y, method="BDF", t_eval=te, max_step=hmax, rtol=p.rtol, atol=atol, args=(c,))
        if not sol.success:
            raise RuntimeError(f"{topology}: solver failed: {sol.message}")
        T.append(sol.t); Y.append(sol.y); y = sol.y[:, -1]
    t = np.concatenate(T); Y = np.concatenate(Y, axis=1)
    keep = np.r_[True, np.diff(t) > 0]; t = t[keep]; Y = Y[:, keep]
    pin, sc = Y[2], Y[4]
    q = pin / (c.R_chip0 * (sc + (1 - sc) * p.visc_ratio))
    ideal = _ideal(p, t)
    return _metrics(topology, p, c, t, Y, q, ideal)


def _ideal(p: Params, t: np.ndarray | None = None) -> dict:
    """Chip-inlet pressure held at target, instantaneous switch: the no-artefact reference."""
    if t is None:
        t = _grid(p, "C")
    R0 = p.r_chip_nominal * p.chip_r_scale

    def f(tt, y):
        sd, sc = y
        mu = sc + (1 - sc) * p.visc_ratio
        qq = p.p_target / (R0 * mu)
        sin = 1.0 if tt < p.t_switch else 0.0
        return [qq * (sin - sd) / p.v_dead_m3, qq * (sd - sc) / p.v_chip_m3]

    sol = solve_ivp(f, (t[0], t[-1]), [1.0, 1.0], t_eval=t, method="LSODA", rtol=1e-9, atol=1e-12, max_step=0.01,
                    first_step=1e-4)
    sc = sol.y[1]
    q = p.p_target / (R0 * (sc + (1 - sc) * p.visc_ratio))
    return {"t": t, "q": q, "s_dead": sol.y[0], "s_chip": sc}


def _first_below(t, x, thr, t0):
    idx = np.flatnonzero((t >= t0) & (x <= thr))
    return float(t[idx[0]] - t0) if len(idx) else None


def _metrics(topology, p, c, t, Y, q, ideal) -> dict:
    ts = p.t_switch
    post = t >= ts
    pin = Y[2]
    qt = c.q_target
    dev_p = np.abs(pin / p.p_target - 1)
    dev_q = np.abs(q - ideal["q"]) / qt
    noflow = q < 0.01 * qt
    dt = np.diff(t, prepend=t[0])
    outside = post & (dev_p > 0.01)
    settle = float(t[np.flatnonzero(outside)[-1]] - ts) if outside.any() else 0.0
    # Mass balance check over the run: source inflow - chip outflow - bypass outflow = change in stored volume
    stored = p.c_line * (Y[0] + Y[1]) + p.c_in * Y[2]
    vin = Y[7] + Y[8]; vout = Y[9] + Y[10]
    resid = (vin - vout) - (stored - stored[0])
    scale = max(float(vin[-1]), 1e-30)
    to_ul = 1e9
    i5 = int(np.searchsorted(t, ts + 5.0))
    return {
        "topology": topology, "label": LABELS[topology], "model_version": MODEL_VERSION,
        "peak_pressure_dev_pct": float(dev_p[post].max() * 100),
        "peak_flow_dev_pct": float(dev_q[post].max() * 100),
        "no_flow_s": float((dt * noflow)[post].sum()),
        "min_flow_ul_min": float(q[post].min() * 6e10),
        "backflow": bool((q[post] < 0).any()),
        "back_into_new_line_nl": float(Y[11][-1] * 1e12),   # old fluid pushed into the new-fluid line (nL)
        "back_into_old_line_nl": float(Y[12][-1] * 1e12),
        "carryover_at_5s_pct": float(Y[3][i5] * 100),
        "chip_washout_5pct_s": _first_below(t, Y[4], 0.05, ts),
        "ideal_chip_washout_5pct_s": _first_below(t, ideal["s_chip"], 0.05, ts),
        "settle_1pct_s": settle,
        "pre_flush_ul": float(c.q_bypass_pre * p.t_pre * to_ul),
        "total_switch_time_s": float(p.t_pre + p.t_valve + (p.t_stop if topology == "A" else 0) + settle),
        "bypass_to_chip_flow_ratio": float(c.q_bypass_pre / qt),
        "mass_balance_rel_residual": float(np.max(np.abs(resid)) / scale),
        "pressure_goal_5pct_met": bool(dev_p[post].max() <= 0.05),
        "series": {"t": t, "p_in": pin, "q_ul_min": q * 6e10, "q_ideal_ul_min": ideal["q"] * 6e10,
                   "s_dead": Y[3], "s_chip": Y[4]},
    }


def window_mean_flow(res: dict, t0: float, t1: float) -> float:
    s = res["series"]; t = s["t"]; m = (t >= t0) & (t <= t1)
    return float(np.trapezoid(s["q_ul_min"][m], t[m]) / (t[m][-1] - t[m][0]))


def with_(p: Params, **kw) -> Params:
    return replace(p, **kw)
