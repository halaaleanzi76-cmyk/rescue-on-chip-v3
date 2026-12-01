"""Verification of the experimental switching model (mathematical verification only - not physical validation).

Run:  python -m unittest experimental.c_deltar.test_c_deltar   (from artifacts/api-server)
"""
import hashlib
import math
import unittest
from pathlib import Path

import numpy as np

from experimental.c_deltar.model import Params, TOPOLOGIES, build, simulate, with_

ROOT = Path(__file__).resolve().parents[4]
FAST = Params(t_end=12.0)

# The published engine, its validation suite and the packaged evidence must stay byte-identical.
# A pin is changed only together with a deliberate change to that file, with the reason noted beside it.
ORIGINAL_SHA256 = {
    # Re-pinned 2026-12-01 (v4 pass): optional Fahraeus-Lindqvist viscosity and rectangular cross-section (defaults bit-identical to bench-1.0.2); duct series moved into the engine.
    "artifacts/api-server/simulation/engine.py": "fc461130f050d1bc4577e69ccc55b75506d047351bee3d82aa0d5a0538b744ff",
    # Re-pinned 2026-12-01 (v4 pass): optional Fahraeus-Lindqvist viscosity and rectangular cross-section (defaults: outputs bit-identical to bench-1.0.2).
    "artifacts/api-server/simulation/config.py": "0cc788695f8f06f334de18d62c674ff1ec0b73b097adba4f184a67e5e0d5d1f4",
    # Re-pinned 2026-12-01 (v4 pass): category B from the evidence outputs; rheology and rectangular-duct checks; regression check records the baseline environment.
    "artifacts/api-server/validation/suite.py": "be1f0f47cb9942d025679a8d42dbe622aa32930e771249b0dc5be1a943ecb103",
    "REAL_WORLD_VALIDATION_EVIDENCE/package/verification_results.json": "378c35f3c868761229cc4e8a0d967d8f2aa97a4dd3e110eaa812b7112cdfacc9",
    "REAL_WORLD_VALIDATION_EVIDENCE/package/EXPERIMENT_RESULTS.csv": "b65cb30ff8791c1dd86c085b92452ebc510510c37a01555b3f4b83c07208ff04",
}


class Preservation(unittest.TestCase):
    def test_original_engine_and_evidence_unchanged(self):
        for rel, digest in ORIGINAL_SHA256.items():
            self.assertEqual(hashlib.sha256((ROOT / rel).read_bytes()).hexdigest(), digest, rel)


class SteadyStateAndConservation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = {t: simulate(t, FAST) for t in TOPOLOGIES}

    def test_pre_switch_operating_point(self):
        for t, r in self.res.items():
            s = r["series"]; pre = s["t"] < FAST.t_switch
            self.assertLess(np.max(np.abs(s["p_in"][pre] / FAST.p_target - 1)), 1e-6, t)

    def test_equalization_residual_is_eps_p(self):
        for t in ["B", "B_FF", "C", "C_DR"]:
            c = build(t, FAST)
            pO, pN, pin = c.y0[:3]
            ref = pO if t == "C_DR" else pin
            self.assertAlmostEqual(pN / ref - 1, FAST.eps_p, places=9, msg=t)

    def test_global_mass_balance(self):
        for t, r in self.res.items():
            self.assertLess(r["mass_balance_rel_residual"], 1e-9, t)

    def test_bypass_flow_matches_resistance_ratio(self):
        # Exact: C-DeltaR p_N = p_O (1+eps_p) = P*(1+r_v)(1+eps_p), R_b = R_chip(1+r_v)(1+eps_r) -> ratio (1+eps_p)/(1+eps_r).
        # Original C: p_N = P*(1+eps_p), R_b = k_b R_chip -> ratio (1+eps_p)/k_b. (Closed-valve leak ~1e-4 relative.)
        p = FAST
        self.assertAlmostEqual(self.res["C_DR"]["bypass_to_chip_flow_ratio"], (1 + p.eps_p) / (1 + p.eps_r), delta=2e-4)
        self.assertAlmostEqual(self.res["C"]["bypass_to_chip_flow_ratio"], (1 + p.eps_p) / p.k_bypass, delta=1e-3)


class AnalyticSolutions(unittest.TestCase):
    def test_rc_discharge_after_valve_closes(self):
        # A with a long stop and negligible valve leak: chip-inlet node discharges as exp(-t / (R_chip C_in)).
        p = with_(FAST, t_stop=8.0, t_valve=1e-3, r_valve_closed_rel=1e12)
        r = simulate("A", p); s = r["series"]
        t1 = p.t_switch + p.t_valve
        m = (s["t"] >= t1) & (s["t"] <= t1 + 3.0)
        tau = p.r_chip_nominal * p.c_in
        p1 = np.interp(t1, s["t"], s["p_in"])
        exact = p1 * np.exp(-(s["t"][m] - t1) / tau)
        self.assertLess(np.max(np.abs(s["p_in"][m] - exact)) / p1, 1e-4)

    def test_open_loop_final_value(self):
        # B without controller and without residual: stagnant line at p_in = P*; after the switch the
        # resistor divider gives p_in = P* R_chip / (R_L + R_v + R_chip).
        p = with_(FAST, controller=False, eps_p=0.0, r_valve_closed_rel=1e12)
        r = simulate("B", p)
        exact = p.p_target * 1 / (p.r_line_rel + p.r_valve_open_rel + 1)
        self.assertAlmostEqual(r["series"]["p_in"][-1] / exact, 1.0, places=5)


class Convergence(unittest.TestCase):
    def test_tolerance_refinement(self):
        for t in ["B", "C", "C_DR"]:
            a = simulate(t, with_(FAST, rtol=1e-6)); b = simulate(t, with_(FAST, rtol=1e-10))
            for k in ["peak_pressure_dev_pct", "peak_flow_dev_pct", "settle_1pct_s"]:
                self.assertLess(abs(a[k] - b[k]), 1e-3 * max(1.0, abs(b[k])), f"{t} {k}")


class NegativeControls(unittest.TestCase):
    def test_no_line_resistance_removes_the_topology_difference(self):
        # With a stiff supply (R_L -> 0) the node pressure equals the source whether the line is stagnant or
        # flowing, so B and C must give the same transient: the B/C difference is caused by R_L, not by code.
        p = with_(FAST, r_line_rel=1e-5, c_line=1e-18)
        b, c = simulate("B", p), simulate("C", p)
        self.assertLess(abs(b["peak_pressure_dev_pct"] - c["peak_pressure_dev_pct"]), 0.05)

    def test_c_with_matched_bypass_is_identical_to_c_deltar(self):
        # C-DeltaR is the original C topology with R_b set to the matched value - verify that identity.
        p = FAST
        k = (p.r_valve_open_rel * p.visc_ratio + p.chip_r_scale) * (1 + p.eps_r) / p.visc_ratio
        c = simulate("C", with_(p, k_bypass=k, eq_ref_c="upstream")); d = simulate("C_DR", p)
        for key in ["peak_pressure_dev_pct", "peak_flow_dev_pct", "settle_1pct_s", "pre_flush_ul"]:
            self.assertAlmostEqual(c[key], d[key], places=6, msg=key)

    def test_perfect_match_leaves_only_valve_transient(self):
        # Perfect pressure + resistance match: the only remaining disturbance is the valve cross-fade itself,
        # which must vanish as the valve becomes instantaneous and grow with valve time.
        devs = [simulate("C_DR", with_(FAST, eps_r=0.0, eps_p=0.0, t_valve=tv))["peak_pressure_dev_pct"]
                for tv in (1e-3, 1e-2, 5e-2)]
        self.assertLess(devs[0], 0.01)
        self.assertTrue(devs[0] < devs[1] < devs[2])

    def test_no_switch_no_artefact(self):
        # Switching from a fluid to the same fluid at a perfectly equalized, matched node: flow equals ideal.
        r = simulate("C_DR", with_(FAST, eps_r=0.0, eps_p=0.0, t_valve=1e-3))
        self.assertLess(r["peak_flow_dev_pct"], 0.5)


class Reproducibility(unittest.TestCase):
    def test_deterministic(self):
        a, b = simulate("C_DR", FAST), simulate("C_DR", FAST)
        self.assertTrue(np.array_equal(a["series"]["p_in"], b["series"]["p_in"]))


if __name__ == "__main__":
    unittest.main()
