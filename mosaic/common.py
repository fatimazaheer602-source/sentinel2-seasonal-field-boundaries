"""Shared constants and helpers of the mosaic (demo-only contiguous blocks). Nothing runs at import time except path setup."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Network speed (the Punjab pilot lost most of its time to directory listings): set before rasterio is imported.
for _k, _v in (("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR"), ("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif"),
               ("GDAL_HTTP_TIMEOUT", "60"), ("GDAL_HTTP_CONNECTTIMEOUT", "20"), ("GDAL_HTTP_MAX_RETRY", "3"), ("GDAL_HTTP_RETRY_DELAY", "2"), ("VSI_CACHE", "TRUE"),
               ("GDAL_HTTP_MULTIPLEX", "YES"), ("GDAL_NUM_THREADS", "1")):
    os.environ.setdefault(_k, _v)
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"

# region key -> fixed choices of the pre-registered rule
REGIONS = {
    "PK": {"prefix": "PKM", "country": "PK", "name": "Punjab, Pakistan (Sahiwal)",
           "mode": "fixed", "tile": "43RBP", "row0": 4096, "col0": 6912, "district": "Sahiwal",
           "point": (72.62405660089323, 30.341697613734304)},          # PK_21 centre (results/pk/tiles.json)
    "FR": {"prefix": "FRM", "country": "FR", "name": "Beauce, France", "mode": "centred", "point": (1.65, 48.30)},
    "AT": {"prefix": "ATM", "country": "AT", "name": "Marchfeld, Austria", "mode": "centred", "point": (16.65, 48.25)},
}
SCENE_START, SCENE_END = "2019-01-01", "2019-10-31"


class Paths:
    def __init__(self, region: str, root: Path = ROOT):
        self.region, self.root = region, Path(root)
        self.chips = self.root / "data" / "interim" / "mosaic" / region
        self.results = self.root / "results" / "mosaic" / region
        self.logs = self.results / "logs"
        self.block_json = self.results / "block.json"
        self.predictions = self.results / "predictions"
        self.export = self.root / "data" / "processed" / "demo" / f"mosaic-{region.lower()}"
        self.rule = self.root / "configs" / "pk" / "tile_rule.json"

    def chip_path(self, name: str) -> Path:
        return self.chips / f"{name}_S2_10m_256.nc"


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_json(path: Path, doc) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_text(json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n", encoding="utf-8")
    tmp.replace(path)


# ----------------------------------------------------------------------------- captions (project-lead ruling 2026-12-07)
AREA_NAME = {"PK": "Punjab (Sahiwal)", "FR": "France (Beauce)", "AT": "Austria (Marchfeld)"}
CAPTION_TMPL = ("Large area, demo only: 16 adjacent 2.56 km tiles in {area}, each predicted on its own with the settings "
                "frozen on French validation. No reference fields and no score. Straight seams every 2.56 km are tile "
                "edges. Imagery: our own six-month NDVI composite of 2019 Sentinel-2 (same recipe as the Punjab tiles), "
                "not the AI4Boundaries composite.")


def caption(region: str) -> str:
    return CAPTION_TMPL.format(area=AREA_NAME[region])


def credits(region: str) -> str:
    c = "Sentinel-2 L2A (Copernicus) via Earth Search"
    return c + "; district check: geoBoundaries PAK ADM2" if region == "PK" else c


def run_id(region: str, frozen_sha: str) -> str:
    """block-<region>-<first 12 hex of sha256(configs/frozen_v3.json)>; the same 12 hex as the pk-unscored run."""
    return f"block-{region.lower()}-{frozen_sha[:12]}"
