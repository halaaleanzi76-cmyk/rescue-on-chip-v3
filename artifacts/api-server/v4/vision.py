"""Engine 1 — automatic vascular extraction from a DSA sequence (classical computer vision; computed from the input).

Pipeline: frame validation -> rigid motion correction (phase correlation) -> log-subtraction against a pre-contrast
mask -> denoising -> contrast enhancement -> multiscale Hessian (Frangi) vesselness on the maximum-opacification image
-> Otsu threshold + small-object removal -> hemispheric territories -> temporal contrast curves -> time-to-peak map.

Important: vessel segmentation visualizes opacified vessels; it does NOT measure tissue perfusion.
"""
from __future__ import annotations

import base64
import io
import math

from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy import ndimage

# ------------------------------------------------------------------ helpers
# Thread pool for independent per-frame / per-feature work. NumPy FFT and scipy.ndimage release the GIL, so this is
# parallel; every element is computed by exactly the same code as before, so results are bit-identical.
_POOL = ThreadPoolExecutor(max_workers=4)


def pmap(fn, items):
    return list(_POOL.map(fn, items))


def gaussian_nd(x: np.ndarray, sigma) -> np.ndarray:
    """Same result as ndimage.gaussian_filter(x, sigma) (default mode/truncate), with each 1-D pass split into
    independent chunks along another axis and run in threads. Each 1-D line is filtered exactly as before."""
    x = np.asarray(x, dtype=np.float64)
    sig = list(sigma) if np.ndim(sigma) else [sigma] * x.ndim
    cur = x
    for ax, sg in enumerate(sig):
        if sg <= 1e-15:
            continue
        split = next(a for a in range(x.ndim) if a != ax and x.shape[a] >= 4) if x.ndim > 1 else None
        out = np.empty_like(cur)
        if split is None:
            out[...] = ndimage.gaussian_filter1d(cur, sg, axis=ax)
        else:
            n = cur.shape[split]; bounds = np.linspace(0, n, 5).astype(int)
            def job(k, cur=cur, out=out, ax=ax, sg=sg, split=split):
                sl = [slice(None)] * cur.ndim; sl[split] = slice(bounds[k], bounds[k + 1]); sl = tuple(sl)
                out[sl] = ndimage.gaussian_filter1d(cur[sl], sg, axis=ax)
            pmap(job, range(4))
        cur = out
    return cur if cur is not x else x.copy()


def otsu(x: np.ndarray, bins=256) -> float:
    x = x[np.isfinite(x)]
    if x.size == 0 or x.max() == x.min():
        return float("inf")
    h, e = np.histogram(x, bins=bins)
    c = (e[:-1] + e[1:]) / 2
    w0 = np.cumsum(h); w1 = w0[-1] - w0
    m0 = np.cumsum(h * c) / np.maximum(w0, 1); m1 = (np.sum(h * c) - np.cumsum(h * c)) / np.maximum(w1, 1)
    return float(c[np.argmax(w0 * w1 * (m0 - m1) ** 2)])


def phase_shift(ref: np.ndarray, img: np.ndarray, F_ref: np.ndarray | None = None) -> tuple[float, float, float]:
    """Translation (dy, dx) aligning img to ref via phase correlation with sub-pixel parabolic peak refinement.
    F_ref (FFT of the mean-removed reference) can be passed to avoid recomputing it for every frame (same result)."""
    if F_ref is None:
        F_ref = np.fft.fft2(ref - ref.mean())
    F = F_ref * np.conj(np.fft.fft2(img - img.mean()))
    F /= np.abs(F) + 1e-9
    r = np.real(np.fft.ifft2(F))
    i = np.unravel_index(np.argmax(r), r.shape)
    sub = []
    for ax in (0, 1):
        n = r.shape[ax]
        im = list(i); ip = list(i)
        im[ax] = (i[ax] - 1) % n; ip[ax] = (i[ax] + 1) % n
        y0, y1, y2 = r[tuple(im)], r[i], r[tuple(ip)]
        den = y0 - 2 * y1 + y2
        sub.append(0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0)
    dy, dx = [((v + s // 2) % s) - s // 2 + o for v, s, o in zip(i, r.shape, sub)]
    return float(dy), float(dx), float(r.max() / (np.abs(r).mean() * r.size ** 0.5 + 1e-9))


def highpass(img: np.ndarray) -> np.ndarray:
    """Bone/edge structure for registration (suppresses slowly varying contrast and illumination)."""
    return ndimage.gaussian_filter(img, 1.0) - ndimage.gaussian_filter(img, 6.0)


def frangi(img: np.ndarray, sigmas=(1.0, 1.5, 2.5, 3.5), beta=0.5, c_frac=0.5) -> np.ndarray:
    """Multiscale Hessian vesselness for bright tubular structures (Frangi et al. 1998)."""
    out = np.zeros_like(img)
    for s in sigmas:
        Hrr = ndimage.gaussian_filter(img, s, order=(2, 0)) * s * s
        Hcc = ndimage.gaussian_filter(img, s, order=(0, 2)) * s * s
        Hrc = ndimage.gaussian_filter(img, s, order=(1, 1)) * s * s
        tmp = np.sqrt((Hrr - Hcc) ** 2 + 4 * Hrc ** 2)
        l1, l2 = (Hrr + Hcc + tmp) / 2, (Hrr + Hcc - tmp) / 2
        swap = np.abs(l1) > np.abs(l2)
        a1, a2 = np.where(swap, l2, l1), np.where(swap, l1, l2)          # |a1| <= |a2|
        Rb = (a1 / (a2 + 1e-12)) ** 2
        S2 = a1 ** 2 + a2 ** 2
        c = c_frac * math.sqrt(S2.max()) + 1e-12
        v = np.exp(-Rb / (2 * beta ** 2)) * (1 - np.exp(-S2 / (2 * c ** 2)))
        v[a2 > 0] = 0                                                       # bright vessels: negative curvature
        out = np.maximum(out, v)
    return out


def png_b64(img: np.ndarray, rgba=False) -> str:
    from PIL import Image
    buf = io.BytesIO()
    Image.fromarray(img.astype(np.uint8), "RGBA" if rgba else "L").save(buf, "PNG", optimize=False)
    return base64.b64encode(buf.getvalue()).decode()


def colormap(v: np.ndarray) -> np.ndarray:
    """Perceptually ordered teal->yellow->red map for early->late time-to-peak (0..1)."""
    stops = np.array([[8, 127, 140], [36, 182, 183], [245, 200, 66], [232, 120, 40], [194, 65, 12]], float)
    x = np.clip(v, 0, 1) * (len(stops) - 1)
    i = np.clip(np.floor(x).astype(int), 0, len(stops) - 2)
    f = (x - i)[..., None]
    return stops[i] * (1 - f) + stops[i + 1] * f


# ------------------------------------------------------------------ main extraction


MAX_SIDE = 1024
BG_RAW_MIN = 0.05      # log-intensity std of the smoothed first frame; set from development data (see calibration)


def downsample(frames: np.ndarray) -> tuple[np.ndarray, int]:
    T, H, W = frames.shape
    k = int(math.ceil(max(H, W) / MAX_SIDE))
    if k <= 1:
        return frames, 1
    Hc, Wc = (H // k) * k, (W // k) * k
    return frames[:, :Hc, :Wc].reshape(T, Hc // k, k, Wc // k, k).mean(axis=(2, 4)), k


def dark_energy(L: np.ndarray) -> np.ndarray:
    """Per-frame energy of small dark (contrast-filled) structures: mean positive black-top-hat of the log image."""
    return np.array([np.clip(ndimage.gaussian_filter(Lk, 8) - Lk, 0, None).mean() for Lk in L])


def background_structure(L0: np.ndarray) -> float:
    """Large-scale anatomical background (skull/bone) in the log image; ~0 for already-subtracted DSA."""
    return float(np.std(ndimage.gaussian_filter(L0, 16)))


def mask_available(L: np.ndarray) -> tuple[bool, int]:
    """Mask subtraction is used only for RAW runs: anatomical background present AND the run starts (nearly) free of
    contrast with opacification rising later. Already-subtracted runs are never re-subtracted."""
    if background_structure(L[0]) < BG_RAW_MIN:
        return False, 0
    E = dark_energy(L[:, ::2, ::2])
    E = E - E.min()
    if E.max() <= 0:
        return False, 0
    rise = np.flatnonzero(E > 0.35 * E.max())
    first = int(rise[0]) if rise.size else 0
    return (first >= 1 and E[0] < 0.35 * E.max()), int(np.clip(first, 1, 4))


_MODEL = None


def seg_model():
    global _MODEL
    if _MODEL is None:
        from pathlib import Path
        p = Path(__file__).resolve().parent / "models" / "seg_extratrees.joblib"
        if p.exists():
            import joblib
            _MODEL = joblib.load(p)
            _MODEL["model"].set_params(n_jobs=4)   # threaded tree evaluation: identical probabilities, ~3x faster
        else:
            _MODEL = False
    return _MODEL


def forest_proba(model, X: np.ndarray) -> np.ndarray:
    """Forest class probabilities with trees evaluated in threads but summed in FIXED tree order, then divided by
    the number of trees -- the exact arithmetic of sklearn's single-threaded predict_proba (deterministic; the
    threaded sklearn path sums in completion order, which can change the last floating-point bit)."""
    X32 = np.ascontiguousarray(X, dtype=np.float32)
    parts = pmap(lambda e: e.predict_proba(X32, check_input=False), model.estimators_)
    out = np.zeros_like(parts[0])
    for p in parts:
        out += p
    out /= len(model.estimators_)
    return out


def pixel_features(mop: np.ndarray, S: np.ndarray | None = None) -> np.ndarray:
    """Engineered per-pixel features (shared by training and inference)."""
    p1, p99 = np.percentile(mop, [1, 99.7])
    enh = np.clip((mop - p1) / (p99 - p1 + 1e-12), 0, 1)
    jobs = [lambda: ndimage.gaussian_filter(enh, 1.0), lambda: ndimage.gaussian_filter(enh, 3.0),
            lambda: enh - ndimage.gaussian_filter(enh, 6.0), lambda: ndimage.gaussian_gradient_magnitude(enh, 1.0)]
    jobs += [(lambda sgm=sgm: frangi(enh, sigmas=(sgm,))) for sgm in (0.8, 1.2, 2.0, 3.0)]
    feats = [enh] + pmap(lambda j: j(), jobs)
    if S is not None and len(S) > 1:
        sd = S.std(0); feats.append(sd / (np.percentile(sd, 99.7) + 1e-12))
        mn = S.mean(0); feats.append(mn / (np.percentile(np.abs(mn), 99.7) + 1e-12))
    else:
        feats += [np.zeros_like(enh), np.zeros_like(enh)]
    return np.stack(feats, -1)


def segment_mop(mop: np.ndarray, cfg_seg: dict | None = None, S: np.ndarray | None = None):
    """Vessel segmentation on the maximum-opacification image; returns (mask, vesselness, enhanced image)."""
    cfg_seg = cfg_seg or {}
    m = seg_model() if cfg_seg.get("method", "auto") in ("auto", "hybrid") else False
    if m:
        F = pixel_features(mop, S)
        prob = forest_proba(m["model"], F.reshape(-1, F.shape[-1]))[:, 1].reshape(mop.shape)
        seg = prob > cfg_seg.get("prob_threshold", m["threshold"])
        lab, nlab = ndimage.label(seg)
        if nlab:
            sizes = ndimage.sum(seg, lab, range(1, nlab + 1))
            seg = np.isin(lab, 1 + np.flatnonzero(sizes >= max(10, 0.0005 * mop.size)))
        p1, p99 = np.percentile(mop, [1, 99.7])
        return seg, prob, np.clip((mop - p1) / (p99 - p1 + 1e-12), 0, 1)
    H, W = mop.shape
    scale = max(1.0, max(H, W) / 256) if cfg_seg.get("scale_sigmas", False) else 1.0
    sig = tuple(x * scale for x in cfg_seg.get("sigmas", (1.0, 1.5, 2.5, 3.5)))
    p1, p99 = np.percentile(mop, [1, 99.7])
    enh = np.clip((mop - p1) / (p99 - p1 + 1e-12), 0, 1)
    ves = frangi(enh, sigmas=sig)
    pos = ves[ves > 1e-4]
    if cfg_seg.get("threshold") == "quantile" and pos.size:
        thr = float(np.quantile(ves, cfg_seg.get("quantile", 0.92)))
    else:
        thr = otsu(pos) * cfg_seg.get("otsu_factor", 1.0) if pos.size else float("inf")
    seg = ves > thr
    lab, nlab = ndimage.label(seg)
    if nlab:
        sizes = ndimage.sum(seg, lab, range(1, nlab + 1))
        seg = np.isin(lab, 1 + np.flatnonzero(sizes >= max(20, 0.002 * H * W)))
    return seg, ves, enh


def extract(frames: np.ndarray, times: np.ndarray, max_preview=256, cfg_seg: dict | None = None,
            presubtracted: bool = False) -> dict:
    """presubtracted must be DECLARED (metadata / user): automatic raw-vs-subtracted detection was not separable on
    the development data (see 06_SEGMENTATION_VALIDATION.md), so it is not guessed."""
    frames, ds = downsample(np.nan_to_num(frames.astype(np.float64), nan=0.0))
    T, H, W = frames.shape
    f = frames.copy()
    q = {"downsample_factor": ds}
    # 1. frame validity: blank / saturated / non-finite frames
    fstd = f.reshape(T, -1).std(1)
    bad = (fstd < 1e-3 * (np.median(fstd) + 1e-9)) | ~np.isfinite(frames.reshape(T, -1)).all(1)
    q["bad_frames"] = int(bad.sum())
    good = ~bad
    if good.sum() < 4:
        return {"ok": False, "reason": "Fewer than 4 usable frames.", "quality": q}
    f, t = f[good], times[good]
    # 2. motion correction (rigid translation to the first usable frame)
    ref = highpass(np.log(np.clip(f[0], 1, None)))
    F_ref = np.fft.fft2(ref - ref.mean())
    def _reg(k):
        dy, dx, c = phase_shift(ref, highpass(np.log(np.clip(f[k], 1, None))), F_ref)
        if max(abs(dy), abs(dx)) < 0.5:        # below half a pixel: treat as no motion
            dy = dx = 0.0
        return dy, dx, c, (ndimage.shift(f[k], (dy, dx), order=1, mode="nearest") if (dy or dx) else None)
    res = pmap(_reg, range(len(f)))           # frames are independent (ref is fixed before the loop)
    shifts, conf = [], []
    for k, (dy, dx, c, moved) in enumerate(res):
        shifts.append((dy, dx)); conf.append(c)
        if moved is not None:
            f[k] = moved
    sh = np.array(shifts)
    q["max_shift_px"] = float(np.abs(sh).max()); q["motion_frames"] = int((np.abs(sh).max(1) > 0.5).sum())
    q["registration"] = "sub-pixel phase correlation on high-pass log frames"
    # 3. opacification signal. Raw run: log-subtraction against a pre-contrast mask. Pre-subtracted run: darkening
    #    relative to a smooth local background (no mask frame exists).
    L = np.log(np.clip(f, 1, None))
    q["presubtracted"] = bool(presubtracted)
    if presubtracted:
        n_mask = 0
        S = np.stack(pmap(lambda Lk: ndimage.gaussian_filter(Lk, 12) - Lk, L))
        S -= np.median(S, axis=(1, 2), keepdims=True)
    else:
        glob = -(L.reshape(len(L), -1).mean(1))
        glob = glob - glob[:2].mean()
        rise = np.flatnonzero(glob > 0.15 * (glob.max() + 1e-12))
        n_mask = int(np.clip((rise[0] if rise.size else 2), 1, 4))
        mask = np.median(L[:n_mask], 0)
        S = mask[None] - L                               # positive = contrast (iodine attenuation)
    q["mask_frames"] = n_mask
    # 4. denoising (spatial gaussian + light temporal smoothing)
    S = gaussian_nd(S, (0.6, 1.0, 1.0))
    # 5. maximum-opacification image and vesselness
    mop = S.max(0)                                       # maximum opacification (S is already temporally smoothed)
    alt = dict(cfg_seg or {}); alt["method"] = "classical"; alt.setdefault("sigmas", (0.8, 1.2, 2.0)); alt.setdefault("threshold", "quantile"); alt.setdefault("quantile", 0.90)
    fut_alt = _POOL.submit(segment_mop, mop, alt)  # independent of the main segmentation
    seg, ves, enh = segment_mop(mop, cfg_seg, S)
    # segmentation stability: Dice between the main segmentation and an independent classical (Frangi) segmentation
    seg2, ves2, _ = fut_alt.result()
    inter = (seg & seg2).sum()
    q["seg_stability_dice"] = float(2 * inter / (seg.sum() + seg2.sum() + 1e-9))
    q["vessel_fraction"] = float(seg.mean())
    # tubularity: share of vesselness mass inside the segmentation (high for real vessel trees)
    q["tubularity"] = float(ves[seg].sum() / (ves.sum() + 1e-12))
    # 6. territories: midline from the trunk (column of maximum vessel density in the lower third), left / right halves
    cols = seg[int(H * 0.66):].sum(0)
    mid = int(np.argmax(ndimage.uniform_filter1d(cols.astype(float), 9))) if cols.any() else W // 2
    if abs(mid - W / 2) > W * 0.25:
        mid = W // 2
    yy, xx = np.mgrid[0:H, 0:W]
    upper = yy < int(H * 0.62)
    territory = {"left": upper & (xx < mid), "right": upper & (xx >= mid)}
    dil = ndimage.binary_dilation(seg, iterations=2)
    curves = {}
    bgm = ~ndimage.binary_dilation(dil, iterations=6)
    S0 = S[:max(n_mask, 1)]
    noise_sd = float(np.std((S0 - ndimage.gaussian_filter(S0, (0, 6, 6)))[:, bgm])) if bgm.any() else 1.0
    for side, m in territory.items():
        vroi = seg & m                                   # vessel ROI
        proi = m & ~dil & (mop > np.percentile(mop[m & ~dil], 60) if (m & ~dil).any() else m)   # parenchymal ROI
        curves[side] = {
            "vessel": S[:, vroi].mean(1).tolist() if vroi.any() else [0.0] * len(t),
            "parenchyma": S[:, proi].mean(1).tolist() if proi.any() else [0.0] * len(t),
            "vessel_px": int(vroi.sum()), "parenchyma_px": int(proi.sum()),
        }
    q["noise_sd"] = noise_sd
    peak_sig = max(max(curves[s]["vessel"]) for s in curves)
    q["snr"] = float(peak_sig / (noise_sd + 1e-9))
    # 7. time-to-peak parametric map (colour-coded contrast-flow visualisation)
    ttp_idx = np.argmax(S, axis=0)
    ttp = t[ttp_idx]
    show = dil | (mop > np.percentile(mop, 85))
    tn = (ttp - t.min()) / (t.max() - t.min() + 1e-9)
    rgb = colormap(tn)
    rgba = np.concatenate([rgb, (show * 215)[..., None]], axis=-1)
    # previews (downsampled)
    step = max(1, int(math.ceil(max(H, W) / max_preview)))
    raw_g = np.nan_to_num(frames[good][:, ::step, ::step].astype(np.float64))
    lo, hi = np.percentile(raw_g[::4], [1, 99.5])          # one global window for the whole run
    s_hi = float(np.percentile(S[::4, ::2, ::2], 99.8)) + 1e-12
    raw_prev = pmap(lambda fr: png_b64(np.clip((fr - lo) / (hi - lo + 1e-12) * 255, 0, 255)), raw_g)
    proc_prev = pmap(lambda sk: png_b64(255 - np.clip(sk[::step, ::step] / s_hi * 255, 0, 255)), S)
    seg_rgba = np.zeros((H, W, 4)); seg_rgba[seg] = [36, 182, 183, 200]
    roi_box = {}
    for side, m in territory.items():
        ys, xs = np.nonzero(m & dil)
        if ys.size:
            roi_box[side] = [int(xs.min() / step), int(ys.min() / step), int(xs.max() / step), int(ys.max() / step)]
    return {
        "ok": True, "times": t.tolist(), "curves": curves, "quality": q, "midline_px": mid,
        "segmentation": seg, "ttp_map": ttp, "mop": mop,
        "preview": {"raw": raw_prev, "processed": proc_prev, "overlay": png_b64(seg_rgba[::step, ::step], rgba=True),
                    "ttp_map": png_b64(rgba[::step, ::step], rgba=True), "roi_box": roi_box, "width": int(math.ceil(W / step)),
                    "height": int(math.ceil(H / step)), "ttp_range_s": [float(t.min()), float(t.max())]},
    }
