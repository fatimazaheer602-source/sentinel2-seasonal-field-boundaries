"""Floors FG (regular grid) and FS (unmerged SLIC), spec Section 4.3."""

from __future__ import annotations

import numpy as np
from skimage.segmentation import relabel_sequential

from .track_a import superpixels


def floor_grid(shape: tuple[int, int], n_target: int) -> np.ndarray:
    """Square blocks of side a = max(1, floor(sqrt(H*W/n) + 0.5)); edge blocks truncated. int32, from 1."""
    H, W = int(shape[0]), int(shape[1])
    n = int(n_target)
    if n < 1:
        raise ValueError(f"n_target must be >= 1, got {n_target}")
    a = max(1, int(np.floor(np.sqrt(H * W / n) + 0.5)))
    i = np.arange(H)[:, None] // a
    j = np.arange(W)[None, :] // a
    return (i * (-(-W // a)) + j + 1).astype(np.int32)


def floor_slic(f: np.ndarray, n_segments: int, m0: float) -> np.ndarray:
    """SLIC superpixels of frozen (N, m0), no merge, relabelled sequentially from 1."""
    return relabel_sequential(superpixels(f, n_segments, m0), offset=1)[0].astype(np.int32)
