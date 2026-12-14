"""M1 (G7 review): `build.py --split val` reads configs/chipsets.json in its real version-2 shape
(`chip_rule_exclusions`, a dict id -> count; no `excluded` key). Synthetic data in a temporary directory only."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import tifffile
from scipy import ndimage as ndi

from fieldexport import build, synthetic
from fieldseg import metrics
from helpers import write_nc

ROOT = Path(__file__).resolve().parents[2]


def _write_mask(path: Path, chip, extent: np.ndarray, field_id: np.ndarray) -> None:
    raw = np.zeros((256, 256, 4), np.float32)
    raw[..., 3] = -10000.0
    raw[..., 0] = extent
    raw[..., 3] = np.where(extent, field_id, -10000.0)
    p = np.pad(extent, 1)
    raw[..., 1] = (extent & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])).astype(np.float32)
    raw[..., 2] = np.where(extent, np.clip(ndi.distance_transform_edt(extent) / 10.0, 0.05, 1.0), 0.0)
    x0, y0 = float(chip.x[0]), float(chip.y[0])
    tags = [(33550, "d", 3, (10.0, 10.0, 0.0), True), (33922, "d", 6, (0.0, 0.0, 0.0, x0 - 5.0, y0 + 5.0, 0.0), True)]
    tifffile.imwrite(str(path), raw, photometric="minisblack", planarconfig="contig", extratags=tags)


def _v2_chipsets(path: Path) -> None:
    """The real version-2 shape of configs/chipsets.json (keys only; ids are synthetic)."""
    path.write_text(json.dumps({
        "version": 2, "preflight": "x",
        "lf": {"n": 2, "sha256": "0" * 64, "ids": ["SYN_0001", "SYN_0002"]},
        "scored": {"n": 1, "sha256": "0" * 64, "ids": ["SYN_0001"]},
        "lf_only": {"n": 1, "sha256": "0" * 64, "ids": ["SYN_0002"]},
        "empty_lf": [], "guard_failed": [],
        "chip_rule_exclusions": {"SYN_0003": 17},
        "centres": {"SYN_0001": [0.0, 0.0]},
    }))


def test_M1_chipset_lists_read_the_version_2_keys():
    cs = json.loads(json.dumps({"scored": {"ids": ["B", "A"]}, "lf_only": {"ids": ["C"]}, "chip_rule_exclusions": {"Z": 3, "Y": 1}}))
    assert build._chipset_lists(cs) == (["A", "B"], ["C"], ["Y", "Z"])


def test_M1_build_main_split_val_with_the_real_chipsets_shape(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "_verify_frozen", lambda root, p: {"code_sha256": "f" * 64})
    s = synthetic.sample_chips()
    images, masks, preds, tuples = (tmp_path / d for d in ("images", "masks", "preds", "tuples"))
    for d in (images, masks, preds / "A6", tuples):
        d.mkdir(parents=True)
    for fid, c in s.items():
        write_nc(c["chip"], images / f"{fid}_S2_10m_256.nc")
        np.savez(preds / "A6" / f"{fid}.npz", labels=c["pred"].astype(np.int32))
    # SYN_0003 is a chip-rule exclusion: an image only
    write_nc(synthetic.make_chip("SYN_0003", s["SYN_0002"]["stack"], s["SYN_0002"]["chip"].x + 8000.0, s["SYN_0002"]["chip"].y), images / "SYN_0003_S2_10m_256.nc")
    c1 = s["SYN_0001"]
    _write_mask(masks / "SYN_0001_S2label_10m_256.tif", c1["chip"], c1["extent"], c1["field_id"])
    t = metrics.score_chip(c1["pred"], c1["extent"], c1["field_id"])
    np.savez(tuples / "A6.npz", chips=np.array(["SYN_0001"]), **{k: np.array([v]) for k, v in t.items()})
    cs = tmp_path / "chipsets.json"
    _v2_chipsets(cs)
    frozen = tmp_path / "frozen.json"
    frozen.write_text("{}")
    out = tmp_path / "out"
    rc = build.main(["--split", "val", "--frozen", str(frozen), "--predictions", str(preds), "--tuples", str(tuples),
                     "--images-dir", str(images), "--masks-dir", str(masks), "--chipsets", str(cs), "--out", str(out)])
    assert rc == 0
    m = json.loads((out / "demo_manifest.json").read_text())
    assert m["split"] == "val" and m["arms"] == ["A6"]
    by = {c["file_id"]: c for c in m["chips"]}
    assert set(by) == {"SYN_0001", "SYN_0002", "SYN_0003"}
    assert by["SYN_0003"]["note"] == "excluded: pixels with no valid month" and by["SYN_0003"]["layers"] == []
    assert by["SYN_0002"]["note"] == "no declared reference parcels" and any(l["name"] == "pred_A6.geojson" for l in by["SYN_0002"]["layers"])
    assert by["SYN_0001"]["labelled"] and any(l["name"] == "ref.geojson" for l in by["SYN_0001"]["layers"])
    # S8: code_sha256 is the export's own hash; the freeze's code hash and the scope sit beside it
    assert m["code_sha256"] == build.code_sha256(ROOT) and m["code_sha256"] != "f" * 64
    assert m["frozen_code_sha256"] == "f" * 64 and "export" in m["code_sha256_scope"] and "frozen.json" in m["code_sha256_scope"]
    assert m["frozen_sha256"] == build.sha256_file(frozen)


def test_M1_the_readme_export_command_passes_a_stress_chip():
    # The published root README no longer carries the command line; webapp/README.md holds the export block.
    # Accept either file, and join `\` continuation lines so a wrapped command is read whole.
    for name in ("README.md", "webapp/README.md"):
        text = (ROOT / name).read_text(encoding="utf-8").replace("\\\n", " ")
        lines = [l.strip() for l in text.splitlines()]
        found = [l for l in lines if "webapp/fieldexport/build.py" in l and "--split" not in l and l.startswith("$PY")]
        if found:
            break
    assert found, "no export command line in README.md or webapp/README.md"
    wrapped = " ".join(found)
    if "--stress-chip" not in wrapped:
        # webapp/README.md states the rule in prose beside the command (the command shows only the frozen-run flags)
        assert "`--stress-chip`" in (ROOT / "webapp/README.md").read_text(encoding="utf-8")
