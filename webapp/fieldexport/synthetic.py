"""The synthetic sample of build-spec-full 14.7: two chips in the real export format, built with no RNG.

SYN_0001 (labelled, 256 x 256) sits with its upper-left corner at the EPSG:3035 natural origin
(4,321,000, 3,210,000) = (lon 10, lat 52). SYN_0002 (unlabelled) sits 4,000 m east.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT / "webapp", _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import numpy as np  # noqa: E402
from pyproj import CRS  # noqa: E402

from fieldexport import build  # noqa: E402
from fieldseg import io, metrics, xlayer  # noqa: E402

RUN_ID = "synthetic-0001"
ARM = "A6"
CREATED_UTC = "2026-12-01T00:00:00Z"
_CRS_WKT = CRS.from_epsg(3035).to_wkt()


def _axes(east_offset_m: float = 0.0):
    j = np.arange(256, dtype=np.float64)
    return 4321005.0 + east_offset_m + 10.0 * j, 3209995.0 - 10.0 * j


def reference_syn1() -> tuple[np.ndarray, np.ndarray]:
    """(extent bool, field_id int32) of SYN_0001: ids 11..14, four 64 x 64 blocks."""
    fid = np.zeros((256, 256), dtype=np.int32)
    fid[64:128, 64:128] = 11
    fid[64:128, 128:192] = 12
    fid[128:192, 64:128] = 13
    fid[128:192, 128:192] = 14
    return fid != 0, fid


def prediction_syn1() -> np.ndarray:
    P = np.ones((256, 256), dtype=np.int32)  # label 1: everything outside the 128 x 128 block
    P[64:128, 64:128] = 2
    P[64:128, 128:160] = 3
    P[64:128, 160:192] = 4
    P[128:192, 64:192] = 5
    return P


def prediction_syn2() -> np.ndarray:
    i, j = np.indices((256, 256))
    return np.where(i + j < 256, 1, 2).astype(np.int32)


def ndvi_syn1() -> np.ndarray:
    """(6, 256, 256): 0.1 + 0.1 t in parcel 11, 0.6 - 0.08 t in parcel 12, 0.3 elsewhere."""
    _, fid = reference_syn1()
    t = np.arange(6, dtype=np.float64)[:, None, None]
    out = np.full((6, 256, 256), 0.3)
    out = np.where(fid == 11, 0.1 + 0.1 * t, out)
    out = np.where(fid == 12, 0.6 - 0.08 * t, out)
    return out


def ndvi_syn2() -> np.ndarray:
    ramp = 0.1 + 0.002 * np.arange(256, dtype=np.float64)
    return np.broadcast_to(ramp[None, None, :], (6, 256, 256)).copy()


def make_chip(fid: str, stack: np.ndarray, x, y) -> io.Chip:
    """An ``io.Chip`` whose recomputed NDVI equals ``stack`` (red 0.2 reflectance, NIR from the NDVI)."""
    red = np.full(stack.shape, 2000.0)
    nir = red * (1.0 + stack) / (1.0 - stack)
    refl = np.stack([np.full(stack.shape, 500.0), np.full(stack.shape, 700.0), red, nir], axis=1).astype(np.float32)
    return io.Chip(file_id=fid, refl=refl, ndvi_shipped=stack.astype(np.float32), x=np.asarray(x), y=np.asarray(y),
                   crs_wkt=_CRS_WKT)


def sample_chips() -> dict[str, dict]:
    x1, y1 = _axes(0.0)
    x2, y2 = _axes(4000.0)
    s1, s2 = ndvi_syn1(), ndvi_syn2()
    ext, fid = reference_syn1()
    return {
        "SYN_0001": {"chip": make_chip("SYN_0001", s1, x1, y1), "stack": s1, "pred": prediction_syn1(),
                     "extent": ext, "field_id": fid},
        "SYN_0002": {"chip": make_chip("SYN_0002", s2, x2, y2), "stack": s2, "pred": prediction_syn2(),
                     "extent": None, "field_id": None},
    }


def make_sample(out_dir: Path) -> Path:
    """Write the synthetic export under ``out_dir`` and return the path of ``demo_manifest.json``."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    chips = []
    for fid, c in sample_chips().items():
        ds = xlayer.chip_dataset(c["chip"], stack=c["stack"])
        mask = build.RefRaster(c["extent"], c["field_id"]) if c["extent"] is not None else None
        scores = {}
        if mask is not None:
            scores[ARM] = build.chip_numbers(metrics.score_chip(c["pred"], c["extent"], c["field_id"]))
        entry = build.export_chip(fid, "synthetic", ds, {ARM: c["pred"]}, mask, scores, out_dir)
        entry["note"] = "synthetic, labelled" if mask is not None else "synthetic, no reference"
        chips.append(entry)
    return build.write_manifest(
        out_dir, run_id=RUN_ID, split="synthetic", banner=build.BANNERS["synthetic"],
        frozen_sha256=hashlib.sha256(b"synthetic-frozen").hexdigest(),
        code_sha256=hashlib.sha256(b"synthetic-code").hexdigest(), arms=[ARM], chips=chips,
        created_utc=CREATED_UTC,
    )


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else _ROOT / "data" / "processed" / "demo" / "synthetic"
    print(make_sample(target))
