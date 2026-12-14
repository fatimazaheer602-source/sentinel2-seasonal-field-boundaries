"""Refusals, preconditions and path conventions (build-spec-full Sections 10.4, 10.5b, 10.6, 12.1).

Deliberately outside ``select.KEY_FILES``: it changes no count, and a fix to a refusal must not invalidate a
sweep. It imports no scoring module (no metrics, aggregate), because the label-free selection script imports it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
GO_PREFIX = "GO test-read (Fatimah, "
GO2_PREFIX = "GO test-read-2 (Fatimah, "
SCRATCH_PREFIX = "SCRATCH-INVENTORY test-files-removed (Fatimah, "
REVIEW_PREFIX = "TEST-SCRIPTS reviewed (lead review, "
EXT_PREFIX = "EXTENSION grids-full-ext.json sha256="
PRED_PREFIX = "PREDICTIONS test h_pred="
FROZEN_V1_PREFIX = "FROZEN "  # the worklog line recording configs/frozen.json
FROZEN_VN_RE = re.compile(r"^FROZEN-V(\d+) ")  # ... and the one recording configs/frozen_v<n>.json
_FREEZE_FILE_RE = re.compile(r"^frozen(?:_v(\d+))?\.json$")


class ProtocolError(RuntimeError):
    """A refusal. Scripts turn it into exit code 2."""


class ForbiddenRead(OSError):
    """The label-free selection tried to open a label or a label-derived file."""


def refuse(msg: str):
    """Print REFUSED and exit with code 2 (scripts)."""
    print(f"REFUSED: {msg}", file=sys.stderr)
    raise SystemExit(2)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_path(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


@dataclass(frozen=True)
class Paths:
    """Where a run reads and writes. The dry run points ``cfg``, ``out`` and ``worklog`` at scratch copies."""

    root: Path
    cfg: Path
    out: Path
    worklog: Path

    @property
    def data(self) -> Path:
        return self.root / "data" / "raw" / "ai4boundaries"

    @property
    def label_touch(self) -> Path:
        return self.root / "configs" / "label_touch.json"

    def img(self, fid: str) -> Path:
        return self.data / "images" / fid[:2] / f"{fid}_S2_10m_256.nc"

    def msk(self, fid: str) -> Path:
        return self.data / "masks" / fid[:2] / f"{fid}_S2label_10m_256.tif"

    @classmethod
    def make(cls, root=None, cfg=None, out=None, worklog=None) -> "Paths":
        root = Path(root) if root else PROJECT_ROOT
        return cls(root, Path(cfg) if cfg else root / "configs", Path(out) if out else root / "results" / "val-full",
                   Path(worklog) if worklog else root / "docs" / "worklog.md")


def add_path_args(ap) -> None:
    ap.add_argument("--root", default=None, help="project root (default: this checkout)")
    ap.add_argument("--cfg-root", default=None, help="directory holding grids-full*.json, chipsets.json, frozen.json")
    ap.add_argument("--out-root", default=None, help="output root (default results/val-full)")
    ap.add_argument("--worklog", default=None, help="worklog file (default docs/worklog.md)")


def paths_from(args) -> Paths:
    return Paths.make(args.root, args.cfg_root, args.out_root, args.worklog)


def worklog_lines(worklog: Path, prefix: str) -> list[str]:
    p = Path(worklog)
    if not p.exists():
        return []
    return [ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.startswith(prefix)]


# ----------------------------------------------------------------------------- label-touch (Section 10.6)
def touch_rows(root: Path) -> list[dict]:
    return json.loads((Path(root) / "configs" / "label_touch.json").read_text(encoding="utf-8"))


def require_touch(root: Path, row_id: str) -> None:
    """Refuse (exit 2) unless ``configs/label_touch.json`` already has the row: it exists before the touch."""
    try:
        ids = {r["id"] for r in touch_rows(root)}
    except FileNotFoundError:
        refuse(f"configs/label_touch.json is missing; cannot read labels without row {row_id}")
    if row_id not in ids:
        refuse(f"label-touch row {row_id} is absent from configs/label_touch.json; add it before reading any label")


# ----------------------------------------------------------------------------- the one extension (10.4)
def check_single_extension(root: Path, frozen: dict | None = None, *, cfg: Path | None = None,
                           out: Path | None = None, worklog: Path | None = None) -> dict:
    """Section 10.4 'Once, and provably once'. Raises ProtocolError unless: extension_runs.jsonl has exactly one
    line; the worklog has exactly one line starting 'EXTENSION grids-full-ext.json sha256='; that hash, the
    jsonl line's, the sha256 of grids-full-ext.json on disk and (given a freeze) its grids_ext_sha256 are equal."""
    p = Paths.make(root, cfg, out, worklog)
    runs = p.out / "extension_runs.jsonl"
    if not runs.exists():
        raise ProtocolError(f"{runs} is missing: the extension has not run")
    lines = [ln for ln in runs.read_text().splitlines() if ln.strip()]
    if len(lines) != 1:
        raise ProtocolError(f"extension_runs.jsonl has {len(lines)} lines, expected exactly 1")
    h_jsonl = json.loads(lines[0])["grids_ext_sha256"]
    wl = worklog_lines(p.worklog, EXT_PREFIX)
    if len(wl) != 1:
        raise ProtocolError(f"the worklog has {len(wl)} lines starting {EXT_PREFIX!r}, expected exactly 1")
    h_wl = wl[0][len(EXT_PREFIX):].split()[0].strip()
    ext = p.cfg / "grids-full-ext.json"
    if not ext.exists():
        raise ProtocolError(f"{ext} is missing")
    h_disk = sha256_path(ext)
    bad = []
    if h_wl != h_jsonl:
        bad.append("worklog hash != extension_runs.jsonl hash")
    if h_disk != h_jsonl:
        bad.append("grids-full-ext.json on disk != extension_runs.jsonl hash")
    if frozen is not None and frozen.get("grids_ext_sha256") != h_jsonl:
        bad.append("frozen.json grids_ext_sha256 != extension_runs.jsonl hash")
    if bad:
        raise ProtocolError("; ".join(bad))
    return {"grids_ext_sha256": h_jsonl}


# ----------------------------------------------------------------------------- the current freeze (10.5a, F1)
def recorded_freeze_hashes(worklog: Path) -> set[str]:
    """Every sha256 recorded by a worklog line beginning 'FROZEN ' or 'FROZEN-V<n> ' (as 'sha256=<hex>')."""
    out: set[str] = set()
    p = Path(worklog)
    if not p.exists():
        return out
    for ln in p.read_text(encoding="utf-8").splitlines():
        if ln.startswith(FROZEN_V1_PREFIX) or FROZEN_VN_RE.match(ln):
            m = re.search(r"\bsha256=([0-9a-f]{64})\b", ln)
            if m:
                out.add(m.group(1))
    return out


def current_freeze(cfg: Path, worklog: Path) -> tuple[Path | None, str | None]:
    """The freeze a run must use when none is passed: the highest-numbered existing file among
    ``frozen.json`` (1), ``frozen_v2.json``, ``frozen_v3.json``, ... (numeric, so v10 > v9). Returns (path, None) when its
    sha256 equals a hash recorded in the worklog by a 'FROZEN ' / 'FROZEN-V<n> ' line; otherwise (path, reason), and
    (None, reason) when there is no freeze file. It never falls back to an older file."""
    cfg = Path(cfg)
    found: list[tuple[int, Path]] = []
    if cfg.is_dir():
        for f in cfg.iterdir():
            m = _FREEZE_FILE_RE.match(f.name)
            if m and f.is_file():
                found.append((int(m.group(1)) if m.group(1) else 1, f))
    if not found:
        return None, f"no frozen.json / frozen_v<n>.json in {cfg}"
    n, path = max(found, key=lambda t: t[0])
    if sha256_path(path) not in recorded_freeze_hashes(worklog):
        return path, (f"the current freeze {path.name} has a sha256 that no worklog line beginning "
                      f"'FROZEN ' or 'FROZEN-V<n> ' records")
    return path, None


# ----------------------------------------------------------------------------- test preconditions (12.1)
def test_preconditions(root: Path, mode: str, *, frozen_path: Path | None = None, cfg: Path | None = None,
                       out: Path | None = None, worklog: Path | None = None) -> list[str]:
    """Unmet conditions (empty list = go). mode 'test': P1-P5. mode 'rehearsal': P3 only. Reads the worklog, the
    freeze and the rehearsal check; it never lists, sizes or opens a test-split file."""
    if mode not in ("test", "rehearsal"):
        raise ValueError(mode)
    from . import frozen_run

    root = Path(root)
    p = Paths.make(root, cfg, out, worklog)
    # 10.5a: an explicit path is used as given; with none, the CURRENT freeze is resolved (never a hard-coded frozen.json)
    fp, fp_problem = (Path(frozen_path), None) if frozen_path else current_freeze(p.cfg, p.worklog)
    unmet: list[str] = []
    if mode == "test":
        if not worklog_lines(p.worklog, GO_PREFIX):
            unmet.append(f"P1: the worklog has no line beginning {GO_PREFIX!r}")
        if not worklog_lines(p.worklog, SCRATCH_PREFIX):
            unmet.append(f"P2: the worklog has no line beginning {SCRATCH_PREFIX!r}")
    if fp_problem:
        unmet.append(f"P3: {fp_problem}")
    else:
        try:
            frozen_run.verify_frozen(root, fp, p.out, cfg=p.cfg, worklog=p.worklog)
        except (ProtocolError, SystemExit, FileNotFoundError, KeyError, AssertionError) as exc:
            unmet.append(f"P3: verify_frozen failed: {exc}")
    if mode == "test":
        try:
            shas = [sha256_path(root / "scripts" / n) for n in ("predict_test.py", "evaluate_test.py")]
        except FileNotFoundError:
            shas = ["<script missing>"]
        rv = [ln for ln in worklog_lines(p.worklog, REVIEW_PREFIX) if all(s in ln for s in shas)]
        if not rv:
            unmet.append(f"P4: no worklog line beginning {REVIEW_PREFIX!r} with the sha256 of predict_test.py and evaluate_test.py")
        chk = root / "results" / "rehearsal" / "check.json"
        try:
            c = json.loads(chk.read_text())
            if fp_problem:
                unmet.append("P5: no recorded current freeze to compare results/rehearsal/check.json with")
            elif not (c.get("exact") is True and c.get("frozen_sha256") == sha256_path(fp)):
                unmet.append(f"P5: results/rehearsal/check.json is not exact for the current freeze ({fp.name})")
        except (FileNotFoundError, ValueError, OSError):
            unmet.append("P5: results/rehearsal/check.json is missing or unreadable")
    return unmet


# ----------------------------------------------------------------------------- S6: the files of a test run (by name)
def missing_test_files(root: Path, ids, *, cfg: Path | None = None) -> list[str]:
    """For each chip id, its image and its mask must exist BY NAME. Only ``os.path.exists`` is used: no file is opened,
    read or listed. Returns the missing files as project-relative POSIX paths, in id order (image before mask)."""
    p = Paths.make(root, cfg)
    missing: list[str] = []
    for fid in ids:
        for path in (p.img(str(fid)), p.msk(str(fid))):
            if not os.path.exists(path):
                missing.append(Path(path).relative_to(p.root).as_posix())
    return missing


def check_test_files_main(argv: list[str] | None = None) -> int:
    """CLI for the 12.3 pre-read check (run it after download --kind masks and before evaluate_test). Exit 0 when
    nothing is missing, 1 when something is, 2 on a usage error. Reads chips.json (the file written by predict_test)
    or takes --ids. It also prints the load-guard exclusions of chips.json: a missing image shows up only there."""
    import argparse

    ap = argparse.ArgumentParser(description=check_test_files_main.__doc__.split("\n")[0])
    ap.add_argument("--root", default=None)
    ap.add_argument("--chips-json", default=None, help="results/test/predictions/chips.json")
    ap.add_argument("--ids", default=None, help="comma-separated chip ids (instead of --chips-json)")
    ap.add_argument("--exclusions-only", action="store_true",
                    help="only print chips.json's exclusions (after predict_test, before the masks exist); checks no file")
    try:
        a = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2
    if bool(a.chips_json) == bool(a.ids):
        print("REFUSED: give exactly one of --chips-json and --ids", file=sys.stderr)
        return 2
    excl: dict = {}
    if a.chips_json:
        info = json.loads(Path(a.chips_json).read_text(encoding="utf-8"))
        ids = list(info["predicted"])
        excl = {k: v for k, v in info.get("exclusions", {}).items() if "load guard" in str(v)}
    else:
        ids = [i for i in a.ids.split(",") if i]
    if a.exclusions_only:
        if not a.chips_json:
            print("REFUSED: --exclusions-only needs --chips-json", file=sys.stderr)
            return 2
        allx = json.loads(Path(a.chips_json).read_text(encoding="utf-8")).get("exclusions", {})
        for k, v in sorted(allx.items()):
            print(f"EXCLUDED {k}: {v}")
        print(f"{len(ids)} predicted, {len(allx)} excluded ({len(excl)} by a load guard: a missing image shows only there)")
        return 1 if excl else 0
    miss = missing_test_files(Path(a.root) if a.root else PROJECT_ROOT, ids)
    for m in miss:
        print(f"MISSING {m}")
    for k, v in sorted(excl.items()):
        print(f"LOAD-GUARD EXCLUSION {k}: {v}")
    print(f"checked {len(ids)} chip ids: {len(miss)} missing file(s), {len(excl)} load-guard exclusion(s)")
    return 1 if miss else 0


# ----------------------------------------------------------------------------- label-free guards (6.10, D17)
def _forbidden(path: str, out_root: str, results_root: str) -> str | None:
    ap = os.path.abspath(path)
    sweep = os.path.join(out_root, "sweep") + os.sep
    lf = os.path.join(out_root, "sweep", "LF") + os.sep
    if ap.startswith(sweep) and not ap.startswith(lf):
        return "a sweep file outside sweep/LF/ (counts are label-derived)"
    parts = ap.split(os.sep)
    base = parts[-1]
    if "masks" in parts or "_S2label_" in base:
        return "a mask"
    if base.startswith("mask_preflight"):
        return "a mask-preflight file"
    return None


def install_label_free_guards(out_root: Path, project_root: Path | None = None) -> None:
    """Install the two guards of Section 6.10: an audit hook on ``open`` and a wrapper around ``h5py.File``.
    Irreversible for the process; run it only in the label-free script (or a subprocess)."""
    out_abs = os.path.abspath(out_root)
    res_abs = os.path.abspath(Path(project_root or PROJECT_ROOT) / "results")

    def hook(event, args):
        if event == "open" and args:
            a = args[0]
            if isinstance(a, int):
                return
            try:
                p = os.fsdecode(a)
            except TypeError:
                return
            why = _forbidden(p, out_abs, res_abs)
            if why:
                raise ForbiddenRead(f"label-free selection may not open {why}: {p}")

    sys.addaudithook(hook)
    import h5py

    orig = h5py.File

    class GuardedFile(orig):  # type: ignore[misc, valid-type]
        def __init__(self, name, *a, **k):
            try:
                p = os.fsdecode(name)
            except TypeError:
                p = ""
            ap = os.path.abspath(p) if p else ""
            if ap.startswith(res_abs + os.sep) and ap.endswith((".nc", ".h5")):
                raise ForbiddenRead(f"label-free selection may not open a result file with h5py: {p}")
            super().__init__(name, *a, **k)

    h5py.File = GuardedFile
    try:
        import h5py._hl.files as _f
        _f.File = GuardedFile
    except Exception:  # pragma: no cover
        pass
