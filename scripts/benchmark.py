"""Reproducible benchmark snapshot: model metrics, validation suite, engine outputs, environment.

    .venv\\Scripts\\python.exe scripts\\benchmark.py benchmarks\\v4_baseline.json

Everything that could be random is seeded: the training pipeline uses its own fixed seeds
(SEED=42 for models and the test split, 17 for development CV), the validation suite uses fixed
seeds, and every engine configuration below sets `seed` explicitly. The model is trained into a
temporary directory so running the benchmark never touches the stored model artefacts.
"""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "artifacts" / "api-server"
sys.path.insert(0, str(API))

import numpy as np  # noqa: E402

BENCHMARK_VERSION = 2

# Engine configurations recorded in full. Only fields that exist in every engine version are set, so
# the same list can be replayed against the baseline and later engines (regression check at 1e-9).
ENGINE_CONFIGS = {
    "defaults": {},
    "high_offset_long_wait": {"seed": 7, "offset_pct": -80, "regulated_wait_s": 12, "equalization_s": 9,
                              "dead_volume_ul": 1.5, "duration_s": 120},
    "narrow_viscous": {"seed": 123, "radius_um": 8, "viscosity_mpas": 4.5, "channels": 3, "length_mm": 55,
                       "narrowing_pct": 60, "occlusion_pct": 70, "replicates": 20, "radius_cv_pct": 10},
    "wide_fast_rescue": {"seed": 2026, "radius_um": 90, "pressure_pa": 9000, "viscosity_mpas": 0.6,
                         "rescue_fraction": 0.7, "permeability_um_s": 0.5, "injury_permeability_ratio": 12},
}


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip()


def environment() -> dict:
    import pandas
    import pydantic
    import rdkit
    import scipy
    import sklearn
    from research.dataset import DATASET_PATH
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "numpy": np.__version__, "scipy": scipy.__version__, "pandas": pandas.__version__,
        "scikit_learn": sklearn.__version__, "rdkit": rdkit.__version__, "pydantic": pydantic.__version__,
        "dataset_path": str(DATASET_PATH.relative_to(ROOT)).replace("\\", "/"),
        "dataset_sha256": hashlib.sha256(DATASET_PATH.read_bytes()).hexdigest(),
        "git_commit": _git("rev-parse", "HEAD"),
        "git_dirty_paths": [ln for ln in _git("status", "--porcelain").splitlines() if ln],
    }


def model_section() -> dict:
    from research import training
    original = training.MODELS_DIR
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory(dir=API, prefix=".benchmark-models-") as tmp:  # must sit under SERVICE_ROOT
        training.MODELS_DIR = Path(tmp)
        try:
            result = training.train_model(force_refresh=False)
        finally:
            training.MODELS_DIR = original
    m = result["metrics"]
    return {
        "wall_s": round(time.perf_counter() - t0, 2),
        "model_version": result["model_version"],
        "seeds": {"SEED": training.SEED, "development_cv_seed": result["manifest"]["configuration"]["development_cv_seed"]},
        "candidate_algorithms": result["manifest"]["configuration"]["candidate_algorithms"],
        "selected_algorithm": m["selected_algorithm"],
        "reliability_gate": {
            "eligible_for_reliable_prediction": m["eligible_for_reliable_prediction"],
            "reliability_decision": m["reliability_decision"],
            "calibrated_probability_available": m["calibrated_probability_available"],
            "test_set_was_used_for_model_selection_or_threshold_tuning":
                m["test_set_was_used_for_model_selection_or_threshold_tuning"],
        },
        "metrics": m,
    }


def validation_section() -> dict:
    from validation.suite import run_suite
    t0 = time.perf_counter()
    s = run_suite()
    wall = time.perf_counter() - t0
    return {
        "wall_s": round(wall, 2),
        "suite_version": s["suite_version"],
        "engine_versions": s["engine_versions"],
        "verdicts": s["verdicts"],
        "checks": [{"category": r["category"], "group": r["group"], "check": r["check"], "metric": r["metric"],
                    "value": r["value"], "tolerance": r["tolerance"], "pass": r["pass"]} for r in s["results"]],
    }


def engine_section() -> dict:
    from simulation.config import ExperimentInput
    from simulation.engine import simulate
    from vascular.contracts import VascularSolveInput
    from vascular.graph import build_default_network
    from vascular.solver import solve_network
    runs = {name: simulate(ExperimentInput(**cfg)) for name, cfg in ENGINE_CONFIGS.items()}
    return {
        "configs": ENGINE_CONFIGS,
        "simulate": runs,
        "vascular_default": solve_network(build_default_network(), VascularSolveInput()).model_dump(mode="json"),
    }


def main(out: Path, skip_model: bool = False) -> None:
    started = datetime.now(timezone.utc)
    doc = {"benchmark_version": BENCHMARK_VERSION, "generated_at_utc": started.isoformat(timespec="seconds"),
           "environment": environment()}
    doc["engine"] = engine_section()
    doc["validation"] = validation_section()
    if not skip_model:
        doc["model"] = model_section()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    v = doc["validation"]["verdicts"]
    print(f"wrote {out}")
    print({k: x["status"] for k, x in v.items()})
    if "model" in doc:
        mm = doc["model"]
        print(mm["selected_algorithm"], "test PR-AUC", mm["metrics"]["test_metrics"]["pr_auc_average_precision"],
              "gate eligible:", mm["reliability_gate"]["eligible_for_reliable_prediction"])


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    main(Path(args[0]) if args else ROOT / "benchmarks" / "v4_baseline.json", skip_model="--skip-model" in sys.argv)
