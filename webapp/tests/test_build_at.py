"""build_at.py (the AT test demo export, R46) and the banner keys (R18). Run: python -I -B -m pytest webapp/tests
Synthetic read-1 artefacts under tmp_path; no real data, no mask."""
from __future__ import annotations

import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from fieldexport import banners, build, build_at, polygons, rasters, synthetic
from fieldseg import io, metrics
from helpers import write_nc, sha256_lines

ROOT = Path(__file__).resolve().parents[2]
FID = "SYN_0001"

# ----------------------------------------------------------------------------- R1 / R18: nothing existing changes
# banners.py as it was before the AT and Punjab keys were added (captured 2026-12-05).
ORIGINAL_BANNERS_SHA256 = "631a9e6802cf7bbfccd96083aac36c197020a63bb1320efea3ac30bb192e9123"
ORIGINAL_BANNERS_BYTES = 388
ORIGINAL_BANNERS = {
    "val": "France validation split. These are selection numbers, not results: parameters were chosen on these same chips.",
    "test": "France test split: results, read once",
    "synthetic": "Synthetic sample: not real data, not a result.",
}
PINNED = {"build.py": "b38b1aae42b6463118345948cdf0c121958c694b75e11870849898dc23305160",
          "polygons.py": "e7fc9707adcc0844488de67b37927edb13aa9ffc3a393c24aaf4c1d8439a9a91",
          "rasters.py": "5c544e57d915f1d51430ca75e61d6a8aaa1fea48e8df7fc7445f2b34534fa035"}


def test_banners_py_still_begins_with_its_original_bytes_and_keeps_every_old_key():
    data = (ROOT / "webapp" / "fieldexport" / "banners.py").read_bytes()
    assert hashlib.sha256(data[:ORIGINAL_BANNERS_BYTES]).hexdigest() == ORIGINAL_BANNERS_SHA256
    for k, v in ORIGINAL_BANNERS.items():
        assert banners.BANNERS[k] == v
    assert banners.BANNERS["test"] == "France test split: results, read once"
    assert list(banners.BANNERS)[:3] == list(ORIGINAL_BANNERS)


def test_new_banner_keys_for_the_austria_and_punjab_runs():
    assert banners.BANNERS["at-test"] == "Austria test split: results, read once; transfer and local parameters"
    assert banners.BANNERS["unlabelled"] == ("Unscored illustration: no ground truth exists for these tiles. "
                                             "Parameters frozen on France; not a result.")
    assert set(banners.BANNERS) == set(ORIGINAL_BANNERS) | {"at-test", "unlabelled"}
    assert all(len(k) <= 16 for k in banners.BANNERS)          # ExportRun.split is a CharField(16)


@pytest.mark.parametrize("name", sorted(PINNED))
def test_the_pinned_export_files_are_byte_identical(name):
    assert hashlib.sha256((ROOT / "webapp" / "fieldexport" / name).read_bytes()).hexdigest() == PINNED[name]


# ----------------------------------------------------------------------------- the synthetic read-1 tree
def _gz(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        fh.write(json.dumps(obj))


def make_root(tmp: Path, x: bool = False, rows=("R45", "R46"), states=("started", "completed"),
              read_n: int = 1, log=None) -> Path:
    root = tmp / "root"
    s = synthetic.sample_chips()[FID]
    (root / "configs" / "at").mkdir(parents=True)
    (root / "configs" / "label_touch.json").write_text(json.dumps([{"id": r} for r in rows]))
    (root / "configs" / "frozen_v3.json").write_text(json.dumps({"arms": {"A6": {}, "A1": {}}}))
    (root / "configs" / "at" / "frozen.json").write_text(json.dumps({"arms": {"A6": {}, "A1": {}}}))
    if x:
        (root / "configs" / "at" / "a6px_frozen.json").write_text(json.dumps({"arms": {}}))
    test = root / "results" / "at" / "test"
    read, preds = test / f"read_{read_n}", test / "predictions"
    t = metrics.score_chip(s["pred"], s["extent"], s["field_id"])
    refs, pr = metrics.object_tables(s["pred"], s["extent"], s["field_id"])
    freezes = {"T": "configs/frozen_v3.json", "L": "configs/at/frozen.json", "X": "configs/at/a6px_frozen.json"}
    stems = {"T": ["A6"], "L": ["A6"], "X": ["A6px", "A6px_at_T", "C6x"] if x else []}
    for k, ss in stems.items():
        if k == "X" and not x:
            continue
        for stem in ss + (["PIXEL", "ONE"] if k != "X" else []):
            (read / "tuples" / k).mkdir(parents=True, exist_ok=True)
            np.savez(read / "tuples" / k / f"{stem}.npz", chips=np.array([FID]), **{a: np.array([v]) for a, v in t.items()})
        for stem in ss:
            if stem == "A6px_at_T":
                continue                                   # no object tables for this arm, like at_read
            _gz(read / "object_tables" / k / stem / f"{FID}.json.gz", {"refs": refs, "preds": pr})
            (preds / k / stem).mkdir(parents=True, exist_ok=True)
            np.savez(preds / k / stem / f"{FID}.npz", labels=s["pred"].astype(np.int32))
        if k != "X" or x:
            info = {"predicted": [FID], "centres": {FID: [0.0, 0.0]}, "exclusions": {}, "arms": ss}
            (preds / k / "chips.json").write_text(json.dumps(info))
    (read / "ref_rasters").mkdir(parents=True)
    np.savez(read / "ref_rasters" / f"{FID}.npz", extent=s["extent"], field_id=s["field_id"])
    (read / "summary.json").write_text(json.dumps({"empty": [], "guard_failed": {}}))
    sha = lambda p: hashlib.sha256((root / p).read_bytes()).hexdigest()  # noqa: E731
    (preds / "freezes.json").write_text(json.dumps({"T": sha(freezes["T"]), "L": sha(freezes["L"]),
                                                    "X": sha(freezes["X"]) if x else None, "atpk_pins": "0" * 64}))
    for d in (read, preds):
        rels = sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256")
        (d / "MANIFEST.sha256").write_text(sha256_lines(d, rels))
    if read_n >= 2:
        (root / "docs").mkdir(exist_ok=True)
        (root / "docs" / "worklog.md").write_text("GO AT-test-read-2 (Fatimah, 2026-12-06): go\n")
    rows_log = log if log is not None else [{"read": 1, "status": st} for st in states]
    (test / "test_reads.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_log))
    img = root / "data" / "raw" / "ai4boundaries" / "images" / FID[:2]
    img.mkdir(parents=True)
    write_nc(s["chip"], img / f"{FID}_S2_10m_256.nc")
    return root


@pytest.fixture
def no_mask_no_compute(monkeypatch):
    """Call it after the synthetic tree is built: from then on the mask loader and the object-table computation raise."""
    calls = []

    def boom(*a, **k):
        calls.append(a)
        raise AssertionError("must not be called by the AT export")

    def install():
        monkeypatch.setattr(io, "load_mask", boom)
        monkeypatch.setattr(metrics, "object_tables", boom)
        return calls

    return install


# ----------------------------------------------------------------------------- the export
@pytest.mark.parametrize("x", [False, True])
def test_export_writes_the_at_run_from_read1_artefacts_only(tmp_path, no_mask_no_compute, x):
    root = make_root(tmp_path, x=x)
    calls = no_mask_no_compute()
    out = tmp_path / "out"
    assert _main(root, out) == 0
    assert calls == []
    m = json.loads((out / "demo_manifest.json").read_text())
    assert m["split"] == "at-test" and m["banner"] == banners.BANNERS["at-test"]
    assert m["label_touch_row"] == "R46" and m["run_id"].startswith("at-test-")
    expect = {"A6^T", "A6^L"} | ({"A6-px^L", "C6x^L", "A6-px^T"} if x else set())
    assert set(m["arms"]) == expect                       # PIXEL and ONE are references, not arms
    (chip,) = m["chips"]
    assert chip["file_id"] == FID and chip["scored"] and set(chip["scores"]) == expect
    assert chip["scores"]["A6^T"]["F1_masked"] == chip["scores"]["A6^L"]["F1_masked"]
    names = {lay["name"] for lay in chip["layers"]}
    assert {"pred_T_A6.geojson", "pred_L_A6.geojson", "ref.geojson", "truecolour.png"} <= names
    assert ("pred_X_A6px.geojson" in names) is x and not any("A6px_at_T" in n for n in names)   # no object table, no layer
    fc = json.loads((out / FID / "pred_T_A6.geojson").read_text())
    assert {f["properties"]["arm"] for f in fc["features"]} == {"A6^T"}
    assert {f["properties"]["split"] for f in fc["features"]} == {"at-test"}
    ref = json.loads((out / FID / "ref.geojson").read_text())
    assert set(ref["features"][0]["properties"]["per_arm"]) == {"A6^T", "A6^L"} | ({"A6-px^L", "C6x^L"} if x else set())
    for lay in chip["layers"]:                             # every listed file hashes as listed (load_demo checks this)
        assert hashlib.sha256((out / FID / lay["name"]).read_bytes()).hexdigest() == lay["sha256"]
    assert m["frozen_sha256"] == hashlib.sha256(
        "\n".join(f"{k}:{m['frozen_parts'][k] or 'none'}" for k in ("T", "L", "X")).encode()).hexdigest()


def test_the_scores_equal_the_stored_tuples_through_aggregate_metrics(tmp_path):
    root = make_root(tmp_path)
    s = synthetic.sample_chips()[FID]
    t = metrics.score_chip(s["pred"], s["extent"], s["field_id"])
    out = tmp_path / "out"
    assert _main(root, out) == 0
    got = json.loads((out / "demo_manifest.json").read_text())["chips"][0]["scores"]["A6^L"]
    assert got == build.chip_numbers(t)                    # the same numbers as build.py's chip_numbers


# ----------------------------------------------------------------------------- refusals
def _refused(root, out, capsys, text):
    assert _main(root, out) == 2
    assert text in capsys.readouterr().err
    assert not (Path(out) / "demo_manifest.json").exists()


def test_refuses_without_row_r46(tmp_path, capsys):
    root = make_root(tmp_path, rows=("R45",))
    _refused(root, tmp_path / "out", capsys, "R46")


def test_refuses_with_the_unsealed_marker(tmp_path, capsys):
    root = make_root(tmp_path)
    m = root / "results" / "test" / "read_1" / "UNSEALED"
    m.parent.mkdir(parents=True)
    m.write_text("{}")
    _refused(root, tmp_path / "out", capsys, "UNSEALED")


@pytest.mark.parametrize("states", [(), ("started",), ("started", "void")])
def test_refuses_unless_the_read_is_completed(tmp_path, capsys, states):
    root = make_root(tmp_path, states=states)
    _refused(root, tmp_path / "out", capsys, "exactly one Austrian read must be completed")


def _pin(root):
    ms = sorted((Path(root) / "results" / "at" / "test").glob("read_*/MANIFEST.sha256"))
    return hashlib.sha256(ms[0].read_bytes()).hexdigest() if ms else "0" * 64


def _main(root, out, pin=None):
    return build_at.main(["--root", str(root), "--out", str(out), "--read-manifest-sha256", pin or _pin(root)])


def _log(*pairs):
    return [{"read": n, "status": st} for n, st in pairs]


def test_builds_from_read_2_when_read_1_crashed_before_any_mask(tmp_path):
    root = make_root(tmp_path, read_n=2, log=_log((1, "started"), (2, "started"), (2, "completed")))
    assert not (root / "results" / "at" / "test" / "read_1").exists()
    out = tmp_path / "out"
    assert _main(root, out) == 0
    m = json.loads((out / "demo_manifest.json").read_text())
    read2 = root / "results" / "at" / "test" / "read_2" / "MANIFEST.sha256"
    assert m["read"] == 2 and m["read_manifest_sha256"] == hashlib.sha256(read2.read_bytes()).hexdigest()
    assert "read_1_manifest_sha256" not in m


def test_read_1_completed_is_recorded_as_read_1(tmp_path):
    root = make_root(tmp_path)
    out = tmp_path / "out"
    assert _main(root, out) == 0
    assert json.loads((out / "demo_manifest.json").read_text())["read"] == 1


@pytest.mark.parametrize("log", [_log((1, "started"), (2, "started")),
                                 _log((1, "completed"), (2, "completed")),
                                 _log((1, "started"), (2, "started"), (2, "completed"), (2, "void"))])
def test_refuses_unless_exactly_one_read_is_completed(tmp_path, capsys, log):
    root = make_root(tmp_path, read_n=2, log=log)
    _refused(root, tmp_path / "out", capsys, "exactly one Austrian read must be completed")


def test_refuses_when_the_completed_reads_directory_is_missing(tmp_path, capsys):
    root = make_root(tmp_path, read_n=2, log=_log((1, "started"), (2, "started"), (2, "completed")))
    (root / "results" / "at" / "test" / "read_2").rename(root / "results" / "at" / "test" / "read_3")
    assert _main(root, tmp_path / "out") == 2
    assert capsys.readouterr().err.startswith("refused:")


@pytest.mark.parametrize("victim", ["read_1/tuples/T/A6.npz", "read_1/ref_rasters/SYN_0001.npz",
                                    "read_1/object_tables/L/A6/SYN_0001.json.gz", "predictions/T/A6/SYN_0001.npz"])
def test_refuses_one_changed_byte(tmp_path, capsys, victim):
    root = make_root(tmp_path)
    f = root / "results" / "at" / "test" / victim
    b = bytearray(f.read_bytes())
    b[-1] ^= 1
    f.write_bytes(bytes(b))
    _refused(root, tmp_path / "out", capsys, "sha256 mismatch")


def test_refuses_when_a_freeze_file_differs_from_freezes_json(tmp_path, capsys):
    root = make_root(tmp_path)
    f = root / "configs" / "at" / "frozen.json"
    f.write_text(f.read_text() + " ")
    _refused(root, tmp_path / "out", capsys, "differs from the freeze file")


def test_refuses_a_non_empty_output_directory(tmp_path, capsys):
    root = make_root(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("x")
    _refused(root, out, capsys, "not empty")
    assert (out / "keep.txt").read_text() == "x"


def test_the_default_output_is_the_hooked_at_test_demo_directory(tmp_path):
    from atpk import common as C
    assert C.AtPaths(tmp_path).demo_at_test == tmp_path / "data" / "processed" / "demo" / "at-test"


def test_build_at_never_names_the_mask_loader_or_object_tables_computation():
    src = (ROOT / "webapp" / "fieldexport" / "build_at.py").read_text()
    code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#"))
    body = code.split('"""', 2)[2]                             # after the module docstring
    assert "load_mask(" not in body and "metrics.object_tables(" not in body and "manifest.select" not in body


# ----------------------------------------------------------------------------- review NITS 6 and 7
def test_nit6_a_chip_that_fails_the_image_load_guard_is_listed_in_the_manifest_not_in_the_summary(tmp_path):
    root = make_root(tmp_path)
    preds = root / "results" / "at" / "test" / "predictions"
    info = json.loads((preds / "T" / "chips.json").read_text())
    info["predicted"] = [FID, "SYN_0777"]                       # no image file for the second one
    (preds / "T" / "chips.json").write_text(json.dumps(info))
    rels = sorted(str(p.relative_to(preds)) for p in preds.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256")
    (preds / "MANIFEST.sha256").write_text(sha256_lines(preds, rels))
    out = tmp_path / "out"
    assert _main(root, out) == 0
    m = json.loads((out / "demo_manifest.json").read_text())
    assert set(m["not_shown"]) == {"SYN_0777"} and [c["file_id"] for c in m["chips"]] == [FID]
    assert "_not_shown" not in json.loads((root / "results" / "at" / "test" / "read_1" / "summary.json").read_text())


def test_nit7_the_size_cut_note_names_the_example_chips(tmp_path, monkeypatch):
    root = make_root(tmp_path)
    sizes = iter([build_at.SIZE_LIMIT_BYTES + 1, 1])            # over the limit once, then under it after the cut
    monkeypatch.setattr(build_at, "_dir_bytes", lambda p: next(sizes))
    out = tmp_path / "out"
    assert _main(root, out) == 0
    note = json.loads((out / "demo_manifest.json").read_text())["size_rule_2"]
    assert "first 20 of the draw order" in note and "example chips" in note


# ----------------------------------------------------------------------------- GO line and pinned manifest
_LOG2 = _log((1, "started"), (2, "started"), (2, "completed"))


def test_refuses_read_2_without_the_go_line(tmp_path, capsys):
    root = make_root(tmp_path, read_n=2, log=_LOG2)
    (root / "docs" / "worklog.md").write_text("nothing here\n")
    _refused(root, tmp_path / "out", capsys, "GO AT-test-read-2")


def test_refuses_a_manifest_that_differs_from_the_pinned_hash(tmp_path, capsys):
    root = make_root(tmp_path)
    assert _main(root, tmp_path / "out", pin="1" * 64) == 2
    assert "differs from the pinned hash" in capsys.readouterr().err


def test_refuses_without_a_pinned_hash(tmp_path, capsys):
    root = make_root(tmp_path)
    with pytest.raises(build_at.Refusal, match="pinned"):
        build_at.build(root, tmp_path / "out")


def test_the_pin_argument_is_required(tmp_path):
    root = make_root(tmp_path)
    with pytest.raises(SystemExit):
        build_at.main(["--root", str(root), "--out", str(tmp_path / "out")])
