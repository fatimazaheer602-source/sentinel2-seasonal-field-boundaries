"""Track B: temporal dissimilarity surface + marker watershed, no SLIC (build-spec-full Section 6.7).

B and C6 share the marker and watershed stage (``cews.c6_from_surface``); only the surface differs:
B smooths the mean neighbour dissimilarity of the six-date trajectory, C6 smooths per-date edge votes.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from .cews import c6_from_surface


def _as3d(f: np.ndarray) -> np.ndarray:
    f = np.asarray(f, dtype=np.float64)
    return f[..., None] if f.ndim == 2 else f


def dissimilarity(f: np.ndarray) -> np.ndarray:
    """float64 (H, W): mean over a pixel's in-chip 4-neighbours of the Euclidean distance in feature space.

    Steps 1-2 of Section 6.7. Corners average 2 distances, edges 3, interior pixels 4.
    """
    f = _as3d(f)
    H, W = f.shape[:2]
    dr = np.sqrt(((f[:, :-1] - f[:, 1:]) ** 2).sum(axis=-1))  # (H, W-1)
    dd = np.sqrt(((f[:-1, :] - f[1:, :]) ** 2).sum(axis=-1))  # (H-1, W)
    S = np.zeros((H, W), dtype=np.float64)
    C = np.zeros((H, W), dtype=np.float64)
    S[:, :-1] += dr
    S[:, 1:] += dr
    S[:-1, :] += dd
    S[1:, :] += dd
    C[:, :-1] += 1
    C[:, 1:] += 1
    C[:-1, :] += 1
    C[1:, :] += 1
    return S / C


def b_surface(f: np.ndarray, sigma_g: float) -> np.ndarray | None:
    """Smoothed boundary surface Gs (steps 3-4), or None when ``Dis`` is constant."""
    dis = dissimilarity(f)
    if dis.max() == dis.min():
        return None
    q01 = (dis - dis.min()) / (dis.max() - dis.min())
    return ndi.gaussian_filter(q01, sigma=sigma_g, radius=5)


def segment_b(f: np.ndarray, sigma_g: float, k: float) -> np.ndarray:
    """One Track B run. int32 (H, W), labels 1..n; one segment when the surface is flat or has no marker."""
    f = _as3d(f)
    Gs = b_surface(f, sigma_g)
    return c6_from_surface(Gs, k, shape=tuple(f.shape[:2]))
