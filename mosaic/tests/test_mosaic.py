"""Offline tests of the mosaic code: synthetic arrays and fake openers, no network, no data files."""
import json

import numpy as np
import pytest

from mosaic import build_block as BB
from mosaic import footprints as FP
from mosaic import plan as PL
from atpk import pk_composite as PC
from atpk import pk_stac as ST

TILE = PL.Tile("43RBP", 32643, 300000.0, 3400020.0, 10980, 10980)


# ------------------------------------------------------------------ plan
def test_tile_cells():
    assert TILE.n_rows == 42 and TILE.n_cols == 42


def test_centred_topleft_nearest_lattice_corner():
    x, y = TILE.c + 20 * 2560 + 100, TILE.f - 10 * 2560 - 200    # just east/south of corner (cell 10, cell 20)
    assert PL.centred_topleft(TILE, x, y) == (10 - 2, 20 - 2)
    x, y = TILE.c + 20 * 2560 - 1200, TILE.f - 10 * 2560 + 1200  # just west/north of the same corner (<half chip away)
    assert PL.centred_topleft(TILE, x, y) == (8, 18)


def test_centred_topleft_clamped_inside_tile():
    assert PL.centred_topleft(TILE, TILE.c + 10, TILE.f - 10) == (0, 0)
    i, j = PL.centred_topleft(TILE, TILE.c + 10980 * 10 - 5, TILE.f - 10980 * 10 + 5)
    assert (i, j) == (38, 38) and PL.block_inside_tile(TILE, i, j)
    assert not PL.block_inside_tile(TILE, 39, 0)


def test_choose_tile_farthest_from_edge_then_smallest_id():
    a = PL.Tile("A", 32631, 0.0, 109800.0, 10980, 10980)
    b = PL.Tile("B", 32631, 50000.0, 109800.0, 10980, 10980)
    assert PL.choose_tile({"A": a, "B": b}, {32631: (60000.0, 50000.0)}).name == "A"    # A 49.8 km from its edge, B 10 km
    assert PL.choose_tile({"A": a, "B": b}, {32631: (100000.0, 50000.0)}).name == "B"   # A 9.8 km, B 50 km
    pt = {32631: (60000.0, 50000.0)}
    c = PL.Tile("C", 32631, 0.0, 109800.0, 10980, 10980)
    assert PL.choose_tile({"C": c, "A": a}, pt).name == "A"        # identical geometry: smallest id
    with pytest.raises(PL.PlanError):
        PL.choose_tile({"A": a}, {32631: (-5000.0, 50000.0)})


def test_shift_candidates_order_and_fit_fixed():
    c = PL.shift_candidates(2)
    assert c[0] == (0, 0) and set(c[1:5]) == {(-1, 0), (0, -1), (0, 1), (1, 0)}
    assert PL.fit_fixed(TILE, 10, 10, lambda i, j: True) == (10, 10, (0, 0))
    # fixed block fails; the first fitting shift in size order is taken
    i, j, s = PL.fit_fixed(TILE, 10, 10, lambda i, j: j >= 12)
    assert (i, j, s) == (10, 12, (0, 2))
    # leaving the tile is also a failure
    i, j, s = PL.fit_fixed(TILE, 0, 0, lambda i, j: True)
    assert s == (0, 0)
    i, j, s = PL.fit_fixed(TILE, -1, 0, lambda i, j: True)
    assert (i, j) == (0, 0) and s == (1, 0)
    with pytest.raises(PL.PlanError):
        PL.fit_fixed(TILE, 10, 10, lambda i, j: False, max_cells=2)


def test_move_east_stops_at_first_clear_and_raises_at_tile_edge():
    j, moved = PL.move_east(TILE, 5, 3, lambda i, j: j >= 6)
    assert (j, moved) == (6, 3)
    assert PL.move_east(TILE, 5, 3, lambda i, j: True) == (3, 0)
    with pytest.raises(PL.PlanError):
        PL.move_east(TILE, 5, 3, lambda i, j: False)


def test_chip_list_grid_and_adjacency():
    chips = PL.chip_list(TILE, 4, 7, "XXM")
    assert len(chips) == 16 and chips[0]["name"] == "XXM_00" and chips[-1]["name"] == "XXM_33"
    by = {c["name"]: c for c in chips}
    assert by["XXM_00"]["row0"] == 4 * 256 and by["XXM_00"]["col0"] == 7 * 256
    assert by["XXM_12"]["row0"] == 5 * 256 and by["XXM_12"]["col0"] == 9 * 256
    # contiguity: pixel-centre grids of neighbours are exactly one pixel apart, no gap, no overlap
    ex0, _ = PC.chip_xy(by["XXM_00"]["x0"], by["XXM_00"]["y0"])
    ex1, _ = PC.chip_xy(by["XXM_01"]["x0"], by["XXM_01"]["y0"])
    assert ex1[0] - ex0[-1] == 10.0
    _, ya = PC.chip_xy(by["XXM_00"]["x0"], by["XXM_00"]["y0"])
    _, yb = PC.chip_xy(by["XXM_10"]["x0"], by["XXM_10"]["y0"])
    assert ya[-1] - yb[0] == 10.0
    x0, y0 = PL.block_corner(TILE, 4, 7)
    assert (x0, y0) == (by["XXM_00"]["x0"], by["XXM_00"]["y0"])
    assert PL.block_box(TILE, 4, 7).bounds == (x0, y0 - 10240, x0 + 10240, y0)


# ------------------------------------------------------------------ reading with a fake opener
class FakeDS:
    def __init__(self, arr):
        self.arr = arr

    def read(self, band, window):
        r, c = int(window.row_off), int(window.col_off)
        return self.arr[r:r + int(window.height), c:c + int(window.width)]

    def close(self):
        pass


class FakeOpener:
    def __init__(self, store):
        self.store = store
        self.closed = False

    def __call__(self, href):
        import contextlib
        return contextlib.nullcontext(FakeDS(self.store[href]))

    def close(self):
        self.closed = True


def make_item(iid, day, baseline="04.00", offset_applied=None):
    dt = f"2019-{day[0]:02d}-{day[1]:02d}T10:00:00Z"
    props = {"datetime": dt, "s2:processing_baseline": baseline, "grid:code": "MGRS-43RBP"}
    if offset_applied is not None:
        props["earthsearch:boa_offset_applied"] = offset_applied
    return {"id": iid, "properties": props,
            "assets": {k: {"href": f"{iid}/{k}"} for k in ("blue", "green", "red", "nir", "scl")}}


KEYS = ST.ASSET_KEYS
SIZE = 16


def store_for(item, scl_value, dn=2000):
    s = {}
    for band in ("blue", "green", "red", "nir"):
        s[f"{item['id']}/{band}"] = np.full((SIZE, SIZE), dn, dtype=np.uint16)
    s[f"{item['id']}/scl"] = np.full((SIZE // 2, SIZE // 2), scl_value, dtype=np.uint8)
    return s


def test_read_item_block_offset_and_clear():
    it = make_item("a", (3, 1))
    st = store_for(it, 4)
    st["a/scl"][0, 0] = 9                  # cloud in one 20 m pixel -> 2 x 2 block of 10 m pixels
    st["a/red"][5, 5] = 1000               # DN 1000 - offset 1000 = 0 -> missing
    frac, obs = BB.read_item_block(FakeOpener(st), it, KEYS, 0, 0, SIZE, "earthsearch:boa_offset_applied", ST.Meter())
    assert obs.shape == (4, SIZE, SIZE) and obs.dtype == np.float32
    assert frac == pytest.approx(1 - 4 / SIZE ** 2)
    assert np.isnan(obs[:, :2, :2]).all() and np.isnan(obs[:, 5, 5]).all()
    assert obs[2, 8, 8] == 1000.0           # 2000 - 1000
    # offset already applied upstream -> nothing subtracted
    it2 = make_item("b", (3, 1), offset_applied=True)
    _, obs2 = BB.read_item_block(FakeOpener(store_for(it2, 4)), it2, KEYS, 0, 0, SIZE, "earthsearch:boa_offset_applied", ST.Meter())
    assert obs2[2, 8, 8] == 2000.0
    # old baseline: no offset
    it3 = make_item("c", (3, 1), baseline="03.00")
    _, obs3 = BB.read_item_block(FakeOpener(store_for(it3, 4)), it3, KEYS, 0, 0, SIZE, None, ST.Meter())
    assert obs3[2, 8, 8] == 2000.0


def test_read_item_block_cloudy_scene_skipped():
    it = make_item("a", (3, 1))
    frac, obs = BB.read_item_block(FakeOpener(store_for(it, 9)), it, KEYS, 0, 0, SIZE, None, ST.Meter())
    assert frac == 0.0 and obs is None


def test_read_item_block_odd_window_refused():
    it = make_item("a", (3, 1))
    with pytest.raises(ST.StacError):
        BB.read_item_block(FakeOpener(store_for(it, 4)), it, KEYS, 1, 0, SIZE, None, ST.Meter())


def test_read_block_series_sorts_dedupes_and_skips():
    items = [make_item("late", (6, 1)), make_item("early", (3, 1)), make_item("dup", (3, 1)),
             make_item("cloud", (4, 1))]
    store = {}
    for it in items:
        store.update(store_for(it, 9 if it["id"] == "cloud" else 4))
    openers = []

    def factory():
        o = FakeOpener(store)
        openers.append(o)
        return o

    days, obs, log, meter = BB.read_block_series(factory, items, KEYS, 0, 0, SIZE, None, workers=3, log=lambda s: None)
    assert list(days) == [59, 151]          # 1 Mar, 1 Jun 2019; sorted; duplicate same-day dropped; cloud skipped
    assert obs.shape == (2, 4, SIZE, SIZE)
    ids = {r["id"]: r for r in log}
    assert ids["cloud"]["used"] is False and ids["late"]["used"] is True
    assert any("dropped" in r for r in log)
    assert all(o.closed for o in openers)
    assert meter.raster_bytes > 0


# ------------------------------------------------------------------ per-chip composite == whole-window composite
def test_composite_is_per_pixel_so_chip_split_is_exact():
    rng = np.random.default_rng(0)
    days = np.array([62, 70, 85, 100, 120, 140, 160, 180, 200, 220, 240, 260])
    H = 8
    obs = rng.uniform(500, 4000, size=(len(days), 4, H, H)).astype(np.float32)
    obs[rng.random(obs.shape[:1] + (1,) + obs.shape[2:]).repeat(4, 1) < 0.25] = np.nan
    whole = PC.build_composite(days, obs)
    for r in range(2):
        for c in range(2):
            part = PC.build_composite(days, np.ascontiguousarray(obs[:, :, r * 4:(r + 1) * 4, c * 4:(c + 1) * 4]))
            for k in PC.VARIABLES:
                np.testing.assert_allclose(part[k], whole[k][:, r * 4:(r + 1) * 4, c * 4:(c + 1) * 4], rtol=0, atol=0)


# ------------------------------------------------------------------ footprints
def test_test_ids_and_footprint_polygons(tmp_path):
    csv_path = tmp_path / "s.csv"
    csv_path.write_text("file_id,split,a,b\nFR_1,test,x,y\nFR_2,val,x,y\nFR_3,test,x,y\nAT_9,test,x,y\n")
    assert FP.test_ids(csv_path, "FR") == ["FR_1", "FR_3"]
    from pyproj import CRS
    wkt = CRS.from_epsg(3035).to_wkt()
    doc = {"extents": {"T1": {"x": [4000000.0, 4002550.0], "y": [2800000.0, 2802550.0], "crs_wkt": wkt}}, "missing": []}
    polys = FP.footprint_polygons(doc, 32631)
    a = polys["T1"].area
    assert 2560 ** 2 * 0.99 < a < 2560 ** 2 * 1.01
    # a UTM box built over the same ground intersects; one 50 km away does not
    from shapely.geometry import box
    cx, cy = polys["T1"].centroid.x, polys["T1"].centroid.y
    assert box(cx - 100, cy - 100, cx + 100, cy + 100).intersects(polys["T1"])
    assert not box(cx + 50000, cy, cx + 51000, cy + 1000).intersects(polys["T1"])


def test_write_json_roundtrip(tmp_path):
    from mosaic import common as MC
    MC.write_json(tmp_path / "a" / "b.json", {"k": [1, 2]})
    assert json.loads((tmp_path / "a" / "b.json").read_text()) == {"k": [1, 2]}


def test_chip_names_match_the_django_file_id_pattern():
    import re
    pat = re.compile(r"^[A-Z]{2,3}_[0-9]{1,6}$")
    assert all(pat.match(c["name"]) for c in PL.chip_list(TILE, 4, 7, "PKM"))
    assert len({c["name"] for c in PL.chip_list(TILE, 4, 7, "PKM")}) == 16
