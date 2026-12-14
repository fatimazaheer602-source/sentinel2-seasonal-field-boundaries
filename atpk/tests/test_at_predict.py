"""atpk/at_predict.py: image-only prediction, freezes.json / structure.json / h_pred, refusals, rehearsal id guard.
Synthetic chips under tmp_path; the frozen segmentation and the A6-px hook are stubbed."""

import json

import numpy as np
import pytest

from atpk import at_predict as PR
from atpk import common as C
from atpk.tests.conftest import WKT_OTHER, write_chip, write_mask
from fieldseg import frozen_run, manifest as M


def _root_with_chips(fake_root, ids=("AT_0001", "AT_0002"), **kw):
    P = C.AtPaths(fake_root)
    for i in ids:
        write_chip(P.img(i), **kw)
    return P


def _freezes(root, x=False):
    P = C.AtPaths(root)
    for f, arms in ((P.freeze_t, ["A1", "A6"]), (P.freeze_l, ["A1", "A6", "C6"])):
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"arms": {a: {"params": {}} for a in arms}}))
    P.pins.write_text("{}")
    if x:
        P.freeze_x.write_text(json.dumps({"arms": {}}))
    return P


def fake_predict_split(chips, out_dir, frozen, workers):
    out_dir.mkdir(parents=True, exist_ok=True)
    for fid, _ in chips:
        for a in frozen["arms"]:
            (out_dir / a).mkdir(exist_ok=True)
            np.savez(out_dir / a / f"{fid}.npz", labels=np.ones((256, 256), np.int32))
    info = {"predicted": [f for f, _ in chips], "centres": {f: [4_301_285.0 + 100 * k, 2_798_725.0] for k, (f, _) in enumerate(chips)},
            "exclusions": {}, "arms": sorted(frozen["arms"])}
    (out_dir / "chips.json").write_text(json.dumps(info))
    return frozen_run.write_manifest(out_dir)


# ----------------------------------------------------------------------------- screening
def test_prescreen_splits_ok_chip_rule_load_guard_and_crs(chip_files, tmp_path):
    write_chip(chip_files / "AT_0005_S2_10m_256.nc", wkt=WKT_OTHER)
    chips = [(p.name[:7], p) for p in sorted(chip_files.glob("*.nc"))]
    ok, excl = PR.prescreen(chips)
    assert [f for f, _ in ok] == ["AT_0001", "AT_0002"]
    assert excl["AT_0003"].startswith("chip rule")
    assert excl["AT_0004"].startswith("load guard")
    assert excl["AT_0005"].startswith("crs")


def test_structure_doc_counts_clusters_on_centres():
    cen = {"AT_1": [0.0, 0.0], "AT_2": [2560.0, 0.0], "AT_3": [900_000.0, 0.0]}
    d = PR.structure_doc(["AT_3", "AT_1", "AT_2"], cen)
    assert d["n_chips"] == 3 and d["n_clusters"] == 2 and d["largest_cluster"] == 2


def test_freezes_doc_hashes_and_null_x(fake_root):
    P = _freezes(fake_root)
    d = PR.freezes_doc(fake_root)
    assert list(d) == list(C.FREEZES_JSON_KEYS) or set(d) == set(C.FREEZES_JSON_KEYS)
    assert d["X"] is None and d["T"] == C.sha256_path(P.freeze_t) and d["atpk_pins"] == C.sha256_path(P.pins)
    P.freeze_x.write_text("{}")
    assert PR.freezes_doc(fake_root)["X"] == C.sha256_path(P.freeze_x)


# ----------------------------------------------------------------------------- refusals
def test_test_ids_must_be_austrian_and_present(fake_root):
    with pytest.raises(C.AtRefusal):
        PR.test_ids_checked(fake_root)
    P = C.AtPaths(fake_root)
    P.test_ids.parent.mkdir(parents=True)
    P.test_ids.write_text(json.dumps({"ids": ["AT_0002", "FR_0001"]}))
    with pytest.raises(C.AtRefusal, match="non-Austrian"):
        PR.test_ids_checked(fake_root)
    P.test_ids.write_text(json.dumps({"ids": ["AT_0002", "AT_0001"]}))
    assert PR.test_ids_checked(fake_root) == ["AT_0001", "AT_0002"]


@pytest.mark.parametrize("suffix", ["", ".part"])
def test_a_test_mask_or_part_file_blocks_prediction(fake_root, suffix):
    P = _freezes(fake_root)
    P.test_ids.parent.mkdir(parents=True)
    P.test_ids.write_text(json.dumps({"ids": ["AT_0001"]}))
    PR.refuse_if_mask_files_exist(fake_root, ["AT_0001"])
    mp = P.msk("AT_0001")
    mp.parent.mkdir(parents=True, exist_ok=True)
    open(str(mp) + suffix, "wb").close()
    with pytest.raises(C.AtRefusal, match="mask exists"):
        PR.refuse_if_mask_files_exist(fake_root, ["AT_0001"])
    with pytest.raises(C.AtRefusal, match="mask exists"):
        PR.run_test(fake_root, preconditions=lambda r, **k: None)


# ----------------------------------------------------------------------------- the test run
def _setup_run(fake_root, x=False):
    P = _freezes(fake_root, x=x)
    _root_with_chips(fake_root)
    P.test_ids.parent.mkdir(parents=True, exist_ok=True)
    P.test_ids.write_text(json.dumps({"ids": ["AT_0001", "AT_0002"]}))
    return P


def test_run_test_writes_freezes_structure_and_a_manifest_that_covers_them(fake_root, monkeypatch):
    P = _setup_run(fake_root)
    monkeypatch.setattr(frozen_run, "predict_split", fake_predict_split)

    def no_select(*a, **k):
        raise AssertionError("at_predict must never call manifest.select (AP7 allows no at_predict log line)")

    monkeypatch.setattr(M, "select", no_select)
    h = PR.run_test(fake_root, preconditions=lambda r, **k: None)
    out = P.predictions_dir
    fj = json.loads((out / "freezes.json").read_text())
    assert fj == {"T": C.sha256_path(P.freeze_t), "L": C.sha256_path(P.freeze_l), "X": None,
                  "atpk_pins": C.sha256_path(P.pins)}
    st = json.loads((out / "structure.json").read_text())
    assert st["n_chips"] == 2 and st["n_clusters"] == 1
    listed = (out / "MANIFEST.sha256").read_text()
    assert "freezes.json" in listed and "structure.json" in listed and "T/chips.json" in listed
    frozen_run.check_manifest(out, h)
    assert not (out / "X").exists()
    with pytest.raises(C.AtRefusal, match="not empty"):
        PR.run_test(fake_root, preconditions=lambda r, **k: None)


def test_run_test_with_a6px_writes_x_through_the_hook_and_names_its_hash(fake_root, monkeypatch):
    P = _setup_run(fake_root, x=True)
    monkeypatch.setattr(frozen_run, "predict_split", fake_predict_split)
    calls = []

    def seg(stack, fz):
        calls.append((stack.shape, fz))
        return {a: np.full((256, 256), 1, np.int32) for a in C.X_ARMS}

    monkeypatch.setattr(PR, "get_predict_x", lambda: seg)
    h = PR.run_test(fake_root, preconditions=lambda r, **k: None)
    out = P.predictions_dir
    assert calls == [((6, 256, 256), {"arms": {}})] * 2   # (stack, parsed a6px_frozen.json), positional
    for f in ("A6px", "C6x", "A6px_at_T"):
        assert (out / "X" / f / "AT_0001.npz").exists()
    with np.load(out / "X" / "A6px_at_T" / "AT_0002.npz") as z:
        assert z["labels"].dtype == np.int32 and z["labels"].shape == (256, 256)
    xi = json.loads((out / "X" / "chips.json").read_text())
    assert xi["arms"] == sorted(C.X_ARMS) and xi["predicted"] == ["AT_0001", "AT_0002"]
    assert set(xi) == {"predicted", "centres", "exclusions", "arms"} and set(xi["centres"]) == {"AT_0001", "AT_0002"}
    assert "X/chips.json" in (out / "MANIFEST.sha256").read_text()
    assert json.loads((out / "freezes.json").read_text())["X"] == C.sha256_path(P.freeze_x)
    frozen_run.check_manifest(out, h)


def test_the_real_hook_is_a6px_predict_X_and_the_a6px_writers_are_the_ones_used(fake_root, monkeypatch, tmp_path):
    from atpk import a6px
    assert PR.get_predict_x() is a6px.predict_X
    import inspect
    assert list(inspect.signature(a6px.predict_X).parameters) == ["stack", "frozen_x"]
    assert list(inspect.signature(a6px.write_x_labels).parameters) == ["root", "fid", "labels"]
    assert list(inspect.signature(a6px.write_x_chips_json).parameters) == ["root", "predicted", "centres", "exclusions"]
    seen = []
    monkeypatch.setattr(a6px, "write_x_labels", lambda root, fid, labs: seen.append(("labels", fid, sorted(labs))))
    monkeypatch.setattr(a6px, "write_x_chips_json", lambda root, pred, cen, exc: seen.append(("chips", pred, exc)))
    _root_with_chips(fake_root, ids=("AT_0001",))
    P = C.AtPaths(fake_root)
    PR.predict_x([("AT_0001", P.img("AT_0001"))], tmp_path / "X", {}, {"AT_0009": "chip rule: 1"}, root=fake_root,
                 predict=lambda s, f: {a: np.ones((256, 256), np.int32) for a in C.X_ARMS})
    assert seen == [("labels", "AT_0001", sorted(C.X_ARMS)), ("chips", ["AT_0001"], {"AT_0009": "chip rule: 1"})]


def test_predict_x_with_wrong_arms_or_dtype_is_refused(fake_root, tmp_path):
    _root_with_chips(fake_root, ids=("AT_0001",))
    P = C.AtPaths(fake_root)
    chips = [("AT_0001", P.img("AT_0001"))]
    with pytest.raises(C.AtRefusal, match="arms"):
        PR.predict_x(chips, tmp_path / "x1", {}, {}, predict=lambda s, f: {"A6-px": np.ones((256, 256), np.int32)})
    bad = {a: np.zeros((256, 256), np.int32) for a in C.X_ARMS}
    with pytest.raises(C.AtRefusal, match="int32"):
        PR.predict_x(chips, tmp_path / "x2", {}, {}, predict=lambda s, f: bad)
    bad = {a: np.ones((256, 256), np.float64) for a in C.X_ARMS}
    with pytest.raises(C.AtRefusal, match="int32"):
        PR.predict_x(chips, tmp_path / "x3", {}, {}, predict=lambda s, f: bad)


def test_predict_x_without_root_writes_the_same_layout_for_the_rehearsal(fake_root, tmp_path):
    _root_with_chips(fake_root, ids=("AT_0001",))
    P = C.AtPaths(fake_root)
    out = tmp_path / "rehearsal" / "X"
    PR.predict_x([("AT_0001", P.img("AT_0001"))], out, {}, {},
                 predict=lambda s, f: {a: np.ones((256, 256), np.int32) for a in C.X_ARMS})
    for f in ("A6px", "C6x", "A6px_at_T"):
        assert (out / f / "AT_0001.npz").exists()
    assert json.loads((out / "chips.json").read_text())["arms"] == sorted(C.X_ARMS)
    assert (out / "MANIFEST.sha256").exists()


def test_main_prints_the_predictions_line_verbatim(fake_root, monkeypatch, capsys):
    from atpk import at_protocol as AP
    monkeypatch.setattr(AP, "entry_guard", lambda root, **k: None)
    monkeypatch.setattr(C, "install_standard_hook", lambda *a, **k: None)
    monkeypatch.setattr(PR, "run_test", lambda root, **k: "ab" * 32)
    assert PR.main(["--root", str(fake_root)]) == 0
    assert (C.PRED_PREFIX + "ab" * 32) in capsys.readouterr().out.splitlines()


def test_the_test_run_calls_both_freezes_through_predict_split_with_their_own_freeze(fake_root, monkeypatch):
    P = _setup_run(fake_root)
    seen = []

    def spy(chips, out_dir, frozen, workers):
        seen.append((out_dir.name, sorted(frozen["arms"])))
        return fake_predict_split(chips, out_dir, frozen, workers)

    monkeypatch.setattr(frozen_run, "predict_split", spy)
    PR.run_test(fake_root, preconditions=lambda r, **k: None)
    assert seen == [("T", ["A1", "A6"]), ("L", ["A1", "A6", "C6"])]


def test_pre_screen_exclusions_are_logged_identically_in_every_freeze_directory(fake_root, monkeypatch):
    P = _freezes(fake_root)
    write_chip(P.img("AT_0001"))
    write_chip(P.img("AT_0002"), wkt=WKT_OTHER)
    P.test_ids.parent.mkdir(parents=True, exist_ok=True)
    P.test_ids.write_text(json.dumps({"ids": ["AT_0001", "AT_0002"]}))
    monkeypatch.setattr(frozen_run, "predict_split", fake_predict_split)
    PR.run_test(fake_root, preconditions=lambda r, **k: None)
    for k in ("T", "L"):
        info = json.loads((P.predictions_dir / k / "chips.json").read_text())
        assert info["predicted"] == ["AT_0001"] and list(info["exclusions"]) == ["AT_0002"]
        assert info["exclusions"]["AT_0002"].startswith("crs")


def test_preconditions_are_called_before_anything_is_written(fake_root):
    P = _setup_run(fake_root)

    def refuse(root, **k):
        raise C.AtRefusal("AP1 missing")

    with pytest.raises(C.AtRefusal, match="AP1"):
        PR.run_test(fake_root, preconditions=refuse)
    assert not P.predictions_dir.exists()


# ----------------------------------------------------------------------------- the rehearsal id guard
def _chipsets(path, ids):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"lf": {"ids": ids}}))


def test_rehearsal_accepts_only_lf_ids_of_its_own_path(fake_root):
    P = _freezes(fake_root)
    _chipsets(P.chipsets_at, ["AT_0001", "AT_0002"])
    _chipsets(P.chipsets_fr, ["FR_0001"])
    fz, cs, ids, base = PR.rehearsal_inputs(fake_root, "L")
    assert fz == P.freeze_l and cs == P.chipsets_at and ids == ["AT_0001", "AT_0002"] and base == P.rehearsal_dir / "L"
    assert PR.rehearsal_inputs(fake_root, "T")[0] == P.freeze_t
    with pytest.raises(C.AtRefusal, match="outside the LF list"):
        PR.rehearsal_inputs(fake_root, "L", ["AT_9999"])
    with pytest.raises(C.AtRefusal, match="outside the LF list"):
        PR.rehearsal_inputs(fake_root, "T", ["AT_0001"])  # an Austrian id on the French path
    with pytest.raises(C.AtRefusal):
        PR.rehearsal_inputs(fake_root, "X")


def test_main_refuses_path_without_rehearse_and_vice_versa(fake_root, capsys):
    assert PR.main(["--root", str(fake_root), "--path", "L"]) == 2
    assert PR.main(["--root", str(fake_root), "--rehearse-val"]) == 2


# ----------------------------------------------------------------------------- the rehearsal run
def _rehearsal_root(fake_root, monkeypatch, x=False):
    P = _freezes(fake_root, x=x)
    _root_with_chips(fake_root)
    _chipsets(P.chipsets_at, ["AT_0001", "AT_0002"])
    monkeypatch.setattr(C, "require_row", lambda root, row: None)
    monkeypatch.setattr(frozen_run, "predict_split", fake_predict_split)
    return P


def test_rehearsal_l_predicts_lf_chips_with_the_local_freeze_and_only_the_local_x_arms(fake_root, monkeypatch):
    P = _rehearsal_root(fake_root, monkeypatch, x=True)
    monkeypatch.setattr(PR, "get_predict_x", lambda: (_ for _ in ()).throw(AssertionError("the test hook must not be used")))
    monkeypatch.setattr(PR, "get_predict_x_local",
                        lambda: (lambda s, f: {a: np.ones((256, 256), np.int32) for a in PR.REHEARSAL_X_ARMS}))
    h = PR.run_rehearsal(fake_root, "L")
    out = P.rehearsal_dir / "L" / "predictions"
    frozen_run.check_manifest(out, h)
    assert json.loads((out / "chips.json").read_text())["arms"] == ["A1", "A6", "C6"]       # the L freeze's arms
    assert (out / "X" / "A6px" / "AT_0001.npz").exists() and (out / "X" / "C6x" / "AT_0001.npz").exists()
    assert not (out / "X" / "A6px_at_T").exists()                                           # FIX 3: never A6-px@T on AT val
    assert json.loads((out / "X" / "chips.json").read_text())["arms"] == ["A6-px", "C6x"]
    with pytest.raises(C.AtRefusal, match="not empty"):
        PR.run_rehearsal(fake_root, "L")


def test_fix3_predict_x_local_computes_only_the_austrian_tau_and_c6x(monkeypatch):
    from atpk import a6px
    seen = {}
    monkeypatch.setattr(a6px, "segment_a6px_many", lambda stack, taus: seen.setdefault("taus", list(taus)) and [np.ones((2, 2), np.int32)])
    monkeypatch.setattr(a6px, "segment_c6x", lambda stack, params: np.full((2, 2), 2, np.int32))
    fz = {"arms": {"A6-px": {"params": {"tau": 0.5}}, "A6-px@T": {"params": {"tau": 9.0}}, "C6x": {"params": {"k": 1}}}}
    out = PR.predict_x_local(np.zeros((6, 2, 2)), fz)
    assert set(out) == {"A6-px", "C6x"} and seen["taus"] == [0.5]               # the French tau 9.0 is never used


def test_nit1_test_ids_must_match_the_access_log_select_count(fake_root):
    P = C.AtPaths(fake_root)
    P.test_ids.parent.mkdir(parents=True)
    P.test_ids.write_text(json.dumps({"ids": ["AT_0001", "AT_0002"]}))
    row = lambda n: "\t".join(["2026-12-05T10:00:00+00:00", "AT", "test", str(n), "None",  # noqa: E731
                               "/x/atpk/at_download.py --split test --kind images", "atpk: x"])
    P.access_log.write_text(row(2) + "\n")
    assert PR.test_ids_checked(fake_root) == ["AT_0001", "AT_0002"]
    P.access_log.write_text(row(3) + "\n")
    with pytest.raises(C.AtRefusal, match="access-log"):
        PR.test_ids_checked(fake_root)


def test_rehearsal_refuses_a_chip_that_fails_the_image_screen(fake_root, monkeypatch):
    P = _rehearsal_root(fake_root, monkeypatch)
    write_chip(P.img("AT_0002"), wkt=WKT_OTHER)
    with pytest.raises(C.AtRefusal, match="excluded at prediction"):
        PR.run_rehearsal(fake_root, "L")
