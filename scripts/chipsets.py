"""Chip sets (build-spec-full.md Section 3.2-3.3). Reads the French validation IMAGES only; no mask.

  python -I -B scripts/chipsets.py --out PATH            all 281 chips -> the real chip sets (halts unless the
                                                         chip-rule exclusions are exactly the 12 of the worklog)
  python -I -B scripts/chipsets.py --out PATH --dryrun10 same checks on all 281, then writes the 10-chip dry-run
                                                         subset (see below) to PATH
Empty masks come from the Phase 0 preflight JSON (a derived file; row R11), never from a mask.

Dry-run subset rule (stated before use): FR_16124, the lowest-id empty-mask LF chip, and the first 8 other LF
chips by sorted file_id.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from fieldseg import features as F, io, manifest as M, select as S  # noqa: E402

EXPECTED_EXCLUDED = ["FR_54479", "FR_55553", "FR_56404", "FR_57485", "FR_57516", "FR_57774", "FR_58045",
                     "FR_58319", "FR_58916", "FR_58917", "FR_59452", "FR_59729"]


def _block(ids):
    ids = sorted(ids)
    return {"n": len(ids), "sha256": S.ids_sha256(ids), "ids": ids}


def build(ids, image_path, preflight_path: Path, expected_excluded=None) -> dict:
    """Chip sets from the image of every id. ``image_path(fid)`` -> path. Raises SystemExit unless the
    chip-rule exclusions equal ``expected_excluded`` (when given)."""
    pre = json.loads(Path(preflight_path).read_text())
    empty = {r["file_id"] for r in pre["per_chip"] if r.get("empty")}
    excl, centres = {}, {}
    for fid in sorted(ids):
        chip = io.load_chip(Path(image_path(fid)))
        n = F.unusable_pixel_count(chip)
        if n > 0:
            excl[fid] = int(n)
        else:
            centres[fid] = [float(np.mean(chip.x)), float(np.mean(chip.y))]
    if expected_excluded is not None and sorted(excl) != sorted(expected_excluded):
        raise SystemExit(f"HALT: chip-rule exclusions {sorted(excl)} != the worklog's {sorted(expected_excluded)}")
    lf = sorted(i for i in ids if i not in excl)
    scored = sorted(i for i in lf if i not in empty and i not in S.SCORED_EXCLUDE)
    return {"version": 2, "preflight": S.PREFLIGHT_RELPATH, "lf": _block(lf), "scored": _block(scored),
            "lf_only": _block([i for i in lf if i not in set(scored)]),
            "empty_lf": sorted(i for i in lf if i in empty), "guard_failed": sorted(i for i in lf if i in S.SCORED_EXCLUDE),
            "chip_rule_exclusions": dict(sorted(excl.items())), "centres": {k: centres[k] for k in lf}}


def dryrun_subset(full: dict) -> dict:
    """Restrict ``full`` to the 10-chip dry-run set."""
    lf = full["lf"]["ids"]
    special = [i for i in full["guard_failed"] if i in lf] + full["empty_lf"][:1]
    rest = [i for i in lf if i not in special][:8]
    keep = sorted(special + rest)
    sub = dict(full)
    scored = [i for i in full["scored"]["ids"] if i in keep]
    sub.update({"dryrun": True, "dryrun_rule": "FR_16124, the lowest-id empty-mask LF chip, and the first 8 other LF "
                                              "chips by sorted file_id",
                "lf": _block(keep), "scored": _block(scored), "lf_only": _block([i for i in keep if i not in scored]),
                "empty_lf": [i for i in full["empty_lf"] if i in keep],
                "guard_failed": [i for i in full["guard_failed"] if i in keep],
                "centres": {k: full["centres"][k] for k in keep}})
    return sub


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--out", required=True)
    ap.add_argument("--dryrun10", action="store_true")
    args = ap.parse_args()
    root = Path(args.root)
    out = Path(args.out)
    if out.exists():
        print(f"REFUSED: {out} exists (never overwritten)", file=sys.stderr)
        return 2
    data = root / "data" / "raw" / "ai4boundaries"
    recs = M.load_manifest(data / M.MANIFEST_FILENAME)
    ids = [r.file_id for r in M.select(recs, country="FR", split="val")]
    full = build(ids, lambda f: data / "images" / "FR" / f"{f}_S2_10m_256.nc", root / S.PREFLIGHT_RELPATH, EXPECTED_EXCLUDED)
    assert full["lf"]["n"] == 269 and full["scored"]["n"] == 255 and full["lf_only"]["n"] == 14, full["lf"]["n"]
    res = dryrun_subset(full) if args.dryrun10 else full
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    print(f"wrote {out}: LF {res['lf']['n']}, scored {res['scored']['n']}, LF-only {res['lf_only']['n']}; "
          f"full-set check passed (12 chip-rule exclusions, LF 269, scored 255); sha256 {S.sha256_file(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
