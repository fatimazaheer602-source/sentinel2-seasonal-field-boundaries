"""Export tests W1-W8, W12-W14 (build-spec-full Section 16, WEB). Run: python -I -B -m pytest webapp/tests"""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pytest
import shapely
from PIL import Image
from pyproj import Transformer

from fieldexport import build, polygons, rasters, synthetic
from fieldseg import io, metrics
from helpers import make_read1

ROOT = Path(__file__).resolve().parents[2]
X1 = 4321005.0 + 10.0 * np.arange(256)
Y1 = 3209995.0 - 10.0 * np.arange(256)


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    out = tmp_path_factory.mktemp("sample")
    return out, json.loads(synthetic.make_sample(out).read_text())


def _geojson(out, fid, name):
    return json.loads((out / fid / name).read_text())


# ------------------------------------------------------------------ W13
def test_w13_environment():
    assert shapely.geos_version >= (3, 12, 0)
    import django, pyproj, rasterio  # noqa: F401,E401


# ------------------------------------------------------------------ W1
def test_w1_to_wgs84_origin():
    (g,) = polygons.to_wgs84([shapely.Point(4321000.0, 3210000.0)])
    assert abs(g.x - 10.0) < 1e-9 and abs(g.y - 52.0) < 1e-9


def test_coordinates_land_where_pyproj_says():
    tr = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    L = synthetic.prediction_syn1()
    (lab2,) = [g for v, g in polygons.polygonize(L, X1, Y1) if v == 2]
    (w,) = polygons.to_wgs84([lab2])
    expect = {(round(a, 6), round(b, 6)) for a, b in (tr.transform(*c) for c in lab2.exterior.coords)}
    assert {tuple(c) for c in w.exterior.coords} == expect
    # label 2 spans rows/cols 64-127: its upper-left corner is (4321000 + 640, 3210000 - 640)
    lon, lat = tr.transform(4321640.0, 3209360.0)
    assert (round(lon, 6), round(lat, 6)) in {tuple(c) for c in w.exterior.coords}


# ------------------------------------------------------------------ W2, W3, W4
def test_w2_polygons_of_syn1():
    pairs = polygons.polygonize(synthetic.prediction_syn1(), X1, Y1)
    assert [v for v, _ in pairs] == [1, 2, 3, 4, 5]
    area = {v: g.area for v, g in pairs}
    assert area[2] == 409_600 and area[5] == 819_200 and area[1] == 4_915_200
    assert len(dict(pairs)[1].interiors) == 1


def test_w3_coverage_valid_and_rectangles_unchanged():
    geoms = [g for _, g in polygons.polygonize(synthetic.prediction_syn1(), X1, Y1)]
    assert sum(g.area for g in geoms) == 6_553_600
    assert shapely.coverage_is_valid(np.array(geoms)).all()
    simp, ok = polygons.simplify_coverage(geoms, 10.0)
    assert ok and shapely.coverage_is_valid(np.array(simp)).all()
    assert [g.area for g in simp] == [g.area for g in geoms]


def test_w4_staircase_simplifies():
    pairs = polygons.polygonize(synthetic.prediction_syn2(), X1, Y1)
    geoms = [g for _, g in pairs]
    assert len(geoms[0].exterior.coords) > 500
    simp, ok = polygons.simplify_coverage(geoms)
    assert ok and len(simp[0].exterior.coords) < 20
    assert shapely.coverage_is_valid(np.array(simp)).all()
    assert abs(sum(g.area for g in simp) - 6_553_600) <= 1


def test_shared_borders_stay_shared():
    geoms = [g for _, g in polygons.polygonize(synthetic.prediction_syn2(), X1, Y1)]
    simp, ok = polygons.simplify_coverage(geoms)
    a, b = simp
    assert ok and a.intersection(b).area == 0
    assert abs(shapely.union_all(simp).area - sum(g.area for g in simp)) < 1e-6  # no slivers, no overlap
    shared = a.boundary.intersection(b.boundary)
    assert shared.length > 2000  # the diagonal border is one shared line, not two drifting ones
    assert shapely.symmetric_difference(a.boundary.intersection(b.boundary), b.boundary.intersection(a.boundary)).is_empty


def test_polygonize_counts_and_multipart():
    L = np.zeros((20, 20), dtype=np.int32)
    L[0:4, 0:4] = 7
    L[10:14, 10:14] = 7  # same label, second component: one MultiPolygon
    L[5:8, 5:8] = 9  # diagonal-free
    L[2, 6] = 3
    x, y = X1[:20], Y1[:20]
    d = dict(polygonize := polygons.polygonize(L, x, y))
    assert sorted(d) == [3, 7, 9]
    assert d[7].geom_type == "MultiPolygon" and len(d[7].geoms) == 2
    assert d[7].area == 2 * 16 * 100
    # 4-connectivity: two diagonal pixels are two components
    D = np.zeros((4, 4), dtype=np.int32)
    D[0, 0] = D[1, 1] = 1
    assert dict(polygons.polygonize(D, x[:4], y[:4]))[1].geom_type == "MultiPolygon"


def test_feature_collection_rfc7946():
    g = shapely.Polygon([(0, 0), (0, 1), (1, 1), (1, 0)])  # clockwise exterior on purpose
    fc = polygons.feature_collection([{"geometry": g, "properties": {"a": 1}}])
    assert "crs" not in fc and fc["type"] == "FeatureCollection"
    ring = np.array(fc["features"][0]["geometry"]["coordinates"][0])
    area2 = ((ring[:-1, 0] * ring[1:, 1]) - (ring[1:, 0] * ring[:-1, 1])).sum()
    assert area2 > 0  # counter-clockwise


# ------------------------------------------------------------------ W5, W6, W7
E15_PRED = {
    1: ("frame", None, None, 0, False), 2: ("TP", 11, 1.0, 1, False), 3: ("FP", None, None, 1, False),
    4: ("FP", None, None, 0, False), 5: ("FP", None, None, 2, True),
}


def _pred_props(out):
    fc = _geojson(out, "SYN_0001", "pred_A6.geojson")
    return {f["properties"]["label"]: f["properties"] for f in fc["features"]}


def test_w5_syn1_properties(sample):
    out, m = sample
    props = _pred_props(out)
    for lab, (status, ref, iou, bfr, under) in E15_PRED.items():
        p = props[lab]
        assert (p["status"], p["matched_ref"], p["iou"], p["best_for_refs"], p["under_seg"]) == (status, ref, iou, bfr, under)
        assert p["chip_id"] == "SYN_0001" and p["arm"] == "A6" and p["area_ha"] == round(p["area_px"] * 0.01, 4)
        assert len(p["ndvi_mean"]) == 6
    assert props[1]["touches_frame"] is True and props[2]["touches_frame"] is False
    assert props[2]["ndvi_mean"] == [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
    refs = {f["properties"]["field_id"]: f["properties"] for f in _geojson(out, "SYN_0001", "ref.geojson")["features"]}
    a = {k: v["per_arm"]["A6"] for k, v in refs.items()}
    assert a[11]["status"] == "TP" and a[11]["iou_best"] == 1.0 and a[11]["os_r"] == 0 and a[11]["us_r"] == 0
    assert (a[12]["status"], a[12]["best_pred"], a[12]["os_r"], a[12]["us_r"]) == ("FN", 3, 0.5, 0.0)
    for k in (13, 14):
        assert (a[k]["status"], a[k]["best_pred"], a[k]["os_r"], a[k]["us_r"]) == ("FN", 5, 0.0, 0.5)
    assert refs[11]["size_bin"] == "L" and refs[11]["multipart"] is False
    sc = m["chips"][0]["scores"]["A6"]
    assert (sc["TP"], sc["FP_masked"], sc["FN"], sc["F1_masked"], sc["OS"]) == (1, 3, 3, 0.25, 0.125)
    assert sc["US"] == pytest.approx(0.363636, abs=1e-6) and sc["n_ref_scored"] == 4 and sc["n_pred_total"] == 5


def test_w6_simplification_off_changes_no_property(sample, tmp_path, monkeypatch):
    out, _ = sample
    monkeypatch.setattr(polygons, "simplify_coverage", lambda geoms, tolerance_m=10.0: (list(geoms), False))
    off = tmp_path / "off"
    synthetic.make_sample(off)
    for name in ("pred_A6.geojson", "ref.geojson"):
        a = [f["properties"] for f in _geojson(out, "SYN_0001", name)["features"]]
        b = [f["properties"] for f in _geojson(off, "SYN_0001", name)["features"]]
        assert a == b


def _decimals_ok(coords):
    if isinstance(coords[0], (int, float)):
        return all(round(c, 6) == c for c in coords)
    return all(_decimals_ok(c) for c in coords)


def test_w7_geojson_format(sample):
    out, m = sample
    for fid, name in (("SYN_0001", "pred_A6.geojson"), ("SYN_0001", "ref.geojson"), ("SYN_0002", "pred_A6.geojson")):
        fc = _geojson(out, fid, name)
        assert "crs" not in fc and fc["type"] == "FeatureCollection"
        for f in fc["features"]:
            assert _decimals_ok(f["geometry"]["coordinates"])
            for ring in f["geometry"]["coordinates"] if f["geometry"]["type"] == "Polygon" else sum(f["geometry"]["coordinates"], []):
                for lon, lat in ring:
                    assert 9.9 < lon < 10.2 and 51.9 < lat < 52.1  # [lon, lat] order
    assert m["chips"][0]["footprint"]["coordinates"][0][0] == [10.0, 52.0]


# ------------------------------------------------------------------ W8
def test_w8_ndvi_png(sample):
    out, m = sample
    lays = {l["name"]: l for l in m["chips"][0]["layers"]}
    im = Image.open(out / "SYN_0001" / "ndvi_2019-03-01.png")
    assert im.mode == "RGBA" and im.size[0] > 0
    w, s, e, n = lays["ndvi_2019-03-01.png"]["bounds"]
    bw, bs, be, bn = m["chips"][0]["bbox_wgs84"]
    tol = 1e-4  # one destination pixel (16 m in EPSG:3857) is about 1e-4 degrees of latitude here
    assert w <= bw + 1e-9 and s <= bs + tol and e >= be - tol and n >= bn - 1e-9


def test_w8_alpha_zero_outside_a_rotated_chip(tmp_path):
    x = X1 + 600_000.0  # far from the central meridian: the chip is rotated in EPSG:3857
    rng_free = np.add.outer(np.arange(256), np.arange(256)).astype(np.float32) / 510.0
    vals, inside, _, bounds = rasters.warp_band(rng_free, x, Y1)
    assert (~inside).any() and inside.any()
    assert set(np.unique(vals[inside])) <= set(np.unique(rng_free))  # nearest: values are a subset of the input
    assert np.isnan(vals[~inside]).all()
    out = tmp_path / "r.png"
    b = rasters.warp_png(rng_free, x, Y1, cmap="viridis", vmin=0.0, vmax=1.0, out=out)
    a = np.asarray(Image.open(out))
    assert a.shape[-1] == 4 and (a[~inside][:, 3] == 0).all() and (a[inside][:, 3] == 255).all()
    fp, bbox = build.footprint(x, Y1)
    assert b[0] <= bbox[0] + 1e-9 and b[3] >= bbox[3] - 1e-9


def test_all_manifest_hashes_correct(sample):
    out, m = sample
    for c in m["chips"]:
        for l in c["layers"]:
            assert hashlib.sha256((out / c["file_id"] / l["name"]).read_bytes()).hexdigest() == l["sha256"]


def test_sample_is_deterministic(sample, tmp_path):
    out, m = sample
    again = json.loads(synthetic.make_sample(tmp_path / "again").read_text())
    assert again == m


def test_unlabelled_chip_has_no_reference_and_no_scores(sample):
    out, m = sample
    c = m["chips"][1]
    assert c["file_id"] == "SYN_0002" and c["labelled"] is False and c["scores"] == {}
    assert not (out / "SYN_0002" / "ref.geojson").exists()
    props = [f["properties"] for f in _geojson(out, "SYN_0002", "pred_A6.geojson")["features"]]
    assert {p["status"] for p in props} == {"none"} and all(p["matched_ref"] is None for p in props)


def test_chip_numbers_zero_denominator_is_null():
    t = metrics.score_chip(np.ones((8, 8), np.int32), np.zeros((8, 8), bool) | True, np.where(np.ones((8, 8), bool), 5, 0))
    n = build.chip_numbers(t)  # a single frame-touching segment: nothing scored
    assert n["n_ref_scored"] == 0 and n["F1_masked"] is None


# ------------------------------------------------------------------ W12
def test_w12_views_import_only_django_and_stdlib():
    tree = ast.parse((ROOT / "webapp" / "fieldmap" / "views.py").read_text())
    mods = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods += [(a.name, 0) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            mods.append((node.module or "", node.level))
    import sys

    for name, level in mods:
        if level:  # `from .models import ...`: this app
            continue
        top = name.split(".")[0]
        assert top == "django" or top in sys.stdlib_module_names, name


# ------------------------------------------------------------------ W14
def _run_test_export(paths, out):
    return build.main(["--split", "test", "--frozen", str(paths["frozen"]), "--predictions", str(paths["preds"]),
                       "--read-dir", str(paths["read"]), "--images-dir", str(paths["images"]), "--out", str(out)])


def test_w14_test_split_export_never_opens_a_mask(tmp_path, monkeypatch, sample):
    calls = []

    def boom(*a, **k):
        calls.append(a)
        raise AssertionError("io.load_mask must not be called on a test chip")

    monkeypatch.setattr(io, "load_mask", boom)
    monkeypatch.setattr(build, "_verify_frozen", lambda root, p: {})
    paths = make_read1(tmp_path / "in")
    out = tmp_path / "out"
    assert _run_test_export(paths, out) == 0
    assert calls == []
    m = json.loads((out / "demo_manifest.json").read_text())
    assert m["split"] == "test" and m["banner"] == "France test split: results, read once"
    assert m["run_id"].startswith("test-")
    # the properties equal W5's (the split value differs by definition)
    ref_out = sample[0]
    strip = lambda fc: [{k: v for k, v in f["properties"].items() if k != "split"} for f in fc["features"]]  # noqa: E731
    assert strip(_geojson(out, "SYN_0001", "pred_A6.geojson")) == strip(_geojson(ref_out, "SYN_0001", "pred_A6.geojson"))
    assert strip(_geojson(out, "SYN_0001", "ref.geojson")) == strip(_geojson(ref_out, "SYN_0001", "ref.geojson"))
    assert m["chips"][0]["scores"]["A6"]["F1_masked"] == 0.25
    with pytest.raises(PermissionError):
        build._load_mask_for("FR_00001", "test", tmp_path)


@pytest.mark.parametrize("victim", ["tuples/A6.npz", "ref_rasters/SYN_0001.npz", "object_tables/A6/SYN_0001.json"])
def test_w14_one_changed_read1_byte_exits_2(tmp_path, monkeypatch, victim):
    monkeypatch.setattr(build, "_verify_frozen", lambda root, p: {})
    paths = make_read1(tmp_path / "in")
    f = paths["read"] / victim
    b = bytearray(f.read_bytes())
    b[-1] ^= 0x01
    f.write_bytes(bytes(b))
    assert _run_test_export(paths, tmp_path / "out") == 2


def test_w14_changed_prediction_byte_exits_2(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "_verify_frozen", lambda root, p: {})
    paths = make_read1(tmp_path / "in")
    f = paths["preds"] / "A6" / "SYN_0001.npz"
    b = bytearray(f.read_bytes())
    b[-1] ^= 0x01
    f.write_bytes(bytes(b))
    assert _run_test_export(paths, tmp_path / "out") == 2


def test_frozen_mismatch_refuses(tmp_path):
    paths = make_read1(tmp_path / "in")  # real _verify_frozen: frozen_run may not exist yet, or refuses {}
    assert _run_test_export(paths, tmp_path / "out") == 2


def test_test_split_refuses_a_real_mask(tmp_path):
    ds_sample = synthetic.sample_chips()["SYN_0001"]
    from fieldseg import xlayer

    ds = xlayer.chip_dataset(ds_sample["chip"], stack=ds_sample["stack"])
    fake_mask = io.Mask(file_id="SYN_0001", extent=ds_sample["extent"], boundary=ds_sample["extent"],
                        distance=np.zeros((256, 256), np.float32), field_id=ds_sample["field_id"], tiepoint=(0.0, 0.0),
                        warnings=(), pixel_scale=(10.0, 10.0))
    with pytest.raises(ValueError):
        build.export_chip("SYN_0001", "test", ds, {"A6": ds_sample["pred"]}, fake_mask, {}, tmp_path)


# ------------------------------------------------------------------ chip-set rule and size rule
def test_demo_chip_sets_rule():
    scored = [f"FR_{i:05d}" for i in range(1, 256)]
    s = build.demo_chip_sets(scored, ["FR_99999"], ["FR_88888"], "FR_00007")
    expect = sorted(str(i) for i in np.random.default_rng(20261201).choice(sorted(scored), 40, replace=False))
    assert s["seeded"] == expect and len(set(s["seeded"])) == 40
    assert s["examples"] == sorted(str(i) for i in np.random.default_rng(20261201).choice(sorted(scored), 4, replace=False))
    assert sorted(s["draw"]) == s["seeded"] and s["draw"] != s["seeded"]  # draw order is kept for the cut to 20


def test_limited_arms_median_over_2000():
    t = {"A": {"n_pred_total": np.array([2001, 2500, 100])}, "B": {"n_pred_total": np.array([2000, 2000, 3000])}}
    assert build.limited_arms(t) == ["A"]


@pytest.mark.parametrize("split,row", [("val", "R28"), ("test", "R30")])
def test_export_refuses_without_its_label_touch_row(tmp_path, monkeypatch, split, row, capsys):
    """10.6: R28 (validation masks) / R30 (test read-1 artefacts) must exist before any label file is opened."""
    monkeypatch.setattr(build, "_verify_frozen", lambda root, p: {})
    calls = []
    monkeypatch.setattr(io, "load_mask", lambda *a, **k: calls.append(a))
    root = tmp_path / "root"
    (root / "configs").mkdir(parents=True)
    rows = json.loads((ROOT / "configs" / "label_touch.json").read_text())
    (root / "configs" / "label_touch.json").write_text(json.dumps([r for r in rows if r["id"] != row]))
    paths = make_read1(tmp_path / "in")
    argv = ["--split", split, "--root", str(root), "--frozen", str(paths["frozen"]), "--predictions", str(paths["preds"]),
            "--images-dir", str(paths["images"]), "--out", str(tmp_path / "out")]
    argv += ["--read-dir", str(paths["read"])] if split == "test" else ["--tuples", str(paths["read"] / "tuples"), "--masks-dir", str(tmp_path)]
    assert build.main(argv) == 2
    assert row in capsys.readouterr().err and calls == []
    assert not (tmp_path / "out" / "demo_manifest.json").exists()
