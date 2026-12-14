"""CRS-aware display export of the Punjab run (extension design 3.2 Web, 9.10, 9.9). No Django, no label, no score.

    .venv/bin/python -I -B "<root>/webapp/fieldexport/build_crs.py" [--root R] [--out R/data/processed/demo/pk]

Reads the Punjab chips (``data/interim/punjab/images/PK/<name>_S2_10m_256.nc``) and the France-frozen predictions
(``results/pk/predictions/<arm file>/<name>.npz``, ``chips.json``, ``run_info.json``, ``MANIFEST.sha256``). The source CRS is
taken from each chip's ``crs_wkt`` (EPSG:32643 for Punjab), never from a constant: polygons go through
``polygons.polygonize`` and ``polygons.simplify_coverage`` (both CRS-neutral, metres) and then a ``pyproj`` transform to
EPSG:4326; rasters are warped with ``rasterio.warp.reproject`` to EPSG:3857. Every prediction property has ``status`` "none";
there is no reference layer and no ``ChipScore`` row. Split key ``unlabelled``; banner and caption are the fixed texts of
9.10 and 9.9. No label-touch row is needed: no label exists (the design lists none for Punjab).

Refuses (exit 2): UNSEALED marker; manifest mismatch; ``run_info.json`` not the fixed unscored run (split, status, banner,
caption, run id from frozen_v3); chip list differing between ``run_info`` and ``chips.json``; non-empty output directory.
build.py, polygons.py and rasters.py stay byte-identical (R1): the functions below are copies, with the CRS as a parameter.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "webapp", _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import matplotlib  # noqa: E402
import numpy as np  # noqa: E402
import shapely  # noqa: E402
from PIL import Image  # noqa: E402
from pyproj import CRS, Transformer  # noqa: E402
from rasterio.crs import CRS as RioCRS  # noqa: E402
from rasterio.transform import Affine  # noqa: E402
from rasterio.warp import Resampling, calculate_default_transform, reproject  # noqa: E402

from atpk import common as C  # noqa: E402  (UNSEALED marker, frozen_v3 path; installs no hook)
from fieldexport import polygons  # noqa: E402
from fieldexport.banners import BANNERS  # noqa: E402
from fieldseg import io, select as _select, xlayer  # noqa: E402

SPLIT = "unlabelled"
DST_CRS = "EPSG:3857"
SIMPLIFY_TOLERANCE_M = polygons.SIMPLIFY_TOLERANCE_M
NDVI_RANGE = (-0.2, 1.0)
SIZE_LIMIT_BYTES = 300_000_000
CAPTION = (  # design 9.9, fixed; run_info.json must carry exactly this text
    "Unscored illustration, no ground truth. Punjab, Pakistan, 2019: six monthly Sentinel-2 composites built for this "
    "demo by an approximation of the AI4Boundaries recipe. Segments from A6 (and the baseline C6) with parameters "
    "frozen on French validation; nothing was tuned here and no score exists. The local survey unit, the killa "
    "(0.405 ha, about 40 pixels), is below the parcel size the method resolved in France (2% of parcels under 0.5 ha "
    "recalled, France test) and in the Slovenian stress chips (1%). The merge threshold's scale on these composites is "
    "not validated. Segments may group several fields or split one; nothing here measures which."
)


class Refusal(Exception):
    pass


# ----------------------------------------------------------------------------- small helpers
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def verify_hash_manifest(directory: Path, name: str = "MANIFEST.sha256") -> list[str]:
    mpath = Path(directory) / name
    if not mpath.is_file():
        raise Refusal(f"{mpath} is missing")
    rels = []
    for line in mpath.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, _, rel = line.partition("  ")
        rel = rel.strip().lstrip("*")
        target = Path(directory) / rel
        if not target.is_file():
            raise Refusal(f"{target} listed but missing")
        if sha256_file(target) != digest.strip():
            raise Refusal(f"sha256 mismatch: {target}")
        rels.append(rel)
    return rels


def _py(v):
    if v is None:
        return None
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else float(v)
    return v


def _round(v, nd: int):
    v = _py(v)
    return None if v is None else round(v, nd)


def _affine(x, y) -> Affine:
    return polygons.affine(x, y)


def to_wgs84(geoms, src_crs: CRS) -> list:
    """Projected metres in ``src_crs`` -> [lon, lat], rounded to 6 decimals (a copy of polygons.to_wgs84 with the CRS given)."""
    tr = Transformer.from_crs(src_crs, "EPSG:4326", always_xy=True)

    def fn(xs, ys):
        lon, lat = tr.transform(xs, ys)
        return np.round(lon, 6), np.round(lat, 6)

    return [shapely.transform(g, fn, interleaved=False) for g in geoms]


def footprint(x, y, src_crs: CRS) -> tuple[dict, list[float]]:
    x0, x1 = float(x[0]) - 5.0, float(x[-1]) + 5.0
    y1, y0 = float(y[0]) + 5.0, float(y[-1]) - 5.0
    ring = shapely.Polygon([(x0, y1), (x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    (g,) = to_wgs84([ring], src_crs)
    coords = [[float(a), float(b)] for a, b in g.exterior.coords]
    lons, lats = [c[0] for c in coords], [c[1] for c in coords]
    return {"type": "Polygon", "coordinates": [coords]}, [min(lons), min(lats), max(lons), max(lats)]


def chip_crs(chip) -> CRS:
    crs = CRS.from_wkt(chip.crs_wkt)
    if not crs.is_projected:
        raise Refusal(f"{chip.file_id}: crs_wkt is not a projected CRS")
    return crs


# ----------------------------------------------------------------------------- rasters (copies of rasters.py, CRS given)
def _dst_grid(shape, x, y, src_crs):
    h, w = shape
    return calculate_default_transform(src_crs=src_crs, dst_crs=DST_CRS, width=w, height=h,
                                       left=float(x[0]) - 5.0, bottom=float(y[-1]) - 5.0,
                                       right=float(x[-1]) + 5.0, top=float(y[0]) + 5.0)


def _lonlat_bounds(t: Affine, w: int, h: int) -> tuple[float, float, float, float]:
    tr = Transformer.from_crs(DST_CRS, "EPSG:4326", always_xy=True)
    west, north = tr.transform(t.c, t.f)
    east, south = tr.transform(t.c + t.a * w, t.f + t.e * h)
    down = lambda v: float(np.floor(v * 1e6) / 1e6)  # noqa: E731
    up = lambda v: float(np.ceil(v * 1e6) / 1e6)  # noqa: E731
    return down(west), down(south), up(east), up(north)


def warp_band(band: np.ndarray, x, y, src_crs: CRS):
    rio = RioCRS.from_wkt(src_crs.to_wkt())
    band = np.asarray(band, dtype=np.float32)
    t, w, h = _dst_grid(band.shape, x, y, rio)
    src_t = _affine(x, y)
    vals = np.full((h, w), np.nan, dtype=np.float32)
    reproject(band, vals, src_transform=src_t, src_crs=rio, dst_transform=t, dst_crs=DST_CRS,
              resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
    inside = np.zeros((h, w), dtype=np.float32)
    reproject(np.ones(band.shape, dtype=np.float32), inside, src_transform=src_t, src_crs=rio,
              dst_transform=t, dst_crs=DST_CRS, resampling=Resampling.nearest, src_nodata=0.0, dst_nodata=0.0)
    return vals, inside > 0, t, _lonlat_bounds(t, w, h)


def _save_png(rgba: np.ndarray, out: Path) -> None:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.ascontiguousarray(rgba, dtype=np.uint8), "RGBA").save(out, format="PNG")


def warp_png(band, x, y, src_crs, *, cmap, vmin: float, vmax: float, out: Path):
    vals, inside, _, bounds = warp_band(band, x, y, src_crs)
    ok = inside & np.isfinite(vals)
    norm = np.clip((np.where(ok, vals, vmin) - vmin) / (vmax - vmin), 0.0, 1.0)
    cm = matplotlib.colormaps["gray" if cmap is None else cmap]
    rgba = (cm(norm) * 255.0 + 0.5).astype(np.uint8)
    rgba[..., 3] = np.where(ok, 255, 0)
    rgba[~ok, :3] = 0
    _save_png(rgba, out)
    return bounds


def truecolour_png(ds, src_crs, out: Path):
    t_idx = [d.month for d in io.DATES].index(7)
    refl = np.asarray(ds["refl"].values)[t_idx]
    x, y = np.asarray(ds["x"].values), np.asarray(ds["y"].values)
    rgb = np.stack([refl[io.BANDS.index(b)] for b in ("B4", "B3", "B2")], axis=-1).astype(np.float64)
    good = np.isfinite(rgb).all(axis=-1)
    lo, hi = np.percentile(rgb[good], [2, 98]) if good.any() else (0.0, 1.0)
    if hi <= lo:
        hi = lo + 1e-6
    scaled = np.clip((rgb - lo) / (hi - lo), 0.0, 1.0)
    chans, inside, bounds = [], None, None
    for k in range(3):
        v, ins, _, bounds = warp_band(np.where(good, scaled[..., k], np.nan), x, y, src_crs)
        chans.append(v)
        inside = ins if inside is None else inside
    ok = inside & np.isfinite(chans[0])
    rgba = np.zeros(chans[0].shape + (4,), dtype=np.uint8)
    for k in range(3):
        rgba[..., k] = np.where(ok, np.nan_to_num(chans[k]) * 255.0 + 0.5, 0).astype(np.uint8)
    rgba[..., 3] = np.where(ok, 255, 0)
    _save_png(rgba, out)
    return bounds


# ----------------------------------------------------------------------------- one chip
def _frame_labels(L: np.ndarray) -> np.ndarray:
    return np.unique(np.concatenate([L[0, :], L[-1, :], L[:, 0], L[:, -1]]))


def _write_geojson(fc: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fc, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def _layer(chip_dir: Path, name: str, kind: str, arm=None, month=None, n_features=None, bounds=None) -> dict:
    d = {"name": name, "kind": kind, "arm": arm, "month": month, "sha256": sha256_file(chip_dir / name),
         "n_features": n_features}
    if bounds is not None:
        d["bounds"] = [float(b) for b in bounds]
    return d


def export_chip(fid: str, chip, layers: dict[str, np.ndarray], out_dir: Path) -> dict:
    """One unlabelled chip: a prediction layer per arm (status "none"), six NDVI months, July true colour."""
    src_crs = chip_crs(chip)
    ds = xlayer.chip_dataset(chip)
    chip_dir = Path(out_dir) / fid
    chip_dir.mkdir(parents=True, exist_ok=True)
    x, y = np.asarray(ds["x"].values), np.asarray(ds["y"].values)
    stack = np.asarray(ds["ndvi"].values, dtype=np.float64)
    dates = [str(np.datetime_as_string(t, unit="D")) for t in ds["time"].values]
    events: list[str] = []
    entry_layers: list[dict] = []
    for arm in sorted(layers):
        P = np.asarray(layers[arm])
        traj = xlayer.label_trajectories(stack, P)
        traj_vals, traj_idx = traj.values, {int(v): i for i, v in enumerate(traj["label"].values)}
        sizes = dict(zip(*[a.tolist() for a in np.unique(P, return_counts=True)]))
        frame = {int(v) for v in _frame_labels(P)}

        def props(lab, arm=arm, sizes=sizes, frame=frame, traj_vals=traj_vals, traj_idx=traj_idx):
            area = int(sizes[lab])
            return {"chip_id": fid, "split": SPLIT, "arm": arm, "label": int(lab), "area_px": area,
                    "area_ha": round(area * 0.01, 4), "touches_frame": lab in frame, "status": "none",
                    "matched_ref": None, "iou": None, "best_for_refs": None, "under_seg": False,
                    "ndvi_mean": [_round(v, 4) for v in traj_vals[traj_idx[lab]]]}

        pairs = polygons.polygonize(P, x, y)
        geoms, ok = polygons.simplify_coverage([g for _, g in pairs], SIMPLIFY_TOLERANCE_M)
        if pairs and not ok:
            events.append(f"pred_{arm}: coverage_simplify result not valid; exported unsimplified")
        feats = [{"geometry": g, "properties": props(lab)} for (lab, _), g in zip(pairs, to_wgs84(geoms, src_crs))]
        name = f"pred_{arm}.geojson"
        _write_geojson(polygons.feature_collection(feats), chip_dir / name)
        entry_layers.append(_layer(chip_dir, name, "pred", arm=arm, n_features=len(feats)))
    for t, d in enumerate(dates):
        name = f"ndvi_{d}.png"
        b = warp_png(stack[t], x, y, src_crs, cmap="viridis", vmin=NDVI_RANGE[0], vmax=NDVI_RANGE[1], out=chip_dir / name)
        entry_layers.append(_layer(chip_dir, name, "ndvi", month=d, bounds=b))
    b = truecolour_png(ds, src_crs, chip_dir / "truecolour.png")
    entry_layers.append(_layer(chip_dir, "truecolour.png", "truecolour", bounds=b))
    fp, bbox = footprint(x, y, src_crs)
    return {"file_id": fid, "country": fid[:2], "labelled": False, "scored": False, "note": "", "bbox_wgs84": bbox,
            "footprint": fp, "layers": entry_layers, "scores": {}, "events": events}


# ----------------------------------------------------------------------------- refusals and main
def code_sha256(root: Path) -> str:
    h = hashlib.sha256()
    for sub in ("src/fieldseg", "webapp/fieldexport"):
        for p in sorted((root / sub).glob("*.py")):
            h.update(str(p.relative_to(root)).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def _dir_bytes(p: Path) -> int:
    return sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file())


def check_preconditions(root: Path, pred: Path, out: Path) -> dict:
    try:
        C.require_not_unsealed(root)
    except C.AtRefusal as exc:
        raise Refusal(str(exc)) from None
    verify_hash_manifest(pred)
    try:
        info = json.loads((pred / "run_info.json").read_text(encoding="utf-8"))
        listed = json.loads((pred / "chips.json").read_text(encoding="utf-8"))["predicted"]
    except (OSError, ValueError, KeyError) as exc:
        raise Refusal(f"run_info.json or chips.json unreadable: {exc}") from None
    sha_v3 = sha256_file(C.AtPaths(root).freeze_t)
    for key, want in (("split", SPLIT), ("status", "none"), ("banner", BANNERS[SPLIT]), ("caption", CAPTION),
                      ("run_id", f"pk-unscored-{sha_v3[:12]}"), ("frozen_v3_sha256", sha_v3)):
        if info.get(key) != want:
            raise Refusal(f"run_info.json: {key} is not the fixed value")
    if sorted(listed) != sorted(info.get("chips", [])):
        raise Refusal("run_info.json and chips.json list different chips")
    if Path(out).exists() and any(Path(out).iterdir()):
        raise Refusal(f"{out} exists and is not empty (never overwritten)")
    return info


def build(root: Path, out: Path, *, pred: Path | None = None, images: Path | None = None) -> Path:
    root, out = Path(root), Path(out)
    pred = Path(pred) if pred else root / "results" / "pk" / "predictions"
    images = Path(images) if images else root / "data" / "interim" / "punjab" / "images" / "PK"
    info = check_preconditions(root, pred, out)
    out.mkdir(parents=True, exist_ok=True)
    arms = list(info["arms_shown"])
    chips = []
    for name in sorted(info["chips"]):
        chip = io.load_chip(images / f"{name}_S2_10m_256.nc")
        layers = {}
        for arm in arms:
            with np.load(pred / _select.arm_file(arm) / f"{name}.npz", allow_pickle=False) as z:
                layers[arm] = z["labels"].astype(np.int32)
        chips.append(export_chip(name, chip, layers, out))
    if _dir_bytes(out) > SIZE_LIMIT_BYTES:
        raise Refusal("export over 300 MB; nothing cut silently, escalate")
    doc = {"run_id": info["run_id"], "split": SPLIT, "banner": BANNERS[SPLIT], "frozen_sha256": info["frozen_v3_sha256"],
           "code_sha256": code_sha256(root), "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "arms": sorted(arms), "chips": chips, "caption": info["caption"], "attribution": info.get("attribution"),
           "source_crs": "from each chip's crs_wkt (EPSG:32643 expected)", "status": "none",
           "tile_rule_sha256": info.get("tile_rule_sha256"), "predictions_manifest_sha256": sha256_file(pred / "MANIFEST.sha256"),
           "code_sha256_scope": "sha256 over src/fieldseg/*.py and webapp/fieldexport/*.py"}
    p = out / "demo_manifest.json"
    p.write_text(json.dumps(doc, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    root = Path(a.root)
    out = Path(a.out) if a.out else root / "data" / "processed" / "demo" / "pk"
    try:
        import threadpoolctl

        threadpoolctl.threadpool_limits(1)
        p = build(root, out)
    except Refusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
