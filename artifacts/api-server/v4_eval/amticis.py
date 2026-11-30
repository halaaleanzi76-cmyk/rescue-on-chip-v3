"""AmTICIS real-data plausibility study (pre-registered: docs/v4/AMTICIS_PREREGISTRATION.md, amendments 1-2).

Runs the FROZEN v4 pipeline (config v4-frozen-3, SHA checked) once on every run in AmTICIS.zip, reading each member
directly from the zip (no extraction), then computes the pre-registered statistics.

    python -m v4_eval.amticis run     <path/to/AmTICIS.zip>     # resumable, writes evidence/amticis_runs.jsonl
    python -m v4_eval.amticis analyze                           # writes evidence/amticis_results.json
"""
import gzip
import hashlib
import json
import re
import struct
import sys
import time
import zipfile
from pathlib import Path

import numpy as np

from v4 import analyze, io_seq, tpai

ROOT = Path(__file__).resolve().parents[3]
EV = ROOT / "docs" / "v4" / "evidence"
RUNS = EV / "amticis_runs.jsonl"
OUT = EV / "amticis_results.json"
FROZEN_SHA = "cf5dea4c2a4922affe51c561d3b77410a39fb43f4dca626a2824c05ef34455ac"
FPS = 4.0                                   # amendment 1, item 2 (V4 built-in default for undated sequences)
NAME = re.compile(r"(\d{4})_(T[0-3][ABC]?)_([CS])(?:#(before|after))?_anon\.nii\.gz$")
POOR, GOOD = {"T0", "T1", "T2A"}, {"T2B", "T2C", "T3"}


def read_nifti(raw: bytes) -> np.ndarray:
    """Minimal NIfTI-1 reader -> (T, H, W) float64, frames transposed (amendment 2)."""
    if struct.unpack("<i", raw[:4])[0] != 348:
        raise io_seq.InputError("not a little-endian NIfTI-1 file")
    dim = struct.unpack("<8h", raw[40:56]); dt = struct.unpack("<h", raw[70:72])[0]
    vo = int(struct.unpack("<f", raw[108:112])[0])
    slope, inter = struct.unpack("<2f", raw[112:120])
    dtm = {2: np.uint8, 4: np.int16, 8: np.int32, 16: np.float32, 64: np.float64, 256: np.int8, 512: np.uint16}[dt]
    if dim[0] != 3:
        raise io_seq.InputError(f"unexpected NIfTI rank {dim[0]}")
    n = dim[1] * dim[2] * dim[3]
    a = np.frombuffer(raw, dtype=dtm, count=n, offset=vo).reshape(dim[3], dim[2], dim[1]).astype(np.float64)
    if slope not in (0.0, 1.0):
        a = a * slope + inter
    # C-order array is (z, y, x=time): frame t = a[:, :, t]; transposed for frontal orientation
    return np.ascontiguousarray(np.transpose(a, (2, 1, 0)))


def cmd_run(zpath: str):
    cfg = tpai.load_config()
    sha = hashlib.sha256(tpai.CONFIG.read_bytes()).hexdigest()
    assert sha == FROZEN_SHA, f"config is not v4-frozen-3 ({sha})"
    done = set()
    if RUNS.exists():
        done = {json.loads(l)["file"] for l in RUNS.read_text(encoding="utf-8").splitlines() if l.strip()}
    z = zipfile.ZipFile(zpath)
    members = sorted(m for m in z.namelist() if m.endswith(".nii.gz"))
    print(f"{len(members)} runs, {len(done)} already done", flush=True)
    with RUNS.open("a", encoding="utf-8") as fo:
        for i, m in enumerate(members):
            if m in done:
                continue
            mt = NAME.search(m)
            rec = {"file": m, "case": mt and mt.group(1), "grade": mt and mt.group(2), "view": mt and mt.group(3),
                   "phase": mt and mt.group(4)}
            t0 = time.perf_counter()
            try:
                frames = read_nifti(gzip.decompress(z.read(m)))
                seq = io_seq.Sequence(frames, np.arange(len(frames)) / FPS, "nifti",
                                      {"frames": len(frames), "presubtracted": True},
                                      ["No frame rate supplied for the image sequence; 4 frames/s assumed."])
                o, _ = analyze.run(seq, None, cfg)
                rec.update({k: o[k] for k in ("outcome", "color", "headline", "tpai", "reliability", "abstain_reasons",
                                              "warnings", "simple_metrics", "ood_distance", "affected_territory")})
                rec["shape"] = list(frames.shape); rec["quality"] = o.get("quality")
                del frames, seq, o
            except Exception as e:                       # unreadable files are counted, not hidden
                rec.update({"outcome": "UNREADABLE", "error": f"{type(e).__name__}: {e}"})
            rec["seconds"] = round(time.perf_counter() - t0, 2)
            fo.write(json.dumps(rec, default=float) + "\n"); fo.flush()
            print(i, m, rec["outcome"], rec["seconds"], flush=True)


def auroc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, int)
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return None
    gt = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
    return float(gt / (len(pos) * len(neg)))


def boot(s, y, cl, n=2000, seed=1):
    rng = np.random.default_rng(seed); s, y, cl = np.asarray(s, float), np.asarray(y), np.asarray(cl)
    ids = np.unique(cl); idx = {c: np.flatnonzero(cl == c) for c in ids}; v = []
    for _ in range(n):
        take = np.concatenate([idx[c] for c in rng.choice(ids, len(ids))])
        a = auroc(s[take], y[take])
        if a is not None:
            v.append(a)
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if v else None


def cluster_ids(recs):
    """Amendment 4: before -> middle -> after consecutive case numbers form one patient cluster."""
    ph = {int(r["case"]): r["phase"] for r in recs if r["case"]}
    out = {}
    for r in recs:
        c = int(r["case"]) if r["case"] else -1
        while ph.get(c) in ("middle", "after") and ph.get(c - 1) in ("before", "middle"):
            c -= 1
        out[r["file"]] = c
    return out


def score_block(recs, key):
    rows = [r for r in recs if r["outcome"] in ("POSITIVE", "NEGATIVE") and r["grade"] in POOR | GOOD]
    if key == "tpai":
        rows = [r for r in rows if r.get("tpai") is not None]; s = [r["tpai"] for r in rows]
    else:
        rows = [r for r in rows if (r.get("simple_metrics") or {}).get(key) is not None]
        s = [r["simple_metrics"][key] for r in rows]
    y = [1 if r["grade"] in POOR else 0 for r in rows]
    cl = cluster_ids(rows); c = [cl[r["file"]] for r in rows]
    n1, n0 = sum(y), len(y) - sum(y)
    a = auroc(s, y) if rows else None
    ci = boot(s, y, c) if a is not None else None
    if len(rows) < 30 or n1 < 10 or n0 < 10:
        verdict = "INCONCLUSIVE"
    elif a >= 0.70 and ci[0] > 0.50:
        verdict = "SUPPORTED"
    elif ci[0] <= 0.50 <= ci[1]:
        verdict = "NOT SUPPORTED"
    else:
        verdict = "NEITHER RULE MET (reported as is)"
    return {"n": len(rows), "n_poor": n1, "n_good": n0, "auroc": a, "ci95": ci, "verdict": verdict}


NAME2 = re.compile(r"(\d{4})_(T[0-3][ABC]?)_([CS])(?:#(before|middle|after))?_anon\.nii\.gz$")   # amendment 4


def cmd_analyze():
    from collections import Counter
    recs = [json.loads(l) for l in RUNS.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in recs:                                   # amendment 4: re-parse with the corrected pattern
        mt = NAME2.search(r["file"])
        if mt:
            r["case"], r["grade"], r["view"], r["phase"] = mt.group(1), mt.group(2), mt.group(3), mt.group(4)
    res = {"config_sha": FROZEN_SHA, "fps_assumed": FPS, "n_files": len(recs), "views": {}}
    for view in ("C", "S"):
        R = [r for r in recs if r["view"] == view]
        reasons = Counter(x for r in R for x in (r.get("abstain_reasons") or []))
        b = {"n_runs": len(R), "outcomes": dict(Counter(r["outcome"] for r in R)),
             "colors": dict(Counter(r.get("color") for r in R)),
             "grades": dict(Counter(r["grade"] for r in R)),
             "issued_by_grade": dict(Counter(r["grade"] for r in R if r["outcome"] in ("POSITIVE", "NEGATIVE"))),
             "top_abstain_reasons": reasons.most_common(12),
             "median_seconds": float(np.median([r["seconds"] for r in R])) if R else None}
        if view == "C":
            b["primary_Q2_tpai"] = score_block(R, "tpai")
            b["Q3_delta_arrival"] = score_block(R, "delta_arrival_s")
            b["Q3_delta_ttp"] = score_block(R, "delta_ttp_s")
            # descriptive only (not a pre-registered test): positivity rate by grade group among issued runs
            iss = [r for r in R if r["outcome"] in ("POSITIVE", "NEGATIVE")]
            for g, G in (("poor", POOR), ("good", GOOD)):
                x = [r for r in iss if r["grade"] in G]
                b[f"issued_positive_rate_{g}"] = (sum(r["outcome"] == "POSITIVE" for r in x) / len(x)) if x else None
        res["views"][view] = b
    OUT.write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    {"run": lambda: cmd_run(sys.argv[2]), "analyze": cmd_analyze}[sys.argv[1]]()
