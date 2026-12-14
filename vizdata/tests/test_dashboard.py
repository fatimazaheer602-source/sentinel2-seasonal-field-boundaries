"""Tests for vizdata.dashboard (spec D.3: V3, V11 and the Part B output checks). Run:
.venv/bin/python -I -B -m pytest vizdata/tests -q"""
import builtins
import json
import sqlite3
from pathlib import Path

import numpy as np
import pytest

from vizdata import common, dashboard

ROOT = Path(__file__).resolve().parents[2]
VIZ = ROOT / "webapp/fieldmap/static/fieldmap/viz"
DB = ROOT / "webapp/db.sqlite3"


def feat(px, edge=False, nd=None, **extra):
    props = {"chip_id": "T_1", "arm": "A6", "label": 1, "area_px": px, "area_ha": px / 100.0, "touches_frame": edge,
             "ndvi_mean": nd if nd is not None else [0.5] * 6}
    props.update(extra)
    return {"type": "Feature", "geometry": None, "properties": props}


def test_v11_class_edges():
    for px, k in ((49, 0), (50, 1), (199, 1), (200, 2), (999, 2), (1000, 3)):
        assert common.size_class(px, False) == k, px
    assert common.size_class(5, True) == 4 and common.size_class(5000, True) == 4  # edge segments go only to the edge class


def test_v11_area_share_sums_to_one_and_awm_by_hand():
    feats = [feat(40), feat(100), feat(300), feat(400), feat(1000), feat(2000, edge=True)]
    st = dashboard.arm_stats(*dashboard.rows_from_features(feats))
    assert abs(sum(st["area_share"]) - 1) < 1e-3
    assert st["count"] == [1, 1, 2, 1, 1] and st["n"] == 6 and st["n_edge"] == 1
    assert st["area_share"][4] == round(2000 / 3840, 4)
    # inner area: sizes 40, 100, 300, 400, 1000 px (total 1840); half = 920 -> cumulative 40, 140, 440, 840, 1840 -> 1000 px = 10 ha
    assert st["awm_ha"] == 10.0


def test_awm_is_null_when_every_segment_touches_the_edge():
    st = dashboard.arm_stats(*dashboard.rows_from_features([feat(500, edge=True)]))
    assert st["awm_ha"] is None and st["area_share"][4] == 1.0


def test_greenness_band_is_area_weighted():
    feats = [feat(100, nd=[0.2] * 6), feat(100, nd=[0.4] * 6), feat(800, nd=[0.9] * 6)]
    st = dashboard.arm_stats(*dashboard.rows_from_features(feats))
    assert st["ndvi_band"][0][0] == 0.9 and st["ndvi_band"][1][0] == 0.9 and st["ndvi_band"][2][0] == 0.9
    assert st["ndvi_tile"][0] == round((20 + 40 + 720) / 1000, 4)


def test_weighted_quantile_handles_nan_and_ties():
    assert dashboard.wquantile([1, 2, 3], [1, 1, 1], 0.5) == 2.0
    assert dashboard.wquantile([], [], 0.5) is None


def _synthetic_world(tmp_path):
    """A tiny database and data folder. The prediction files carry label-derived properties and a reference file sits beside them."""
    data = tmp_path / "demo"
    (data / "val" / "T_1").mkdir(parents=True)
    pred = {"type": "FeatureCollection", "features": [
        feat(300, status="TP", matched_ref=7, iou=0.9, best_for_refs=[1], under_seg=True, field_id=3, per_arm={"A6": {}}),
        feat(80, edge=True, status="FP", size_bin="XS", os_r=0.1, us_r=0.2)]}
    (data / "val" / "T_1" / "pred_A6.geojson").write_text(json.dumps(pred))
    (data / "val" / "T_1" / "ref.geojson").write_text(json.dumps({"features": [{"properties": {"field_id": 1}}]}))
    db = tmp_path / "db.sqlite3"
    c = sqlite3.connect(db)
    c.executescript("""
      CREATE TABLE fieldmap_exportrun (id INTEGER PRIMARY KEY, run_id TEXT, split TEXT, frozen_sha256 TEXT, manifest_sha256 TEXT, created_utc TEXT);
      CREATE TABLE fieldmap_chip (id INTEGER PRIMARY KEY, run_id INTEGER, file_id TEXT);
      CREATE TABLE fieldmap_layer (id INTEGER PRIMARY KEY, chip_id INTEGER, kind TEXT, arm TEXT, relpath TEXT);
      CREATE TABLE fieldmap_chipscore (id INTEGER PRIMARY KEY, chip_id INTEGER, arm TEXT, F1_masked REAL);
      INSERT INTO fieldmap_exportrun VALUES (1, 'val-test', 'val', 'f', 'm' , '2019-01-01');
      INSERT INTO fieldmap_chip VALUES (1, 1, 'T_1');
      INSERT INTO fieldmap_layer VALUES (1, 1, 'pred', 'A6', 'val/T_1/pred_A6.geojson');
      INSERT INTO fieldmap_layer VALUES (2, 1, 'ref', NULL, 'val/T_1/ref.geojson');
      INSERT INTO fieldmap_chipscore VALUES (1, 1, 'A6', 0.5);
    """)
    c.commit()
    c.close()
    return db, data


def test_v3_dashboard_never_opens_reference_or_masks(tmp_path, monkeypatch):
    db, data = _synthetic_world(tmp_path)
    opened, sql = [], []
    real_open, real_ro = builtins.open, common.open_ro

    def spy(file, *a, **k):
        opened.append(str(file))
        return real_open(file, *a, **k)

    def ro(path):
        conn = real_ro(path)
        conn.set_trace_callback(sql.append)
        return conn

    monkeypatch.setattr(builtins, "open", spy)
    monkeypatch.setattr(common, "open_ro", ro)
    out = tmp_path / "out"
    written = dashboard.build(db, data, out)
    monkeypatch.setattr(builtins, "open", real_open)
    assert written and opened
    for p in opened:
        assert not p.endswith("ref.geojson") and "/masks/" not in p and "data/raw" not in p, p
    assert any(p.endswith("pred_A6.geojson") for p in opened)
    assert sql and not any("chipscore" in s.lower() for s in sql)
    assert not any("'ref'" in s.lower() and "kind = 'ref'" in s.lower() for s in sql)
    text = (out / "runs" / "val-test.json").read_text()
    for banned in ("status", "matched_ref", "iou", "best_for_refs", "under_seg", "field_id", "per_arm", "os_r", "us_r", "size_bin"):
        assert banned not in text, banned
    run = json.loads(text)
    assert run["tiles"]["T_1"]["A6"]["n"] == 2 and run["manifest_sha256"] == "m" and run["kind"] == "val"


def test_dashboard_output_for_real_runs_is_consistent():
    runs = sorted((VIZ / "runs").glob("*.json"))
    if not runs:
        pytest.skip("dashboard not built")
    for f in runs:
        j = json.loads(f.read_text())
        assert j["run_id"] == f.stem and len(j["manifest_sha256"]) == 64
        for tile, arms in j["tiles"].items():
            for arm, e in arms.items():
                assert abs(sum(e["area_share"]) - 1) < 1e-3, (f.name, tile, arm)
                assert sum(e["count"]) == e["n"] and e["count"][4] == e["n_edge"]
                assert len(e["ndvi_band"]) == 3 and all(len(b) == 6 for b in e["ndvi_band"])
        if j["kind"] == "block":
            assert set(j["block"]) >= {"A6", "C6"}


@pytest.mark.skipif(not DB.exists(), reason="demo database missing")
def test_built_counts_equal_the_database_layer_counts():
    f = VIZ / "runs" / "val-5582f6e8ad5e.json"
    if not f.exists():
        pytest.skip("dashboard not built")
    conn = common.open_ro(DB)
    try:
        rows = conn.execute("SELECT c.file_id, l.arm, l.n_features FROM fieldmap_layer l JOIN fieldmap_chip c ON c.id = l.chip_id "
                            "JOIN fieldmap_exportrun r ON r.id = c.run_id WHERE r.run_id = 'val-5582f6e8ad5e' AND l.kind = 'pred'").fetchall()
    finally:
        conn.close()
    j = json.loads(f.read_text())
    assert rows
    for file_id, arm, n in rows:
        assert j["tiles"][file_id][arm]["n"] == n, (file_id, arm)


def test_regions_json_shape_and_no_scores():
    f = VIZ / "regions.json"
    if not f.exists():
        pytest.skip("dashboard not built")
    j = json.loads(f.read_text())
    keys = {r["key"] for g in j["groups"] for r in g["rows"]}
    assert {"block-fr", "block-at", "block-pk", "pk", "fr-val", "at-test"} <= keys
    def keys_of(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield k.lower()
                yield from keys_of(v)
        elif isinstance(o, list):
            for v in o:
                yield from keys_of(v)

    assert not [k for k in keys_of(j) if "f1" in k or "score" in k]
    assert j["groups"][0]["title"] == "Our 2019 composites, same recipe"
    assert [r["key"] for r in j["groups"][0]["rows"]][:3] == ["block-fr", "block-at", "block-pk"]
    for g in j["groups"]:
        for r in g["rows"]:
            assert abs(sum(r["area_share"]) - 1) < 1e-3 and len(r["season"]["median"]) == 6


def test_selection_keeps_the_newest_run_of_each_kind_and_skips_synthetic():
    rows = [(1, "block-fr-b", "unlabelled", "", "m", "2"), (2, "block-fr-a", "unlabelled", "", "m", "1"),
            (3, "syn", "synthetic", "", "m", "0"), (4, "val-new", "val", "", "m", "5"), (5, "val-old", "val", "", "m", "4")]
    assert [r[1] for r in dashboard.select_runs(rows)] == ["block-fr-b", "val-new"]
