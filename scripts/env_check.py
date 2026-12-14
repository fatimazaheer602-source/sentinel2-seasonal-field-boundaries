"""Gate G0(b): the real-file check in the venv (build-spec-full.md Section 2.8). Row R20: it reads validation masks.

Calls io.load_chip on all French validation images, and io.load_mask plus io.check_alignment on all their masks. Passes
only if: the empty-mask set equals the empty set of results/phase0/mask_preflight_v2.json; io.load_mask on FR_16124 raises
MaskIntegrityError code M6 with the message the preflight records, and the preflight records 25 extent pixels for FR_16124
(no second reader counts its pixels); nothing else fails. Writes <out>/env_check.json (never overwritten).
Run: python -I -B scripts/env_check.py [--out-root DIR]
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

from fieldseg import io, manifest as M, protocol, select as S  # noqa: E402


def run_check(P, ids, preflight: dict) -> dict:
    empty, fails, chip_fails = [], {}, {}
    for fid in ids:
        try:
            chip = io.load_chip(P.img(fid))
        except Exception as exc:
            chip_fails[fid] = f"{type(exc).__name__}: {exc}"
            continue
        try:
            mask = io.load_mask(P.msk(fid))
            io.check_alignment(chip, mask)
            if io.is_empty(mask):
                empty.append(fid)
        except io.MaskIntegrityError as exc:
            fails[fid] = {"code": exc.code, "message": str(exc)}
        except Exception as exc:
            fails[fid] = {"code": type(exc).__name__, "message": str(exc)}
    pre = {r["file_id"]: r for r in preflight["per_chip"]}
    pre_empty = sorted(r["file_id"] for r in preflight["per_chip"] if r.get("empty"))
    problems = []
    if sorted(empty) != pre_empty:
        problems.append(f"empty set differs from the preflight: {sorted(set(empty) ^ set(pre_empty))}")
    want = fails.get("FR_16124")
    if "FR_16124" in ids:
        if not want or want["code"] != "M6":
            problems.append(f"FR_16124 did not raise M6: {want}")
        elif want["message"] != pre["FR_16124"].get("detail"):
            problems.append("FR_16124's M6 message differs from the preflight's")
        if preflight.get("waived", {}).get("FR_16124", {}).get("extent_pixels") != 25:
            problems.append("the preflight does not record 25 extent pixels for FR_16124")
    other = {k: v for k, v in fails.items() if k != "FR_16124"}
    if other:
        problems.append(f"other mask failures: {other}")
    if chip_fails:
        problems.append(f"chip load failures: {chip_fails}")
    return {"n_checked": len(ids), "n_empty": len(empty), "empty": sorted(empty), "mask_failures": fails,
            "chip_load_failures": chip_fails, "problems": problems, "passed": not problems}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    args = ap.parse_args(argv)
    P = protocol.paths_from(args)
    protocol.require_touch(P.root, "R20")
    out = P.out / "env_check.json"
    if out.exists():
        print(f"REFUSED: {out} exists (never overwritten)", file=sys.stderr)
        return 2
    recs = M.load_manifest(P.data / M.MANIFEST_FILENAME)
    ids = [r.file_id for r in M.select(recs, country="FR", split="val")]
    pre = json.loads((P.root / S.PREFLIGHT_RELPATH).read_text())
    res = run_check(P, sorted(ids), pre)
    P.out.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1))
    print(f"env_check: {res['n_checked']} chips, {res['n_empty']} empty, passed={res['passed']} {res['problems']}")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
