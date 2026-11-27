"""Experiment B — TPAI on controlled temporal curves with KNOWN properties (no images; frozen configuration).

Checks the expected numerical behaviour: symmetric -> ~0; monotone increase with delay / signal reduction / transit
prolongation; incomplete passage and noise handled; invalid reference detected; output always in [0, 1].
Run:  python -m v4_eval.exp_tpai_curves
"""
import json
from pathlib import Path

import numpy as np

from v4 import tpai

EV = Path(__file__).resolve().parents[3] / "docs" / "v4" / "evidence"
T = np.arange(40) / 4.0


def gv(t0=1.5, amp=1.0, width=1.0, mtt=2.5):
    x = np.clip(T - t0, 0, None)
    aif = x ** 3 * np.exp(-x / (0.9 * width)); aif /= aif.max() + 1e-12
    res = np.exp(-T / mtt)
    c = np.convolve(aif, res)[: len(T)]
    return amp * c / (c.max() + 1e-12)


def curves(left, right):
    z = [0.0] * len(T)
    return {"left": {"vessel": list(left), "parenchyma": z, "vessel_px": 1000, "parenchyma_px": 1000},
            "right": {"vessel": list(right), "parenchyma": z, "vessel_px": 1000, "parenchyma_px": 1000}}


def run():
    cfg = tpai.load_config()
    rng = np.random.default_rng(3)
    rows = []

    def rec(group, param, l, r, q=None):
        out = tpai.compute(T, curves(l, r), cfg)
        ok, reasons = tpai.reference_validity(T, curves(l, r), out["affected_side"], q or {"noise_sd": 0.01}, cfg)
        rows.append({"group": group, "param": param, "tpai": out["tpai"], "affected": out["affected_side"], "missing": out["missing"],
                     "reference_valid": ok, "reason": reasons[0] if reasons else ""})
        return out["tpai"]

    base = gv()
    rec("symmetric", 0, base, base)
    delays = [rec("delayed_arrival_s", d, gv(t0=1.5 + d), base) for d in (0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0)]
    amps = [rec("reduced_signal_fraction", a, gv(amp=a), base) for a in (1.0, 0.85, 0.7, 0.5, 0.3)]
    mtts = [rec("prolonged_transit_s", m, gv(mtt=m), base) for m in (2.5, 3.0, 3.5, 4.5, 6.0)]
    rec("incomplete_passage", "truncated wash-out (MTT 30 s)", gv(mtt=30), gv(mtt=30))
    noisy = [rec("noise_sd", s, base + rng.normal(0, s, len(T)), base + rng.normal(0, s, len(T))) for s in (0.0, 0.02, 0.05, 0.1, 0.2)]
    rec("invalid_reference", "contralateral flat", gv(), np.zeros(len(T)))
    rec("ambiguous", "delay 0.5 s + amplitude 0.9", gv(t0=2.0, amp=0.9), base)
    in_range = all(r["tpai"] is None or 0.0 <= r["tpai"] <= 1.0 for r in rows)
    mono = lambda xs: all(b >= a - 1e-9 for a, b in zip(xs, xs[1:]))
    checks = {
        "symmetric_tpai_near_zero": rows[0]["tpai"] is not None and rows[0]["tpai"] < 0.02,
        "monotone_in_delay": mono(delays), "monotone_in_signal_loss": mono(amps), "monotone_in_transit": mono(mtts),
        "always_in_0_1": in_range,
        "invalid_reference_detected": next(r for r in rows if r["group"] == "invalid_reference")["reference_valid"] is False,
        "noise_only_stays_below_threshold_at_sd_0.05": all(v is not None and v < cfg["tpai_threshold"] for v in noisy[:3]),
    }
    (EV / "exp_B_tpai_curves.json").write_text(json.dumps({"checks": checks, "rows": rows, "threshold": cfg["tpai_threshold"]}, indent=1, default=str), encoding="utf-8")
    print(json.dumps(checks, indent=1))
    print("noise sweep TPAI:", [round(v, 3) if v is not None else None for v in noisy])


if __name__ == "__main__":
    run()
