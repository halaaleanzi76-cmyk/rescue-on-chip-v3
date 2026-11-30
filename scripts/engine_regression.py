"""Replay the engine configurations stored in a benchmark file and compare every output with it.

    .venv\\Scripts\\python.exe scripts\\engine_regression.py [benchmarks\\v4_baseline.json] [--json out.json]

Every numeric leaf of simulate() and of the default vascular solve is compared (relative deviation
|new - old| / max(|old|, 1e-300); absolute deviation also reported). Fields that are expected to
differ after a version bump are reported separately, not hidden: `model_version`, `fingerprint`
(it hashes the version and the config) and `config` (new input fields with their defaults).
Keys present only in the new output are listed as additions. Exit code 1 if any compared value
deviates by more than 1e-9 (relative) or any value is missing.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "artifacts" / "api-server"))

TOL = 1e-9
EXPECTED_TO_DIFFER = ("model_version", "fingerprint", "config")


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


def compare(baseline_path: Path) -> dict:
    from simulation.config import ExperimentInput
    from simulation.engine import MODEL_VERSION, simulate
    from vascular.contracts import VascularSolveInput
    from vascular.graph import build_default_network
    from vascular.solver import solve_network
    base = json.loads(baseline_path.read_text(encoding="utf-8"))["engine"]
    out = {"baseline": str(baseline_path.relative_to(ROOT)).replace("\\", "/"), "model_version_now": MODEL_VERSION,
           "tolerance_rel": TOL, "compared_numbers": 0, "compared_other": 0, "bit_identical": 0, "max_rel": 0.0,
           "max_rel_at": None, "max_abs": 0.0, "missing": [], "added": [], "changed_other": [], "expected_to_differ": {}}
    for name, cfg in base["configs"].items():
        old = base["simulate"][name]
        new = simulate(ExperimentInput(**cfg))
        for k in EXPECTED_TO_DIFFER:
            if old.get(k) != new.get(k):
                out["expected_to_differ"].setdefault(k, []).append(name)
        _walk({k: v for k, v in old.items() if k not in EXPECTED_TO_DIFFER},
              {k: v for k, v in new.items() if k not in EXPECTED_TO_DIFFER}, f"simulate[{name}]", out)
        # config: every baseline key must be unchanged; new keys must be the new options at their defaults
        _walk(old["config"], new["config"], f"simulate[{name}].config", out)
    _walk(base["vascular_default"], solve_network(build_default_network(), VascularSolveInput()).model_dump(mode="json"),
          "vascular_default", out)
    out["pass"] = out["max_rel"] <= TOL and not out["missing"] and not out["changed_other"]
    return out


if __name__ == "__main__":
    argv = sys.argv[1:]
    json_out = argv[argv.index("--json") + 1] if "--json" in argv else None
    args = [a for a in argv if not a.startswith("--") and a != json_out]
    res = compare(Path(args[0]) if args else ROOT / "benchmarks" / "v4_baseline.json")
    if json_out:
        Path(json_out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    added = res.pop("added")
    print(json.dumps({**res, "added": sorted(set(a.split("]", 1)[-1] for a in added))}, indent=1))
    sys.exit(0 if res["pass"] else 1)
