"""Score stored predictions (build-spec-full.md Sections 12.3, 12.4). Two modes through ONE scoring path.

  rehearsal:  --rehearse-val --predictions-sha256 H   scores the rehearsal predictions of the LF ids exactly as on test:
              loads every mask through io.load_mask, finds the empty chips and the guard-failed chips from the masks,
              scores the rest, computes S-empty on the empty chips, writes <rehearsal-root>/tables.json through
              report.build_tables(split="val", rehearsal=True). Needs only P3; logs to rehearsal_reads.jsonl (R26).
  test:       --predictions-sha256 H [--read 2]   the one logged read (R29). Refuses unless P1-P5 hold, the PREDICTIONS
              line of the worklog matches, every file hash recomputes, and no read 1 exists (a second read needs
              --read 2 and a worklog line 'GO test-read-2 (Fatimah, '). The `started` line is fsynced BEFORE any mask is
              opened; any invocation that opens a mask is the read, a crash included.
Scoring reads only the hashed predictions and never segments.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from fieldseg import aggregate as A, features as F, frozen_run, io, metrics, protocol, report, select as S  # noqa: E402

MASK_LOADER = None  # tests replace it; None means io.load_mask


def _utc():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _append(path: Path, rec: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def classify(P, ids, loader):
    """Open every mask once: (empty ids, guard-failed {id: reason}, scored ids)."""
    empty, failed, scored = [], {}, []
    for fid in ids:
        try:
            mask = loader(fid)
        except (io.MaskIntegrityError, io.AlignmentError, io.ChipIntegrityError) as exc:
            failed[fid] = f"{type(exc).__name__}: {exc}"
            continue
        (empty if io.is_empty(mask) else scored).append(fid)
    return sorted(empty), dict(sorted(failed.items())), sorted(scored)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--frozen", default=None)
    ap.add_argument("--predictions-sha256", required=True)
    ap.add_argument("--rehearse-val", action="store_true")
    ap.add_argument("--read", type=int, default=1)
    ap.add_argument("--rehearsal-root", default=None)
    ap.add_argument("--test-root", default=None)
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args(argv)
    P = protocol.paths_from(args)
    fpath = Path(args.frozen) if args.frozen else P.cfg / "frozen.json"
    rehearsal = bool(args.rehearse_val)
    unmet = protocol.test_preconditions(P.root, "rehearsal" if rehearsal else "test", frozen_path=fpath, cfg=P.cfg,
                                        out=P.out, worklog=P.worklog)
    if unmet:
        print("REFUSED: " + " | ".join(unmet), file=sys.stderr)
        return 2
    frozen = json.loads(fpath.read_text())
    root_out = (Path(args.rehearsal_root) if args.rehearsal_root else P.root / "results" / "rehearsal") if rehearsal else \
        (Path(args.test_root) if args.test_root else P.root / "results" / "test")
    pred_dir = root_out / "predictions"
    try:
        frozen_run.check_manifest(pred_dir, args.predictions_sha256)
    except protocol.ProtocolError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    code_sha = S.code_hash(P.root, S.code_relpaths(P.root), frozen_run.code_overrides(P.root, P.cfg))[0]
    fz_sha = S.sha256_file(fpath)
    info = json.loads((pred_dir / "chips.json").read_text())
    if rehearsal:
        protocol.require_touch(P.root, "R26")
        log, read = root_out / "rehearsal_reads.jsonl", 0
    else:
        protocol.require_touch(P.root, "R29")
        pl = protocol.worklog_lines(P.worklog, protocol.PRED_PREFIX)
        if not any(l[len(protocol.PRED_PREFIX):].split()[0] == args.predictions_sha256 for l in pl):
            print("REFUSED: the worklog has no matching 'PREDICTIONS test h_pred=' line", file=sys.stderr)
            return 2
        log, read = root_out / "test_reads.jsonl", args.read
        prior = [json.loads(l) for l in log.read_text().splitlines() if l.strip()] if log.exists() else []
        if any(r.get("read") == 2 for r in prior):
            print("REFUSED: read 2 already started or completed; there is no third read", file=sys.stderr)
            return 2
        if any(r.get("read") == 1 for r in prior):
            if args.read != 2 or not protocol.worklog_lines(P.worklog, protocol.GO2_PREFIX):
                print("REFUSED: read 1 already started or completed; a second read needs --read 2 and a "
                      "'GO test-read-2 (Fatimah, ' worklog line", file=sys.stderr)
                return 2
        elif args.read != 1:
            print("REFUSED: --read 2 without a read 1", file=sys.stderr)
            return 2
    # the started line is on disk before any mask is opened
    _append(log, {"read": read, "utc": _utc(), "code_sha256": code_sha, "frozen_sha256": fz_sha,
                  "h_pred": args.predictions_sha256, "status": "started", "mode": "rehearsal" if rehearsal else "test"})
    loader_fn = MASK_LOADER or io.load_mask
    load = report.make_mask_loader(P, load_mask=lambda p: loader_fn(p))
    ids = list(info["predicted"])
    empty, failed, scored = classify(P, ids, load)
    if rehearsal:
        expect = (S.load_chipsets(P.root, P.cfg / "chipsets.json") if (P.cfg / "chipsets.json").exists() else None)
        centres = info["centres"]
    else:
        centres = info["centres"]
    ev = report.evaluate_split(pred_dir, scored, empty, centres, load, lambda f: F.ndvi_stack(io.load_chip(P.img(f))), frozen)
    tuples, per_parcel, idx, block, extras = ev["tuples"], ev["per_parcel"], ev["idx"], ev["block"], ev["extras"]
    if rehearsal:
        extras["base_axes"] = report.base_axes_for(P.cfg, frozen)
        tables = report.build_tables(tuples, per_parcel, idx, block, frozen, "val", True, extras)
        root_out.mkdir(parents=True, exist_ok=True)
        report.dump_json(tables, root_out / "tables.json")
        (root_out / "tables.md").write_text(report.render_markdown(tables))
        report.dump_json({"scored": scored, "empty": empty, "guard_failed": failed}, root_out / "classification.json")
        _append(log, {"read": read, "utc": _utc(), "status": "completed", "mode": "rehearsal"})
        print(f"rehearsal: {len(ids)} chips, {len(scored)} scored, {len(empty)} empty, {len(failed)} guard-failed; wrote tables.json")
        return 0
    # ---- test outputs (Section 12.3)
    out = root_out / f"read_{read}"
    (out / "figures").mkdir(parents=True, exist_ok=True)
    cs = S.load_chipsets(P.root, P.cfg / "chipsets.json")
    from itertools import product
    vals = cs["centres"]
    gaps = []
    for f in scored:
        cx, cy = centres[f]
        g = min(max(abs(cx - v[0]), abs(cy - v[1])) - 2560.0 for v in vals.values())
        gaps.append(g)
    extras["exposure"] = {"n_test_chips": len(scored), "n_gap_le_2560_m": int(sum(g <= 2560.0 for g in gaps)),
                          "n_gap_le_0_m": int(sum(g <= 0.0 for g in gaps))}
    extras["test_exclusions"] = {"n_empty": len(empty), "empty": empty, "guard_failed": failed,
                                 "chip_rule_and_load_exclusions": info["exclusions"]}
    vt = P.root / "results" / "val-full" / "tuples"
    if vt.exists():
        vtup, _ = report.read_tuples(vt)
        extras["val_test_drop"] = {a: {"val_F1_masked": A.pooled(vtup[S.arm_file(a)], "F1_masked"),
                                       "test_F1_masked": A.pooled(tuples[a], "F1_masked")}
                                  for a in report.arms_of(frozen) if S.arm_file(a) in vtup}
    pick = np.random.default_rng(20261201).choice(sorted(scored), size=min(4, len(scored)), replace=False)
    extras["f6_panels"] = {"chips": [str(x) for x in pick]}
    extras["base_axes"] = report.base_axes_for(P.cfg, frozen)
    tables = report.build_tables(tuples, per_parcel, idx, block, frozen, "test", False, extras)
    report.dump_json(tables, out / "tables.json")
    (out / "tables.md").write_text(report.render_markdown(tables))
    np.savez_compressed(out / "per_parcel.npz", **per_parcel)
    report.write_tuples(out / "tuples", tuples, scored)
    for fid in scored:
        mask = load(fid)
        (out / "ref_rasters").mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out / "ref_rasters" / f"{fid}.npz", extent=mask.extent, field_id=mask.field_id)
        for a in report.arms_of(frozen):
            refs, preds = metrics.object_tables(report._load_pred(pred_dir, a, fid), mask.extent, mask.field_id)
            d = out / "object_tables" / S.arm_file(a)
            d.mkdir(parents=True, exist_ok=True)
            report.dump_json({"refs": refs, "preds": preds}, d / f"{fid}.json")
    report.dump_json({"read": read, "n_scored": len(scored), "n_empty": len(empty), "guard_failed": failed,
                      "h_pred": args.predictions_sha256, "frozen_sha256": fz_sha, "code_sha256": code_sha,
                      "verdict": tables.get("h1_four", {}).get("verdict")}, out / "summary.json")
    lines = []
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.name != "MANIFEST.sha256":
            lines.append(f"{S.sha256_file(p)}  {p.relative_to(out).as_posix()}")
    (out / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    _append(log, {"read": read, "utc": _utc(), "status": "completed", "mode": "test"})
    print(f"test read {read}: {len(scored)} scored, verdict {tables.get('h1_four', {}).get('verdict')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
