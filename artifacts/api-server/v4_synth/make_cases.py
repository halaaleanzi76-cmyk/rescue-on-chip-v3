"""Builds the four dashboard demonstration cases (ALL SYNTHETIC) + DICOM copies for the upload demo.

Run from artifacts/api-server:  python -m v4_synth.make_cases
"""
import json
from pathlib import Path

import numpy as np

from v4_synth.generator import CaseSpec, generate, write_dicom

ROOT = Path(__file__).resolve().parents[3]
CASES = Path(__file__).resolve().parents[1] / "v4" / "cases"
DEMO = ROOT / "docs" / "v4" / "demo_inputs"

SPECS = {
    "case1": ("No substantial abnormality", CaseSpec(seed=101), None),
    "case2": ("Suspected perfusion impairment (left territory)", CaseSpec(seed=202, impaired=True, side="left", mechanism="obstruction", severity=0.8), None),
    "case3": ("Low-quality acquisition (truncated run + motion)", CaseSpec(seed=303, truncate_at=12, motion_px=9.0), None),
    "case4": ("Controlled mechanism simulation with independent evidence", CaseSpec(seed=404, impaired=True, side="right", mechanism="viscosity", severity=0.45),
              {"relative_blood_viscosity": 1.45, "crossover_recovery_ratio": 1.35,
               "note": "SYNTHETIC independent evidence (simulated laboratory viscosity + Rescue-on-Chip crossover assay)"}),
}


def main():
    CASES.mkdir(parents=True, exist_ok=True); DEMO.mkdir(parents=True, exist_ok=True)
    index = []
    for cid, (title, spec, evidence) in SPECS.items():
        d = generate(spec)
        np.savez_compressed(CASES / f"{cid}.npz", frames=d["frames"], times=d["times"])
        write_dicom(DEMO / f"{cid}_SYNTHETIC.dcm", d["frames"], d["times"])
        index.append({"id": cid, "title": title, "data_type": "SYNTHETIC", "provenance": d["provenance"], "evidence": evidence,
                      "ground_truth": d["truth"], "seed": spec.seed})
    (CASES / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    print(json.dumps([(c["id"], c["title"]) for c in index], indent=1))


if __name__ == "__main__":
    main()
