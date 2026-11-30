"""Fingerprint-keyed cache for the validation suite.

The suite takes several seconds, so its result is cached, but only for exactly the code and evidence
that produced it. The key is a SHA-256 over the engine versions, the suite version, the numerical
library versions, and the bytes of every source file of the engines and the suite, plus the evidence
files category B reads. If any of these changes, the key changes, and the old result can never be
served again: it is recomputed on the next request. "Re-run all tests now" (fresh=True) always executes.

Results are stored under .runtime/ (git-ignored), so a cached file is always a result this server
executed itself, never a pre-recorded file shipped with the code.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

API = Path(__file__).resolve().parents[1]
ROOT = API.parents[1]
EVIDENCE = ROOT / "REAL_WORLD_VALIDATION_EVIDENCE"
SOURCE_PACKAGES = ("simulation", "validation", "vascular")
# Evidence read by category B, plus the shared duct-resistance code the engine loads from the evidence runs.
EVIDENCE_GLOBS = ("outputs/SHA256SUMS.txt", "outputs/*/*.json", "sources/extracted/*", "runs/validation_common.py")
# The engine-regression check compares against this snapshot.
EXTRA_FILES = (ROOT / "benchmarks" / "v4_baseline.json",)
_lock = threading.Lock()
_memory: dict[str, dict] = {}
_loaded_code: str | None = None  # hash of the engine/suite source as this process loaded it


def cache_dir() -> Path:
    return Path(os.environ.get("RESCUE_VALIDATION_CACHE_DIR", ROOT / ".runtime" / "validation-cache"))


def _files() -> list[Path]:
    files = [p for pkg in SOURCE_PACKAGES for p in (API / pkg).rglob("*.py") if "__pycache__" not in p.parts]
    files += [p for g in EVIDENCE_GLOBS for p in EVIDENCE.glob(g) if p.is_file()]
    files += [p for p in EXTRA_FILES if p.is_file()]
    return sorted(set(files))


def _hash_files(files: list[Path]) -> str:
    h = hashlib.sha256()
    for p in files:
        h.update((p.relative_to(ROOT).as_posix() if p.is_relative_to(ROOT) else p.name).encode() + b"\0")
        # Text files are hashed with normalised line endings, so a git checkout with CRLF and one with LF agree.
        h.update(p.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()


def fingerprint() -> dict:
    """Fingerprint of the code and evidence. `loaded_code_matches_disk` is False when the source files
    changed after this process imported them: the running code is then older than the files on disk."""
    global _loaded_code
    import numpy
    import scipy
    from simulation.engine import MODEL_VERSION
    from validation.suite import SUITE_VERSION
    from vascular.solver import MODEL_VERSION as VASC_VERSION
    versions = {"switching_engine": MODEL_VERSION, "vascular_engine": VASC_VERSION, "suite": SUITE_VERSION,
                "python": platform.python_version(), "numpy": numpy.__version__, "scipy": scipy.__version__}
    files = _files()
    code = _hash_files([p for p in files if p.suffix == ".py"])
    if _loaded_code is None:  # first call: the suite and engines have just been imported (above)
        _loaded_code = code
    evidence = _hash_files([p for p in files if p.suffix != ".py"])
    h = hashlib.sha256(json.dumps(versions, sort_keys=True).encode() + code.encode() + evidence.encode())
    return {"sha256": h.hexdigest(), "versions": versions, "files_hashed": len(files),
            "loaded_code_matches_disk": code == _loaded_code}


def _load(fp: str) -> dict | None:
    path = cache_dir() / f"{fp}.json"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if doc.get("cache", {}).get("fingerprint") == fp else None


def _store(fp: str, doc: dict) -> None:
    d = cache_dir()
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.json"):  # one live entry: anything else belongs to code that no longer runs here
        if old.stem != fp:
            old.unlink(missing_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=d, suffix=".tmp", delete=False, encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
        tmp = Path(f.name)
    tmp.replace(d / f"{fp}.json")


def validation_result(fresh: bool = False, runner=None) -> dict:
    """Cached suite result for the current fingerprint; executes the suite when needed or when fresh=True."""
    if runner is None:
        from validation.suite import run_suite as runner
    with _lock:
        fpd = fingerprint()
        fp = fpd["sha256"]
        current = fpd["loaded_code_matches_disk"]
        # Code on disk newer than the running code: execute, but never cache (the result would be filed
        # under a fingerprint whose code did not produce it). A restart picks up the new code.
        doc = None if (fresh or not current) else (_memory.get(fp) or _load(fp))
        served_from_cache = doc is not None
        if doc is None:
            doc = runner()
            doc["cache"] = {"fingerprint": fp, "fingerprint_inputs": fpd,
                            "executed_at_utc": doc.get("generated_at_utc"), "executed_by": "this server"}
            if current:
                _store(fp, doc)
                _memory.clear()
                _memory[fp] = doc
        out = dict(doc)
        out["cache"] = {**doc["cache"], "served_from_cache": served_from_cache,
                        "served_at_utc": datetime.now(timezone.utc).isoformat()}
        return out
