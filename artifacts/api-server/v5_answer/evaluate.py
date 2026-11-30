"""Score V5-answer ONCE on TEST-3 (endpoints fixed in docs/v5_answer/00_V5_ANSWER_PROTOCOL.md). Written before TEST-3 exists.

Run:  python -m v5_answer.evaluate
"""
from __future__ import annotations

import collections
import hashlib
import json
from pathlib import Path

import numpy as np

from v4 import analyze, tpai
from v5_answer import decide as D

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "docs" / "v5_answer" / "cache"
OUT = ROOT / "docs" / "v5_answer" / "test3_results.json"


def boot(rows, fn, n=2000, seed=1):
    rng = np.random.default_rng(seed)
    s = [fn([rows[i] for i in rng.integers(0, len(rows), len(rows))]) for _ in range(n)]
    s = [x for x in s if x == x]
    return [float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))] if s else [None, None]


def main():
    frozen = (Path(__file__).resolve().parent / "FROZEN_SHA256").read_text().strip()
    assert hashlib.sha256(D.CONFIG.read_bytes()).hexdigest() == frozen, "config changed after freeze"
    cfg4, cfg = tpai.load_config(), D.load_config()
    cases = json.loads((CACHE / "test3.json").read_text(encoding="utf-8"))
    rows = []
    for c in cases:
        if c["expected"] != "ABSTAIN":
            c["expected"] = "POSITIVE" if c["truth"]["impaired"] else "NEGATIVE"
        o = D.decide([], c["times_in"], c["ext"], cfg4, cfg)
        v4 = analyze.decide([], c["times_in"], c["ext"], cfg4)
        wrong = o["kind"] == "ANSWER" and (c["expected"] == "ABSTAIN" or o["finding"] != c["expected"])
        rows.append({"seed": c["seed"], "category": c["category"], "expected": c["expected"], "kind": o["kind"],
                     "tier": o.get("tier"), "basis": o.get("basis"), "finding": o.get("finding"), "wrong": wrong,
                     "v4_outcome": v4["outcome"],
                     "v4_wrong": v4["outcome"] != "ABSTAIN" and (c["expected"] == "ABSTAIN" or v4["outcome"] != c["expected"])})
    n = len(rows)
    ans = [r for r in rows if r["expected"] != "ABSTAIN"]
    una = [r for r in rows if r["expected"] == "ABSTAIN"]
    hi = lambda rs: [r for r in rs if r["tier"] == "HIGH"]
    res = {"n": n, "config_sha256": frozen, "config_version": cfg["version"],
           "high_tier_error_rate": (sum(r["wrong"] for r in hi(rows)) / len(hi(rows))) if hi(rows) else None,
           "high_tier_error_ci95": boot(rows, lambda v: (sum(r["wrong"] for r in hi(v)) / len(hi(v))) if hi(v) else float("nan")),
           "high_tier_confident_errors_per_all_cases": sum(r["wrong"] for r in hi(rows)) / n,
           "high_tier_fraction_of_all": len(hi(rows)) / n,
           "answerable_answered_any_tier": sum(r["kind"] == "ANSWER" for r in ans) / len(ans),
           "answerable_accuracy_any_tier": sum(r["kind"] == "ANSWER" and not r["wrong"] for r in ans) / len(ans),
           "unanswerable_answered_by_tier": dict(collections.Counter(str(r["tier"]) for r in una if r["kind"] == "ANSWER")),
           "unanswerable_input_report": (sum(r["kind"] == "INPUT_REPORT" for r in una) / len(una)) if una else None,
           "per_tier": {}, "per_category": {},
           "v4_same_cases": {"coverage": sum(r["v4_outcome"] != "ABSTAIN" for r in rows) / n,
                             "confident_incorrect_rate": sum(r["v4_wrong"] for r in rows) / n}}
    for t in ("HIGH", "MODERATE", "LOW"):
        rs = [r for r in rows if r["kind"] == "ANSWER" and r["tier"] == t]
        res["per_tier"][t] = {"n": len(rs), "accuracy": (1 - sum(r["wrong"] for r in rs) / len(rs)) if rs else None,
                              "dev_expected": cfg["tier_expected_accuracy"].get(t)}
    cz = [r for r in rows if r["basis"] == "censored_delay"]
    res["per_tier"]["censored_delay"] = {"n": len(cz), "accuracy": (1 - sum(r["wrong"] for r in cz) / len(cz)) if cz else None}
    for r in rows:
        pc = res["per_category"].setdefault(r["category"], collections.Counter())
        pc["n"] += 1; pc[f"{r['kind']}_{r['tier']}"] += 1; pc["wrong"] += r["wrong"]
    OUT.write_text(json.dumps(res, indent=1, default=dict), encoding="utf-8")
    (OUT.with_suffix(".rows.json")).write_text(json.dumps(rows), encoding="utf-8")
    print(json.dumps(res, indent=1, default=dict))


if __name__ == "__main__":
    main()
