"""Experiment I — create the BLIND unseen cases (seeds 90000+) AFTER the configuration is frozen.
Writes uncompressed DICOM files + a manifest with expected outcomes; the frontend run is e2e/v4-blind.capture.spec.ts.
Run:  python -m v4_eval.make_blind
"""
import hashlib
import json
from pathlib import Path

from v4_eval.synth_sets import specs
from v4_synth.generator import generate, write_dicom

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "v4" / "evidence" / "blind_inputs"
CFG = Path(__file__).resolve().parents[1] / "v4" / "config.json"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    man = []
    for cat, expected, spec in specs("blind"):
        d = generate(spec)
        exp = expected if expected == "ABSTAIN" else ("POSITIVE" if d["truth"]["impaired"] else "NEGATIVE")
        name = f"blind_{spec.seed}_SYNTHETIC.dcm"
        write_dicom(OUT / name, d["frames"], d["times"])
        man.append({"id": f"blind_{spec.seed}", "file": name, "category": cat, "expected": exp, "data_type": "SYNTHETIC",
                    "truth": d["truth"]})
    (OUT / "manifest.json").write_text(json.dumps(man, indent=1), encoding="utf-8")
    (OUT / "frozen_config_sha256.txt").write_text(hashlib.sha256(CFG.read_bytes()).hexdigest(), encoding="utf-8")
    print(len(man), "blind cases written")


if __name__ == "__main__":
    main()
