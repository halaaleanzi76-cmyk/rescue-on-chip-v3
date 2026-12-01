"""Engine regression against a stored benchmark snapshot (benchmarks/v4_baseline.json).

Every numeric leaf of simulate() for the stored configurations, and of the default vascular solve, is
compared. Fields expected to change with a version bump (model_version, fingerprint, config with new
input defaults) are reported separately, never hidden; keys only in the new output are listed as additions.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / "benchmarks" / "v4_baseline.json"

TOL = 1e-9
# Libraries whose versions determine the compared outputs (pandas' version string is part of every run).
ENVIRONMENT_KEYS = ("python", "numpy", "scipy", "pandas")


def current_environment() -> dict:
    import platform

    import numpy
    import pandas
    import scipy
    return {"python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__,
            "pandas": pandas.__version__, "platform": platform.system()}
EXPECTED_TO_DIFFER = ("model_version", "fingerprint", "config")
# Library versions the engine stamps into each run: environment, reported in the environment comparison,
# not engine output. Everything else (every number, string and flag) must match.
ENVIRONMENT_FIELDS = ("software",)


def _walk(old, new, path, out):
    if isinstance(old, dict):
        if not isinstance(new, dict):
            out["missing"].append(path)
            return
        for k in old:
            if k not in new:
                out["missing"].append(f"{path}.{k}")
            else:
                _walk(old[k], new[k], f"{path}.{k}", out)
        out["added"].extend(f"{path}.{k}" for k in new if k not in old)
    elif isinstance(old, list):
        if not isinstance(new, list) or len(new) != len(old):
            out["missing"].append(f"{path} (length {len(old)} -> {len(new) if isinstance(new, list) else type(new).__name__})")
            return
        for i, (a, b) in enumerate(zip(old, new)):
            _walk(a, b, f"{path}[{i}]", out)
    elif isinstance(old, bool) or old is None or isinstance(old, str):
        out["compared_other"] += 1
        if old != new:
            out["changed_other"].append(f"{path}: {old!r} -> {new!r}")
    elif isinstance(old, (int, float)):
        out["compared_numbers"] += 1
        if not isinstance(new, (int, float)) or isinstance(new, bool):
            out["missing"].append(path)
            return
        a = abs(new - old)
        r = a / max(abs(old), 1e-300) if a else 0.0
        if math.isnan(r):
            r = math.inf
        if r > out["max_rel"]:
            out["max_rel"], out["max_rel_at"] = r, path
        out["max_abs"] = max(out["max_abs"], a)
        out["bit_identical"] += a == 0


def compare(baseline_path: Path = BASELINE) -> dict:
    from simulation.config import ExperimentInput
    from simulation.engine import MODEL_VERSION, simulate
    from vascular.contracts import VascularSolveInput
    from vascular.graph import build_default_network
    from vascular.solver import solve_network
    doc = json.loads(baseline_path.read_text(encoding="utf-8"))
    base = doc["engine"]
    env_base = doc.get("environment", {})
    env_now = current_environment()
    out = {"baseline": str(baseline_path.relative_to(ROOT)).replace("\\", "/"), "model_version_now": MODEL_VERSION,
           # Shown on the validation page so that a library or platform mismatch is visible, not silent.
           "baseline_environment": {**{k: env_base.get(k) for k in ENVIRONMENT_KEYS},
                                    "platform": (env_base.get("platform") or "").split("-")[0] or None},
           "current_environment": env_now,
           "environment_mismatches": [k for k in ENVIRONMENT_KEYS if env_base.get(k) != env_now[k]]
                                     + (["platform"] if (env_base.get("platform") or "").split("-")[0] != env_now["platform"] else []),
           "tolerance_rel": TOL, "compared_numbers": 0, "compared_other": 0, "bit_identical": 0, "max_rel": 0.0,
           "max_rel_at": None, "max_abs": 0.0, "missing": [], "added": [], "changed_other": [], "expected_to_differ": {}}
    for name, cfg in base["configs"].items():
        old = base["simulate"][name]
        new = simulate(ExperimentInput(**cfg))
        if old.get("software") != new.get("software"):
            out["expected_to_differ"].setdefault("software (environment)", []).append(name)
        for k in EXPECTED_TO_DIFFER:
            if old.get(k) != new.get(k):
                out["expected_to_differ"].setdefault(k, []).append(name)
        skip = EXPECTED_TO_DIFFER + ENVIRONMENT_FIELDS
        _walk({k: v for k, v in old.items() if k not in skip},
              {k: v for k, v in new.items() if k not in skip}, f"simulate[{name}]", out)
        # config: every baseline key must be unchanged; new keys must be the new options at their defaults
        _walk(old["config"], new["config"], f"simulate[{name}].config", out)
    _walk(base["vascular_default"], solve_network(build_default_network(), VascularSolveInput()).model_dump(mode="json"),
          "vascular_default", out)
    out["environment_matches"] = not out["environment_mismatches"]
    out["pass"] = out["max_rel"] <= TOL and not out["missing"] and not out["changed_other"]
    return out
