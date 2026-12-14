"""AT-T3 and AT-T3b (audit hook decisions, UNSEALED marker), prefixes, and the one subprocess test of the installed hook."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from atpk import common as C
from atpk.tests.conftest import ROOT

HOME = ROOT.parent


def ctx_for(root, *, state="before", read2=False, at_val=("AT_0001",), at_test=("AT_0900",), fr_lf=("FR_1",)):
    return C.HookContext(root=Path(root), sealed_root=Path(root) / "outside" / "sealed", fr_val_lf_ids=frozenset(fr_lf),
                         at_val_ids=frozenset(at_val), at_test_ids=frozenset(at_test), read=C.ReadState(state, read2))


def mask(root, cc, fid, part=False):
    return str(Path(root) / "data/raw/ai4boundaries/masks" / cc / f"{fid}_S2label_10m_256.tif{'.part' if part else ''}")


# ----------------------------------------------------------------------------- AT-T3
def test_at_t3_french_masks(fake_root):
    ctx = ctx_for(fake_root)
    assert C.refusal_reason(mask(fake_root, "FR", "FR_1"), ctx) is None          # a validation LF chip
    assert C.refusal_reason(mask(fake_root, "FR", "FR_777"), ctx)                # a re-downloaded test mask
    assert C.refusal_reason(mask(fake_root, "FR", "FR_777", part=True), ctx)
    assert C.refusal_reason(str(fake_root / "data/raw/ai4boundaries/masks/FR/notes.txt"), ctx)  # unrecognised name


def test_at_t3_sealed_and_reference_rasters(fake_root):
    ctx = ctx_for(fake_root)
    assert C.refusal_reason(str(fake_root / "outside/sealed/ai4boundaries-FR-test-masks/x.tif"), ctx)
    assert C.refusal_reason(str(fake_root / "outside/sealed"), ctx)
    assert C.refusal_reason(str(fake_root / "results/test/read_1/ref_rasters/FR_1.npz"), ctx)
    assert C.refusal_reason(str(fake_root / "results/test/read_1/MANIFEST.sha256"), ctx) is None
    # a sibling whose name merely starts with the same characters is not under the folder
    assert C.refusal_reason(str(fake_root / "outside/sealed-notes.txt"), ctx) is None
    assert C.refusal_reason(str(fake_root / "results/test/read_1/ref_rasters_old/a"), ctx) is None


def test_at_t3_dotdot_does_not_escape(fake_root):
    ctx = ctx_for(fake_root)
    sneaky = str(fake_root / "results/test/read_1/figures/../ref_rasters/FR_1.npz")
    assert C.refusal_reason(sneaky, ctx)


def test_at_t3_at_test_masks_by_read_state(fake_root):
    before = ctx_for(fake_root, state="before")
    started = ctx_for(fake_root, state="started")
    started.read.mark_started()                         # only the process that wrote the started line may open them
    done = ctx_for(fake_root, state="completed")
    done2 = ctx_for(fake_root, state="completed", read2=True)
    for fid in ("AT_0900",):
        for part in (False, True):
            m = mask(fake_root, "AT", fid, part)
            assert C.refusal_reason(m, before)          # before the started line (the .part file included)
            assert C.refusal_reason(m, started) is None  # the read itself downloads and opens them
            assert C.refusal_reason(m, done)             # after completed, outside --read 2
            assert C.refusal_reason(m, done2) is None    # --read 2
    # validation masks stay readable in every state
    for ctx in (before, started, done):
        assert C.refusal_reason(mask(fake_root, "AT", "AT_0001"), ctx) is None


def test_fix7_a_started_line_in_the_log_alone_never_opens_a_test_mask(fake_root):
    """A crashed read leaves 'started' in the log; another atpk process loading that state must still be refused."""
    other = ctx_for(fake_root, state="started")                      # state loaded from the log, mark_started() never called
    m = mask(fake_root, "AT", "AT_0900")
    assert C.refusal_reason(m, other) and "did not itself start" in C.refusal_reason(m, other)
    assert C.refusal_reason(mask(fake_root, "AT", "AT_0001"), other) is None     # validation masks are unaffected
    other.read.mark_started()                                        # the read process itself
    assert C.refusal_reason(m, other) is None
    # load_context never sets it
    (fake_root / "results/at/test").mkdir(parents=True)
    (fake_root / "results/at/test/test_ids.json").write_text(json.dumps({"ids": ["AT_0900"]}))
    (fake_root / "results/at/test/test_reads.jsonl").write_text(json.dumps({"read": 1, "status": "started"}) + "\n")
    ctx = C.load_context(fake_root)
    assert ctx.read.state == "started" and ctx.read.started_here is False and C.refusal_reason(m, ctx)


def test_at_t3_unknown_at_id_fails_closed(fake_root):
    assert C.refusal_reason(mask(fake_root, "AT", "AT_5555"), ctx_for(fake_root, state="started"))
    assert C.refusal_reason(mask(fake_root, "AT", "AT_5555"), ctx_for(fake_root, at_val=(), at_test=()))


def test_read_state_from_log():
    L = lambda *rows: "\n".join(json.dumps(r) for r in rows)  # noqa: E731
    assert C.read_state_from_log("") == "before"
    assert C.read_state_from_log(L({"read": 1, "status": "started"})) == "started"
    assert C.read_state_from_log(L({"read": 1, "status": "started"}, {"read": 1, "status": "completed"})) == "completed"
    # a void read goes back to "before"; the re-run is read 1 again
    assert C.read_state_from_log(L({"read": 1, "status": "started"}, {"read": 1, "status": "void"})) == "before"
    assert C.read_state_from_log(L({"read": 1, "status": "started"}, {"read": 1, "status": "void"},
                                   {"read": 1, "status": "started"})) == "started"


def test_load_context_reads_the_state_once(fake_root):
    (fake_root / "configs" / "chipsets.json").write_text(json.dumps({"lf": {"ids": ["FR_1", "FR_2"]}}))
    (fake_root / "results/at/test").mkdir(parents=True)
    (fake_root / "results/at/test/test_ids.json").write_text(json.dumps({"ids": ["AT_0900"]}))
    (fake_root / "results/at/test/test_reads.jsonl").write_text(json.dumps({"read": 1, "status": "started"}) + "\n")
    ctx = C.load_context(fake_root, at_val_ids=["AT_0001", "AT_0900"])
    assert ctx.fr_val_lf_ids == {"FR_1", "FR_2"} and ctx.at_test_ids == {"AT_0900"}
    assert ctx.at_val_ids == {"AT_0001"}            # a test id can never count as a validation id
    assert ctx.read.state == "started"


# ----------------------------------------------------------------------------- AT-T3b
def test_at_t3b_demo_layers_refused(fake_root):
    ctx = ctx_for(fake_root)
    assert C.refusal_reason(str(fake_root / "data/processed/demo/test/demo_manifest.json"), ctx)
    assert C.refusal_reason(str(fake_root / "data/processed/demo/at-test/x.json"), ctx)
    assert C.refusal_reason(str(fake_root / "data/processed/demo/val/x.json"), ctx) is None


def test_at_t3b_unsealed_marker_blocks_every_entry_point(fake_root, capsys):
    from atpk import at_chipsets, at_download, at_grids, at_pins, at_run
    marker = fake_root / "results/test/read_1/UNSEALED"
    marker.parent.mkdir(parents=True)
    marker.write_text("{}")
    r = ["--root", str(fake_root)]
    calls = [(at_run.main, ["probe"]), (at_run.main, ["probe", "--print-only"]),
             (at_download.main, ["--split", "val", "--kind", "images"]),
             (at_download.main, ["--split", "test", "--kind", "images"]),
             (at_chipsets.main, ["stage1"]), (at_chipsets.main, ["stage2"]), (at_grids.main, []),
             (at_pins.main, ["verify"]), (at_pins.main, ["write"])]
    for fn, args in calls:
        capsys.readouterr()
        assert fn(args + r) == 2, (fn.__module__, args)
        assert "UNSEALED" in capsys.readouterr().err, (fn.__module__, args)   # refused for this reason, not another
    with pytest.raises(C.AtRefusal):
        C.require_not_unsealed(fake_root)
    marker.unlink()
    C.require_not_unsealed(fake_root)  # gone: no refusal
    # without the marker the same entry points still refuse (nothing is set up), but not because of it
    for fn, args in calls:
        capsys.readouterr()
        assert fn(args + r) == 2
        assert "UNSEALED" not in capsys.readouterr().err, (fn.__module__, args)


# ----------------------------------------------------------------------------- prefixes (Appendix B)
def test_no_at_worklog_prefix_collides_with_a_french_prefix():
    for at in C.WORKLOG_AT_PREFIXES:
        for fr in C.FRENCH_PREFIXES:
            assert not at.startswith(fr), (at, fr)
            assert not fr.startswith(at), (at, fr)
    assert C.PRED_PREFIX != C.protocol.PRED_PREFIX and not C.PRED_PREFIX.startswith("PREDICTIONS test h_pred=")
    assert C.REVIEW_PREFIX != C.protocol.REVIEW_PREFIX
    assert C.GATES_EXT_PREFIX == C.protocol.EXT_PREFIX  # at-gates.md uses the French line formats on purpose


def test_frozen_v3_never_meets_an_at_validation_chip_set(fake_root):
    P = C.AtPaths(fake_root)
    with pytest.raises(C.AtRefusal):
        C.refuse_frozen_v3_on_at_val(P.freeze_t, P.chipsets_at, fake_root)
    C.refuse_frozen_v3_on_at_val(P.freeze_l, P.chipsets_at, fake_root)          # the AT freeze is fine
    C.refuse_frozen_v3_on_at_val(P.freeze_t, P.chipsets_fr, fake_root)          # French chips are fine


# ----------------------------------------------------------------------------- the installed hook (one subprocess)
def test_installed_hook_in_a_subprocess_with_tmp_roots(tmp_path):
    root = tmp_path / "proj"
    sealed = tmp_path / "sealed"
    (root / "results/test/read_1/ref_rasters").mkdir(parents=True)
    sealed.mkdir()
    (sealed / "s.txt").write_text("sealed")
    (root / "results/test/read_1/ref_rasters/r.npz").write_text("r")
    (root / "ok.txt").write_text("ok")
    code = f"""
import sys
sys.path[:0] = [{str(ROOT / 'src')!r}, {str(ROOT)!r}]
from pathlib import Path
from atpk import common as C
ctx = C.HookContext(root=Path({str(root)!r}), sealed_root=Path({str(sealed)!r}))
C.install_audit_hook(ctx)
assert open({str(root / 'ok.txt')!r}).read() == "ok"
for bad in ({str(sealed / 's.txt')!r}, {str(root / 'results/test/read_1/ref_rasters/r.npz')!r}):
    try:
        open(bad)
    except C.ForbiddenAtRead:
        pass
    else:
        raise SystemExit("not refused: " + bad)
print("HOOK OK")
"""
    env = {"PATH": "/usr/bin", "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9"}
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0 and "HOOK OK" in r.stdout, r.stderr


# ----------------------------------------------------------------------------- the EPSG:3035 check (Section 4 item 4)
def test_epsg3035_check_reads_both_wkt_dialects_and_rejects_other_crs():
    from pyproj import CRS
    from types import SimpleNamespace
    chip = lambda w: SimpleNamespace(file_id="AT_0001", crs_wkt=w)  # noqa: E731
    C.check_epsg3035(chip(CRS.from_epsg(3035).to_wkt()))                          # WKT2
    C.check_epsg3035(chip(CRS.from_epsg(3035).to_wkt(version="WKT1_GDAL")))       # WKT1
    C.check_epsg3035(chip(CRS.from_epsg(3035).to_wkt(version="WKT1_GDAL")))
    for other in (32643, 4326):
        with pytest.raises(C.CrsMismatch):
            C.check_epsg3035(chip(CRS.from_epsg(other).to_wkt()))
    with pytest.raises(C.CrsMismatch):
        C.check_epsg3035(chip("not a wkt"))
