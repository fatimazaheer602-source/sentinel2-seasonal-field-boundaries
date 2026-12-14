"""AT-T4c (AP7), AT-T4d (AP6, A6-px order, amendment lock) and the other preconditions, on synthetic worklogs and logs."""

import hashlib
import json
from pathlib import Path

import pytest

from atpk import at_protocol as AP
from atpk import common as C
from atpk.tests.conftest import no_verify

H = lambda s: hashlib.sha256(s.encode()).hexdigest()  # noqa: E731
FR = ["2026-12-02T11:23:35+00:00", "2026-12-02T11:25:48+00:00", "2026-12-02T11:42:52+00:00"]


def line(utc, country, split, argv, reason, n="319", limit="None"):
    return "\t".join([utc, country, split, n, limit, argv, reason])


def fr_lines():
    return [line(u, "FR", "test", "scripts/predict_test.py --frozen x", "G8 test read step", "296") for u in FR]


def at_dl(utc="2026-12-05T10:00:00+00:00", reason="atpk: AT test images"):
    return line(utc, "AT", "test", "/x/applied ml/project/atpk/at_download.py --split test --kind images", reason)


def at_rd(utc="2026-12-05T12:00:00+00:00", reason="atpk: the single read"):
    return line(utc, "AT", "test", "atpk/at_read.py --predictions-sha256 abc", reason)


def log(*lines):
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------- AT-T4c
def test_at_t4c_french_lines_pass():
    assert AP.ap7_problems(log(*fr_lines())) == []


def test_at_t4c_a_fourth_french_test_line_is_refused():
    extra = line("2026-12-06T09:00:00+00:00", "FR", "test", "scripts/predict_test.py", "again")
    assert AP.ap7_problems(log(*fr_lines(), extra))
    dup = fr_lines() + [fr_lines()[0]]
    assert AP.ap7_problems(log(*dup))


def test_at_t4c_missing_french_line_is_reported():
    assert AP.ap7_problems(log(*fr_lines()[:2]))


def test_at_t4c_austrian_ordinal_rule():
    assert AP.ap7_problems(log(*fr_lines(), at_dl())) == []
    assert AP.ap7_problems(log(*fr_lines(), at_dl(), at_rd()), n_reads_started=1) == []
    # a line naming the downloader's path with spaces still counts as the downloader
    assert "applied ml" in at_dl()
    # an AT test line before the first at_download.py line
    assert AP.ap7_problems(log(*fr_lines(), at_rd(), at_dl()), n_reads_started=1)
    # a second at_download.py line
    assert AP.ap7_problems(log(*fr_lines(), at_dl(), at_dl("2026-12-05T11:00:00+00:00")))
    # a read line without a started read
    assert AP.ap7_problems(log(*fr_lines(), at_dl(), at_rd()), n_reads_started=0)
    # two read lines are fine only for two started reads (a void read 1 and its re-run)
    two = log(*fr_lines(), at_dl(), at_rd(), at_rd("2026-12-05T13:00:00+00:00"))
    assert AP.ap7_problems(two, n_reads_started=1)
    assert AP.ap7_problems(two, n_reads_started=2) == []


def test_at_t4c_other_scripts_and_reasons_are_refused():
    other = line("2026-12-05T11:00:00+00:00", "AT", "test", "atpk/at_predict.py --x", "atpk: nope")
    assert AP.ap7_problems(log(*fr_lines(), at_dl(), other))
    stray = line("2026-12-05T11:00:00+00:00", "AT", "test", "src/fieldseg/download.py --country AT --split test", "x")
    assert AP.ap7_problems(log(*fr_lines(), stray))                       # also not first: wrong script first
    assert AP.ap7_problems(log(*fr_lines(), at_dl(reason="no prefix here")))
    assert AP.ap7_problems(log(*fr_lines(), line("2026-12-05T11:00:00+00:00", "ES", "test", "a", "b")))
    assert AP.ap7_problems(log(*fr_lines(), "too\tfew\tfields"))


def test_ap7_reads_started_lines_from_the_read_log(fake_root):
    P = C.AtPaths(fake_root)
    P.access_log.write_text(log(*fr_lines(), at_dl(), at_rd()))
    assert AP.check_ap7(fake_root)                                  # no started read yet
    C.append_jsonl(P.test_reads, {"read": 1, "status": "started"})
    assert AP.check_ap7(fake_root) == []


# ----------------------------------------------------------------------------- AT-T4d: AP6 and the order of R42/R43
def worklog(root, *lines):
    p = C.AtPaths(root).worklog
    p.write_text(p.read_text() + "\n".join(lines) + "\n")


def test_at_t4d_drop_line_is_refused_after_a_score_file_exists(fake_root):
    P = C.AtPaths(fake_root)
    worklog(fake_root, C.A6PX_DROP_PREFIX + "2026-12-06: mean 41 s per chip > 30 s")
    assert AP.a6px_drop_allowed(fake_root) and AP.check_ap6(fake_root) == []
    for d in (P.fr_a6px, P.at_a6px):
        d.mkdir(parents=True, exist_ok=True)
        (d / "selection.json").write_text("{}")
        assert not AP.a6px_drop_allowed(fake_root)
        assert AP.check_ap6(fake_root)
        (d / "selection.json").unlink()
    assert AP.check_ap6(fake_root) == []
    # the E1 timing is not a score file
    P.a6px_timing.parent.mkdir(parents=True)
    P.a6px_timing.write_text("{}")
    assert AP.a6px_drop_allowed(fake_root)


def test_ap6_without_a_drop_line_needs_the_freeze_named_in_the_go_line(fake_root):
    P = C.AtPaths(fake_root)
    assert AP.check_ap6(fake_root)                                  # approved, nothing built, no drop line
    P.freeze_x.write_text("{}")
    assert AP.check_ap6(fake_root)                                  # built, but no GO line names it
    x = C.sha256_path(P.freeze_x)
    worklog(fake_root, C.GO_READ_PREFIX + f"2026-12-07): \"go\". AT read 1; transfer configs/frozen_v3.json sha256={H('t')}; "
            f"local configs/at/frozen.json sha256={H('l')}; A6-px configs/at/a6px_frozen.json sha256={x}; "
            f"pins configs/at/atpk_pins.json sha256={H('p')}; pre-registration sha256={H('d')}.")
    assert AP.check_ap6(fake_root) == []
    assert AP.check_ap6(fake_root, a6px_approved=False) == []


def test_at_t4d_r42_needs_the_probe_line_and_r43_needs_the_french_selection(fake_root):
    P = C.AtPaths(fake_root)
    assert AP.check_a6px_order(fake_root, "R42")
    worklog(fake_root, C.A6PX_PROBE_PREFIX + "2026-12-06: mean 9.0 s per chip (first 6 AT LF chips)")
    assert AP.check_a6px_order(fake_root, "R42") == []
    assert AP.check_a6px_order(fake_root, "R43")                    # results/fr-a6px/selection.json is absent
    P.fr_a6px.mkdir(parents=True)
    (P.fr_a6px / "selection.json").write_text("{}")
    assert AP.check_a6px_order(fake_root, "R43") == []
    worklog(fake_root, C.A6PX_DROP_PREFIX + "2026-12-06: ...")
    assert AP.check_a6px_order(fake_root, "R42")                    # dropped: not built
    with pytest.raises(ValueError):
        AP.check_a6px_order(fake_root, "R45")


def prereg_setup(root):
    P = C.AtPaths(root)
    P.design.write_text("design v1")
    adr = P.decisions / "0014-test-adr.md"
    adr.write_text("adr v1")
    worklog(root, f"{C.PREREG_PREFIX}{C.sha256_path(P.design)} adr0014 sha256={C.sha256_path(adr)}")
    return P, adr


def test_at_t4d_changed_design_or_adr_after_the_preflight_is_refused(fake_root):
    P, adr = prereg_setup(fake_root)
    assert AP.check_prereg(fake_root) == []
    AP.write_amendment_lock(fake_root)                                # the lock precedes any mask in the real flow
    P.out_val.mkdir(parents=True, exist_ok=True)
    P.preflight_at.write_text(json.dumps({C.PREFLIGHT_DESIGN_KEY: C.sha256_path(P.design),
                                          C.PREFLIGHT_ADR_KEY: C.sha256_path(adr)}))
    assert AP.check_prereg(fake_root) == []
    P.design.write_text("design v2")
    assert AP.check_prereg(fake_root)
    P.design.write_text("design v1")
    adr.write_text("adr v2")
    assert AP.check_prereg(fake_root)
    # editing the PREREG line to match the new files does not help once the preflight holds the old hashes
    P.worklog.write_text("")
    worklog(fake_root, f"{C.PREREG_PREFIX}{C.sha256_path(P.design)} adr0014 sha256={C.sha256_path(adr)}")
    assert any("mask_preflight_at.json" in m for m in AP.check_prereg(fake_root))


def test_prereg_line_required_and_unique(fake_root):
    P = C.AtPaths(fake_root)
    P.design.write_text("d")
    (P.decisions / "0014-x.md").write_text("a")
    assert AP.check_prereg(fake_root)                               # no PREREG line
    worklog(fake_root, C.PREREG_PREFIX + "zz adr0014 sha256=zz")
    assert AP.check_prereg(fake_root)                               # malformed
    P.worklog.write_text("")
    prereg_setup(fake_root)
    worklog(fake_root, C.PREREG_PREFIX + H("x") + " adr0014 sha256=" + H("y"))
    assert AP.check_prereg(fake_root)                               # two lines


# ----------------------------------------------------------------------------- other preconditions
def go_line(t, l, x, pins, prereg):
    xs = f"configs/at/a6px_frozen.json sha256={x}" if x else "none"
    return (C.GO_READ_PREFIX + f"2026-12-07): \"go\". AT read 1; transfer configs/frozen_v3.json sha256={t}; "
            f"local configs/at/frozen.json sha256={l}; A6-px {xs}; pins configs/at/atpk_pins.json sha256={pins}; "
            f"pre-registration sha256={prereg}.")


def test_parse_go_read():
    g = AP.parse_go_read(go_line(H("t"), H("l"), None, H("p"), H("d")))
    assert g == {"t": H("t"), "l": H("l"), "x": None, "pins": H("p"), "prereg": H("d")}
    assert AP.parse_go_read(go_line(H("t"), H("l"), H("x"), H("p"), H("d")))["x"] == H("x")
    assert AP.parse_go_read("GO AT-test-read (Fatimah, 2026-12-07): go") is None


def test_ap1_needs_the_line_and_the_preregistration_hash(fake_root):
    P, _ = prereg_setup(fake_root)
    assert AP.check_ap1(fake_root)                                   # no GO line
    worklog(fake_root, go_line(H("t"), H("l"), None, H("p"), H("wrong")))
    assert AP.check_ap1(fake_root)                                   # hash is not the design's
    P.worklog.write_text("")
    P, _ = prereg_setup(fake_root)
    worklog(fake_root, go_line(H("t"), H("l"), None, H("p"), C.sha256_path(P.design)))
    assert AP.check_ap1(fake_root) == []
    # the second-read prefix is a different line
    assert not C.GO_READ2_PREFIX.startswith(C.GO_READ_PREFIX)


def test_ap2_code_files_must_match_frozen_v3():
    t = {"code_files": {"src/fieldseg/a.py": "1", "configs/chipsets.json": "x", "scripts/b.py": "2"}}
    l = {"code_files": {"src/fieldseg/a.py": "1", "configs/chipsets.json": "DIFFERENT", "scripts/b.py": "2"}}
    assert AP.code_files_problems(l, t) == []                         # a config entry may differ
    l["code_files"]["scripts/b.py"] = "3"
    assert AP.code_files_problems(l, t)
    assert AP.code_files_problems({"code_files": {}}, t)              # a .py entry missing on one side


def test_ap2_reports_a_failing_verify(fake_root):
    P = C.AtPaths(fake_root)
    P.freeze_t.write_text(json.dumps({"code_files": {}}))
    P.freeze_l.write_text(json.dumps({"code_files": {}}))

    def boom(*a, **k):
        raise C.protocol.ProtocolError("code changed since the freeze")

    out = AP.check_ap2(fake_root, boom)
    assert any("verify_frozen(frozen_v3)" in m for m in out) and any("pins" in m or "atpk_pins" in m for m in out)


def test_ap3_needs_every_guard_file_hash_on_one_review_line(fake_root):
    P = C.AtPaths(fake_root)
    assert AP.check_ap3(fake_root, False)                              # files missing
    shas = []
    for n in AP.GUARD_FILES:
        (P.atpk / n).write_text(f"# {n}")
        shas.append(C.sha256_path(P.atpk / n))
    assert AP.check_ap3(fake_root, False)                              # no review line
    worklog(fake_root, C.REVIEW_PREFIX + "2026-12-07): READY; " + " ".join(shas[:-1]))
    assert AP.check_ap3(fake_root, False)                              # one hash missing
    worklog(fake_root, C.REVIEW_PREFIX + "2026-12-07): READY; " + " ".join(shas))
    assert AP.check_ap3(fake_root, False) == []
    assert AP.check_ap3(fake_root, True)                               # a6px.py now needed too
    (P.atpk / "a6px.py").write_text("# a6px")
    worklog(fake_root, C.REVIEW_PREFIX + "2026-12-08): READY; " + " ".join(shas) + " " + C.sha256_path(P.atpk / "a6px.py"))
    assert AP.check_ap3(fake_root, True) == []
    (P.atpk / "common.py").write_text("# changed after review")
    assert AP.check_ap3(fake_root, False)


def test_ap3_requires_a_ready_verdict_on_the_line(fake_root):
    P = C.AtPaths(fake_root)
    shas = []
    for n in AP.GUARD_FILES:
        (P.atpk / n).write_text(f"# {n}")
        shas.append(C.sha256_path(P.atpk / n))
    for verdict in ("NOT READY", "ok", "READY?", "ready"):
        worklog(fake_root, C.REVIEW_PREFIX + f"2026-12-07): {verdict}; " + " ".join(shas))
    worklog(fake_root, C.REVIEW_PREFIX + "7 Dec): READY; " + " ".join(shas))      # date format checked
    assert AP.check_ap3(fake_root, False)                              # every hash present, never READY
    worklog(fake_root, C.REVIEW_PREFIX + "2026-12-07): READY; " + " ".join(shas[:-1]))
    assert AP.check_ap3(fake_root, False)                              # READY but one hash missing
    worklog(fake_root, C.REVIEW_PREFIX + "2026-12-07): READY; " + " ".join(shas))
    assert AP.check_ap3(fake_root, False) == []


def test_ap4_check_json(fake_root):
    P = C.AtPaths(fake_root)
    P.freeze_t.write_text("t")
    P.freeze_l.write_text("l")
    assert AP.check_ap4(fake_root)                                     # missing
    P.rehearsal_dir.mkdir(parents=True)
    out_a, out_b = P.rehearsal_dir / "a.json", P.rehearsal_dir / "b.json"
    out_a.write_text("a")
    out_b.write_text("b")
    doc = {C.CHECK_EXACT: True, C.CHECK_FROZEN_L: C.sha256_path(P.freeze_l), C.CHECK_FROZEN_T: C.sha256_path(P.freeze_t),
           C.CHECK_IDENTITY: {"x": True}, C.CHECK_OUTPUTS: [
               {"path": "results/at/rehearsal/a.json", "sha256": C.sha256_path(out_a)},
               {"path": "results/at/rehearsal/b.json", "sha256": C.sha256_path(out_b)}]}
    P.check_json.write_text(json.dumps(doc))
    assert AP.check_ap4(fake_root) == []
    for mutate in (lambda d: d.update({C.CHECK_EXACT: False}), lambda d: d.update({C.CHECK_IDENTITY: {"x": False}}),
                   lambda d: d.update({C.CHECK_FROZEN_L: "0" * 64}), lambda d: d.update({C.CHECK_OUTPUTS: doc[C.CHECK_OUTPUTS][:1]})):
        bad = json.loads(json.dumps(doc))
        mutate(bad)
        P.check_json.write_text(json.dumps(bad))
        assert AP.check_ap4(fake_root)
    P.check_json.write_text(json.dumps(doc))
    out_b.write_text("tampered")
    assert AP.check_ap4(fake_root)


def test_ap5_needs_row_r45(fake_root):
    assert AP.check_ap5(fake_root)
    (fake_root / "configs" / "label_touch.json").write_text(json.dumps([{"id": "R45"}]))
    assert AP.check_ap5(fake_root) == []


def test_entry_guard_order_and_refusals(fake_root):
    P, _ = prereg_setup(fake_root)
    P.access_log.write_text(log(*fr_lines()))
    AP.entry_guard(fake_root, verify=no_verify)                        # everything holds
    with pytest.raises(C.AtRefusal):                                   # a failing verify_frozen(frozen_v3)
        AP.entry_guard(fake_root, verify=lambda *a, **k: (_ for _ in ()).throw(C.protocol.ProtocolError("x")))
    P.access_log.write_text(log(*fr_lines(), fr_lines()[0]))
    with pytest.raises(C.AtRefusal):                                   # AP7
        AP.entry_guard(fake_root, verify=no_verify)
    P.access_log.write_text(log(*fr_lines()))
    P.design.write_text("changed")
    with pytest.raises(C.AtRefusal):                                   # PREREG lock
        AP.entry_guard(fake_root, verify=no_verify)
    marker = fake_root / "results/test/read_1/UNSEALED"
    marker.parent.mkdir(parents=True)
    marker.write_text("{}")
    P.design.write_text("design v1")
    with pytest.raises(C.AtRefusal):                                   # UNSEALED comes first
        AP.entry_guard(fake_root, verify=no_verify)


def test_unmet_preconditions_lists_every_missing_condition_and_require_refuses(fake_root):
    prereg_setup(fake_root)
    C.AtPaths(fake_root).access_log.write_text(log(*fr_lines()))
    out = AP.unmet_test_preconditions(fake_root, verify=no_verify)
    for tag in ("AP1", "AP2", "AP3", "AP4", "AP5", "AP6"):
        assert any(m.startswith(tag) for m in out), tag
    assert not any(m.startswith("AP7") for m in out)
    with pytest.raises(C.AtRefusal, match="AP1"):
        AP.require_test_preconditions(fake_root, verify=no_verify)


# ----------------------------------------------------------------------------- review fixes (Stage B)
def worklog_append(root, text):
    p = C.AtPaths(root).worklog
    p.write_text(p.read_text() + text + "\n")


def test_fix1_the_amendment_lock_is_written_before_masks_and_refuses_later_amendments(fake_root):
    P, adr = prereg_setup(fake_root)
    doc = AP.write_amendment_lock(fake_root)
    assert P.amend_lock.exists() and doc["amend_files"] == {} and doc["amend_lines"] == []
    assert AP.check_prereg(fake_root) == []
    assert AP.write_amendment_lock(fake_root) == doc                     # idempotent, never rewritten
    amend = P.design.parent / "extension-AT-PK-design-amend-1.md"
    amend.write_text("an amendment")
    assert any("newer than the amendment lock" in m for m in AP.check_prereg(fake_root))   # a file appears after the lock
    amend.unlink()
    assert AP.check_prereg(fake_root) == []
    worklog_append(fake_root, "PREREG AT-PK amend-1 sha256=" + "a" * 64)
    assert any("newer than the amendment lock" in m for m in AP.check_prereg(fake_root))   # a line appears after the lock
    with pytest.raises(C.AtRefusal):
        AP.write_amendment_lock(fake_root)


def test_fix1_the_lock_also_catches_a_design_edit_when_no_preflight_file_exists(fake_root):
    P, adr = prereg_setup(fake_root)
    AP.write_amendment_lock(fake_root)
    assert not P.preflight_at.exists()
    P.design.write_text("design v2")
    assert AP.check_prereg(fake_root)


def test_fix1_the_lock_needs_the_prereg_line(fake_root):
    with pytest.raises(C.AtRefusal):
        AP.write_amendment_lock(fake_root)
    assert not C.AtPaths(fake_root).amend_lock.exists()


def test_b1_a_rejected_a6px_is_refused_once_a_selection_exists(fake_root):
    P = C.AtPaths(fake_root)
    assert AP.check_ap6(fake_root, a6px_approved=False) == []            # nothing selected yet: the parameter is inert
    (P.at_a6px).mkdir(parents=True)
    (P.at_a6px / "selection.json").write_text("{}")
    assert any("cannot be treated as rejected" in m for m in AP.check_ap6(fake_root, a6px_approved=False))
    (P.at_a6px / "selection.json").unlink()
    (fake_root / "configs" / "label_touch.json").write_text(json.dumps([{"id": "R42"}]))   # the file was deleted, the row stays
    assert any("cannot be treated as rejected" in m for m in AP.check_ap6(fake_root, a6px_approved=False))


def test_fix6_a_drop_line_is_refused_once_row_r42_exists_even_without_score_files(fake_root):
    worklog_append(fake_root, C.A6PX_DROP_PREFIX + "2026-12-06: mean 41.0 s per chip > 30 s")
    assert AP.check_ap6(fake_root) == []
    (fake_root / "configs" / "label_touch.json").write_text(json.dumps([{"id": "R42"}]))
    assert AP.a6px_drop_allowed(fake_root)                                # no score file: the old rule would allow it
    assert any("row R42" in m for m in AP.check_ap6(fake_root))


def test_rs1_a_deleted_lock_is_not_silently_skipped_once_masks_were_fetched(fake_root):
    P, adr = prereg_setup(fake_root)
    assert AP.check_prereg(fake_root) == []                           # fresh state: no masks, no lock: passes (stage 2 can start)
    P.out_val.mkdir(parents=True)
    P.stage1.write_text(json.dumps({"ids": ["AT_0001", "AT_0002"]}))
    assert AP.check_prereg(fake_root) == []
    AP.write_amendment_lock(fake_root)
    assert AP.check_prereg(fake_root) == []
    P.amend_lock.unlink()                                             # deleted, but nothing fetched yet: still no evidence
    assert AP.check_prereg(fake_root) == []
    for evidence in ("mask", "part", "preflight", "report"):
        P.msk("AT_0001").parent.mkdir(parents=True, exist_ok=True)
        if evidence == "mask":
            P.msk("AT_0001").write_bytes(b"x")
        elif evidence == "part":
            open(str(P.msk("AT_0002")) + ".part", "wb").close()
        elif evidence == "preflight":
            P.preflight_at.write_text(json.dumps({C.PREFLIGHT_DESIGN_KEY: C.sha256_path(P.design),
                                                  C.PREFLIGHT_ADR_KEY: C.sha256_path(adr)}))
        else:
            P.results_at.mkdir(parents=True, exist_ok=True)
            (P.results_at / "download_report_val_masks_20261205T000000000000Z.json").write_text("{}")
        assert any("amendment_lock.json is missing" in m for m in AP.check_prereg(fake_root)), evidence
        for f in (P.msk("AT_0001"), P.preflight_at, *P.results_at.glob("download_report_val_masks_*"),
                  Path(str(P.msk("AT_0002")) + ".part")):
            if f.exists():
                f.unlink()
        assert AP.check_prereg(fake_root) == []


def test_rn3_the_lock_refuses_an_amendment_that_differs_from_its_prereg_line(fake_root):
    P, adr = prereg_setup(fake_root)
    amend = P.design.parent / "extension-AT-PK-design-amend-1.md"
    amend.write_text("amendment one")
    with pytest.raises(C.AtRefusal, match="no 'PREREG AT-PK amend-' line"):
        AP.write_amendment_lock(fake_root)
    worklog_append(fake_root, f"PREREG AT-PK amend-1 sha256={'0' * 64}")
    with pytest.raises(C.AtRefusal, match="differs from its PREREG amend line"):
        AP.write_amendment_lock(fake_root)
    assert not P.amend_lock.exists()
    P.worklog.write_text(P.worklog.read_text().replace("0" * 64, C.sha256_path(amend)))
    doc = AP.write_amendment_lock(fake_root)
    assert list(doc["amend_files"]) == [amend.name]
