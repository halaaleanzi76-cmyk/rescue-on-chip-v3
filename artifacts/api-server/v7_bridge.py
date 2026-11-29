"""Runs the FROZEN V7 two-view reperfusion model (Research Use Only).

V7 (docs/v7/00_V7_PREREGISTRATION.md, results docs/v7/01_V7_RESULTS.md) grades reperfusion extent (mTICI poor
T0-T2A vs good T2B-T3) from the frontal AND lateral runs of the same injection: the frozen per-view model scores each
view from the frozen V6 features and the two scores are averaged. Hashes of the model and of the V6 feature code are
checked before use. Same scope rule as V6: already-subtracted runs only.
"""
from __future__ import annotations

import hashlib
import json
import pickle
import threading
from pathlib import Path

import numpy as np

import v6_bridge

_FROZEN = Path(__file__).resolve().parent / "v7_twoview" / "frozen"
_LOCK = threading.Lock()
_MODEL = None
BAND_TEXT = {
    "poor_leaning": "Pattern leans toward POOR reperfusion (mTICI 0–2a)",
    "borderline": "Borderline: the pattern sits between the two groups",
    "good_leaning": "Pattern leans toward GOOD reperfusion (mTICI 2b–3)",
}
CAVEATS = [
    "Grades reperfusion extent (mTICI), not tissue no-reflow.",
    "Cross-validated AUROC 0.77 on 411 injections (331 patients) of one centre (AmTICIS); not an external validation.",
    "Needs the frontal and the lateral run of the same injection, both already subtracted.",
]


def _load():
    global _MODEL
    with _LOCK:
        if _MODEL is None:
            from v6_onesided import features as F6
            mb = (_FROZEN / "model.json").read_bytes()
            meta = json.loads(mb)
            blob = (_FROZEN / "model.pkl").read_bytes()
            ok = (hashlib.sha256(mb).hexdigest() == (_FROZEN / "FROZEN_SHA256").read_text().strip()
                  and hashlib.sha256(blob).hexdigest() == meta["model_pkl_sha256"]
                  and hashlib.sha256(Path(F6.__file__).read_bytes()).hexdigest() == meta["v6_features_py_sha256"])
            if not ok:
                raise RuntimeError("V7 frozen model or V6 feature code changed after the freeze; refusing to run it.")
            _MODEL = (meta, pickle.loads(blob))
    return _MODEL


def _na(reason: str) -> dict:
    meta = None
    try:
        meta = _load()[0]
    except Exception:  # noqa: BLE001
        pass
    return {"available": False, "reason": reason, "research_use_only": True, "caveats": CAVEATS,
            "performance": meta and meta["performance"]}


def grade_pair(v6_frontal: dict, v6_lateral: dict) -> dict:
    """Takes the two V6 bridge outputs (which carry the frozen V6 features of each view). Never raises."""
    if not (v6_frontal.get("available") and v6_lateral.get("available")):
        why = [f"{n}: {v.get('reason')}" for n, v in (("frontal", v6_frontal), ("lateral", v6_lateral)) if not v.get("available")]
        return _na("V7 needs both views analysable by the V6 feature code. " + " ".join(why))
    if v6_frontal.get("view") != "C" or v6_lateral.get("view") != "S":
        return _na("V7 needs one frontal (AP) and one lateral run of the same injection.")
    try:
        meta, art = _load()
    except Exception as exc:  # noqa: BLE001
        return _na(f"V7 unavailable: {type(exc).__name__}: {exc}")
    if art["feature_set"] != "F1":
        return _na(f"Frozen feature set {art['feature_set']} is not supported by this bridge.")
    med = np.array(art["impute_median"], float)
    scores = {}
    for name, v in (("frontal", v6_frontal), ("lateral", v6_lateral)):
        x = np.array([[v["features"].get(k) if v["features"].get(k) is not None else np.nan for k in art["v6_features"]]], float)
        x[0, ~np.isfinite(x[0])] = med[~np.isfinite(x[0])]
        scores[name] = float(art["model"].predict_proba(x)[0, 1])
    score = (scores["frontal"] + scores["lateral"]) / 2
    hi, lo = meta["cuts"]
    band = "poor_leaning" if score >= hi else "borderline" if score >= lo else "good_leaning"
    return {"available": True, "score_poor_reperfusion": score, "per_view_scores": scores, "band": band,
            "headline": BAND_TEXT[band], "band_poor_fraction_oof": meta["band_poor_fraction_oof"][band],
            "model": {"name": meta["selected"], "frozen_sha256": (_FROZEN / "FROZEN_SHA256").read_text().strip()},
            "performance": meta["performance"], "caveats": CAVEATS, "research_use_only": True}
