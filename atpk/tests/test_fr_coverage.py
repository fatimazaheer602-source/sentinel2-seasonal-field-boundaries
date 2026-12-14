"""France coverage figure (design Section 10): synthetic footprints, tmp dirs, no forbidden path opened."""

import builtins
import json
import os
from pathlib import Path

import pytest

from atpk import common as C
from atpk import fr_coverage as FC


def _square_outline():
    # a box over mainland France plus a far-away "overseas" part that must be clipped (lon -53, lat 4)
    main = [[-4.0, 43.0], [7.0, 43.0], [7.0, 50.0], [-4.0, 50.0], [-4.0, 43.0]]
    guiana = [[-54.0, 3.0], [-52.0, 3.0], [-52.0, 5.0], [-54.0, 5.0], [-54.0, 3.0]]
    feat = {"type": "Feature", "properties": {"ADM0_A3": "FRA", "NAME": "France"},
            "geometry": {"type": "MultiPolygon", "coordinates": [[main], [guiana]]}}
    other = {"type": "Feature", "properties": {"ADM0_A3": "DEU"},
             "geometry": {"type": "Polygon", "coordinates": [[[8, 48], [10, 48], [10, 50], [8, 48]]]}}
    return {"type": "FeatureCollection", "features": [other, feat]}


@pytest.fixture
def tree(tmp_path):
    root = tmp_path / "proj root"
    (root / "configs").mkdir(parents=True)
    (root / "results" / "test" / "predictions").mkdir(parents=True)
    (root / "data" / "raw" / "naturalearth").mkdir(parents=True)
    val_ids = [f"FR_{i}" for i in range(3)]
    cen = {i: [3_700_000.0 + 10_000 * k, 2_700_000.0 + 5_000 * k] for k, i in enumerate(val_ids)}
    cen["FR_scored_only"] = [1.0, 1.0]  # a centre that is not an lf id: must be ignored
    (root / "configs" / "chipsets.json").write_text(json.dumps({"lf": {"ids": val_ids}, "centres": cen}))
    test_ids = [f"FR_t{i}" for i in range(2)]
    (root / "results" / "test" / "predictions" / "chips.json").write_text(json.dumps(
        {"predicted": test_ids, "centres": {i: [3_800_000.0 + 7_000 * k, 2_800_000.0] for k, i in enumerate(test_ids)},
         "exclusions": {"FR_x": "chip rule"}}))
    (root / "data" / "raw" / "naturalearth" / "fr.geojson").write_text(json.dumps(_square_outline()))
    # decoys that must never be opened
    (root / "data" / "raw" / "ai4boundaries" / "masks" / "FR").mkdir(parents=True)
    (root / "data" / "raw" / "ai4boundaries" / "masks" / "FR" / "FR_t0_S2label_10m_256.tif").write_bytes(b"x")
    (root / "results" / "test" / "read_1" / "ref_rasters").mkdir(parents=True)
    (root / "results" / "test" / "read_1" / "scores.json").write_text("{}")
    return root


def test_arithmetic_matches_decision_15():
    a = FC.arithmetic(269, 282)
    assert a["n_tiles"] == 551 and a["area_km2"] == 3611.0
    assert a["at_most_percent"] == 1.4 and abs(a["percent"] - 1.3524) < 1e-3
    assert a["matches_decision_15"]
    assert not FC.arithmetic(3, 2)["matches_decision_15"]


def test_caption_carries_fixed_sentences():
    cap = FC.caption(FC.arithmetic(269, 282))
    assert cap.startswith("Where the French numbers come from: 551 Sentinel-2 tiles of 2.56 × 2.56 km "
                          "(269 validation and 282 test tiles that passed the image-only chip rule), at most 1.4% "
                          "of France's farmland. They are the AI4Boundaries sample, whose split into validation and "
                          "test is random; results describe these tiles.")
    assert "3,611.0 km²" in cap and "random sample" not in cap


def test_figure_written_area_and_no_forbidden_open(tree, tmp_path, monkeypatch):
    opened = []
    real_open = builtins.open

    def spy(file, *a, **k):
        opened.append(os.fspath(file) if not isinstance(file, int) else file)
        return real_open(file, *a, **k)

    monkeypatch.setattr(builtins, "open", spy)
    out = tmp_path / "out dir"
    a = FC.make_figure(tree, tree / "data" / "raw" / "naturalearth" / "fr.geojson", out, expected=None)
    assert a["n_val"] == 3 and a["n_test"] == 2 and a["n_tiles"] == 5
    assert a["area_km2"] == round(5 * 6.5536, 1)
    png = (out / "fr-coverage.png").read_bytes()
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 5000
    cap = (out / "fr-coverage-caption.txt").read_text()
    assert "5 Sentinel-2 tiles" in cap
    s = [p for p in opened if isinstance(p, str)]
    inside = [p for p in s if str(tree) in p]
    assert inside, "the inputs must have been read"
    for p in inside:
        assert "masks" not in p and "ref_rasters" not in p and "read_1" not in p and "scores" not in p, p
        if "results/test" in p:
            assert p.endswith("results/test/predictions/chips.json")
    assert not any("sealed" in p for p in s)


@pytest.mark.parametrize("rel", [
    "results/test/read_1/scores.json", "results/test/test_reads.jsonl", "results/test/predictions/T/FR_t0.npz",
    "data/raw/ai4boundaries/masks/FR/FR_t0_S2label_10m_256.tif", "configs/frozen_v3.json", "results/val-full/x.json",
])
def test_forbidden_paths_refused(tree, rel):
    with pytest.raises(FC.ForbiddenCoverageRead):
        FC.read_json(tree, tree / rel)
    with pytest.raises(FC.ForbiddenCoverageRead):
        FC.check_readable(tree, C.SEALED_ROOT / "anything.json")


def test_outline_clipped_to_metropolitan_france():
    parts = FC.metropolitan_france(_square_outline())
    assert len(parts) == 1 and parts[0].bounds[0] == -4.0


def test_overlapping_ids_refused(tree):
    p = tree / "results" / "test" / "predictions" / "chips.json"
    d = json.loads(p.read_text())
    d["predicted"].append("FR_0")
    d["centres"]["FR_0"] = [1.0, 2.0]
    p.write_text(json.dumps(d))
    with pytest.raises(C.AtRefusal):
        FC.tile_centres(tree)


def test_fix10_wrong_counts_halt_and_ask_before_anything_is_written(tree, tmp_path, capsys):
    out = tmp_path / "out"
    with pytest.raises(C.AtRefusal, match="halt and ask"):
        FC.make_figure(tree, tree / "data" / "raw" / "naturalearth" / "fr.geojson", out)
    assert not out.exists()
    assert C.refuse_exit(C.AtRefusal("halt and ask")) == 2


def test_nit5_json_states_the_ceiling_rule(tree, tmp_path):
    a = FC.make_figure(tree, tree / "data" / "raw" / "naturalearth" / "fr.geojson", tmp_path / "o", expected=None)
    assert "ceiling" in a["rounding"] and "ceiling" in (tmp_path / "o" / "fr-coverage.json").read_text()
