"""External validation of the frozen segmenters on the UCLA DSA test set (Vepa et al. 2022).
Pre-registered: docs/v4/SEG_EXTERNAL_VEPA_PREREGISTRATION.md (commit 0f0b228). Scores each model ONCE.

    python -m v4_eval.seg_external_vepa
"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from v4 import vision
from v4_eval import seg_v3, seg_v4
from v4_eval.dias import scores, upsample
from v4_eval.train_seg import mop_and_S

ROOT = Path(__file__).resolve().parents[3]
DATA = Path(r"C:\Users\huawei\Downloads\rescue-on-chip-data\Vepa_UCLA\extracted")
RES = ROOT / "docs" / "v4" / "evidence" / "seg_external_vepa_results.json"


def load():
    base = Path(glob.glob(str(DATA / "*" / "data" / "dsa" / "test"))[0])
    out = []
    for img in sorted((base / "images").glob("*.png")):
        a = np.asarray(Image.open(img).convert("L"), dtype=np.float64)
        g1 = np.load(base / "gt" / (img.name + ".npy"))
        g2 = np.load(base / "gt_second_ann" / (img.name + ".npy"))
        g1, g2 = [np.squeeze(g) for g in (g1, g2)]
        out.append({"id": img.stem, "img": a, "gt1": g1 > 0.5, "gt2": g2 > 0.5})
    return out


def polarity(a):
    """Pre-registered rule: vessels must be darker than the background (as in DIAS); invert if the bright tail dominates."""
    med = np.median(a)
    dark, bright = med - np.percentile(a, 1), np.percentile(a, 99) - med
    return (a.max() + a.min() - a, True) if bright > dark else (a, False)


def boot(v, n=2000, seed=1):
    v = np.asarray(v); rng = np.random.default_rng(seed)
    bs = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(n)]
    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def main():
    import torch
    if RES.exists():
        sys.exit("External test already scored once; refusing to re-score.")
    torch.set_num_threads(8)
    data = load()
    v3 = seg_v3.build(); v3.load_state_dict(torch.load(seg_v3.WEIGHTS)); v3.eval()
    t3 = json.loads(seg_v3.META.read_text())["threshold"]
    ms, v3e = seg_v4.load_members()
    t4 = json.loads(seg_v4.META.read_text())["threshold"]
    rows = []
    for d in data:
        a, inv = polarity(d["img"])
        frames = np.repeat(a[None], 8, axis=0)
        shape = d["gt1"].shape
        ch5, k = seg_v3.channels(frames)
        p3 = upsample(seg_v3.predict(v3, ch5, True) > t3, k, shape)
        p4, k4 = seg_v4.ensemble_prob(ms, v3e, frames)
        p4 = upsample(p4 > t4, k4, shape)
        mop, S, kh = mop_and_S(frames)
        ph = upsample(vision.segment_mop(mop, {"method": "hybrid"}, S)[0], kh, shape)
        r = {"id": d["id"], "inverted": inv, "shape": list(shape)}
        for name, p in (("v3", p3), ("v4_ensemble", p4), ("v4_hybrid_baseline", ph)):
            r[f"{name}_dice_gt1"] = float(scores(p, d["gt1"])["dice"])
            r[f"{name}_dice_gt2"] = float(scores(p, d["gt2"])["dice"])
        r["human_interannotator_dice"] = float(scores(d["gt1"], d["gt2"])["dice"])
        rows.append(r); print(r, flush=True)
    summ = {}
    for key in [k for k in rows[0] if k.endswith("dice_gt1") or k.endswith("dice_gt2") or k == "human_interannotator_dice"]:
        v = [r[key] for r in rows]
        summ[key] = {"mean": float(np.mean(v)), "ci95": boot(v), "median": float(np.median(v))}
    res = {"n_images": len(rows), "summary": summ, "n_inverted": int(sum(r["inverted"] for r in rows)),
           "preregistration": "docs/v4/SEG_EXTERNAL_VEPA_PREREGISTRATION.md (0f0b228)",
           "note": "single DSA images (8 identical frames), different centre, scanner and annotation protocol; no retraining",
           "per_image": rows}
    RES.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_image"}, indent=1))


if __name__ == "__main__":
    main()
