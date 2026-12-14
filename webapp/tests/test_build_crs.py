"""build_crs.py: the Punjab (UTM 43N) display export. Synthetic PK chips and predictions under tmp_path; no real data."""
from __future__ import annotations

import dataclasses
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
from pyproj import CRS

from fieldexport import banners, build_crs, polygons, synthetic
from fieldseg import io, metrics
from helpers import sha256_lines, write_nc

ROOT = Path(__file__).resolve().parents[2]
NAMES = ["PK_01", "PK_02"]
X0, Y0 = 500000.0, 3000000.0          # upper-left corner of PK_01 (UTM 43N): easting 500000 is the central meridian, lon 75


def make_root(tmp: Path, *, extra_info=None) -> Path:
    root = tmp / "root"
    (root / "configs").mkdir(parents=True)
    (root / "configs" / "frozen_v3.json").write_text(json.dumps({"arms": {"A6": {}, "C6": {}}}))
    sha_v3 = hashlib.sha256((root / "configs" / "frozen_v3.json").read_bytes()).hexdigest()
    s = synthetic.sample_chips()["SYN_0001"]
    wkt = CRS.from_epsg(32643).to_wkt()
    imgs = root / "data" / "interim" / "punjab" / "images" / "PK"
    pred = root / "results" / "pk" / "predictions"
    j = np.arange(256, dtype=np.float64)
    for k, name in enumerate(NAMES):
        chip = dataclasses.replace(s["chip"], file_id=name, x=X0 + 5.0 + 2560.0 * k + 10.0 * j, y=Y0 - 5.0 - 10.0 * j, crs_wkt=wkt)
        imgs.mkdir(parents=True, exist_ok=True)
        write_nc(chip, imgs / f"{name}_S2_10m_256.nc")
        for arm in ("A6", "C6"):
            (pred / arm).mkdir(parents=True, exist_ok=True)
            np.savez(pred / arm / f"{name}.npz", labels=s["pred"].astype(np.int32))
    info = {"run_id": f"pk-unscored-{sha_v3[:12]}", "split": "unlabelled", "status": "none", "frozen_v3_sha256": sha_v3,
            "arms_shown": ["A6", "C6"], "chips": NAMES, "crs": "EPSG:32643", "caption": build_crs.CAPTION,
            "banner": banners.BANNERS["unlabelled"], "attribution": "Contains modified Copernicus Sentinel-2 data (2019)",
            "tile_rule_sha256": None}
    info.update(extra_info or {})
    (pred / "run_info.json").write_text(json.dumps(info))
    (pred / "chips.json").write_text(json.dumps({"predicted": NAMES, "centres": {}, "exclusions": {}, "arms": ["A6", "C6"]}))
    rels = sorted(str(p.relative_to(pred)) for p in pred.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256")
    (pred / "MANIFEST.sha256").write_text(sha256_lines(pred, rels))
    return root


def run(root, out, capsys=None):
    return build_crs.main(["--root", str(root), "--out", str(out)])


# ----------------------------------------------------------------------------- reprojection
def test_a_known_utm43n_corner_lands_at_its_known_lon_lat(tmp_path):
    crs = CRS.from_epsg(32643)
    # easting 500000 is the central meridian: lon is exactly 75; the latitude is pyproj's inverse of (500000, 3000000)
    ring = __import__("shapely").Polygon([(X0, Y0), (X0, Y0 - 10), (X0 + 10, Y0 - 10), (X0 + 10, Y0)])
    (g,) = build_crs.to_wgs84([ring], crs)
    lon, lat = g.exterior.coords[0]
    assert abs(lon - 75.0) < 1e-6 and abs(lat - 27.1224696415507) < 1e-6
    x = X0 + 5.0 + 10.0 * np.arange(256)
    y = Y0 - 5.0 - 10.0 * np.arange(256)
    fp, bbox = build_crs.footprint(x, y, crs)
    assert abs(bbox[0] - 75.0) < 1e-6 and abs(bbox[3] - 27.1224696415507) < 1e-6    # west edge, north edge of the chip
    assert fp["coordinates"][0][0] == fp["coordinates"][0][-1]


def test_the_france_transformer_would_be_wrong_here(tmp_path):
    ring = __import__("shapely").Polygon([(X0, Y0), (X0, Y0 - 10), (X0 + 10, Y0 - 10)])
    (wrong,) = polygons.to_wgs84([ring])                    # EPSG:3035 reading of the same numbers
    (right,) = build_crs.to_wgs84([ring], CRS.from_epsg(32643))
    assert abs(wrong.exterior.coords[0][0] - right.exterior.coords[0][0]) > 1.0


def test_rasters_warp_from_the_chip_crs_with_overlay_bounds_in_lon_lat(tmp_path):
    x = X0 + 5.0 + 10.0 * np.arange(256)
    y = Y0 - 5.0 - 10.0 * np.arange(256)
    b = build_crs.warp_png(np.full((256, 256), 0.5), x, y, CRS.from_epsg(32643), cmap="viridis", vmin=-0.2, vmax=1.0,
                           out=tmp_path / "a.png")
    west, south, east, north = b
    assert 74.99 < west <= 75.0 and 27.12 <= north < 27.13 and east > west and south < north


# ----------------------------------------------------------------------------- the export
def test_export_writes_an_unscored_run_in_the_load_demo_schema(tmp_path):
    root = make_root(tmp_path)
    out = tmp_path / "out"
    assert run(root, out) == 0
    m = json.loads((out / "demo_manifest.json").read_text())
    assert m["split"] == "unlabelled" and m["banner"] == banners.BANNERS["unlabelled"]
    assert m["run_id"].startswith("pk-unscored-") and m["caption"] == build_crs.CAPTION and m["status"] == "none"
    assert m["arms"] == ["A6", "C6"] and [c["file_id"] for c in m["chips"]] == NAMES
    for need in ("frozen_sha256", "code_sha256", "created_utc"):
        assert m[need]
    for c in m["chips"]:
        assert c["labelled"] is False and c["scored"] is False and c["scores"] == {}          # no ChipScore row can exist
        assert not any(l["kind"] == "ref" for l in c["layers"])                                 # no reference layer
        assert {l["kind"] for l in c["layers"]} == {"pred", "ndvi", "truecolour"}
        assert len([l for l in c["layers"] if l["kind"] == "ndvi"]) == 6
        for lay in c["layers"]:
            assert hashlib.sha256((out / c["file_id"] / lay["name"]).read_bytes()).hexdigest() == lay["sha256"]
    c0 = m["chips"][0]
    assert abs(c0["bbox_wgs84"][0] - 75.0) < 1e-6                                             # UTM 43N, not EPSG:3035
    fc = json.loads((out / "PK_01" / "pred_A6.geojson").read_text())
    props = [f["properties"] for f in fc["features"]]
    assert props and {p["status"] for p in props} == {"none"} and {p["split"] for p in props} == {"unlabelled"}
    assert {p["iou"] for p in props} == {None} and {p["matched_ref"] for p in props} == {None}
    lon, lat = fc["features"][0]["geometry"]["coordinates"][0][0]
    assert 75.0 - 1e-6 <= lon < 75.03 and 27.09 < lat < 27.13


def test_export_opens_no_mask_and_computes_no_score(tmp_path, monkeypatch):
    root = make_root(tmp_path)

    def boom(*a, **k):
        raise AssertionError("not allowed in the Punjab export")

    monkeypatch.setattr(io, "load_mask", boom)
    monkeypatch.setattr(metrics, "object_tables", boom)
    monkeypatch.setattr(metrics, "score_chip", boom)
    assert run(root, tmp_path / "out") == 0
    src = (ROOT / "webapp" / "fieldexport" / "build_crs.py").read_text().split('"""', 2)[2]
    assert "load_mask(" not in src and "score_chip(" not in src and "object_tables(" not in src


def test_the_fixed_caption_is_the_one_the_pk_agent_writes():
    from atpk import pk_predict
    assert build_crs.CAPTION == pk_predict.CAPTION and banners.BANNERS["unlabelled"] == pk_predict.BANNER


# ----------------------------------------------------------------------------- refusals
def _refused(root, out, capsys, text):
    assert run(root, out) == 2
    assert text in capsys.readouterr().err
    assert not (Path(out) / "demo_manifest.json").exists()


def test_refuses_with_the_unsealed_marker(tmp_path, capsys):
    root = make_root(tmp_path)
    m = root / "results" / "test" / "read_1" / "UNSEALED"
    m.parent.mkdir(parents=True)
    m.write_text("{}")
    _refused(root, tmp_path / "out", capsys, "UNSEALED")


@pytest.mark.parametrize("victim", ["A6/PK_01.npz", "C6/PK_02.npz", "run_info.json", "chips.json"])
def test_refuses_one_changed_prediction_byte(tmp_path, capsys, victim):
    root = make_root(tmp_path)
    f = root / "results" / "pk" / "predictions" / victim
    b = bytearray(f.read_bytes())
    b[-1] ^= 1
    f.write_bytes(bytes(b))
    _refused(root, tmp_path / "out", capsys, "sha256 mismatch")


def test_refuses_a_missing_manifest(tmp_path, capsys):
    root = make_root(tmp_path)
    (root / "results" / "pk" / "predictions" / "MANIFEST.sha256").unlink()
    _refused(root, tmp_path / "out", capsys, "MANIFEST.sha256")


@pytest.mark.parametrize("change", [{"split": "val"}, {"status": "TP"}, {"banner": "x"}, {"caption": "short"},
                                    {"run_id": "pk-unscored-000000000000"}])
def test_refuses_a_run_info_that_is_not_the_fixed_unscored_run(tmp_path, capsys, change):
    root = make_root(tmp_path, extra_info=change)
    _refused(root, tmp_path / "out", capsys, "run_info.json")


def test_refuses_a_non_empty_output_directory(tmp_path, capsys):
    root = make_root(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("x")
    _refused(root, out, capsys, "not empty")
    assert (out / "keep.txt").read_text() == "x"


def test_no_label_touch_row_is_needed_because_no_label_exists(tmp_path):
    root = make_root(tmp_path)
    assert not (root / "configs" / "label_touch.json").exists()
    assert run(root, tmp_path / "out") == 0
