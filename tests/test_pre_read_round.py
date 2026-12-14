"""GO pre-read round (10.5a): F1 (the default freeze is the CURRENT one) and S6 (the files of a test run exist by name).
Synthetic trees only; no real data, no test-split file."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from fieldseg import protocol  # noqa: E402
import driver_helpers as H  # noqa: E402


@pytest.fixture(scope="module")
def pipe():
    return H.get_pipeline()


def _wl(root, *lines):
    with open(root / "docs/worklog.md", "a") as fh:
        for ln in lines:
            fh.write(ln + "\n")


def _go_lines(root):
    _wl(root, "GO test-read (Fatimah, 2026-12-02): go", "SCRATCH-INVENTORY test-files-removed (Fatimah, 2026-12-02): ok",
        f"TEST-SCRIPTS reviewed (lead review, 2026-12-02): {H.sha(root / 'scripts/predict_test.py')} {H.sha(root / 'scripts/evaluate_test.py')}")


def _v2_tree(tmp_path, pipe, *, record_v2=True):
    """A copy of the synthetic pipeline whose code changed after v1 (an evaluation-code fix) and was refrozen as
    frozen_v2.json; the worklog, check.json and P1/P2/P4 are all in order for v2."""
    root = H.copy_pipeline(tmp_path / "proj")
    g = H.sha(root / "configs/grids-full.json")
    p = root / "src/fieldseg/report.py"
    p.write_text(p.read_text() + "\n# evaluation-code fix after the freeze\n")
    r = H.run(root, "select_params.py", "--refreeze", "--grids-sha256", g, "--frozen", str(root / "configs/frozen.json"), "--reason", "test")
    assert r.returncode == 0, r.stderr[-400:]
    v1, v2 = H.sha(root / "configs/frozen.json"), H.sha(root / "configs/frozen_v2.json")
    _wl(root, f"FROZEN frozen.json sha256={v1} code_sha256=x")
    if record_v2:
        _wl(root, f"FROZEN-V2 frozen_v2.json sha256={v2} code_sha256=y")
    _go_lines(root)
    chk = json.loads((root / "results/rehearsal/check.json").read_text())
    chk["exact"], chk["frozen_sha256"] = True, v2
    (root / "results/rehearsal/check.json").write_text(json.dumps(chk))
    return root


def test_F1_the_default_freeze_is_the_current_one(tmp_path, pipe):
    root = _v2_tree(tmp_path, pipe)
    # the old file really fails after the code change (so the fixture has teeth)
    assert [u[:2] for u in protocol.test_preconditions(root, "test", frozen_path=root / "configs/frozen.json")] == ["P3", "P5"]
    assert protocol.test_preconditions(root, "test") == []
    assert protocol.test_preconditions(root, "rehearsal") == []


def test_F1_a_freeze_whose_hash_is_not_in_the_worklog_is_unmet_never_a_fallback(tmp_path, pipe):
    root = _v2_tree(tmp_path, pipe, record_v2=False)
    unmet = protocol.test_preconditions(root, "test")
    assert any(u.startswith("P3") and "frozen_v2.json" in u for u in unmet), unmet
    assert protocol.test_preconditions(root, "rehearsal")[0].startswith("P3")
    # a hash recorded for some other file does not help
    _wl(root, "FROZEN-V2 frozen_v2.json sha256=" + "0" * 64)
    assert any(u.startswith("P3") for u in protocol.test_preconditions(root, "test"))


def test_F1_the_highest_numbered_freeze_wins_and_v1_alone_still_works(tmp_path, pipe):
    root = _v2_tree(tmp_path, pipe)
    cfg = root / "configs"
    assert protocol.current_freeze(cfg, root / "docs/worklog.md")[0] == cfg / "frozen_v2.json"
    (cfg / "frozen_v10.json").write_text("{}")  # numeric, not lexical: v10 > v2
    path, why = protocol.current_freeze(cfg, root / "docs/worklog.md")
    assert path == cfg / "frozen_v10.json" and why is not None  # unrecorded -> unmet
    (cfg / "frozen_v10.json").unlink()
    (cfg / "frozen_v2.json").rename(root / "frozen_v2.moved")
    path, why = protocol.current_freeze(cfg, root / "docs/worklog.md")
    assert path == cfg / "frozen.json" and why is None


def test_F1_download_refuses_for_the_right_reasons_under_v2(tmp_path, pipe, capsys):
    from fieldseg import download

    root = _v2_tree(tmp_path, pipe)
    (root / "docs/worklog.md").write_text("\n".join(l for l in (root / "docs/worklog.md").read_text().splitlines()
                                                    if not l.startswith("GO test-read")) + "\n")
    rc = download.main(["--root", str(root), "--country", "FR", "--split", "test", "--kind", "images", "--allow-test",
                        "--reason", "synthetic refusal check, nothing is fetched"])
    err = capsys.readouterr().err
    assert rc == 2 and "P1" in err and "P3" not in err and "P5" not in err


# ----------------------------------------------------------------------------- S6
def _touch(p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"")


def test_S6_missing_test_files_by_name(tmp_path):
    root = tmp_path / "r"
    pp = protocol.Paths.make(root)
    for fid in ("FR_1", "FR_2"):
        _touch(pp.img(fid))
    _touch(pp.msk("FR_1"))
    _touch(pp.msk("FR_3"))  # the mask of FR_3 is there, its image is not
    got = protocol.missing_test_files(root, ["FR_3", "FR_1", "FR_2"])
    assert got == ["data/raw/ai4boundaries/images/FR/FR_3_S2_10m_256.nc",
                   "data/raw/ai4boundaries/masks/FR/FR_2_S2label_10m_256.tif"]
    assert protocol.missing_test_files(root, ["FR_1"]) == []
    assert protocol.missing_test_files(root, []) == []


def test_S6_the_check_never_opens_a_file(tmp_path, monkeypatch):
    root = tmp_path / "r"
    pp = protocol.Paths.make(root)
    for fid in ("FR_1",):
        _touch(pp.img(fid)), _touch(pp.msk(fid))
    import builtins
    import io as _io

    def boom(*a, **k):
        raise AssertionError("a file was opened")

    monkeypatch.setattr(builtins, "open", boom)
    monkeypatch.setattr(_io, "open", boom)
    monkeypatch.setattr(Path, "open", boom)
    monkeypatch.setattr(Path, "read_bytes", boom)
    assert protocol.missing_test_files(root, ["FR_1", "FR_2"]) == [
        "data/raw/ai4boundaries/images/FR/FR_2_S2_10m_256.nc", "data/raw/ai4boundaries/masks/FR/FR_2_S2label_10m_256.tif"]


def test_S6_cli_reads_chips_json_and_reports_exclusions(tmp_path, capsys):
    root = tmp_path / "r"
    pp = protocol.Paths.make(root)
    _touch(pp.img("FR_1")), _touch(pp.msk("FR_1")), _touch(pp.img("FR_2"))
    cj = tmp_path / "chips.json"
    cj.write_text(json.dumps({"predicted": ["FR_1", "FR_2"], "exclusions": {"FR_9": "load guard: FileNotFoundError: x", "FR_8": "chip rule: 3 pixel(s) with no valid month"}}))
    assert protocol.check_test_files_main(["--root", str(root), "--chips-json", str(cj)]) == 1
    out = capsys.readouterr().out
    assert "FR_2_S2label_10m_256.tif" in out and "FR_9" in out and "FileNotFoundError" in out and "FR_8" not in out
    _touch(pp.msk("FR_2"))
    cj.write_text(json.dumps({"predicted": ["FR_1", "FR_2"], "exclusions": {}}))
    assert protocol.check_test_files_main(["--root", str(root), "--chips-json", str(cj)]) == 0
    assert protocol.check_test_files_main(["--root", str(root), "--ids", "FR_1,FR_7"]) == 1


def test_S6_exclusions_only_flags_a_load_guard_exclusion_without_touching_files(tmp_path, capsys):
    cj = tmp_path / "chips.json"
    cj.write_text(json.dumps({"predicted": ["FR_1"], "exclusions": {"FR_9": "load guard: FileNotFoundError: x", "FR_8": "chip rule: 3 pixel(s) with no valid month"}}))
    assert protocol.check_test_files_main(["--root", str(tmp_path / "none"), "--chips-json", str(cj), "--exclusions-only"]) == 1
    out = capsys.readouterr().out
    assert "EXCLUDED FR_8" in out and "EXCLUDED FR_9" in out and "1 by a load guard" in out
    cj.write_text(json.dumps({"predicted": ["FR_1"], "exclusions": {"FR_8": "chip rule: x"}}))
    assert protocol.check_test_files_main(["--root", str(tmp_path / "none"), "--chips-json", str(cj), "--exclusions-only"]) == 0
    assert protocol.check_test_files_main(["--exclusions-only", "--ids", "FR_1"]) == 2
