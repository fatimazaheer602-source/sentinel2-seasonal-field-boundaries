"""Compare the validation tables with the rehearsal tables (build-spec-full.md Section 12.4 step 3).

Asserts the rehearsal's scored set equals chipsets.json's, its empty set the LF-only empty chips, its guard-failed set
the guard-failed chips; compares the two tables.json over report.comparable_keys only: identical keys and strings, and
every number bitwise equal (float.hex; NaN equals NaN). Writes <rehearsal-root>/check.json (exact, n_values_compared,
first_mismatch, excluded_keys, frozen_sha256). exact false blocks P5.
Run: python -I -B scripts/check_rehearsal.py [--cfg-root D --out-root D --rehearsal-root D --frozen F]
"""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fieldseg import protocol, report, select as S  # noqa: E402


def compare(a, b, path, counter, first):
    """Walk two JSON values; record the first difference. Numbers: float.hex equality, NaN equals NaN."""
    if first:
        return
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, str) or isinstance(b, str):
        counter[0] += 1
        if type(a) is not type(b) or a != b:
            first.append({"path": path, "validation": a, "rehearsal": b})
        return
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        counter[0] += 1
        fa, fb = float(a), float(b)
        same = (math.isnan(fa) and math.isnan(fb)) or fa.hex() == fb.hex()
        if not same:
            first.append({"path": path, "validation": a, "rehearsal": b})
        return
    if isinstance(a, dict) and isinstance(b, dict):
        if sorted(a) != sorted(b):
            first.append({"path": path, "keys_validation": sorted(a), "keys_rehearsal": sorted(b)})
            return
        for k in sorted(a):
            compare(a[k], b[k], f"{path}/{k}", counter, first)
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            first.append({"path": path, "len_validation": len(a), "len_rehearsal": len(b)})
            return
        for i, (x, y) in enumerate(zip(a, b)):
            compare(x, y, f"{path}[{i}]", counter, first)
        return
    first.append({"path": path, "type_validation": type(a).__name__, "type_rehearsal": type(b).__name__})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--rehearsal-root", default=None)
    ap.add_argument("--frozen", default=None)
    args = ap.parse_args(argv)
    P = protocol.paths_from(args)
    rr = Path(args.rehearsal_root) if args.rehearsal_root else P.root / "results" / "rehearsal"
    fpath = Path(args.frozen) if args.frozen else P.cfg / "frozen.json"
    cs = S.load_chipsets(P.root, P.cfg / "chipsets.json")
    cl = json.loads((rr / "classification.json").read_text())
    problems = []
    if cl["scored"] != cs["scored"]["ids"]:
        problems.append("the rehearsal's scored set differs from chipsets.json")
    if cl["empty"] != sorted(cs["empty_lf"]):
        problems.append("the rehearsal's empty set differs from the empty LF chips")
    if sorted(cl["guard_failed"]) != sorted(cs["guard_failed"]):
        problems.append("the rehearsal's guard-failed set differs from chipsets.json")
    tv = json.loads((P.out / "tables.json").read_text())
    tr = json.loads((rr / "tables.json").read_text())
    keys_v, keys_r = report.comparable_keys(tv), report.comparable_keys(tr)
    counter, first = [0], []
    if keys_v != keys_r:
        first.append({"path": "/", "keys_validation": keys_v, "keys_rehearsal": keys_r})
    for k in keys_v:
        compare(tv[k], tr.get(k), f"/{k}", counter, first)
        if first:
            break
    excluded = {k: report.EXCLUDED_REASON.get(k, "not a comparable item") for k in sorted(set(tv) | set(tr)) if k not in report.COMPARABLE}
    exact = not problems and not first
    chk = {"exact": exact, "n_values_compared": counter[0], "first_mismatch": first[0] if first else None,
           "problems": problems, "excluded_keys": excluded, "compared_keys": keys_v,
           "frozen_sha256": S.sha256_file(fpath)}
    rr.mkdir(parents=True, exist_ok=True)
    (rr / "check.json").write_text(json.dumps(chk, indent=1, sort_keys=True))
    print(f"exact: {exact}; values compared: {counter[0]}; first mismatch: {chk['first_mismatch']}; problems: {problems}")
    return 0 if exact else 1


if __name__ == "__main__":
    sys.exit(main())
