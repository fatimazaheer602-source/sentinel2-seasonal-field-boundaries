"""``configs/at/grids-full.json``: the French ``configs/grids-full.json`` with only ``arms``, ``cost.n_scored`` and
``cost.n_lf_only`` changed (Sections 3.2, 5.2; Decision 2 keeps all 16 arms).

    .venv/bin/python -I -B atpk/at_grids.py [--root R] [--arms A6,A1,...]

It refuses to write anything that differs from the French file in any other value, and never overwrites.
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

from atpk import at_protocol as AP  # noqa: E402
from atpk import common as C  # noqa: E402

ALLOWED_DIFF = ("arms", "cost.n_scored", "cost.n_lf_only")


def diff_paths(a, b, prefix: str = "") -> list[str]:
    """Dotted paths at which two JSON values differ (a list or scalar counts as one leaf)."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            p = f"{prefix}.{k}" if prefix else str(k)
            if k not in a or k not in b:
                out.append(p)
            else:
                out += diff_paths(a[k], b[k], p)
        return out
    return [] if a == b else [prefix]


def build_at_grids(base: dict, n_scored: int, n_lf_only: int, arms=None) -> dict:
    """The AT grids document. ``arms`` defaults to every French arm; it may only be a subset of them, in French order."""
    out = json.loads(json.dumps(base))
    if arms is not None:
        arms = list(arms)
        unknown = [a for a in arms if a not in base["arms"]]
        if unknown:
            raise C.AtRefusal(f"arms not in the French grids: {unknown}")
        out["arms"] = [a for a in base["arms"] if a in arms]
    out["cost"]["n_scored"] = int(n_scored)
    out["cost"]["n_lf_only"] = int(n_lf_only)
    bad = [p for p in diff_paths(base, out) if p not in ALLOWED_DIFF]
    if bad:
        raise C.AtRefusal(f"the AT grids would differ from the French grids at {bad}")
    return out


def write_at_grids(root: Path, arms=None) -> tuple[Path, str]:
    P = C.AtPaths(root)
    if P.grids_at.exists():
        raise C.AtRefusal(f"{P.grids_at} exists (never overwritten)")
    if not P.chipsets_at.exists():
        raise C.AtRefusal("configs/at/chipsets.json is missing: build the chip sets first")
    cs = json.loads(P.chipsets_at.read_text())
    base = json.loads(P.grids_base.read_text())
    doc = build_at_grids(base, cs["scored"]["n"], cs["lf_only"]["n"], arms)
    P.cfg_at.mkdir(parents=True, exist_ok=True)
    with open(P.grids_at, "x", encoding="utf-8") as fh:
        fh.write(json.dumps(doc, indent=1))
    return P.grids_at, C.sha256_path(P.grids_at)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--arms", default=None, help="comma-separated subset (default: all French arms)")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        AP.entry_guard(root)
        C.install_standard_hook(root)
        path, sha = write_at_grids(root, a.arms.split(",") if a.arms else None)
    except C.protocol.ProtocolError as exc:
        return C.refuse_exit(exc)
    print(f"wrote {path}; sha256 {sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
