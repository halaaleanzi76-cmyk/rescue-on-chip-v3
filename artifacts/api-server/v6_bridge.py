"""Runs the FROZEN V6 one-sided reperfusion model inside the V4 upload path (Research Use Only).

V6 (docs/v6/00_V6_PREREGISTRATION.md, frozen 5b93d9e, scored once 175c65f) grades reperfusion extent
(mTICI poor = T0-T2A vs good = T2B-T3) from ONE unilateral DSA run, without a contralateral reference.
This bridge only *uses* it: v6_onesided/ and its frozen model are imported read-only and their hashes are checked.

Scope rule (enforced): V6 was developed only on already-subtracted AmTICIS runs, so it runs only when the
uploader declares the run already subtracted and declares the view (frontal / lateral).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import pickle
import threading
from pathlib import Path

import numpy as np

_FROZEN = Path(__file__).resolve().parent / "v6_onesided" / "frozen"
_LOCK = threading.Lock()
_MODEL = None

# Display bands: round cut-offs chosen AFTER the single TEST scoring, for presentation only (not validated, not tuned).
# Frequencies below are descriptive, from the 111 lateral TEST runs (docs/v6/evidence/test_results.json, frozen model).
BANDS = [
    (0.70, "poor_leaning", "Pattern leans toward POOR reperfusion (mTICI 0–2a)", 0.73),
    (0.30, "borderline", "Borderline: the pattern sits between the two groups", 0.49),
    (0.00, "good_leaning", "Pattern leans toward GOOD reperfusion (mTICI 2b–3)", 0.15),
]
PERFORMANCE = {
    "test_auroc_lateral": 0.722, "test_auroc_lateral_ci95": [0.618, 0.810],
    "test_auroc_frontal": 0.708, "test_auroc_frontal_ci95": [0.607, 0.799],
    "test_n_runs_per_view": 111,
    "sensitivity_at_0_5_lateral": 0.611, "specificity_at_0_5_lateral": 0.632,
    "frame_count_alone_auroc_lateral": 0.703, "adjusted_for_frame_count_auroc_lateral": 0.694,
    "frame_count_alone_auroc_frontal": 0.675, "adjusted_for_frame_count_auroc_frontal": 0.683,
    "evidence": "docs/v6/01_V6_TEST_RESULTS.md; post-hoc confound check docs/v6/02_V6_POSTHOC_CONFOUND_CHECK.md",
}
CAVEATS = [
    "Grades reperfusion extent (mTICI), not tissue no-reflow.",
    "Moderate accuracy (AUROC 0.72 on unseen patients): a research signal, not an individual clinical decision.",
    "Developed and tested on a single-centre dataset (AmTICIS); performance on other scanners is unknown.",
    "In AmTICIS, acquisition length alone predicts the grade almost as well (AUROC 0.70); adjusted for it, V6 scores 0.69.",
]


def _load():
    global _MODEL
    with _LOCK:
        if _MODEL is None:
            from v6_onesided import features as F
            meta_b = (_FROZEN / "model.json").read_bytes()
            meta = json.loads(meta_b)
            ok = (hashlib.sha256(meta_b).hexdigest() == (_FROZEN / "FROZEN_SHA256").read_text().strip()
                  and hashlib.sha256((_FROZEN / "model.pkl").read_bytes()).hexdigest() == meta["model_pkl_sha256"]
                  and hashlib.sha256(Path(F.__file__).read_bytes()).hexdigest() == meta["features_py_sha256"])
            if not ok:
                raise RuntimeError("V6 frozen model or feature code changed after the freeze; refusing to run it.")
            _MODEL = (F, meta, pickle.loads((_FROZEN / "model.pkl").read_bytes()))
    return _MODEL


def _na(reason: str, view=None) -> dict:
    return {"available": False, "reason": reason, "view": view, "research_use_only": True, "caveats": CAVEATS,
            "performance": PERFORMANCE}


def grade(frames: np.ndarray, view: str | None, presubtracted: bool | None) -> dict:
    """frames: (T, H, W) as uploaded (display orientation). Never raises: failures come back as available=False."""
    view = {"C": "C", "FRONTAL": "C", "AP": "C", "PA": "C", "S": "S", "LATERAL": "S", "LAT": "S"}.get(
        (view or "").strip().upper())
    if not presubtracted:
        return _na("V6 was developed on already-subtracted DSA only. Tick 'Already subtracted' if this run is a subtracted "
                   "DSA export.")
    if view not in ("C", "S"):
        return _na("Select the projection (frontal or lateral) for the one-sided grade.")
    try:
        F, meta, model = _load()
        from v6_onesided.infer import to_amticis_convention   # 0-255 input untouched; other ranges rescaled, polarity fixed
        f, notes = to_amticis_convention(np.asarray(frames))
        feats = F.features(f, view)
    except ValueError as exc:                   # input checks inside the frozen feature code (frames, field of view)
        return _na(f"V6 could not analyse this run: {exc}.", view)
    except Exception as exc:  # noqa: BLE001 - reported, never hidden
        return _na(f"V6 unavailable: {type(exc).__name__}: {exc}", view)
    x = np.array([[feats.get(k) if feats.get(k) is not None else np.nan for k in meta["features"]]], float)
    med = np.array(meta["impute_median"], float)
    missing = [k for k, v in zip(meta["features"], x[0]) if not np.isfinite(v)]
    x[0, ~np.isfinite(x[0])] = med[~np.isfinite(x[0])]
    score = float(model.predict_proba(x)[0, 1])
    band = next(b for b in BANDS if score >= b[0])
    return {"available": True, "view": view, "score_poor_reperfusion": score, "band": band[1], "headline": band[2],
            "band_test_poor_fraction": band[3], "imputed_features": missing, "input_notes": notes, "features": feats,
            "model": {"name": meta["selected"], "frozen_sha256": (_FROZEN / "FROZEN_SHA256").read_text().strip()},
            "performance": PERFORMANCE, "caveats": CAVEATS, "research_use_only": True}


def nifti_payload(payload: dict) -> dict:
    """Accept a NIfTI (.nii / .nii.gz) upload (e.g. an AmTICIS run) by converting it to the NPZ form the V4 loader reads.
    Orientation follows the AmTICIS convention used in the pre-registered studies (frames transposed). Other payloads
    pass through unchanged."""
    import base64
    import io
    files = payload.get("files") or []
    if len(files) != 1 or not files[0]["name"].lower().endswith((".nii", ".nii.gz")):
        return payload
    raw = base64.b64decode(files[0]["data_b64"])
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    from v4_eval.amticis import read_nifti
    frames = read_nifti(raw).astype(np.float32)
    fps = float(payload.get("fps") or 4.0)
    buf = io.BytesIO()
    np.savez(buf, frames=frames, times=np.arange(len(frames)) / fps)
    new = dict(payload)
    new["kind"] = "npz"
    new["files"] = [{"name": "converted.npz", "data_b64": base64.b64encode(buf.getvalue()).decode()}]
    return new
