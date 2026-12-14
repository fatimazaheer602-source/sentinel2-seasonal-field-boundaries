"""Tests for the interactive figures of /method/ (1b, 1c, 3c). Run:
.venv/bin/python -I -B -m pytest vizdata/tests -q
They read the generated interactive.json; the one test that recomputes needs the tile image and skips without it."""
import ast
import json
import re
from pathlib import Path

import numpy as np
import pytest

from vizdata import interactive_figs as I

ROOT = Path(__file__).resolve().parents[2]
VIZ = ROOT / "webapp/fieldmap/static/fieldmap/viz/method"
IJ = VIZ / "interactive/interactive.json"
IMG = ROOT / "data/raw/ai4boundaries/images/FR/FR_49917_S2_10m_256.nc"


def _j():
    if not IJ.exists():
        pytest.skip("interactive figures not built")
    return json.loads(IJ.read_text())


def test_frozen_level_is_the_exported_a6():
    j, m = _j(), json.loads((VIZ / "method.json").read_text())
    frozen = json.loads((ROOT / "configs/frozen_v3.json").read_text())["arms"]["A6"]["params"]["tau"]
    lv = j["threshold"]["levels"]
    at = [x for x in lv if x["frozen"]]
    assert len(at) == 1 and at[0]["tau"] == frozen == j["frozen"]["tau"]
    assert at[0]["tile_segments"] == m["counts"]["A6"] == 88
    assert j["crop"] == m["crop"]


def test_segment_count_never_rises_with_tau():
    lv = _j()["threshold"]["levels"]
    taus = [x["tau"] for x in lv]
    assert taus == sorted(taus) and len(set(taus)) == len(taus) and 13 <= len(taus) <= 17
    n = [x["tile_segments"] for x in lv]
    assert all(a >= b for a, b in zip(n, n[1:]))
    assert n[-1] <= 10  # a handful of segments at the high end
    assert all(x["crop_segments"] <= x["tile_segments"] for x in lv)
    for x in lv:
        assert abs(x["mean_ha"] - 655.36 / x["tile_segments"]) < 1e-3


def test_every_named_file_exists_and_sizes():
    import matplotlib.image as mi
    j = _j()
    files = [x["file"] for x in j["threshold"]["levels"]] + j["month"]["files"] + [j["month"]["overlay"]] \
        + [x["file"] for x in j["boundary"]["maps"]]
    for f in files:
        p = VIZ / f
        assert p.exists(), f
        assert mi.imread(p).shape[:2] == (384, 384), f
    assert mi.imread(VIZ / j["month"]["overlay"]).shape[2] == 4


def test_boundary_maps_share_one_scale():
    b = _j()["boundary"]
    assert [m["key"] for m in b["maps"]] == ["six"] + [f"m{i}" for i in range(6)]
    assert b["clip"] > 0 and b["colourbar"]["max"] == b["clip"]
    for m in b["maps"]:
        assert 0 <= m["median"] <= m["p90"]


def test_json_has_no_score_words_or_dates():
    t = IJ.read_text() if IJ.exists() else pytest.skip("not built")
    assert not re.search(r"f1|iou|precision|recall|score", t, re.I)
    assert not re.search(r"20(2\d)-\d\d-\d\d", t)


def test_generator_never_names_a_label_mask_or_score_path():
    src = (ROOT / "vizdata/interactive_figs.py").read_text()
    tree = ast.parse(src)
    doc_ids = {id(n.body[0].value) for n in ast.walk(tree)
               if isinstance(n, (ast.Module, ast.FunctionDef)) and n.body and isinstance(n.body[0], ast.Expr)
               and isinstance(n.body[0].value, ast.Constant) and isinstance(n.body[0].value.value, str)}
    bad = re.compile(r"mask|extent|ref_raster|sealed|results/|tables|summary|dryrun|rehearsal|/test|/val/|label|reference", re.I)
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_ids:
            assert not bad.search(n.value), n.value
    imports = {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert not {"cews", "trackb", "evaluate"} & imports


def test_edge_strength_and_partition_helpers():
    f = np.zeros((4, 4, 2))
    f[:, 2:, 0] = 3.0
    f[:, 2:, 1] = 4.0  # a vertical step of distance 5 between columns 1 and 2
    s = I.edge_strength(f)
    assert s[:, 1].min() == s[:, 2].max() == 5.0 and s[:, 0].max() == 0 and s[:, 3].max() == 0
    a = np.array([[1, 1, 2], [1, 3, 2]])
    assert I.same_partition(a, a * 7)
    assert not I.same_partition(a, np.array([[1, 1, 2], [1, 1, 2]]))
    assert I.tau_grid(0.68)[0] == 0.02 and 0.68 in I.tau_grid(0.68)


def test_replay_at_frozen_tau_is_the_exported_partition():
    if not IMG.exists():
        pytest.skip("raw image missing")
    from fieldseg import features, io, track_a
    from fieldseg import select as S
    j = _j()
    stack = features.ndvi_stack(io.load_chip(IMG))
    f6 = S.ChipData(stack).f("six")
    fr = j["frozen"]
    ref = track_a.segment_track_a(f6, fr["N"], fr["m0"], fr["tau"])
    log = track_a.merge_log(f6, track_a.superpixels(f6, fr["N"], fr["m0"]))
    taus = [x["tau"] for x in j["threshold"]["levels"]]
    L = track_a.replay(log, taus)
    assert I.same_partition(L[j["frozen"]["level"]], ref)
    assert [int(len(np.unique(x))) for x in L] == [x["tile_segments"] for x in j["threshold"]["levels"]]
