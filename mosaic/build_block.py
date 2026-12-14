"""Build one contiguous 4 x 4 chip block (1024 x 1024 px) of monthly NDVI composites. Demo only: no label, no score.

    .venv/bin/python -I -B mosaic/build_block.py --region PK|FR|AT [--workers 6] [--chip-workers 4]

Rule: docs/worklog.md, "Demo extension: large contiguous areas ... pre-registered 2026-12-07". One 1024-px window is read per
scene and band; the composite (atpk/pk_composite.build_composite, unchanged) runs per 256-px chip on slices of that array
(every step is per pixel along time, so this equals building each chip from its own window). Writes
data/interim/mosaic/<REGION>/<name>_S2_10m_256.nc and results/mosaic/<REGION>/block.json.
"""

from __future__ import annotations

import argparse
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from mosaic import common as MC  # noqa: E402  (sets GDAL / thread env before rasterio)
from mosaic import plan as PL  # noqa: E402

import numpy as np  # noqa: E402

from atpk import pk_stac as ST  # noqa: E402


# ----------------------------------------------------------------------------- reading
def read_item_block(open_fn, item: dict, keys: dict, row0: int, col0: int, size: int, offset_property, meter):
    """One scene over a ``size`` x ``size`` window: ``(clear_fraction, obs)`` with obs float32 (4, size, size) (NaN where
    not clear, DN 0, or <= 0 after the BOA offset), or ``(frac, None)`` if under 1% of pixels are clear.
    Same rules as ``pk_stac.read_bands``; the SCL (20 m) window is ``size / 2`` and repeated 2 x 2."""
    if row0 % 2 or col0 % 2 or size % 2:
        raise ST.StacError("window offsets and size must be even for the 20 m SCL grid")
    scl = ST.read_window(open_fn, item["assets"][keys["SCL"]]["href"], row0 // 2, col0 // 2, size // 2, meter)
    scl = np.repeat(np.repeat(scl, 2, axis=0), 2, axis=1)
    clear = ST.clear_mask(scl)
    frac = float(clear.mean())
    if frac < ST.MIN_CLEAR_ITEM:
        return frac, None
    out = np.empty((4, size, size), dtype=np.float32)
    for i, band in enumerate(("B2", "B3", "B4", "B8")):
        out[i] = ST.read_window(open_fn, item["assets"][keys[band]]["href"], row0, col0, size, meter).astype(np.float32)
    zero = (out == 0.0).any(axis=0)
    if ST.needs_offset_removal(item.get("properties", {}), offset_property):
        out -= np.float32(ST.BOA_OFFSET)
        zero |= (out <= 0.0).any(axis=0)
    out[:, ~clear | zero] = np.nan
    return frac, out


def read_block_series(open_factory, items: list[dict], keys: dict, row0: int, col0: int, size: int, offset_property,
                      workers: int = 6, tries: int = 3, log=print):
    """All scenes of a block: ``(days int64 (T,), obs float32 (T, 4, size, size), item_log, meter)``.
    ``open_factory()`` -> ``open_fn`` (a fresh opener per scene, closed with ``.close()`` if it has one)."""
    kept, dropped = ST.first_per_tile_day(items)
    item_log = [{"id": d["id"], "used": False, "dropped": f"same tile and day as {d['kept']}"} for d in dropped]
    total = ST.Meter()
    lock = threading.Lock()
    done = [0]

    def one(it):
        last = None
        for k in range(tries):
            m = ST.Meter()
            opener = open_factory()
            try:
                frac, obs = read_item_block(opener, it, keys, row0, col0, size, offset_property, m)
                break
            except ST.StacError as exc:
                last = exc
                time.sleep(2.0 * (k + 1))
            finally:
                if hasattr(opener, "close"):
                    opener.close()
        else:
            raise ST.StacError(f"scene {it.get('id')} failed {tries} times: {last}")
        with lock:
            total.raster_bytes += m.raster_bytes
            total.n_windows += m.n_windows
            done[0] += 1
            n = done[0]
        log(f"  scene {n}/{len(kept)} {it.get('id')} clear={frac:.3f} used={obs is not None} t={total.minutes():.1f} min")
        return it, frac, obs

    with ThreadPoolExecutor(max_workers=workers) as ex:
        res = list(ex.map(one, kept))
    days, arrs = [], []
    for it, frac, obs in res:
        props = it.get("properties", {})
        item_log.append({"id": it.get("id"), "baseline": props.get("s2:processing_baseline"),
                         "offset_property": props.get(offset_property) if offset_property else None,
                         "clear_fraction": frac, "used": obs is not None})
        if obs is not None:
            days.append(ST.item_day(it))
            arrs.append(obs)
    if not days:
        return np.array([], dtype=np.int64), np.empty((0, 4, size, size), np.float32), item_log, total
    order = np.argsort(days, kind="stable")
    days = np.asarray(days, dtype=np.int64)[order]
    obs = np.stack([arrs[i] for i in order])
    return days, obs, item_log, total


def rasterio_opener_factory():
    import rasterio

    def factory():
        return ST.CachedOpener(rasterio.open, max_open=8)

    return factory


# ----------------------------------------------------------------------------- composite per chip
_G: dict = {}


def _chip_job(spec):
    from atpk import pk_composite as PC

    r, c, name, x0, y0, path = spec
    s = PL.CHIP
    obs = np.ascontiguousarray(_G["obs"][:, :, r * s:(r + 1) * s, c * s:(c + 1) * s])
    comp = PC.build_composite(_G["days"], obs)
    x, y = PC.chip_xy(x0, y0)
    PC.write_chip_nc(Path(path), comp, x, y, _G["wkt"])
    ok, why = PC.verify_chip_file(Path(path))
    return {"name": name, "ok": bool(ok), "why": why, "mean_n_kept": float(comp["n_kept"].mean()),
            "min_n_kept": int(comp["n_kept"].min())}


def build_chips(days, obs, chips: list[dict], paths: MC.Paths, epsg: int, workers: int = 4) -> list[dict]:
    import multiprocessing as mp

    from pyproj import CRS

    _G.update(days=days, obs=obs, wkt=CRS.from_epsg(epsg).to_wkt())
    specs = [(ch["r"], ch["c"], ch["name"], ch["x0"], ch["y0"], str(paths.chip_path(ch["name"]))) for ch in chips]
    if workers <= 1:
        return [_chip_job(s) for s in specs]
    with mp.get_context("fork").Pool(workers) as pool:
        return pool.map(_chip_job, specs, chunksize=1)


# ----------------------------------------------------------------------------- planning (network for the tile only)
def to_wgs84_polygon(box, epsg: int) -> dict:
    from pyproj import Transformer

    tr = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True)
    x0, y0, x1, y1 = box.bounds
    ring = []
    for k in range(10):
        ring.append((x0 + (x1 - x0) * k / 10, y0))
    for k in range(10):
        ring.append((x1, y0 + (y1 - y0) * k / 10))
    for k in range(10):
        ring.append((x1 - (x1 - x0) * k / 10, y1))
    for k in range(10):
        ring.append((x0, y1 - (y1 - y0) * k / 10))
    pts = [list(tr.transform(a, b)) for a, b in ring]
    pts.append(pts[0])
    return {"type": "Polygon", "coordinates": [pts]}


def plan_region(region: str, root: Path, session, rule: dict, meter: ST.Meter, log=print) -> dict:
    """Search, choose the tile, place the block. Returns the plan dict (tile, i0, j0, shifts, reasons, chips...)."""
    from pyproj import Transformer

    cfg = MC.REGIONS[region]
    lon, lat = cfg["point"]
    start, end = ST.SCENE_START, ST.SCENE_END
    items = ST.search_items(session, collection=rule["collection"], intersects=ST.point_geometry(lon, lat),
                            start=start, end=end, api=rule["api"], meter=meter)
    tiles = {}
    for it in items:
        g = ST.tile_geometry(it, rule["asset_keys"]["B4"])
        tiles[g.tile] = PL.tile_from_geom(g)
    if not tiles:
        raise PL.PlanError("no scenes found at the region point")
    xy = {}
    for t in tiles.values():
        xy[t.epsg] = Transformer.from_crs("EPSG:4326", f"EPSG:{t.epsg}", always_xy=True).transform(lon, lat)
    notes = []
    if cfg["mode"] == "fixed":
        tile = tiles.get(cfg["tile"])
        if tile is None:
            raise PL.PlanError(f"tile {cfg['tile']} not among {sorted(tiles)}")
        i0, j0 = cfg["row0"] // PL.CHIP, cfg["col0"] // PL.CHIP
        from atpk import pk_tiles as T
        polys = T.load_district_polygons(root / rule["boundaries"]["file"], (cfg["district"],))
        poly = T.district_polygon_utm(polys[cfg["district"]])
        i, j, shift = PL.fit_fixed(tile, i0, j0, lambda a, b: poly.contains(PL.block_box(tile, a, b)))
        if shift != (0, 0):
            notes.append(f"shifted by {shift} whole chips (rows, cols) because the fixed block left the tile or the "
                         f"{cfg['district']} district polygon; first fitting shift in size order")
        footprints = None
    else:
        tile = PL.choose_tile(tiles, xy)
        x, y = xy[tile.epsg]
        i0, j0 = PL.centred_topleft(tile, x, y)
        from mosaic import footprints as FP
        P = root / "data" / "raw" / "ai4boundaries"
        doc = FP.load_or_build(P / "ai4boundaries_ftp_urls_sentinel2_split.csv", P / "images", cfg["country"],
                               root / "data" / "interim" / "mosaic" / f"_test_extents_{cfg['country']}.json")
        polys_fp = FP.footprint_polygons(doc, tile.epsg)
        def clear_fn(a, b):
            bx = PL.block_box(tile, a, b)
            return not any(bx.intersects(p) for p in polys_fp.values())
        if not clear_fn(i0, j0):
            hit = sorted(fid for fid, p in polys_fp.items() if PL.block_box(tile, i0, j0).intersects(p))
            notes.append(f"centred block at row cell {i0}, col cell {j0} intersects {len(hit)} test footprints "
                         f"(e.g. {hit[:4]}); moving east")
        j, moved = PL.move_east(tile, i0, j0, clear_fn)
        i, shift = i0, (0, moved)
        if moved:
            notes.append(f"moved east by {moved} chips to col cell {j}")
        footprints = {"n_test_files_on_disk": len(doc["extents"]), "n_test_ids_without_file": len(doc["missing"]),
                      "ids_without_file": doc["missing"],
                      "note": "footprints from the image files' x/y coordinates only; ids without a file on disk cannot be checked"}
    chips = PL.chip_list(tile, i, j, cfg["prefix"])
    x0, y0 = PL.block_corner(tile, i, j)
    return {"region": region, "region_name": cfg["name"], "rule": cfg["mode"], "tile": tile.name, "epsg": tile.epsg,
            "tile_c": tile.c, "tile_f": tile.f, "tile_height": tile.height, "tile_width": tile.width,
            "block_cell_row": i, "block_cell_col": j, "row0": i * PL.CHIP, "col0": j * PL.CHIP,
            "block_x0": x0, "block_y0": y0, "shift_cells_row_col": list(shift), "notes": notes,
            "test_footprint_check": footprints, "chips": chips}


# ----------------------------------------------------------------------------- main
def main(argv=None) -> int:
    import json

    import requests

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--region", required=True, choices=sorted(MC.REGIONS))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--chip-workers", type=int, default=4)
    ap.add_argument("--root", default=str(MC.ROOT))
    a = ap.parse_args(argv)
    root = Path(a.root)
    P = MC.Paths(a.region, root)
    if P.chips.exists() and any(P.chips.glob("*.nc")):
        print(f"refused: {P.chips} already has chip files (never overwritten)", file=sys.stderr)
        return 2
    t0 = time.monotonic()
    log = lambda s: print(s, flush=True)  # noqa: E731
    rule = json.loads(P.rule.read_text(encoding="utf-8"))
    session = requests.Session()
    meter = ST.Meter()
    plan = plan_region(a.region, root, session, rule, meter, log)
    log(f"plan: tile {plan['tile']} EPSG:{plan['epsg']} row0={plan['row0']} col0={plan['col0']} shift={plan['shift_cells_row_col']} {plan['notes']}")
    MC.write_json(P.block_json, {**plan, "status": "planned"})
    # scenes over the whole block
    bx = PL.block_box(PL.Tile(plan["tile"], plan["epsg"], plan["tile_c"], plan["tile_f"], plan["tile_height"], plan["tile_width"]),
                      plan["block_cell_row"], plan["block_cell_col"])
    items = ST.search_items(session, collection=rule["collection"], intersects=to_wgs84_polygon(bx, plan["epsg"]),
                            start=ST.SCENE_START, end=ST.SCENE_END, api=rule["api"], meter=meter)
    items = [it for it in items if ST.tile_id(it) == plan["tile"]]
    g0 = ST.tile_geometry(items[0], rule["asset_keys"]["B4"])
    for it in items:   # one grid only: every scene shares the tile's transform
        g = ST.tile_geometry(it, rule["asset_keys"]["B4"])
        if (g.epsg, g.transform) != (g0.epsg, g0.transform):
            raise ST.StacError(f"scene {it['id']} is on a different grid than the tile")
    log(f"{len(items)} scenes of tile {plan['tile']} in {ST.SCENE_START}..{ST.SCENE_END}")
    offset_property = rule.get("pilot", {}).get("offset_property")
    t_read = time.monotonic()
    days, obs, item_log, rmeter = read_block_series(rasterio_opener_factory(), items, rule["asset_keys"], plan["row0"],
                                                    plan["col0"], PL.BLOCK_PX, offset_property, a.workers, log=log)
    log(f"read done: {len(days)} scenes used, obs {obs.shape} {obs.nbytes / 1e9:.2f} GB, {(time.monotonic() - t_read) / 60:.1f} min")
    if len(days) == 0:
        raise ST.StacError("no scene with enough clear pixels")
    t_comp = time.monotonic()
    results = build_chips(days, obs, plan["chips"], P, plan["epsg"], a.chip_workers)
    log(f"composites done in {(time.monotonic() - t_comp) / 60:.1f} min; failures: {[r for r in results if not r['ok']]}")
    wall = (time.monotonic() - t0) / 60.0
    doc = {**plan, "status": "built", "n_scenes_searched": len(items), "n_scenes_used": int(len(days)),
           "days_used": [int(d) for d in days], "item_log": item_log, "chip_results": results,
           "chips_failed_rule": [r["name"] for r in results if not r["ok"]],
           "wall_minutes": round(wall, 2), "read_minutes": round((t_comp - t_read) / 60, 2),
           "composite_minutes": round((time.monotonic() - t_comp) / 60, 2),
           "bytes": {"stac_response_bytes": meter.stac_bytes, "raster_decoded_bytes": rmeter.raster_bytes,
                     "n_windows": rmeter.n_windows, "note": "raster bytes are decoded window bytes, a proxy for the transfer"},
           "tile_rule_sha256": MC.sha256_file(P.rule), "attribution": MC.credits(a.region), "run_id_rule": "block-<region>-<first 12 hex of sha256 of configs/frozen_v3.json>",
           "min_clear_item": ST.MIN_CLEAR_ITEM, "offset_property": offset_property}
    MC.write_json(P.block_json, doc)
    log(f"wall {wall:.1f} min; wrote {P.block_json}")
    return 0 if not doc["chips_failed_rule"] else 3


if __name__ == "__main__":
    sys.exit(main())
