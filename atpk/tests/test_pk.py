"""Punjab (design Section 9): PK-T1 composite chain, PK-T2 chip file, PK-T3 tile rule, pilot/full gates with a fake
session. No network, no real root: everything lives under tmp_path."""

import dataclasses
import json
import re
from pathlib import Path

import numpy as np
import pytest

from atpk import common as C
from atpk import pk_composite as PC
from atpk import pk_predict as PP
from atpk import pk_stac as ST
from atpk import pk_tiles as T
from atpk.tests.conftest import ROOT, no_verify, write_chip

from fieldseg import features as F, io


# ============================================================================ PK-T1: the composite chain
def _linear_obs(days, h=3, w=3):
    """B4 = 1000 + 2 d, B8 = 3 B4 (NDVI = 0.5 exactly), B2 = 200 + d, B3 = 500 + d / 2, uniform in space."""
    d = np.asarray(days, dtype=np.float64)
    b4 = 1000 + 2 * d
    cols = [200 + d, 500 + d / 2, b4, 3 * b4]
    obs = np.stack([np.broadcast_to(c[:, None, None], (len(d), h, w)) for c in cols], axis=1)
    return np.asarray(days), obs.astype(np.float32)


# hand-computed: the median of the 5-day bin centres (5 i + 2) whose centre lies in each month, on a linear series
# March 62..87 (6 bins) -> 74.5; April 92..117 -> 104.5; May 122..147 -> 134.5; June 152..177 -> 164.5;
# July 182..207 -> 194.5; August 212..242 (7 bins) -> 227.
MEDIAN_CENTRES = (74.5, 104.5, 134.5, 164.5, 194.5, 227.0)


def test_pkt1_five_scene_stack_matches_hand_values():
    days, obs = _linear_obs([0, 75, 150, 225, 303])
    comp = PC.build_composite(days, obs)
    for m, c in enumerate(MEDIAN_CENTRES):
        assert np.allclose(comp["B4"][m], 1000 + 2 * c, atol=0.05), (m, comp["B4"][m, 0, 0])
        assert np.allclose(comp["B8"][m], 3 * (1000 + 2 * c), atol=0.1)
        assert np.allclose(comp["B2"][m], 200 + c, atol=0.05)
        assert np.allclose(comp["B3"][m], 500 + c / 2, atol=0.05)
        assert np.allclose(comp["NDVI"][m], 0.5, atol=1e-4)
    assert comp["B4"].shape == (6, 3, 3) and comp["B4"].dtype == np.float32
    assert (comp["n_kept"] == 5).all()


def test_pkt1_hampel_removes_spike_from_all_bands_and_interpolation_recovers_ramp():
    days = np.array([150, 160, 170, 180, 190])
    b4 = 1000.0 + 10 * (days - 150)                     # 1000 1100 1200 1300 1400
    obs = np.empty((5, 4, 2, 2), np.float32)
    obs[:, 0] = 700.0
    obs[:, 1] = 800.0
    obs[:, 2] = b4[:, None, None]
    obs[:, 3] = 3000.0
    obs[2, 3] = 9000.0                                  # NIR spike on day 170 only
    keep = PC.hampel_keep(days, obs)
    assert keep[:, 0, 0].tolist() == [True, True, False, True, True]   # removed in every band (B2 untouched itself)
    daily = PC.daily_series(days, np.where(keep, obs[:, 2], np.nan))
    assert daily.shape == (PC.N_DAYS, 2, 2)
    # hand values: before the first kept obs the nearest value; between 160 and 180 linear: day 170 -> 1200
    assert daily[0, 0, 0] == 1000 and daily[150, 0, 0] == 1000
    assert daily[170, 0, 0] == pytest.approx(1200.0) and daily[165, 0, 0] == pytest.approx(1150.0)
    assert daily[200, 0, 0] == 1400 and daily[303, 0, 0] == 1400
    nir = PC.daily_series(days, np.where(keep, obs[:, 3], np.nan))
    assert np.allclose(nir[:, 0, 0], 3000.0)


def _series(values, band):
    days = np.array([150, 160, 170, 180, 190])
    obs = np.empty((5, 4, 1, 1), np.float32)
    obs[:] = 1000.0
    obs[:, band, 0, 0] = values
    return days, obs


def test_pkt1_hampel_thresholds_3_sigma_red_2_sigma_nir():
    # window of day 170 holds [96, 98, 116, 102, 104]: median 102, deviations 6 4 14 0 2, MAD 4, sigma 5.93:
    # 14 > 2 sigma (11.86) but <= 3 sigma (17.8)
    vals = [96, 98, 116, 102, 104]
    days, obs = _series(vals, 3)                         # B8 (NIR)
    assert PC.hampel_keep(days, obs)[:, 0, 0].tolist() == [True, True, False, True, True]
    days, obs = _series(vals, 2)                         # B4 (red)
    assert PC.hampel_keep(days, obs)[:, 0, 0].all()


def test_pkt1_pixel_without_observation_is_zero_everywhere():
    days, obs = _linear_obs([0, 75, 150, 225, 303], 2, 2)
    obs[:, :, 1, 1] = np.nan
    comp = PC.build_composite(days, obs)
    for v in PC.VARIABLES:
        assert (comp[v][:, 1, 1] == 0.0).all() and (comp[v][:, 0, 0] != 0.0).all()
    assert comp["n_kept"][1, 1] == 0


def test_pkt1_missing_in_one_band_drops_the_observation():
    days, obs = _linear_obs([0, 75, 150, 225, 303], 1, 1)
    obs[2, 0, 0, 0] = np.nan                              # B2 missing on the day-150 scene
    comp = PC.build_composite(days, obs)
    assert comp["n_kept"][0, 0] == 4
    assert np.allclose(comp["B4"][0], 1000 + 2 * 74.5, atol=0.05)   # linear interpolation across the gap is exact


def test_month_bins_are_the_documented_ones():
    c = PC.bin_centres()
    for m, (n, first, last) in enumerate([(6, 62, 87), (6, 92, 117), (6, 122, 147), (6, 152, 177), (6, 182, 207),
                                          (7, 212, 242)]):
        sel = c[(c >= PC.MONTH_STARTS[m]) & (c < PC.MONTH_STARTS[m + 1])]
        assert (len(sel), sel[0], sel[-1]) == (n, first, last)


# ---------------------------------------------------------------------------- offset rule, SCL, windows
def test_offset_rule():
    p = lambda b, **k: {"s2:processing_baseline": b, **k}
    assert not ST.needs_offset_removal(p("02.12"), None)
    assert ST.needs_offset_removal(p("04.00"), None) and ST.needs_offset_removal(p("05.10"), None)
    assert not ST.needs_offset_removal(p("05.00", **{"earthsearch:boa_offset_applied": True}), "earthsearch:boa_offset_applied")
    assert ST.needs_offset_removal(p("05.00", **{"earthsearch:boa_offset_applied": False}), "earthsearch:boa_offset_applied")
    assert not ST.needs_offset_removal({}, None)


class FakeSrc:
    def __init__(self, fn, href, log):
        self.fn, self.href, self.log = fn, href, log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, band, window=None):
        self.log.append((self.href, window.row_off, window.col_off, window.height))
        return self.fn(self.href, window)


def fake_open(fn, log):
    return lambda href: FakeSrc(fn, href, log)


def test_read_bands_scl_expansion_offset_and_zero_missing():
    log = []

    def fn(href, win):
        if href.endswith("scl"):
            a = np.full((win.height, win.width), 4, np.uint8)
            a[0, 0] = 9                                   # one 20 m cloud pixel -> a 2 x 2 block of 10 m
            return a
        a = np.full((win.height, win.width), 1500, np.uint16)
        if href.endswith("red"):
            a[:, :] = 1200
            a[:, :10] = 1000                              # 1000 - 1000 = 0 after the offset: missing for the whole pixel
        return a

    item = {"id": "i", "properties": {"s2:processing_baseline": "04.00", "datetime": "2019-03-05T05:00:00Z"},
            "assets": {k: {"href": f"fake://i/{k}"} for k in ST.ASSET_KEYS.values()}}
    scl = ST.read_scl(fake_open(fn, log), item, ST.ASSET_KEYS, 512, 256)
    assert scl.shape == (256, 256) and (scl[:2, :2] == 9).all() and scl[2, 2] == 4
    assert log[0][1:] == (256, 128, 128)                  # the 20 m window: half the offsets, 128 px
    clear = ST.clear_mask(scl)
    out = ST.read_bands(fake_open(fn, []), item, ST.ASSET_KEYS, 0, 0, clear, None)
    assert out.shape == (4, 256, 256) and np.isnan(out[:, :2, :2]).all()
    assert np.isnan(out[:, 100, 5]).all()
    assert out[0, 100, 100] == 500.0 and out[2, 100, 100] == 200.0
    assert ST.item_day(item) == 63                        # 2019-03-05 is day 63 from 1 January


def test_item_with_under_one_percent_clear_is_skipped_after_scl():
    log = []

    def fn(href, win):
        if href.endswith("/scl"):
            return np.full((win.height, win.width), 9, np.uint8)
        return np.full((win.height, win.width), 1000, np.uint16)

    item = {"id": "c", "properties": {"datetime": "2019-04-01T05:00:00Z"},
            "assets": {k: {"href": f"fake://c/{k}"} for k in ST.ASSET_KEYS.values()}}
    days, obs = ST.read_chip_series(fake_open(fn, log), [item], ST.ASSET_KEYS, 0, 0, None)
    assert len(days) == 0 and len(log) == 1 and log[0][0].endswith("/scl")


# ============================================================================ PK-T2: the chip file
def _composite_256(missing_pixel=False):
    rng = np.random.default_rng(3)
    days = np.array([5, 60, 110, 170, 230, 290])
    base = rng.uniform(800, 1500, size=(1, 4, 256, 256)).astype(np.float32)
    ramp = (1 + 0.05 * np.arange(6))[:, None, None, None].astype(np.float32)
    obs = base * ramp
    obs[:, 3] += 2000
    if missing_pixel:
        obs[:, :, 7, 7] = np.nan
    return PC.build_composite(days, obs)


def test_pkt2_written_chip_passes_load_chip_including_c4(tmp_path):
    comp = _composite_256()
    x, y = PC.chip_xy(400_000.0, 3_450_000.0)
    p = PC.write_chip_nc(tmp_path / "images" / "PK" / "PK_11_S2_10m_256.nc", comp, x, y, T.utm_wkt())
    chip = io.load_chip(p)                                # raises on any guard failure, C4 included
    assert chip.file_id == "PK_11" and chip.refl.shape == (6, 4, 256, 256)
    assert chip.x[0] == 400_005.0 and chip.y[0] == 3_449_995.0 and chip.x[1] - chip.x[0] == 10.0
    assert "32643" in chip.crs_wkt and "UTM" in chip.crs_wkt
    assert F.unusable_pixel_count(chip) == 0
    assert (chip.refl > 0).all() and chip.refl.dtype == np.float32
    assert PC.verify_chip_file(p) == (True, "ok")
    # a recomputed NDVI of the composited bands agrees with the composited NDVI (that is what C4 compares)
    assert np.nanmedian(np.abs(io.ndvi(chip) - chip.ndvi_shipped)) < 0.05


def test_pkt2_chip_with_empty_pixel_fails_the_chip_rule(tmp_path):
    comp = _composite_256(missing_pixel=True)
    x, y = PC.chip_xy(400_000.0, 3_450_000.0)
    p = PC.write_chip_nc(tmp_path / "PK_12_S2_10m_256.nc", comp, x, y, T.utm_wkt())
    ok, why = PC.verify_chip_file(p)
    assert not ok and "chip rule" in why


# ============================================================================ PK-T3: the tile rule
BOXES = {  # lon/lat boxes inside one fake tile (UTM 43N, x 300000..409800)
    "Faisalabad": (73.0, 31.0, 73.2, 31.2), "Sahiwal": (73.3, 31.0, 73.5, 31.2), "Okara": (73.6, 31.0, 73.8, 31.2)}
TILE = ST.TileGeom("43REN", 32643, (10.0, 0.0, 300000.0, 0.0, -10.0, 3_500_040.0), 10980, 10980)


def _geojson(names=tuple(BOXES), extra=()):
    feats = []
    for n in list(names) + list(extra):
        x0, y0, x1, y1 = BOXES.get(n, (60.0, 20.0, 61.0, 21.0))
        feats.append({"type": "Feature", "properties": {"shapeName": n},
                      "geometry": {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}})
    return {"type": "FeatureCollection", "features": feats}


def _polys(tmp_path):
    p = tmp_path / "adm2.geojson"
    p.write_text(json.dumps(_geojson()))
    return T.load_district_polygons(p)


def test_pkt3_candidates_are_deterministic_and_follow_the_seed(tmp_path):
    polys = _polys(tmp_path)
    a = list(T.candidate_points(0, polys["Faisalabad"]))
    b = list(T.candidate_points(0, polys["Faisalabad"]))
    assert a == b and len(a) == 30
    u = np.random.default_rng(20261301).uniform(size=2)   # the very first draw, by hand
    assert a[0] == (73.0 + u[0] * 0.2, 31.0 + u[1] * 0.2)
    assert list(T.candidate_points(1, polys["Sahiwal"])) != a
    assert a[:5] == list(T.candidate_points(0, polys["Faisalabad"], max_candidates=5))


def test_pkt3_rejection_sampling_discards_outside_draws_without_counting(tmp_path):
    from shapely.geometry import Polygon

    tri = Polygon([(0, 0), (1, 0), (0, 1)])               # half of its bounding box
    rng = np.random.default_rng(20261301)
    inside = []
    while len(inside) < 3:
        u = rng.uniform(size=2)
        if u[0] + u[1] < 1:
            inside.append((float(u[0]), float(u[1])))
    got = list(T.candidate_points(0, tri, max_candidates=3))
    assert got == [(pytest.approx(a), pytest.approx(b)) for a, b in inside]


def test_pkt3_exact_district_names_or_halt(tmp_path):
    p = tmp_path / "bad.geojson"
    p.write_text(json.dumps(_geojson(names=("Faisalabad", "Sahiwal"), extra=("Okara Cantt",))))
    with pytest.raises(T.TileRuleHalt):
        T.load_district_polygons(p)
    p.write_text(json.dumps(_geojson(extra=("Okara",))))   # duplicate exact name: also a halt
    with pytest.raises(T.TileRuleHalt):
        T.load_district_polygons(p)


def test_chip_for_point_lattice_edge_and_ties():
    X, Y = TILE.transform[2] + 5 * 2560 + 100.0, TILE.transform[5] - 7 * 2560 - 100.0
    from pyproj import Transformer

    lon, lat = Transformer.from_crs("EPSG:32643", "EPSG:4326", always_xy=True).transform(X, Y)
    ch = T.chip_for_point(lon, lat, {"43REN": TILE})
    assert (ch["tile"], ch["x0"], ch["y0"], ch["row0"], ch["col0"]) == (
        "43REN", 300000.0 + 5 * 2560, 3_500_040.0 - 7 * 2560, 7 * 256, 5 * 256)
    # a point in the last, partial column (width 10980 = 42 cells + 228 px) has no whole cell
    X2 = TILE.transform[2] + 42 * 2560 + 100.0
    lon, lat = Transformer.from_crs("EPSG:32643", "EPSG:4326", always_xy=True).transform(X2, Y)
    assert T.chip_for_point(lon, lat, {"43REN": TILE}) is None
    # two tiles contain the point: the one with the larger distance to its edge wins; an exact tie goes to the smaller id
    near_edge = ST.TileGeom("43RFN", 32643, (10.0, 0.0, TILE.transform[2] + 5 * 2560 - 3000.0, 0.0, -10.0, 3_500_040.0),
                            10980, 10980)
    lon, lat = Transformer.from_crs("EPSG:32643", "EPSG:4326", always_xy=True).transform(X, Y)
    assert T.chip_for_point(lon, lat, {"43REN": TILE, "43RFN": near_edge})["tile"] == "43REN"
    twin = dataclasses.replace(TILE, tile="43AAA")
    assert T.chip_for_point(lon, lat, {"43REN": TILE, "43AAA": twin})["tile"] == "43AAA"
    wrong = dataclasses.replace(TILE, tile="44XXX", epsg=32644)
    assert T.chip_for_point(lon, lat, {"44XXX": wrong}) is None


def test_green_screen_rule():
    ok = np.array([0.5] * 6 + [0.1] * 4)
    assert T.green_screen_pass(0.95, ok) and not T.green_screen_pass(0.89, ok)
    assert not T.green_screen_pass(0.95, np.array([0.5] * 5 + [0.1] * 5))       # 50% < 60%
    assert not T.green_screen_pass(0.95, np.array([]))


def _rule(max_candidates=30):
    r = T.default_rule({"file": "x", "sha256": "0" * 64, "licence": "x"})
    r["max_candidates"] = max_candidates
    return r


def test_select_tiles_is_deterministic_names_and_replays(tmp_path):
    polys = _polys(tmp_path)
    calls = []
    screen = lambda chip: (calls.append(("s", chip["x0"], chip["y0"])) or
                           {"clear_fraction": 0.95, "ndvi_clear": np.full(10, 0.6)})
    build = lambda chip, name: (calls.append(("b", name)) or (True, "ok"))
    run = lambda **k: T.select_tiles(polys, lambda lon, lat: {"43REN": TILE}, screen, build, rule=_rule(), **k)
    r1 = run()
    n1 = len(calls)
    r2 = run()
    assert [c for c in r1["candidates"]] == [c for c in r2["candidates"]]
    assert r1["accepted"] == {"Faisalabad": ["PK_11", "PK_12"], "Sahiwal": ["PK_21", "PK_22"], "Okara": ["PK_31", "PK_32"]}
    # no two accepted chips overlap
    acc = [c for c in r1["candidates"] if c["outcome"] == "accepted"]
    boxes = [T.chip_box(c["x0"], c["y0"]) for c in acc]
    assert all(not T.boxes_overlap(boxes[i], boxes[j]) for i in range(6) for j in range(i)), "overlap rule"
    # replaying the full log calls nothing
    calls.clear()
    r3 = run(prior_log=r1["candidates"])
    assert calls == [] and r3["accepted"] == r1["accepted"]
    # every candidate is logged with its outcome; the rejected ones carry a reason
    assert all(c["outcome"] in ("accepted", "rejected") and (c["outcome"] == "accepted" or c.get("reason"))
               for c in r1["candidates"])
    assert n1 > 0


def test_select_tiles_screens_and_halts(tmp_path):
    polys = _polys(tmp_path)
    fail = lambda chip: {"clear_fraction": 0.5, "ndvi_clear": np.full(10, 0.6)}
    never = lambda chip, name: pytest.fail("build must not run after a failed screen")
    with pytest.raises(T.TileRuleHalt, match="Faisalabad"):
        T.select_tiles(polys, lambda lon, lat: {"43REN": TILE}, fail, never, rule=_rule(max_candidates=3))
    # a chip-rule failure after compositing is logged and the next candidate is tried
    state = {"n": 0}

    def build(chip, name):
        state["n"] += 1
        return (state["n"] > 2, "pixels with no valid month")

    good = lambda chip: {"clear_fraction": 0.95, "ndvi_clear": np.full(10, 0.6)}
    r = T.select_tiles(polys, lambda lon, lat: {"43REN": TILE}, good, build, rule=_rule(), only_districts={"Faisalabad"},
                       per_district=1)
    rej = [c for c in r["candidates"] if c["outcome"] == "rejected"]
    assert any(c["reason"].startswith("4:") for c in rej) and r["accepted"]["Faisalabad"] == ["PK_11"]


# ============================================================================ pilot and full gates with a fake world
def _wtime(item_days):
    return [f"2019-{m:02d}-{d:02d}T05:30:00Z" for m, d in item_days]


FAKE_DATES = [(1, 20), (2, 10), (3, 5), (4, 20), (5, 25), (6, 30), (8, 15), (9, 20)]
CLOUDY = (5, 25)


class FakeResponse:
    def __init__(self, doc):
        self.content = json.dumps(doc).encode()
        self._doc = doc

    def raise_for_status(self):
        pass

    def json(self):
        return self._doc


class FakeSession:
    """An Earth Search stand-in: one tile, items on FAKE_DATES, filtered by the request's datetime range."""

    def __init__(self, colls=("sentinel-2-l2a",)):
        self.posts, self.colls = [], colls

    def post(self, url, json=None, timeout=None):
        self.posts.append((url, json))
        coll = json["collections"][0]
        if coll not in self.colls:
            return FakeResponse({"features": []})
        lo, hi = (s[:10] for s in json["datetime"].split("/"))
        feats = []
        for m, d in FAKE_DATES:
            dt = f"2019-{m:02d}-{d:02d}"
            if not lo <= dt <= hi:
                continue
            iid = f"S2B_43REN_2019{m:02d}{d:02d}_0_L2A"
            feats.append({
                "id": iid, "collection": coll,
                "properties": {"datetime": f"{dt}T05:30:00Z", "grid:code": "MGRS-43REN", "proj:epsg": 32643,
                               "proj:transform": list(TILE.transform) + [0, 0, 1], "proj:shape": [10980, 10980],
                               "s2:processing_baseline": "02.12", "earthsearch:boa_offset_applied": False},
                "assets": {k: {"href": f"fake://{iid}/{k}"} for k in ST.ASSET_KEYS.values()}})
        return FakeResponse({"type": "FeatureCollection", "features": feats, "links": []})


def world_fn(href, win):
    iid, key = href[len("fake://"):].split("/")
    if key == "scl":
        v = 9 if CLOUDY == (int(iid[14:16]), int(iid[16:18])) else 4
        return np.full((win.height, win.width), v, np.uint8)
    rng = np.random.default_rng(abs(hash((iid, key))) % 2**32)
    base = {"blue": 600, "green": 800, "red": 1000, "nir": 3000}[key]
    return (base + rng.integers(0, 20, size=(win.height, win.width))).astype(np.uint16)


@pytest.fixture
def pk_root(tmp_path):
    root = tmp_path / "proj root"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "worklog.md").write_text("some narrative\n")
    bdir = root / "data" / "raw" / "geoboundaries" / "PAK_ADM2"
    bdir.mkdir(parents=True)
    (bdir / "geoBoundaries-PAK-ADM2.geojson").write_text(json.dumps(_geojson()))
    T.write_rule(root, bdir / "geoBoundaries-PAK-ADM2.geojson")
    return root


def _add_line(root, line):
    with open(root / "docs" / "worklog.md", "a") as fh:
        fh.write(line + "\n")


def _rule_line(root):
    return T.RULE_LINE_PREFIX + T.sha256_file(T.PkPaths(root).rule)


def test_write_rule_pins_rule_and_never_overwrites(pk_root):
    P = T.PkPaths(pk_root)
    r = json.loads(P.rule.read_text())
    assert r["districts"] == ["Faisalabad", "Sahiwal", "Okara"] and r["seed_base"] == 20261301
    assert r["green_screen"]["min_clear_fraction"] == 0.90 and r["boundaries"]["sha256"]
    assert r["asset_keys"]["B4"] == "red" and r["crs"] == "EPSG:32643"
    with pytest.raises(C.AtRefusal):
        T.write_rule(pk_root, pk_root / "data/raw/geoboundaries/PAK_ADM2/geoBoundaries-PAK-ADM2.geojson")


def test_pilot_refuses_without_worklog_hash(pk_root):
    s = FakeSession()
    with pytest.raises(C.AtRefusal, match="worklog"):
        T.run_pilot(pk_root, s, fake_open(world_fn, []))
    assert s.posts == []
    _add_line(pk_root, T.RULE_LINE_PREFIX + "0" * 64)
    with pytest.raises(C.AtRefusal, match="differs"):
        T.run_pilot(pk_root, s, fake_open(world_fn, []))
    assert s.posts == []


def test_pilot_one_tile_then_full_gates_and_replay(pk_root):
    P = T.PkPaths(pk_root)
    _add_line(pk_root, _rule_line(pk_root))
    session, log = FakeSession(), []
    res = T.run_pilot(pk_root, session, fake_open(world_fn, log))
    # exactly one accepted tile, Faisalabad, one file
    assert res["tiles"] == {"Faisalabad": ["PK_11"], "Sahiwal": [], "Okara": []}
    assert sorted(p.name for p in P.images.iterdir()) == ["PK_11_S2_10m_256.nc"]
    assert PC.verify_chip_file(P.chip_path("PK_11")) == (True, "ok")
    assert res["bytes"] > 0 and res["minutes"] >= 0 and res["n_windows"] > 0
    # every request is for the Faisalabad box (pilot checks and the first candidate); none for the other districts
    for url, body in session.posts:
        lon, lat = body["intersects"]["coordinates"]
        assert 73.0 <= lon <= 73.2 and 31.0 <= lat <= 31.2, body
    # the cloudy scene was skipped after its SCL read (no band read for it)
    cloudy = [h for h, *_ in log if "20190525" in h]
    assert cloudy and all(h.endswith("/scl") for h in cloudy)
    # pilot block written from item metadata: collection, offset property, asset check
    rule = json.loads(P.rule.read_text())
    assert rule["pilot"]["collection"] == "sentinel-2-l2a"
    assert rule["pilot"]["offset_property"] == "earthsearch:boa_offset_applied"
    assert rule["pilot"]["asset_check"]["missing"] == {}
    assert json.loads(P.pilot_json.read_text())["bytes"] == res["bytes"]
    # the pilot is never repeated
    with pytest.raises(C.AtRefusal):
        T.run_pilot(pk_root, FakeSession(), fake_open(world_fn, []))
    # full: refused until the rule is re-hashed into the worklog, then until the GO line exists
    s2, log2 = FakeSession(), []
    with pytest.raises(C.AtRefusal, match="differs"):
        T.run_full(pk_root, s2, fake_open(world_fn, log2))
    _add_line(pk_root, _rule_line(pk_root))
    with pytest.raises(C.AtRefusal, match="GO PK-tiles"):
        T.run_full(pk_root, s2, fake_open(world_fn, log2))
    _add_line(pk_root, f'{C.GO_PK_PREFIX}2026-12-06): "go"; pilot {res["bytes"]} transferred, {res["minutes"]} min')
    assert s2.posts == [] and log2 == []
    before = T.sha256_file(P.chip_path("PK_11"))
    out = T.run_full(pk_root, s2, fake_open(world_fn, log2))
    assert out["tiles"] == {"Faisalabad": ["PK_11", "PK_12"], "Sahiwal": ["PK_21", "PK_22"], "Okara": ["PK_31", "PK_32"]}
    assert T.sha256_file(P.chip_path("PK_11")) == before            # the pilot tile is not refetched
    assert len(list(P.images.glob("*.nc"))) == 6
    for n in ("PK_11", "PK_12", "PK_21", "PK_22", "PK_31", "PK_32"):
        assert PC.verify_chip_file(P.chip_path(n))[0]
    doc = json.loads(P.tiles_json.read_text())
    assert sum(c["outcome"] == "accepted" for c in doc["candidates"]) == 6
    # item metadata of every composited tile is logged (baseline, offset property)
    assert doc["item_logs"]["PK_12"][0]["baseline"] == "02.12"


def test_collection_choice_fixes_the_one_that_holds_2019_items(pk_root):
    _add_line(pk_root, _rule_line(pk_root))
    session = FakeSession(colls=("sentinel-2-c1-l2a",))
    res = T.run_pilot(pk_root, session, fake_open(world_fn, []))
    r = json.loads(T.PkPaths(pk_root).rule.read_text())
    assert r["collection"] == "sentinel-2-c1-l2a" and r["pilot"]["collection_item_counts"]["sentinel-2-l2a"] == 0
    assert res["tiles"]["Faisalabad"] == ["PK_11"]


def test_detect_offset_property_ambiguity_halts():
    items = [{"properties": {"a:offset_x": 1, "b:boa_offset": 2}}]
    with pytest.raises(ST.StacError):
        ST.detect_offset_property(items)
    assert ST.detect_offset_property([{"properties": {}}]) is None


# ============================================================================ segmentation wrapper
def _design_caption():
    txt = (ROOT / "docs" / "design" / "extension-AT-PK-design.md").read_text(encoding="utf-8")
    block = txt.split("**Caption, fixed.**", 1)[1].split("\n\n", 1)[0]
    return " ".join(ln.lstrip("> ").strip() for ln in block.splitlines() if ln.lstrip().startswith(">")).strip('"')


def test_caption_is_the_design_text():
    assert PP.CAPTION == _design_caption().replace('" "', " ")
    assert PP.BANNER.startswith("Unscored illustration: no ground truth exists for these tiles.")


def _predict_tree(tmp_path, n_accepted=6):
    root = tmp_path / "proj root"
    (root / "configs").mkdir(parents=True)
    (root / "configs" / "frozen_v3.json").write_text(json.dumps({"arms": {"A6": {}, "C6": {}}}))
    P = T.PkPaths(root)
    names = [f"PK_{d}{k}" for d in (1, 2, 3) for k in (1, 2)][:n_accepted]
    for n in names:
        write_chip(P.chip_path(n))
    T.write_json_atomic(P.tiles_json, {"candidates": [{"outcome": "accepted", "name": n} for n in names]
                                       + [{"outcome": "rejected", "reason": "3: green screen"}]})
    return root, names


def test_predict_uses_frozen_run_after_verify_and_writes_info(tmp_path):
    root, names = _predict_tree(tmp_path)
    seen = {}

    def fake_predict(chips, out, frozen, workers):
        seen.update(chips=[n for n, _ in chips], out=Path(out), frozen=frozen)
        for n, _ in chips:
            (Path(out) / "A6").mkdir(exist_ok=True)
            (Path(out) / "A6" / f"{n}.npz").write_bytes(b"x")
        return "h"

    order = []
    h = PP.run_predict(root, verify=lambda r, p: order.append("verify"), predict_fn=lambda *a: (order.append("pred"), fake_predict(*a))[1])
    assert h == "h" and order == ["verify", "pred"] and seen["chips"] == names
    info = json.loads((seen["out"] / "run_info.json").read_text())
    sha = C.sha256_path(root / "configs" / "frozen_v3.json")
    assert info["run_id"] == f"pk-unscored-{sha[:12]}" and info["split"] == "unlabelled" and info["status"] == "none"
    assert info["caption"] == PP.CAPTION and info["crs"] == "EPSG:32643"
    with pytest.raises(C.AtRefusal, match="never overwritten"):
        PP.run_predict(root, verify=no_verify, predict_fn=fake_predict)


def test_predict_refuses_unless_six_tiles_exist(tmp_path):
    root, _ = _predict_tree(tmp_path, n_accepted=5)
    with pytest.raises(C.AtRefusal, match="expected 6"):
        PP.run_predict(root, verify=no_verify, predict_fn=lambda *a: "h")
    root2, names = _predict_tree(tmp_path / "b")
    T.PkPaths(root2).chip_path(names[0]).unlink()
    with pytest.raises(C.AtRefusal, match="missing"):
        PP.run_predict(root2, verify=no_verify, predict_fn=lambda *a: "h")


# ============================================================================ review fixes
def _same_day_items():
    rows = [(1, 10, "a", 0), (1, 20, "b", 1), (1, 20, "c", 5), (1, 30, "d", 0)]   # the reviewer's repro: days 10 20 20 30
    items = []
    for m_, d_, tag, v in rows:
        iid = f"S2B_43REN_2019{m_:02d}{d_:02d}_{tag}_L2A"
        items.append({"id": iid, "properties": {"datetime": f"2019-{m_:02d}-{d_:02d}T05:30:00Z", "grid:code": "MGRS-43REN"},
                      "assets": {k: {"href": f"fake://{iid}/{k}/{v}"} for k in ST.ASSET_KEYS.values()}})
    return items


def test_fix9_same_tile_same_day_keeps_first_in_datetime_id_order_and_logs_the_drop():
    items = _same_day_items()
    kept, dropped = ST.first_per_tile_day(list(reversed(items)))     # input order does not matter
    assert [i["id"] for i in kept] == [items[0]["id"], items[1]["id"], items[3]["id"]]
    assert [d["id"] for d in dropped] == [items[2]["id"]] and dropped[0]["kept"] == items[1]["id"]
    # a second tile on the same day is not a duplicate
    other = dict(items[2], id="S2B_43REM_20190120_c_L2A", properties={**items[2]["properties"], "grid:code": "MGRS-43REM"})
    assert len(ST.first_per_tile_day(items + [other])[0]) == 4


def test_fix9_repro_series_uses_the_first_scene_of_the_day():
    log = []

    def fn(href, win):
        if "/scl/" in href:
            return np.full((win.height, win.width), 4, np.uint8)
        return np.full((win.height, win.width), int(href.rsplit("/", 1)[1]) * 100 + 1000, np.uint16)

    items = _same_day_items()
    rl = []
    days, obs = ST.read_chip_series(fake_open(fn, log), items, ST.ASSET_KEYS, 0, 0, None, log=rl)
    assert days.tolist() == [9, 19, 29]                 # 10, 20 and 30 January, from 1 January
    assert not any("_c_L2A" in h for h, *_ in log)
    assert [r["dropped"] for r in rl if "dropped" in r] == [f"same tile and day as {items[1]['id']}"]
    vals = np.where(np.isfinite(obs), obs, np.nan)[:, 2, 0, 0]
    assert vals.tolist() == [1000.0, 1100.0, 1000.0]
    d = PC.daily_series(days, vals.reshape(3, 1, 1), n_days=40)[:, 0, 0]
    assert d[18] == pytest.approx(1090.0) and d[19] == 1100.0 and d[20] == pytest.approx(1090.0)   # no jump to the later scene


def test_fix9_composite_refuses_duplicate_days():
    days, obs = _linear_obs([0, 75, 150, 225, 303], 1, 1)
    with pytest.raises(ValueError, match="strictly ascending"):
        PC.build_composite(np.array([0, 75, 75, 225, 303]), obs)


def test_nit3_cached_opener_opens_each_cog_once_and_bounds_handles():
    opened, closed = [], []

    class DS:
        def __init__(self, h):
            self.h = h

        def close(self):
            closed.append(self.h)

    op = ST.CachedOpener(lambda h: (opened.append(h), DS(h))[1], max_open=2)
    for h in ("a", "b", "a", "a", "b"):
        with op(h) as ds:
            assert ds.h == h
    assert opened == ["a", "b"] and closed == []
    with op("c"):
        pass
    assert opened == ["a", "b", "c"] and closed == ["a"]        # least recently used goes
    op.close()
    assert sorted(closed) == ["a", "b", "c"]
