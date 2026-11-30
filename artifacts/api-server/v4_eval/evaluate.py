"""Experiments C (guardrail robustness), F (baseline comparison), G (ablation) on the FROZEN configuration and the
held-out synthetic TEST set (seeds 50000+). Same cached extraction for every method.

Run:  python -m v4_eval.evaluate
"""
from __future__ import annotations

import copy
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from v4 import analyze, tpai

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "docs" / "v4" / "evidence" / "cache"
EV = ROOT / "docs" / "v4" / "evidence"
CFG = Path(__file__).resolve().parents[1] / "v4" / "config.json"
FROZEN_SHA = "cf5dea4c2a4922affe51c561d3b77410a39fb43f4dca626a2824c05ef34455ac"


def boot_ci(values, fn, n=2000, seed=1):
    rng = np.random.default_rng(seed)
    v = np.asarray(values, dtype=object)
    stats = [fn(v[rng.integers(0, len(v), len(v))]) for _ in range(n)]
    stats = [s for s in stats if s == s]
    return [float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5))] if stats else [None, None]


def method_outcome(method: str, c: dict, cfg: dict) -> dict:
    """A: conventional ΔTTP threshold (always issues).  B: TPAI threshold (always issues).
    C: TPAI + quality guardrail WITHOUT reference validation / OOD.  D: integrated V4 (full guardrail)."""
    ext = c["ext"]
    if method == "D":
        o = analyze.decide([], c["times_in"], ext, cfg)
        return {"outcome": o["outcome"], "score": o["tpai"], "reliability": o["reliability"]}
    if not ext["ok"]:
        return {"outcome": "ABSTAIN" if method == "C" else "NEGATIVE", "score": None, "reliability": 0}
    t = np.array(ext["times"])
    if method == "A":
        v = tpai.simple_metrics(t, ext["curves"])["delta_ttp_s"]
        return {"outcome": "POSITIVE" if (v or 0) >= cfg["baseline_thresholds"]["delta_ttp_s"] else "NEGATIVE", "score": v, "reliability": None}
    tp = tpai.compute(t, ext["curves"], cfg)
    s = tp["tpai"]
    if method == "B":
        return {"outcome": "POSITIVE" if (s or 0) >= cfg["tpai_threshold"] else "NEGATIVE", "score": s, "reliability": None}
    c2 = copy.deepcopy(cfg)
    c2["ood_ok"] = 1e9; c2["ood_max"] = 2e9
    from v4 import guardrail
    g = guardrail.evaluate([], ext["times"], ext, tp, None, [], c2)
    if g["abstain"] or s is None:
        return {"outcome": "ABSTAIN", "score": s, "reliability": g["reliability"]}
    return {"outcome": "POSITIVE" if s >= cfg["tpai_threshold"] else "NEGATIVE", "score": s, "reliability": g["reliability"]}


def summarize(rows, method):
    n = len(rows)
    issued = [r for r in rows if r[f"{method}_outcome"] != "ABSTAIN"]
    wrong = [r for r in issued if r["expected"] == "ABSTAIN" or r[f"{method}_outcome"] != r["expected"]]
    ans = [r for r in rows if r["expected"] != "ABSTAIN"]
    ans_issued = [r for r in ans if r[f"{method}_outcome"] != "ABSTAIN"]
    tp_ = sum(1 for r in ans_issued if r["expected"] == "POSITIVE" and r[f"{method}_outcome"] == "POSITIVE")
    fn_ = sum(1 for r in ans_issued if r["expected"] == "POSITIVE" and r[f"{method}_outcome"] == "NEGATIVE")
    tn_ = sum(1 for r in ans_issued if r["expected"] == "NEGATIVE" and r[f"{method}_outcome"] == "NEGATIVE")
    fp_ = sum(1 for r in ans_issued if r["expected"] == "NEGATIVE" and r[f"{method}_outcome"] == "POSITIVE")
    unans = [r for r in rows if r["expected"] == "ABSTAIN"]
    return {"method": method, "n_cases": n, "coverage": len(issued) / n, "abstention_rate": 1 - len(issued) / n,
            "selective_risk": len(wrong) / len(issued) if issued else 0.0, "confident_incorrect_rate": len(wrong) / n,
            "confident_incorrect_n": len(wrong),
            "sensitivity_issued": tp_ / (tp_ + fn_) if tp_ + fn_ else None, "specificity_issued": tn_ / (tn_ + fp_) if tn_ + fp_ else None,
            "answerable_coverage": len(ans_issued) / len(ans) if ans else None,
            "unanswerable_correctly_abstained": sum(1 for r in unans if r[f"{method}_outcome"] == "ABSTAIN") / len(unans) if unans else None,
            "ci95_selective_risk": boot_ci([r for r in rows], lambda v: (lambda iss: (sum(1 for r in iss if r["expected"] == "ABSTAIN" or r[f"{method}_outcome"] != r["expected"]) / len(iss)) if len(iss) else float("nan"))([r for r in v if r[f"{method}_outcome"] != "ABSTAIN"])),
            "ci95_confident_incorrect": boot_ci([r for r in rows], lambda v: sum(1 for r in v if r[f"{method}_outcome"] != "ABSTAIN" and (r["expected"] == "ABSTAIN" or r[f"{method}_outcome"] != r["expected"])) / len(v))}


def auroc(scores, labels):
    s, y = np.asarray(scores, float), np.asarray(labels, bool)
    pos, neg = s[y], s[~y]
    if not len(pos) or not len(neg):
        return float("nan")
    return float((np.sum(pos[:, None] > neg[None]) + 0.5 * np.sum(pos[:, None] == neg[None])) / (len(pos) * len(neg)))


def main():
    assert hashlib.sha256(CFG.read_bytes()).hexdigest() == FROZEN_SHA, "configuration changed after the freeze"
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    import sys
    split = sys.argv[1] if len(sys.argv) > 1 else "test2"
    test = json.loads((CACHE / f"{split}.json").read_text(encoding="utf-8"))
    # LABEL CORRECTION (documented in 16_ADVERSARIAL_AUDIT.md): synth_sets assigned "POSITIVE" at random to some
    # 'noise_low' cases that the generator never impaired. For answerable cases the expected outcome is now derived
    # from the generator's own ground truth (impaired -> POSITIVE, else NEGATIVE). Unanswerable categories unchanged.
    relabelled = 0
    for c in test:
        if c["expected"] != "ABSTAIN":
            exp = "POSITIVE" if c["truth"]["impaired"] else "NEGATIVE"
            relabelled += exp != c["expected"]
            c["expected"] = exp
    rows = []
    for c in test:
        r = {"seed": c["seed"], "category": c["category"], "expected": c["expected"], "n_frames": c["n_frames"],
             "impaired_truth": c["truth"]["impaired"], "mechanism_truth": c["truth"]["mechanism"], "severity_truth": c["truth"]["severity"],
             "q_true": c["truth"]["q_affected"], "seg_dice_synthetic": c["seg_dice_synthetic"]}
        for m in "ABCD":
            o = method_outcome(m, c, cfg)
            r[f"{m}_outcome"] = o["outcome"]; r[f"{m}_score"] = o["score"]; r[f"{m}_reliability"] = o["reliability"]
        d = analyze.decide([], c["times_in"], c["ext"], cfg)
        r["D_color"] = d["color"]; r["D_reasons"] = " | ".join(d["abstain_reasons"])[:300]
        r["D_q_rel_est"] = d["estimated_relative_flow"]; r["D_mechanism"] = d["mechanism"]["hypothesis"]
        for k, v in (d.get("simple_metrics") or {}).items():
            r[k] = v
        rows.append(r)
    keys = list(rows[0].keys())
    with open(EV / "12_RAW_TEST_RESULTS.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    summ = [summarize(rows, m) for m in "ABCD"]
    names = {"A": "A. Conventional temporal analysis (ΔTTP threshold)", "B": "B. Conventional + TPAI", "C": "C. TPAI + quality guardrail",
             "D": "D. Integrated Rescue-on-Chip V4"}
    with open(EV / "10_BASELINE_COMPARISON.csv", "w", newline="", encoding="utf-8") as f:
        flat = [{"method": names[s["method"]], **{k: (json.dumps(v) if isinstance(v, list) else v) for k, v in s.items() if k != "method"}} for s in summ]
        w = csv.DictWriter(f, fieldnames=list(flat[0].keys())); w.writeheader(); w.writerows(flat)
    # discrimination on answerable cases with a computable score (same cases for every score)
    ans = [r for r in rows if r["expected"] != "ABSTAIN" and r["B_score"] is not None and r["delta_ttp_s"] is not None]
    lab = [r["expected"] == "POSITIVE" for r in ans]
    disc = {}
    for key, col in (("TPAI", "B_score"), ("ΔTTP", "delta_ttp_s"), ("Δarrival", "delta_arrival_s"), ("|log AUC ratio|", "log_auc_ratio"), ("ΔMTT", "delta_mtt_s")):
        vals = [r[col] if r[col] is not None else 0.0 for r in ans]
        disc[key] = {"auroc": auroc(vals, lab), "ci95": boot_ci(list(zip(vals, lab)), lambda v: auroc([a for a, b in v], [b for a, b in v]), n=1000)}
    mild = [r for r in ans if r["category"] in ("ambiguous_mild", "clean_normal")]
    disc_mild = {k: auroc([r[c] if r[c] is not None else 0.0 for r in mild], [r["expected"] == "POSITIVE" for r in mild])
                 for k, c in (("TPAI", "B_score"), ("ΔTTP", "delta_ttp_s"), ("Δarrival", "delta_arrival_s"))}
    # ablation (Experiment G): TPAI vs ΔTTP, guardrail on/off, relative-flow estimate vs assumed constant
    abl = []
    for label, m in (("without TPAI, without guardrail (ΔTTP)", "A"), ("with TPAI, without guardrail", "B"),
                     ("with TPAI, with quality guardrail", "C"), ("with TPAI, full guardrail incl. reference + OOD", "D")):
        s = next(x for x in summ if x["method"] == m)
        abl.append({"variant": label, "coverage": s["coverage"], "selective_risk": s["selective_risk"], "confident_incorrect_rate": s["confident_incorrect_rate"]})
    qrows = [r for r in rows if r["D_outcome"] == "POSITIVE" and r["D_q_rel_est"] is not None and r["impaired_truth"]]
    if qrows:
        err_est = np.array([abs(r["D_q_rel_est"] - r["q_true"]) for r in qrows]); err_ass = np.array([abs(0.6 - r["q_true"]) for r in qrows])
        abl.append({"variant": "digital twin input: relative flow estimated from DSA (MTT ratio)", "mae_relative_flow": float(err_est.mean()), "n": len(qrows)})
        abl.append({"variant": "digital twin input: relative flow assumed constant 0.6", "mae_relative_flow": float(err_ass.mean()), "n": len(qrows)})
    with open(EV / "11_ABLATION_STUDY.csv", "w", newline="", encoding="utf-8") as f:
        keys = sorted({k for a in abl for k in a}, key=lambda k: (k != "variant", k))
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(abl)
    # risk–coverage curve for D (sweep of the reliability threshold for PLOTTING only; frozen value marked)
    rc = []
    for rt in range(0, 101, 5):
        c2 = copy.deepcopy(cfg); c2["reliability_threshold"] = rt
        outs = [analyze.decide([], c["times_in"], c["ext"], c2)["outcome"] for c in test]
        iss = [(r, o) for r, o in zip(rows, outs) if o != "ABSTAIN"]
        wr = sum(1 for r, o in iss if r["expected"] == "ABSTAIN" or o != r["expected"])
        rc.append({"reliability_threshold": rt, "coverage": len(iss) / len(rows), "selective_risk": wr / len(iss) if iss else 0.0})
    per_cat = {}
    for r in rows:
        pc = per_cat.setdefault(r["category"], {"n": 0, "n_expected_positive": 0, "n_expected_negative": 0, "n_expected_abstain": 0,
                                                "D_correct": 0, "D_abstain": 0, "D_wrong": 0, "B_wrong": 0})
        pc["n"] += 1; pc["n_expected_" + r["expected"].lower()] += 1
        if r["D_outcome"] == "ABSTAIN":
            pc["D_abstain"] += 1
        elif r["expected"] == "ABSTAIN" or r["D_outcome"] != r["expected"]:
            pc["D_wrong"] += 1
        else:
            pc["D_correct"] += 1
        if r["expected"] == "ABSTAIN" or r["B_outcome"] != r["expected"]:
            pc["B_wrong"] += 1
    fails = [r for r in rows if r["D_outcome"] != "ABSTAIN" and (r["expected"] == "ABSTAIN" or r["D_outcome"] != r["expected"])]
    out = {"split": split, "frozen_config_sha256": FROZEN_SHA, "n_test": len(rows), "labels_corrected_from_generator_truth": relabelled, "summary": summ, "discrimination_answerable": disc,
           "discrimination_mild_vs_normal": disc_mild, "risk_coverage_D": rc, "per_category": per_cat,
           "n_confident_incorrect_D": len(fails), "failure_seeds_D": [(r["seed"], r["category"], r["expected"], r["D_outcome"]) for r in fails]}
    (EV / "test_evaluation.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    plot(rc, summ, disc, per_cat)
    for s in summ:
        print(names[s["method"]], {k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items() if k in ("coverage", "selective_risk", "confident_incorrect_rate", "sensitivity_issued", "specificity_issued", "unanswerable_correctly_abstained")})
    print("AUROC answerable:", {k: round(v["auroc"], 3) for k, v in disc.items()})
    print("AUROC mild vs normal:", {k: round(v, 3) for k, v in disc_mild.items()})
    print("relabelled:", relabelled)
    print("per category:", json.dumps(per_cat))


def plot(rc, summ, disc, per_cat):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 4.2))
    ax.plot([r["coverage"] for r in rc], [r["selective_risk"] for r in rc], "-o", color="#087F8C", ms=3, label="V4 (reliability threshold sweep)")
    for s, col in zip(summ, ["#C2410C", "#E8A33D", "#5B6F84", "#10243A"]):
        ax.scatter([s["coverage"]], [s["selective_risk"]], color=col, s=60, zorder=5, label=s["method"])
    ax.set_xlabel("coverage (fraction of cases with an issued result)"); ax.set_ylabel("selective risk (error rate among issued)")
    ax.set_title("Risk–coverage, synthetic held-out test set (n = %d)" % summ[0]["n_cases"]); ax.legend(fontsize=7); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(EV / "fig_risk_coverage.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4))
    ks = list(disc.keys())
    ax.bar(ks, [disc[k]["auroc"] for k in ks], color=["#087F8C"] + ["#9AA5B1"] * (len(ks) - 1),
           yerr=[[disc[k]["auroc"] - disc[k]["ci95"][0] for k in ks], [disc[k]["ci95"][1] - disc[k]["auroc"] for k in ks]], capsize=4)
    ax.set_ylim(0.5, 1.0); ax.set_ylabel("AUROC (answerable test cases)"); ax.set_title("TPAI vs simpler temporal metrics (synthetic test)")
    fig.tight_layout(); fig.savefig(EV / "fig_baseline_auroc.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    main()
