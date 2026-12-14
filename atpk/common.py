"""Shared paths, row ids, gate-line prefixes, key names and the audit hook of the Austria/Punjab extension.

Design: docs/design/extension-AT-PK-design.md (Sections 2.4, 2.6, 2.7, 2.8, 3.2). This module imports no numpy,
so an entry script may import it after setting the thread variables of BS 2.6.

Public names
------------
Paths
    ROOT                         default project root (this checkout); every function takes ``root`` explicitly
    AtPaths(root)                every path of the extension, derived from one root (tests pass a tmp root)
    SEALED_ROOT                  the folder outside the project that holds the sealed French test labels
Constants
    ROW_*                        label-touch row ids R38..R47 (Appendix A)
    *_PREFIX                     worklog / ledger line prefixes (Section 2.6); French prefixes are imported, never retyped
    FRENCH_PREFIXES              every French prefix an AT line must not start with (Appendix B)
    MIN_FREE_BYTES               15 GB floor of Decision 4 (decimal); PROJECTION_MARGIN_BYTES (+1 GB, F5)
    FROZEN_V3_SHA256             sha256 of configs/frozen_v3.json named in the design
    STATUS_*                     statuses of results/at/test/test_reads.jsonl
    X_ARMS, MONTH_NAMES          the three A6-px arms; month names of the six dates
    PREFLIGHT_DESIGN_KEY, PREFLIGHT_ADR_KEY     keys of mask_preflight_at.json that lock the design and ADR hashes
    CHECK_* keys                 keys of results/at/rehearsal/check.json that AP4 reads
Errors and helpers
    AtRefusal                    a refusal (subclass of protocol.ProtocolError); entry points turn it into exit 2
    ForbiddenAtRead              raised by the audit hook (subclass of protocol.ForbiddenRead)
    CrsMismatch, check_epsg3035  the EPSG:3035 check of Section 4 item 4
    refuse_exit(exc)             print REFUSED and return 2
    sha256_path, sha256_text, worklog_lines, append_jsonl, read_jsonl, require_row, require_not_unsealed,
    thread_env, one_adr_path, refuse_frozen_v3_on_at_val
Audit hook (Section 2.4)
    HookContext, ReadState       state of the hook; read once, never re-read by the hook itself
    read_state_from_log          "before" | "started" | "completed" from the text of test_reads.jsonl
    refusal_reason(path, ctx)    pure string decision, no file access (this is what the tests exercise)
    load_context(root, ...)      builds a HookContext from the files of ``root``
    install_audit_hook(ctx)      installs ``sys.addaudithook`` (irreversible for the process)
    install_standard_hook(root)  load_context + install_audit_hook: what each entry point calls after its guards
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:  # entry scripts already do this; harmless for imports from tests
    sys.path.insert(0, str(ROOT / "src"))

from fieldseg import protocol  # noqa: E402  (stdlib-only module of the frozen code)

# Outside the repository. Set FIELDSEG_SEALED_ROOT to move it; the default is a "sealed" folder next to the repository folder.
SEALED_ROOT = Path(os.environ.get("FIELDSEG_SEALED_ROOT", ROOT.parent / "sealed"))

# ----------------------------------------------------------------------------- label-touch rows (Appendix A)
ROW_FR_TEST_PANELS = "R36"
ROW_DESIGN_SCOPE = "R37"
ROW_PREFLIGHT = "R38"   # AT validation mask preflight
ROW_SWEEP = "R39"       # AT local sweep
ROW_LF = "R40"          # AT label-free selections
ROW_EXTENSION = "R41"   # AT single grid extension
ROW_A6PX_FR = "R42"     # A6-px tau selection on French validation
ROW_A6PX_AT = "R43"     # A6-px and C6x selection on AT validation
ROW_EVAL = "R44"        # AT validation evaluation and rehearsal
ROW_READ = "R45"        # Austrian test read 1
ROW_DEMO_AT = "R46"     # AT test demo export
ROW_UNSEAL_FR = "R47"   # one-time French reference unseal

# ----------------------------------------------------------------------------- worklog and ledger prefixes (Section 2.6)
PREREG_PREFIX = "PREREG AT-PK design sha256="
PREREG_AMEND_PREFIX = "PREREG AT-PK amend-"
GO_SWEEP_PREFIX = "GO AT-sweep (Fatimah, "
GO_EXT_SWEEP_PREFIX = "GO AT-extension-sweep (Fatimah, "
GO_READ_PREFIX = "GO AT-test-read (Fatimah, "
GO_READ2_PREFIX = "GO AT-test-read-2 (Fatimah, "
GO_PK_PREFIX = "GO PK-tiles (Fatimah, "
GO_UNSEAL_PREFIX = "GO FR-test-demo-unseal (Fatimah, "
UNSEAL_START_PREFIX = "FR-REF-UNSEAL start ("
UNSEAL_END_PREFIX = "FR-REF-UNSEAL end ("
UNSEAL_ABORT_PREFIX = "FR-REF-UNSEAL aborted ("
A6PX_PROBE_PREFIX = "A6-px probe "
A6PX_DROP_PREFIX = "A6-px dropped (probe guard) "
VOID_PREFIX = "AT-test-read void ("
RULING_PREFIX = "AT-RULING (Fatimah, "
PRED_PREFIX = "PREDICTIONS AT-test h_pred="
REVIEW_PREFIX = "AT-TEST-SCRIPTS reviewed (independent review, "
LEDGER_COPY_PREFIX = "- AT ledger: "
# docs/at-gates.md only (French line formats, never in docs/worklog.md un-prefixed):
GATES_EXT_PREFIX = protocol.EXT_PREFIX
GATES_FROZEN_PREFIX = protocol.FROZEN_V1_PREFIX

#: Lines docs/worklog.md carries for Austria. None may start with a French prefix (Appendix B).
WORKLOG_AT_PREFIXES = (PREREG_PREFIX, PREREG_AMEND_PREFIX, GO_SWEEP_PREFIX, GO_EXT_SWEEP_PREFIX, GO_READ_PREFIX,
                       GO_READ2_PREFIX, GO_PK_PREFIX, GO_UNSEAL_PREFIX, UNSEAL_START_PREFIX, UNSEAL_END_PREFIX,
                       UNSEAL_ABORT_PREFIX, A6PX_PROBE_PREFIX, A6PX_DROP_PREFIX, VOID_PREFIX, RULING_PREFIX,
                       PRED_PREFIX, REVIEW_PREFIX, LEDGER_COPY_PREFIX)
#: French prefixes (protocol.py) plus the two other French lines the French code parses (Appendix B).
FRENCH_PREFIXES = (protocol.GO_PREFIX, protocol.GO2_PREFIX, protocol.SCRATCH_PREFIX, protocol.REVIEW_PREFIX,
                   protocol.EXT_PREFIX, protocol.PRED_PREFIX, protocol.FROZEN_V1_PREFIX, "FROZEN-V",
                   "SCRATCH-INVENTORY", "DRAFT-AUTHOR-EXPOSURE")

# ----------------------------------------------------------------------------- numbers
MIN_FREE_BYTES = 15_000_000_000          # Decision 4 (decimal)
PROJECTION_MARGIN_BYTES = 1_000_000_000  # F5: the read's pre-started projection must be >= floor + 1 GB
FROZEN_V3_SHA256 = "5582f6e8ad5e45f3e000c6d3df8f62ce87b4c1644e9c93ff7291ba46f5cd0dd4"
EXCESS_EXCLUSION_RATE = 0.20             # Section 4 item 5: report to Fatimah above this

STATUS_STARTED, STATUS_COMPLETED, STATUS_VOID = "started", "completed", "void"

# Keys other packages must use (interface contract with at_read.py / at_predict.py / a6px.py):
PREFLIGHT_DESIGN_KEY = "design_sha256"     # in results/at/val/mask_preflight_at.json (Section 2.6, F10)
PREFLIGHT_ADR_KEY = "adr0014_sha256"
CHECK_EXACT = "exact"                      # results/at/rehearsal/check.json (Section 5.6, AP4)
CHECK_FROZEN_L = "frozen_L_sha256"
CHECK_FROZEN_T = "frozen_T_sha256"
CHECK_IDENTITY = "identity_checks"         # {name: bool}, non-empty, all true
CHECK_OUTPUTS = "section6_outputs"         # [{"path": relative to root, "sha256": hex}] (the two rehearsal outputs)
FREEZES_JSON_KEYS = ("T", "L", "X", "atpk_pins")  # predictions/freezes.json (Section 2.3 step 2)

#: Arms of the A6-px freeze (predictions/X/<arm_file>/<fid>.npz; tuples/X/<arm_file>.npz): the Austrian-tau A6-px, the
#: matched baseline C6x, and A6-px with the French tau (file names A6px, C6x, A6px_at_T).
X_ARMS = ("A6-px", "C6x", "A6-px@T")
MONTH_NAMES = ("March", "April", "May", "June", "July", "August")  # io.DATES: the six months, index = A1's ``month``

THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def thread_env() -> None:
    """BS 2.6: one thread everywhere. Call before importing numpy."""
    for v in THREAD_VARS:
        os.environ[v] = "1"


class AtRefusal(protocol.ProtocolError):
    """A refusal of an atpk step. Entry points turn it into exit code 2."""


class ForbiddenAtRead(protocol.ForbiddenRead):
    """The audit hook refused to open a path."""


class CrsMismatch(AtRefusal):
    """A chip is not in EPSG:3035. A halt in the validation stages (Section 4 item 4); at_predict excludes and logs it."""


_EPSG3035_TAIL = re.compile(r'AUTHORITY\["EPSG","3035"\]\]*$')


def check_epsg3035(chip) -> None:
    """Section 4 item 4: the chip's WKT must be EPSG:3035 (io.load_chip does not check the CRS). The French chips carry
    two dialects: WKT1 (``... AUTHORITY["EPSG","3035"]``) and, for FR_35945, a WKT2 BOUNDCRS whose source CRS is
    EPSG:3035. pyproj reads both; a text that pyproj cannot parse must end in the WKT1 identifier."""
    wkt = str(chip.crs_wkt).strip()
    try:
        from pyproj import CRS
        crs = CRS.from_wkt(wkt)
        if crs.is_bound:
            crs = crs.source_crs
        epsg = crs.to_epsg()
    except Exception:
        epsg = None
    ok = epsg == 3035 or (epsg is None and _EPSG3035_TAIL.search(wkt.replace(" ", "")) is not None)
    if not ok:
        raise CrsMismatch(f"{chip.file_id}: the CRS is not EPSG:3035")


def refuse_exit(exc: BaseException) -> int:
    print(f"REFUSED: {exc}", file=sys.stderr)
    return 2


# ----------------------------------------------------------------------------- paths
@dataclass(frozen=True)
class AtPaths:
    """Every path of the extension, derived from one root."""

    root: Path

    def __post_init__(self):
        object.__setattr__(self, "root", Path(self.root))

    def _p(self, *parts) -> Path:
        return self.root.joinpath(*parts)

    data = property(lambda s: s._p("data", "raw", "ai4boundaries"))
    manifest_csv = property(lambda s: s._p("data", "raw", "ai4boundaries", "ai4boundaries_ftp_urls_sentinel2_split.csv"))
    cfg = property(lambda s: s._p("configs"))
    cfg_at = property(lambda s: s._p("configs", "at"))
    chipsets_fr = property(lambda s: s._p("configs", "chipsets.json"))
    chipsets_at = property(lambda s: s._p("configs", "at", "chipsets.json"))
    grids_base = property(lambda s: s._p("configs", "grids-full.json"))
    grids_at = property(lambda s: s._p("configs", "at", "grids-full.json"))
    freeze_t = property(lambda s: s._p("configs", "frozen_v3.json"))
    freeze_l = property(lambda s: s._p("configs", "at", "frozen.json"))
    freeze_x = property(lambda s: s._p("configs", "at", "a6px_frozen.json"))
    pins = property(lambda s: s._p("configs", "at", "atpk_pins.json"))
    label_touch = property(lambda s: s._p("configs", "label_touch.json"))
    worklog = property(lambda s: s._p("docs", "worklog.md"))
    gates = property(lambda s: s._p("docs", "at-gates.md"))
    access_log = property(lambda s: s._p("docs", "test-split-access.log"))
    design = property(lambda s: s._p("docs", "design", "extension-AT-PK-design.md"))
    decisions = property(lambda s: s._p("docs", "decisions"))
    atpk = property(lambda s: s._p("atpk"))
    out_val = property(lambda s: s._p("results", "at", "val"))
    preflight_at = property(lambda s: s._p("results", "at", "val", "mask_preflight_at.json"))
    amend_lock = property(lambda s: s._p("results", "at", "val", "amendment_lock.json"))   # written before the first mask byte
    stage1 = property(lambda s: s._p("results", "at", "val", "chips_stage1.json"))
    format_check = property(lambda s: s._p("results", "at", "val", "format_check.json"))
    results_at = property(lambda s: s._p("results", "at"))
    test_dir = property(lambda s: s._p("results", "at", "test"))
    test_ids = property(lambda s: s._p("results", "at", "test", "test_ids.json"))
    test_reads = property(lambda s: s._p("results", "at", "test", "test_reads.jsonl"))
    predictions_dir = property(lambda s: s._p("results", "at", "test", "predictions"))
    rehearsal_dir = property(lambda s: s._p("results", "at", "rehearsal"))
    check_json = property(lambda s: s._p("results", "at", "rehearsal", "check.json"))
    rehearsal_reads = property(lambda s: s._p("results", "at", "rehearsal", "rehearsal_reads.jsonl"))
    fr_a6px = property(lambda s: s._p("results", "fr-a6px"))
    at_a6px = property(lambda s: s._p("results", "at", "a6px"))
    a6px_timing = property(lambda s: s._p("results", "at", "a6px-probe", "timing.json"))
    unseal_marker = property(lambda s: s._p("results", "test", "read_1", "UNSEALED"))
    fr_ref_rasters = property(lambda s: s._p("results", "test", "read_1", "ref_rasters"))
    demo_fr_test = property(lambda s: s._p("data", "processed", "demo", "test"))
    demo_at_test = property(lambda s: s._p("data", "processed", "demo", "at-test"))
    masks_fr = property(lambda s: s._p("data", "raw", "ai4boundaries", "masks", "FR"))
    masks_at = property(lambda s: s._p("data", "raw", "ai4boundaries", "masks", "AT"))

    def img(self, fid: str) -> Path:
        return self.data / "images" / fid[:2] / f"{fid}_S2_10m_256.nc"

    def msk(self, fid: str) -> Path:
        return self.data / "masks" / fid[:2] / f"{fid}_S2label_10m_256.tif"

    def adr0014(self) -> Path:
        hits = sorted(self.decisions.glob("0014-*.md"))
        if len(hits) != 1:
            raise AtRefusal(f"expected exactly one docs/decisions/0014-*.md, found {len(hits)}")
        return hits[0]


# ----------------------------------------------------------------------------- small helpers
def sha256_path(p: Path) -> str:
    return protocol.sha256_path(Path(p))


def sha256_text(s: str) -> str:
    return protocol.sha256_bytes(s.encode("utf-8"))


def worklog_lines(path: Path, prefix: str) -> list[str]:
    return protocol.worklog_lines(Path(path), prefix)


def read_jsonl(path: Path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]


def append_jsonl(path: Path, obj: dict) -> None:
    """Append one JSON line and fsync (the started line of a read depends on this)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())


def require_row(root: Path, row_id: str) -> None:
    """Refuse unless configs/label_touch.json already has the row (the AT counterpart of protocol.require_touch)."""
    try:
        ids = {r["id"] for r in protocol.touch_rows(Path(root))}
    except FileNotFoundError:
        raise AtRefusal(f"configs/label_touch.json is missing; cannot read labels without row {row_id}") from None
    if row_id not in ids:
        raise AtRefusal(f"label-touch row {row_id} is absent from configs/label_touch.json; "
                        "Fatimah appends it before the step that needs it")


def require_not_unsealed(root: Path) -> None:
    """Section 2.9: every atpk entry point refuses to start while the UNSEALED marker exists."""
    m = AtPaths(root).unseal_marker
    if os.path.exists(m):
        raise AtRefusal(f"{m} exists: the French reference rasters are unsealed; no atpk process may start")


def refuse_frozen_v3_on_at_val(freeze_path, chipsets_path, root: Path) -> None:
    """Section 2.1: no frozen_v3 configuration is ever combined with an AT validation chip set."""
    P = AtPaths(root)
    fz = Path(os.path.abspath(freeze_path))
    cs = Path(os.path.abspath(chipsets_path))
    at_dir = Path(os.path.abspath(P.cfg_at))
    if fz == Path(os.path.abspath(P.freeze_t)) and (cs == at_dir or at_dir in cs.parents):
        raise AtRefusal("configs/frozen_v3.json may not be used with an Austrian validation chip set (Section 2.1)")


# ----------------------------------------------------------------------------- the audit hook (Section 2.4)
class ReadState:
    """Mutable state of the Austrian test read as the hook sees it. The hook never reads files itself."""

    def __init__(self, state: str = "before", allow_read2: bool = False, started_here: bool = False):
        if state not in ("before", "started", "completed"):
            raise ValueError(state)
        self.state = state
        self.allow_read2 = allow_read2
        #: True only in the process whose read code called ``mark_started()``. A 'started' line in the log (a crashed
        #: read, say) never lets any other atpk process open a test mask (review FIX 7).
        self.started_here = started_here

    def mark_started(self) -> None:
        self.state = "started"
        self.started_here = True

    def mark_completed(self) -> None:
        self.state = "completed"


def read_state_from_log(text: str) -> str:
    """'before' (no active started line), 'started' or 'completed' for read 1, from the text of test_reads.jsonl.
    A void line returns the read to 'before' (no byte arrived; a re-run is read 1 again)."""
    state = "before"
    for ln in text.splitlines():
        if not ln.strip():
            continue
        try:
            row = json.loads(ln)
        except ValueError:
            continue
        if row.get("read", 1) != 1:
            continue
        st = row.get("status")
        if st == STATUS_STARTED:
            state = "started"
        elif st == STATUS_COMPLETED:
            state = "completed"
        elif st == STATUS_VOID:
            state = "before"
    return state


@dataclass
class HookContext:
    root: Path
    sealed_root: Path = SEALED_ROOT
    fr_val_lf_ids: frozenset = frozenset()   # configs/chipsets.json lf.ids (269)
    at_val_ids: frozenset = frozenset()      # AT val ids the process may read masks for
    at_test_ids: frozenset = frozenset()     # results/at/test/test_ids.json
    read: ReadState = field(default_factory=ReadState)


_FR_MASK_RE = re.compile(r"^(FR_\d+)_S2label_10m_256\.tif(\.part)?$")
_AT_MASK_RE = re.compile(r"^(AT_\d+)_S2label_10m_256\.tif(\.part)?$")


def _under(ap: str, d: str) -> bool:
    return ap == d or ap.startswith(d + os.sep)


def refusal_reason(path: str, ctx: HookContext) -> str | None:
    """Why ``path`` may not be opened, or None. Pure string work: no file access, no realpath (Section 2.4)."""
    ap = os.path.normpath(os.path.abspath(path))
    root = os.path.normpath(os.path.abspath(str(ctx.root)))
    P = AtPaths(root)
    if _under(ap, os.path.normpath(os.path.abspath(str(ctx.sealed_root)))):
        return "a sealed folder"
    for d, why in ((P.fr_ref_rasters, "the French read-1 reference rasters"),
                   (P.demo_fr_test, "the French test demo layers (label-derived)"),
                   (P.demo_at_test, "the Austrian test demo layers (label-derived)")):
        if _under(ap, os.path.normpath(str(d))):
            return why
    base = os.path.basename(ap)
    if _under(ap, os.path.normpath(str(P.masks_fr))) and ap != str(P.masks_fr):
        m = _FR_MASK_RE.match(base)
        if not m or m.group(1) not in ctx.fr_val_lf_ids:
            return "a French mask that is not one of the 269 validation LF chips (a re-downloaded test mask?)"
        return None
    if _under(ap, os.path.normpath(str(P.masks_at))) and ap != str(P.masks_at):
        m = _AT_MASK_RE.match(base)
        if not m:
            return "an unrecognised file under masks/AT"
        fid = m.group(1)
        if fid in ctx.at_val_ids and fid not in ctx.at_test_ids:
            return None
        if fid in ctx.at_test_ids:
            st = ctx.read.state
            if st == "before":
                return "an Austrian test mask before the started line of the read"
            if st == "completed" and not ctx.read.allow_read2:
                return "an Austrian test mask after the read completed (only at_read.py --read 2 may)"
            if st == "started" and not ctx.read.started_here:
                return "an Austrian test mask in a process that did not itself start the read (a started line in the log is not enough)"
            return None
        return "an Austrian mask whose id is not a known validation id (fails closed: it may be a test mask)"
    return None


def load_context(root: Path, *, at_val_ids=(), read2: bool = False, sealed_root: Path | None = None) -> HookContext:
    """Read the state once. Missing files mean empty sets, which only makes the hook stricter."""
    P = AtPaths(root)
    lf: frozenset = frozenset()
    if P.chipsets_fr.exists():
        lf = frozenset(json.loads(P.chipsets_fr.read_text())["lf"]["ids"])
    test_ids: frozenset = frozenset()
    if P.test_ids.exists():
        test_ids = frozenset(json.loads(P.test_ids.read_text())["ids"])
    state = read_state_from_log(P.test_reads.read_text()) if P.test_reads.exists() else "before"
    return HookContext(root=Path(root), sealed_root=Path(sealed_root) if sealed_root else SEALED_ROOT,
                       fr_val_lf_ids=lf, at_val_ids=frozenset(at_val_ids) - test_ids, at_test_ids=test_ids,
                       read=ReadState(state, read2))


def install_audit_hook(ctx: HookContext) -> None:
    """Install the Python-level ``open`` guard. Irreversible. Covers Python opens in this process and its forked
    workers only, not subprocess children or C-level opens (F11). Never call it inside a test process."""
    guard = threading.local()

    def hook(event, args):
        if event != "open" or not args or getattr(guard, "busy", False):
            return
        a = args[0]
        if isinstance(a, int):
            return
        guard.busy = True
        try:
            try:
                p = os.fsdecode(a)
            except TypeError:
                return
            why = refusal_reason(p, ctx)
        finally:
            guard.busy = False
        if why:
            raise ForbiddenAtRead(f"atpk may not open {why}: {p}")

    sys.addaudithook(hook)


def install_standard_hook(root: Path, at_val_ids=()) -> HookContext:
    """Load the state of ``root`` and install the hook (Section 2.4: every entry point does this after its guards)."""
    ctx = load_context(root, at_val_ids=at_val_ids)
    install_audit_hook(ctx)
    return ctx


def one_adr_path(root: Path) -> Path:
    return AtPaths(root).adr0014()
