"""numpy reimplementation of scikit-image 0.20 SLIC (the Cython loop ``_slic_cython``), operation by operation.

Written only for the worked maths: it follows ``skimage.segmentation.slic`` for a 2-D multichannel image
(depth 1, sigma 0, no mask, not SLIC-zero) so that every quantity of one assignment can be shown by hand.
It is checked against the library in ``compute.py`` and ``test_compute.py``; it is never used by the pipeline.
"""
from __future__ import annotations

import numpy as np

DBL_MAX = float(np.finfo(np.float64).max)


def grid_step_and_start(H: int, W: int, n_segments: int) -> tuple[int, int]:
    """In-plane step and first seed offset of ``regular_grid((1, H, W), n)``: step = round(sqrt(HW/N)),
    start = floor(sqrt(HW/N) / 2) (the floor is taken on the unrounded step)."""
    s = (H * W / n_segments) ** 0.5
    return int(np.round(s)), int(s // 2)


def grid_seeds(H: int, W: int, n_segments: int) -> tuple[np.ndarray, np.ndarray, int]:
    step, start = grid_step_and_start(H, W, n_segments)
    ys = np.arange(start, H, step)
    xs = np.arange(start, W, step)
    gy, gx = np.meshgrid(ys, xs, indexing="ij")
    return gy.ravel().astype(np.float64), gx.ravel().astype(np.float64), step


def internal_image(f: np.ndarray, compactness: float) -> tuple[np.ndarray, float, float]:
    """skimage's pre-processing: rescale to [0, 1] (``-= imin``, ``/= imax - imin``), then ``* (1/compactness)``."""
    image = np.array(f, dtype=np.float64, copy=True)
    imin, imax = image.min(), image.max()
    image -= imin
    if imax != imin:
        image /= (imax - imin)
    ratio = 1.0 / compactness
    return image * ratio, float(imin), float(imax)


def slic_ref(f: np.ndarray, n_segments: int, compactness: float, max_num_iter: int = 10) -> dict:
    """Raw SLIC labels (>= 1, before the connectivity pass) after every iteration, and the centres.

    Returns dict: labels (list of (H, W) int32, one per iteration), centres (list: C0 .. C_T, each (K, 2 + D)
    holding y, x and the internal colour), n_iter, empty (empty segments per iteration), step, n_seeds,
    image (the internal image I), imin, imax, distance (final (H, W) minimum distance).
    """
    H, W, D = f.shape
    I, imin, imax = internal_image(f, compactness)
    cy, cx, step = grid_seeds(H, W, n_segments)
    K = len(cy)
    cc = np.zeros((K, D))
    sw = 1.0 / float(np.float32(step) * np.float32(step))
    yy, xx = np.mgrid[:H, :W]
    out = {"labels": [], "centres": [np.column_stack([cy, cx, cc])], "empty": [], "step": step, "n_seeds": K,
           "image": I, "imin": imin, "imax": imax}
    n_iter = 0
    for _ in range(max_num_iter):
        dist = np.full((H, W), DBL_MAX)
        lab = np.zeros((H, W), dtype=np.int64)
        for k in range(K):
            y0, y1 = int(max(cy[k] - 2 * step, 0)), int(min(cy[k] + 2 * step + 1, H))
            x0, x1 = int(max(cx[k] - 2 * step, 0)), int(min(cx[k] + 2 * step + 1, W))
            dy = (cy[k] - np.arange(y0, y1)) ** 2
            dx = (cx[k] - np.arange(x0, x1)) ** 2
            spatial = ((0.0 + dy)[:, None] + dx[None, :]) * sw
            col = np.zeros((y1 - y0, x1 - x0))
            for c in range(D):
                col = col + (I[y0:y1, x0:x1, c] - cc[k, c]) ** 2
            d = spatial + col
            sub = dist[y0:y1, x0:x1]
            m = sub > d  # strict: ties go to the lowest k
            sub[m] = d[m]
            lab[y0:y1, x0:x1][m] = k
        n_iter += 1
        flat = lab.ravel()
        nk = np.bincount(flat, minlength=K).astype(np.float64)
        sy = np.bincount(flat, weights=yy.ravel().astype(np.float64), minlength=K)
        sx = np.bincount(flat, weights=xx.ravel().astype(np.float64), minlength=K)
        sc = np.stack([np.bincount(flat, weights=I[..., c].ravel(), minlength=K) for c in range(D)], axis=1)
        empty = nk == 0
        out["empty"].append(int(empty.sum()))
        nn = np.where(empty, 1.0, nk)
        cy, cx, cc = sy / nn, sx / nn, sc / nn[:, None]
        out["labels"].append((lab + 1).astype(np.int32))
        out["centres"].append(np.column_stack([cy, cx, cc]))
        out["distance"] = dist
    out["n_iter"] = n_iter
    return out


def distance_at(ref: dict, y: int, x: int, k: int, centre_set: int) -> float:
    """D(p, k) evaluated exactly as the Cython loop does it, with the centres C(centre_set) of ``ref``."""
    I = ref["image"]
    cen = ref["centres"][centre_set]
    step = ref["step"]
    sw = 1.0 / float(np.float32(step) * np.float32(step))
    spatial = ((0.0 + (cen[k, 0] - y) ** 2) + (cen[k, 1] - x) ** 2) * sw
    col = 0.0
    for c in range(I.shape[2]):
        col = col + (I[y, x, c] - cen[k, 2 + c]) ** 2
    return float(spatial + col)
