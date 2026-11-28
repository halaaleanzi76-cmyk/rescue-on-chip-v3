"""dev3 (seeds 30000+, development: categories V4 dev lacked) and TEST-3 (seeds 70000+, held out).

TEST-3: a NEW held-out synthetic set (seeds 70000+) generated for V5-answer only, never seen during V5 design.
Same 13-category design as V4 TEST-2 (v4_eval.synth_sets), different seeds. Extraction uses the unchanged V4 Engine 1.

Run:  python -m v5_answer.make_test3 dev3   (first, for calibration)
      python -m v5_answer.make_test3 test3  (only after v5_answer/config.json is frozen)
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from v4_eval import synth_sets

CACHE = Path(__file__).resolve().parents[3] / "docs" / "v5_answer" / "cache"
BASES = {"dev3": 30000, "test3": 70000}


def dev3_specs():
    """Development cases for the categories the V4 dev set did not contain (missing frames, large motion,
    mixed mechanism, noisy impaired). Seeds 30000+; never overlaps TEST-2 (60000+) or TEST-3 (70000+)."""
    from v4_synth.generator import CaseSpec
    rng = np.random.default_rng(30000)
    out, k = [], 0
    mechs = synth_sets.MECHS
    def imp():
        return {"impaired": True, "side": str(rng.choice(["left", "right"])), "mechanism": str(rng.choice(mechs)),
                "severity": float(rng.uniform(0.35, 0.95))}
    def add(cat, exp, **kw):
        nonlocal k
        out.append((cat, exp, CaseSpec(seed=30000 + k, **kw))); k += 1
    for _ in range(40):
        pos = bool(rng.random() < 0.5); add("missing_frames", "POSITIVE" if pos else "NEGATIVE", drop_frames=int(rng.integers(3, 12)), **(imp() if pos else {}))
    for _ in range(40):
        pos = bool(rng.random() < 0.5); add("motion_large", "POSITIVE" if pos else "NEGATIVE", motion_px=float(rng.uniform(8, 16)), **(imp() if pos else {}))
    for _ in range(20): add("mixed_mechanism", "POSITIVE", impaired=True, side=str(rng.choice(["left", "right"])), mechanism="mixed", severity=float(rng.uniform(0.4, 0.95)))
    for _ in range(20): add("noise_high_impaired", "POSITIVE", noise=float(rng.uniform(4, 10)), **imp())
    for _ in range(20): add("ambiguous_mild", "POSITIVE", impaired=True, side=str(rng.choice(["left", "right"])), mechanism=str(rng.choice(mechs)), severity=float(rng.uniform(0.10, 0.30)))
    for _ in range(20): add("clean_normal", "NEGATIVE", noise=float(rng.uniform(0.7, 2.0)))
    return out


def test3_specs():
    # reuse the TEST design exactly; only the seed base differs
    orig = synth_sets.specs("test2")
    from v4_synth.generator import CaseSpec
    import dataclasses
    out = []
    for k, (cat, exp, spec) in enumerate(orig):
        out.append((cat, exp, dataclasses.replace(spec, seed=BASES["test3"] + k)))
    return out


def main():
    import hashlib, sys
    split = sys.argv[1]
    if split == "test3":
        from v5_answer import decide
        frozen = (Path(__file__).resolve().parent / "FROZEN_SHA256").read_text().strip()
        assert hashlib.sha256(decide.CONFIG.read_bytes()).hexdigest() == frozen, "freeze v5_answer/config.json before TEST-3"
    OUT = CACHE / f"{split}.json"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    items = dev3_specs() if split == "dev3" else test3_specs()
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=3) as ex:
        res = list(ex.map(synth_sets._run, items, chunksize=2))
    OUT.write_text(json.dumps(res), encoding="utf-8")
    print(split, len(res), "cases", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
