"""D9, D10, D10b, D11, D13: test-read preconditions and refusals, the rehearsal, label-touch refusal, freeze verification."""
import hashlib
import importlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from fieldseg import frozen_run, protocol, report, select as S  # noqa: E402
import driver_helpers as H  # noqa: E402


@pytest.fixture(scope="module")
def pipe():
    return H.get_pipeline()


def _copy(tmp_path):
    return H.copy_pipeline(tmp_path / "proj")


def test_D10_the_rehearsal_reproduces_the_validation_tables_exactly(pipe):
    chk = json.loads((pipe / "results/rehearsal/check.json").read_text())
    assert chk["exact"] is True and chk["n_values_compared"] > 100 and chk["first_mismatch"] is None
    assert chk["frozen_sha256"] == H.sha(pipe / "configs/frozen.json")
    tv = json.loads((pipe / "results/val-full/tables.json").read_text())
    tr = json.loads((pipe / "results/rehearsal/tables.json").read_text())
    assert report.comparable_keys(tv) == report.comparable_keys(tr) and "sensitivity" in tv and "sensitivity" in tr
    assert tv["sensitivity"]["s_empty"] == tr["sensitivity"]["s_empty"] and tv["sensitivity"]["s_empty"]["_n_empty_chips"] == 1


def test_D10b_excluded_keys_scored_sets_and_unknown_id(tmp_path, pipe):
    chk = json.loads((pipe / "results/rehearsal/check.json").read_text())
    assert set(chk["excluded_keys"]) == {"unmasked_objective", "spearman", "k_curves", "T7"}
    assert all(chk["excluded_keys"][k] for k in chk["excluded_keys"])
    cl = json.loads((pipe / "results/rehearsal/classification.json").read_text())
    assert cl["scored"] == ["FR_1001", "FR_1002", "FR_1003"] and cl["empty"] == ["FR_1004"] and cl["guard_failed"] == {}
    root = _copy(tmp_path)
    r = H.run(root, "predict_test.py", "--rehearse-val", "--ids", "FR_1001,FR_9999", "--rehearsal-root", str(root / "results/other"))
    assert r.returncode == 2 and "outside" in r.stderr
    tables = json.loads((pipe / "results/val-full/tables.json").read_text())
    with pytest.raises(ValueError, match="unknown top-level item"):
        report.build_tables({}, {}, np.zeros((1, 1), int), {}, {}, "val", False, {"surprise": 1})
    assert set(tables) <= set(report.ITEM_IDS)


def test_D10_one_changed_prediction_byte_makes_evaluate_test_refuse(tmp_path, pipe):
    root = _copy(tmp_path)
    f = root / "results/rehearsal/predictions/A6/FR_1001.npz"
    b = bytearray(f.read_bytes())
    b[-20] ^= 0xFF
    f.write_bytes(bytes(b))
    h = H.sha(root / "results/rehearsal/predictions/MANIFEST.sha256")
    r = H.run(root, "evaluate_test.py", "--rehearse-val", "--predictions-sha256", h)
    assert r.returncode == 2 and "manifest" in r.stderr.lower()
    r = H.run(root, "evaluate_test.py", "--rehearse-val", "--predictions-sha256", "0" * 64)
    assert r.returncode == 2


def test_D11_a_missing_label_touch_row_exits_2(tmp_path, pipe):
    root = _copy(tmp_path)
    rows = json.loads((root / "configs/label_touch.json").read_text())
    for rid, script, extra in (("R25", "evaluate_val.py", []), ("R26", "evaluate_test.py", ["--rehearse-val", "--predictions-sha256", "0" * 64]),
                               ("R21", "select_params.py", ["--grids-sha256", H.sha(root / "configs/grids-full.json"), "--pass1"]),
                               ("R20", "env_check.py", [])):
        (root / "configs/label_touch.json").write_text(json.dumps([r for r in rows if r["id"] != rid]))
        r = H.run(root, script, *extra)
        assert r.returncode == 2 and (rid in r.stderr or "label_touch" in r.stderr), (script, r.stderr[-300:])
    (root / "configs/label_touch.json").write_text(json.dumps(rows))


def test_D9_test_scripts_refuse_without_the_preconditions(tmp_path, pipe):
    root = _copy(tmp_path)
    assert H.run(root, "predict_test.py").returncode == 2
    r = H.run(root, "evaluate_test.py", "--predictions-sha256", "0" * 64)
    assert r.returncode == 2 and "P1" in r.stderr and "P2" in r.stderr and "P4" in r.stderr
    unmet = protocol.test_preconditions(root, "test", frozen_path=root / "configs/frozen.json")
    assert [u[:2] for u in unmet] == ["P1", "P2", "P4"]  # P3 (the freeze) and P5 (the exact rehearsal) hold
    assert protocol.test_preconditions(root, "rehearsal", frozen_path=root / "configs/frozen.json") == []
    # P1..P5 satisfied one by one
    with open(root / "docs/worklog.md", "a") as fh:
        fh.write("GO test-read (Fatimah, 2026-12-02): go\nSCRATCH-INVENTORY test-files-removed (Fatimah, 2026-12-02): ok\n")
        fh.write(f"TEST-SCRIPTS reviewed (lead review, 2026-12-02): {H.sha(root / 'scripts/predict_test.py')} {H.sha(root / 'scripts/evaluate_test.py')}\n")
    chk = json.loads((root / "results/rehearsal/check.json").read_text())
    assert protocol.test_preconditions(root, "test", frozen_path=root / "configs/frozen.json") == []
    chk["exact"] = False
    (root / "results/rehearsal/check.json").write_text(json.dumps(chk))
    assert [u[:2] for u in protocol.test_preconditions(root, "test", frozen_path=root / "configs/frozen.json")] == ["P5"]


def _mod(name, root):
    sys.path.insert(0, str(root / "scripts"))
    try:
        sys.modules.pop(name, None)
        return importlib.import_module(name)
    finally:
        sys.path.remove(str(root / "scripts"))


def test_D9_a_test_mask_on_disk_a_frozen_mismatch_and_the_second_read(tmp_path, pipe, monkeypatch, capsys):
    root = _copy(tmp_path)
    monkeypatch.setattr(protocol, "test_preconditions", lambda *a, **k: [])
    pt = _mod("predict_test", root)
    # a synthetic manifest that calls FR_1001 a test chip: its mask is on disk, so prediction refuses
    from conftest import csv_row, HEADER
    (root / "data/raw/ai4boundaries/ai4boundaries_ftp_urls_sentinel2_split.csv").write_text(HEADER + "\n" + csv_row("FR_1001", "test") + "\n")
    fz_hash = H.sha(root / "configs/frozen.json")
    # the command-line flag --lenient-manifest is refused outside the rehearsal (only tests enable it in-process)
    assert pt.main(["--root", str(root), "--lenient-manifest", "--expect-frozen-sha256", fz_hash, "--frozen", str(root / "configs/frozen.json")]) == 2
    assert pt.main(["--root", str(root), "--frozen", str(root / "configs/frozen.json")]) == 2  # no --expect-frozen-sha256 in test mode
    monkeypatch.setattr(pt, "ALLOW_LENIENT_MANIFEST", True)
    rc = pt.main(["--root", str(root), "--lenient-manifest", "--expect-frozen-sha256", fz_hash, "--frozen", str(root / "configs/frozen.json")])
    assert rc == 2 and "already on disk" in capsys.readouterr().err
    assert pt.main(["--root", str(root), "--expect-frozen-sha256", "0" * 64, "--frozen", str(root / "configs/frozen.json")]) == 2
    # evaluate_test: second read without GO-2, and `started` before the first mask call
    et = _mod("evaluate_test", root)
    shutil.copytree(root / "results/rehearsal/predictions", root / "results/test/predictions")
    h = H.sha(root / "results/test/predictions/MANIFEST.sha256")
    with open(root / "docs/worklog.md", "a") as fh:
        fh.write(f"PREDICTIONS test h_pred={h}\n")
    log = root / "results/test/test_reads.jsonl"
    log.write_text(json.dumps({"read": 1, "status": "completed"}) + "\n")
    base = ["--root", str(root), "--predictions-sha256", h, "--frozen", str(root / "configs/frozen.json")]
    assert et.main(base) == 2
    log.unlink()
    seen = {}

    class Stop(Exception):
        pass

    def fake_loader(p):
        seen["lines"] = [json.loads(l) for l in log.read_text().splitlines()]
        raise Stop

    et.MASK_LOADER = fake_loader
    with pytest.raises(Stop):
        et.main(base)
    assert seen["lines"][0]["status"] == "started" and seen["lines"][0]["read"] == 1
    assert len(seen["lines"][0]["h_pred"]) == 64
    # read 2: allowed once after read 1 and the GO-2 line; a crashed read 2 still counts, so a third invocation is refused
    log.write_text(json.dumps({"read": 1, "status": "completed"}) + "\n")
    with open(root / "docs/worklog.md", "a") as fh:
        fh.write("GO test-read-2 (Fatimah, 2026-12-03): go\n")
    seen.clear()
    with pytest.raises(Stop):
        et.main([*base, "--read", "2"])
    assert seen["lines"][-1]["read"] == 2 and seen["lines"][-1]["status"] == "started"
    seen.clear()
    assert et.main([*base, "--read", "2"]) == 2 and not seen
    assert "no third read" in capsys.readouterr().err


def test_D13_frozen_holds_every_runtime_package_and_verify_refuses_changes(tmp_path, pipe, monkeypatch):
    root = _copy(tmp_path)
    fz = json.loads((root / "configs/frozen.json").read_text())
    assert set(fz["runtime"]) == {"python", *S.RUNTIME_PACKAGES} and "joblib" in fz["runtime"]
    out = root / "results/val-full"
    assert frozen_run.verify_frozen(root, root / "configs/frozen.json", out)["code_sha256"] == fz["code_sha256"]
    lock = root / "requirements.lock"
    lock.write_bytes(lock.read_bytes() + b"\n")
    with pytest.raises(protocol.ProtocolError, match="requirements"):
        frozen_run.verify_frozen(root, root / "configs/frozen.json", out)
    lock.write_bytes(lock.read_bytes()[:-1])
    from importlib import metadata
    real = metadata.version
    monkeypatch.setattr(metadata, "version", lambda n: "9.9.9" if n == "numpy" else real(n))
    with pytest.raises(protocol.ProtocolError, match="numpy"):
        frozen_run.verify_frozen(root, root / "configs/frozen.json", out)


def test_verify_frozen_refuses_each_kind_of_change(tmp_path, pipe):
    root = _copy(tmp_path)
    out, fp = root / "results/val-full", root / "configs/frozen.json"
    for rel, text in (("src/fieldseg/features.py", "code"), ("configs/chipsets.json", "chipsets"), ("results/val-full/cost.json", "cost"),
                      ("results/val-full/selection.json", "derived"), ("results/val-full/sweep/A6.nc", "derived")):
        p = root / rel
        old = p.read_bytes()
        p.write_bytes(old + b" ")
        with pytest.raises(protocol.ProtocolError) as e:
            frozen_run.verify_frozen(root, fp, out)
        p.write_bytes(old)
    frozen_run.verify_frozen(root, fp, out)
    # a label-touch prefix change
    rows = json.loads((root / "configs/label_touch.json").read_text())
    rows[0]["what"] += " edited"
    (root / "configs/label_touch.json").write_text(json.dumps(rows))
    with pytest.raises(protocol.ProtocolError, match="label_touch"):
        frozen_run.verify_frozen(root, fp, out)
    rows[0]["what"] = rows[0]["what"][:-7]
    rows.append({k: "x" for k in rows[0]})
    (root / "configs/label_touch.json").write_text(json.dumps(rows))  # appending rows after the freeze is allowed
    frozen_run.verify_frozen(root, fp, out)


def test_the_freeze_has_every_section_10_5_block_and_contract_fields(pipe):
    fz = json.loads((pipe / "configs/frozen.json").read_text())
    for k in ("spec_sha256", "grids_sha256", "grids_ext_sha256", "chipsets_sha256", "cost_sha256", "extension_sha256",
              "requirements_lock_sha256", "manifest_sha256", "arms_in_build", "arms_not_built", "extension_runs", "arms",
              "scored_val_chips", "lf_chips", "seeds", "code_files", "code_sha256", "runtime", "derived_files", "label_touch"):
        assert k in fz, k
    assert fz["seeds"]["bootstrap"] == 20261201 and fz["seeds"]["block"] == 20261202 and fz["seeds"]["B"] == 10000
    for a in ("A6", "A1", "Amean", "C6", "E1", "B", "KM", "GMM", "A6-LF", "C6-LF-Esp", "KM-LF", "GMM-LF", "C6-LF", "FG", "FS", "SKW",
              "A6@base", "C6@base", "KM@base", "GMM@base"):
        e = fz["arms"][a]
        assert {"params", "mechanism", "configs_searched_base", "configs_searched_effective", "free_axes", "flags"} <= set(e), a
        assert isinstance(e["free_axes"], list) and isinstance(e["flags"], list)
    for a in ("A6", "C6", "KM", "GMM"):
        assert "params_base" in fz["arms"][a]
    assert any(f.startswith("edge-limited") for f in fz["arms"]["A6"]["flags"] + fz["arms"]["KM"]["flags"])
    assert fz["code_files"]["src/fieldseg/protocol.py"] and "requirements.lock" in fz["code_files"]
    assert "results/phase0" not in json.dumps(fz["derived_files"])
    # the contrast code can read it
    from fieldseg import contrasts as C
    assert "configs over" in C.budget_note(fz, "A6", "A1") and "A6@base" in dict(C.descriptive_pairs(set(fz["arms"]))).keys()


def test_select_lf_reads_only_the_label_free_files(pipe):
    out = json.loads((pipe / "results/val-full/lf_selection.json").read_text())
    assert out["reads_no_label_file"] is True and set(out["arms"]) == {"A6-LF", "C6-LF-Esp", "KM-LF", "GMM-LF"}


def test_stress_screen_rule_on_synthetic_masks(tmp_path):
    import numpy as np
    import stress_screen as SS
    import driver_helpers as H2

    def raw_with(n):
        raw = np.zeros((256, 256, 4), np.float32)
        raw[..., 3] = -10000.0
        for k in range(n):
            r, c = 20 + 20 * (k // 8), 20 + 25 * (k % 8)
            raw[r:r + 12, c:c + 12, 0] = 1.0
            raw[r:r + 12, c:c + 12, 3] = float(2 + k)
        ext = raw[..., 0] == 1.0
        p = np.pad(ext, 1)
        raw[..., 1] = (ext & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])).astype(np.float32)
        from scipy import ndimage as ndi
        raw[..., 2] = np.where(ext, np.clip(ndi.distance_transform_edt(ext) / 6.0, 0.05, 1.0), 0.0)
        return raw

    p = tmp_path / "SI_1_S2label_10m_256.tif"
    H2.write_mask(p, raw_with(24))
    r = SS.screen_chip(p)
    assert r["outcome"] == "qualifies" and r["n_nonframe_parcels"] == 24
    H2.write_mask(p, raw_with(12))
    assert SS.screen_chip(p)["outcome"].startswith("excluded: 12 non-frame parcels")
    H2.write_mask(p, np.zeros((256, 256, 4), np.float32), tags=False)
    assert SS.screen_chip(p)["outcome"] == "excluded: empty mask"


def test_refreeze_allows_only_evaluation_code_changes(tmp_path, pipe):
    """10.5a: a post-freeze edit of segmentation/selection code (or frozen_run.py) is refused by --refreeze; an edit of
    evaluation code is accepted and the written file copies every arm's parameters."""
    root = _copy(tmp_path)
    g = H.sha(root / "configs/grids-full.json")
    args = ("--refreeze", "--grids-sha256", g, "--frozen", str(root / "configs/frozen.json"), "--reason", "test")
    for rel in ("src/fieldseg/track_a.py", "src/fieldseg/frozen_run.py", "scripts/select_params.py"):
        p = root / rel
        orig = p.read_text()
        p.write_text(orig + "\n# post-freeze edit\n")
        r = H.run(root, "select_params.py", *args)
        p.write_text(orig)
        assert r.returncode == 2 and "outside that list" in r.stderr and rel in r.stderr, (rel, r.stderr[-300:])
        assert not (root / "configs/frozen_v2.json").exists()
    p = root / "src/fieldseg/report.py"
    p.write_text(p.read_text() + "\n# evaluation-code fix\n")
    r = H.run(root, "select_params.py", *args)
    assert r.returncode == 0, r.stderr[-400:]
    old = json.loads((root / "configs/frozen.json").read_text())
    new = json.loads((root / "configs/frozen_v2.json").read_text())
    assert {a: (e["params"], e["mechanism"]) for a, e in new["arms"].items()} == {a: (e["params"], e["mechanism"]) for a, e in old["arms"].items()}
    assert new["code_files"]["src/fieldseg/report.py"] != old["code_files"]["src/fieldseg/report.py"]


def test_forbidden_code_changes_helper():
    sp = _mod("select_params", ROOT)
    old = {"src/fieldseg/report.py": "a", "src/fieldseg/track_a.py": "b", "scripts/evaluate_val.py": "c"}
    assert sp.forbidden_code_changes(old, {**old, "src/fieldseg/report.py": "z", "scripts/evaluate_val.py": "z"}) == []
    assert sp.forbidden_code_changes(old, {**old, "src/fieldseg/track_a.py": "z"}) == ["src/fieldseg/track_a.py"]
    assert sp.forbidden_code_changes(old, {**old, "src/fieldseg/frozen_run.py": "n"}) == ["src/fieldseg/frozen_run.py"]
