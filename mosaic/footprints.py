"""Footprints of the AI4Boundaries TEST chips of one country, from the image files' coordinates only.

Only the ``x`` and ``y`` coordinate vectors and the CRS attribute of each test image file are read; no data variable, no
mask, no label. Which files are test comes from the split CSV. Cached as JSON so the files are opened once.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path


def test_ids(split_csv: Path, country: str) -> list[str]:
    with open(split_csv, newline="", encoding="utf-8") as f:
        return sorted(r["file_id"] for r in csv.DictReader(f) if r["split"] == "test" and r["file_id"].startswith(country + "_"))


def read_extent(path: Path) -> dict:
    """{'x': [min, max], 'y': [min, max], 'crs_wkt': str} of pixel centres, from coordinates only."""
    import xarray as xr

    with xr.open_dataset(path, engine="h5netcdf", decode_times=False, drop_variables=["B2", "B3", "B4", "B8", "NDVI"]) as ds:
        x, y = ds["x"].values, ds["y"].values
        attrs = ds["spatial_ref"].attrs if "spatial_ref" in ds else {}
        wkt = next((str(attrs[k]) for k in ("spatial_ref", "crs_wkt") if str(attrs.get(k, "")).strip()), "")
    if not wkt:   # some chips carry no CRS attribute; every AI4Boundaries chip is on ETRS89 / LAEA Europe
        from pyproj import CRS
        wkt = CRS.from_epsg(3035).to_wkt()
    return {"x": [float(x.min()), float(x.max())], "y": [float(y.min()), float(y.max())], "crs_wkt": wkt}


def load_or_build(split_csv: Path, images_dir: Path, country: str, cache: Path) -> dict:
    """{'extents': {file_id: extent}, 'missing': [test ids with no image file on disk]}."""
    cache = Path(cache)
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    ext, missing = {}, []
    for fid in test_ids(split_csv, country):
        p = Path(images_dir) / country / f"{fid}_S2_10m_256.nc"
        if p.exists():
            ext[fid] = read_extent(p)
        else:
            missing.append(fid)
    doc = {"country": country, "extents": ext, "missing": missing}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(doc, indent=1, sort_keys=True), encoding="utf-8")
    return doc


def footprint_polygons(doc: dict, dst_epsg: int) -> dict:
    """{file_id: shapely polygon in EPSG ``dst_epsg``}: the chip's 2.56 km square (pixel edges, +-5 m) transformed."""
    from pyproj import CRS, Transformer
    from shapely.geometry import Polygon

    out, cache = {}, {}
    for fid, e in doc["extents"].items():
        wkt = e["crs_wkt"]
        if wkt not in cache:
            cache[wkt] = Transformer.from_crs(CRS.from_wkt(wkt), f"EPSG:{dst_epsg}", always_xy=True)
        tr = cache[wkt]
        x0, x1, y0, y1 = e["x"][0] - 5.0, e["x"][1] + 5.0, e["y"][0] - 5.0, e["y"][1] + 5.0
        ring, n = [], 8
        for k in range(n):
            ring.append((x0 + (x1 - x0) * k / n, y0))
        for k in range(n):
            ring.append((x1, y0 + (y1 - y0) * k / n))
        for k in range(n):
            ring.append((x1 - (x1 - x0) * k / n, y1))
        for k in range(n):
            ring.append((x0, y1 - (y1 - y0) * k / n))
        out[fid] = Polygon([tr.transform(a, b) for a, b in ring])
    return out
