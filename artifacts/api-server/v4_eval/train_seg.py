"""Train the hybrid vessel segmenter on DIAS TRAINING split, choose the probability threshold on VALIDATION.
The DIAS TEST split is never read here. Writes v4/models/seg_extratrees.joblib + a training log.

Run from artifacts/api-server:  python -m v4_eval.train_seg
"""
import json
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from v4 import vision
from v4_eval.dias import scores, sequences, upsample

OUT = Path(__file__).resolve().parents[1] / "v4" / "models"
LOG = Path(__file__).resolve().parents[3] / "docs" / "v4" / "logs"


def mop_and_S(frames):
    """Same opacification path as vision.extract for DECLARED pre-subtracted DSA (DIAS images are subtracted DSA)."""
    from scipy import ndimage
    f, k = vision.downsample(frames)
    L = np.log(np.clip(f, 1, None))
    S = np.stack([ndimage.gaussian_filter(x, 12) - x for x in L]); S -= np.median(S, axis=(1, 2), keepdims=True)
    S = ndimage.gaussian_filter(S, (0.6, 1.0, 1.0))
    return S.max(0), S, k


def main():
    rng = np.random.default_rng(20261128)
    tr, va = sequences("training"), sequences("validation")
    X, y = [], []
    for s in tr:
        mop, S, k = mop_and_S(s["frames"])
        F = vision.pixel_features(mop, S)
        lab = s["label"][: mop.shape[0] * k, : mop.shape[1] * k].reshape(mop.shape[0], k, mop.shape[1], k).mean(axis=(1, 3)) > 0.5
        pos, neg = np.flatnonzero(lab.ravel()), np.flatnonzero(~lab.ravel())
        pick = np.r_[rng.choice(pos, min(len(pos), 6000), replace=False), rng.choice(neg, min(len(neg), 12000), replace=False)]
        X.append(F.reshape(-1, F.shape[-1])[pick]); y.append(lab.ravel()[pick])
    X, y = np.concatenate(X), np.concatenate(y)
    t0 = time.time()
    model = ExtraTreesClassifier(n_estimators=60, max_depth=16, min_samples_leaf=4, n_jobs=-1, random_state=0).fit(X, y)
    fit_s = time.time() - t0
    # threshold on validation
    probs = []
    for s in va:
        mop, S, k = mop_and_S(s["frames"])
        F = vision.pixel_features(mop, S)
        probs.append((model.predict_proba(F.reshape(-1, F.shape[-1]))[:, 1].reshape(mop.shape), k, s["label"]))
    best = None
    table = []
    for thr in np.arange(0.30, 0.81, 0.05):
        d = [scores(upsample(p > thr, k, lab.shape), lab)["dice"] for p, k, lab in probs]
        table.append({"threshold": round(float(thr), 2), "val_dice_mean": float(np.mean(d))})
        if best is None or np.mean(d) > best[1]:
            best = (float(thr), float(np.mean(d)))
    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "threshold": best[0], "trained_on": "DIAS training split (30 sequences)",
                 "threshold_from": "DIAS validation split (10 sequences)", "test_split_used": False}, OUT / "seg_extratrees.joblib", compress=3)
    LOG.mkdir(parents=True, exist_ok=True)
    (LOG / "train_seg.json").write_text(json.dumps({"n_train_pixels": int(len(y)), "fit_seconds": fit_s, "threshold_table": table,
                                                    "chosen_threshold": best[0], "val_dice_at_threshold": best[1]}, indent=1), encoding="utf-8")
    print("chosen threshold", best, "fit", round(fit_s, 1), "s")


if __name__ == "__main__":
    main()
