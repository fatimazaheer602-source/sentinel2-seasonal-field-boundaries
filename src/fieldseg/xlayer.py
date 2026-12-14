"""xarray layer (build-spec-full Section 8): labelled chips, sweep-count datasets, per-label trajectories.

Deliberately not used in ``io.load_chip``, sweep workers' per-configuration loops, ``metrics.py`` or the
bootstrap. Counts are int64 and never NaN; reductions over ``chip`` must pass ``skipna=False``.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np
import xarray as xr

from . import aggregate, features, io

COUNT_NAMES = ("TP", "FP_masked", "FP_unmasked", "FN", "n_pred_total")
EPSG = 3035


class AssemblyError(AssertionError, ValueError):
    """The effective-grid assembly left a cell unfilled or filled one twice."""


def chip_dataset(chip: io.Chip, stack: np.ndarray | None = None) -> xr.Dataset:
    """Labelled view of a guarded ``io.Chip`` (never a second reader).

    ``refl`` is reflectance 0..1 (stored values / 10000), (time, band, y, x) float32; ``ndvi`` is
    ``features.ndvi_stack(chip)``, (time, y, x) float64.
    """
    if stack is None:
        stack = features.ndvi_stack(chip)
    time = np.array(io.DATES, dtype="datetime64[ns]")
    coords = {
        "time": time,
        "time_offset_days": ("time", np.asarray(io.TIME_OFFSETS, dtype=np.int64)),
        "band": list(io.BANDS),
        "y": np.asarray(chip.y, dtype=np.float64),
        "x": np.asarray(chip.x, dtype=np.float64),
    }
    return xr.Dataset(
        {"refl": (("time", "band", "y", "x"), io.reflectance(chip)),
         "ndvi": (("time", "y", "x"), np.asarray(stack, dtype=np.float64))},
        coords=coords,
        attrs={"crs_wkt": chip.crs_wkt, "epsg": EPSG, "file_id": chip.file_id},
    )


def label_trajectories(stack: np.ndarray, labels: np.ndarray) -> xr.DataArray:
    """Mean NDVI per label per month through ``DataArray.groupby``; dims (label, time)."""
    stack = np.asarray(stack, dtype=np.float64)
    labels = np.asarray(labels)
    da = xr.DataArray(stack, dims=("time", "y", "x"))
    lab = xr.DataArray(labels, dims=("y", "x"), name="label")
    out = da.groupby(lab).mean(skipna=False)
    if "stacked_y_x" in out.dims or "label" not in out.dims:  # defensive: name of the group dim
        raise RuntimeError(f"unexpected groupby dims {out.dims}")
    return out.transpose("label", "time")


def counts_dataset(counts: np.ndarray, chips: Sequence[str], axes: dict[str, Sequence]) -> xr.DataArray:
    """int64 DataArray with dims (chip, *axes, count); ``count`` = [TP, FP_masked, FP_unmasked, FN, n_pred_total]."""
    counts = np.asarray(counts)
    if counts.dtype != np.int64:
        raise TypeError(f"counts must be int64, got {counts.dtype}")
    shape = (len(chips), *[len(v) for v in axes.values()], len(COUNT_NAMES))
    if counts.shape != shape:
        raise ValueError(f"counts shape {counts.shape} != {shape}")
    coords = {"chip": list(chips)}
    for name, vals in axes.items():
        coords[name] = np.asarray(list(vals))
    coords["count"] = list(COUNT_NAMES)
    return xr.DataArray(counts, dims=("chip", *axes, "count"), coords=coords, name="counts")


def assemble_effective(parts: Sequence[tuple[np.ndarray, Sequence[tuple[int, ...]]]], chips: Sequence[str],
                       axes_eff: dict[str, Sequence]) -> xr.DataArray:
    """Place each configuration of each part by integer position into the effective grid.

    ``parts``: (counts (n_chips, n_cfg, 5) int64, one index tuple per config into ``axes_eff``). Allocates
    int64 filled with -1; raises ``AssemblyError`` if any cell is filled twice or left unfilled. No concat,
    sortby or float-label alignment.
    """
    lens = tuple(len(v) for v in axes_eff.values())
    out = np.full((len(chips), *lens, len(COUNT_NAMES)), -1, dtype=np.int64)
    filled = np.zeros(lens, dtype=bool)
    for counts, idxs in parts:
        counts = np.asarray(counts)
        if counts.dtype != np.int64:
            raise TypeError(f"counts must be int64, got {counts.dtype}")
        if counts.shape != (len(chips), len(idxs), len(COUNT_NAMES)):
            raise ValueError(f"part shape {counts.shape} != {(len(chips), len(idxs), len(COUNT_NAMES))}")
        for c, ix in enumerate(idxs):
            ix = tuple(int(i) for i in ix)
            if len(ix) != len(lens) or any(i < 0 or i >= n for i, n in zip(ix, lens)):
                raise AssemblyError(f"index {ix} outside the effective grid {lens}")
            if filled[ix]:
                raise AssemblyError(f"configuration {ix} filled twice")
            filled[ix] = True
            out[(slice(None), *ix, slice(None))] = counts[:, c, :]
    if not filled.all():
        raise AssemblyError(f"{int((~filled).sum())} configuration(s) left unfilled")
    if (out == -1).any():
        raise AssemblyError("sentinel -1 left in the effective grid")
    return counts_dataset(out, chips, axes_eff)


def pooled_f1(summed: xr.DataArray, masked: bool = True) -> xr.DataArray:
    """Pooled micro object F1 of counts already summed over chips (dims: ..., count).

    Builds the dict form and calls ``aggregate.METRICS["F1_masked" | "F1_unmasked"]``; never re-implements it.
    """
    cname = "F1_masked" if masked else "F1_unmasked"
    t = {k: summed.sel(count=k).values for k in ("TP", "FP_masked", "FP_unmasked", "FN")}
    vals = np.asarray(aggregate.METRICS[cname](t), dtype=np.float64)
    rest = summed.sel(count="TP", drop=True)
    return xr.DataArray(vals, dims=rest.dims, coords=rest.coords, name=cname)
