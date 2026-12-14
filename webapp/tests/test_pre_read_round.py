"""Pre-read round: the demo size cap is 300,000,000 bytes (decimal, spec 14.2) and the manifest carries the frozen
arm display names (S8) while file names keep their stems. Synthetic data in a temporary directory only."""
from __future__ import annotations

import json

import numpy as np
import pytest

from fieldexport import build, synthetic
from fieldseg import metrics
from helpers import write_nc
from test_fix_round_m1 import _v2_chipsets, _write_mask

ARMS = {"A6": "A6", "A6LF": "A6-LF", "KM_at_base": "KM@base"}  # stem -> display name of the spec


def _setup(tmp_path, monkeypatch, stems=("A6",)):
    monkeypatch.setattr(build, "_verify_frozen", lambda root, p: {"code_sha256": "f" * 64})
    s = synthetic.sample_chips()
    images, masks, preds, tuples = (tmp_path / d for d in ("images", "masks", "preds", "tuples"))
    for d in (images, masks, tuples):
        d.mkdir(parents=True)
    for stem in stems:
        (preds / stem).mkdir(parents=True)
    for fid, c in s.items():
        write_nc(c["chip"], images / f"{fid}_S2_10m_256.nc")
        for stem in stems:
            np.savez(preds / stem / f"{fid}.npz", labels=c["pred"].astype(np.int32))
    write_nc(synthetic.make_chip("SYN_0003", s["SYN_0002"]["stack"], s["SYN_0002"]["chip"].x + 8000.0, s["SYN_0002"]["chip"].y), images / "SYN_0003_S2_10m_256.nc")
    c1 = s["SYN_0001"]
    _write_mask(masks / "SYN_0001_S2label_10m_256.tif", c1["chip"], c1["extent"], c1["field_id"])
    t = metrics.score_chip(c1["pred"], c1["extent"], c1["field_id"])
    for stem in stems:
        np.savez(tuples / f"{stem}.npz", chips=np.array(["SYN_0001"]), **{k: np.array([v]) for k, v in t.items()})
    cs = tmp_path / "chipsets.json"
    _v2_chipsets(cs)
    frozen = tmp_path / "frozen.json"
    frozen.write_text(json.dumps({"arms": {ARMS[st]: {} for st in stems}}))
    out = tmp_path / "out"
    argv = ["--split", "val", "--frozen", str(frozen), "--predictions", str(preds), "--tuples", str(tuples),
            "--images-dir", str(images), "--masks-dir", str(masks), "--chipsets", str(cs), "--out", str(out)]
    return argv, out


def _seq(monkeypatch, values):
    it = iter(values)
    last = {"v": values[-1]}

    def fake(_p):
        try:
            last["v"] = next(it)
        except StopIteration:
            pass
        return last["v"]

    monkeypatch.setattr(build, "_dir_bytes", fake)


def test_the_size_cap_is_decimal_300_mb():
    assert build.SIZE_LIMIT_BYTES == 300_000_000


@pytest.mark.parametrize("measured,rule2,rc", [(299_999_999, False, 0), (300_000_000, False, 0), (300_000_001, True, 0)])
def test_size_rule_2_fires_above_the_decimal_cap(tmp_path, monkeypatch, measured, rule2, rc):
    argv, out = _setup(tmp_path, monkeypatch)
    _seq(monkeypatch, [measured, 100])
    assert build.main(argv) == rc
    m = json.loads((out / "demo_manifest.json").read_text())
    assert ("size_rule_2" in m) is rule2


def test_size_rule_3_halts_when_still_over_the_decimal_cap(tmp_path, monkeypatch):
    argv, out = _setup(tmp_path, monkeypatch)
    _seq(monkeypatch, [300_000_001, 300_000_001])
    assert build.main(argv) == 2
    assert not (out / "demo_manifest.json").exists()


def test_S8_manifest_and_layers_carry_the_display_arm_names(tmp_path, monkeypatch):
    argv, out = _setup(tmp_path, monkeypatch, stems=tuple(ARMS))
    assert build.main(argv) == 0
    m = json.loads((out / "demo_manifest.json").read_text())
    names = {"A6", "A6-LF", "KM@base"}
    assert m["arms"] == sorted(names)
    seen_pred = set()
    for c in m["chips"]:
        assert set(c["scores"]) <= names
        for lay in c["layers"]:
            if lay["kind"] == "pred":
                seen_pred.add(lay["arm"])
                stem = {v: k for k, v in ARMS.items()}[lay["arm"]]
                assert lay["name"] == f"pred_{stem}.geojson" and (out / c["file_id"] / lay["name"]).is_file()  # stems stay in file names
            else:
                assert lay["arm"] is None
    assert seen_pred == names
    c1 = next(c for c in m["chips"] if c["file_id"] == "SYN_0001")
    assert set(c1["scores"]) == names
    fc = json.loads((out / "SYN_0001" / "pred_A6LF.geojson").read_text())
    assert {f["properties"]["arm"] for f in fc["features"]} == {"A6-LF"}
    ref = json.loads((out / "SYN_0001" / "ref.geojson").read_text())
    assert set(ref["features"][0]["properties"]["per_arm"]) == names


def test_S8_an_arm_not_in_the_freeze_keeps_its_stem(tmp_path, monkeypatch):
    argv, out = _setup(tmp_path, monkeypatch)
    (tmp_path / "frozen.json").write_text("{}")
    assert build.main(argv) == 0
    assert json.loads((out / "demo_manifest.json").read_text())["arms"] == ["A6"]
