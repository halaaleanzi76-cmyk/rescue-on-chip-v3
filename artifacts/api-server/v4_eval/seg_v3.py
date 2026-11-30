"""Vessel segmentation v3 (pre-registered: docs/v4/SEG_V3_PREREGISTRATION.md, commit b0cf046).

    python -m v4_eval.seg_v3 train   # DIAS training + validation only; freezes (refuses if frozen)
    python -m v4_eval.seg_v3 test    # requires the freeze; scores the DIAS test split ONCE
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
from v4_eval.dias import scores, sequences, upsample
from v4_eval.seg_v2 import label_at

ROOT = Path(__file__).resolve().parents[3]
MODELS = Path(__file__).resolve().parents[1] / "v4" / "models"
WEIGHTS, META = MODELS / "seg_v3_unet.pt", MODELS / "seg_v3_unet.json"
EV = ROOT / "docs" / "v4" / "evidence"
RES = EV / "seg_v3_test_results.json"
LOG = ROOT / "docs" / "v4" / "logs" / "seg_v3_train.log"
SEED, CROP, MAX_EPOCHS, MAX_SECONDS, BATCH, STEPS = 20261130, 256, 400, 150 * 60, 4, 16
THRESHOLDS = (0.3, 0.4, 0.5, 0.6, 0.7)


def channels(frames):
    f, k = vision.downsample(np.asarray(frames, np.float64))
    L = np.log(np.clip(f, 1, None))
    S = np.stack([ndimage.gaussian_filter(x, 12) - x for x in L]); S -= np.median(S, axis=(1, 2), keepdims=True)
    S = ndimage.gaussian_filter(S, (0.6, 1.0, 1.0))
    tmin = np.argmin(f, axis=0).astype(np.float64) / max(len(f) - 1, 1)
    ch = np.stack([f.min(0), S.max(0), S.std(0), f.mean(0), tmin])
    ch = (ch - ch.mean(axis=(1, 2), keepdims=True)) / (ch.std(axis=(1, 2), keepdims=True) + 1e-6)
    return ch.astype(np.float32), k


def build(cin=5, c=32):
    import torch
    import torch.nn as nn

    def blk(i, o):
        return nn.Sequential(nn.Conv2d(i, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(inplace=True),
                             nn.Conv2d(o, o, 3, padding=1), nn.BatchNorm2d(o), nn.ReLU(inplace=True))

    class UNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.e = nn.ModuleList([blk(cin, c), blk(c, 2 * c), blk(2 * c, 4 * c), blk(4 * c, 8 * c)])
            self.up = nn.ModuleList([nn.ConvTranspose2d(8 * c, 4 * c, 2, 2), nn.ConvTranspose2d(4 * c, 2 * c, 2, 2),
                                     nn.ConvTranspose2d(2 * c, c, 2, 2)])
            self.d = nn.ModuleList([blk(8 * c, 4 * c), blk(4 * c, 2 * c), blk(2 * c, c)])
            self.out = nn.Conv2d(c, 1, 1)

        def forward(self, x):
            skips = []
            for i, e in enumerate(self.e):
                x = e(x)
                if i < 3:
                    skips.append(x); x = nn.functional.max_pool2d(x, 2)
            for u, d in zip(self.up, self.d):
                x = u(x); x = d(torch.cat([x, skips.pop()], 1))
            return self.out(x)
    return UNet()


def _pred1(model, ch):
    import torch
    H, W = ch.shape[1:]
    ph, pw = (-H) % 8, (-W) % 8
    x = torch.from_numpy(np.ascontiguousarray(np.pad(ch, ((0, 0), (0, ph), (0, pw)), mode="reflect")))[None]
    with torch.no_grad():
        return torch.sigmoid(model(x))[0, 0].numpy()[:H, :W]


def predict(model, ch, tta=True):
    model.eval()
    if not tta:
        return _pred1(model, ch)
    acc = np.zeros(ch.shape[1:], np.float64)
    for r in range(4):
        for flip in (False, True):
            x = np.rot90(ch, r, (1, 2))
            if flip:
                x = x[:, :, ::-1]
            p = _pred1(model, np.ascontiguousarray(x))
            if flip:
                p = p[:, ::-1]
            acc += np.rot90(p, -r)
    return acc / 8


def mean_dice(model, data, thr, tta=False):
    return float(np.mean([scores(upsample(predict(model, ch, tta) > thr, k, lab.shape), lab)["dice"] for ch, k, lab in data]))


def train(resume=False):
    import os
    import torch
    if META.exists():
        sys.exit("Already frozen; refusing to retrain.")
    torch.manual_seed(SEED); rng = np.random.default_rng(SEED); torch.set_num_threads(4)
    tr = [(lambda c: (c[0], label_at(s["label"], c[1], c[0].shape[1:])))(channels(s["frames"])) for s in sequences("training")]
    va = [(lambda c: (c[0], c[1], s["label"]))(channels(s["frames"])) for s in sequences("validation")]
    model = build(); opt = torch.optim.AdamW(model.parameters(), 1e-3, weight_decay=1e-4)
    bce = torch.nn.BCEWithLogitsLoss()
    best, best_state, t0, log = -1.0, None, time.perf_counter(), []
    start_ep = 0
    if resume:                                    # amendment 1: continue from the best checkpoint, remaining budget
        ck = MODELS / "seg_v3_checkpoint.pt"
        model.load_state_dict(torch.load(ck)); best_state = {k: v.clone() for k, v in model.state_dict().items()}
        best = float(os.environ.get("SEG_V3_BEST", "0.7628")); done = float(os.environ.get("SEG_V3_ELAPSED", "2975"))
        start_ep = int(os.environ.get("SEG_V3_START_EPOCH", "46"))
        t0 -= done                                # elapsed time counts against the 150-minute budget
    for ep in range(start_ep, MAX_EPOCHS):
        frac = min((time.perf_counter() - t0) / MAX_SECONDS, 1.0)
        for g in opt.param_groups:
            g["lr"] = 1e-3 * 0.5 * (1 + math.cos(math.pi * frac))       # cosine decay over the time budget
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
                x = x * rng.uniform(0.9, 1.1) + rng.normal(0, 0.05)          # light intensity jitter
                xb.append(np.ascontiguousarray(x, np.float32)); yb.append(np.ascontiguousarray(y))
            xb, yb = torch.from_numpy(np.stack(xb)), torch.from_numpy(np.stack(yb))[:, None]
            out = model(xb); p = torch.sigmoid(out)
            loss = bce(out, yb) + 1 - (2 * (p * yb).sum() + 1) / (p.sum() + yb.sum() + 1)
            opt.zero_grad(); loss.backward(); opt.step()
        vd = mean_dice(model, va, 0.5)
        log.append({"epoch": ep, "loss": float(loss), "val_dice@0.5": vd, "seconds": round(time.perf_counter() - t0)})
        print(log[-1], flush=True)
        if vd > best:
            best, best_state = vd, {k: v.clone() for k, v in model.state_dict().items()}
            torch.save(best_state, MODELS / "seg_v3_checkpoint.pt")       # resumable record, not the frozen model
        if time.perf_counter() - t0 > MAX_SECONDS:
            break
    model.load_state_dict(best_state)
    thr_scores = {t: mean_dice(model, va, t, tta=True) for t in THRESHOLDS}
    thr = max(thr_scores, key=thr_scores.get)
    torch.save(best_state, WEIGHTS)
    meta = {"threshold": thr, "val_dice_tta_by_threshold": thr_scores, "best_val_dice@0.5_no_tta": best, "epochs_run": len(log),
            "weights_sha256": hashlib.sha256(WEIGHTS.read_bytes()).hexdigest(), "seed": SEED,
            "preregistration": "docs/v4/SEG_V3_PREREGISTRATION.md (b0cf046)"}
    META.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    LOG.write_text("\n".join(json.dumps(l) for l in log), encoding="utf-8")
    (MODELS / "seg_v3_checkpoint.pt").unlink(missing_ok=True)
    print("FROZEN", json.dumps(meta, indent=1))


def test():
    import torch
    if RES.exists():
        sys.exit("Test split already scored for v3; refusing to re-score.")
    meta = json.loads(META.read_text(encoding="utf-8"))
    assert hashlib.sha256(WEIGHTS.read_bytes()).hexdigest() == meta["weights_sha256"], "weights changed after freeze"
    m = build(); m.load_state_dict(torch.load(WEIGHTS)); m.eval()
    rows = []
    for s in sequences("test"):
        ch, k = channels(s["frames"])
        pred = upsample(predict(m, ch, True) > meta["threshold"], k, s["label"].shape)
        rows.append({"id": s["id"], **{a: float(b) for a, b in scores(pred, s["label"]).items()}})
    d = np.array([r["dice"] for r in rows]); rng = np.random.default_rng(1)
    bs = [d[rng.integers(0, len(d), len(d))].mean() for _ in range(2000)]
    ci = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
    res = {"n": len(rows), "dice_mean": float(d.mean()), "dice_ci95": ci, "dice_median": float(np.median(d)),
           "iou_mean": float(np.mean([r["iou"] for r in rows])), "threshold": meta["threshold"],
           "weights_sha256": meta["weights_sha256"], "v2_dice_mean": 0.7191, "published_best_dias": 0.7822,
           "team_aim_0_80_met": bool(d.mean() >= 0.80), "better_than_v2_supported": bool(ci[0] > 0.7191),
           "test_split_use": "second use (v2 first); disclosed in the pre-registration", "per_sequence": rows}
    RES.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_sequence"}, indent=1))


if __name__ == "__main__":
    {"train": train, "resume": lambda: train(resume=True), "test": test}[sys.argv[1]]()
