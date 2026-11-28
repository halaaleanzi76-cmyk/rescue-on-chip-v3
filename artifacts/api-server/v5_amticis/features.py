"""V5 one-sided (intra-hemispheric) reperfusion features for AmTICIS frontal runs.
Pre-registered: docs/v4/AMTICIS_V5_PREREGISTRATION.md (features fixed before any computation). Does not modify v4/.

    python -m v5_amticis.features <AmTICIS.zip>     # resumable -> docs/v4/evidence/v5_features.jsonl
"""
import gzip
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from scipy import ndimage

from v4 import vision
from v4_eval.amticis import read_nifti

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "v4" / "evidence" / "v5_features.jsonl"
SPLIT = Path(r"C:\Users\huawei\Downloads\rescue-on-chip-data\AmTICIS_download\train_val_split.json")
NAME = re.compile(r"(\d{4})_(T[0-3][ABC]?)_C(?:#(before|middle|after))?_anon")


def features(frames: np.ndarray) -> dict:
    T = frames.shape[0]
    if T < 4:
        raise ValueError("fewer than 4 frames")
    step = int(np.ceil(max(frames.shape[1:]) / 512))
    f = frames[:, ::step, ::step].astype(np.float64)
    L = np.log(np.clip(f, 1, None))
    S = np.stack(vision.pmap(lambda Lk: ndimage.gaussian_filter(Lk, 12) - Lk, L))
    S -= np.median(S, axis=(1, 2), keepdims=True)
    S = vision.gaussian_nd(S, (0.6, 1.0, 1.0))
    mop = S.max(0)
    seg, _, _ = vision.segment_mop(mop, None, S)
    H, W = mop.shape
    c = W // 2
    left_n, right_n = seg[:, :c].sum(), seg[:, c:].sum()
    side = "left" if left_n >= right_n else "right"
    xx = np.arange(W)[None, :].repeat(H, 0); yy = np.arange(H)[:, None].repeat(W, 1)
    half = (xx < c) if side == "left" else (xx >= c)
    upper = yy < int(0.6 * H)
    roi = half & upper
    dist_from_mid = np.abs(xx - c)
    lateral = roi & (dist_from_mid >= c / 2)
    medial = roi & (dist_from_mid < c / 2)
    dil = ndimage.binary_dilation(seg, iterations=2)
    bg = ~ndimage.binary_dilation(dil, iterations=6)
    S0 = S[:2]
    noise = float(np.std((S0 - ndimage.gaussian_filter(S0, (0, 6, 6)))[:, bg])) if bg.any() else 1.0
    paren = roi & ~dil
    blush = paren & (mop > 3 * noise)
    out = {"frames": int(T), "size": [int(H), int(W)], "side": side, "noise": noise,
           "blush_extent": float(blush.sum() / max(paren.sum(), 1)),
           "distal_vessel_ratio": float((seg & roi).sum() / max((seg & half).sum(), 1)),
           "lateral_medial_ratio": float(((seg & lateral).sum() + 1) / ((seg & medial).sum() + 1))}
    lowhalf = half & (yy >= int(0.6 * H)) & seg
    if lowhalf.sum() >= 5 and paren.any():
        vals = np.sort(mop[lowhalf])[::-1]
        k = max(5, int(np.ceil(0.01 * vals.size)))      # top 1 % brightest (at least 5 pixels)
        art = lowhalf & (mop >= vals[k - 1])
        a_curve = S[:, art].mean(1); p_curve = S[:, paren].mean(1)
        a0, p0 = a_curve - np.median(a_curve[:2]), p_curve - np.median(p_curve[:2])
        out["parenchymal_delay"] = float(np.argmax(p0) - np.argmax(a0))
        aa = float(np.clip(a0, 0, None).sum())
        out["parenchymal_arterial_auc"] = float(np.clip(p0, 0, None).sum() / aa) if aa > 0 else None
    else:
        out["parenchymal_delay"] = None; out["parenchymal_arterial_auc"] = None
    return out


def main(zpath: str):
    split = json.loads(SPLIT.read_text(encoding="utf-8"))["CORONAL_VIEW"]
    wanted = {re.sub(r"\.dcm$", "", x): k for k in ("train", "val") for x in split[k]}
    done = set()
    if OUT.exists():
        done = {json.loads(l)["file"] for l in OUT.read_text(encoding="utf-8").splitlines() if l.strip()}
    z = zipfile.ZipFile(zpath)
    members = sorted(m for m in z.namelist() if m.endswith(".nii.gz") and Path(m).name[:-7] in wanted)
    print(f"{len(members)} labelled frontal runs in split, {len(done)} done", flush=True)
    with OUT.open("a", encoding="utf-8") as fo:
        for i, m in enumerate(members):
            if m in done:
                continue
            base = Path(m).name[:-7]; mt = NAME.search(base)
            rec = {"file": m, "case": mt and mt.group(1), "grade": mt and mt.group(2), "phase": mt and mt.group(3),
                   "official_split": wanted[base]}
            t0 = time.perf_counter()
            try:
                if not mt:
                    raise ValueError(f"unrecognised filename {base}")
                rec.update(features(read_nifti(gzip.decompress(z.read(m)))))
                rec["status"] = "ok"
            except Exception as e:
                rec.update({"status": "failed", "error": f"{type(e).__name__}: {e}"})
            rec["seconds"] = round(time.perf_counter() - t0, 2)
            fo.write(json.dumps(rec) + "\n"); fo.flush()
            print(i, base, rec["status"], rec["seconds"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
