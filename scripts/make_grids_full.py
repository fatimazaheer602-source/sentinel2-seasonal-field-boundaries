"""Write configs/grids-full.json (Section 10.4 values evaluated once, as floats). No data read.
  python -I -B scripts/make_grids_full.py --out PATH [--arms A6,A1,...]   (default: every arm of the tiers)
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fieldseg import select as S  # noqa: E402

ALL = ["A6", "A1", "Amean", "C6", "C6-LF", "A6-LF", "C6-LF-Esp", "FG", "FS", "KM", "GMM", "KM-LF", "GMM-LF", "SKW", "B", "E1"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--arms", default=",".join(ALL))
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists():
        print(f"REFUSED: {out} exists (never overwritten)", file=sys.stderr)
        return 2
    base = json.loads((Path(args.root) / "configs" / "grids.json").read_text())
    g = S.build_grids_full(base, args.arms.split(","))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(g, indent=1))
    print(f"wrote {out}; sha256 {S.sha256_file(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
