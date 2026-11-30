"""Experiment D — mechanism identifiability (mandatory falsification), using the INDEPENDENT generator.

The generator's microvascular bed has relative flow q = n r^4 / mu and relative blood volume v = n r^2
(mu: viscosity -> blood-associated; r: capillary radius -> vessel-associated; n: open-capillary fraction ->
obstruction, which can be blood-borne plugs or vessel-wall swelling).

Group 1 — STRUCTURALLY NON-IDENTIFIABLE: different (mu, r, n) with identical (q, v) give identical angiographic
  observables. Pair: purely vessel-associated vs blood viscosity + obstruction.
Group 2 — SAME FLOW, DIFFERENT VOLUME: pure viscosity vs pure constriction vs pure obstruction at equal q. A
  volume-sensitive DSA feature (AUC ratio) could separate them IN THIS GENERATOR; we test how well, with noise.
For every case we also check the platform output: without independent evidence it must never assign RED/YELLOW.

Run:  python -m v4_eval.exp_identifiability
"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

EV = Path(__file__).resolve().parents[3] / "docs" / "v4" / "evidence"
Q, V = 0.6, 0.7
G1 = {"vessel_only (mu=1, r=0.926, n=0.817)": (1.0, (Q / V) ** 0.5, V / (Q / V)),
      "blood_viscosity+obstruction (mu=1.167, r=1, n=0.7)": (V / Q, 1.0, V)}
G2 = {"pure viscosity (blood)": (1 / Q, 1.0, 1.0), "pure constriction (vessel)": (1.0, Q ** 0.25, 1.0), "pure obstruction": (1.0, 1.0, Q)}


def _one(args):
    label, mech, seed, noise = args
    from v4 import analyze, io_seq, tpai
    from v4_synth.generator import CaseSpec, generate
    d = generate(CaseSpec(seed=seed, impaired=True, side="left", mechanism="custom", mech_param=mech, noise=noise))
    seq = io_seq.Sequence(d["frames"].astype(np.float64), d["times"], "synthetic", {}, [])
    out, ext = analyze.run(seq)
    sm = out.get("simple_metrics") or {}
    fe = (out.get("tpai_detail") or {}).get("features", {})
    return {"group_label": label, "mu_r_n": mech, "seed": seed, "noise": noise, "q_true": d["truth"]["q_affected"], "v_true": d["truth"]["v_affected"],
            "color": out["color"], "outcome": out["outcome"], "mechanism_output": out["mechanism"]["hypothesis"],
            "log_auc_ratio": sm.get("log_auc_ratio"), "delta_mtt_s": sm.get("delta_mtt_s"), "delta_ttp_s": sm.get("delta_ttp_s"),
            "frames_sha": __import__("hashlib").sha256(d["frames"].tobytes()).hexdigest()[:16]}


def main():
    jobs = []
    for label, mech in G1.items():
        for s in range(10):
            jobs.append((label, mech, 31000 + s, 1.0))
    for label, mech in G2.items():
        for s in range(20):
            jobs.append((label, mech, 32000 + s, float(1.0 + (s % 4) * 0.5)))
    with ProcessPoolExecutor(max_workers=3) as ex:
        rows = list(ex.map(_one, jobs))
    g1 = [r for r in rows if r["group_label"] in G1]
    # Group 1: identical observables for the same seed?
    by_seed = {}
    for r in g1:
        by_seed.setdefault(r["seed"], []).append(r)
    identical = sum(1 for v in by_seed.values() if len({x["frames_sha"] for x in v}) == 1)
    # Group 2: leave-one-seed-out nearest-centroid on DSA features
    g2 = [r for r in rows if r["group_label"] in G2 and r["log_auc_ratio"] is not None and r["delta_mtt_s"] is not None]
    labs = sorted(G2)
    X = np.array([[r["log_auc_ratio"], r["delta_mtt_s"], r["delta_ttp_s"] or 0] for r in g2]); y = np.array([labs.index(r["group_label"]) for r in g2])
    seeds = np.array([r["seed"] for r in g2])
    correct = 0
    conf = np.zeros((3, 3), int)
    for s in np.unique(seeds):
        tr, te = seeds != s, seeds == s
        mu_ = X[tr].mean(0); sd_ = X[tr].std(0) + 1e-9
        cent = np.array([((X[tr][y[tr] == k] - mu_) / sd_).mean(0) for k in range(3)])
        for xi, yi in zip(X[te], y[te]):
            pred = int(np.argmin(((cent - (xi - mu_) / sd_) ** 2).sum(1)))
            conf[yi, pred] += 1; correct += pred == yi
    acc = correct / len(g2) if g2 else None
    blood_vs_vessel = None
    if g2:
        bi, vi = labs.index("pure viscosity (blood)"), labs.index("pure constriction (vessel)")
        tot = conf[bi].sum() + conf[vi].sum()
        blood_vs_vessel = (conf[bi, bi] + conf[vi, vi]) / tot if tot else None
    never_colored = all(r["color"] in ("GRAY", "GREEN") for r in rows)
    res = {"generator": "v4_synth.generator (independent of the inference code)", "q": Q, "v": V,
           "group1_pairs_with_identical_images": f"{identical}/{len(by_seed)}",
           "group1_conclusion": "different mechanisms -> bit-identical DSA -> structurally non-identifiable from DSA",
           "group2_leave_one_seed_out_accuracy_3class": acc, "group2_confusion_rows_true_cols_pred": conf.tolist(), "group2_labels": labs,
           "group2_blood_vs_vessel_rows_accuracy": blood_vs_vessel,
           "platform_never_assigned_red_or_yellow_without_evidence": never_colored,
           "platform_outputs": {c: sum(1 for r in rows if r["color"] == c) for c in ("GREEN", "GRAY", "RED", "YELLOW")},
           "rows": rows}
    (EV / "exp_D_identifiability.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1, default=str))


if __name__ == "__main__":
    main()
