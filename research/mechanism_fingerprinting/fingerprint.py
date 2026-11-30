"""Mechanism fingerprinting — identifiability study (synthetic, cell-free hydraulics; no ML, no biology).

Question: mechanisms that give the SAME total flow — can they be told apart, and by which measurements?
Decision rules are pre-registered in CRITERIA.md (committed before this file was run).

Chip: N parallel channels (radius r, length L) with an optional short stenosis segment (length ls, radius rs).
Fluids: reference (Newtonian, mu_ref, known) and test fluid (Newtonian K or power-law K, n).
Per-channel flow, Newtonian series segments:  q = dP / (8K(L-ls)/(pi r^4) + 8K ls/(pi rs^4))
Power-law tube (no stenosis):                 q = pi n r^3/(3n+1) * (r dP / (2 K L))^(1/n)
Active lumen volume (central volume principle): V = sum_open pi (r^2 (L-ls) + rs^2 ls);  MTT = V / Q_ref
Reversible plugs clear once dP >= P_CLEAR (hysteresis); fixed plugs never clear.

Run:  python research/mechanism_fingerprinting/fingerprint.py
"""
from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent / "results"
SEED = 20261127
N, R0, L, LS, MU = 20, 25e-6, 0.01, 0.5e-3, 1.2e-3
PRESS = [250.0, 500.0, 1000.0, 2000.0]
P_REF, P_CLEAR = 1000.0, 2000.0
RHO = 0.6                                   # matched total flow (fraction of healthy) for every impaired mechanism
NOISE = {"flow": 0.02, "mtt": 0.05, "diam_m": 1e-6, "chan_flow": 0.05, "radius_cv": 0.03}


@dataclass
class Chip:
    r: np.ndarray
    rs: np.ndarray
    closed: np.ndarray
    rev: np.ndarray
    K: float = MU
    n: float = 1.0
    label: str = ""


def q_channels(c: Chip, P: float, fluid: str, cleared: bool) -> np.ndarray:
    K, n = (MU, 1.0) if fluid == "ref" else (c.K, c.n)
    blocked = c.closed | (c.rev & (not cleared))
    if n == 1.0:
        R = 8 * K * (L - LS) / (math.pi * c.r ** 4) + 8 * K * LS / (math.pi * c.rs ** 4)
        q = P / R
    else:  # power-law; classes using it have no stenosis (rs == r)
        q = math.pi * n * c.r ** 3 / (3 * n + 1) * (c.r * P / (2 * K * L)) ** (1 / n)
    return np.where(blocked, 0.0, q)


def active_volume(c: Chip, cleared: bool) -> float:
    blocked = c.closed | (c.rev & (not cleared))
    v = math.pi * (c.r ** 2 * (L - LS) + c.rs ** 2 * LS)
    return float(np.sum(np.where(blocked, 0.0, v)))


Q0 = float(np.sum(q_channels(Chip(np.full(N, R0), np.full(N, R0), np.zeros(N, bool), np.zeros(N, bool)), P_REF, "test", False)))


# ------------------------------------------------------------------ mechanism classes (parameterised by rho = Q/Q0 at P_REF)
def base(cv_draw=None):
    r = np.full(N, R0) if cv_draw is None else R0 * cv_draw
    return Chip(r.copy(), r.copy(), np.zeros(N, bool), np.zeros(N, bool))


def make(label: str, rho: float, extra: float = 0.0, cv=None) -> Chip:
    c = base(cv); c.label = label
    if label == "M0_healthy":
        pass
    elif label == "M1_viscosity":                    # blood-phase, Newtonian viscosity rise
        c.K = MU / rho
    elif label == "M2_shear_thinning":               # blood-phase, aggregation-like power-law fluid (n = 0.7)
        c.n = 0.7
        qn = lambda K: float(np.sum(q_channels(c if False else Chip(c.r, c.rs, c.closed, c.rev, K, 0.7), P_REF, "test", False)))
        lo, hi = 1e-6, 10.0
        for _ in range(80):                          # bisection on log K for Q = rho Q_nominal-geometry
            mid = math.sqrt(lo * hi)
            if qn(mid) > rho * Q0:
                lo = mid
            else:
                hi = mid
        c.K = math.sqrt(lo * hi)
    elif label in ("M3_uniform_narrowing", "M3b_swelling_same_geometry"):   # identical hydraulics, different biology
        c.r *= rho ** 0.25; c.rs = c.r.copy()
    elif label in ("M4_fixed_plugs", "M5_reversible_plugs"):
        k = int(round((1 - rho) * N))
        idx = np.arange(N) < k
        if label == "M4_fixed_plugs":
            c.closed = idx
        else:
            c.rev = idx
    elif label == "M6_heterogeneous_narrowing":      # half the channels narrowed
        a = max(2 * rho - 1, 1e-6) ** 0.25
        c.r[: N // 2] *= a; c.rs = c.r.copy()
    elif label == "M7_focal_stenosis":               # short stenosis in every channel
        R0c = 8 * MU * L / (math.pi * R0 ** 4)
        Rs = R0c / rho - 8 * MU * (L - LS) / (math.pi * R0 ** 4)
        rs = (8 * MU * LS / (math.pi * Rs)) ** 0.25
        c.rs = c.r * (rs / R0)
    elif label == "M8_mixed_fluid_vessel":           # extra = share of the log flow reduction due to the fluid
        phi = extra
        c.K = MU / rho ** phi
        c.r *= rho ** ((1 - phi) / 4); c.rs = c.r.copy()
    elif label == "M9_plugs_plus_narrowing":         # extra = number of plugged channels; bulk-matched to M6
        k = int(extra)
        c.closed = np.arange(N) < k
        b4 = rho * N / (N - k)
        c.r *= b4 ** 0.25; c.rs = c.r.copy()
    else:
        raise ValueError(label)
    return c


CLASSES = ["M0_healthy", "M1_viscosity", "M2_shear_thinning", "M3_uniform_narrowing", "M3b_swelling_same_geometry",
           "M4_fixed_plugs", "M5_reversible_plugs", "M6_heterogeneous_narrowing", "M7_focal_stenosis",
           "M8_mixed_fluid_vessel", "M9_plugs_plus_narrowing"]
TRUE_EXTRA = {"M8_mixed_fluid_vessel": 0.5, "M9_plugs_plus_narrowing": 3}


# ------------------------------------------------------------------ measurements
def measure(c: Chip, rng=None) -> dict:
    """All raw observables, in the experimental order (low pressures, high-pressure challenge, return)."""
    g = (lambda x, s: x * math.exp(rng.normal(0, s))) if rng is not None else (lambda x, s: x)
    out = {}
    for P in PRESS:
        cleared = P >= P_CLEAR
        out[f"Qt_{int(P)}"] = g(float(np.sum(q_channels(c, P, "test", cleared))) / Q0, NOISE["flow"])
        out[f"Qr_{int(P)}"] = g(float(np.sum(q_channels(c, P, "ref", False))) / Q0, NOISE["flow"])
    qr = float(np.sum(q_channels(c, P_REF, "ref", False)))
    out["MTT"] = g(active_volume(c, False) / qr / (N * math.pi * R0 ** 2 * L / Q0), NOISE["mtt"]) if qr > 0 else 1e3
    out["Qt_return"] = g(float(np.sum(q_channels(c, P_REF, "test", True))) / Q0, NOISE["flow"])
    # Imaging snapshot (before the challenge): per-channel diameter (main + narrowest point) and flow.
    for tag, cleared in (("img", False), ("img_after", True)):
        q = q_channels(c, P_REF, "test", cleared)
        if rng is not None:
            q = q * np.exp(rng.normal(0, NOISE["chan_flow"], N))
        flowing = q > 0.1 * (Q0 / N)
        d = 2 * c.r + (rng.normal(0, NOISE["diam_m"], N) if rng is not None else 0)
        dmin = 2 * np.minimum(c.r, c.rs) + (rng.normal(0, NOISE["diam_m"], N) if rng is not None else 0)
        out[f"{tag}_frac_noflow"] = 1 - flowing.mean()
        if flowing.any():
            out[f"{tag}_d_mean"] = float(d[flowing].mean() / (2 * R0))
            out[f"{tag}_d_sd"] = float(d[flowing].std() / (2 * R0))
            out[f"{tag}_focal"] = float((d[flowing] - dmin[flowing]).mean() / (2 * R0))
        else:
            out[f"{tag}_d_mean"] = out[f"{tag}_d_sd"] = out[f"{tag}_focal"] = 0.0
    return out


SETS = {
    "S1_bulk": ["Qt_1000"],
    "S2_crossover_2x2": ["Qt_1000", "Qr_1000"],
    "S3_pressure_flow": [f"Qt_{int(P)}" for P in PRESS] + [f"Qr_{int(P)}" for P in PRESS],
    "S4_crossover_plus_MTT": ["Qt_1000", "Qr_1000", "MTT"],
    "S5_imaging_plus_crossover": ["Qt_1000", "Qr_1000", "img_frac_noflow", "img_d_mean", "img_d_sd", "img_focal"],
    "S6_PROPOSED_fingerprint": [f"Qt_{int(P)}" for P in PRESS] + [f"Qr_{int(P)}" for P in PRESS] + ["MTT", "Qt_return"],
    "S7_imaging_plus_challenge": ["Qt_1000", "Qr_1000", "img_frac_noflow", "img_d_mean", "img_d_sd", "img_focal",
                                  "img_after_frac_noflow", "Qt_return"],
}
LOGF = lambda k: k.startswith("Qt") or k.startswith("Qr") or k == "MTT"


def vec(m: dict, keys) -> np.ndarray:
    return np.array([math.log(max(m[k], 1e-9)) if LOGF(k) else m[k] for k in keys])


# ------------------------------------------------------------------ class manifolds (grids) and the classifier
RHO_MAX = 0.98   # mildest severity on the class grids (post-hoc sensitivity: 0.90)


def grids(rng, draws=25, noise_free=False):
    """Expected features on a severity grid for every class (averaged over noise + chip variability)."""
    G = {}
    rhos = np.linspace(0.30, RHO_MAX, int(round((RHO_MAX - 0.30) / 0.01)) + 1)
    for cl in CLASSES:
        pts = []
        if cl == "M0_healthy":
            params = [(1.0, 0.0)]
        elif cl in ("M4_fixed_plugs", "M5_reversible_plugs"):
            params = [((N - k) / N, 0.0) for k in range(1, 15)]
        elif cl == "M6_heterogeneous_narrowing":
            params = [(r, 0.0) for r in rhos if r > 0.52]
        elif cl == "M8_mixed_fluid_vessel":
            params = [(r, phi) for r in rhos[::3] for phi in np.linspace(0.1, 0.9, 9)]
        elif cl == "M9_plugs_plus_narrowing":
            params = [(r, k) for r in rhos[::3] for k in range(1, 9) if r * N / (N - k) <= 1.0]
        else:
            params = [(r, 0.0) for r in rhos]
        for rho, ex in params:
            if noise_free:
                ms = [measure(make(cl, rho, ex))]
            else:
                ms = [measure(make(cl, rho, ex, np.exp(rng.normal(-NOISE["radius_cv"] ** 2 / 2, NOISE["radius_cv"], N))), rng)
                      for _ in range(draws)]
            pts.append({k: float(np.mean([m[k] if not LOGF(k) else math.log(max(m[k], 1e-9)) for m in ms])) for k in ms[0]})
        G[cl] = pts
    return G


def grid_matrix(G, cl, keys):
    return np.array([[p[k] for k in keys] for p in G[cl]])


NPAR = {c: (0 if c == "M0_healthy" else 2 if c in ("M8_mixed_fluid_vessel", "M9_plugs_plus_narrowing") else 1) for c in CLASSES}


def classify(x, G, keys, sig, allowed, rng):
    best, score = None, math.inf
    ties = []
    for cl in allowed:
        M = grid_matrix(G, cl, keys)
        chi = np.min(np.sum(((M - x) / sig) ** 2, axis=1)) + NPAR[cl] * math.log(len(keys) + 1)
        if chi < score - 1e-9:
            best, score, ties = cl, chi, [cl]
        elif abs(chi - score) <= 1e-9:
            ties.append(cl)
    return ties[rng.integers(len(ties))] if len(ties) > 1 else best


def instance(cl, rng):
    rho = 1.0 if cl == "M0_healthy" else RHO
    cv = np.exp(rng.normal(-NOISE["radius_cv"] ** 2 / 2, NOISE["radius_cv"], N))
    return measure(make(cl, rho, TRUE_EXTRA.get(cl, 0.0), cv), rng)


def run(noise_scale=1.0, diam_um=1.0, n_inst=200, tag="nominal"):
    rng = np.random.default_rng(SEED)
    saved = dict(NOISE)
    for k in ("flow", "mtt", "chan_flow"):
        NOISE[k] = saved[k] * noise_scale
    NOISE["diam_m"] = diam_um * 1e-6
    G = grids(rng)
    data = {cl: [instance(cl, rng) for _ in range(n_inst)] for cl in CLASSES}
    allkeys = sorted({k for ks in SETS.values() for k in ks})
    # Effective sigma per feature: spread of replicate measurements around their class mean (pooled).
    sig_all = {}
    for k in allkeys:
        res = []
        for cl in CLASSES:
            v = np.array([math.log(max(m[k], 1e-9)) if LOGF(k) else m[k] for m in data[cl]])
            res.append(v - v.mean())
        sig_all[k] = max(float(np.std(np.concatenate(res))), 1e-4)
    results, conf, pair = [], {}, []
    for sname, keys in SETS.items():
        sig = np.array([sig_all[k] for k in keys])
        C = {a: {b: 0 for b in CLASSES} for a in CLASSES}
        for cl in CLASSES:
            for m in data[cl]:
                C[cl][classify(vec(m, keys), G, keys, sig, CLASSES, rng)] += 1
        recall = {cl: C[cl][cl] / n_inst for cl in CLASSES}
        # balanced accuracy over hydraulically distinct classes (M3 and M3b share one physics, merged)
        merged = {cl: recall[cl] for cl in CLASSES if cl not in ("M3_uniform_narrowing", "M3b_swelling_same_geometry")}
        merged["M3_or_M3b"] = (C["M3_uniform_narrowing"]["M3_uniform_narrowing"] + C["M3_uniform_narrowing"]["M3b_swelling_same_geometry"]
                               + C["M3b_swelling_same_geometry"]["M3b_swelling_same_geometry"] + C["M3b_swelling_same_geometry"]["M3_uniform_narrowing"]) / (2 * n_inst)
        bal = float(np.mean(list(merged.values())))
        results.append({"scenario": tag, "set": sname, "balanced_accuracy_hydraulic_classes": bal,
                        "healthy_recall": recall["M0_healthy"], **{f"recall_{k}": v for k, v in merged.items()}})
        conf[sname] = C
        # pairwise accuracies (classifier restricted to the two candidates)
        for i, a in enumerate(CLASSES):
            for b in CLASSES[i + 1:]:
                ok = sum(classify(vec(m, keys), G, keys, sig, [a, b], rng) == a for m in data[a][:100])
                ok += sum(classify(vec(m, keys), G, keys, sig, [a, b], rng) == b for m in data[b][:100])
                pair.append({"scenario": tag, "set": sname, "a": a, "b": b, "pair_accuracy": ok / 200})
    NOISE.update(saved)
    return results, conf, pair


def structural(G):
    """Noise-free separation between class manifolds: min distance (in units of the nominal noise) per pair and set."""
    rows = []
    rng = np.random.default_rng(SEED + 1)
    for sname, keys in SETS.items():
        sig = np.array([0.02 if LOGF(k) and k != "MTT" else 0.05 if k == "MTT" else 0.02 for k in keys])
        for i, a in enumerate(CLASSES):
            xa = vec(measure(make(a, 1.0 if a == "M0_healthy" else RHO, TRUE_EXTRA.get(a, 0.0))), keys)
            for b in CLASSES[i + 1:]:
                Mb = grid_matrix(G, b, keys)
                d = float(np.sqrt(np.min(np.sum(((Mb - xa) / sig) ** 2, axis=1))))
                rows.append({"set": sname, "a": a, "b": b, "min_separation_sigma": d})
    return rows


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    allres, allpair, confs = [], [], {}
    for tag, ns, du in [("nominal", 1.0, 1.0), ("noise_x2", 2.0, 1.0), ("poor_imaging_3um", 1.0, 3.0)]:
        r, c, p = run(ns, du, 200, tag)
        allres += r; allpair += p; confs[tag] = c
    G0 = grids(np.random.default_rng(SEED + 2), noise_free=True)
    struct = structural(G0)
    for name, rows in [("accuracy.csv", allres), ("pairwise.csv", allpair), ("structural_separation.csv", struct)]:
        keys = list(rows[0].keys())
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    (OUT / "confusion.json").write_text(json.dumps(confs, indent=1), encoding="utf-8")
    (OUT / "meta.json").write_text(json.dumps({"seed": SEED, "N_channels": N, "rho_matched": RHO, "noise": NOISE,
                                                "pressures_Pa": PRESS, "P_clear_Pa": P_CLEAR, "classes": CLASSES,
                                                "sets": SETS, "status": "synthetic cell-free hydraulics; no biology"}, indent=1),
                                   encoding="utf-8")
    for r in allres:
        print(f"{r['scenario']:17s} {r['set']:27s} bal_acc={r['balanced_accuracy_hydraulic_classes']:.3f} healthy={r['healthy_recall']:.2f}")


def posthoc_detection_floor():
    """POST-HOC (not pre-registered): grids limited to >= 10 % flow loss, to test why healthy recall < 0.95."""
    global RHO_MAX
    RHO_MAX = 0.90
    r, c, p = run(1.0, 1.0, 200, "POSTHOC_grid_rho_max_0.90")
    RHO_MAX = 0.98
    keys = list(r[0].keys())
    with open(OUT / "posthoc_detection_floor.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(r)
    for x in r:
        print(f"POSTHOC {x['set']:27s} bal_acc={x['balanced_accuracy_hydraulic_classes']:.3f} healthy={x['healthy_recall']:.2f}")


if __name__ == "__main__":
    import sys
    if "--structural-only" in sys.argv:
        G0 = grids(np.random.default_rng(SEED + 2), noise_free=True)
        rows = structural(G0)
        with open(OUT / "structural_separation.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    elif "--posthoc" in sys.argv:
        posthoc_detection_floor()
    else:
        main()
