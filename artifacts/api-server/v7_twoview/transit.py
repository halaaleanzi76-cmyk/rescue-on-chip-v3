"""V7: tissue-transit markers for every AmTICIS run, computed label-blind (docs/v7/00_V7_PREREGISTRATION.md).

Uses the existing v6_onesided.noreflow curves/markers code unchanged. Writes one JSON line per run (no grade field).
Resumable: runs already in the output file are skipped.

    python -m v7_twoview.transit
"""
from __future__ import annotations

import gc
import gzip
import json
import zipfile
from pathlib import Path

from v6_onesided import features as F
from v6_onesided import noreflow as N

EV = Path(__file__).resolve().parents[3] / "docs" / "v7" / "evidence"
OUT = EV / "transit_features.jsonl"
KEYS = ["transit_delay", "washout_ratio", "width_ratio", "stasis", "retention",
        "tissue_decay_censored", "arterial_decay_censored"]


def main() -> None:
    EV.mkdir(parents=True, exist_ok=True)
    done = set()
    if OUT.exists():
        # a run that failed only for lack of memory (machine state, not the run) is retried; the last line per run wins
        rows = [json.loads(l) for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip()]
        done = {r["file"] for r in rows if r["status"] == "ok" or "MemoryError" not in r.get("error", "")}
    names = F.runs("dev") + F.runs("test")
    z = zipfile.ZipFile(F.ZIP)
    with OUT.open("a", encoding="utf-8") as fh:
        for i, n in enumerate(names):
            if n in done:
                continue
            m = F.NAME.search(n)
            rec = {"file": n, "case": m.group(1), "view": m.group(3), "phase": m.group(4)}
            try:
                with z.open(n) as f:
                    frames = F.read_nifti(gzip.decompress(f.read()))
                a, p, info = N.curves(frames)
                mk = N.markers(a, p)
                rec.update({k: float(mk[k]) for k in KEYS}, status="ok")
            except Exception as e:                       # noqa: BLE001 - recorded, imputed later
                rec.update(status="failed", error=f"{type(e).__name__}: {e}")
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            frames = None
            gc.collect()
            if (i + 1) % 25 == 0:
                print(i + 1, "/", len(names), flush=True)
    print("done")


if __name__ == "__main__":
    main()
