"""Vessel segmentation v4 — temporal-input U-Net ensemble (pre-registered: docs/v4/SEG_V4_ENSEMBLE_PREREGISTRATION.md, 7765a3b).

    python -m v4_eval.seg_v4 train    # trains members 1..3 (resumable: skips frozen members), then freezes the ensemble
    python -m v4_eval.seg_v4 test     # scores the DIAS test split ONCE
"""
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy import ndimage

from v4 import vision
from v4_eval import seg_v3
from v4_eval.dias import scores, sequences, upsample
from v4_eval.seg_v2 import label_at

ROOT = Path(__file__).resolve().parents[3]
MODELS = Path(__file__).resolve().parents[1] / "v4" / "models"
META = MODELS / "seg_v4_ensemble.json"
EV = ROOT / "docs" / "v4" / "evidence"
RES = EV / "seg_v4_test_results.json"
LOGD = ROOT / "docs" / "v4" / "logs"
SEEDS = (20261201, 20261202, 20261203)
CROP, MAX_EPOCHS, MAX_SECONDS, BATCH, STEPS = 256, 400, 140 * 60, 4, 16
THRESHOLDS = (0.3, 0.4, 0.5, 0.6, 0.7)


def channels(frames):
    """13 channels: v3's five + S resampled to 8 frames (linear in time), each standardised per sequence."""
    f, k = vision.downsample(np.asarray(frames, np.float64))
    L = np.log(np.clip(f, 1, None))
    S = np.stack([ndimage.gaussian_filter(x, 12) - x for x in L]); S -= np.median(S, axis=(1, 2), keepdims=True)
    S = ndimage.gaussian_filter(S, (0.6, 1.0, 1.0))
    tmin = np.argmin(f, axis=0).astype(np.float64) / max(len(f) - 1, 1)
    T = len(S); pos = np.linspace(0, T - 1, 8)
    S8 = np.stack([S[int(np.floor(p))] * (1 - (p - np.floor(p))) + S[min(int(np.floor(p)) + 1, T - 1)] * (p - np.floor(p)) for p in pos])
    ch = np.concatenate([np.stack([f.min(0), S.max(0), S.std(0), f.mean(0), tmin]), S8])
    ch = (ch - ch.mean(axis=(1, 2), keepdims=True)) / (ch.std(axis=(1, 2), keepdims=True) + 1e-6)
    return ch.astype(np.float32), k


def train_member(i, seed, tr, va):
    import torch
    wpath, mpath = MODELS / f"seg_v4_member{i}.pt", MODELS / f"seg_v4_member{i}.json"
    if mpath.exists():
        print(f"member {i} already trained", flush=True); return
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    model = seg_v3.build(cin=13); opt = torch.optim.AdamW(model.parameters(), 1e-3, weight_decay=1e-4)
    bce = torch.nn.BCEWithLogitsLoss()
    best, best_state, t0, log = -1.0, None, time.perf_counter(), []
    for ep in range(MAX_EPOCHS):
        frac = min((time.perf_counter() - t0) / MAX_SECONDS, 1.0)
        for g in opt.param_groups:
            g["lr"] = 1e-3 * 0.5 * (1 + math.cos(math.pi * frac))
        model.train()
        for _ in range(STEPS):
            xb, yb = [], []
            for _ in range(BATCH):
                ch, lab = tr[rng.integers(len(tr))]
                H, W = lab.shape
                y0, x0 = rng.integers(0, H - CROP + 1), rng.integers(0, W - CROP + 1)
                x, y = ch[:, y0:y0 + CROP, x0:x0 + CROP], lab[y0:y0 + CROP, x0:x0 + CROP].astype(np.float32)
                r = rng.integers(4); x, y = np.rot90(x, r, (1, 2)), np.rot90(y, r)
                if rng.random() < 0.5:
                    x, y = x[:, :, ::-1], y[:, ::-1]
                x = x * rng.uniform(0.9, 1.1) + rng.normal(0, 0.05)
                xb.append(np.ascontiguousarray(x, np.float32)); yb.append(np.ascontiguousarray(y))
            xb, yb = torch.from_numpy(np.stack(xb)), torch.from_numpy(np.stack(yb))[:, None]
            out = model(xb); p = torch.sigmoid(out)
            loss = bce(out, yb) + 1 - (2 * (p * yb).sum() + 1) / (p.sum() + yb.sum() + 1)
            opt.zero_grad(); loss.backward(); opt.step()
        vd = seg_v3.mean_dice(model, va, 0.5)
        log.append({"member": i, "epoch": ep, "loss": float(loss.detach()), "val_dice@0.5": vd, "seconds": round(time.perf_counter() - t0)})
        print(log[-1], flush=True)
        if vd > best:
            best, best_state = vd, {k: v.clone() for k, v in model.state_dict().items()}
            torch.save(best_state, MODELS / f"seg_v4_member{i}_checkpoint.pt")
        if time.perf_counter() - t0 > MAX_SECONDS:
            break
    torch.save(best_state, wpath)
    mpath.write_text(json.dumps({"member": i, "seed": seed, "best_val_dice@0.5": best, "epochs": len(log),
                                 "sha256": hashlib.sha256(wpath.read_bytes()).hexdigest()}, indent=1), encoding="utf-8")
    (LOGD / f"seg_v4_member{i}.log").write_text("\n".join(json.dumps(l) for l in log), encoding="utf-8")
    (MODELS / f"seg_v4_member{i}_checkpoint.pt").unlink(missing_ok=True)


def load_members():
    import torch
    ms = []
    for i in (1, 2, 3):
        m = seg_v3.build(cin=13); m.load_state_dict(torch.load(MODELS / f"seg_v4_member{i}.pt")); m.eval(); ms.append(m)
    v3 = seg_v3.build(); v3.load_state_dict(torch.load(seg_v3.WEIGHTS)); v3.eval()
    return ms, v3


def ensemble_prob(ms, v3, frames):
    ch13, k = channels(frames)
    ch5 = ch13[:5]
    p = sum(seg_v3.predict(m, ch13, True) for m in ms) + seg_v3.predict(v3, ch5, True)
    return p / (len(ms) + 1), k


def train():
    import torch
    if META.exists():
        sys.exit("Ensemble already frozen.")
    torch.set_num_threads(int(__import__('os').environ.get('SEG_THREADS', '8')))   # all cores (member 2 restarted on 8)
    tr = [(lambda c: (c[0], label_at(s["label"], c[1], c[0].shape[1:])))(channels(s["frames"])) for s in sequences("training")]
    va = [(lambda c: (c[0], c[1], s["label"]))(channels(s["frames"])) for s in sequences("validation")]
    for i, seed in zip((1, 2, 3), SEEDS):
        train_member(i, seed, tr, va)
    ms, v3 = load_members()
    vals = sequences("validation")
    probs = [(ensemble_prob(ms, v3, s["frames"]), s["label"]) for s in vals]
    thr_scores = {t: float(np.mean([scores(upsample(p > t, k, lab.shape), lab)["dice"] for (p, k), lab in probs])) for t in THRESHOLDS}
    thr = max(thr_scores, key=thr_scores.get)
    meta = {"threshold": thr, "val_dice_ensemble_by_threshold": thr_scores,
            "members": [json.loads((MODELS / f"seg_v4_member{i}.json").read_text()) for i in (1, 2, 3)],
            "v3_sha256": json.loads(seg_v3.META.read_text())["weights_sha256"],
            "preregistration": "docs/v4/SEG_V4_ENSEMBLE_PREREGISTRATION.md (7765a3b)"}
    META.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    print("FROZEN", json.dumps(meta, indent=1), flush=True)


def test():
    if RES.exists():
        sys.exit("Test split already scored for v4; refusing to re-score.")
    meta = json.loads(META.read_text(encoding="utf-8"))
    for mm in meta["members"]:
        assert hashlib.sha256((MODELS / f"seg_v4_member{mm['member']}.pt").read_bytes()).hexdigest() == mm["sha256"]
    assert hashlib.sha256(seg_v3.WEIGHTS.read_bytes()).hexdigest() == meta["v3_sha256"]
    ms, v3 = load_members()
    rows = []
    for s in sequences("test"):
        p, k = ensemble_prob(ms, v3, s["frames"])
        rows.append({"id": s["id"], **{a: float(b) for a, b in scores(upsample(p > meta["threshold"], k, s["label"].shape), s["label"]).items()}})
    d = np.array([r["dice"] for r in rows]); rng = np.random.default_rng(1)
    bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    res = {"n": len(rows), "dice_mean": float(d.mean()), "dice_ci95": ci, "dice_median": float(np.median(d)),
           "iou_mean": float(np.mean([r["iou"] for r in rows])), "threshold": meta["threshold"], "v3_dice_mean": 0.7607,
           "published_best_dias": 0.7822, "team_aim_0_80_met": bool(d.mean() >= 0.80),
           "better_than_v3_supported": bool(ci[0] > 0.7607), "test_split_use": "third use (v2, v3, v4); disclosed; final",
           "per_sequence": rows}
    RES.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_sequence"}, indent=1))


if __name__ == "__main__":
    {"train": train, "test": test}[sys.argv[1]]()
