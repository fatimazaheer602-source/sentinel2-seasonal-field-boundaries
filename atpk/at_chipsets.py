"""Austrian validation chip sets (Sections 3.2, 4, 5.1). ``configs/at/chipsets.json`` in the French schema plus one key,
``load_guard_exclusions``.

    .venv/bin/python -I -B atpk/at_chipsets.py stage1     images only: load guards, EPSG:3035, chip rule, centres
    .venv/bin/python -I -B atpk/at_chipsets.py stage2     masks (row R38): download, guards M1-M6, alignment, empties;
                                                           writes mask_preflight_at.json (with the design/ADR hashes)
                                                           and configs/at/chipsets.json

``build`` is pure: it takes ids, an image-path function and a preflight dict and reads no mask. AT-T1 uses it on the
French inputs and must reproduce ``configs/chipsets.json`` byte for byte, apart from the extra (empty) key.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

from fieldseg import features as F, io, manifest as M, select as S  # noqa: E402
from atpk import at_protocol as AP  # noqa: E402
from atpk import common as C  # noqa: E402

PREFLIGHT_GUARDS = "load_mask M1-M7 (M7 warning only), check_alignment; chip load errors listed in chip_load_failed"


def _block(ids):
    ids = sorted(ids)
    return {"n": len(ids), "sha256": S.ids_sha256(ids), "ids": ids}


# ----------------------------------------------------------------------------- image side (stage 1)
def scan_images(ids, image_path, *, check_crs: bool = True) -> dict:
    """Load every chip: image-load failures go to ``load_guard_exclusions`` (excluded from the LF set), pixels with no
    valid month to ``chip_rule_exclusions``, the rest get centres. A CRS other than EPSG:3035 halts (CrsMismatch)."""
    excl, guard, centres = {}, {}, {}
    for fid in sorted(ids):
        try:
            chip = io.load_chip(Path(image_path(fid)))
        except Exception as exc:  # a load guard failure is excluded and logged, never a halt
            guard[fid] = f"{type(exc).__name__}: {exc}"
            continue
        if check_crs:
            C.check_epsg3035(chip)
        n = F.unusable_pixel_count(chip)
        if n > 0:
            excl[fid] = int(n)
        else:
            centres[fid] = [float(np.mean(chip.x)), float(np.mean(chip.y))]
    return {"chip_rule_exclusions": dict(sorted(excl.items())), "load_guard_exclusions": dict(sorted(guard.items())),
            "centres": centres, "ids": sorted(ids)}


# ----------------------------------------------------------------------------- the chip-set document
def assemble(scan: dict, preflight: dict, preflight_relpath: str, scored_exclude=None) -> dict:
    """The chipsets.json document (French key order, ``load_guard_exclusions`` last). ``preflight`` is the mask preflight
    dict (``per_chip`` rows with ``empty`` and ``mask``/``alignment``); ``scored_exclude`` adds named guard failures
    (the French ``SCORED_EXCLUDE``). A chip whose mask or alignment is FAIL is a guard failure."""
    excl, guard = scan["chip_rule_exclusions"], scan["load_guard_exclusions"]
    bad = set(excl) | set(guard)
    lf = sorted(i for i in scan["ids"] if i not in bad)
    rows = preflight["per_chip"]
    empty = {r["file_id"] for r in rows if r.get("empty")}
    failed = {r["file_id"] for r in rows if r.get("mask") == "FAIL" or r.get("alignment") == "FAIL"}
    gf = set(scored_exclude or {}) | failed
    scored = sorted(i for i in lf if i not in empty and i not in gf)
    sset = set(scored)
    return {"version": 2, "preflight": preflight_relpath, "lf": _block(lf), "scored": _block(scored),
            "lf_only": _block([i for i in lf if i not in sset]),
            "empty_lf": sorted(i for i in lf if i in empty), "guard_failed": sorted(i for i in lf if i in gf),
            "chip_rule_exclusions": dict(excl), "centres": {k: scan["centres"][k] for k in lf},
            "load_guard_exclusions": dict(guard)}


def build(ids, image_path, preflight: dict, preflight_relpath: str, scored_exclude=None, *, check_crs: bool = True,
          expected_excluded=None) -> dict:
    """``scan_images`` then ``assemble``. Raises SystemExit unless the chip-rule exclusions equal ``expected_excluded``
    (when given; the French halt, never used for Austria)."""
    scan = scan_images(ids, image_path, check_crs=check_crs)
    if expected_excluded is not None and sorted(scan["chip_rule_exclusions"]) != sorted(expected_excluded):
        raise SystemExit(f"HALT: chip-rule exclusions {sorted(scan['chip_rule_exclusions'])} != {sorted(expected_excluded)}")
    return assemble(scan, preflight, preflight_relpath, scored_exclude)


def render(doc: dict) -> str:
    """The exact text scripts/chipsets.py writes: ``json.dumps(indent=1)``, no trailing newline."""
    return json.dumps(doc, indent=1)


# ----------------------------------------------------------------------------- mask side (stage 2)
def preflight_masks(lf_ids, image_path, mask_path, *, load_chip=io.load_chip, load_mask=io.load_mask,
                    design_sha256=None, adr_sha256=None) -> dict:
    """Guards M1-M6 (``load_mask``), alignment and the empty flag for each LF chip. A failure never halts: the chip is
    marked FAIL and leaves the scored set (R38). Reads label files, so the caller must hold row R38."""
    rows = []
    for fid in sorted(lf_ids):
        row = {"file_id": fid, "mask": "pass", "alignment": "pass", "empty": False, "code": None, "warnings": []}
        try:
            mask = load_mask(Path(mask_path(fid)))
        except io.MaskIntegrityError as exc:
            row.update(mask="FAIL", alignment="not checked", code=exc.code, detail=str(exc))
            rows.append(row)
            continue
        except Exception as exc:  # unreadable file: also a guard failure
            row.update(mask="FAIL", alignment="not checked", code="READ", detail=f"{type(exc).__name__}: {exc}")
            rows.append(row)
            continue
        row["warnings"] = list(mask.warnings)
        row["empty"] = bool(io.is_empty(mask))
        try:
            io.check_alignment(load_chip(Path(image_path(fid))), mask)
        except io.AlignmentError as exc:
            row.update(alignment="FAIL", code="ALIGN", detail=str(exc))
        rows.append(row)
    failed = [r["file_id"] for r in rows if r["mask"] == "FAIL" or r["alignment"] == "FAIL"]
    doc = {"n_checked": len(rows), "n_empty": sum(1 for r in rows if r["empty"]), "n_failed_nonempty": len(failed),
           "failed_file_ids": failed, "waived": {}, "guards": PREFLIGHT_GUARDS, "chip_load_failed": [], "per_chip": rows}
    if design_sha256 is not None:
        doc[C.PREFLIGHT_DESIGN_KEY], doc[C.PREFLIGHT_ADR_KEY] = design_sha256, adr_sha256
    return doc


# ----------------------------------------------------------------------------- format check (Section 4)
def latest_report(root: Path, split: str, kind: str) -> dict | None:
    hits = sorted(C.AtPaths(root).results_at.glob(f"download_report_{split}_{kind}_*.json"))
    return json.loads(hits[-1].read_text()) if hits else None


def stage1_format_check(root: Path, scan: dict, n_val: int) -> dict:
    n_bad = len(scan["chip_rule_exclusions"]) + len(scan["load_guard_exclusions"])
    rate = n_bad / n_val if n_val else 0.0
    rep = latest_report(root, "val", "images")
    qc = (rep or {}).get("image_qc", {})
    return {"n_val_ids": n_val, "n_lf": n_val - n_bad, "crs": "all chips EPSG:3035 (a mismatch halts)",
            "download_n_failed": None if rep is None else rep["n_failed"],
            "chip_rule_exclusions": scan["chip_rule_exclusions"], "load_guard_exclusions": scan["load_guard_exclusions"],
            "exclusion_rate": rate, "report_to_fatimah_before_stage_e": rate > C.EXCESS_EXCLUSION_RATE,
            "image_qc_chips_with_nan": sorted(k for k, v in qc.items() if any(v["nan_count"].values())),
            "image_qc_chips_with_zero": sorted(k for k, v in qc.items() if any(v["zero_count"].values()))}


def _write_new(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x", encoding="utf-8") as fh:
        fh.write(text)


def run_stage1(root: Path, ids=None) -> dict:
    P = C.AtPaths(root)
    if ids is None:
        ids = sorted(r.file_id for r in M.select(M.load_manifest(P.manifest_csv), country="AT", split="val"))
    missing = [i for i in ids if not os.path.exists(P.img(i))]
    if missing:
        raise C.AtRefusal(f"{len(missing)} Austrian validation images are missing (first: {missing[0]}); download them first")
    scan = scan_images(ids, P.img)
    P.out_val.mkdir(parents=True, exist_ok=True)
    _write_new(P.stage1, json.dumps(scan, indent=1))
    fc = stage1_format_check(root, scan, len(ids))
    P.format_check.write_text(json.dumps({"stage1": fc}, indent=1))
    return fc


def run_stage2(root: Path, *, downloader=None, loader=None) -> dict:
    """Mask stage. Row R38 and the PREREG lock first; the masks are downloaded only here (or by at_download after R38)."""
    P = C.AtPaths(root)
    C.require_row(root, C.ROW_PREFLIGHT)
    bad = AP.check_prereg(root)
    if bad:
        raise C.AtRefusal("; ".join(bad))
    if P.preflight_at.exists() or P.chipsets_at.exists():
        raise C.AtRefusal("mask_preflight_at.json or configs/at/chipsets.json exists (never overwritten)")
    AP.write_amendment_lock(root)   # review FIX 1: before the first mask byte, whoever downloads it
    scan = json.loads(P.stage1.read_text())
    lf = sorted(i for i in scan["ids"] if i not in scan["chip_rule_exclusions"] and i not in scan["load_guard_exclusions"])
    if downloader is not None:
        downloader(root, lf)
    missing = [i for i in lf if not os.path.exists(P.msk(i))]
    if missing:
        raise C.AtRefusal(f"{len(missing)} Austrian validation masks are missing (first: {missing[0]})")
    pre = preflight_masks(lf, P.img, P.msk, design_sha256=C.sha256_path(P.design), adr_sha256=C.sha256_path(P.adr0014()))
    _write_new(P.preflight_at, json.dumps(pre, indent=1))
    doc = assemble(scan, pre, P.preflight_at.relative_to(P.root).as_posix())
    P.cfg_at.mkdir(parents=True, exist_ok=True)
    _write_new(P.chipsets_at, render(doc))
    fc = json.loads(P.format_check.read_text()) if P.format_check.exists() else {}
    fc["stage2"] = {"n_lf": doc["lf"]["n"], "n_scored": doc["scored"]["n"], "n_lf_only": doc["lf_only"]["n"],
                    "empty_lf": doc["empty_lf"], "guard_failed": doc["guard_failed"],
                    "mask_failures": {r["file_id"]: r.get("detail") for r in pre["per_chip"]
                                      if r["mask"] == "FAIL" or r["alignment"] == "FAIL"}}
    P.format_check.write_text(json.dumps(fc, indent=1))
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("stage1", "stage2"))
    ap.add_argument("--root", default=str(_ROOT))
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        AP.entry_guard(root)
        P = C.AtPaths(root)
        from atpk import at_download
        recs = at_download.load_records(root)
        ctx = C.load_context(root, at_val_ids=[r.file_id for r in at_download.val_records(root, recs)])
        C.install_audit_hook(ctx)
        if a.stage == "stage1":
            fc = run_stage1(root)
            print(f"stage 1: LF {fc['n_lf']} of {fc['n_val_ids']}; exclusion rate {fc['exclusion_rate']:.3f}"
                  + ("; ABOVE 20%: REPORT TO FATIMAH BEFORE STAGE E" if fc["report_to_fatimah_before_stage_e"] else ""))
            return 0
        doc = run_stage2(root, downloader=lambda r, ids: at_download.download_val(r, "masks", records=recs, ids=ids))
        print(f"stage 2: LF {doc['lf']['n']}, scored {doc['scored']['n']}, LF-only {doc['lf_only']['n']}; "
              f"{P.chipsets_at} sha256 {C.sha256_path(P.chipsets_at)}")
        return 0
    except (C.protocol.ProtocolError, M.ManifestError, ValueError) as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
