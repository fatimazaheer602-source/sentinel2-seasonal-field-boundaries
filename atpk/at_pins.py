"""configs/at/atpk_pins.json: the hashes that bind the new code, design, ADR and freezes together (Section 3.1, AP2).

    .venv/bin/python -I -B atpk/at_pins.py write [--update]     right after the AT freeze (E4); --update at E5 only
    .venv/bin/python -I -B atpk/at_pins.py verify

Pinned: every ``atpk/*.py`` (the tests directory is not pinned), the design file, ADR 0014, ``configs/frozen_v3.json``,
``configs/at/frozen.json`` and, if it exists, ``configs/at/a6px_frozen.json``.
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

from atpk import common as C  # noqa: E402


def _rel(root: Path, p: Path) -> str:
    return Path(p).relative_to(root).as_posix()


def compute_pins(root: Path) -> dict:
    """The pins as they would be written now. Refuses if the AT freeze or ADR 0014 is missing."""
    root = Path(root)
    P = C.AtPaths(root)
    if not P.freeze_l.exists():
        raise C.AtRefusal(f"{_rel(root, P.freeze_l)} is missing: pins are written after the AT freeze")
    if not P.freeze_t.exists():
        raise C.AtRefusal(f"{_rel(root, P.freeze_t)} is missing")
    if not P.design.exists():
        raise C.AtRefusal(f"{_rel(root, P.design)} is missing")
    files = {_rel(root, f): C.sha256_path(f) for f in sorted(P.atpk.glob("*.py"))}
    freezes = {_rel(root, P.freeze_t): C.sha256_path(P.freeze_t), _rel(root, P.freeze_l): C.sha256_path(P.freeze_l)}
    if P.freeze_x.exists():
        freezes[_rel(root, P.freeze_x)] = C.sha256_path(P.freeze_x)
    adr = P.adr0014()
    return {"version": 1, "atpk_files": files,
            "design": {_rel(root, P.design): C.sha256_path(P.design)},
            "adr0014": {_rel(root, adr): C.sha256_path(adr)},
            "freezes": freezes}


def write_pins(root: Path, *, update: bool = False) -> dict:
    """Write configs/at/atpk_pins.json. Never overwrites, except ``update`` (A6-px freeze added at E5), which is
    refused once any Austrian test read line exists."""
    root = Path(root)
    P = C.AtPaths(root)
    if P.pins.exists():
        if not update:
            raise C.AtRefusal(f"{_rel(root, P.pins)} exists (never overwritten; --update is for E5 only)")
        if P.test_reads.exists() and P.test_reads.stat().st_size > 0:
            raise C.AtRefusal("pins may not be updated once an Austrian test read has started")
    doc = compute_pins(root)
    P.pins.parent.mkdir(parents=True, exist_ok=True)
    P.pins.write_text(json.dumps(doc, indent=1, sort_keys=True))
    return doc


def verify_pins(root: Path) -> list[str]:
    """Differences between the pins file and the files now on disk (empty list = they recompute)."""
    root = Path(root)
    P = C.AtPaths(root)
    if not P.pins.exists():
        return [f"{_rel(root, P.pins)} is missing"]
    pinned = json.loads(P.pins.read_text())
    try:
        now = compute_pins(root)
    except C.AtRefusal as exc:
        return [str(exc)]
    bad: list[str] = []
    for block in ("atpk_files", "design", "adr0014", "freezes"):
        a, b = pinned.get(block, {}), now[block]
        for k in sorted(set(a) | set(b)):
            if k not in a:
                bad.append(f"{block}: {k} is not pinned")
            elif k not in b:
                bad.append(f"{block}: {k} is pinned but missing")
            elif a[k] != b[k]:
                bad.append(f"{block}: {k} changed since the pins were written")
    return bad


def require_pins(root: Path) -> None:
    bad = verify_pins(root)
    if bad:
        raise C.AtRefusal("atpk_pins.json does not recompute: " + "; ".join(bad))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("action", choices=("write", "verify"))
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--update", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        from atpk import at_protocol
        at_protocol.entry_guard(root)
        C.install_standard_hook(root)
        if a.action == "write":
            doc = write_pins(root, update=a.update)
            print(f"wrote {C.AtPaths(root).pins}; sha256 {C.sha256_path(C.AtPaths(root).pins)}; "
                  f"{len(doc['atpk_files'])} atpk files pinned")
            return 0
        require_pins(root)
        print("pins verified")
        return 0
    except C.protocol.ProtocolError as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
