"""Inference with the FROZEN V6 one-sided model (no retraining; features.py and frozen/ unchanged).

    from v6_onesided import infer
    out = infer.grade(frames, view="S")   # frames: (T, H, W) raw intensities; view "C" (frontal/AP) or "S" (lateral)

Validated only on AmTICIS (single centre, 8-bit frames, vessels darker than background, head at the top).
Inputs from other sources are rescaled to that convention here; performance on them is NOT validated.
"""
from __future__ import annotations

import hashlib
import json
import pickle
from functools import lru_cache

import numpy as np

from v6_onesided import features as F
from v6_onesided import fit as Fi


@lru_cache(maxsize=1)
def _model():
    meta = json.loads((F.FROZEN / "model.json").read_text(encoding="utf-8"))
    assert hashlib.sha256((F.FROZEN / "model.json").read_bytes()).hexdigest() == (F.FROZEN / "FROZEN_SHA256").read_text().strip()
    assert hashlib.sha256((F.FROZEN / "model.pkl").read_bytes()).hexdigest() == meta["model_pkl_sha256"]
    return pickle.loads((F.FROZEN / "model.pkl").read_bytes()), meta


def to_amticis_convention(frames: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """Leave 8-bit-range input untouched (bit-identical to the frozen pipeline on AmTICIS); otherwise rescale
    linearly to 0-255. Then make contrast-filled vessels darker than background."""
    notes = []
    f = np.asarray(frames, np.float64)
    if f.min() < 0 or f.max() > 255:
        lo, hi = float(f.min()), float(f.max())
        f = (f - lo) / (hi - lo + 1e-9) * 255.0
        notes.append(f"Intensities rescaled linearly from [{lo:.0f}, {hi:.0f}] to [0, 255].")
    # contrast arrival darkens vessels in AmTICIS: the darkest 1 % of the max-opacity frame must get darker over time
    first, minimum = f[:2].mean(0), f.min(0)
    darkening = float(np.percentile(first - minimum, 99))
    brightening = float(np.percentile(f.max(0) - first, 99))
    if brightening > darkening:
        f = 255.0 - f
        notes.append("Intensity polarity inverted (vessels were brighter than background).")
    return f, notes


def grade(frames: np.ndarray, view: str) -> dict:
    if view not in ("C", "S"):
        raise ValueError("view must be 'C' (frontal/AP) or 'S' (lateral)")
    m, meta = _model()
    f, notes = to_amticis_convention(frames)
    feats = F.features(f, view)
    p = float(m.predict_proba(Fi.matrix([feats], np.array(meta["impute_median"])))[:, 1][0])
    return {"poor_reperfusion_score": p, "view": view, "model": meta["selected"],
            "frozen_sha256": (F.FROZEN / "FROZEN_SHA256").read_text().strip(), "notes": notes,
            "interpretation": "Higher = more likely poor reperfusion (mTICI 0-2a). Not a no-reflow measure. "
                              "No decision threshold was pre-registered; show as a score.",
            "validation": "AmTICIS lateral TEST AUROC 0.722 (0.618-0.810); 0.694 after removing the frame-count trend; "
                          "single centre; research use only.", "features": feats}


def view_from_dicom_angle(primary_angle_deg: float | None) -> str | None:
    """PositionerPrimaryAngle (0018,1510): about 0 = AP/frontal (C), about +/-90 = lateral (S). None if unknown."""
    if primary_angle_deg is None:
        return None
    a = abs(((primary_angle_deg + 180) % 360) - 180)
    return "C" if a <= 30 else "S" if 60 <= a <= 120 else None
