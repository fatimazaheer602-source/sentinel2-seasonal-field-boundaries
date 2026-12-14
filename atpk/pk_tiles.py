"""Punjab tile rule and the pilot / full fetch (design Sections 9.6, 9.8, 9.2 pilot checks, 2.6 gate lines).

    write the rule (no network):  .venv/bin/python -I -B atpk/pk_tiles.py write-rule --boundaries <GeoJSON> [--root R]
    pilot (one tile, network):    .venv/bin/python -I -B atpk/pk_tiles.py pilot [--root R]
    full  (five more tiles):      .venv/bin/python -I -B atpk/pk_tiles.py full  [--root R]

Gates (read-only checks of ``docs/worklog.md``)
-----------------------------------------------
- every fetching mode needs the LAST worklog line starting ``PK tile_rule.json sha256=`` to equal the sha256 of
  ``configs/pk/tile_rule.json`` as it is now ("its sha256 goes into the worklog before any imagery is fetched");
- ``full`` also needs a ``GO PK-tiles (Fatimah, ...)`` line, and the rule's ``pilot`` block (written by the pilot
  from item metadata, then re-hashed into the worklog before the other five tiles).
The line format ``PK tile_rule.json sha256=<hex>`` is this module's choice (the design names no format).

Unscored: this module never reads a mask, a score or any result table.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from datetime import date  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

from atpk import common as C  # noqa: E402
from atpk import pk_composite as PC  # noqa: E402
from atpk import pk_stac as ST  # noqa: E402

RULE_LINE_PREFIX = "PK tile_rule.json sha256="
DISTRICTS = ("Faisalabad", "Sahiwal", "Okara")
SEED_BASE = 20261301
MAX_CANDIDATES = 30
PER_DISTRICT = 2
MAX_DRAWS = 200_000
CHIP_M = 2560.0
UTM = "EPSG:32643"
GREEN = {"window": ["2019-02-01", "2019-03-15"], "min_clear_fraction": 0.90, "ndvi_min": 0.40, "min_ndvi_share": 0.60}


class TileRuleHalt(C.AtRefusal):
    """The rule stops and reports; nothing is relaxed without Fatimah (design 9.6)."""


@dataclass(frozen=True)
class PkPaths:
    root: Path

    def _p(self, *a):
        return Path(self.root).joinpath(*a)

    rule = property(lambda s: s._p("configs", "pk", "tile_rule.json"))
    worklog = property(lambda s: s._p("docs", "worklog.md"))
    boundaries_dir = property(lambda s: s._p("data", "raw", "geoboundaries", "PAK_ADM2"))
    images = property(lambda s: s._p("data", "interim", "punjab", "images", "PK"))
    tiles_json = property(lambda s: s._p("results", "pk", "tiles.json"))
    pilot_json = property(lambda s: s._p("results", "pk", "pilot.json"))
    predictions = property(lambda s: s._p("results", "pk", "predictions"))

    def chip_path(self, name: str) -> Path:
        return self.images / f"{name}_S2_10m_256.nc"


# ----------------------------------------------------------------------------- the rule file and its gates
def default_rule(boundaries: dict) -> dict:
    """The pre-registered rule as a document. ``boundaries``: ``{"file": relative path, "sha256": hex, "licence": str}``."""
    return {
        "version": 1,
        "districts": list(DISTRICTS), "seed_base": SEED_BASE, "max_candidates": MAX_CANDIDATES,
        "per_district": PER_DISTRICT, "chip_pixels": PC.CHIP, "chip_metres": CHIP_M, "crs": UTM,
        "boundaries": boundaries,
        "green_screen": GREEN,
        "scene_window": [ST.SCENE_START.isoformat(), ST.SCENE_END.isoformat()],
        "clear_scl": list(ST.CLEAR_SCL), "min_clear_item": ST.MIN_CLEAR_ITEM,
        "source": "earth-search", "api": ST.EARTH_SEARCH, "collection": ST.COLLECTION,
        "asset_keys": dict(ST.ASSET_KEYS),
        "hampel": {"half_window_days": PC.HAMPEL_HALF_WINDOW, "k_red": PC.K_RED, "k_nir": PC.K_NIR},
        "savgol": {"window_bins": PC.SG_WINDOW, "order": PC.SG_ORDER, "bin_days": PC.BIN_DAYS},
    }


def sha256_file(path: Path) -> str:
    return C.sha256_path(Path(path))


def last_rule_hash(worklog: Path) -> str | None:
    lines = C.worklog_lines(Path(worklog), RULE_LINE_PREFIX)
    return lines[-1][len(RULE_LINE_PREFIX):].split()[0] if lines else None


def check_rule_hash(root: Path) -> None:
    P = PkPaths(root)
    if not P.rule.exists():
        raise C.AtRefusal(f"{P.rule} is missing; run write-rule first")
    want = last_rule_hash(P.worklog)
    if want is None:
        raise C.AtRefusal(f"docs/worklog.md has no '{RULE_LINE_PREFIX}<hex>' line: its sha256 goes into the worklog "
                          "before any imagery is fetched")
    if want != sha256_file(P.rule):
        raise C.AtRefusal("configs/pk/tile_rule.json differs from the last worklog 'PK tile_rule.json sha256=' line")


def check_go(root: Path) -> None:
    """Full mode: GO line present and the pilot block recorded in the (re-hashed) rule."""
    P = PkPaths(root)
    go = [ln for ln in C.worklog_lines(P.worklog, C.GO_PK_PREFIX) if "pilot " in ln and "transferred" in ln]
    if not go:
        raise C.AtRefusal(f"docs/worklog.md has no '{C.GO_PK_PREFIX}...' line with the pilot figures: the full run needs "
                          "Fatimah's GO PK-tiles")
    rule = json.loads(P.rule.read_text())
    if "pilot" not in rule:
        raise C.AtRefusal("tile_rule.json has no 'pilot' block (the pilot checks of design 9.2 have not run)")


def load_rule(root: Path) -> dict:
    return json.loads(PkPaths(root).rule.read_text())


def write_json_atomic(path: Path, doc) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


# ----------------------------------------------------------------------------- districts and candidates
def load_district_polygons(geojson_path: Path, names=DISTRICTS) -> dict:
    """{name: shapely geometry (EPSG:4326)} read with ``json`` and ``shapely`` from a geoBoundaries ADM2 GeoJSON. Each
    name must match exactly one feature's ``shapeName`` exactly; otherwise halt (no fuzzy matching)."""
    from shapely.geometry import shape

    doc = json.loads(Path(geojson_path).read_text(encoding="utf-8"))
    feats = doc.get("features", [])
    out = {}
    for n in names:
        hits = [f for f in feats if f.get("properties", {}).get("shapeName") == n]
        if len(hits) != 1:
            raise TileRuleHalt(f"district {n!r}: {len(hits)} features with that exact shapeName; the rule halts and asks")
        out[n] = shape(hits[0]["geometry"])
    return out


def candidate_points(d: int, polygon, *, seed_base: int = SEED_BASE, max_candidates: int = MAX_CANDIDATES):
    """Design 9.6: uniform points by rejection sampling from the bounding box, ``default_rng(seed_base + d)``, one
    ``rng.uniform(size=2)`` per draw (lon from u[0], lat from u[1]); a draw outside the polygon is discarded and not
    counted; at most ``max_candidates`` are yielded, in draw order, as ``(lon, lat)``."""
    from shapely.geometry import Point

    lon0, lat0, lon1, lat1 = polygon.bounds
    rng = np.random.default_rng(seed_base + d)
    n = 0
    for _ in range(MAX_DRAWS):
        u = rng.uniform(size=2)
        lon = lon0 + u[0] * (lon1 - lon0)
        lat = lat0 + u[1] * (lat1 - lat0)
        if polygon.contains(Point(lon, lat)):
            n += 1
            yield float(lon), float(lat)
            if n >= max_candidates:
                return
    raise TileRuleHalt("rejection sampling exceeded its draw cap; the polygon is degenerate")


def to_utm(lon, lat):
    from pyproj import Transformer

    return Transformer.from_crs("EPSG:4326", UTM, always_xy=True).transform(lon, lat)


def chip_for_point(lon: float, lat: float, tiles: dict):
    """Design 9.6: the 256 x 256 lattice cell (anchored at the tile's upper-left corner) containing the point, in the
    zone-43 tile whose cell lies wholly inside the tile and whose edge is farthest from the point; ties go to the
    smallest tile id. ``tiles``: ``{tile id: pk_stac.TileGeom}``. Returns ``None`` or a dict with ``tile``, ``x0``,
    ``y0`` (upper-left corner of the chip, metres), ``row0``, ``col0`` (pixel offsets in the tile), ``edge_m``."""
    X, Y = to_utm(lon, lat)
    best = None
    for tid in sorted(tiles):
        g = tiles[tid]
        if g.epsg != 32643:
            continue
        a, _, c, _, e, f = g.transform
        col, row = (X - c) / a, (Y - f) / e
        if not (0 <= col < g.width and 0 <= row < g.height):
            continue
        j, i = int(col // PC.CHIP), int(row // PC.CHIP)
        if (j + 1) * PC.CHIP > g.width or (i + 1) * PC.CHIP > g.height:
            continue
        edge = min(X - c, c + g.width * a - X, Y - (f + g.height * e), f - Y)
        if best is None or edge > best["edge_m"]:  # strict: the first (smallest id) wins ties
            best = {"tile": tid, "x0": c + j * CHIP_M, "y0": f - i * CHIP_M, "row0": i * PC.CHIP, "col0": j * PC.CHIP,
                    "edge_m": float(edge)}
    return best


def chip_box(x0: float, y0: float):
    from shapely.geometry import box

    return box(x0, y0 - CHIP_M, x0 + CHIP_M, y0)


def district_polygon_utm(polygon):
    from pyproj import Transformer
    from shapely.ops import transform

    t = Transformer.from_crs("EPSG:4326", UTM, always_xy=True)
    return transform(t.transform, polygon)


def boxes_overlap(a, b) -> bool:
    return a.intersection(b).area > 0.0


def green_screen_pass(clear_fraction: float, ndvi_clear: np.ndarray, spec: dict = GREEN) -> bool:
    """Design 9.6 condition 3: clear fraction >= 0.90 and at least 60% of the clear pixels have NDVI >= 0.40."""
    if clear_fraction < spec["min_clear_fraction"]:
        return False
    v = np.asarray(ndvi_clear, dtype=np.float64)
    if v.size == 0:
        return False
    return float((v >= spec["ndvi_min"]).mean()) >= spec["min_ndvi_share"]


# ----------------------------------------------------------------------------- the rule loop
def select_tiles(districts: dict, tiles_for_point, screen, build, *, rule: dict, prior_log=None, only_districts=None,
                 per_district: int | None = None, on_log=None) -> dict:
    """Run the fixed rule. Injected callables (so tests use fakes):

    ``tiles_for_point(lon, lat)`` -> ``{tile id: TileGeom}`` (zone-43 candidates around the point).
    ``screen(chip)`` -> ``{"clear_fraction": float, "ndvi_clear": array}`` for the best 2019-02-01..03-15 item.
    ``build(chip, name)`` -> ``(ok: bool, reason: str)``: composite, write the file, check ``io.load_chip`` + chip rule.

    ``prior_log``: earlier candidate rows, replayed WITHOUT calling ``screen`` or ``build`` (a resumed run).
    Returns ``{"candidates": [...], "accepted": {district: [names]}}``. Raises ``TileRuleHalt`` if a district yields fewer
    than ``per_district`` accepted chips in its candidates."""
    per = per_district or rule["per_district"]
    names = list(rule["districts"])
    prior = {(r["district"], r["k"]): r for r in (prior_log or [])}
    log, accepted, boxes = [], {n: [] for n in names}, []
    for d, dname in enumerate(names):
        if only_districts is not None and dname not in only_districts:
            continue
        poly_utm = district_polygon_utm(districts[dname])
        for k, (lon, lat) in enumerate(candidate_points(d, districts[dname], seed_base=rule["seed_base"],
                                                         max_candidates=rule["max_candidates"])):
            if len(accepted[dname]) >= per:
                break
            row = prior.get((dname, k))
            if row is None:
                row = _decide(d, dname, k, lon, lat, poly_utm, boxes, tiles_for_point, screen, build,
                              f"PK_{d + 1}{len(accepted[dname]) + 1}", rule)
            elif row["outcome"] == "accepted" and row["name"] != f"PK_{d + 1}{len(accepted[dname]) + 1}":
                raise TileRuleHalt(f"replayed log disagrees on the name of {dname} candidate {k}")
            log.append(row)
            if row["outcome"] == "accepted":
                accepted[dname].append(row["name"])
                boxes.append(chip_box(row["x0"], row["y0"]))
            if on_log:
                on_log(log)
        if len(accepted[dname]) < per:
            raise TileRuleHalt(f"{dname}: {len(accepted[dname])} accepted of {per} in {rule['max_candidates']} candidates; "
                               "the rule stops and reports, nothing is relaxed without Fatimah")
    return {"candidates": log, "accepted": accepted}


def _decide(d, dname, k, lon, lat, poly_utm, boxes, tiles_for_point, screen, build, name, rule) -> dict:
    row = {"district": dname, "k": k, "lon": lon, "lat": lat, "outcome": "rejected"}
    chip = chip_for_point(lon, lat, tiles_for_point(lon, lat))
    if chip is None:
        row["reason"] = "no zone-43 tile holds a whole lattice cell at this point"
        return row
    row.update({"tile": chip["tile"], "x0": chip["x0"], "y0": chip["y0"], "row0": chip["row0"], "col0": chip["col0"]})
    cb = chip_box(chip["x0"], chip["y0"])
    if not poly_utm.contains(cb):
        row["reason"] = "1: chip square not wholly inside the district polygon"
        return row
    if any(boxes_overlap(cb, b) for b in boxes):
        row["reason"] = "2: overlaps an accepted chip"
        return row
    s = screen(chip)
    row["green_clear_fraction"] = float(s["clear_fraction"])
    nd = np.asarray(s["ndvi_clear"], dtype=np.float64)
    row["green_ndvi_share"] = float((nd >= rule["green_screen"]["ndvi_min"]).mean()) if nd.size else 0.0
    if not green_screen_pass(s["clear_fraction"], nd, rule["green_screen"]):
        row["reason"] = "3: green screen"
        return row
    ok, why = build(chip, name)
    if not ok:
        row["reason"] = f"4: {why}"
        return row
    row.update({"outcome": "accepted", "name": name})
    return row


# ----------------------------------------------------------------------------- real callables (network)
class Fetcher:
    """Binds a session, a rule and a meter into the three callables of ``select_tiles``."""

    def __init__(self, root: Path, rule: dict, session, open_fn, meter: ST.Meter, *, token: str = ""):
        self.P, self.rule, self.session, self.open_fn, self.meter = PkPaths(root), rule, session, open_fn, meter
        self.keys = rule["asset_keys"]
        self.offset_property = rule.get("pilot", {}).get("offset_property")
        self._tile_items: dict = {}
        self.item_log: dict = {}

    def _search(self, lon, lat, start, end):
        return ST.search_items(self.session, collection=self.rule["collection"], intersects=ST.point_geometry(lon, lat),
                               start=start, end=end, api=self.rule["api"], meter=self.meter)

    def tiles_for_point(self, lon, lat) -> dict:
        items = self._search(lon, lat, date(2019, 2, 1), date(2019, 3, 15))
        geoms = {}
        for it in items:
            g = ST.tile_geometry(it, self.keys["B4"])
            geoms[g.tile] = g
        return geoms

    def screen(self, chip) -> dict:
        """The item dated 2019-02-01..03-15 with the largest clear fraction in the chip window (one scene, image-only)."""
        tid = chip["tile"]
        cx, cy = chip["x0"] + CHIP_M / 2, chip["y0"] - CHIP_M / 2
        from pyproj import Transformer
        lon, lat = Transformer.from_crs(UTM, "EPSG:4326", always_xy=True).transform(cx, cy)
        items = [it for it in self._search(lon, lat, date(2019, 2, 1), date(2019, 3, 15)) if ST.tile_id(it) == tid]
        best, best_item = None, None
        for it in items:
            scl = ST.read_scl(self.open_fn, it, self.keys, chip["row0"], chip["col0"], self.meter)
            frac = float(ST.clear_mask(scl).mean())
            if best is None or frac > best[0]:
                best, best_item = (frac, scl), it
        if best is None:
            return {"clear_fraction": 0.0, "ndvi_clear": np.array([])}
        frac, scl = best
        clear = ST.clear_mask(scl)
        red = ST.read_window(self.open_fn, best_item["assets"][self.keys["B4"]]["href"], chip["row0"], chip["col0"],
                             PC.CHIP, self.meter).astype(np.float64)
        nir = ST.read_window(self.open_fn, best_item["assets"][self.keys["B8"]]["href"], chip["row0"], chip["col0"],
                             PC.CHIP, self.meter).astype(np.float64)
        if ST.needs_offset_removal(best_item.get("properties", {}), self.offset_property):
            red, nir = red - ST.BOA_OFFSET, nir - ST.BOA_OFFSET
        ok = clear & (red > 0) & (nir > 0) & (nir + red > 0)
        return {"clear_fraction": frac, "ndvi_clear": ((nir - red) / (nir + red))[ok], "item": best_item.get("id")}

    def build(self, chip, name):
        tid = chip["tile"]
        cx, cy = chip["x0"] + CHIP_M / 2, chip["y0"] - CHIP_M / 2
        from pyproj import Transformer
        lon, lat = Transformer.from_crs(UTM, "EPSG:4326", always_xy=True).transform(cx, cy)
        start, end = date.fromisoformat(self.rule["scene_window"][0]), date.fromisoformat(self.rule["scene_window"][1])
        items = [it for it in self._search(lon, lat, start, end) if ST.tile_id(it) == tid]
        if not items:
            return False, "no scenes for the tile"
        log: list = []
        days, obs = ST.read_chip_series(self.open_fn, items, self.keys, chip["row0"], chip["col0"],
                                        self.offset_property, self.meter, log)
        self.item_log[name] = log
        if len(days) == 0:
            return False, "no scene with enough clear pixels"
        comp = PC.build_composite(days, obs)
        x, y = PC.chip_xy(chip["x0"], chip["y0"])
        path = self.P.chip_path(name)
        PC.write_chip_nc(path, comp, x, y, utm_wkt())
        ok, why = PC.verify_chip_file(path)
        if not ok:
            path.unlink()
            return False, why
        return True, "ok"


def utm_wkt() -> str:
    from pyproj import CRS

    return CRS.from_epsg(32643).to_wkt()


# ----------------------------------------------------------------------------- pilot checks (design 9.2)
def pilot_checks(session, rule: dict, lon: float, lat: float, meter: ST.Meter) -> dict:
    """From item metadata only: the asset keys, which collection holds 2019 items, the offset property, and the
    baseline / offset property of every item. The first collection of ``COLLECTION_CANDIDATES`` that holds items is
    fixed (counts of all are recorded)."""
    counts, found = {}, {}
    for coll in ST.COLLECTION_CANDIDATES:
        items = ST.search_items(session, collection=coll, intersects=ST.point_geometry(lon, lat),
                                start=ST.SCENE_START, end=ST.SCENE_END, api=rule["api"], meter=meter)
        counts[coll] = len(items)
        found[coll] = items
    chosen = next((c for c in ST.COLLECTION_CANDIDATES if counts[c] > 0), None)
    if chosen is None:
        raise TileRuleHalt("no 2019 items in any candidate collection; the fallback source needs Fatimah")
    items = found[chosen]
    return {
        "collection": chosen, "collection_item_counts": counts,
        "asset_check": ST.check_asset_keys(items, rule["asset_keys"]),
        "offset_property": ST.detect_offset_property(items),
        "items": [{"id": it["id"], "baseline": ST.item_baseline(it),
                   "tile": ST.tile_id(it)} for it in items],
    }


# ----------------------------------------------------------------------------- modes
def write_rule(root: Path, boundaries_file: Path) -> Path:
    """Write ``configs/pk/tile_rule.json`` (no network); refuses to overwrite. Prints nothing; returns the path."""
    P = PkPaths(root)
    bf = Path(boundaries_file)
    if P.rule.exists():
        raise C.AtRefusal(f"{P.rule} exists and is never overwritten")
    rel = os.path.relpath(bf, root)
    load_district_polygons(bf)  # the three names must be found exactly before anything is pinned
    doc = default_rule({"file": rel, "sha256": sha256_file(bf),
                        "licence": "geoBoundaries gbOpen (check the licence field of the download)"})
    write_json_atomic(P.rule, doc)
    return P.rule


def _districts(root: Path, rule: dict) -> dict:
    bf = Path(root) / rule["boundaries"]["file"]
    if sha256_file(bf) != rule["boundaries"]["sha256"]:
        raise C.AtRefusal("the boundary file differs from the sha256 pinned in tile_rule.json")
    return load_district_polygons(bf, rule["districts"])


def _prior_log(P: PkPaths) -> list:
    if P.tiles_json.exists():
        return json.loads(P.tiles_json.read_text())["candidates"]
    return []


def run_pilot(root: Path, session, open_fn, *, now=None) -> dict:
    """One tile: the first accepted in Faisalabad. Pilot checks first (written into the rule, which then changes hash).
    Returns ``{"bytes", "minutes", "tile", ...}``; prints the worklog line to write."""
    P = PkPaths(root)
    check_rule_hash(root)
    rule = load_rule(root)
    if "pilot" in rule:
        raise C.AtRefusal("the pilot already ran (tile_rule.json has a 'pilot' block); it is never repeated")
    if P.tiles_json.exists():
        raise C.AtRefusal(f"{P.tiles_json} exists; the pilot starts from nothing")
    districts = _districts(root, rule)
    meter = ST.Meter()
    first = next(candidate_points(0, districts[rule["districts"][0]], seed_base=rule["seed_base"], max_candidates=1))
    chk = pilot_checks(session, rule, first[0], first[1], meter)
    rule = {**rule, "collection": chk["collection"], "pilot": {k: chk[k] for k in
                                                                ("collection", "collection_item_counts", "asset_check",
                                                                 "offset_property")}}
    if chk["asset_check"]["missing"]:
        raise TileRuleHalt(f"asset keys missing from items: {chk['asset_check']['missing']}; the rule halts and asks")
    write_json_atomic(P.rule, rule)
    f = Fetcher(root, rule, session, open_fn, meter)
    res = select_tiles(districts, f.tiles_for_point, f.screen, f.build, rule=rule, only_districts={rule["districts"][0]},
                       per_district=1, on_log=lambda lg: write_json_atomic(P.tiles_json, {"candidates": lg}))
    write_json_atomic(P.tiles_json, {"candidates": res["candidates"], "item_logs": f.item_log})
    out = {"bytes": meter.total_bytes, "stac_bytes": meter.stac_bytes, "decoded_window_bytes": meter.raster_bytes,
           "minutes": round(meter.minutes(), 2), "n_search": meter.n_search, "n_windows": meter.n_windows,
           "tiles": res["accepted"], "tile_rule_sha256_after": sha256_file(P.rule),
           "bytes_note": "decoded window bytes plus STAC response bytes; compressed COG blocks are not observable"}
    write_json_atomic(P.pilot_json, out)
    return out


def run_full(root: Path, session, open_fn) -> dict:
    P = PkPaths(root)
    check_rule_hash(root)
    check_go(root)
    rule = load_rule(root)
    if not P.tiles_json.exists():
        raise C.AtRefusal("results/pk/tiles.json is missing: the pilot has not run")
    districts = _districts(root, rule)
    meter = ST.Meter()
    f = Fetcher(root, rule, session, open_fn, meter)
    prior = _prior_log(P)
    res = select_tiles(districts, f.tiles_for_point, f.screen, f.build, rule=rule, prior_log=prior,
                       on_log=lambda lg: write_json_atomic(P.tiles_json, {"candidates": lg}))
    old = json.loads(P.tiles_json.read_text()).get("item_logs", {})
    write_json_atomic(P.tiles_json, {"candidates": res["candidates"], "item_logs": {**old, **f.item_log}})
    return {"bytes": meter.total_bytes, "minutes": round(meter.minutes(), 2), "tiles": res["accepted"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("write-rule", "pilot", "full"))
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--boundaries", default=None, help="write-rule: the geoBoundaries ADM2 GeoJSON under data/raw/")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        from atpk import at_protocol as AP
        AP.entry_guard(root)
        C.install_standard_hook(root)
        if a.mode == "write-rule":
            if not a.boundaries:
                raise C.AtRefusal("write-rule needs --boundaries")
            p = write_rule(root, Path(a.boundaries))
            print(f"wrote {p}; sha256 {sha256_file(p)}")
            print(f"worklog line to write: {RULE_LINE_PREFIX}{sha256_file(p)}")
            return 0
        import requests

        session = requests.Session()
        open_fn = ST.default_open_fn()
        try:
            if a.mode == "pilot":
                r = run_pilot(root, session, open_fn)
                print(json.dumps(r, indent=1))
                print(f"worklog line to write after Fatimah's go: {C.GO_PK_PREFIX}YYYY-MM-DD): \"<words>\"; pilot "
                      f"{r['bytes']} transferred, {r['minutes']} min")
                print(f"re-hash line to write first: {RULE_LINE_PREFIX}{r['tile_rule_sha256_after']}")
            else:
                print(json.dumps(run_full(root, session, open_fn), indent=1))
        finally:
            open_fn.close()
        return 0
    except (C.protocol.ProtocolError, ST.StacError, ValueError, KeyError, OSError) as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
