"""Tests for category B (evidence-derived) and the validation-result cache."""
import json
import unittest
from pathlib import Path

from validation import empirical


class EmpiricalCategoryB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = empirical.empirical_validation()

    def test_numbers_come_from_the_evidence_files(self):
        s1 = json.loads((empirical.OUTPUTS / "S1_poiseuille1846" / "S1_results.json").read_text(encoding="utf-8"))
        s2 = json.loads((empirical.OUTPUTS / "S2_buker2026" / "S2_results.json").read_text(encoding="utf-8"))
        st = {s["id"]: s for s in self.b["studies"]}
        t1 = {t["id"]: t for t in st["S1"]["tests"]}
        self.assertEqual(t1["S1-a"]["errors_rel"], [p["rel_error"] for p in s1["S1a_tubeA"]["points"]])
        self.assertEqual(t1["S1-a"]["tolerance_rel"], s1["U_k2"])
        self.assertEqual(t1["S1-c"]["max_abs_rel"], s1["S1c_K_of_T"]["stats"]["max_abs"])
        m1 = next(t for t in st["S2"]["tests"] if t["compared"] == "M1_hydraulic_diameter")
        self.assertEqual(m1["systems"]["MIC"]["rel_error"], s2["systems"]["MIC"]["mappings"]["M1_hydraulic_diameter"]["rel_error"])
        self.assertEqual(m1["verdict"], s2["verdict_M1_hydraulic_diameter"])

    def test_stated_verdicts_agree_with_their_own_numbers(self):
        for study in self.b["studies"]:
            for t in study["tests"]:
                self.assertEqual(t["verdict"], t["verdict_rederived"], t["id"])
        self.assertTrue(self.b["verdicts_consistent_with_numbers"])
        self.assertTrue(self.b["integrity"]["ok"], self.b["integrity"])

    def test_category_rule_is_all_studies_pass(self):
        passed = sum(s["verdict"] == "PASS" for s in self.b["studies"])
        self.assertEqual(self.b["passed"], passed)
        self.assertEqual(self.b["status"], "PASS" if passed == self.b["total"] else "FAIL")

    def test_failure_cause_is_model_form_with_square_duct_fRe_from_verification_file(self):
        s2 = next(s for s in self.b["studies"] if s["id"] == "S2")
        fc = s2["failure_cause"]
        self.assertEqual(fc["kind"], "model_form_limitation")
        self.assertFalse(fc["numerical_bug"])
        self.assertAlmostEqual(fc["fRe_square_duct"], 56.908, delta=0.01)  # Shah & London square-duct value
        self.assertLess(fc["fRe_square_duct"], fc["fRe_circle"])

    def test_posthoc_analyses_are_listed_but_never_counted(self):
        for ph in self.b["posthoc"]:
            self.assertFalse(ph["preregistered"])
            self.assertFalse(ph["counts_toward_B"])
            self.assertEqual(ph["verdict"], ph["verdict_rederived"])
        # Study verdicts come only from their pre-registered tests.
        for st in self.b["studies"]:
            self.assertEqual(st["verdict"], "PASS" if all(t["verdict"] == "PASS" for t in st["tests"]) else "FAIL")

    def test_verification_is_not_counted_as_validation(self):
        self.assertFalse(self.b["supporting_verification"]["counts_toward_B"])
        self.assertEqual(self.b["total"], len(self.b["studies"]))


class ValidationCache(unittest.TestCase):
    def setUp(self):
        import os
        import tempfile
        from validation import cache
        self.cache = cache
        self.tmp = tempfile.TemporaryDirectory()
        self._env = os.environ.get("RESCUE_VALIDATION_CACHE_DIR")
        os.environ["RESCUE_VALIDATION_CACHE_DIR"] = self.tmp.name
        cache._memory.clear()
        cache._loaded_code = None
        self.calls = 0
        self.extra = Path(self.tmp.name) / "engine_source.py"
        self.extra.write_text("x = 1\n")
        self._files = cache._files
        cache._files = lambda: self._files() + [self.extra]

    def tearDown(self):
        import os
        self.cache._files = self._files
        self.cache._memory.clear()
        self.cache._loaded_code = None
        if self._env is None:
            os.environ.pop("RESCUE_VALIDATION_CACHE_DIR", None)
        else:
            os.environ["RESCUE_VALIDATION_CACHE_DIR"] = self._env
        self.tmp.cleanup()

    def runner(self):
        self.calls += 1
        return {"generated_at_utc": f"run-{self.calls}", "results": []}

    def test_hit_miss_fresh_and_invalidation(self):
        a = self.cache.validation_result(runner=self.runner)
        self.assertFalse(a["cache"]["served_from_cache"])
        self.assertEqual(a["cache"]["executed_at_utc"], "run-1")
        b = self.cache.validation_result(runner=self.runner)
        self.assertTrue(b["cache"]["served_from_cache"])
        self.assertEqual((self.calls, b["generated_at_utc"]), (1, "run-1"))
        self.cache._memory.clear()  # survives a restart: served from disk
        self.assertTrue(self.cache.validation_result(runner=self.runner)["cache"]["served_from_cache"])
        c = self.cache.validation_result(fresh=True, runner=self.runner)
        self.assertEqual((self.calls, c["cache"]["served_from_cache"]), (2, False))
        self.extra.write_text("x = 2\n")  # a source change voids the cache
        d = self.cache.validation_result(runner=self.runner)
        self.assertEqual((self.calls, d["cache"]["served_from_cache"]), (3, False))
        self.assertNotEqual(d["cache"]["fingerprint"], c["cache"]["fingerprint"])
        # The running process still holds the old code: its result must never be cached under the new key.
        self.assertFalse(d["cache"]["fingerprint_inputs"]["loaded_code_matches_disk"])
        self.cache.validation_result(runner=self.runner)
        self.assertEqual(self.calls, 4)
        self.assertFalse((Path(self.tmp.name) / f"{d['cache']['fingerprint']}.json").exists())
        self.cache._loaded_code = None  # restart: the new code is loaded
        self.cache.validation_result(runner=self.runner)
        e = self.cache.validation_result(runner=self.runner)
        self.assertEqual((self.calls, e["cache"]["served_from_cache"]), (5, True))
        self.assertEqual(len(list(Path(self.tmp.name).glob("*.json"))), 1)

    def test_evidence_change_voids_the_cache(self):
        ev = Path(self.tmp.name) / "evidence.csv"
        ev.write_text("{}")
        files = self.cache._files
        self.cache._files = lambda: files() + [ev]
        self.cache.validation_result(runner=self.runner)
        ev.write_text('{"changed": 1}')
        out = self.cache.validation_result(runner=self.runner)
        self.assertEqual((self.calls, out["cache"]["served_from_cache"]), (2, False))
        self.assertTrue(self.cache.validation_result(runner=self.runner)["cache"]["served_from_cache"])

    def test_file_with_other_fingerprint_is_never_served(self):
        fp = self.cache.fingerprint()["sha256"]
        (Path(self.tmp.name) / f"{fp}.json").write_text(json.dumps({"cache": {"fingerprint": "0" * 64}, "tampered": True}))
        out = self.cache.validation_result(runner=self.runner)
        self.assertEqual(self.calls, 1)
        self.assertNotIn("tampered", out)

    def test_line_endings_do_not_change_the_fingerprint(self):
        a = self.cache.fingerprint()["sha256"]
        self.extra.write_bytes(b"x = 1\r\n")
        self.assertEqual(a, self.cache.fingerprint()["sha256"])


class RegressionCategoryR(unittest.TestCase):
    """R compares with the stored previous build: numbers to 1e-9, every text and flag exactly; the library
    versions stamped into each run are environment, reported but not counted as an engine change."""

    @classmethod
    def setUpClass(cls):
        from validation import regression
        cls.regression = regression
        cls.base = json.loads(regression.BASELINE.read_text(encoding="utf-8"))

    def compare_with(self, mutate):
        import copy
        import tempfile
        doc = copy.deepcopy(self.base)
        mutate(doc["engine"]["simulate"]["defaults"])
        with tempfile.TemporaryDirectory(dir=self.regression.ROOT) as tmp:
            path = Path(tmp) / "baseline.json"
            path.write_text(json.dumps(doc), encoding="utf-8")
            return self.regression.compare(path)

    def test_unchanged_baseline_passes(self):
        out = self.compare_with(lambda run: None)
        self.assertTrue(out["pass"])
        self.assertEqual(out["max_rel"], 0.0)

    def test_number_beyond_tolerance_fails(self):
        def bump(run):
            run["baseline_flow_ul_min"] *= 1 + 2e-9
        out = self.compare_with(bump)
        self.assertFalse(out["pass"])
        self.assertGreater(out["max_rel"], 1e-9)

    def test_changed_text_or_missing_output_fails(self):
        def edit(run):
            run["assumptions"][1] = run["assumptions"][1] + " (edited)"
        self.assertFalse(self.compare_with(edit)["pass"])
        def extra(run):
            run["a_field_the_engine_no_longer_returns"] = 1.0
        out = self.compare_with(extra)
        self.assertFalse(out["pass"])
        self.assertTrue(out["missing"])

    def test_library_version_strings_are_environment_not_failure(self):
        def other_libs(run):
            run["software"] = {"numpy": "0.0.0", "scipy": "0.0.0", "pandas": "0.0.0"}
        out = self.compare_with(other_libs)
        self.assertTrue(out["pass"])
        self.assertIn("software (environment)", out["expected_to_differ"])


if __name__ == "__main__":
    unittest.main()
