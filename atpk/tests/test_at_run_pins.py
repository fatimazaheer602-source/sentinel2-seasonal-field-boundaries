"""at_run refusals and commands, at_download order of checks, at_pins. Everything runs on a tmp root with the network,
``download_chips`` and ``manifest.select`` replaced by spies: no download, no real log line."""

import json
import os
from types import SimpleNamespace

import pytest

from fieldseg import download, manifest as M
from atpk import at_download as D
from atpk import at_pins
from atpk import at_protocol as AP
from atpk import at_run as R
from atpk import common as C
from atpk.tests.conftest import no_verify
from atpk.tests.test_at_protocol import fr_lines, log, prereg_setup


def ready_root(root, *, rows=(), go=(), prereg=True):
    P = C.AtPaths(root)
    P.chipsets_at.write_text("{}")
    P.grids_at.write_text('{"arms": []}')
    P.design.write_text("design v1")
    adr = P.decisions / "0014-test-adr.md"
    adr.write_text("adr v1")
    lines = [f"{C.PREREG_PREFIX}{C.sha256_path(P.design)} adr0014 sha256={C.sha256_path(adr)}"] if prereg else []
    lines += list(go)
    P.worklog.write_text("\n".join(lines) + "\n")
    P.access_log.write_text(log(*fr_lines()))
    (root / "configs" / "label_touch.json").write_text(json.dumps([{"id": r} for r in rows]))
    return P


# ----------------------------------------------------------------------------- at_run: refusals
def test_run_refuses_a_missing_label_touch_row(fake_root):
    ready_root(fake_root, rows=(), go=(C.GO_SWEEP_PREFIX + "2026-12-06): go",))
    with pytest.raises(C.AtRefusal, match="R39"):
        R.check_step(fake_root, "sweep", verify=no_verify)
    ready_root(fake_root, rows=("R39",), go=(C.GO_SWEEP_PREFIX + "2026-12-06): go",))
    assert R.check_step(fake_root, "sweep", verify=no_verify).script == "sweep_val.py"


def test_run_refuses_a_missing_go_line(fake_root):
    ready_root(fake_root, rows=("R39", "R41"))
    with pytest.raises(C.AtRefusal, match="GO AT-sweep"):
        R.check_step(fake_root, "sweep", verify=no_verify)
    P = ready_root(fake_root, rows=("R39", "R41"))
    (P.cfg_at / "grids-full-ext.json").write_text("{}")
    with pytest.raises(C.AtRefusal, match="GO AT-extension-sweep"):
        R.check_step(fake_root, "ext-sweep", verify=no_verify)
    # the sweep's GO line does not stand in for the extension sweep's
    ready_root(fake_root, rows=("R39", "R41"), go=(C.GO_SWEEP_PREFIX + "2026-12-06): go",))
    (P.cfg_at / "grids-full-ext.json").write_text("{}")
    with pytest.raises(C.AtRefusal, match="GO AT-extension-sweep"):
        R.check_step(fake_root, "ext-sweep", verify=no_verify)


def test_run_row_for_each_step(fake_root):
    want = {"select-lf": "R40", "extend": "R41", "select-pass1": "R39", "assemble": "R39", "evaluate": "R44"}
    for step, row in want.items():
        ready_root(fake_root, rows=())
        with pytest.raises(C.AtRefusal, match=row):
            R.check_step(fake_root, step, verify=no_verify)
    P = ready_root(fake_root, rows=("R44",))
    with pytest.raises(C.AtRefusal, match="frozen.json"):             # the AT freeze must exist for evaluate
        R.check_step(fake_root, "evaluate", verify=no_verify)
    P.freeze_l.write_text("{}")
    R.check_step(fake_root, "evaluate", verify=no_verify)
    # the probe is image-only: no row, no GO line
    ready_root(fake_root, rows=())
    R.check_step(fake_root, "probe", verify=no_verify)


def test_run_other_refusals(fake_root):
    with pytest.raises(C.AtRefusal, match="unknown step"):
        R.check_step(fake_root, "predict_test", verify=no_verify)
    ready_root(fake_root, rows=("R39",), prereg=False)
    with pytest.raises(C.AtRefusal, match="PREREG"):
        R.check_step(fake_root, "assemble", verify=no_verify)
    P = ready_root(fake_root, rows=("R39",))
    P.chipsets_at.unlink()
    with pytest.raises(C.AtRefusal, match="chipsets"):
        R.check_step(fake_root, "assemble", verify=no_verify)
    P = ready_root(fake_root, rows=("R39",))
    P.access_log.write_text(log(*fr_lines(), fr_lines()[0]))
    with pytest.raises(C.AtRefusal, match="AP7"):
        R.check_step(fake_root, "assemble", verify=no_verify)


# ----------------------------------------------------------------------------- at_run: commands
def test_run_commands_use_the_at_roots_and_only_the_five_scripts(fake_root):
    P = ready_root(fake_root)
    (P.cfg_at / "grids-full-ext.json").write_text("{}")
    assert {s.script for s in R.STEPS.values()} <= R.ALLOWED_SCRIPTS and len(R.ALLOWED_SCRIPTS) == 5
    for name, step in R.STEPS.items():
        cmd = R.build_command(fake_root, name, python="PY")
        assert cmd[:4] == ["PY", "-I", "-B", str(fake_root / "scripts" / step.script)]
        i = cmd.index("--cfg-root")
        assert cmd[i + 1] == str(P.cfg_at)
        assert cmd[cmd.index("--out-root") + 1] == str(P.out_val)
        assert cmd[cmd.index("--worklog") + 1] == str(P.gates)
        assert str(P.gates).endswith("docs/at-gates.md") and str(P.out_val).endswith("results/at/val")
        assert ("--grids-sha256" in cmd) == step.grids_sha
        if step.grids_sha:
            assert cmd[cmd.index("--grids-sha256") + 1] == C.sha256_path(P.grids_at)
        if step.ext_sha:
            assert cmd[cmd.index("--grids-ext-sha256") + 1] == C.sha256_path(P.cfg_at / "grids-full-ext.json")
    assert "--probe" in R.build_command(fake_root, "probe") and "--extension" in R.build_command(fake_root, "ext-sweep")
    assert R.build_command(fake_root, "sweep", workers=99)[-2:] == ["--workers", "6"]
    ev = R.build_command(fake_root, "evaluate")
    assert ev[ev.index("--frozen") + 1] == str(P.freeze_l)


def test_run_step_starts_the_script_with_one_thread_and_returns_its_exit_code(fake_root, monkeypatch):
    ready_root(fake_root, rows=("R40",))
    seen = {}

    def fake_run(cmd, cwd=None, env=None):
        seen.update(cmd=cmd, cwd=cwd, env=env)
        return SimpleNamespace(returncode=3)

    monkeypatch.setattr(R.subprocess, "run", fake_run)
    assert R.run_step(fake_root, "select-lf", verify=no_verify, python="PY") == 3
    assert seen["cwd"] == str(fake_root) and all(seen["env"][v] == "1" for v in C.THREAD_VARS)
    assert seen["cmd"][3].endswith("select_lf.py")
    seen.clear()
    ready_root(fake_root, rows=())
    with pytest.raises(C.AtRefusal):
        R.run_step(fake_root, "select-lf", verify=no_verify)
    assert not seen                                                   # nothing started after a refusal


# ----------------------------------------------------------------------------- at_download
def recs(split, n, cc="AT"):
    return [M.ChipRecord(f"{cc}_{i:04d}", cc, split, "u", "m") for i in range(1, n + 1)]


@pytest.fixture
def spies(monkeypatch):
    calls = {"dl": [], "select": []}

    def fake_dl(records, dest, **kw):
        calls["dl"].append((list(records), dest, kw))
        return download.DownloadReport()

    def fake_select(records, **kw):
        calls["select"].append(kw)
        return [r for r in records if r.country == kw["country"] and r.split == kw["split"]]

    monkeypatch.setattr(D.download, "download_chips", fake_dl)
    monkeypatch.setattr(D.M, "select", fake_select)
    return calls


def test_download_val_images_passes_the_15_gb_floor_and_writes_a_report(fake_root, spies):
    rep, out = D.download_val(fake_root, "images", records=recs("val", 3) + recs("test", 2))
    records, dest, kw = spies["dl"][0]
    assert len(records) == 3 and kw["min_free_bytes"] == 15_000_000_000 and kw["kind"] == "images"
    assert dest == C.AtPaths(fake_root).data and out.exists() and out.parent == C.AtPaths(fake_root).results_at
    assert json.loads(out.read_text())["country"] == "AT" and json.loads(out.read_text())["split"] == "val"


def test_download_val_masks_needs_row_r38_and_known_ids(fake_root, spies):
    with pytest.raises(C.AtRefusal, match="R38"):
        D.download_val(fake_root, "masks", records=recs("val", 3))
    assert not spies["dl"]
    (fake_root / "configs" / "label_touch.json").write_text(json.dumps([{"id": "R38"}]))
    with pytest.raises(C.AtRefusal, match="PREREG"):                  # review FIX 1: the PREREG lock comes before any mask
        D.download_val(fake_root, "masks", records=recs("val", 3), ids=["AT_0001", "AT_0002"])
    assert not spies["dl"] and not C.AtPaths(fake_root).amend_lock.exists()
    prereg_setup(fake_root)
    D.download_val(fake_root, "masks", records=recs("val", 3), ids=["AT_0001", "AT_0002"])
    assert len(spies["dl"][0][0]) == 2
    with pytest.raises(C.AtRefusal):
        D.download_val(fake_root, "masks", records=recs("val", 3), ids=["AT_0001", "AT_0900"])


def test_download_test_images_checks_everything_before_select(fake_root, spies, monkeypatch):
    def refuse(root, **kw):
        raise C.AtRefusal("AP1 unmet")

    monkeypatch.setattr(D.AP, "require_test_preconditions", refuse)
    with pytest.raises(C.AtRefusal):
        D.download_test_images(fake_root, records=recs("test", 3))
    assert not spies["select"] and not spies["dl"]                    # select writes the append-only log: never reached
    assert not C.AtPaths(fake_root).test_ids.exists()


def test_download_test_images_selects_once_writes_ids_and_fetches_images_only(fake_root, spies, monkeypatch):
    monkeypatch.setattr(D.AP, "require_test_preconditions", lambda root, **kw: None)
    P = C.AtPaths(fake_root)
    rep, out = D.download_test_images(fake_root, records=recs("test", 3) + recs("val", 2))
    sel = spies["select"][0]
    assert sel["country"] == "AT" and sel["split"] == "test" and sel["allow_test"] is True
    assert sel["reason"].startswith("atpk:") and len(sel["reason"]) >= M.MIN_TEST_REASON_CHARS
    assert sel["access_log"] == P.access_log
    ids = json.loads(P.test_ids.read_text())
    assert ids["ids"] == ["AT_0001", "AT_0002", "AT_0003"] and ids["n"] == 3
    _, _, kw = spies["dl"][0]
    assert kw["kind"] == "images" and kw["min_free_bytes"] == C.MIN_FREE_BYTES
    # a second call is refused (it would write a second at_download line); --resume-images re-fetches without select
    with pytest.raises(C.AtRefusal, match="resume"):
        D.download_test_images(fake_root, records=recs("test", 3))
    assert len(spies["select"]) == 1
    D.download_test_images(fake_root, records=recs("test", 3), resume=True)
    assert len(spies["select"]) == 1 and len(spies["dl"]) == 2
    with pytest.raises(C.AtRefusal):                                  # the manifest must still match the ids file
        D.download_test_images(fake_root, records=recs("test", 2), resume=True)


def test_a_prior_at_download_line_without_an_ids_file_is_refused_before_select(fake_root, spies, monkeypatch):
    from atpk.tests.test_at_protocol import at_dl
    monkeypatch.setattr(D.AP, "require_test_preconditions", lambda root, **kw: None)
    P = C.AtPaths(fake_root)
    P.access_log.write_text(log(*fr_lines(), at_dl()))               # an earlier call died between select and test_ids.json
    with pytest.raises(C.AtRefusal, match="Fatimah"):
        D.download_test_images(fake_root, records=recs("test", 3))
    assert not spies["select"] and not spies["dl"] and not P.test_ids.exists()


def test_resume_needs_an_ids_file(fake_root, spies, monkeypatch):
    monkeypatch.setattr(D.AP, "require_test_preconditions", lambda root, **kw: None)
    with pytest.raises(C.AtRefusal, match="test_ids.json"):
        D.download_test_images(fake_root, records=recs("test", 3), resume=True)


def test_test_masks_are_refused_outright_and_the_manifest_is_never_fetched(fake_root, monkeypatch):
    monkeypatch.setattr(D.M, "fetch_manifest", lambda *a, **k: pytest.fail("fetched"))
    assert D.main(["--split", "test", "--kind", "masks", "--root", str(fake_root)]) == 2
    assert D.main(["--split", "test", "--kind", "both", "--root", str(fake_root)]) == 2
    with pytest.raises(C.AtRefusal, match="never fetches"):
        D.load_records(fake_root)


# ----------------------------------------------------------------------------- at_pins
def pins_root(root):
    P = C.AtPaths(root)
    for n in ("__init__.py", "common.py", "at_pins.py"):
        (P.atpk / n).write_text(f"# {n}")
    P.design.write_text("design")
    (P.decisions / "0014-x.md").write_text("adr")
    P.freeze_t.write_text("t")
    P.freeze_l.write_text("l")
    return P


def test_pins_write_verify_and_detect_changes(fake_root):
    P = pins_root(fake_root)
    P.freeze_l.unlink()
    with pytest.raises(C.AtRefusal):
        at_pins.write_pins(fake_root)                                  # no AT freeze -> no pins
    P.freeze_l.write_text("l")
    assert at_pins.verify_pins(fake_root)                              # no pins file yet
    doc = at_pins.write_pins(fake_root)
    assert set(doc["atpk_files"]) == {"atpk/__init__.py", "atpk/common.py", "atpk/at_pins.py"}
    assert at_pins.verify_pins(fake_root) == []
    at_pins.require_pins(fake_root)
    with pytest.raises(C.AtRefusal):
        at_pins.write_pins(fake_root)                                  # never overwritten
    (P.atpk / "common.py").write_text("# edited")
    assert any("common.py" in m for m in at_pins.verify_pins(fake_root))
    (P.atpk / "common.py").write_text("# common.py")
    (P.atpk / "new.py").write_text("# new")
    assert any("not pinned" in m for m in at_pins.verify_pins(fake_root))
    (P.atpk / "new.py").unlink()
    P.design.write_text("design 2")
    assert at_pins.verify_pins(fake_root)
    P.design.write_text("design")
    P.freeze_l.write_text("l2")
    assert at_pins.verify_pins(fake_root)
    P.freeze_l.write_text("l")
    P.freeze_x.write_text("x")                                         # an A6-px freeze appears: pins must be updated
    assert any("a6px_frozen" in m for m in at_pins.verify_pins(fake_root))
    at_pins.write_pins(fake_root, update=True)
    assert at_pins.verify_pins(fake_root) == []
    P.test_dir.mkdir(parents=True)
    P.test_reads.write_text(json.dumps({"read": 1, "status": "started"}) + "\n")
    with pytest.raises(C.AtRefusal, match="started"):
        at_pins.write_pins(fake_root, update=True)


def test_pins_main_verify(fake_root, monkeypatch):
    pins_root(fake_root)
    monkeypatch.setattr(AP, "entry_guard", lambda *a, **k: None)
    installed = []
    monkeypatch.setattr(C, "install_audit_hook", lambda ctx: installed.append(ctx))  # no real hook in this process
    assert at_pins.main(["verify", "--root", str(fake_root)]) == 2
    assert at_pins.main(["write", "--root", str(fake_root)]) == 0
    assert at_pins.main(["verify", "--root", str(fake_root)]) == 0
    assert os.path.exists(C.AtPaths(fake_root).pins)
    assert len(installed) == 3                                         # every entry point installs the hook after its guards


def test_fix1_masks_download_writes_the_amendment_lock_first_images_do_not(fake_root, spies):
    P = C.AtPaths(fake_root)
    (fake_root / "configs" / "label_touch.json").write_text(json.dumps([{"id": "R38"}]))
    prereg_setup(fake_root)
    D.download_val(fake_root, "images", records=recs("val", 3))
    assert not P.amend_lock.exists()                                  # images carry no label
    seen = {}
    real = D.download.download_chips

    def spy(records, dest, **kw):
        seen["lock_before_download"] = P.amend_lock.exists()
        return real(records, dest, **kw)

    D.download.download_chips = spy
    try:
        D.download_val(fake_root, "both", records=recs("val", 3))
    finally:
        D.download.download_chips = real
    assert seen["lock_before_download"] is True
    assert AP.check_prereg(fake_root) == []
    (P.design.parent / "extension-AT-PK-design-amend-1.md").write_text("late amendment")
    assert AP.check_prereg(fake_root)                                 # an amendment after the first mask byte is refused
