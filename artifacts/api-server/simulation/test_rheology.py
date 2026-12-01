"""Fåhræus–Lindqvist option: input rules, engine wiring and the viscosity readout. Not validation."""
import json
import unittest

from pydantic import ValidationError

from .config import ExperimentInput
from .contracts import SimulationRun
from .engine import flow_ul_min, simulate
from .rheology import PLASMA_VISCOSITY_RANGE_MPAS, fahraeus_lindqvist_factor, relative_apparent_viscosity
from .visualization import derive_visualization


class RheologyOption(unittest.TestCase):
    def test_off_by_default_and_engine_uses_entered_viscosity(self):
        c = ExperimentInput()
        self.assertFalse(c.use_fahraeus_lindqvist)
        self.assertEqual(c.hematocrit, 0.45)
        r = simulate(c)
        self.assertEqual(r["viscosity_used_mpas"], c.viscosity_mpas)
        self.assertEqual(r["rheology"]["model"], "newtonian_constant")
        self.assertNotIn("Fåhræus", json.dumps(r["assumptions"], ensure_ascii=False))

    def test_off_range_unchanged(self):
        ExperimentInput(viscosity_mpas=0.5)
        ExperimentInput(viscosity_mpas=10)
        with self.assertRaises(ValidationError):
            ExperimentInput(viscosity_mpas=10.01)

    def test_on_rejects_whole_blood_and_accepts_plasma(self):
        lo, hi = PLASMA_VISCOSITY_RANGE_MPAS
        for bad in (0.5, lo - 0.01, hi + 0.01, 3.5, 10):
            with self.assertRaises(ValidationError) as ctx:
                ExperimentInput(use_fahraeus_lindqvist=True, viscosity_mpas=bad)
            self.assertIn("plasma viscosity", str(ctx.exception))
            self.assertIn("not whole-blood", str(ctx.exception))
        for ok in (lo, 1.2, hi):
            ExperimentInput(use_fahraeus_lindqvist=True, viscosity_mpas=ok)
        with self.assertRaises(ValidationError):
            ExperimentInput(hematocrit=0.71)

    def test_on_engine_uses_apparent_viscosity_per_tube(self):
        c = ExperimentInput(use_fahraeus_lindqvist=True, viscosity_mpas=1.2, radius_cv_pct=0, replicates=3)
        r = simulate(c)
        eta = relative_apparent_viscosity(2 * c.radius_um, c.hematocrit)
        self.assertAlmostEqual(r["viscosity_used_mpas"], 1.2 * eta, places=12)
        q = float(flow_ul_min(c.pressure_pa, c.radius_um * 1e-6, 1.2e-3 * eta, c.length_mm * 1e-3, c.channels))
        self.assertAlmostEqual(r["baseline_flow_ul_min"] / q, 1, places=12)
        # Narrowed (V1) tubes get their own, lower apparent viscosity (Fåhræus–Lindqvist direction).
        f0v1 = next(a for a in r["arms"] if a["arm"] == "F0V1")
        rn = c.radius_um * 1e-6 * (1 - c.narrowing_pct / 100)
        mu_n = 1.2e-3 * relative_apparent_viscosity(2e6 * rn, c.hematocrit)
        self.assertLess(mu_n, 1.2e-3 * eta)
        expect = float(flow_ul_min(c.pressure_pa, rn, mu_n, c.length_mm * 1e-3, c.channels * (1 - c.occlusion_pct / 100)))
        self.assertAlmostEqual(f0v1["mean_flow_ul_min"] / expect, 1, places=12)
        SimulationRun.model_validate({**r, "id": "x", "created_at": "2026-01-01T00:00:00Z"})

    def test_viscosity_readout_is_the_apparent_viscosity_not_the_plasma_input(self):
        c = ExperimentInput(use_fahraeus_lindqvist=True, viscosity_mpas=1.2)
        r = simulate(c)
        v = derive_visualization({**r, "id": "x", "created_at": "2026-01-01T00:00:00Z"})
        pre = next(f for f in v["frames"] if f["time_s"] == 0)  # before the switch: pure F0 fluid
        self.assertAlmostEqual(pre["viscosity_mpas"], r["viscosity_used_mpas"], places=12)
        self.assertGreater(pre["viscosity_mpas"], 2 * c.viscosity_mpas)

    def test_large_diameter_limit_and_extrapolation_warning(self):
        self.assertAlmostEqual(fahraeus_lindqvist_factor(1e5, 0.45), 1.0, places=9)
        r = simulate(ExperimentInput(use_fahraeus_lindqvist=True, viscosity_mpas=1.2, radius_um=5, narrowing_pct=70))
        self.assertTrue(any("outside the 3.3–1978 µm" in w for w in r["warnings"]))


if __name__ == "__main__":
    unittest.main()
