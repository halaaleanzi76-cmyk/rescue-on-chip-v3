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
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "artifacts" / "api-server"))

from validation.regression import compare  # noqa: E402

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
