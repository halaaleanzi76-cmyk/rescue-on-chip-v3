"""Head-to-head benchmark: B vs original C vs C-DeltaR (synthetic simulation results - not experimental data).

Run from artifacts/api-server:   python -m experimental.c_deltar.benchmark
Writes CSV, JSON and PNG files to REAL_WORLD_VALIDATION_EVIDENCE/c_deltar/ (new folder; nothing existing is touched).
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import platform
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import scipy

from experimental.c_deltar.model import LABELS, MODEL_VERSION, Params, simulate, window_mean_flow, with_

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "REAL_WORLD_VALIDATION_EVIDENCE" / "c_deltar"
SEED = 20261127
METRICS = ["peak_pressure_dev_pct", "peak_flow_dev_pct", "no_flow_s", "min_flow_ul_min", "backflow",
           "back_into_new_line_nl", "back_into_old_line_nl", "carryover_at_5s_pct", "chip_washout_5pct_s",
           "settle_1pct_s", "total_switch_time_s", "pre_flush_ul", "bypass_to_chip_flow_ratio", "pressure_goal_5pct_met"]
BENCH = Params(t_end=20.0)
MAIN = ["B", "B_FF", "C", "C_DR"]


def _run(job):
    name, top, p, extra = job
    r = simulate(top, p, **extra)
    return name, top, {k: r[k] for k in METRICS}


def run_jobs(jobs, workers):
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(_run, jobs, chunksize=4))


def write_csv(path, rows):
    if not rows:
        return
    keys = list(rows[0].keys())
    for r in rows[1:]:
        keys += [k for k in r if k not in keys]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


SCENARIOS = {
    "S1 baseline (same fluid)": {},
    "S2 altered viscosity 1.8x": {"visc_ratio": 1.8},
    "S3 injured chip (R x2.87)": {"chip_r_scale": 1 / (0.8 ** 4 * 0.85)},
    "S4 no post-switch controller": {"controller": False},
    "S5 stiff supply (R_L = 0.05 R_chip)": {"r_line_rel": 0.05},
    "S6 slow valve (200 ms)": {"t_valve": 0.2},
    "S7 compliant system (C_in x10)": {"c_in": 1e-12},
    "S8 poor resistance trim (eps_r 20%)": {"eps_r": 0.20},
    "S9 short preparation budget (1 s)": {"t_pre": 1.0},
}

ABLATION = {
    "C original: valve-reference, fixed bypass k=0.25": ("C", {}),
    "C + upstream reference only (k=0.25)": ("C", {"eq_ref_c": "upstream"}),
    "C + resistance match only (valve reference)": ("C_DR", {"eq_ref_cdr": "valve"}),
    "C-DeltaR: upstream reference + resistance match": ("C_DR", {}),
    "B: valve reference": ("B", {}),
    "B: upstream reference": ("B", {"eq_ref_b": "upstream"}),
    "B+FF: ideal feed-forward": ("B_FF", {}),
}


def robustness_samples(n, rng):
    """Paired Monte Carlo: every design sees the SAME sampled hardware and errors."""
    out = []
    for i in range(n):
        out.append({
            "r_line_rel": float(0.5 * math.exp(rng.normal(0, 0.3))),
            "c_in": float(1e-13 * math.exp(rng.normal(0, math.log(2) / 1.5))),
            "c_line": float(5e-14 * math.exp(rng.normal(0, math.log(2) / 1.5))),
            "chip_r_scale": float(rng.choice([1.0, 1 / (0.8 ** 4 * 0.85)]) * math.exp(rng.normal(0, 0.12))),
            "visc_ratio": float(rng.choice([1.0, 1.8])),
            "t_valve": float(rng.uniform(0.02, 0.1)),
            "eps_p": float(rng.uniform(0, 0.01)),
            "eps_r": float(rng.uniform(-0.10, 0.10)),
            "_sign": float(rng.choice([-1.0, 1.0])),
        })
    return out


def identifiability(workers, rng):
    """Phase 5: does any topology estimate the 2x2 fluid / vessel / interaction effects better?

    Each chip receives its arm's fluid at the switch. Endpoint = window-mean flow after the switch, measured
    with 2 % sensor noise. Truth = the same chips under the IDEAL switch. Identical (blinded) estimator for all.
    Chip-to-chip variability: lognormal R (CV 12 %, i.e. 3 % radius CV as in the published engine).
    """
    arms = {"F0V0": (1.0, 1.0), "F0V1": (1.0, 1 / (0.8 ** 4 * 0.85)), "F1V0": (1.8, 1.0), "F1V1": (1.8, 1 / (0.8 ** 4 * 0.85))}
    grid = np.exp(np.linspace(-0.4, 0.4, 9))
    base = Params(t_end=61.0)
    windows = {"10 s": (1.0, 11.0), "60 s": (1.0, 61.0)}
    tops = ["A", "B", "B_FF", "C", "C_DR"]
    jobs = []
    for arm, (vr, rs) in arms.items():
        for g in grid:
            p = with_(base, visc_ratio=vr, chip_r_scale=rs * g)
            for top in tops + ["IDEAL"]:
                jobs.append((arm, top, p, float(g)))

    def wm(job):
        arm, top, p, g = job
        r = simulate(top, p)
        if top == "IDEAL":
            s = {"t": r["t"], "q_ul_min": r["q"] * 6e10}; res = {"series": s}; peak = 0.0
        else:
            res = r; peak = r["peak_pressure_dev_pct"]
        return arm, top, g, {w: window_mean_flow(res, *b) for w, b in windows.items()}, peak

    with ProcessPoolExecutor(max_workers=workers) as ex:
        table = list(ex.map(_wm_job, jobs, chunksize=4))
    lut = {}
    for arm, top, g, wmv, peak in table:
        lut.setdefault((arm, top), []).append((g, wmv, peak))
    for k in lut:
        lut[k].sort()

    def interp(arm, top, g, w):
        xs = [x[0] for x in lut[(arm, top)]]
        ys = [x[1][w] for x in lut[(arm, top)]]
        return float(np.interp(np.log(g), np.log(xs), ys))

    def peak_of(arm, top, g):
        xs = [x[0] for x in lut[(arm, top)]]; ys = [x[2] for x in lut[(arm, top)]]
        return float(np.interp(np.log(g), np.log(xs), ys))

    n, reps, noise = 6, 2000, 0.02
    rows = []
    for w in windows:
        errs = {t: {"F": [], "V": [], "FxV": [], "V_perm_hyp": []} for t in tops}
        for _ in range(reps):
            gs = {a: np.exp(rng.normal(-0.0072, 0.12, n)) for a in arms}
            noise_draw = {a: rng.normal(0, noise, n) for a in arms}
            bio = {a: np.exp(rng.normal(0, 0.10, n)) for a in arms}
            truth = {a: np.mean([interp(a, "IDEAL", g, w) for g in gs[a]]) for a in arms}
            tF = (truth["F1V0"] + truth["F1V1"] - truth["F0V0"] - truth["F0V1"]) / 2
            tV = (truth["F0V1"] + truth["F1V1"] - truth["F0V0"] - truth["F1V0"]) / 2
            tI = truth["F1V1"] - truth["F1V0"] - truth["F0V1"] + truth["F0V0"]
            perm_true = {a: (0.03 if a.endswith("V1") else 0.01) * bio[a] for a in arms}
            tVp = (np.mean(perm_true["F0V1"]) + np.mean(perm_true["F1V1"]) - np.mean(perm_true["F0V0"]) - np.mean(perm_true["F1V0"])) / 2
            for t in tops:
                m = {a: np.mean([interp(a, t, g, w) for g in gs[a]] * (1 + noise_draw[a])) for a in arms}
                F = (m["F1V0"] + m["F1V1"] - m["F0V0"] - m["F0V1"]) / 2
                V = (m["F0V1"] + m["F1V1"] - m["F0V0"] - m["F1V0"]) / 2
                I = m["F1V1"] - m["F1V0"] - m["F0V1"] + m["F0V0"]
                # HYPOTHETICAL barrier artefact: +1x relative permeability per unit fractional overpressure above 5 %.
                pm = {a: np.mean(perm_true[a] * (1 + np.maximum(0, np.array([peak_of(a, t, g) for g in gs[a]]) / 100 - 0.05))) for a in arms}
                Vp = (pm["F0V1"] + pm["F1V1"] - pm["F0V0"] - pm["F1V0"]) / 2
                errs[t]["F"].append((F - tF) / abs(tF)); errs[t]["V"].append((V - tV) / abs(tV))
                errs[t]["FxV"].append((I - tI) / abs(tI)); errs[t]["V_perm_hyp"].append((Vp - tVp) / abs(tVp))
        for t in tops:
            for eff, e in errs[t].items():
                e = np.array(e)
                rows.append({"window": w, "topology": t, "label": LABELS[t], "effect": eff,
                             "bias_rel_pct": float(e.mean() * 100), "sd_rel_pct": float(e.std(ddof=1) * 100),
                             "rmse_rel_pct": float(math.sqrt((e ** 2).mean()) * 100), "n_per_arm": n, "experiments": reps,
                             "hypothetical": eff == "V_perm_hyp"})
    return rows


def _wm_job(job):
    arm, top, p, g = job
    r = simulate(top, p)
    windows = {"10 s": (1.0, 11.0), "60 s": (1.0, 61.0)}
    if top == "IDEAL":
        res = {"series": {"t": r["t"], "q_ul_min": r["q"] * 6e10}}; peak = 0.0
    else:
        res = r; peak = r["peak_pressure_dev_pct"]
    return arm, top, g, {w: window_mean_flow(res, *b) for w, b in windows.items()}, peak


def charts(base_results):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"A": "#9aa5b1", "B": "#c2410c", "B_FF": "#e8a33d", "C": "#5b6f84", "C_DR": "#087f8c"}
    fig, ax = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    for top, r in base_results.items():
        s = r["series"]; m = (s["t"] >= 0.8) & (s["t"] <= 4.0)
        ax[0].plot(s["t"][m] - 1.0, (s["p_in"][m] / 1000 - 1) * 100, color=colors[top], label=LABELS[top], lw=1.8)
        ax[1].plot(s["t"][m] - 1.0, (s["q_ul_min"][m] - s["q_ideal_ul_min"][m]) / s["q_ideal_ul_min"][0] * 100, color=colors[top], lw=1.8)
    ax[0].axhspan(-5, 5, color="#e6f4f5", zorder=0, label="±5 % goal")
    ax[0].set_ylabel("chip-inlet pressure deviation (%)"); ax[1].set_ylabel("flow deviation vs ideal (%)")
    ax[1].set_xlabel("time after switch (s)"); ax[0].legend(fontsize=8, ncol=2)
    ax[0].set_ylim(-60, 100); fig.suptitle("Baseline switch, equal 5 s preparation (synthetic, model cdeltar-0.1.0)")
    fig.tight_layout(); fig.savefig(OUT / "fig1_transients.png", dpi=150); plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    workers = max(1, (os.cpu_count() or 2) - 1)
    rng = np.random.default_rng(SEED)
    started = dt.datetime.now(dt.timezone.utc).isoformat()

    # 1. Baseline + scenarios
    jobs = [(name, top, with_(BENCH, **kw), {}) for name, kw in SCENARIOS.items() for top in ["A"] + MAIN]
    rows = [{"scenario": n, "topology": t, "label": LABELS[t], **m} for n, t, m in run_jobs(jobs, workers)]
    write_csv(OUT / "scenarios.csv", rows)

    # 2. Ablation of C-DeltaR's two ingredients
    jobs = [(name, top, with_(BENCH, **kw), {}) for name, (top, kw) in ABLATION.items()]
    abl = [{"variant": n, "topology": t, **m} for n, t, m in run_jobs(jobs, workers)]
    write_csv(OUT / "ablation.csv", abl)

    # 3. Sensitivity sweeps
    sweeps = {
        "k_bypass (original C, valve ref)": ("C", "k_bypass", list(np.round(np.geomspace(0.1, 5, 13), 4))),
        "k_bypass (C, upstream ref)": ("C", "k_bypass", list(np.round(np.geomspace(0.1, 5, 13), 4))),
        "r_line_rel": (None, "r_line_rel", [0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0]),
        "t_valve_s": (None, "t_valve", [0.005, 0.02, 0.05, 0.1, 0.2, 0.5]),
        "eps_r (C-DeltaR trim error)": ("C_DR", "eps_r", [-0.3, -0.2, -0.1, -0.05, 0, 0.05, 0.1, 0.2, 0.3]),
        "c_in_m3_per_Pa": (None, "c_in", [1e-14, 3e-14, 1e-13, 3e-13, 1e-12]),
        "controller kp": (["B", "C", "C_DR"], "kp", [0.25, 0.5, 1.0, 2.0, 4.0]),
    }
    jobs = []
    for sname, (tops, par, vals) in sweeps.items():
        tl = MAIN if tops is None else ([tops] if isinstance(tops, str) else tops)
        for v in vals:
            for top in tl:
                kw = {par: float(v)}
                if sname == "k_bypass (C, upstream ref)":
                    kw["eq_ref_c"] = "upstream"
                jobs.append((f"{sname}={v}", top, with_(BENCH, **kw), {}))
    sw = []
    for n, t, m in run_jobs(jobs, workers):
        s, v = n.rsplit("=", 1)
        sw.append({"sweep": s, "value": float(v), "topology": t, **m})
    write_csv(OUT / "sweeps.csv", sw)

    # 4. Paired Monte Carlo robustness (300 hardware/error draws, identical across designs)
    samples = robustness_samples(300, rng)
    jobs = []
    for i, smp in enumerate(samples):
        kw = {k: v for k, v in smp.items() if not k.startswith("_")}
        for top in MAIN:
            jobs.append((str(i), top, with_(BENCH, **kw), {"eps_p_sign": smp["_sign"]}))
    mc = []
    for n, t, m in run_jobs(jobs, workers):
        mc.append({"draw": int(n), "topology": t, **samples[int(n)], **m})
    write_csv(OUT / "robustness_mc.csv", mc)
    summ = []
    for t in MAIN:
        v = np.array([r["peak_pressure_dev_pct"] for r in mc if r["topology"] == t])
        fq = np.array([r["peak_flow_dev_pct"] for r in mc if r["topology"] == t])
        st = np.array([r["settle_1pct_s"] for r in mc if r["topology"] == t])
        summ.append({"topology": t, "label": LABELS[t], "n": len(v), "median_peak_p_pct": float(np.median(v)),
                     "p95_peak_p_pct": float(np.percentile(v, 95)), "max_peak_p_pct": float(v.max()),
                     "share_meeting_5pct": float((v <= 5).mean()), "median_peak_q_pct": float(np.median(fq)),
                     "median_settle_s": float(np.median(st)), "p95_settle_s": float(np.percentile(st, 95))})
    # paired win counts
    by = {(r["draw"], r["topology"]): r["peak_pressure_dev_pct"] for r in mc}
    pairs = {}
    for a, b in [("C_DR", "B"), ("C_DR", "B_FF"), ("C_DR", "C"), ("B", "C"), ("B_FF", "C")]:
        d = np.array([by[(i, a)] - by[(i, b)] for i in range(len(samples))])
        pairs[f"{a} vs {b}"] = {"a_better_share": float((d < 0).mean()), "median_diff_pct_points": float(np.median(d))}
    write_csv(OUT / "robustness_summary.csv", summ)

    # 5. Causal identifiability (2x2)
    ident = identifiability(workers, rng)
    write_csv(OUT / "identifiability.csv", ident)

    # Charts + provenance
    base = {t: simulate(t, BENCH) for t in ["A"] + MAIN}
    charts(base)
    plot_more(rows, abl, sw, mc, ident)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    meta = {"model_version": MODEL_VERSION, "seed": SEED, "started_utc": started,
            "finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(), "git_commit_at_run": commit,
            "python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
            "baseline_params": {k: getattr(BENCH, k) for k in BENCH.__dataclass_fields__},
            "robustness_summary": summ, "paired_comparisons": pairs,
            "status": "SYNTHETIC SIMULATION RESULTS - mathematical model only; no physical or biological validation."}
    (OUT / "results.json").write_text(json.dumps(meta, indent=1, default=float), encoding="utf-8")
    print(json.dumps({"robustness": summ, "pairs": pairs}, indent=1))


def plot_more(rows, abl, sw, mc, ident):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors = {"A": "#9aa5b1", "B": "#c2410c", "B_FF": "#e8a33d", "C": "#5b6f84", "C_DR": "#087f8c"}
    # Fig 2: bypass resistance ratio sweep (the C family) with B lines for reference
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for s, ls in [("k_bypass (original C, valve ref)", "--"), ("k_bypass (C, upstream ref)", "-")]:
        pts = sorted((r["value"], r["peak_pressure_dev_pct"]) for r in sw if r["sweep"] == s)
        ax.plot([p[0] for p in pts], [p[1] for p in pts], ls, color="#5b6f84", marker="o", ms=3, label="C family: " + s.split("(")[1][:-1])
    base = {r["topology"]: r["peak_pressure_dev_pct"] for r in rows if r["scenario"].startswith("S1")}
    for t in ["B", "B_FF", "C_DR"]:
        ax.axhline(base[t], color=colors[t], lw=1.2, label=f"{LABELS[t]} ({base[t]:.2f} %)")
    ax.axhline(5, color="#10243a", ls=":", lw=1, label="5 % goal")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("bypass resistance / chip resistance (k_b)")
    ax.set_ylabel("peak pressure deviation (%)"); ax.legend(fontsize=7); ax.set_title("C-DeltaR is the k_b ≈ 1 member of the C family")
    fig.tight_layout(); fig.savefig(OUT / "fig2_bypass_sweep.png", dpi=150); plt.close(fig)
    # Fig 3: robustness distribution
    fig, ax = plt.subplots(figsize=(8, 4.5))
    data = [[r["peak_pressure_dev_pct"] for r in mc if r["topology"] == t] for t in MAIN]
    ax.boxplot(data, tick_labels=[LABELS[t].split(" ·")[0] for t in MAIN], showfliers=True)
    ax.axhline(5, color="#10243a", ls=":", lw=1); ax.set_yscale("log"); ax.set_ylabel("peak pressure deviation (%)")
    ax.set_title("Paired Monte Carlo, 300 draws of hardware and errors (synthetic)")
    fig.tight_layout(); fig.savefig(OUT / "fig3_robustness.png", dpi=150); plt.close(fig)
    # Fig 4: scenarios heat table as grouped bars
    scen = list(dict.fromkeys(r["scenario"] for r in rows))
    fig, ax = plt.subplots(figsize=(10, 5))
    w = 0.2
    for i, t in enumerate(MAIN):
        vals = [next(r["peak_pressure_dev_pct"] for r in rows if r["scenario"] == s and r["topology"] == t) for s in scen]
        ax.bar(np.arange(len(scen)) + (i - 1.5) * w, vals, w, color=colors[t], label=LABELS[t])
    ax.axhline(5, color="#10243a", ls=":", lw=1); ax.set_yscale("log"); ax.set_xticks(np.arange(len(scen)))
    ax.set_xticklabels([s.split(" ", 1)[0] for s in scen]); ax.set_ylabel("peak pressure deviation (%)"); ax.legend(fontsize=7)
    ax.set_title("Scenarios S1–S9 (see scenarios.csv for names)")
    fig.tight_layout(); fig.savefig(OUT / "fig4_scenarios.png", dpi=150); plt.close(fig)
    # Fig 5: identifiability RMSE
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for k, wdw in enumerate(["10 s", "60 s"]):
        effs = ["F", "V", "FxV"]
        for i, t in enumerate(["A", "B", "B_FF", "C", "C_DR"]):
            vals = [next(r["rmse_rel_pct"] for r in ident if r["window"] == wdw and r["topology"] == t and r["effect"] == e) for e in effs]
            ax[k].bar(np.arange(3) + (i - 2) * 0.16, vals, 0.16, color=colors[t], label=LABELS[t])
        ax[k].set_xticks(range(3)); ax[k].set_xticklabels(["fluid", "vessel", "interaction"]); ax[k].set_title(f"window {wdw}")
    ax[0].set_ylabel("RMSE of effect estimate (% of true effect)"); ax[1].legend(fontsize=7)
    fig.suptitle("2×2 effect estimation, identical blinded estimator (synthetic)")
    fig.tight_layout(); fig.savefig(OUT / "fig5_identifiability.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()
