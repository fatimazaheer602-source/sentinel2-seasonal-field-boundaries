"""C6: CEWS-inspired re-implementation (Steps 1-3, no CART step) on six NDVI dates (spec Section 4.2)."""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi
from skimage.feature import canny
from skimage.measure import label
from skimage.morphology import h_minima
from skimage.segmentation import relabel_sequential, watershed

_CHIP_SHAPE = (256, 256)


def c6_surface(stack: np.ndarray, sigma_c: float, q_hi: float, sigma_g: float) -> np.ndarray | None:
    """Smoothed edge-vote surface Gs, or None when the vote map Q is constant."""
    stack = np.asarray(stack, dtype=np.float64)
    q = np.zeros(stack.shape[1:], dtype=np.float64)
    for t in range(stack.shape[0]):
        if stack[t].max() == stack[t].min():
            continue  # a constant date has no edge; canny's quantile thresholds of 0 would fire on ties
        q += canny(stack[t], sigma=sigma_c, low_threshold=q_hi - 0.10, high_threshold=q_hi,
                   use_quantiles=True)
    q /= stack.shape[0]
    if q.max() == q.min():
        return None
    q01 = (q - q.min()) / (q.max() - q.min())
    return ndi.gaussian_filter(q01, sigma=sigma_g, radius=5)


def c6_from_surface(Gs: np.ndarray | None, k: float, shape: tuple[int, int] = _CHIP_SHAPE) -> np.ndarray:
    """Watershed from h-minima markers with h = k * std(Gs). ``shape`` is used only when Gs is None."""
    if Gs is None:
        return np.ones(shape, dtype=np.int32)
    s = float(Gs.std())
    if s == 0.0:
        return np.ones(Gs.shape, dtype=np.int32)
    h = k * s
    markers = label(h_minima(Gs, h, footprint=ndi.generate_binary_structure(2, 1)), connectivity=1)
    if markers.max() == 0:
        return np.ones(Gs.shape, dtype=np.int32)
    L = watershed(Gs, markers, connectivity=1, watershed_line=False)
    out = relabel_sequential(L, offset=1)[0].astype(np.int32)
    assert out.min() >= 1
    return out


def segment_c6(stack: np.ndarray, sigma_c: float, q_hi: float, sigma_g: float, k: float) -> np.ndarray:
    Gs = c6_surface(stack, sigma_c, q_hi, sigma_g)
    return c6_from_surface(Gs, k, shape=tuple(np.asarray(stack).shape[1:]))
