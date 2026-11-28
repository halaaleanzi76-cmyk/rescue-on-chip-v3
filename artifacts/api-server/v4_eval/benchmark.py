"""Experiment H — processing latency (measured, never hard-coded).

Representative input A: synthetic raw DSA, 512 x 512 pixels, 30 frames (16-bit), uncompressed DICOM.
Representative input B: real DIAS sequence, 800 x 800, 6 frames (already subtracted).
Measures: cold start (fresh process: import + first analysis), warm compute (100 runs), HTTP end-to-end through the
running API (upload/decode + compute + JSON response), peak resident memory.
Run (API must be running on :8000):  python -m v4_eval.benchmark
"""
import base64
import json
import os
import platform
import statistics
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[3]
EV = ROOT / "docs" / "v4" / "evidence"
TMP = ROOT / "docs" / "v4" / "evidence" / "bench_inputs"


def make_input_a():
    from v4_synth.generator import CaseSpec, generate, write_dicom
    d = generate(CaseSpec(seed=77001, impaired=True, mechanism="obstruction", severity=0.7))
    fr = np.kron(d["frames"][:30], np.ones((1, 2, 2))).astype(np.uint16)
    TMP.mkdir(parents=True, exist_ok=True)
    p = TMP / "bench_512x512x30_SYNTHETIC.dcm"
    write_dicom(p, fr, d["times"][:30])
    return p


def stats(xs):
    xs = sorted(xs)
    return {"n": len(xs), "median_ms": statistics.median(xs), "p95_ms": xs[int(0.95 * (len(xs) - 1))], "max_ms": xs[-1], "min_ms": xs[0], "mean_ms": statistics.mean(xs)}


def main():
    p = make_input_a()
    raw = p.read_bytes()
    from v4 import analyze, io_seq
    payload = {"files": [{"name": p.name, "data_b64": base64.b64encode(raw).decode()}]}
    proc = psutil.Process()
    # cold start: fresh interpreter each time (import + decode + first analysis)
    cold = []
    code = ("import time,base64,sys;t0=time.perf_counter();sys.path.insert(0,r'%s');from v4 import analyze,io_seq;"
            "b=open(r'%s','rb').read();s=io_seq.load({'files':[{'name':'x.dcm','data_b64':base64.b64encode(b).decode()}]});"
            "analyze.run(s);print((time.perf_counter()-t0)*1000)") % (str(Path(__file__).resolve().parents[1]), str(p))
    for _ in range(5):
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        cold.append(float(out.stdout.strip().splitlines()[-1]))
    # warm: decode and compute measured separately, 100 runs
    dec, comp = [], []
    rss_peak = proc.memory_info().rss
    for _ in range(100):
        t0 = time.perf_counter(); s = io_seq.load(payload); t1 = time.perf_counter()
        analyze.run(s); t2 = time.perf_counter()
        dec.append(1000 * (t1 - t0)); comp.append(1000 * (t2 - t1))
        rss_peak = max(rss_peak, proc.memory_info().rss)
    # real DIAS input (800x800x6), 30 runs
    dias = []
    try:
        from v4_eval.dias import sequences
        sq = sequences("test")[0]
        for _ in range(30):
            s = io_seq.Sequence(sq["frames"], np.arange(len(sq["frames"])) / 4.0, "dias", {"presubtracted": True}, [])
            t0 = time.perf_counter(); analyze.run(s); dias.append(1000 * (time.perf_counter() - t0))
    except Exception as exc:  # dataset not present
        dias = []
    # HTTP end-to-end through the running API, 30 runs
    http, http_failed = [], []
    body = json.dumps(payload).encode()
    url = "http://127.0.0.1:8000/api/v4/analyze"
    for i in range(31):                           # request 0 = untimed warm-up (server may have been paged out)
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                json.loads(r.read())
        except Exception as exc:                  # failures are counted and reported, never dropped silently
            http_failed.append(f"request {i}: {type(exc).__name__}: {exc}")
            continue
        if i:
            http.append(1000 * (time.perf_counter() - t0))
    out = {
        "hardware": {"cpu": platform.processor(), "logical_cpus": psutil.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 2 ** 30, 1)},
        "software": {"python": platform.python_version(), "os": platform.platform(), "numpy": np.__version__},
        "input_A": {"description": "synthetic raw DSA, uncompressed DICOM", "resolution": [512, 512], "frames": 30, "bytes": len(raw)},
        "cold_start_ms": stats(cold), "warm_decode_ms": stats(dec), "warm_compute_ms": stats(comp),
        "warm_decode_plus_compute_ms": stats([a + b for a, b in zip(dec, comp)]),
        "http_end_to_end_ms": stats(http) if http else None, "http_failed_requests": http_failed,
        "cpu_load_percent_during_run": psutil.cpu_percent(1), "http_note": "localhost; includes JSON/base64 transfer, decode, compute, preview PNG encoding, response",
        "input_B_real_DIAS_800x800x6_compute_ms": stats(dias) if dias else None,
        "peak_rss_mb": round(rss_peak / 2 ** 20, 1),
        "target_under_3s_compute_met": stats(comp)["p95_ms"] < 3000,
    }
    (EV / "13_BENCHMARK_RESULTS.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("cold_start_ms", "warm_compute_ms", "http_end_to_end_ms", "peak_rss_mb", "target_under_3s_compute_met")}, indent=1))


if __name__ == "__main__":
    main()
