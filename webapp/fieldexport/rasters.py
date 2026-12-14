"""Warped RGBA PNGs for the map (build-spec-full 14.2 step 6).

An EPSG:3035 square drawn as an axis-aligned ``L.imageOverlay`` in France would be rotated by several
degrees, so every raster is warped to EPSG:3857 (the grid Leaflet draws in) with nearest resampling.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
import numpy as np
from PIL import Image
from pyproj import Transformer
from rasterio.transform import Affine
from rasterio.warp import Resampling, calculate_default_transform, reproject

from fieldseg import io

from .polygons import affine

SRC_CRS = "EPSG:3035"
DST_CRS = "EPSG:3857"


def _dst_grid(shape, x, y):
    h, w = shape
    return calculate_default_transform(
        src_crs=SRC_CRS, dst_crs=DST_CRS, width=w, height=h,
        left=float(x[0]) - 5.0, bottom=float(y[-1]) - 5.0, right=float(x[-1]) + 5.0, top=float(y[0]) + 5.0,
    )


def _lonlat_bounds(t: Affine, w: int, h: int) -> tuple[float, float, float, float]:
    """(west, south, east, north) of an EPSG:3857 grid, rounded outward to 6 decimals."""
    tr = Transformer.from_crs(DST_CRS, "EPSG:4326", always_xy=True)
    west, north = tr.transform(t.c, t.f)
    east, south = tr.transform(t.c + t.a * w, t.f + t.e * h)
    down = lambda v: float(np.floor(v * 1e6) / 1e6)  # noqa: E731
    up = lambda v: float(np.ceil(v * 1e6) / 1e6)  # noqa: E731
    return down(west), down(south), up(east), up(north)


def warp_band(band: np.ndarray, x, y):
    """Nearest-neighbour warp of one band. Returns (values float32 with NaN outside the chip or where the
    input is not finite, inside bool mask, dst transform, bounds lon/lat)."""
    band = np.asarray(band, dtype=np.float32)
    t, w, h = _dst_grid(band.shape, x, y)
    src_t = affine(x, y)
    vals = np.full((h, w), np.nan, dtype=np.float32)
    reproject(band, vals, src_transform=src_t, src_crs=SRC_CRS, dst_transform=t, dst_crs=DST_CRS,
              resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
    inside = np.zeros((h, w), dtype=np.float32)
    reproject(np.ones(band.shape, dtype=np.float32), inside, src_transform=src_t, src_crs=SRC_CRS,
              dst_transform=t, dst_crs=DST_CRS, resampling=Resampling.nearest, src_nodata=0.0, dst_nodata=0.0)
    return vals, inside > 0, t, _lonlat_bounds(t, w, h)


def _save_png(rgba: np.ndarray, out: Path) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.ascontiguousarray(rgba, dtype=np.uint8), "RGBA").save(out, format="PNG")


def warp_png(band: np.ndarray, x, y, *, cmap: str | None, vmin: float, vmax: float, out: Path) -> tuple[float, float, float, float]:
    """Colour-map ``band`` over [vmin, vmax], warp to EPSG:3857 and write an RGBA PNG.

    Alpha is 0 outside the chip and where the value is not finite. ``cmap=None`` means grey.
    Returns the overlay bounds (west, south, east, north) in lon/lat.
    """
    vals, inside, _, bounds = warp_band(band, x, y)
    ok = inside & np.isfinite(vals)
    norm = np.clip((np.where(ok, vals, vmin) - vmin) / (vmax - vmin), 0.0, 1.0)
    cm = matplotlib.colormaps["gray" if cmap is None else cmap]
    rgba = (cm(norm) * 255.0 + 0.5).astype(np.uint8)
    rgba[..., 3] = np.where(ok, 255, 0)
    rgba[~ok, :3] = 0
    _save_png(rgba, out)
    return bounds


def truecolour_png(chip, out: Path) -> tuple[float, float, float, float]:
    """July B4/B3/B2 as RGB, one stretch for the chip (2nd to 98th percentile over the three bands
    together, which keeps the colour balance), warped like the NDVI images."""
    t_idx = [d.month for d in io.DATES].index(7)
    if hasattr(chip, "data_vars"):  # an xlayer.chip_dataset
        refl = np.asarray(chip["refl"].values)[t_idx]
        x, y = np.asarray(chip["x"].values), np.asarray(chip["y"].values)
    else:  # an io.Chip
        refl = io.reflectance(chip)[t_idx]  # (band, y, x)
        x, y = chip.x, chip.y
    rgb = np.stack([refl[io.BANDS.index(b)] for b in ("B4", "B3", "B2")], axis=-1).astype(np.float64)
    good = np.isfinite(rgb).all(axis=-1)
    lo, hi = np.percentile(rgb[good], [2, 98]) if good.any() else (0.0, 1.0)
    if hi <= lo:
        hi = lo + 1e-6
    scaled = np.clip((rgb - lo) / (hi - lo), 0.0, 1.0)
    chans, inside, bounds = [], None, None
    for k in range(3):
        v, ins, _, bounds = warp_band(np.where(good, scaled[..., k], np.nan), x, y)
        chans.append(v)
        inside = ins if inside is None else inside
    ok = inside & np.isfinite(chans[0])
    rgba = np.zeros(chans[0].shape + (4,), dtype=np.uint8)
    for k in range(3):
        rgba[..., k] = np.where(ok, np.nan_to_num(chans[k]) * 255.0 + 0.5, 0).astype(np.uint8)
    rgba[..., 3] = np.where(ok, 255, 0)
    _save_png(rgba, out)
    return bounds
