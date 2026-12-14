"""atpk/at_read.py: AT-T4 (refusals), AT-T4b (void read), the read's outputs, extra.json, and the rehearsal checks.
Synthetic chips and masks under tmp_path; download, selection, the A6-px hook and at_tables are stubbed."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from atpk import at_download as AD
from atpk import at_predict as PR
from atpk import at_protocol as AP
from atpk import at_read as RD
from atpk import at_tables
from atpk import common as C
from atpk.tests.conftest import write_chip, write_mask
from atpk.tests.test_at_protocol import go_line
from fieldseg import aggregate as A, frozen_run, manifest as M, report

IDS = ["AT_0001", "AT_0002"]
HEX = "a" * 64
FREE_OK = lambda: 10**13  # noqa: E731
NO_PRE = lambda root, **k: None  # noqa: E731


def worklog_add(root, *lines):
    p = C.AtPaths(root).worklog
    p.write_text(p.read_text() + "\n".join(lines) + "\n")


def build_predictions(fake_root, monkeypatch, x=False):
    """Freezes, chips, test_ids, predictions (stubbed predict_split) and the worklog GO + PREDICTIONS lines."""
    from atpk.tests.test_at_predict import fake_predict_split
    P = C.AtPaths(fake_root)
    for f, arms in ((P.freeze_t, ["A1", "A6", "C6", "Amean"]), (P.freeze_l, ["A1", "A6", "C6", "Amean"])):
        f.write_text(json.dumps({"arms": {a: {"params": {"month": 4} if a == "A1" else {}} for a in arms}}))
    P.pins.write_text("{}")
    if x:
        P.freeze_x.write_text(json.dumps({"arms": {}}))
    for i in IDS:
        write_chip(P.img(i))
    P.test_ids.parent.mkdir(parents=True, exist_ok=True)
    P.test_ids.write_text(json.dumps({"ids": IDS}))
    monkeypatch.setattr(frozen_run, "predict_split", fake_predict_split)
    if x:
        monkeypatch.setattr(PR, "get_predict_x", lambda: (lambda s, f: {a: np.ones((256, 256), np.int32) for a in C.X_ARMS}))
    h = PR.run_test(fake_root, preconditions=NO_PRE)
    fj = json.loads((P.predictions_dir / "freezes.json").read_text())
    worklog_add(fake_root, go_line(fj["T"], fj["L"], fj["X"], fj["atpk_pins"], HEX), C.PRED_PREFIX + h)
    return P, h


@pytest.fixture
def ready(fake_root, monkeypatch):
    P, h = build_predictions(fake_root, monkeypatch)
    return SimpleNamespace(root=fake_root, P=P, h=h)


def fake_select(calls):
    def sel(records, **kw):
        calls.append(kw)
        return [SimpleNamespace(file_id=i) for i in IDS]
    return sel


def void_report(n=len(IDS)):
    return {"aborted": True, "abort_reason": "projected free space 1 below floor", "n_downloaded": 0, "n_failed": 0,
            "failures": [], "n_already_present": 0, "n_skipped_aborted": n}


def started_lines(P):
    return C.read_jsonl(P.test_reads) if P.test_reads.exists() else []


def patch_io(monkeypatch, rep, calls=None, order=None, masks=False):
    calls = [] if calls is None else calls
    monkeypatch.setattr(M, "select", fake_select(calls))
    monkeypatch.setattr(AD, "load_records", lambda root: [])

    def dl(root, chosen, workers=2):
        if order is not None:
            order.append("download")
        if masks:
            for i in IDS:
                write_mask(C.AtPaths(root).msk(i))
        return rep, C.AtPaths(root).test_dir / "report.json"

    monkeypatch.setattr(AD, "download_test_masks", dl)
    return calls


# ----------------------------------------------------------------------------- AT-T4: refusals before the started line
def test_at_t4_without_the_go_line_nothing_is_started(fake_root, monkeypatch):
    calls = patch_io(monkeypatch, void_report())
    with pytest.raises(C.AtRefusal, match="AP1"):
        RD.run_read(fake_root, HEX, disk_free=FREE_OK)
    assert not C.AtPaths(fake_root).test_reads.exists() and calls == []


def test_at_t4_without_the_predictions_line(ready, monkeypatch):
    calls = patch_io(monkeypatch, void_report())
    ready.P.worklog.write_text("\n".join(l for l in ready.P.worklog.read_text().splitlines()
                                         if not l.startswith(C.PRED_PREFIX)) + "\n")
    with pytest.raises(C.AtRefusal, match="PREDICTIONS"):
        RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)
    assert started_lines(ready.P) == [] and calls == []
    worklog_add(ready.root, C.PRED_PREFIX + HEX)  # a line for another hash does not count
    with pytest.raises(C.AtRefusal, match="PREDICTIONS"):
        RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)


@pytest.mark.parametrize("rows", [[{"read": 1, "status": "started"}],
                                  [{"read": 1, "status": "started"}, {"read": 1, "status": "completed"}]])
def test_at_t4_a_counted_read_one_blocks_read_one(ready, monkeypatch, rows):
    calls = patch_io(monkeypatch, void_report())
    for r in rows:
        C.append_jsonl(ready.P.test_reads, r)
    with pytest.raises(C.AtRefusal, match="read 1 is already counted"):
        RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)
    assert len(started_lines(ready.P)) == len(rows) and calls == []


def test_at_t4_read_two_needs_a_counted_read_one_and_its_go_line(ready):
    with pytest.raises(C.AtRefusal, match="without a counted read 1"):
        RD.read_gate(ready.root, 2)
    C.append_jsonl(ready.P.test_reads, {"read": 1, "status": "started"})
    with pytest.raises(C.AtRefusal, match=C.GO_READ2_PREFIX.strip()[:12]):
        RD.read_gate(ready.root, 2)
    worklog_add(ready.root, C.GO_READ2_PREFIX + "2026-12-20): go.")
    RD.read_gate(ready.root, 2)
    C.append_jsonl(ready.P.test_reads, {"read": 2, "status": "started"})
    with pytest.raises(C.AtRefusal, match="no third read"):
        RD.read_gate(ready.root, 2)


def test_at_t4_a_non_austrian_id_is_refused(ready, monkeypatch):
    calls = patch_io(monkeypatch, void_report())
    # a French id inside the hashed predictions: the hash is recomputed so only the id guard can refuse
    pdir = ready.P.predictions_dir
    for k in ("T", "L"):
        info = json.loads((pdir / k / "chips.json").read_text())
        info["predicted"][0] = "FR_0001"
        (pdir / k / "chips.json").write_text(json.dumps(info))
    h2 = frozen_run.write_manifest(pdir)
    worklog_add(ready.root, C.PRED_PREFIX + h2)
    with pytest.raises(C.AtRefusal, match="not Austrian test ids"):
        RD.run_read(ready.root, h2, preconditions=NO_PRE, disk_free=FREE_OK)
    assert started_lines(ready.P) == [] and calls == []


@pytest.mark.parametrize("what", ["freeze_on_disk", "x_key", "missing_keys"])
def test_at_t4_freezes_json_must_agree_with_disk_and_the_go_line(ready, what):
    pdir = ready.P.predictions_dir
    fj = json.loads((pdir / "freezes.json").read_text())
    if what == "freeze_on_disk":
        ready.P.freeze_l.write_text(ready.P.freeze_l.read_text() + " ")
        match = "differs from the file on disk"
    elif what == "x_key":
        fj["X"] = "c" * 64
        (pdir / "freezes.json").write_text(json.dumps(fj))
        match = "differs from the file on disk"
    else:
        del fj["atpk_pins"]
        (pdir / "freezes.json").write_text(json.dumps(fj))
        match = "keys"
    h2 = frozen_run.write_manifest(pdir)
    worklog_add(ready.root, C.PRED_PREFIX + h2)
    with pytest.raises(C.AtRefusal, match=match):
        RD.prestart(ready.root, h2, preconditions=NO_PRE, disk_free=FREE_OK)


def test_at_t4_freezes_json_must_agree_with_the_go_line_when_disk_agrees(ready):
    """freezes.json == disk, but the GO line names different hashes."""
    text = ready.P.worklog.read_text().replace(C.sha256_path(ready.P.freeze_t), "d" * 64)
    ready.P.worklog.write_text(text)
    with pytest.raises(C.AtRefusal, match="differs from the GO line"):
        RD.prestart(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)


def test_at_t4_a_freeze_directorys_arms_must_equal_its_freeze(ready):
    pdir = ready.P.predictions_dir
    info = json.loads((pdir / "L" / "chips.json").read_text())
    info["arms"] = info["arms"][:-1]
    (pdir / "L" / "chips.json").write_text(json.dumps(info))
    h2 = frozen_run.write_manifest(pdir)
    worklog_add(ready.root, C.PRED_PREFIX + h2)
    with pytest.raises(C.AtRefusal, match="arms differ"):
        RD.prestart(ready.root, h2, preconditions=NO_PRE, disk_free=FREE_OK)


def test_at_t4_a_changed_prediction_file_fails_the_manifest(ready):
    npz = next((ready.P.predictions_dir / "T" / "A6").glob("*.npz"))
    np.savez(npz, labels=np.full((256, 256), 2, np.int32))
    with pytest.raises(C.protocol.ProtocolError):
        RD.prestart(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)


@pytest.mark.parametrize("suffix", ["", ".part"])
def test_at_t4_a_test_mask_or_part_before_the_started_line_refuses(ready, monkeypatch, suffix):
    calls = patch_io(monkeypatch, void_report())
    mp = ready.P.msk("AT_0002")
    mp.parent.mkdir(parents=True, exist_ok=True)
    open(str(mp) + suffix, "wb").close()
    with pytest.raises(C.AtRefusal, match="mask exists"):
        RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)
    assert started_lines(ready.P) == [] and calls == []


def test_at_t4_projection_below_floor_plus_one_gb_refuses_before_the_started_line(ready, monkeypatch):
    calls = patch_io(monkeypatch, void_report())
    need = C.MIN_FREE_BYTES + C.PROJECTION_MARGIN_BYTES + len(IDS) * 250_000
    with pytest.raises(C.AtRefusal, match="floor \\+ 1 GB"):
        RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=lambda: need - 1)
    assert started_lines(ready.P) == [] and calls == []
    RD.prestart(ready.root, ready.h, preconditions=NO_PRE, disk_free=lambda: need)  # exactly enough passes


# ----------------------------------------------------------------------------- AT-T4b: the void read
def test_at_t4b_a_void_report_gives_status_void_and_returns_to_before(ready, monkeypatch):
    order = []
    calls = patch_io(monkeypatch, void_report(), order=order)
    ctx = SimpleNamespace(read=C.ReadState())
    res = RD.run_read(ready.root, ready.h, ctx=ctx, preconditions=NO_PRE, disk_free=FREE_OK)
    assert res["status"] == "void"
    rows = started_lines(ready.P)
    assert [r["status"] for r in rows] == ["started", "void"]
    assert C.read_state_from_log(ready.P.test_reads.read_text()) == "before"
    assert calls[0]["country"] == "AT" and calls[0]["split"] == "test" and calls[0]["allow_test"] is True
    assert ctx.read.state == "started"  # the hook state is not rewound; a re-run is a new process
    # the started line was written before the selection and before the download
    assert rows[0]["h_pred"] == ready.h and rows[0]["frozen_L_sha256"] == C.sha256_path(ready.P.freeze_l)


def test_at_t4b_started_line_is_on_disk_before_select_and_download(ready, monkeypatch):
    seen = {}

    def sel(records, **kw):
        seen["select"] = [r["status"] for r in started_lines(ready.P)]
        return [SimpleNamespace(file_id=i) for i in IDS]

    def dl(root, chosen, workers=2):
        seen["download"] = [r["status"] for r in started_lines(ready.P)]
        return void_report(), ready.P.test_dir / "r.json"

    monkeypatch.setattr(M, "select", sel)
    monkeypatch.setattr(AD, "load_records", lambda root: [])
    monkeypatch.setattr(AD, "download_test_masks", dl)
    RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)
    assert seen == {"select": ["started"], "download": ["started"]}


@pytest.mark.parametrize("change", [{"aborted": False}, {"abort_reason": "network"}, {"n_downloaded": 1}, {"n_failed": 1},
                                    {"failures": [{"id": "AT_0001"}]}, {"n_already_present": 1},
                                    {"n_skipped_aborted": len(IDS) - 1}, {"abort_reason": None}])
def test_at_t4b_any_other_report_is_not_void(change):
    assert RD.is_void_report(void_report(), len(IDS))
    assert not RD.is_void_report({**void_report(), **change}, len(IDS))


def test_at_t4b_a_counted_failure_keeps_the_started_line(ready, monkeypatch):
    rep = {**void_report(), "n_downloaded": 1, "n_skipped_aborted": 1}
    patch_io(monkeypatch, rep)
    res = RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)
    assert res["status"] == "counted-failure"
    assert [r["status"] for r in started_lines(ready.P)] == ["started"]
    assert C.read_state_from_log(ready.P.test_reads.read_text()) == "started"
    with pytest.raises(C.AtRefusal, match="already counted"):  # the next attempt is refused
        RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)


# ----------------------------------------------------------------------------- a completed read
def ok_report():
    return {"aborted": False, "abort_reason": None, "n_downloaded": len(IDS), "n_failed": 0, "failures": [],
            "n_already_present": 0, "n_skipped_aborted": 0}


def write_val_side(P):
    """results/at/val/tuples/A6.npz and the AT validation chip set centres (a selection number, not a result)."""
    t = {"A6": A.stack_tuples([{"TP": 3.0, "FP_masked": 1.0, "FP_unmasked": 1.0, "FN": 2.0}] * 3)}
    report.write_tuples(P.out_val / "tuples", t, ["AT_0101", "AT_0102", "AT_0103"])
    P.chipsets_at.write_text(json.dumps({"centres": {"AT_0101": [4_300_005.0 + 2560 * 2, 2_800_005.0]}}))


def tables_stub(captured):
    def run(args):
        captured.append(args)
        return 0
    return run


def test_completed_read_writes_tuples_extra_summary_and_calls_at_tables(ready, monkeypatch):
    patch_io(monkeypatch, ok_report(), masks=True)
    write_val_side(ready.P)
    cap = []
    worklog_add(ready.root, C.A6PX_DROP_PREFIX + "(probe guard) 2026-12-06: mean 41.5 s per chip > 30 s")   # the only drop
    ctx = SimpleNamespace(read=C.ReadState())
    res = RD.run_read(ready.root, ready.h, ctx=ctx, preconditions=NO_PRE, disk_free=FREE_OK, tables_runner=tables_stub(cap))
    assert res["status"] == "completed" and res["n_scored"] == 2
    out = ready.P.test_dir / "read_1"
    assert [r["status"] for r in started_lines(ready.P)] == ["started", "completed"]
    assert ctx.read.state == "completed"
    for k in ("T", "L"):
        for a in ("A1", "A6", "C6", "Amean"):
            assert (out / "tuples" / k / f"{a}.npz").exists()
    assert not (out / "tuples" / "X").exists()
    assert (out / "ref_rasters" / "AT_0001.npz").exists()
    assert (out / "object_tables" / "L" / "A6" / "AT_0001.json.gz").exists()
    extra = json.loads((out / "extra.json").read_text())
    assert at_tables.validate_extra(extra) == extra
    assert extra["month_L"] == "July" and extra["a6px"] == "approved" and extra["probe_drop_seconds"] == 41.5
    assert extra["lf_country"] == {"T": "French", "L": "Austrian"}
    assert extra["fr_a6_read1_f1_masked"] == at_tables.FR_A6_READ1_F1_MASKED
    assert extra["at_val_a6_L_f1_masked"] == pytest.approx(2 / 3)
    assert extra["exclusions"] == {"empty": [], "guard_failed": [], "chip_rule": []}
    args = cap[0]
    assert args[args.index("--out-dir") + 1] == str(out) and "--tuples-X" not in args
    assert json.loads((out / "summary.json").read_text())["n_scored"] == 2
    frozen_run.check_manifest(out, frozen_run.write_manifest(out))


def test_completed_read_with_a6px_scores_x_and_passes_tuples_x(fake_root, monkeypatch):
    P, h = build_predictions(fake_root, monkeypatch, x=True)
    patch_io(monkeypatch, ok_report(), masks=True)
    write_val_side(P)
    cap = []
    res = RD.run_read(fake_root, h, preconditions=NO_PRE, disk_free=FREE_OK, tables_runner=tables_stub(cap))
    assert res["status"] == "completed"
    out = P.test_dir / "read_1"
    for f in ("A6px", "C6x", "A6px_at_T"):
        assert (out / "tuples" / "X" / f"{f}.npz").exists()
    assert (out / "object_tables" / "X" / "A6px" / "AT_0001.json.gz").exists()
    assert json.loads((out / "extra.json").read_text())["a6px"] == "approved"
    assert "--tuples-X" in cap[0]
    # the same tuples as at_tables will read them back, in one chip order
    tabs, ids = report.read_tuples(out / "tuples" / "X")
    assert ids == IDS and set(tabs) == {"A6px", "C6x", "A6px_at_T"}


def test_a_failing_at_tables_still_counts_the_read(ready, monkeypatch):
    patch_io(monkeypatch, ok_report(), masks=True)
    write_val_side(ready.P)
    worklog_add(ready.root, C.A6PX_DROP_PREFIX + "(probe guard) 2026-12-06: mean 41.5 s per chip > 30 s")
    with pytest.raises(C.AtRefusal, match="at_tables failed"):
        RD.run_read(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK, tables_runner=lambda a: 1)
    assert [r["status"] for r in started_lines(ready.P)] == ["started"]


def test_an_empty_mask_is_classified_and_not_scored(ready, monkeypatch):
    patch_io(monkeypatch, ok_report())
    write_mask(ready.P.msk("AT_0001"))
    write_mask(ready.P.msk("AT_0002"), "empty")
    loader = report.make_mask_loader(ready.P)
    assert RD.classify_masks(IDS, loader) == (["AT_0002"], {}, ["AT_0001"])
    write_mask(ready.P.msk("AT_0002"), "misaligned")
    empty, failed, scored = RD.classify_masks(IDS, loader)
    assert scored == ["AT_0001"] and list(failed) == ["AT_0002"]


def test_a6px_dropped_reads_the_seconds_and_omits_tuples_x(ready, monkeypatch):
    write_val_side(ready.P)
    worklog_add(ready.root, C.A6PX_DROP_PREFIX + "(probe guard): mean 41.5 s per chip")
    extra, mode = RD.build_extra(ready.root, frozen_L=json.loads(ready.P.freeze_l.read_text()), scored_centres={},
                                 empty=[], failed={}, pre_excl={})
    assert extra["probe_drop_seconds"] == 41.5 and extra["a6px"] == "approved" and mode == "approved"
    worklog_add(ready.root, C.A6PX_DROP_PREFIX + "no seconds here")
    with pytest.raises(C.AtRefusal, match="mean"):
        RD.build_extra(ready.root, frozen_L=json.loads(ready.P.freeze_l.read_text()), scored_centres={}, empty=[],
                       failed={}, pre_excl={})


def test_b1_there_is_no_rejected_mode_and_no_flag(ready):
    write_val_side(ready.P)
    fz = json.loads(ready.P.freeze_l.read_text())
    with pytest.raises(C.AtRefusal, match="neither"):          # no drop line, no freeze: refused, never 'rejected'
        RD.build_extra(ready.root, frozen_L=fz, scored_centres={}, empty=[], failed={}, pre_excl={})
    with pytest.raises(TypeError):
        RD.build_extra(ready.root, frozen_L=fz, scored_centres={}, empty=[], failed={}, pre_excl={}, a6px_approved=False)
    for fn in (RD.run_read, RD.prestart):
        assert "a6px_approved" not in fn.__code__.co_varnames[:fn.__code__.co_argcount + fn.__code__.co_kwonlyargcount]
    import atpk.at_predict as PRD
    assert "a6px_approved" not in PRD.run_test.__code__.co_varnames[:PRD.run_test.__code__.co_argcount
                                                                    + PRD.run_test.__code__.co_kwonlyargcount]
    for mod in (RD, PRD):
        with pytest.raises(SystemExit):
            mod.main(["--root", str(ready.root), "--a6px-rejected"])


def test_b1_a_missing_freeze_with_an_a6px_selection_on_disk_is_not_a_quiet_m6(ready):
    """The review's scenario: A6-px selections exist, the freeze was never copied to configs, the GO line says 'none'."""
    write_val_side(ready.P)
    ready.P.at_a6px.mkdir(parents=True)
    (ready.P.at_a6px / "selection.json").write_text("{}")
    with pytest.raises(C.AtRefusal):                           # build_extra: no drop line, no freeze: refused
        RD.build_extra(ready.root, frozen_L=json.loads(ready.P.freeze_l.read_text()), scored_centres={}, empty=[],
                       failed={}, pre_excl={})
    assert any("a6px_frozen.json must exist" in m for m in AP.check_ap6(ready.root))   # and AP6 refuses the read


def test_fix6_a_drop_line_with_the_freeze_file_is_refused_not_resolved(ready):
    write_val_side(ready.P)
    worklog_add(ready.root, C.A6PX_DROP_PREFIX + "(probe guard) 2026-12-06: mean 41.5 s per chip > 30 s")
    fz = json.loads(ready.P.freeze_l.read_text())
    RD.build_extra(ready.root, frozen_L=fz, scored_centres={}, empty=[], failed={}, pre_excl={})     # alone: fine
    ready.P.freeze_x.write_text("{}")
    with pytest.raises(C.AtRefusal, match="both exist"):
        RD.build_extra(ready.root, frozen_L=fz, scored_centres={}, empty=[], failed={}, pre_excl={})


def test_fix3_score_x_scores_only_the_arms_it_is_given(fake_root, monkeypatch):
    from atpk.tests.conftest import write_chip
    P = C.AtPaths(fake_root)
    for i in IDS:
        write_chip(P.img(i))
        write_mask(P.msk(i))
    d = tmp = P.rehearsal_dir / "L" / "predictions" / "X"
    for stem in ("A6px", "C6x"):                               # no A6px_at_T directory at all
        (d / stem).mkdir(parents=True)
        for i in IDS:
            np.savez(d / stem / f"{i}.npz", labels=np.ones((256, 256), np.int32))
    loader = report.make_mask_loader(P)
    got = RD.score_x(d, IDS, loader, arms=("A6-px", "C6x"))
    assert set(got) == {"A6-px", "C6x"}
    with pytest.raises(FileNotFoundError):                    # the default (test read) would need the third arm
        RD.score_x(d, IDS, loader)


def test_exposure_counts_use_the_french_gap_rule():
    val = {"v": [0.0, 0.0]}
    test = {"a": [2560.0, 0.0], "b": [2560.0 + 1.0, 0.0], "c": [5120.0, 0.0], "d": [5120.0 + 1.0, 0.0], "e": [9000.0, 0.0]}
    d = RD.exposure_counts(test, val)
    assert d == {"within_gap_2560m": 3, "adjacent_0m": 1}


def test_parse_drop_seconds():
    assert RD.parse_drop_seconds("A6-px dropped (probe guard) ...: mean 12 s per chip") == 12.0


# ----------------------------------------------------------------------------- rehearsal helpers
def test_exact_diff_is_bitwise_and_nan_equal():
    a = {"x": [1.0, float("nan"), {"y": 0.1 + 0.2}], "n": 3}
    b = {"x": [1.0, float("nan"), {"y": 0.1 + 0.2}], "n": 3}
    n, bad = RD.exact_diff(a, b)
    assert bad is None and n == 4
    b["x"][2]["y"] = 0.30000000000000004 + 5e-17
    assert RD.exact_diff(a, b)[1] == "/x[2]/y"
    assert RD.exact_diff({"a": 1}, {"a": 1.0})[1] == "/a"          # int vs float is a difference
    assert RD.exact_diff({"a": 1}, {"b": 1})[1] is not None
    assert RD.exact_diff({"a": [1]}, {"a": (1,)})[1] is None


def _tab(rng, n=30):
    tp = rng.integers(1, 20, n).astype(float)
    return A.stack_tuples([{"TP": t, "FP_masked": 2.0, "FP_unmasked": 3.0, "FN": 1.0} for t in tp])


def test_identity_checks_hold_when_both_slots_hold_one_freeze():
    keys = ("H-T", "H-L", "S1", "S4")
    st = {k: {"point": 0.5, "ci95": (0.1, 0.9), "p_raw": 0.2} for k in keys}
    res = {"stats": st}
    tabs = {"A6": _tab(np.random.default_rng(1)), "A1": _tab(np.random.default_rng(2))}
    fz = {"arms": {"A6": {}, "A1": {}}}
    out = RD.identity_checks(res, tabs, tabs, fz, fz, A.boot_indices(30, B=50))
    assert out == {"S1 == S4": True, "H-T == H-L": True, "cross-freeze deltas exactly 0, CI [0, 0]": True}
    res["stats"]["S4"] = {**st["S4"], "p_raw": 0.2000000001}
    assert RD.identity_checks(res, tabs, tabs, fz, fz, A.boot_indices(30, B=50))["S1 == S4"] is False


def test_finalize_writes_check_json_that_ap4_accepts(fake_root):
    P = C.AtPaths(fake_root)
    for f in (P.freeze_t, P.freeze_l):
        f.write_text(json.dumps({"arms": {}}))
    for p in ("L", "T"):
        d = P.rehearsal_dir / p
        d.mkdir(parents=True)
        s6 = d / RD.SECTION6_NAME[p]
        s6.write_text("{}")
        (d / "path_check.json").write_text(json.dumps({
            "path": p, "exact": True, "n_values_compared": 10, "first_mismatch": None,
            "identity_checks": {"S1 == S4": True}, "frozen_sha256": C.sha256_path(P.freeze_l if p == "L" else P.freeze_t),
            "reference": "x", "section6_output": {"path": s6.relative_to(P.root).as_posix(), "sha256": C.sha256_path(s6)}}))
    doc = RD.finalize_rehearsal(fake_root)
    assert doc[C.CHECK_EXACT] is True and doc["n_values_compared"] == 20
    assert AP.check_ap4(fake_root) == []
    with pytest.raises(C.AtRefusal, match="exists"):
        RD.finalize_rehearsal(fake_root)


def test_finalize_is_not_exact_when_a_path_mismatches_or_an_identity_fails(fake_root):
    P = C.AtPaths(fake_root)
    for f in (P.freeze_t, P.freeze_l):
        f.write_text("{}")
    for p, ex, ident in (("L", False, True), ("T", True, False)):
        d = P.rehearsal_dir / p
        d.mkdir(parents=True)
        (d / "s.json").write_text("{}")
        (d / "path_check.json").write_text(json.dumps({
            "exact": ex, "n_values_compared": 1, "first_mismatch": "/T1" if not ex else None,
            "identity_checks": {"k": ident}, "frozen_sha256": C.sha256_path(P.freeze_l if p == "L" else P.freeze_t),
            "reference": "x", "section6_output": {"path": f"results/at/rehearsal/{p}/s.json", "sha256": "0" * 64}}))
    assert RD.finalize_rehearsal(fake_root)[C.CHECK_EXACT] is False
    with pytest.raises(C.AtRefusal, match="missing"):
        RD.finalize_rehearsal(C.AtPaths(fake_root.parent / "nowhere").root)


def test_main_refusals_without_flags(fake_root):
    assert RD.main(["--root", str(fake_root)]) == 2
    assert RD.main(["--root", str(fake_root), "--rehearse-val"]) == 2
    assert RD.main(["--root", str(fake_root), "--finalize"]) == 2


# ----------------------------------------------------------------------------- rehearse_path glue (scoring stubbed)
def _rehearsal_setup(fake_root, monkeypatch, mine, ref):
    P = C.AtPaths(fake_root)
    P.freeze_l.write_text(json.dumps({"arms": {"A6": {}}}))
    P.chipsets_at.write_text(json.dumps({"lf": {"ids": IDS}, "scored": {"ids": IDS}, "empty_lf": [], "guard_failed": []}))
    pdir = P.rehearsal_dir / "L" / "predictions"
    pdir.mkdir(parents=True)
    (pdir / "chips.json").write_text(json.dumps({"predicted": IDS, "centres": {i: [0.0, 0.0] for i in IDS},
                                                 "exclusions": {}, "arms": ["A6"]}))
    h = frozen_run.write_manifest(pdir)
    monkeypatch.setattr(C, "require_row", lambda root, row: None)
    monkeypatch.setattr(report, "make_mask_loader", lambda P_: (lambda f: None))
    monkeypatch.setattr(RD, "classify_masks", lambda ids, loader: ([], {}, sorted(ids)))
    monkeypatch.setattr(report, "evaluate_split", lambda *a, **k: {"tuples": {}, "per_parcel": {}, "extras": {}, "idx": None,
                                                                    "block": None})
    monkeypatch.setattr(report, "base_axes_for", lambda cfg, fz: {})
    monkeypatch.setattr(report, "build_tables", lambda *a, **k: mine)
    monkeypatch.setattr(RD, "section6_rehearsal", lambda path, *a, **k: (a[-1].write_text("{}"), {"S1 == S4": True})[1])
    monkeypatch.setattr(C, "install_audit_hook", lambda ctx: None)
    return P, h


def test_rehearse_path_compares_comparable_keys_bitwise(fake_root, monkeypatch):
    ref = {"T1": {"A6": {"F1": [0.1 + 0.2, 0.2, 0.4]}}, "holm": [0.05], "title": "ignored"}
    P, h = _rehearsal_setup(fake_root, monkeypatch, json.loads(json.dumps(ref)), ref)
    doc = RD.rehearse_path(fake_root, "L", h, ref_tables=ref)
    assert doc["exact"] is True and doc["first_mismatch"] is None and doc["n_values_compared"] >= 4
    assert doc["identity_checks"] == {"S1 == S4": True}
    assert [r["status"] for r in C.read_jsonl(P.rehearsal_reads)] == ["started", "completed"]


def test_rehearse_path_reports_the_first_differing_value(fake_root, monkeypatch):
    ref = {"T1": {"A6": {"F1": [0.3, 0.2, 0.4]}}}
    mine = {"T1": {"A6": {"F1": [0.3 + 1e-16, 0.2, 0.4]}}}
    P, h = _rehearsal_setup(fake_root, monkeypatch, mine, ref)
    doc = RD.rehearse_path(fake_root, "L", h, ref_tables=ref)
    assert doc["exact"] is False and doc["first_mismatch"] == "T1/A6/F1[0]"


def test_rehearse_path_refuses_predictions_that_are_not_the_lf_set(fake_root, monkeypatch):
    ref = {"T1": 1}
    P, h = _rehearsal_setup(fake_root, monkeypatch, ref, ref)
    pdir = P.rehearsal_dir / "L" / "predictions"
    (pdir / "chips.json").write_text(json.dumps({"predicted": IDS[:1], "centres": {}, "exclusions": {}, "arms": ["A6"]}))
    h2 = frozen_run.write_manifest(pdir)
    with pytest.raises(C.AtRefusal, match="not exactly the LF chips"):
        RD.rehearse_path(fake_root, "L", h2, ref_tables=ref)


# ----------------------------------------------------------------------------- AT-T4 additions: the X freeze, a trailing PREDICTIONS line
def test_at_t4_x_directory_without_an_x_freeze_is_refused(ready):
    pdir = ready.P.predictions_dir
    (pdir / "X").mkdir()
    h2 = frozen_run.write_manifest(pdir)
    worklog_add(ready.root, C.PRED_PREFIX + h2)
    with pytest.raises(C.AtRefusal, match="names no A6-px freeze"):
        RD.prestart(ready.root, h2, preconditions=NO_PRE, disk_free=FREE_OK)


def test_at_t4_x_arms_must_equal_the_x_arm_list(fake_root, monkeypatch):
    P, h = build_predictions(fake_root, monkeypatch, x=True)
    RD.prestart(fake_root, h, preconditions=NO_PRE, disk_free=FREE_OK)          # consistent: passes
    info = json.loads((P.predictions_dir / "X" / "chips.json").read_text())
    info["arms"] = info["arms"][:-1]
    (P.predictions_dir / "X" / "chips.json").write_text(json.dumps(info))
    h2 = frozen_run.write_manifest(P.predictions_dir)
    worklog_add(fake_root, C.PRED_PREFIX + h2)
    with pytest.raises(C.AtRefusal, match="predictions/X/chips.json arms differ"):
        RD.prestart(fake_root, h2, preconditions=NO_PRE, disk_free=FREE_OK)


def test_at_t4_the_predictions_line_must_end_at_the_hash(ready):
    ready.P.worklog.write_text("\n".join(l + " trailing" if l.startswith(C.PRED_PREFIX) else l
                                         for l in ready.P.worklog.read_text().splitlines()) + "\n")
    with pytest.raises(C.AtRefusal, match="PREDICTIONS"):
        RD.prestart(ready.root, ready.h, preconditions=NO_PRE, disk_free=FREE_OK)


def test_at_t4_the_audit_hook_state_is_started_before_any_mask_work(ready, monkeypatch):
    patch_io(monkeypatch, void_report())
    ctx = SimpleNamespace(read=C.ReadState())
    assert ctx.read.state == "before"
    RD.run_read(ready.root, ready.h, ctx=ctx, preconditions=NO_PRE, disk_free=FREE_OK)
    assert ctx.read.state == "started"


def test_a_counted_failure_marks_started_and_never_completed(ready, monkeypatch):
    patch_io(monkeypatch, {**void_report(), "aborted": False, "n_failed": 1, "n_skipped_aborted": 0})
    ctx = SimpleNamespace(read=C.ReadState())
    assert RD.run_read(ready.root, ready.h, ctx=ctx, preconditions=NO_PRE, disk_free=FREE_OK)["status"] == "counted-failure"
    assert ctx.read.state == "started"


# ----------------------------------------------------------------------------- the Section 6 rehearsal (real at_tables)
def _s6_inputs(n=40, with_x=False):
    rng = np.random.default_rng(7)

    def tab():
        return A.stack_tuples([{"TP": float(rng.integers(1, 30)), "FP_masked": float(rng.integers(0, 9)),
                                "FP_unmasked": float(rng.integers(0, 9)), "FN": float(rng.integers(0, 9))} for _ in range(n)])

    arms = ["A6", "A1", "Amean", "C6"]
    tup = {a: tab() for a in arms}
    ids = [f"AT_{i:04d}" for i in range(n)]
    cen = {i: [4_300_000.0 + 3000 * k, 2_800_000.0] for k, i in enumerate(ids)}
    fz = {"arms": {a: {"params": {"month": 4} if a == "A1" else {}} for a in arms}}
    x = {"A6-px": tab(), "C6x": tab()} if with_x else None
    return tup, x, ids, cen, fz


@pytest.mark.parametrize("path,with_x", [("T", False), ("L", True)])
def test_section6_rehearsal_emits_the_full_structure_with_null_outcomes_and_passes_identity(tmp_path, path, with_x):
    tup, x, ids, cen, fz = _s6_inputs(with_x=with_x)
    out = tmp_path / "s6.json"
    checks = RD.section6_rehearsal(path, tup, x, ids, cen, fz, out)
    assert checks == {"S1 == S4": True, "S2 == S5": True, "S3 == S6": True, "H-T == H-L": True,
                      "cross-freeze deltas exactly 0, CI [0, 0]": True}
    doc = json.loads(out.read_text())
    assert doc["heading"] == RD.VOID_HEADING and doc["path"] == path and doc["n"] == len(ids)
    assert doc["m"] == (9 if with_x else 6)
    assert doc["items"] and all(v is None for v in doc["items"].values())          # every declared outcome null
    assert doc["sentences"] and all({"id", "text"} <= set(s) for s in doc["sentences"])   # slots filled (design 5.6)
    assert ("S9" in doc["stats"]) == with_x
    if not with_x:
        assert doc["contrasts_7_9"] == {"value": None, "note": "not applicable"}
    assert (("T := L" in doc["mode"]) if path == "L" else ("L := T" in doc["mode"]))


def test_identity_check_fails_when_the_two_slots_differ():
    tup, _, ids, cen, fz = _s6_inputs()
    from atpk import at_tables
    resT = at_tables.run(tup, tup, ids, cen, fz, fz, month_L="April", a6px_approved=False)
    other = {**tup, "A6": {k: v[::-1].copy() for k, v in tup["A6"].items()}}   # same pooled counts, other chip order
    res2 = at_tables.run(tup, other, ids, cen, fz, fz, month_L="April", a6px_approved=False)
    idx = A.boot_indices(len(ids))
    assert not all(RD.identity_checks(res2, tup, other, fz, fz, idx).values())
    assert all(RD.identity_checks(resT, tup, tup, fz, fz, idx).values())


def test_rn1_the_l_rehearsal_passes_only_the_local_x_arms_to_score_x(fake_root, monkeypatch):
    ref = {"T1": 1}
    P, h = _rehearsal_setup(fake_root, monkeypatch, ref, ref)
    P.freeze_x.write_text(json.dumps({"arms": {}}))
    seen = []
    monkeypatch.setattr(RD, "score_x", lambda pred_dir, scored, loader, arms=C.X_ARMS: seen.append((pred_dir.name, arms)) or {})
    RD.rehearse_path(fake_root, "L", h, ref_tables=ref)
    assert seen == [("X", ("A6-px", "C6x"))]          # never A6-px@T on Austrian validation chips
