"""Loading Sentinel-2 chips (.nc via h5py) and label masks (.tif via tifffile) with integrity guards.

Conventions that must not drift:
- refl is kept as stored (reflectance x 10000); call reflectance() for 0..1 values.
- An exact 0.0 in a reflectance band is missing data. Nothing is ever filled with 0.0.
- Mask band indices are 0-based: EXTENT=0, BOUNDARY=1, DISTANCE=2, FIELD_ID=3.
- A field is a band-3 ID, never a connected component of the extent.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import h5py
import numpy as np
import tifffile

BANDS = ("B2", "B3", "B4", "B8")  # blue, green, red, NIR
DATES = (
    date(2019, 3, 1),
    date(2019, 4, 1),
    date(2019, 5, 1),
    date(2019, 6, 1),
    date(2019, 7, 1),
    date(2019, 8, 1),
)
TIME_OFFSETS = (0, 31, 61, 92, 122, 153)  # days since 2019-03-01, as stored
CHIP_SIZE = 256
NDVI_SHIPPED_MAX_MEDIAN_DIFF = 0.05
_RED, _NIR = BANDS.index("B4"), BANDS.index("B8")

EXTENT, BOUNDARY, DISTANCE, FIELD_ID = 0, 1, 2, 3
GEO_PIXEL_SCALE_TAG = 33550
GEO_TIEPOINT_TAG = 33922
_EMPTY_FIELD_BACKGROUND = -10000.0


class ChipIntegrityError(Exception):
    """A chip file violates the expected structure or values."""


class MaskIntegrityError(Exception):
    """A mask file violates a guard. ``code`` names the guard (M1..M6, or GEO)."""

    def __init__(self, code: str, message: str):
        super().__init__(f"[{code}] {message}")
        self.code = code


class AlignmentError(Exception):
    """Chip and mask grids do not line up."""


# ----------------------------------------------------------------------------- chips


@dataclass(frozen=True, eq=False)
class Chip:
    file_id: str
    refl: np.ndarray  # float32 (6, 4, 256, 256), axes (time, band, row, col), as stored (x 10000)
    ndvi_shipped: np.ndarray  # float32 (6, 256, 256); NaN kept as NaN
    x: np.ndarray  # float64 (256,), pixel-centre easting, EPSG:3035 m, increasing
    y: np.ndarray  # float64 (256,), pixel-centre northing, decreasing (row 0 = north)
    crs_wkt: str


def _file_id_from_path(path: Path, suffix: str) -> str:
    name = Path(path).name
    return name[: -len(suffix)] if name.endswith(suffix) else Path(path).stem


def load_chip(path: Path) -> Chip:
    """Read a chip with raw h5py (no _FillValue masking) and run guards C1 and C4."""
    path = Path(path)
    try:
        with h5py.File(path, "r") as f:
            arrays = {}
            for name in (*BANDS, "NDVI"):
                if name not in f:
                    raise ChipIntegrityError(f"{path.name}: variable {name} missing")
                ds = f[name]
                if ds.shape != (6, CHIP_SIZE, CHIP_SIZE) or ds.dtype != np.float32:
                    raise ChipIntegrityError(
                        f"{path.name}: {name} is {ds.shape} {ds.dtype}, expected (6, 256, 256) float32"
                    )
                arrays[name] = ds[:]
            for name in ("time", "x", "y"):
                if name not in f:
                    raise ChipIntegrityError(f"{path.name}: coordinate {name} missing")
            time_vals = f["time"][:]
            x = np.asarray(f["x"][:], dtype=np.float64)
            y = np.asarray(f["y"][:], dtype=np.float64)
            attrs = f["spatial_ref"].attrs if "spatial_ref" in f else {}
            # CF writers differ: most chips carry the CRS under "spatial_ref", some (FR_35945) under "crs_wkt".
            wkt = next((attrs[k] for k in ("spatial_ref", "crs_wkt") if k in attrs), None)
            if wkt is None:
                raise ChipIntegrityError(f"{path.name}: spatial_ref / crs_wkt attribute missing")
            crs_wkt = wkt.decode() if isinstance(wkt, bytes) else str(wkt)
    except OSError as exc:
        raise ChipIntegrityError(f"{path.name}: cannot read as HDF5: {exc}") from exc

    if [int(t) for t in time_vals] != list(TIME_OFFSETS):
        raise ChipIntegrityError(f"{path.name}: time axis {list(time_vals)} != {list(TIME_OFFSETS)}")
    if x.shape != (CHIP_SIZE,) or y.shape != (CHIP_SIZE,):
        raise ChipIntegrityError(f"{path.name}: x/y have shapes {x.shape}/{y.shape}")
    if abs((x[1] - x[0]) - 10.0) > 1e-6 or abs((y[1] - y[0]) + 10.0) > 1e-6:
        raise ChipIntegrityError(f"{path.name}: x step {x[1] - x[0]}, y step {y[1] - y[0]}; expected +10 and -10")

    refl = np.stack([arrays[b] for b in BANDS], axis=1)
    chip = Chip(
        file_id=_file_id_from_path(path, "_S2_10m_256.nc"),
        refl=refl,
        ndvi_shipped=arrays["NDVI"],
        x=x,
        y=y,
        crs_wkt=crs_wkt,
    )
    _check_ndvi_agreement(chip)
    return chip


def valid_pixels(chip: Chip) -> np.ndarray:
    """bool (6, 256, 256): all four bands finite and non-zero, and B4 + B8 > 0."""
    refl = chip.refl
    finite = np.isfinite(refl).all(axis=1)
    nonzero = (refl != 0.0).all(axis=1)
    with np.errstate(invalid="ignore"):
        positive = (refl[:, _RED] + refl[:, _NIR]) > 0
    return finite & nonzero & positive


def ndvi(chip: Chip) -> np.ndarray:
    """Recomputed NDVI (B8 - B4) / (B8 + B4), float32, NaN where the pixel is invalid."""
    valid = valid_pixels(chip)
    red = np.where(valid, chip.refl[:, _RED], 1.0).astype(np.float64)
    nir = np.where(valid, chip.refl[:, _NIR], 1.0).astype(np.float64)
    out = (nir - red) / (nir + red)
    out[~valid] = np.nan
    return out.astype(np.float32)


def reflectance(chip: Chip) -> np.ndarray:
    """Reflectance in 0..1 (refl / 10000), float32."""
    return (chip.refl / np.float32(10000.0)).astype(np.float32)


def _check_ndvi_agreement(chip: Chip) -> None:
    """Guard C4: recomputed and shipped NDVI must agree (median |diff| <= 0.05)."""
    mine = ndvi(chip)
    both = np.isfinite(mine) & np.isfinite(chip.ndvi_shipped)
    if not both.any():
        return
    med = float(np.median(np.abs(mine[both].astype(np.float64) - chip.ndvi_shipped[both])))
    if med > NDVI_SHIPPED_MAX_MEDIAN_DIFF:
        raise ChipIntegrityError(
            f"{chip.file_id}: median |recomputed NDVI - shipped NDVI| = {med:.3f} > "
            f"{NDVI_SHIPPED_MAX_MEDIAN_DIFF}; band order (B4/B8) looks wrong"
        )


# ----------------------------------------------------------------------------- masks


@dataclass(frozen=True, eq=False)
class Mask:
    file_id: str
    extent: np.ndarray  # bool (256, 256)
    boundary: np.ndarray  # bool (256, 256)
    distance: np.ndarray  # float32 (256, 256), 0 outside extent, in [0, 1]
    field_id: np.ndarray  # int32 (256, 256), 0 = no field; IDs >= 2, not contiguous
    tiepoint: tuple[float, float]  # (ulx, uly); (nan, nan) on an empty mask without tags
    warnings: tuple[str, ...]
    pixel_scale: tuple[float, float]  # (10, 10) expected; (nan, nan) on an empty mask without tags


@dataclass(frozen=True)
class FieldInfo:
    fid: int
    n_pixels: int
    n_core: int  # pixels with boundary == 0
    n_components_4: int  # connected components of THIS ID only
    n_components_8: int
    touches_frame: bool


def _read_geotags(tif_path: Path) -> tuple[tuple[float, float], tuple[float, float]] | None:
    with tifffile.TiffFile(str(tif_path)) as tif:
        tags = tif.pages[0].tags
        if GEO_TIEPOINT_TAG not in tags or GEO_PIXEL_SCALE_TAG not in tags:
            return None
        tie = tags[GEO_TIEPOINT_TAG].value
        scale = tags[GEO_PIXEL_SCALE_TAG].value
    return (float(tie[3]), float(tie[4])), (float(scale[0]), float(scale[1]))


def load_mask(path: Path) -> Mask:
    """Read a mask GeoTIFF and run guards M1-M7. Never permutes bands."""
    path = Path(path)
    file_id = _file_id_from_path(path, "_S2label_10m_256.tif")
    raw = tifffile.imread(str(path))

    # M1
    if raw.shape != (CHIP_SIZE, CHIP_SIZE, 4) or raw.dtype != np.float32:
        raise MaskIntegrityError("M1", f"{file_id}: {raw.shape} {raw.dtype}, expected (256, 256, 4) float32")
    if not np.isfinite(raw).all():
        raise MaskIntegrityError("M1", f"{file_id}: contains NaN or infinite values")
    ext_raw, bnd_raw, dist_raw, fid_raw = (raw[..., i] for i in range(4))

    # M2
    for name, band in (("extent", ext_raw), ("boundary", bnd_raw)):
        if not np.isin(band, (0.0, 1.0)).all():
            raise MaskIntegrityError("M2", f"{file_id}: {name} band holds values outside {{0, 1}}")

    geo = _read_geotags(path)
    empty = ext_raw.max() == 0

    # M3
    if empty:
        if np.any(raw != 0.0):
            raise MaskIntegrityError("M3", f"{file_id}: empty extent but other bands are not all 0.0")
        tiepoint, scale = geo if geo is not None else ((np.nan, np.nan), (np.nan, np.nan))
        zeros_bool = np.zeros((CHIP_SIZE, CHIP_SIZE), dtype=bool)
        return Mask(
            file_id=file_id,
            extent=zeros_bool,
            boundary=zeros_bool.copy(),
            distance=np.zeros((CHIP_SIZE, CHIP_SIZE), dtype=np.float32),
            field_id=np.zeros((CHIP_SIZE, CHIP_SIZE), dtype=np.int32),
            tiepoint=tiepoint,
            warnings=(),
            pixel_scale=scale,
        )
    if geo is None:
        raise MaskIntegrityError("GEO", f"{file_id}: ModelTiepointTag or ModelPixelScaleTag missing")
    tiepoint, scale = geo

    extent = ext_raw == 1.0
    boundary = bnd_raw == 1.0

    # M4
    inst = fid_raw > 0
    if not np.array_equal(inst, extent):
        if np.array_equal(inst, boundary):
            raise MaskIntegrityError("M4", f"{file_id}: bands 0 and 1 appear swapped (instance band matches band 1)")
        raise MaskIntegrityError("M4", f"{file_id}: (band 3 > 0) does not equal (band 0 == 1)")

    # M5
    inside = fid_raw[extent]
    if not (np.all(inside == np.round(inside)) and np.all(inside >= 2)):
        raise MaskIntegrityError("M5", f"{file_id}: field IDs inside the extent are not integers >= 2")
    if not np.isin(fid_raw[~extent], (_EMPTY_FIELD_BACKGROUND, 0.0)).all():
        raise MaskIntegrityError("M5", f"{file_id}: band 3 outside the extent holds values other than -10000 or 0")

    # M6
    if np.any(dist_raw[~extent] != 0.0):
        raise MaskIntegrityError("M6", f"{file_id}: distance band is nonzero outside the extent")
    if dist_raw.min() < 0.0 or dist_raw.max() > 1.0:
        raise MaskIntegrityError("M6", f"{file_id}: distance band leaves [0, 1]")
    if np.unique(dist_raw).size <= 2:
        raise MaskIntegrityError("M6", f"{file_id}: distance band has at most 2 distinct values (looks binary)")

    # M7 (warning only)
    warnings: list[str] = []
    n_boundary = int(boundary.sum())
    if n_boundary == 0:
        warnings.append("M7: no boundary pixels on a non-empty mask")
    else:
        frac_inside = float((boundary & extent).sum()) / n_boundary
        if not 0.0 < frac_inside < 1.0:
            warnings.append(f"M7: fraction of boundary pixels inside the extent is {frac_inside:.3f}, expected 0 < f < 1")

    return Mask(
        file_id=file_id,
        extent=extent,
        boundary=boundary,
        distance=dist_raw.astype(np.float32),
        field_id=np.where(extent, fid_raw, 0.0).astype(np.int32),
        tiepoint=tiepoint,
        warnings=tuple(warnings),
        pixel_scale=scale,
    )


def is_empty(mask: Mask) -> bool:
    """True when the extent band has no field pixel."""
    return not bool(mask.extent.any())


def field_ids(mask: Mask) -> np.ndarray:
    """Sorted unique field IDs inside the extent; empty array for an empty mask."""
    if is_empty(mask):
        return np.array([], dtype=np.int32)
    return np.unique(mask.field_id[mask.extent])


def _count_components(binary: np.ndarray, connectivity: int) -> int:
    """Number of connected components of a 2-D bool array (4 or 8 connectivity)."""
    if connectivity == 4:
        steps = ((1, 0), (-1, 0), (0, 1), (0, -1))
    else:
        steps = tuple((dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0))
    h, w = binary.shape
    remaining = set(zip(*(a.tolist() for a in np.nonzero(binary))))
    count = 0
    while remaining:
        count += 1
        queue = deque([remaining.pop()])
        while queue:
            r, c = queue.popleft()
            for dr, dc in steps:
                nb = (r + dr, c + dc)
                if nb in remaining:
                    remaining.remove(nb)
                    queue.append(nb)
    return count


def field_table(mask: Mask) -> list[FieldInfo]:
    """One FieldInfo per band-3 ID. A multipart ID stays one field here."""
    table: list[FieldInfo] = []
    last = CHIP_SIZE - 1
    for fid in field_ids(mask):
        region = mask.field_id == fid
        rows, cols = np.nonzero(region)
        table.append(
            FieldInfo(
                fid=int(fid),
                n_pixels=int(region.sum()),
                n_core=int((region & ~mask.boundary).sum()),
                n_components_4=_count_components(region, 4),
                n_components_8=_count_components(region, 8),
                touches_frame=bool(
                    (rows == 0).any() or (rows == last).any() or (cols == 0).any() or (cols == last).any()
                ),
            )
        )
    return table


def check_alignment(chip: Chip, mask: Mask) -> None:
    """Raise AlignmentError unless the mask grid is the chip grid (10 m, +5 m centre offset).

    An empty mask carries no labels to misalign, so it is not checked.
    """
    if is_empty(mask):
        return
    if tuple(mask.pixel_scale) != (10.0, 10.0):
        raise AlignmentError(f"{mask.file_id}: pixel scale {mask.pixel_scale}, expected (10, 10)")
    ulx, uly = mask.tiepoint
    if abs(chip.x[0] - ulx - 5.0) > 1e-3:
        raise AlignmentError(f"{mask.file_id}: x[0] - ulx = {chip.x[0] - ulx:.4f}, expected 5.0")
    if abs(uly - chip.y[0] - 5.0) > 1e-3:
        raise AlignmentError(f"{mask.file_id}: uly - y[0] = {uly - chip.y[0]:.4f}, expected 5.0")
