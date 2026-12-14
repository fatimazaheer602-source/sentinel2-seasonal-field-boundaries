"""Tests for vizdata (spec D.3: V1, V2, V4, V5, V7, V8, V9, V10, V12). Run:
.venv/bin/python -I -B -m pytest vizdata/tests -q"""
import copy
import json
import re
from pathlib import Path

import numpy as np
import pytest

from vizdata import common, method_figs, results_figs

ROOT = Path(__file__).resolve().parents[2]
VIZ = ROOT / "webapp/fieldmap/static/fieldmap/viz"
FR = ROOT / "results/test/read_1/tables.json"
AT = ROOT / "results/at/test/read_2/tables.json"
ATS = ROOT / "results/at/test/read_2/summary.json"
IMG = ROOT / "data/raw/ai4boundaries/images/FR"


def test_v1_pred_props_whitelist():
    feat = {"properties": {"chip_id": "FR_1", "arm": "A6", "label": 3, "area_px": 10, "area_ha": 0.1, "touches_frame": False,
                           "ndvi_mean": [0.1] * 6, "status": "TP", "matched_ref": 4, "iou": 0.8, "best_for_refs": [1],
                           "under_seg": True, "field_id": 9, "per_arm": {}}}
    out = common.pred_props(feat)
    assert set(out) == set(common.PRED_KEYS) and len(out) == 7


def _all_keys(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from _all_keys(v)
    elif isinstance(o, list):
        for v in o:
            yield from _all_keys(v)


def test_v2_no_label_keys_in_any_output():
    banned = {"status", "matched_ref", "iou", "best_for_refs", "under_seg", "field_id", "per_arm", "os_r", "us_r", "size_bin"}
    files = list(VIZ.rglob("*.json"))
    assert files
    for f in files:
        assert not banned & set(_all_keys(json.loads(f.read_text()))), f.name


def _sources():
    if not (FR.exists() and AT.exists() and ATS.exists()):
        pytest.skip("test tables missing")
    return json.loads(FR.read_text()), json.loads(AT.read_text()), json.loads(ATS.read_text())


def test_v4_results_copy_only_whitelisted_paths():
    fr, at, ats = _sources()
    fr, at = copy.deepcopy(fr), copy.deepcopy(at)
    fr["descriptive"] = {"x": 0.876543}
    fr["extra_rows"] = [0.987654]
    at["extra_rows"] = [{"id": "D-VALTEST", "value": 0.2077}]
    at["descriptive"] = {"x": 0.876543}
    at["items"]["X"] = {"sentinel": 0.555111}
    at["sentences"] = ["0.987654"]
    out = json.dumps(results_figs.extract(fr, at, ats))
    for bad in ("0.987654", "0.876543", "0.555111", "0.2077"):
        assert bad not in out
    assert "extra_rows" not in out and "sentences" not in out and "descriptive" not in out


def test_v5_every_masked_has_unmasked():
    fr, at, ats = _sources()
    res = results_figs.extract(fr, at, ats)
    for arm, d in res["fr"]["arms"].items():
        assert len(d["masked"]) == 3 and len(d["unmasked"]) == 3, arm
    h = res["fr"]["h1"]
    for k in ("tile", "block"):
        assert k + "_masked" in h and k + "_unmasked" in h
    for tag in ("T", "L"):
        for k in ("tile", "block"):
            assert k + "_masked" in res["at"]["h1"][tag] and k + "_unmasked" in res["at"]["h1"][tag]


def test_results_json_is_pinned_to_its_sources():
    if not (VIZ / "method/results.json").exists():
        pytest.skip("not built")
    res = json.loads((VIZ / "method/results.json").read_text())
    assert res["src_sha256"]["fr"] == common.sha256_file(FR)
    assert res["src_sha256"]["at"] == common.sha256_file(AT)
    assert res["fr"]["n_tiles"] == 269 and res["at"]["n_tiles"] == 280
    assert [f["stages"][-1]["n"] for f in res["funnel"]] == [269, 255, 280]


def test_v9_no_dates_names_timestamps():
    for f in VIZ.rglob("*.json"):
        t = f.read_text()
        assert not re.search(r"20(2\d)-\d\d-\d\d", t), f.name
        assert "fatimah" not in t.lower()
        assert "generated" not in set(_all_keys(json.loads(t)))


def test_v10_png_sizes_and_budget():
    import matplotlib.image as mi
    d = VIZ / "method"
    if not (d / "a6_full.png").exists():
        pytest.skip("not built")
    for n in ("a1_full", "a6_full", "c6_full"):
        assert mi.imread(d / (n + ".png")).shape[:2] == (512, 512)
    for f in d.glob("strip_*.png"):
        assert mi.imread(f).shape[:2] == (384, 384), f.name
    total = sum(p.stat().st_size for p in VIZ.rglob("*") if p.is_file())
    assert total < 6 * 1024 * 1024


def test_v12_pair_rule_on_synthetic():
    # three segments in a row: 1 | 2 | 3 ; 1 and 2 are alike in month 4, differ early; 3 differs in July
    L = np.zeros((40, 60), int)
    L[:, :20], L[:, 20:40], L[:, 40:] = 1, 2, 3
    st = np.zeros((6, 40, 60))
    rng = np.random.default_rng(0)
    st += rng.normal(0, 0.02, st.shape)
    st[:, :, :20] += 0.8
    st[:, :, 20:40] += np.array([0.3, 0.45, 0.6, 0.75, 0.8, 0.8])[:, None, None]
    st[:, :, 40:] += 0.2
    A1 = np.ones_like(L)
    A1[:, 40:] = 2
    score, a, b = method_figs.best_pair("T", st, L, A1)
    assert (a, b) == (1, 2) and score > 3
    # a tie goes to the lower id: identical copy of the pair returns the same pair
    assert method_figs.best_pair("T", st, L, A1)[1:] == (1, 2)


def test_merge_curve_counts():
    w = np.array([0.1, 0.05, 0.3, 0.9, 0.2])  # 6 superpixels
    mc = method_figs.merge_curve(w, 6, 0.5)
    assert mc["k_stop"] == 3 and mc["segments_at_stop"] == 3
    assert mc["cost_last_done"] == 0.3 and mc["cost_first_not_done"] == 0.9
    assert mc["n_decreases"] == 2


def _have_raw(*ids):
    return all((IMG / f"{i}_S2_10m_256.nc").exists() for i in ids)


def test_v7_pipeline_tile_reproduces_export():
    if not _have_raw("FR_49917"):
        pytest.skip("raw image missing")
    from fieldseg import features, io, track_a, cews
    from fieldseg import select as S
    fz = json.loads((ROOT / "configs/frozen_v3.json").read_text())["arms"]
    chip = io.load_chip(IMG / "FR_49917_S2_10m_256.nc")
    stack = features.ndvi_stack(chip)
    d = S.ChipData(stack)
    A6 = track_a.segment_track_a(d.f("six"), fz["A6"]["params"]["N"], fz["A6"]["params"]["m0"], fz["A6"]["params"]["tau"])
    p = fz["A1"]["params"]
    A1 = track_a.segment_track_a(d.f("month", p["month"]), p["N"], p["m0"], p["tau"])
    c = fz["C6"]["params"]
    C6 = cews.segment_c6(stack, c["sigma_c"], c["q_hi"], c["sigma_g"], c["k"])
    con = common.open_ro(ROOT / "webapp/db.sqlite3")
    rows = dict(con.execute("select l.arm, l.n_features from fieldmap_layer l join fieldmap_chip c on c.id=l.chip_id where "
                            "c.file_id='FR_49917' and l.kind='pred' and l.arm in ('A6','A1','C6')").fetchall())
    con.close()
    assert (int(A6.max()), int(A1.max()), int(C6.max())) == (88, 95, 210) == (rows["A6"], rows["A1"], rows["C6"])
    cnt, mean, sd = method_figs.segment_stats(stack, A6)
    assert abs(mean[18, 0] - 0.838) < 1e-3 and abs(mean[50, 0] - 0.521) < 1e-3 and int(cnt[18]) == 1633 and int(cnt[50]) == 1998
    mode = method_figs.modal_label(A6, A1, 88)
    assert mode[18] == mode[50] == 54
    assert ((A6 == 50) & (A1 == 54)).sum() / cnt[50] >= 0.94


def test_v8_worked_merge_matches_values_json():
    if not _have_raw("FR_69573"):
        pytest.skip("raw image missing")
    from fieldseg import features, io, track_a
    from fieldseg import select as S
    vals = json.loads((ROOT / "docs/worked-maths/values.json").read_text())["d"]["intermediates"]
    lf = json.loads((ROOT / "configs/frozen_v3.json").read_text())["arms"]["A6-LF"]["params"]
    stack = features.ndvi_stack(io.load_chip(IMG / "FR_69573_S2_10m_256.nc"))
    f = S.ChipData(stack).f("six")
    log = track_a.merge_log(f, track_a.superpixels(f, lf["N"], lf["m0"]))
    mc = method_figs.merge_curve(log.weight, int(log.S.max()), lf["tau"])
    assert (mc["K"], mc["k_stop"], mc["segments_at_stop"]) == (vals["K"], vals["k_tau"], 81) == (2583, 2503, 81)
