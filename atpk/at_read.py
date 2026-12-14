"""The Austrian test read (design 2.3 step 3) and the rehearsals of the same scoring path (5.6).

    read:        .venv/bin/python -I -B atpk/at_read.py --predictions-sha256 H [--read 2]
    rehearsal:   .venv/bin/python -I -B atpk/at_read.py --rehearse-val --path L|T --predictions-sha256 H
    check.json:  .venv/bin/python -I -B atpk/at_read.py --rehearse-val --finalize

The read refuses unless AP1-AP7 hold, the h_pred recomputes, the worklog PREDICTIONS line matches, freezes.json agrees with the
files and the GO line, no counted read exists, and no AT test mask or .part exists. It then appends and fsyncs the started line,
selects (logged) and downloads the masks of the predicted ids through at_download, scores only the hashed predictions, and
runs at_tables, which alone generates every post-read sentence. Any invocation that gets past the started line is the read.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import datetime as dt  # noqa: E402
import gzip  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

from fieldseg import aggregate as A, download, features as F, frozen_run, io, manifest as M, metrics, report  # noqa: E402
from atpk import at_download, at_predict  # noqa: E402
from atpk import at_protocol as AP  # noqa: E402
from atpk import common as C  # noqa: E402

READ_REASON = "atpk: the single Austrian test read (design 2.3 step 3)"
DEMO_ARMS = ("A6", "A1", "C6", "Amean")           # object tables are written for these, under T and L, and for X
VOID_HEADING = "validation: selection numbers; no verdict"
_PRED_LINE = re.compile(r"^PREDICTIONS AT-test h_pred=([0-9a-f]{64})\s*$")


def _utc() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ----------------------------------------------------------------------------- exact comparison (rehearsal)
def exact_diff(a, b, path: str = "") -> tuple[int, str | None]:
    """(values compared, path of the first difference or None). Floats compare by ``float.hex`` (NaN equals NaN);
    a list and a tuple of equal content are equal; types must match otherwise."""
    if isinstance(a, dict) and isinstance(b, dict):
        n = 0
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                return n + 1, f"{path}/{k}"
            nn, bad = exact_diff(a[k], b[k], f"{path}/{k}")
            n += nn
            if bad:
                return n, bad
        return n, None
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return 1, f"{path}[len]"
        n = 0
        for i, (x, y) in enumerate(zip(a, b)):
            nn, bad = exact_diff(x, y, f"{path}[{i}]")
            n += nn
            if bad:
                return n, bad
        return n, None
    if isinstance(a, float) and isinstance(b, float):
        same = (a != a and b != b) or float(a).hex() == float(b).hex()
        return 1, None if same else path
    return 1, None if (type(a) is type(b) and a == b) else path


# ----------------------------------------------------------------------------- scoring pieces (shared with the rehearsal)
def classify_masks(ids, loader):
    """Open every mask once through the guards: (empty ids, guard-failed {id: reason}, scored ids).

    Only the mask, alignment and chip-integrity errors classify a chip as guard-failed, as ``evaluate_test.classify`` does
    on the French read. Any other exception is not caught: it stops the read, which counts (the started line stands). The
    validation preflight (``at_chipsets.preflight_masks``) is broader and records every failure; the difference is
    deliberate, because on the one test read an unexpected error must be seen and not absorbed into an exclusion."""
    empty, failed, scored = [], {}, []
    for fid in ids:
        try:
            mask = loader(fid)
        except (io.MaskIntegrityError, io.AlignmentError, io.ChipIntegrityError) as exc:
            failed[fid] = f"{type(exc).__name__}: {exc}"
            continue
        (empty if io.is_empty(mask) else scored).append(fid)
    return sorted(empty), dict(sorted(failed.items())), sorted(scored)


def score_x(pred_dir: Path, scored, loader, arms=C.X_ARMS) -> dict:
    """Tuples of the A6-px arms (``report.score_predictions`` knows only the French arm list). The test read scores all
    three; the L rehearsal on Austrian validation scores only A6-px and C6x (never A6-px@T; design 2.1, 5.6)."""
    rows = {a: [] for a in arms}
    for fid in scored:
        mask = loader(fid)
        for a in arms:
            rows[a].append(metrics.score_chip(report._load_pred(pred_dir, a, fid), mask.extent, mask.field_id))
    return {a: A.stack_tuples(v) for a, v in rows.items()}


def is_void_report(rep: dict, n_files: int) -> bool:
    """Design 2.3 step 3 (F5): download_chips stopped at its projection check before any request."""
    return (rep.get("aborted") is True and str(rep.get("abort_reason") or "").startswith("projected free space")
            and rep.get("n_downloaded") == 0 and rep.get("n_failed") == 0 and not rep.get("failures")
            and rep.get("n_already_present") == 0 and rep.get("n_skipped_aborted") == n_files)


def month_name(frozen_L: dict) -> str:
    return C.MONTH_NAMES[int(frozen_L["arms"]["A1"]["params"]["month"])]


# ----------------------------------------------------------------------------- pre-started checks
def predictions_line_ok(root: Path, h_pred: str) -> bool:
    for ln in C.worklog_lines(C.AtPaths(root).worklog, C.PRED_PREFIX):
        m = _PRED_LINE.match(ln)
        if m and m.group(1) == h_pred:
            return True
    return False


def read_gate(root: Path, read: int) -> None:
    """No counted read 1 (a started line not voided) unless this is ``--read 2`` under its GO line; no third read."""
    P = C.AtPaths(root)
    text = P.test_reads.read_text() if P.test_reads.exists() else ""
    state = C.read_state_from_log(text)
    rows = C.read_jsonl(P.test_reads)
    if any(r.get("read") == 2 for r in rows):
        raise C.AtRefusal("read 2 already started or completed; there is no third read")
    if read == 1 and state != "before":
        raise C.AtRefusal("read 1 is already counted (started or completed); a second read needs --read 2 under a "
                          f"{C.GO_READ2_PREFIX!r} worklog line")
    if read == 2:
        if state == "before":
            raise C.AtRefusal("--read 2 without a counted read 1")
        if not C.worklog_lines(P.worklog, C.GO_READ2_PREFIX):
            raise C.AtRefusal(f"--read 2 needs a worklog line beginning {C.GO_READ2_PREFIX!r}")


def check_freezes_json(root: Path, pred_dir: Path) -> dict:
    """predictions/freezes.json must agree with the files on disk and with the GO line; every freeze directory's ``arms``
    equals the arm list of the freeze it names; X is null in both places or a hash in both."""
    P = C.AtPaths(root)
    fj = json.loads((pred_dir / "freezes.json").read_text())
    if set(fj) != set(C.FREEZES_JSON_KEYS):
        raise C.AtRefusal(f"freezes.json keys {sorted(fj)} != {sorted(C.FREEZES_JSON_KEYS)}")
    disk = {"T": C.sha256_path(P.freeze_t), "L": C.sha256_path(P.freeze_l),
            "X": C.sha256_path(P.freeze_x) if P.freeze_x.exists() else None, "atpk_pins": C.sha256_path(P.pins)}
    go = AP.parse_go_read(AP.go_read_line(root) or "")
    if go is None:
        raise C.AtRefusal("the GO AT-test-read line is missing or malformed")
    named = {"T": go["t"], "L": go["l"], "X": go["x"], "atpk_pins": go["pins"]}
    for k in C.FREEZES_JSON_KEYS:
        if fj[k] != disk[k]:
            raise C.AtRefusal(f"freezes.json {k} differs from the file on disk")
        if fj[k] != named[k]:
            raise C.AtRefusal(f"freezes.json {k} differs from the GO line")
    arms = {"T": sorted(json.loads(P.freeze_t.read_text())["arms"]), "L": sorted(json.loads(P.freeze_l.read_text())["arms"])}
    if fj["X"] is not None:
        arms["X"] = sorted(C.X_ARMS)
    elif (pred_dir / "X").exists():
        raise C.AtRefusal("predictions/X exists but freezes.json names no A6-px freeze")
    infos = {}
    for k, want in arms.items():
        infos[k] = json.loads((pred_dir / k / "chips.json").read_text())
        if sorted(infos[k]["arms"]) != want:
            raise C.AtRefusal(f"predictions/{k}/chips.json arms differ from the arm list of its freeze")
    if len({tuple(i["predicted"]) for i in infos.values()}) != 1:
        raise C.AtRefusal("the freeze directories predicted different chip lists")
    return infos


def prestart(root: Path, h_pred: str, read: int = 1, *, disk_free=None, preconditions=None) -> dict:
    """Every refusal before the started line. Returns the predicted ids, the T chips.json and the freeze documents."""
    root = Path(root)
    P = C.AtPaths(root)
    (preconditions or AP.require_test_preconditions)(root)
    if not predictions_line_ok(root, h_pred):
        raise C.AtRefusal(f"the worklog has no matching line '{C.PRED_PREFIX}<h_pred>' (nothing may follow the hash)")
    pred_dir = P.predictions_dir
    frozen_run.check_manifest(pred_dir, h_pred)
    infos = check_freezes_json(root, pred_dir)
    info = infos["T"]
    ids = list(info["predicted"])
    test_ids = set(json.loads(P.test_ids.read_text())["ids"])
    bad = [i for i in ids if not i.startswith("AT_") or i not in test_ids]
    if bad:
        raise C.AtRefusal(f"ids that are not Austrian test ids: {bad[:3]}")
    read_gate(root, read)
    if read == 1:
        at_predict.refuse_if_mask_files_exist(root, ids)
    n_missing = sum(1 for i in ids if not os.path.exists(P.msk(i)))
    free = (disk_free or (lambda: shutil.disk_usage(P.data).free))()
    projected = free - n_missing * download.MASK_BYTES_ESTIMATE
    if projected < C.MIN_FREE_BYTES + C.PROJECTION_MARGIN_BYTES:
        raise C.AtRefusal(f"the mask download projects {projected} bytes free, below floor + 1 GB "
                          f"({C.MIN_FREE_BYTES + C.PROJECTION_MARGIN_BYTES}); free space first")
    return {"ids": ids, "info": info, "infos": infos}


# ----------------------------------------------------------------------------- extra.json (the at_tables schema)
def parse_drop_seconds(line: str) -> float:
    m = re.search(r"mean ([0-9]+(?:\.[0-9]+)?) s per chip", line)
    if not m:
        raise C.AtRefusal("the 'A6-px dropped (probe guard)' line does not state 'mean <s> s per chip'")
    return float(m.group(1))


def exposure_counts(test_centres: dict, val_centres: dict) -> dict:
    """Test chips within a 2,560 m gap of, and adjacent (gap <= 0 m) to, an Austrian validation chip: the French rule of
    evaluate_test.py (gap = max(|dx|, |dy|) - 2560 between centres). Image-derived centres only."""
    gaps = [min(max(abs(cx - v[0]), abs(cy - v[1])) - 2560.0 for v in val_centres.values())
            for cx, cy in test_centres.values()]
    return {"within_gap_2560m": int(sum(g <= 2560.0 for g in gaps)), "adjacent_0m": int(sum(g <= 0.0 for g in gaps))}


def build_extra(root: Path, *, frozen_L: dict, scored_centres: dict, empty, failed: dict, pre_excl: dict) -> tuple[dict, str]:
    """extra.json in the exact schema of at_tables.py, and the a6px mode ('x' tuples needed or not).

    Decision 7 is approved, so ``a6px`` is always "approved". The only way to m = 6 is the probe-guard drop line
    (``probe_drop_seconds`` is then a number); a drop line together with ``a6px_frozen.json`` is refused (review FIX 6)."""
    from atpk import at_tables
    P = C.AtPaths(root)
    drop = C.worklog_lines(P.worklog, C.A6PX_DROP_PREFIX)
    if drop and P.freeze_x.exists():
        raise C.AtRefusal("an 'A6-px dropped (probe guard)' worklog line and configs/at/a6px_frozen.json both exist")
    if drop:
        secs = parse_drop_seconds(drop[-1])
    elif P.freeze_x.exists():
        secs = None
    else:
        raise C.AtRefusal("A6-px is approved but neither a6px_frozen.json nor a drop line exists")
    mode = "approved"
    val_tuples, _ = report.read_tuples(P.out_val / "tuples")
    if "A6" not in val_tuples:
        raise C.AtRefusal("results/at/val/tuples/A6.npz is missing (the val-test drop row needs the AT validation A6)")
    val_centres = json.loads(P.chipsets_at.read_text())["centres"]
    chip_rule = sorted(i for i, why in pre_excl.items() if why.startswith("chip rule"))
    load_fail = sorted(i for i, why in pre_excl.items() if not why.startswith("chip rule"))
    extra = {"month_L": month_name(frozen_L), "a6px": mode, "probe_drop_seconds": secs,
             "lf_country": {"T": "French", "L": "Austrian"},
             "fr_a6_read1_f1_masked": at_tables.FR_A6_READ1_F1_MASKED,
             "at_val_a6_L_f1_masked": A.pooled(val_tuples["A6"], "F1_masked"),
             "exposure": exposure_counts(scored_centres, val_centres),
             "exclusions": {"empty": sorted(empty), "guard_failed": sorted(set(failed) | set(load_fail)),
                            "chip_rule": chip_rule}}
    return at_tables.validate_extra(extra), mode


def run_tables(args: list[str]) -> int:
    """The only producer of post-read sentences: at_tables.main (replaced in tests)."""
    from atpk import at_tables
    return at_tables.main(args)


# ----------------------------------------------------------------------------- the read
def write_object_tables(out: Path, F_name: str, pred_dir: Path, arms, fid: str, mask) -> None:
    for a in arms:
        refs, preds = metrics.object_tables(report._load_pred(pred_dir, a, fid), mask.extent, mask.field_id)
        d = out / "object_tables" / F_name / report.S.arm_file(a)
        d.mkdir(parents=True, exist_ok=True)
        with gzip.open(d / f"{fid}.json.gz", "wt", encoding="utf-8") as fh:
            fh.write(report.dump_json({"refs": refs, "preds": preds}))


def run_read(root: Path, h_pred: str, read: int = 1, *, ctx=None, records=None, workers: int = 2, disk_free=None,
             preconditions=None, tables_runner=None) -> dict:
    """The read. Returns {'status': 'completed'|'void'|'counted-failure', ...}."""
    root = Path(root)
    P = C.AtPaths(root)
    pre = prestart(root, h_pred, read, disk_free=disk_free, preconditions=preconditions)
    ids, info = pre["ids"], pre["info"]
    fj = json.loads((P.predictions_dir / "freezes.json").read_text())
    frozen = {k: json.loads(f.read_text()) for k, f in (("T", P.freeze_t), ("L", P.freeze_l))}
    out = P.test_dir / f"read_{read}"
    if out.exists():
        raise C.AtRefusal(f"{out} exists (never overwritten)")
    # ---- the started line, fsynced, before any mask is selected, downloaded or opened
    C.append_jsonl(P.test_reads, {"read": read, "utc": _utc(), "atpk_sha256": fj["atpk_pins"], "frozen_T_sha256": fj["T"],
                                  "frozen_L_sha256": fj["L"], "frozen_X_sha256": fj["X"], "h_pred": h_pred,
                                  "status": C.STATUS_STARTED})
    if ctx is not None:
        ctx.read.mark_started()
    recs = records if records is not None else at_download.load_records(root)
    selected = M.select(recs, country="AT", split="test", allow_test=True, reason=READ_REASON, access_log=P.access_log)
    if sorted(r.file_id for r in selected) != sorted(json.loads(P.test_ids.read_text())["ids"]):
        raise C.AtRefusal("the logged AT test selection differs from test_ids.json (this read is counted)")
    chosen = [r for r in selected if r.file_id in set(ids)]
    rep, rep_path = at_download.download_test_masks(root, chosen, workers=workers)
    repd = rep.__dict__ if hasattr(rep, "__dict__") else dict(rep)
    n_files = len(chosen)
    if is_void_report(repd, n_files):
        C.append_jsonl(P.test_reads, {"read": read, "utc": _utc(), "status": C.STATUS_VOID, "report": repd})
        return {"status": "void", "report": str(rep_path)}
    if repd["aborted"] or repd["n_failed"]:
        return {"status": "counted-failure", "report": str(rep_path)}   # the started line stands: this read counts
    # ---- guards and scoring
    loader = report.make_mask_loader(P)
    empty, failed, scored = classify_masks(ids, loader)
    if not scored:
        raise C.AtRefusal("no scored chip: every predicted chip is empty or failed a guard (this read is counted)")
    tuples = {}
    for k in ("T", "L"):
        tuples[k], _ = report.score_predictions(P.predictions_dir / k, scored, loader, frozen[k])
    if fj["X"] is not None:
        tuples["X"] = score_x(P.predictions_dir / "X", scored, loader)
    out.mkdir(parents=True)
    for k, t in tuples.items():
        report.write_tuples(out / "tuples" / k, t, scored)
    (out / "ref_rasters").mkdir()
    for fid in scored:
        mask = loader(fid)
        np.savez_compressed(out / "ref_rasters" / f"{fid}.npz", extent=mask.extent, field_id=mask.field_id)
        for k in ("T", "L"):
            write_object_tables(out, k, P.predictions_dir / k, [a for a in DEMO_ARMS if a in frozen[k]["arms"]], fid, mask)
        if fj["X"] is not None:
            write_object_tables(out, "X", P.predictions_dir / "X", ["A6-px", "C6x"], fid, mask)
    centres = {f: info["centres"][f] for f in scored}
    (out / "centres.json").write_text(json.dumps(centres, indent=1, sort_keys=True))
    extra, mode = build_extra(root, frozen_L=frozen["L"], scored_centres=centres, empty=empty, failed=failed,
                              pre_excl=info["exclusions"])
    (out / "extra.json").write_text(json.dumps(extra, indent=1, sort_keys=True))
    args = ["--tuples-T", str(out / "tuples" / "T"), "--tuples-L", str(out / "tuples" / "L"),
            "--frozen-T", str(P.freeze_t), "--frozen-L", str(P.freeze_l), "--centres", str(out / "centres.json"),
            "--extra", str(out / "extra.json"), "--out-dir", str(out)]
    if fj["X"] is not None and extra["probe_drop_seconds"] is None:
        args += ["--tuples-X", str(out / "tuples" / "X")]
    rc = (tables_runner or run_tables)(args)
    if rc:
        raise C.AtRefusal(f"at_tables failed with exit code {rc} (this read is counted)")
    summary = {"read": read, "n_scored": len(scored), "n_empty": len(empty), "empty": empty, "guard_failed": failed,
               "chip_rule_and_load_exclusions": info["exclusions"], "h_pred": h_pred, "frozen_T_sha256": fj["T"],
               "frozen_L_sha256": fj["L"], "frozen_X_sha256": fj["X"], "a6px": mode,
               "download_report": rep_path.name}
    report.dump_json(summary, out / "summary.json")
    frozen_run.write_manifest(out)
    C.append_jsonl(P.test_reads, {"read": read, "utc": _utc(), "status": C.STATUS_COMPLETED})
    if ctx is not None:
        ctx.read.mark_completed()
    return {"status": "completed", "out": str(out), "n_scored": len(scored)}


# ----------------------------------------------------------------------------- the rehearsals (design 5.6)
SECTION6_NAME = {"L": "section6_AT_val_T_eq_L.json", "T": "section6_FR_val_L_eq_T.json"}
REFERENCE = {"L": ("results/at/val/tables.json", False), "T": ("results/rehearsal/tables.json", True)}
IDENTITY_PAIRS = (("S1", "S4"), ("S2", "S5"), ("S3", "S6"), ("H-T", "H-L"))


def identity_checks(res: dict, tabs_L: dict, tabs_T: dict, frozen_L: dict, frozen_T: dict, idx) -> dict:
    """Bitwise identity checks of the Section 6 machinery when both freeze slots hold one freeze (design 5.6): contrasts
    4-6 equal 1-3 and H-L equals H-T; every cross-freeze delta of an arm is exactly 0 with CI [0, 0]."""
    out = {}
    for a, b in IDENTITY_PAIRS:
        if a in res["stats"] and b in res["stats"]:
            out[f"{a} == {b}"] = exact_diff(res["stats"][a], res["stats"][b])[1] is None
    zero = True
    for arm in sorted(set(tabs_L) & set(tabs_T) & set(frozen_L["arms"]) & set(frozen_T["arms"])):
        pt, lo, hi, _ = A.paired_delta_ci(tabs_L[arm], tabs_T[arm], idx, "F1_masked")
        zero = zero and all(x == 0.0 or x != x for x in (pt, lo, hi)) and not (pt != pt)
    out["cross-freeze deltas exactly 0, CI [0, 0]"] = bool(zero)
    return out


def section6_rehearsal(path: str, tuples: dict, x_tuples: dict | None, scored, centres: dict, frozen: dict, out_file: Path):
    """The full Section 6 structure with every declared outcome null. L := T on French validation (path T) or T := L on
    Austrian validation (path L); the freeze fills both slots, so no frozen_v3 number is made on an Austrian chip."""
    from atpk import at_tables
    tabs = dict(tuples)
    approved = x_tuples is not None
    if approved:
        tabs.update({"A6-px": x_tuples["A6-px"], "C6x": x_tuples["C6x"]})
    res = at_tables.run(tabs, dict(tabs), list(scored), centres, frozen, frozen, month_L=month_name(frozen),
                        a6px_approved=approved)
    idx = A.boot_indices(len(scored))
    checks = identity_checks(res, tabs, tabs, frozen, frozen, idx)
    doc = {"heading": VOID_HEADING, "path": path, "mode": "T := L on Austrian validation" if path == "L"
           else "L := T on French validation", "n": len(scored), "m": res["m"], "stats": res["stats"], "adj_p": res["adj_p"],
           "items": {k: None for k in res["items"]},           # every declared outcome is null (design 5.6)
           "sentences": res["sentences"],                        # the Section 6.7 sentences, slots filled (design 5.6)
           "contrasts_7_9": "rehearsed" if approved else {"value": None, "note": "not applicable"}}
    report.dump_json(doc, out_file)
    return checks


def rehearse_path(root: Path, path: str, h_pred: str, *, ref_tables: dict | None = None) -> dict:
    """Score the rehearsal predictions of one path through the read's own scoring code and compare with what is on disk."""
    root = Path(root)
    P = C.AtPaths(root)
    C.require_row(root, C.ROW_EVAL)
    fz, cs_path, _, base = at_predict.rehearsal_inputs(root, path)
    pred_dir = base / "predictions"
    frozen_run.check_manifest(pred_dir, h_pred)
    cs = json.loads(cs_path.read_text())
    frozen = json.loads(fz.read_text())
    info = json.loads((pred_dir / "chips.json").read_text())
    ids = list(info["predicted"])
    if sorted(ids) != sorted(cs["lf"]["ids"]) or info["exclusions"]:
        raise C.AtRefusal("the rehearsal predictions are not exactly the LF chips of the chip set")
    C.append_jsonl(P.rehearsal_reads, {"path": path, "utc": _utc(), "h_pred": h_pred, "status": C.STATUS_STARTED})
    loader = report.make_mask_loader(P)
    empty, failed, scored = classify_masks(sorted(ids), loader)
    same_sets = (scored == cs["scored"]["ids"] and empty == cs["empty_lf"] and sorted(failed) == cs["guard_failed"])
    ev = report.evaluate_split(pred_dir, scored, empty, info["centres"], loader,
                               lambda f: F.ndvi_stack(io.load_chip(P.img(f))), frozen)
    extras = ev["extras"]
    cfg = P.cfg_at if path == "L" else P.cfg
    extras["base_axes"] = report.base_axes_for(cfg, frozen)
    ref_rel, rehearsal_flag = REFERENCE[path]
    mine = json.loads(report.dump_json(report.build_tables(ev["tuples"], ev["per_parcel"], ev["idx"], ev["block"], frozen,
                                                          "val", rehearsal_flag, extras)))
    ref = ref_tables if ref_tables is not None else json.loads((root / ref_rel).read_text())
    n_cmp, first = 0, None
    for k in report.comparable_keys(ref):
        nn, bad = exact_diff(mine[k], ref[k], k) if k in mine else (1, f"{k} (missing)")
        n_cmp += nn
        first = first or bad
    x_tuples = None
    if path == "L" and P.freeze_x.exists():
        x_tuples = score_x(pred_dir / "X", scored, loader, arms=("A6-px", "C6x"))
    s6 = base / SECTION6_NAME[path]
    checks = section6_rehearsal(path, ev["tuples"], x_tuples, scored, {f: info["centres"][f] for f in scored}, frozen, s6)
    doc = {"path": path, "exact": bool(first is None and same_sets), "classification_matches_chip_set": bool(same_sets),
           "n_values_compared": n_cmp, "first_mismatch": first, "identity_checks": checks,
           "section6_output": {"path": s6.relative_to(P.root).as_posix(), "sha256": C.sha256_path(s6)},
           "frozen_sha256": C.sha256_path(fz), "reference": ref_rel}
    (base / "path_check.json").write_text(json.dumps(doc, indent=1, sort_keys=True))
    C.append_jsonl(P.rehearsal_reads, {"path": path, "utc": _utc(), "status": C.STATUS_COMPLETED})
    return doc


def finalize_rehearsal(root: Path) -> dict:
    """results/at/rehearsal/check.json from the two path checks, in the schema AP4 reads."""
    P = C.AtPaths(root)
    if P.check_json.exists():
        raise C.AtRefusal("results/at/rehearsal/check.json exists (never overwritten)")
    parts = {}
    for p in ("L", "T"):
        f = P.rehearsal_dir / p / "path_check.json"
        if not f.exists():
            raise C.AtRefusal(f"{f.relative_to(P.root).as_posix()} is missing: rehearse path {p} first")
        parts[p] = json.loads(f.read_text())
    ident = {f"{p}: {k}": v for p in ("L", "T") for k, v in parts[p]["identity_checks"].items()}
    doc = {C.CHECK_EXACT: all(parts[p]["exact"] for p in parts) and all(ident.values()),
           "n_values_compared": sum(parts[p]["n_values_compared"] for p in parts),
           "first_mismatch": next((parts[p]["first_mismatch"] for p in ("L", "T") if parts[p]["first_mismatch"]), None),
           C.CHECK_IDENTITY: ident,
           C.CHECK_OUTPUTS: [parts[p]["section6_output"] for p in ("L", "T")],
           C.CHECK_FROZEN_L: C.sha256_path(P.freeze_l), C.CHECK_FROZEN_T: C.sha256_path(P.freeze_t),
           "paths": {p: {"frozen_sha256": parts[p]["frozen_sha256"], "reference": parts[p]["reference"]} for p in parts}}
    if parts["L"]["frozen_sha256"] != doc[C.CHECK_FROZEN_L] or parts["T"]["frozen_sha256"] != doc[C.CHECK_FROZEN_T]:
        raise C.AtRefusal("a path check was made with a freeze that is not the one on disk")
    P.check_json.write_text(json.dumps(doc, indent=1, sort_keys=True))
    return doc


# ----------------------------------------------------------------------------- command line
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--predictions-sha256", default=None)
    ap.add_argument("--read", type=int, choices=(1, 2), default=1)
    ap.add_argument("--rehearse-val", action="store_true")
    ap.add_argument("--path", choices=("L", "T"), default=None)
    ap.add_argument("--finalize", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        if a.finalize and not a.rehearse_val:
            raise C.AtRefusal("--finalize is for --rehearse-val")
        if a.rehearse_val and not (a.finalize or a.path):
            raise C.AtRefusal("--rehearse-val needs --path L|T or --finalize")
        if not a.finalize and not a.predictions_sha256:
            raise C.AtRefusal("--predictions-sha256 is required")
        AP.entry_guard(root)
        P = C.AtPaths(root)
        if a.finalize:
            C.install_standard_hook(root)
            doc = finalize_rehearsal(root)
            print(f"wrote {P.check_json}: exact={doc[C.CHECK_EXACT]}, {doc['n_values_compared']} values compared")
            return 0 if doc[C.CHECK_EXACT] else 1
        if a.rehearse_val:
            ids_val = json.loads(P.chipsets_at.read_text())["lf"]["ids"] if P.chipsets_at.exists() else []
            C.install_standard_hook(root, at_val_ids=ids_val)
            doc = rehearse_path(root, a.path, a.predictions_sha256)
            print(f"rehearsal {a.path}: exact={doc['exact']}, {doc['n_values_compared']} values compared, "
                  f"first mismatch {doc['first_mismatch']}")
            return 0 if doc["exact"] else 1
        ctx = C.load_context(root, read2=(a.read == 2))
        C.install_audit_hook(ctx)
        res = run_read(root, a.predictions_sha256, a.read, ctx=ctx, workers=a.workers)
    except C.protocol.ProtocolError as exc:
        return C.refuse_exit(exc)
    print(f"read {a.read}: {res['status']}")
    if res["status"] == "void":
        print("worklog line to write: AT-test-read void (download_chips stopped at its projection check before any request)")
        return 3
    return 0 if res["status"] == "completed" else 3


if __name__ == "__main__":
    sys.exit(main())
