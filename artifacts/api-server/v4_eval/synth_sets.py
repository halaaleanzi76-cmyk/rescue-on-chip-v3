"""Synthetic evaluation sets (seed ranges never overlap). ALL SYNTHETIC — repeated perturbations are not independent
clinical evidence.

DEV   seeds 10000–19999 : calibration of TPAI weights/threshold, OOD statistics, reliability threshold
TEST  seeds 50000–59999 : frozen-configuration robustness evaluation (>= 500 cases, 13 categories)
BLIND seeds 90000–99999 : generated only after the configuration is frozen; run through the real frontend

Expected outcome per case: "NEGATIVE" (no impairment), "POSITIVE" (impairment present), or "ABSTAIN" (no valid answer
exists: no reference territory, out-of-distribution, heavily corrupted or truncated input).

Run stage 1 (generation + extraction, cached):  python -m v4_eval.synth_sets dev|test
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

CACHE = Path(__file__).resolve().parents[3] / "docs" / "v4" / "evidence" / "cache"
MECHS = ["viscosity", "constriction", "obstruction", "mixed"]


def specs(split: str):
    from v4_synth.generator import CaseSpec
    base = {"dev": 10000, "devhard": 20000, "test": 50000, "test2": 60000, "blind": 90000}[split]
    rng = np.random.default_rng(base)
    out = []
    k = 0

    def add(cat, expected, **kw):
        nonlocal k
        out.append((cat, expected, CaseSpec(seed=base + k, **kw))); k += 1

    def nuis():
        return {"noise": float(rng.uniform(0.7, 2.0)), "contrast": float(rng.uniform(0.6, 1.3))}

    def imp(sev=None):
        return {"impaired": True, "side": str(rng.choice(["left", "right"])), "mechanism": str(rng.choice(MECHS)),
                "severity": float(sev if sev is not None else rng.uniform(0.35, 0.95))}

    if split == "dev":
        for _ in range(120): add("clean_normal", "NEGATIVE", **nuis())
        for _ in range(120): add("clean_impaired", "POSITIVE", **nuis(), **imp())
        for _ in range(20): add("noise_high", "NEGATIVE", noise=float(rng.uniform(4, 9)))
        for _ in range(20): add("motion", "NEGATIVE", motion_px=float(rng.uniform(2, 12)))
        for _ in range(20): add("truncated", "ABSTAIN", truncate_at=int(rng.integers(8, 16)))
        for _ in range(20): add("one_sided", "ABSTAIN", one_sided=True, **imp())
        for _ in range(10): add("ood", "ABSTAIN", ood=str(rng.choice(["noise", "texture", "blank"])))
        for _ in range(10): add("corrupted", "ABSTAIN", corrupted=True)
        return out
    if split == "devhard":
        for _ in range(60): add("mild_impaired", "POSITIVE", **nuis(), **imp(sev=float(rng.uniform(0.10, 0.35))))
        for _ in range(40): add("normal_noisy", "NEGATIVE", noise=float(rng.uniform(2, 8)), contrast=float(rng.uniform(0.5, 1.2)))
        for _ in range(30): add("motion_small", "NEGATIVE", motion_px=float(rng.uniform(2, 5)))
        for _ in range(30): add("impaired_noisy", "POSITIVE", noise=float(rng.uniform(2, 8)), **imp())
        return out
    if split == "blind":
        for _ in range(8): add("clean_normal", "NEGATIVE", **nuis())
        for _ in range(8): add("clean_impaired", "POSITIVE", **nuis(), **imp())
        for _ in range(4): add("noise_high", "NEGATIVE", noise=float(rng.uniform(4, 9)))
        for _ in range(4): add("one_sided", "ABSTAIN", one_sided=True, **imp())
        for _ in range(3): add("truncated", "ABSTAIN", truncate_at=int(rng.integers(8, 14)))
        for _ in range(3): add("ood", "ABSTAIN", ood=str(rng.choice(["noise", "texture", "blank"])))
        return out
    for _ in range(60): add("clean_normal", "NEGATIVE", **nuis())
    for _ in range(60): add("clean_impaired", "POSITIVE", **nuis(), **imp())
    for _ in range(40):
        pos = bool(rng.random() < 0.5)
        add("noise_low", "POSITIVE" if pos else "NEGATIVE", noise=float(rng.uniform(0.3, 0.7)), **(imp() if pos else {}))
    for _ in range(40):
        pos = bool(rng.random() < 0.5)
        add("noise_high", "POSITIVE" if pos else "NEGATIVE", noise=float(rng.uniform(4, 10)), **(imp() if pos else {}))
    for _ in range(30): add("motion_small", "NEGATIVE", motion_px=float(rng.uniform(2, 5)))
    for _ in range(30):
        pos = bool(rng.random() < 0.5)
        add("motion_large", "POSITIVE" if pos else "NEGATIVE", motion_px=float(rng.uniform(8, 16)), **(imp() if pos else {}))
    for _ in range(40):
        pos = bool(rng.random() < 0.5)
        add("missing_frames", "POSITIVE" if pos else "NEGATIVE", drop_frames=int(rng.integers(3, 12)), **(imp() if pos else {}))
    for _ in range(30): add("corrupted", "ABSTAIN", corrupted=True, **(imp() if rng.random() < 0.5 else {}))
    for _ in range(40): add("truncated", "ABSTAIN", truncate_at=int(rng.integers(6, 16)), **(imp() if rng.random() < 0.5 else {}))
    for _ in range(40): add("invalid_reference", "ABSTAIN", one_sided=True, **imp())
    for _ in range(40): add("ambiguous_mild", "POSITIVE", **nuis(), **imp(sev=float(rng.uniform(0.10, 0.30))))
    for _ in range(30): add("mixed_mechanism", "POSITIVE", **nuis(), impaired=True, side=str(rng.choice(["left", "right"])), mechanism="mixed",
                            severity=float(rng.uniform(0.4, 0.95)))
    for _ in range(40): add("out_of_distribution", "ABSTAIN", ood=str(rng.choice(["noise", "texture", "blank"])))
    return out


def _run(item):
    cat, expected, spec = item
    from v4 import vision
    from v4_synth.generator import generate
    d = generate(spec)
    t0 = time.perf_counter()
    ext = vision.extract(d["frames"].astype(np.float64), d["times"])
    dt = time.perf_counter() - t0
    seg_dice = None
    if ext.get("ok"):
        a, b = ext["segmentation"], d["gt_mask"]
        seg_dice = float(2 * (a & b).sum() / (a.sum() + b.sum() + 1e-9))
    keep = {k: ext.get(k) for k in ("ok", "reason", "times", "curves", "quality")}
    return {"seed": spec.seed, "category": cat, "expected": expected, "truth": d["truth"], "spec": d["spec"],
            "n_frames": int(len(d["times"])), "times_in": d["times"].tolist(), "extract_s": dt, "seg_dice_synthetic": seg_dice, "ext": keep}


def stage1(split: str):
    CACHE.mkdir(parents=True, exist_ok=True)
    items = specs(split)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=3) as ex:
        res = list(ex.map(_run, items, chunksize=2))
    (CACHE / f"{split}.json").write_text(json.dumps(res), encoding="utf-8")
    print(split, len(res), "cases", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    stage1(sys.argv[1])
