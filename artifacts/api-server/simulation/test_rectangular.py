"""Rectangular cross-section option: literature limits, consistency with the shared series, input rules."""
import importlib.util
import json
import math
import unittest

from pydantic import ValidationError

from .config import ExperimentInput
from .contracts import RunVisualization, SimulationRun
from .engine import EVIDENCE_RUNS, rect_resistance_si, simulate
from .visualization import derive_visualization


def rect(**kw):
    return ExperimentInput(cross_section="rectangular", radius_cv_pct=0, replicates=3, **kw)


class RectangularChannels(unittest.TestCase):
    def test_default_is_circular(self):
        c = ExperimentInput()
        self.assertEqual(c.cross_section, "circular")
        self.assertEqual(simulate(c)["geometry"]["cross_section"], "circular")

    def test_one_implementation_shared_with_the_evidence_runs(self):
        spec = importlib.util.spec_from_file_location("vc_test", EVIDENCE_RUNS)
        vc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vc)
        self.assertEqual(rect_resistance_si(50e-6, 30e-6, 1e-3, 0.01, nmax=201), vc.rect_resistance_si(50e-6, 30e-6, 1e-3, 0.01))

    def test_square_duct_fRe(self):
        r = simulate(rect(channel_width_um=80, channel_height_um=80, channels=1, length_mm=20, viscosity_mpas=1.0))
        fre = 2 * r["resistance_pa_s_m3"] * (80e-6) ** 4 / (1e-3 * 0.02)
        self.assertAlmostEqual(fre, 56.908, delta=56.908 * 1e-4)

    def test_aspect_ratio_symmetry_and_parallel_plate_limit(self):
        a = simulate(rect(channel_width_um=200, channel_height_um=20))["resistance_pa_s_m3"]
        b = simulate(rect(channel_width_um=20, channel_height_um=200))["resistance_pa_s_m3"]
        self.assertAlmostEqual(a / b, 1, places=12)
        r = simulate(rect(channel_width_um=2000, channel_height_um=5, channels=1))
        plate = 12 * 1.2e-3 * 0.01 / (2000e-6 * (5e-6) ** 3)
        self.assertAlmostEqual(r["resistance_pa_s_m3"] / plate * (1 - 0.630 * 5 / 2000), 1, delta=1e-5)

    def test_flow_shear_reynolds_consistent(self):
        c = rect(channel_width_um=120, channel_height_um=40)
        r = simulate(c)
        w, h, L = 120e-6, 40e-6, 0.01
        q_si = r["baseline_flow_ul_min"] / 6e10
        self.assertAlmostEqual(q_si * r["resistance_pa_s_m3"] / c.pressure_pa, 1, places=12)  # ΔP = Q·R
        d_h = 2 * w * h / (w + h)
        self.assertAlmostEqual(r["wall_shear_pa"], c.pressure_pa * d_h / (4 * L), places=12)
        self.assertAlmostEqual(r["reynolds_number"], 1000 * q_si / (w * h * c.channels) * d_h / 1.2e-3, places=12)
        v = derive_visualization({**r, "id": "x", "created_at": "2026-01-01T00:00:00Z"})
        RunVisualization.model_validate(v)
        SimulationRun.model_validate({**r, "id": "x", "created_at": "2026-01-01T00:00:00Z"})
        self.assertAlmostEqual(v["frames"][0]["wall_shear_pa"] / r["wall_shear_pa"], 1, places=12)
        self.assertTrue(any(n.startswith("Rectangular channels:") for n in v["notes"]))

    def test_narrowing_scales_both_sides(self):
        c = rect(channel_width_um=100, channel_height_um=50, narrowing_pct=20, occlusion_pct=0)
        arms = {a["arm"]: a["mean_flow_ul_min"] for a in simulate(c)["arms"]}
        # same aspect ratio, size × 0.8 → resistance × 0.8⁻⁴ → flow × 0.8⁴
        self.assertAlmostEqual(arms["F0V1"] / arms["F0V0"], 0.8 ** 4, places=12)

    def test_stored_record_equals_api_response_for_every_mode(self):
        # The JSON report serves the stored dict; /api/runs/{id} serves it through SimulationRun. They must match.
        for cfg in ({}, {"use_fahraeus_lindqvist": True, "viscosity_mpas": 1.2}, {"cross_section": "rectangular"}):
            r = {**simulate(ExperimentInput(**cfg)), "id": "00000000-0000-0000-0000-000000000000", "created_at": "2026-01-01T00:00:00Z"}
            self.assertEqual(json.loads(SimulationRun.model_validate(r).model_dump_json()), json.loads(json.dumps(r)), cfg)

    def test_fahraeus_lindqvist_not_available_for_rectangular(self):
        with self.assertRaises(ValidationError):
            ExperimentInput(cross_section="rectangular", use_fahraeus_lindqvist=True, viscosity_mpas=1.2)
        with self.assertRaises(ValidationError):
            ExperimentInput(cross_section="oval")


if __name__ == "__main__":
    unittest.main()
