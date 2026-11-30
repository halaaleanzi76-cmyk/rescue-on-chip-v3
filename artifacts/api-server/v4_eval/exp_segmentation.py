"""Experiment A — vessel segmentation on REAL DSA (DIAS test split, 20 sequences; never used for training/tuning),
compared with classical baselines. Also runs the full V4 pipeline on real DIAS sequences (test + unlabelled) to record
how the guardrail behaves on real arterial-phase clips.

Run:  python -m v4_eval.exp_segmentation
"""
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from v4 import analyze, io_seq, vision
from v4_eval.dias import DIAS, scores, sequences, upsample

EV = Path(__file__).resolve().parents[3] / "docs" / "v4" / "evidence"
FIG = EV / "segmentation_examples"


def opac(frames):
    f, k = vision.downsample(frames)
    L = np.log(np.clip(f, 1, None))
    S = np.stack([ndimage.gaussian_filter(x, 12) - x for x in L]); S -= np.median(S, axis=(1, 2), keepdims=True)
    S = ndimage.gaussian_filter(S, (0.6, 1.0, 1.0))
    return S.max(0), S, k


def methods(frames):
    mop, S, k = opac(frames)
    out = {}
    out["V4 hybrid (Frangi features + ExtraTrees)"] = vision.segment_mop(mop, {"method": "hybrid"}, S)[0]
    out["Classical Frangi (best dev setting)"] = vision.segment_mop(mop, {"method": "classical", "sigmas": (0.8, 1.2, 2.0), "threshold": "quantile", "quantile": 0.90})[0]
    out["Otsu on max-opacification"] = mop > vision.otsu(mop)
    out["Top-10 % intensity"] = mop > np.quantile(mop, 0.90)
    return out, k


def ci(vals, n=2000, seed=0):
    rng = np.random.default_rng(seed); v = np.asarray(vals)
    b = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(n)]
    return [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]


def overlay(frame, pred, ref, path):
    g = np.clip((frame - frame.min()) / (np.ptp(frame) + 1e-9) * 255, 0, 255)
    rgb = np.stack([g, g, g], -1)
    rgb[pred & ref] = [36, 182, 183]; rgb[pred & ~ref] = [232, 120, 40]; rgb[~pred & ref] = [194, 65, 12]
    Image.fromarray(rgb.astype(np.uint8)[::2, ::2]).save(path)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    test = sequences("test")
    per = []
    for s in test:
        ms, k = methods(s["frames"])
        row = {"id": s["id"], "frames": int(len(s["frames"]))}
        for name, m in ms.items():
            pred = upsample(m, k, s["label"].shape)
            sc = scores(pred, s["label"])
            ncomp_p = ndimage.label(pred)[1]; ncomp_r = ndimage.label(s["label"])[1]
            row[name] = {**{x: float(v) for x, v in sc.items()}, "components_pred": int(ncomp_p), "components_ref": int(ncomp_r)}
            if name.startswith("V4"):
                row["_pred"] = pred
        per.append(row)
    names = [n for n in per[0] if n not in ("id", "frames", "_pred")]
    summary = {}
    for n in names:
        d = [r[n]["dice"] for r in per]
        summary[n] = {m: float(np.mean([r[n][m] for r in per])) for m in ("dice", "iou", "precision", "recall")}
        summary[n]["dice_ci95"] = ci(d); summary[n]["dice_median"] = float(np.median(d)); summary[n]["dice_min"] = float(min(d)); summary[n]["dice_max"] = float(max(d))
        summary[n]["fragmentation_ratio"] = float(np.mean([r[n]["components_pred"] / max(r[n]["components_ref"], 1) for r in per]))
    v4n = names[0]
    order = sorted(per, key=lambda r: r[v4n]["dice"])
    for tag, r in (("best", order[-1]), ("median", order[len(order) // 2]), ("worst", order[0])):
        s = next(x for x in test if x["id"] == r["id"])
        overlay(s["frames"].min(0), r["_pred"], s["label"], FIG / f"{tag}_{r['id']}_dice{r[v4n]['dice']:.2f}.png")
    # full pipeline on real DIAS (test + unlabelled): guardrail behaviour on real arterial-phase clips
    real = []
    unl = sorted({int(p.stem.split('_s')[1].split('_')[0]) for p in (DIAS / "unlabeled_DSA").glob("*.png")})
    pool = [(s["id"], s["frames"]) for s in test]
    for sid in unl:
        fr = sorted((DIAS / "unlabeled_DSA").glob(f"image_s{sid}_i*.png"), key=lambda p: int(p.stem.split("_i")[1]))
        pool.append((f"unlabeled_s{sid}", np.stack([np.asarray(Image.open(p).convert("L"), dtype=np.float64) for p in fr])))
    for sid, frames in pool:
        seq = io_seq.Sequence(frames, np.arange(len(frames)) / 4.0, "dias", {"presubtracted": True},
                              ["No frame timing in source PNG sequence; 4 frames/s assumed."])
        t0 = time.perf_counter()
        out, _ = analyze.run(seq)
        real.append({"id": sid, "frames": int(len(frames)), "color": out["color"], "outcome": out["outcome"], "reliability": out["reliability"],
                     "reasons": out["abstain_reasons"][:3], "compute_s": time.perf_counter() - t0})
    res = {"dataset": "DIAS (CC BY 4.0, doi:10.5281/zenodo.11401368), official test split", "n_test_sequences": len(test),
           "patient_ids_available": False, "summary": summary,
           "per_sequence": [{k: v for k, v in r.items() if k != "_pred"} for r in per],
           "real_pipeline_runs": real, "real_pipeline_counts": {o: sum(1 for r in real if r["outcome"] == o) for o in ("ABSTAIN", "NEGATIVE", "POSITIVE")}}
    (EV / "exp_A_segmentation.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    for n, s in summary.items():
        print(f"{n:45s} Dice {s['dice']:.3f} {s['dice_ci95']} IoU {s['iou']:.3f} P {s['precision']:.3f} R {s['recall']:.3f} frag {s['fragmentation_ratio']:.2f}")
    print("real DIAS full-pipeline outcomes:", res["real_pipeline_counts"], "of", len(real))


if __name__ == "__main__":
    main()
