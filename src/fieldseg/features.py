"""NDVI feature stack (build-spec-week Section 3, ADR 0009).

Six NDVI values per pixel, recomputed from B8 and B4 by ``io.ndvi``. NaN months are filled by linear
interpolation in time (``np.interp`` semantics: nearest valid value held beyond the ends). No temporal
smoothing, no z-scoring. The shipped NDVI layer is never used.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

from . import io


class UnusableChipError(Exception):
    """A pixel has no valid month, so no NDVI series can be formed."""


def ndvi_stack(chip: io.Chip) -> np.ndarray:
    """float64 (6, H, W): recomputed NDVI, NaN months interpolated per pixel over TIME_OFFSETS."""
    stack = io.ndvi(chip).astype(np.float64)
    bad = np.isnan(stack)
    if not bad.any():
        return stack
    n_t = stack.shape[0]
    t = np.asarray(io.TIME_OFFSETS, dtype=np.float64)
    nvalid = n_t - bad.sum(axis=0)
    if (nvalid == 0).any():
        n = int((nvalid == 0).sum())
        raise UnusableChipError(f"{chip.file_id}: {n} pixel(s) have no valid month")
    # Group pixels by their NaN pattern (at most 2**6) and interpolate each group in one shot.
    code = (bad.astype(np.int64) * (1 << np.arange(n_t))[:, None, None]).sum(axis=0)
    out = stack.copy()
    for c in np.unique(code[code > 0]):
        ok = np.array([not (c >> m) & 1 for m in range(n_t)])
        bad_m = np.flatnonzero(~ok)
        ok_m = np.flatnonzero(ok)
        sel = code == c
        vals = stack[ok_m][:, sel]  # (n_ok, n_pix)
        for m in bad_m:
            # np.interp is linear in the values, so interpolating unit vectors gives the weights.
            w = np.array([np.interp(t[m], t[ok_m], np.eye(len(ok_m))[j]) for j in range(len(ok_m))])
            out[m][sel] = w @ vals
    return out


def feature(stack: np.ndarray, months: Sequence[int]) -> np.ndarray:
    """float64 (H, W, D): ``stack[months]`` on the last axis, divided by sqrt(D). No z-scoring."""
    months = [int(m) for m in months]
    if not months:
        raise ValueError("months must not be empty")
    if any(m < 0 or m >= stack.shape[0] for m in months) or len(set(months)) != len(months):
        raise ValueError(f"months must be distinct values in 0..{stack.shape[0] - 1}, got {months}")
    d = len(months)
    sel = np.moveaxis(np.asarray(stack, dtype=np.float64)[months], 0, -1)
    return np.ascontiguousarray(sel / np.sqrt(d))


def unusable_pixel_count(chip: io.Chip) -> int:
    """Pixels with no valid month in all six dates (build-spec-full Section 3.2, the chip rule).

    Reads the image only, through ``io.valid_pixels``. A chip is excluded from every chip set iff
    this count is > 0.
    """
    return int((~io.valid_pixels(chip).any(axis=0)).sum())


def feature_mean(stack: np.ndarray) -> np.ndarray:
    """float64 (H, W, 1): the six-date mean NDVI, ``stack.mean(axis=0)[..., None]`` (Amean; D = 1)."""
    return np.ascontiguousarray(np.asarray(stack, dtype=np.float64).mean(axis=0)[..., None])
