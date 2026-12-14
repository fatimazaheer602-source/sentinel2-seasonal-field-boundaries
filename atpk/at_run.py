"""Run the reused French scripts for Austria, after checking the AT row and the GO line of the step (Sections 3.2, 5.3).

    .venv/bin/python -I -B atpk/at_run.py <step> [--workers N] [--root R] [--print-only]

Each step starts one of exactly five frozen scripts as a subprocess with
``--cfg-root configs/at --out-root results/at/val --worklog docs/at-gates.md``. No other script can be started here.
The table STEPS is the single place that says which label-touch row and which GO line a step needs. Its entries are
inferred where the design does not say (see the final report of package B1): the probe is image-only and needs no row;
select_params (pass 1 and final) and the sweeps read AT validation counts (R39); extend_grids needs R41; the extension
sweep and the final selection need R39 and R41; select_lf needs R40; evaluate_val needs R44.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from atpk import at_protocol as AP  # noqa: E402
from atpk import common as C  # noqa: E402

MAX_WORKERS = 6
ALLOWED_SCRIPTS = frozenset({"sweep_val.py", "select_lf.py", "select_params.py", "extend_grids.py", "evaluate_val.py"})


@dataclass(frozen=True)
class Step:
    script: str
    flags: tuple = ()             # fixed extra arguments
    rows: tuple = ()              # label-touch rows that must exist before the script starts
    go_prefix: str | None = None  # worklog GO line that must exist
    grids_sha: bool = True        # pass --grids-sha256 (sha256 of configs/at/grids-full.json)
    ext_sha: bool = False         # pass --grids-ext-sha256 (sha256 of configs/at/grids-full-ext.json)
    workers: bool = False         # the script takes --workers
    needs_freeze: bool = False    # pass --frozen configs/at/frozen.json


STEPS: dict[str, Step] = {
    "probe": Step("sweep_val.py", ("--probe",), workers=True),
    "sweep": Step("sweep_val.py", (), (C.ROW_SWEEP,), C.GO_SWEEP_PREFIX, workers=True),
    "assemble": Step("sweep_val.py", ("--assemble",), (C.ROW_SWEEP,), workers=True),
    "select-lf": Step("select_lf.py", (), (C.ROW_LF,), workers=True),
    "select-pass1": Step("select_params.py", ("--pass1",), (C.ROW_SWEEP,)),
    "extend": Step("extend_grids.py", (), (C.ROW_EXTENSION,)),
    "extend-complete": Step("extend_grids.py", ("--complete",), (C.ROW_EXTENSION,)),
    "ext-sweep": Step("sweep_val.py", ("--extension",), (C.ROW_SWEEP, C.ROW_EXTENSION), C.GO_EXT_SWEEP_PREFIX,
                      ext_sha=True, workers=True),
    "select-final": Step("select_params.py", (), (C.ROW_SWEEP, C.ROW_EXTENSION), ext_sha=True),
    "evaluate": Step("evaluate_val.py", (), (C.ROW_EVAL,), grids_sha=False, workers=True, needs_freeze=True),
}
for _s in STEPS.values():
    assert _s.script in ALLOWED_SCRIPTS, _s.script


def check_step(root: Path, name: str, *, verify=None) -> Step:
    """Every refusal of a step, before anything starts: UNSEALED marker, frozen_v3, PREREG lock, AP7, the chip sets and
    grids, the label-touch rows and the GO line."""
    if name not in STEPS:
        raise C.AtRefusal(f"unknown step {name!r}; steps: {sorted(STEPS)}")
    step = STEPS[name]
    root = Path(root)
    P = C.AtPaths(root)
    AP.entry_guard(root, verify=verify)
    for f in (P.chipsets_at, P.grids_at):
        if not f.exists():
            raise C.AtRefusal(f"{f.relative_to(root).as_posix()} is missing")
    if step.ext_sha and not (P.cfg_at / "grids-full-ext.json").exists():
        raise C.AtRefusal("configs/at/grids-full-ext.json is missing: run the extension first")
    for r in step.rows:
        C.require_row(root, r)
    if step.go_prefix and not C.worklog_lines(P.worklog, step.go_prefix):
        raise C.AtRefusal(f"the worklog has no line beginning {step.go_prefix!r}")
    if step.needs_freeze:
        C.refuse_frozen_v3_on_at_val(P.freeze_l, P.chipsets_at, root)
        if not P.freeze_l.exists():
            raise C.AtRefusal("configs/at/frozen.json is missing")
    return step


def build_command(root: Path, name: str, workers: int = MAX_WORKERS, python: str | None = None) -> list[str]:
    step = STEPS[name]
    P = C.AtPaths(root)
    cmd = [python or sys.executable, "-I", "-B", str(Path(root) / "scripts" / step.script),
           "--root", str(root), "--cfg-root", str(P.cfg_at), "--out-root", str(P.out_val), "--worklog", str(P.gates)]
    if step.grids_sha:
        cmd += ["--grids-sha256", C.sha256_path(P.grids_at)]
    if step.ext_sha:
        cmd += ["--grids-ext-sha256", C.sha256_path(P.cfg_at / "grids-full-ext.json")]
    if step.needs_freeze:
        cmd += ["--frozen", str(P.freeze_l)]
    if step.workers:
        cmd += ["--workers", str(max(1, min(int(workers), MAX_WORKERS)))]
    cmd += list(step.flags)
    return cmd


def run_step(root: Path, name: str, *, workers: int = MAX_WORKERS, verify=None, python: str | None = None,
             checked: bool = False) -> int:
    """Check (unless the caller just did), then start the script and return its exit code."""
    if not checked:
        check_step(root, name, verify=verify)
    cmd = build_command(root, name, workers, python)
    env = dict(os.environ)
    for v in C.THREAD_VARS:
        env[v] = "1"
    print("running:", " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=str(root), env=env).returncode


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=sorted(STEPS))
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--workers", type=int, default=MAX_WORKERS)
    ap.add_argument("--print-only", action="store_true", help="check the step and print the command; start nothing")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        if a.print_only:
            check_step(root, a.step)
            C.install_standard_hook(root)
            print(" ".join(build_command(root, a.step, a.workers)))
            return 0
        check_step(root, a.step)
        C.install_standard_hook(root)
        return run_step(root, a.step, workers=a.workers, checked=True)
    except C.protocol.ProtocolError as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
