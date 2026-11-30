"""Loader for the DIAS dataset (CC BY 4.0, doi:10.5281/zenodo.11401368). The data stay outside the repository."""
import glob
import re
from pathlib import Path

import numpy as np
from PIL import Image

DIAS = Path(r"C:\Users\huawei\Downloads\rescue-on-chip-data\DIAS")


def sequences(split):
    imgs = glob.glob(str(DIAS / split / "images" / "*.png"))
    ids = sorted({int(re.search(r"image_s(\d+)_", f).group(1)) for f in imgs})
    out = []
    for sid in ids:
        fr = sorted(glob.glob(str(DIAS / split / "images" / f"image_s{sid}_i*.png")), key=lambda f: int(re.search(r"_i(\d+)", f).group(1)))
        frames = np.stack([np.asarray(Image.open(f).convert("L"), dtype=np.float64) for f in fr])
        lab = DIAS / split / "labels" / f"label_s{sid}.png"
        label = (np.asarray(Image.open(lab).convert("L")) > 127) if lab.exists() else None
        out.append({"id": f"{split}_s{sid}", "frames": frames, "label": label})
    return out


def upsample(mask, k, shape):
    u = np.kron(mask, np.ones((k, k), bool))
    out = np.zeros(shape, bool)
    out[:min(u.shape[0], shape[0]), :min(u.shape[1], shape[1])] = u[:shape[0], :shape[1]]
    return out


def scores(pred, ref):
    tp = (pred & ref).sum(); fp = (pred & ~ref).sum(); fn = (~pred & ref).sum()
    return {"dice": 2 * tp / (2 * tp + fp + fn + 1e-9), "iou": tp / (tp + fp + fn + 1e-9),
            "precision": tp / (tp + fp + 1e-9), "recall": tp / (tp + fn + 1e-9)}
