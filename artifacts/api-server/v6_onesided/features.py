"""V6 one-sided, view-agnostic reperfusion features (pre-registered: docs/v6/00_V6_PREREGISTRATION.md).

    python -m v6_onesided.features dev    # C + S runs of TRAIN clusters only  -> docs/v6/evidence/dev_features.jsonl
    python -m v6_onesided.features test   # refuses unless v6_onesided/frozen/FROZEN_SHA256 exists and matches

Does not modify v4/ or v5_amticis/ (imports only).
"""
from __future__ import annotations

import gzip
import hashlib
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
from v5_amticis import fit as v5fit

ROOT = Path(__file__).resolve().parents[3]
EV = ROOT / "docs" / "v6" / "evidence"
ZIP = Path(r"C:\Users\huawei\Downloads\rescue-on-chip-data\AmTICIS_download\AmTICIS.zip")
NAME = re.compile(r"/(\d{4})_(T[0-3][ABC]?)_([CS])(?:#(before|middle|after))?_anon")
FROZEN = Path(__file__).resolve().parent / "frozen"


def runs(split: str) -> list[str]:
    """Run names for 'dev' (C+S of TRAIN clusters) or 'test' (S of TEST clusters, then C of TEST clusters)."""
    R = v5fit.load()
    train = {v5fit.cluster(r) for r in R if r["set"] == "train"}
    ph = v5fit.phases()
    z = zipfile.ZipFile(ZIP)
    out = []
    for n in sorted(z.namelist()):
        m = NAME.search(n)
        if not m:
            continue
        in_train = v5fit.cluster_of(int(m.group(1)), ph) in train
        if split == "dev" and in_train:
            out.append(n)
        elif split == "test" and not in_train:
            out.append(n)
    return out


def fov_mask(f: np.ndarray) -> np.ndarray:
    """Exposed field of view: pixels that are not flat collimator / padding. Eroded to drop edge artefacts."""
    mean, sd_t = f.mean(0), f.std(0)
    tex = ndimage.generic_filter(mean, np.std, size=5) if mean.size <= 40000 else \
        np.sqrt(np.clip(ndimage.uniform_filter(mean ** 2, 5) - ndimage.uniform_filter(mean, 5) ** 2, 0, None))
    m = (sd_t > 0.5) | (tex > 1.0)
    m = ndimage.binary_opening(m, iterations=3)
    lab, n = ndimage.label(m)
    if n:
        m = lab == (np.argmax(ndimage.sum(m, lab, range(1, n + 1))) + 1)
    m = ndimage.binary_fill_holes(m)
    return ndimage.binary_erosion(m, iterations=18)


def features(frames: np.ndarray, view: str) -> dict:
    T = frames.shape[0]
    if T < 4:
        raise ValueError("fewer than 4 frames")
    step = int(np.ceil(max(frames.shape[1:]) / 512))
    f = frames[:, ::step, ::step].astype(np.float64)
    fov = fov_mask(f)
    A = int(fov.sum())
    if A < 5000:
        raise ValueError("field of view too small")
    L = np.log(np.clip(f, 1, None))
    S = np.stack(vision.pmap(lambda Lk: ndimage.gaussian_filter(Lk, 12) - Lk, L))
    S -= np.median(S[:, fov], axis=1)[:, None, None]
    S = vision.gaussian_nd(S, (0.6, 1.0, 1.0))
    S[:, ~fov] = 0.0
    mop = S.max(0)
    seg, _, _ = vision.segment_mop(mop, None, S)
    seg &= fov
    S0 = S[:2]
    noise = float(np.std((S0 - ndimage.gaussian_filter(S0, (0, 6, 6)))[:, fov])) or 1e-6
    dil = ndimage.binary_dilation(seg, iterations=2)
    paren = fov & ~dil
    ys, xs = np.nonzero(fov)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    out = {"frames": int(T), "view_S": int(view == "S"), "fov_frac": A / fov.size, "noise": noise,
           "vessel_frac": float(seg.sum() / A)}
    # tree richness
    edt = ndimage.distance_transform_edt(seg)            # centreline proxy: ridge of the distance transform
    sk = seg & (edt >= ndimage.maximum_filter(edt, 3))
    nb = ndimage.convolve(sk.astype(int), np.ones((3, 3), int), mode="constant") - sk
    out["skeleton_density"] = float(sk.sum() / np.sqrt(A))
    out["endpoint_density"] = float(((nb == 1) & sk).sum() / A * 1e4)
    # territory reached
    if seg.sum() >= 10:
        from scipy.spatial import ConvexHull, QhullError
        pts = np.argwhere(sk if sk.sum() >= 10 else seg)
        try:
            out["hull_frac"] = float(ConvexHull(pts).volume / A)
        except QhullError:
            out["hull_frac"] = 0.0
        yy = np.nonzero(seg)[0]
        out["vessel_top_reach"] = float((y1 - yy.min()) / (y1 - y0))          # 1 = vessels reach the top of the field
        out["vessel_centroid_height"] = float((y1 - yy.mean()) / (y1 - y0))
    else:
        out.update(hull_frac=0.0, vessel_top_reach=0.0, vessel_centroid_height=0.0)
    for k in (2, 3, 5):
        out[f"blush{k}"] = float((paren & (mop > k * noise)).sum() / max(paren.sum(), 1))
    # regional coverage on a 3 x 3 grid of the field bounding box
    cov = (seg | (paren & (mop > 3 * noise)))
    cells = []
    for i in range(3):
        for j in range(3):
            ya, yb = y0 + (y1 - y0) * i // 3, y0 + (y1 - y0) * (i + 1) // 3
            xa, xb = x0 + (x1 - x0) * j // 3, x0 + (x1 - x0) * (j + 1) // 3
            fm = fov[ya:yb, xa:xb]
            if fm.sum() > 0.2 * fm.size:
                cells.append(cov[ya:yb, xa:xb][fm].mean())
    cells = np.array(cells) if cells else np.zeros(1)
    out.update(grid_min=float(cells.min()), grid_mean=float(cells.mean()),
               grid_cv=float(cells.std() / (cells.mean() + 1e-9)), grid_empty=float((cells < 0.02).mean()))
    upper = np.zeros_like(fov); upper[y0:(y0 + y1) // 2] = True
    out["upper_lower_vessel_ratio"] = float(((seg & upper).sum() + 1) / ((seg & ~upper).sum() + 1))
    # time course of opacified area
    covt = (S[:, fov] > 3 * noise).mean(1)
    k_pk = int(np.argmax(covt))
    out.update(cov_peak=float(covt.max()), cov_auc=float(covt.mean()),
               cov_late=float(covt[int(0.75 * T):].mean() / (covt.max() + 1e-9)))
    # timing of opacified pixels (frame units)
    op = fov & (mop > 3 * noise)
    if op.sum() >= 50:
        ttp = np.argmax(S[:, op], axis=0).astype(float)
        out["ttp_iqr"] = float(np.subtract(*np.percentile(ttp, [75, 25])))
        out["ttp_late_frac"] = float((ttp > np.median(ttp) + 3).mean())
    else:
        out["ttp_iqr"] = None; out["ttp_late_frac"] = None
    if seg.sum() >= 20 and paren.any():
        vals = np.sort(mop[seg])[::-1]
        art = seg & (mop >= vals[max(5, int(0.01 * vals.size)) - 1])
        a = S[:, art].mean(1); p = S[:, paren].mean(1)
        a, p = a - np.median(a[:2]), p - np.median(p[:2])
        out["paren_delay"] = float(np.argmax(p) - np.argmax(a))
        aa = float(np.clip(a, 0, None).sum())
        out["paren_art_auc"] = float(np.clip(p, 0, None).sum() / aa) if aa > 0 else None
        out["cov_peak_after_art"] = float(k_pk - np.argmax(a))
    else:
        out["paren_delay"] = out["paren_art_auc"] = out["cov_peak_after_art"] = None
    return out


def main(split: str):
    if split == "test":
        sha_file = FROZEN / "FROZEN_SHA256"
        if not sha_file.exists():
            sys.exit("Refusing: the V6 model is not frozen (v6_onesided/frozen/FROZEN_SHA256 missing).")
        h = hashlib.sha256((FROZEN / "model.json").read_bytes()).hexdigest()
        if h != sha_file.read_text().strip():
            sys.exit("Refusing: frozen model hash mismatch.")
    elif split != "dev":
        sys.exit("usage: python -m v6_onesided.features dev|test")
    EV.mkdir(parents=True, exist_ok=True)
    out = EV / f"{split}_features.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(l)["file"] for l in out.read_text(encoding="utf-8").splitlines() if l.strip()}
    names = runs(split)
    z = zipfile.ZipFile(ZIP)
    print(f"{split}: {len(names)} runs, {len(done)} done", flush=True)
    with out.open("a", encoding="utf-8") as fo:
        for i, n in enumerate(names):
            if n in done:
                continue
            m = NAME.search(n)
            rec = {"file": n, "case": m.group(1), "view": m.group(3), "phase": m.group(4)}
            if split == "dev":
                rec["grade"] = m.group(2)                 # TEST grades are attached only at scoring time
            t0 = time.perf_counter()
            try:
                rec.update(features(read_nifti(gzip.decompress(z.read(n))), m.group(3)))
                rec["status"] = "ok"
            except Exception as e:                       # noqa: BLE001 - recorded as a failure per protocol
                rec.update(status="failed", error=f"{type(e).__name__}: {e}")
            rec["seconds"] = round(time.perf_counter() - t0, 2)
            fo.write(json.dumps(rec) + "\n"); fo.flush()
            if i % 25 == 0:
                print(i, n.split("/")[-1], rec["status"], rec["seconds"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
