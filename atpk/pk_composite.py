"""Punjab composites: the approximation of the AI4Boundaries chain (design Section 9.5) and the chip file (9.5 item 7-8).

Pure numpy/scipy/xarray. No network, no frozen-code import at module level except ``fieldseg.io`` / ``features`` in the
verification helper. Nothing runs at import time.

Observation arrays
------------------
``days``  int array (T,): day index of each scene, counted from 2019-01-01 (0 = 1 January), sorted ascending.
``obs``   float32 (T, 4, H, W): digital numbers (reflectance x 10000, offset already handled) of B2, B3, B4, B8, NaN
          where the pixel is missing (not clear, or DN = 0 in any band). An observation is missing as a whole when any
          of its four bands is missing (a pixel is clear or it is not, per SCL).

Chain (9.5): Hampel on B4 (3 sigma) and B8 (2 sigma), +-20 days, sigma = 1.4826 MAD, a flag in either band removes the
observation from all bands -> NDVI per kept observation -> daily linear interpolation (ends: nearest kept value) ->
5-day bin means from 2019-01-01 -> single-pass Savitzky-Golay (window 15 bins, order 2, scipy default edge mode
``interp``) -> monthly median of the bins whose centre falls in March..August. A pixel with no kept observation gets
0.0 in every band and month.
"""

from __future__ import annotations

import warnings
from datetime import date
from pathlib import Path

import numpy as np

DAY0 = date(2019, 1, 1)
N_DAYS = 304                      # 1 January .. 31 October 2019 (day indices 0..303)
BIN_DAYS = 5
N_BINS = -(-N_DAYS // BIN_DAYS)   # 61; the last bin holds 4 days
SG_WINDOW, SG_ORDER = 15, 2       # 7 + 1 + 7 bins
HAMPEL_HALF_WINDOW = 20           # days
K_RED, K_NIR = 3.0, 2.0
MAD_SCALE = 1.4826
BAND_NAMES = ("B2", "B3", "B4", "B8")
VARIABLES = ("B2", "B3", "B4", "B8", "NDVI")
TIME_OFFSETS = (0, 31, 61, 92, 122, 153)
# first day index of March .. August 2019 and of September (the end of August)
MONTH_STARTS = (59, 90, 120, 151, 181, 212, 243)
CHIP = 256
PIXEL = 10.0


def day_index(d: date) -> int:
    return (d - DAY0).days


# ----------------------------------------------------------------------------- Hampel
def _hampel_flag(days: np.ndarray, x: np.ndarray, k: float, half_window: int) -> np.ndarray:
    """bool (T, H, W): observation flagged as an outlier of its +-``half_window`` day neighbourhood of finite values."""
    n_t = len(days)
    flag = np.zeros(x.shape, dtype=bool)
    for t in range(n_t):
        idx = np.nonzero(np.abs(days - days[t]) <= half_window)[0]
        if len(idx) < 2:
            continue
        vals = x[idx].astype(np.float64)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(vals, axis=0)
            mad = np.nanmedian(np.abs(vals - med), axis=0)
            dev = np.abs(x[t].astype(np.float64) - med)
        flag[t] = np.isfinite(dev) & (dev > k * MAD_SCALE * mad)
    return flag


def hampel_keep(days: np.ndarray, obs: np.ndarray, *, half_window: int = HAMPEL_HALF_WINDOW) -> np.ndarray:
    """bool (T, H, W): observation kept. Missing in any band -> not kept; flagged in B4 or B8 -> not kept in all bands."""
    days = np.asarray(days)
    present = np.isfinite(obs).all(axis=1)
    red = np.where(present, obs[:, BAND_NAMES.index("B4")], np.nan)
    nir = np.where(present, obs[:, BAND_NAMES.index("B8")], np.nan)
    flagged = _hampel_flag(days, red, K_RED, half_window) | _hampel_flag(days, nir, K_NIR, half_window)
    return present & ~flagged


# ----------------------------------------------------------------------------- interpolation, bins, SG, months
def daily_series(days: np.ndarray, values: np.ndarray, n_days: int = N_DAYS) -> np.ndarray:
    """float32 (n_days, H, W): linear interpolation between the finite observations of each pixel, nearest finite value
    beyond the first / last one, NaN where a pixel has no finite observation. ``days`` ascending."""
    days = np.asarray(days, dtype=np.int64)
    n_t = len(days)
    kept = np.isfinite(values)
    pos = np.arange(n_t, dtype=np.int32)[:, None, None]
    prev_idx = np.maximum.accumulate(np.where(kept, pos, -1), axis=0)
    next_idx = np.minimum.accumulate(np.where(kept, pos, n_t)[::-1], axis=0)[::-1]
    h, w = values.shape[1:]
    out = np.full((n_days, h, w), np.nan, dtype=np.float32)
    minus1 = np.full((h, w), -1, dtype=np.int32)
    plus_t = np.full((h, w), n_t, dtype=np.int32)
    for d in range(n_days):
        p = int(np.searchsorted(days, d, side="right")) - 1
        q = int(np.searchsorted(days, d, side="left"))
        pi = prev_idx[p] if p >= 0 else minus1
        ni = next_idx[q] if q < n_t else plus_t
        has_p, has_n = pi >= 0, ni < n_t
        pc, nc = np.clip(pi, 0, n_t - 1), np.clip(ni, 0, n_t - 1)
        vp = np.take_along_axis(values, pc[None], 0)[0].astype(np.float64)
        vn = np.take_along_axis(values, nc[None], 0)[0].astype(np.float64)
        dp, dn = days[pc].astype(np.float64), days[nc].astype(np.float64)
        span = np.where(dn > dp, dn - dp, 1.0)
        both = np.where(dn > dp, vp + (vn - vp) * (d - dp) / span, vp)
        res = np.where(has_p & has_n, both, np.where(has_p, vp, np.where(has_n, vn, np.nan)))
        out[d] = res.astype(np.float32)
    return out


def five_day_means(daily: np.ndarray) -> np.ndarray:
    """float32 (61, H, W): means over 5-day bins from day 0 (the last bin averages its 4 days). The daily series is NaN
    only where a pixel has no kept observation at all, so a NaN day makes its whole bin NaN only for such pixels."""
    n = daily.shape[0]
    out = np.empty((-(-n // BIN_DAYS),) + daily.shape[1:], dtype=np.float32)
    for b in range(out.shape[0]):
        out[b] = daily[b * BIN_DAYS:(b + 1) * BIN_DAYS].astype(np.float64).mean(axis=0)
    return out


def savgol_bins(bins: np.ndarray) -> np.ndarray:
    """Single-pass Savitzky-Golay along the bin axis (scipy defaults, edge mode ``interp``). NaN pixels stay NaN."""
    from scipy.signal import savgol_filter

    bad = ~np.isfinite(bins)
    clean = np.where(bad, 0.0, bins).astype(np.float64)
    sm = savgol_filter(clean, SG_WINDOW, SG_ORDER, axis=0)
    return np.where(bad, np.nan, sm).astype(np.float32)


def bin_centres(n_bins: int = N_BINS) -> np.ndarray:
    """Day index of the centre of each 5-day bin (5 i + 2)."""
    return np.arange(n_bins) * BIN_DAYS + 2


def monthly_median(bins: np.ndarray) -> np.ndarray:
    """float32 (6, H, W): median over the bins whose centre day lies in March .. August."""
    c = bin_centres(bins.shape[0])
    out = []
    for m in range(6):
        sel = (c >= MONTH_STARTS[m]) & (c < MONTH_STARTS[m + 1])
        out.append(np.median(bins[sel].astype(np.float64), axis=0))
    return np.stack(out).astype(np.float32)


def composite_variable(days: np.ndarray, values: np.ndarray) -> np.ndarray:
    """One variable through daily -> 5-day -> SG -> monthly median. NaN where the pixel has no kept observation."""
    return monthly_median(savgol_bins(five_day_means(daily_series(days, values))))


def build_composite(days: np.ndarray, obs: np.ndarray) -> dict:
    """The full chain on one chip. Returns ``{"B2","B3","B4","B8","NDVI": float32 (6,H,W), "n_kept": int (H,W)}``.
    Pixels with no kept observation hold 0.0 in every variable (design 9.5 item 6)."""
    days = np.asarray(days, dtype=np.int64)
    if obs.ndim != 4 or obs.shape[1] != 4 or obs.shape[0] != len(days):
        raise ValueError("obs must be (T, 4, H, W) with T = len(days)")
    if np.any(np.diff(days) <= 0):
        raise ValueError("days must be strictly ascending: one scene per day (pk_stac.first_per_tile_day)")
    keep = hampel_keep(days, obs)
    red, nir = obs[:, BAND_NAMES.index("B4")], obs[:, BAND_NAMES.index("B8")]
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = (nir.astype(np.float64) - red) / (nir.astype(np.float64) + red)
    keep &= np.isfinite(ndvi) & ((nir + red) > 0)
    out = {}
    for i, name in enumerate(BAND_NAMES):
        out[name] = composite_variable(days, np.where(keep, obs[:, i], np.nan).astype(np.float32))
    out["NDVI"] = composite_variable(days, np.where(keep, ndvi, np.nan).astype(np.float32))
    n_kept = keep.sum(axis=0).astype(np.int32)
    none = n_kept == 0
    for name in VARIABLES:
        out[name] = np.where(none[None], 0.0, out[name]).astype(np.float32)
        out[name] = np.nan_to_num(out[name], nan=0.0)
    out["n_kept"] = n_kept
    return out


# ----------------------------------------------------------------------------- the chip file
def chip_xy(x0: float, y0: float) -> tuple[np.ndarray, np.ndarray]:
    """Pixel-centre coordinates of the chip whose UPPER-LEFT CORNER is (x0, y0): x increasing, y decreasing."""
    return (x0 + PIXEL / 2 + PIXEL * np.arange(CHIP), y0 - PIXEL / 2 - PIXEL * np.arange(CHIP))


def write_chip_nc(path: Path, comp: dict, x: np.ndarray, y: np.ndarray, crs_wkt: str) -> Path:
    """Write the composite as a netCDF4 file that ``io.load_chip`` accepts unchanged (design 9.5 item 7)."""
    import xarray as xr

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    for name in VARIABLES:
        a = np.asarray(comp[name], dtype=np.float32)
        if a.shape != (6, CHIP, CHIP):
            raise ValueError(f"{name}: shape {a.shape}, expected (6, 256, 256)")
        data[name] = (("time", "y", "x"), a)
    time = np.array(TIME_OFFSETS, dtype=np.int64)
    ds = xr.Dataset(
        data,
        coords={"time": ("time", time, {"units": "days since 2019-03-01"}),
                "x": ("x", np.asarray(x, dtype=np.float64)),
                "y": ("y", np.asarray(y, dtype=np.float64))},
    )
    ds["spatial_ref"] = ((), np.int64(0), {"spatial_ref": crs_wkt, "crs_wkt": crs_wkt})
    enc = {n: {"_FillValue": None, "zlib": True} for n in VARIABLES}
    enc.update({"x": {"_FillValue": None}, "y": {"_FillValue": None}, "time": {"_FillValue": None}})
    tmp = path.with_name(path.name + ".part")
    ds.to_netcdf(tmp, engine="h5netcdf", encoding=enc)
    tmp.replace(path)
    return path


def verify_chip_file(path: Path) -> tuple[bool, str]:
    """Design 9.5 item 8: ``io.load_chip`` passes (guards C1 and C4) and no pixel lacks a valid month (chip rule)."""
    from fieldseg import features as F, io

    try:
        chip = io.load_chip(Path(path))
    except Exception as exc:  # a guard failure is a verdict, not a crash
        return False, f"load guard: {type(exc).__name__}: {exc}"
    n_bad = F.unusable_pixel_count(chip)
    if n_bad > 0:
        return False, f"chip rule: {n_bad} pixel(s) with no valid month"
    return True, "ok"
