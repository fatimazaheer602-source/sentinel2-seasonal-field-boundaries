"""Austrian test preconditions AP1-AP7, the amendment lock and the entry guard (Sections 2.5, 2.6, 7.3).

Every check returns a list of problems (empty = holds), so a caller can show all unmet conditions at once.
``require_*`` and ``entry_guard`` raise ``AtRefusal``. Nothing here opens, lists or sizes a test file.

Public names
------------
    entry_guard(root, ...)              UNSEALED marker, verify_frozen(frozen_v3), PREREG lock, AP7: first thing every entry point does
    unmet_test_preconditions(root, ...) AP1-AP7 for the download wrapper, at_predict.py and at_read.py
    require_test_preconditions(root, ...)
    check_ap1 ... check_ap7             one function per precondition
    ap7_problems(log_text, n_reads_started)   pure AP7 on the text of docs/test-split-access.log
    check_prereg(root)                  PREREG line, design and ADR hashes, and the lock in mask_preflight_at.json
    parse_prereg, parse_go_read         parsers of the worklog lines
    check_a6px_order(root, row_id)      R42 needs the probe line, R43 needs results/fr-a6px/selection.json
    a6px_drop_allowed(root)             False once any A6-px selection or score file exists
    code_files_problems(fz_l, fz_t)     AP2: every .py entry of the AT freeze equals frozen_v3's
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from atpk import common as C
from atpk import at_pins

#: The three French read-1 lines of docs/test-split-access.log (2026-12-02); no other French test line may exist.
FR_READ1_UTC = ("2026-12-02T11:23:35", "2026-12-02T11:25:48", "2026-12-02T11:42:52")

_HEX = r"[0-9a-f]{64}"
_PREREG_RE = re.compile(rf"^PREREG AT-PK design sha256=({_HEX}) adr0014 sha256=({_HEX})(\s|$)")
_GO_READ_RE = re.compile(
    rf"transfer configs/frozen_v3\.json sha256=(?P<t>{_HEX}); local configs/at/frozen\.json sha256=(?P<l>{_HEX}); "
    rf"A6-px (?:configs/at/a6px_frozen\.json sha256=(?P<x>{_HEX})|none); "
    rf"pins configs/at/atpk_pins\.json sha256=(?P<pins>{_HEX}); pre-registration sha256=(?P<prereg>{_HEX})")
_DOWNLOAD_RE = re.compile(r"(^|/)at_download\.py(\s|$)")
_READ_RE = re.compile(r"(^|/)at_read\.py(\s|$)")


# ----------------------------------------------------------------------------- the PREREG lock (Section 2.6)
def parse_prereg(root: Path) -> tuple[str, str] | None:
    """(design sha256, ADR 0014 sha256) of the single ``PREREG AT-PK design`` worklog line, or None if absent.
    Raises AtRefusal if the line is malformed or not unique."""
    lines = C.worklog_lines(C.AtPaths(root).worklog, C.PREREG_PREFIX)
    if not lines:
        return None
    if len(lines) != 1:
        raise C.AtRefusal(f"the worklog has {len(lines)} lines starting {C.PREREG_PREFIX!r}, expected exactly 1")
    m = _PREREG_RE.match(lines[0])
    if not m:
        raise C.AtRefusal("the PREREG AT-PK design line is malformed")
    return m.group(1), m.group(2)


def check_prereg(root: Path) -> list[str]:
    """The design file and ADR 0014 must hash to the PREREG line. Once ``mask_preflight_at.json`` exists, it must
    hold the same two hashes (no amendment is possible after the first Austrian validation mask download)."""
    P = C.AtPaths(root)
    try:
        pre = parse_prereg(root)
    except C.AtRefusal as exc:
        return [str(exc)]
    if pre is None:
        return [f"the worklog has no line beginning {C.PREREG_PREFIX!r}"]
    try:
        now = (C.sha256_path(P.design), C.sha256_path(P.adr0014()))
    except (OSError, C.AtRefusal) as exc:
        return [f"cannot hash the design or ADR 0014: {exc}"]
    bad = []
    if now[0] != pre[0]:
        bad.append("the design file differs from the PREREG line")
    if now[1] != pre[1]:
        bad.append("ADR 0014 differs from the PREREG line")
    if P.amend_lock.exists():
        try:
            lock = json.loads(P.amend_lock.read_text())
        except ValueError:
            return bad + ["amendment_lock.json is unreadable"]
        if lock.get(C.PREFLIGHT_DESIGN_KEY) != now[0] or lock.get(C.PREFLIGHT_ADR_KEY) != now[1]:
            bad.append("the design or ADR 0014 changed after the amendment lock (written before the first Austrian "
                       "validation mask byte)")
        if lock.get(C.PREFLIGHT_DESIGN_KEY) != pre[0] or lock.get(C.PREFLIGHT_ADR_KEY) != pre[1]:
            bad.append("amendment_lock.json does not hold the PREREG hashes")
        files, lines = amendments_now(root)
        if files != lock.get("amend_files") or lines != lock.get("amend_lines"):
            bad.append("an amendment file or 'PREREG AT-PK amend-' line is newer than the amendment lock "
                       "(no amendment after the first Austrian validation mask download)")
    elif masks_fetched_evidence(root):
        bad.append("amendment_lock.json is missing although Austrian validation masks were fetched "
                   f"({masks_fetched_evidence(root)[0]}): the lock cannot be recreated afterwards")
    if P.preflight_at.exists():
        try:
            doc = json.loads(P.preflight_at.read_text())
        except ValueError:
            return bad + ["mask_preflight_at.json is unreadable"]
        if doc.get(C.PREFLIGHT_DESIGN_KEY) != now[0] or doc.get(C.PREFLIGHT_ADR_KEY) != now[1]:
            bad.append("the design or ADR 0014 changed after the first Austrian validation mask download "
                       "(hashes in mask_preflight_at.json differ)")
        if doc.get(C.PREFLIGHT_DESIGN_KEY) != pre[0] or doc.get(C.PREFLIGHT_ADR_KEY) != pre[1]:
            bad.append("mask_preflight_at.json does not hold the PREREG hashes")
    return bad


def masks_fetched_evidence(root: Path) -> list[str]:
    """Signs that Austrian validation masks were fetched, found without listing any masks directory (by name only):
    mask_preflight_at.json, an at_download masks/both report, or a validation mask or .part file of a stage-1 id."""
    P = C.AtPaths(root)
    out: list[str] = []
    if P.preflight_at.exists():
        out.append("mask_preflight_at.json exists")
    for kind in ("masks", "both"):
        if P.results_at.exists() and any(P.results_at.glob(f"download_report_val_{kind}_*.json")):
            out.append(f"a download_report_val_{kind} file exists")
    try:
        ids = json.loads(P.stage1.read_text()).get("ids", [])
    except (OSError, ValueError):
        ids = []
    for i in ids:
        m = P.msk(i)
        if os.path.exists(m) or os.path.exists(str(m) + ".part"):
            out.append(f"the validation mask or .part of {i} exists")
            break
    return out


_AMEND_LINE_RE = re.compile(rf"^PREREG AT-PK amend-(\d+) sha256=({_HEX})(\s|$)")


def amendment_problems(root: Path) -> list[str]:
    """Every amendment file's sha256 equals its ``PREREG AT-PK amend-<n> sha256=`` line, and each has the other."""
    P = C.AtPaths(root)
    files, lines = amendments_now(root)
    named = {}
    bad = []
    for ln in lines:
        m = _AMEND_LINE_RE.match(ln)
        if not m:
            bad.append(f"malformed amendment line: {ln[:60]!r}")
        else:
            named[f"extension-AT-PK-design-amend-{m.group(1)}.md"] = m.group(2)
    for name, sha in files.items():
        if name not in named:
            bad.append(f"{name} has no 'PREREG AT-PK amend-' line")
        elif named[name] != sha:
            bad.append(f"{name} differs from its PREREG amend line")
    for name in named:
        if name not in files:
            bad.append(f"the PREREG amend line for {name} has no file")
    return bad


def amendments_now(root: Path) -> tuple[dict, list]:
    """({amendment file name: sha256}, ['PREREG AT-PK amend-...' worklog lines]) as they are now."""
    P = C.AtPaths(root)
    files = {f.name: C.sha256_path(f) for f in sorted(P.design.parent.glob("extension-AT-PK-design-amend-*.md"))}
    return files, list(C.worklog_lines(P.worklog, C.PREREG_AMEND_PREFIX))


def write_amendment_lock(root: Path) -> dict:
    """Review FIX 1: before the first Austrian validation mask byte arrives, record the design, ADR 0014 and amendment
    state in ``results/at/val/amendment_lock.json`` (``check_prereg`` then refuses anything newer). Idempotent: a second
    call checks the file against the current state and writes nothing."""
    P = C.AtPaths(root)
    bad = check_prereg(root)
    if bad:
        raise C.AtRefusal("; ".join(bad))
    bad = amendment_problems(root)
    if bad:
        raise C.AtRefusal("; ".join(bad))
    files, lines = amendments_now(root)
    doc = {C.PREFLIGHT_DESIGN_KEY: C.sha256_path(P.design), C.PREFLIGHT_ADR_KEY: C.sha256_path(P.adr0014()),
           "amend_files": files, "amend_lines": lines}
    if P.amend_lock.exists():
        return json.loads(P.amend_lock.read_text())            # check_prereg above already compared it with the state
    P.out_val.mkdir(parents=True, exist_ok=True)
    with open(P.amend_lock, "x", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
    return doc


# ----------------------------------------------------------------------------- AP1
def parse_go_read(line: str) -> dict | None:
    """Hashes named in a ``GO AT-test-read`` line: t, l, x (None when 'none'), pins, prereg."""
    m = _GO_READ_RE.search(line)
    if not m:
        return None
    d = m.groupdict()
    return {"t": d["t"], "l": d["l"], "x": d["x"], "pins": d["pins"], "prereg": d["prereg"]}


def go_read_line(root: Path) -> str | None:
    lines = C.worklog_lines(C.AtPaths(root).worklog, C.GO_READ_PREFIX)
    return lines[-1] if lines else None


def check_ap1(root: Path) -> list[str]:
    """The GO line exists, and its pre-registration hash equals the PREREG value and the design file now."""
    line = go_read_line(root)
    if line is None:
        return [f"AP1: the worklog has no line beginning {C.GO_READ_PREFIX!r}"]
    go = parse_go_read(line)
    if go is None:
        return ["AP1: the GO AT-test-read line does not name the freeze, pins and pre-registration hashes in the fixed format"]
    P = C.AtPaths(root)
    bad = []
    try:
        pre = parse_prereg(root)
        if pre is None or go["prereg"] != pre[0] or go["prereg"] != C.sha256_path(P.design):
            bad.append("AP1: the GO line's pre-registration hash is not the PREREG value and the design file's sha256")
    except (C.AtRefusal, OSError) as exc:
        bad.append(f"AP1: {exc}")
    return bad


# ----------------------------------------------------------------------------- AP2
def code_files_problems(fz_l: dict, fz_t: dict) -> list[str]:
    """Every ``.py`` entry in the AT freeze's ``code_files`` equals frozen_v3's (same pipeline code made both)."""
    a, t = fz_l.get("code_files") or {}, fz_t.get("code_files") or {}
    keys = sorted(k for k in set(a) | set(t) if k.endswith(".py"))
    return [f"AP2: code file {k} differs between the AT freeze and frozen_v3" for k in keys if a.get(k) != t.get(k)]


def _default_verify():
    from fieldseg import frozen_run
    return frozen_run.verify_frozen


def check_ap2(root: Path, verify=None) -> list[str]:
    root = Path(root)
    P = C.AtPaths(root)
    verify = verify or _default_verify()
    errs = (C.protocol.ProtocolError, OSError, KeyError, ValueError, AssertionError)
    bad: list[str] = []
    try:
        verify(root, P.freeze_t)
    except errs as exc:
        bad.append(f"AP2: verify_frozen(frozen_v3) failed: {exc}")
    try:
        verify(root, P.freeze_l, P.out_val, cfg=P.cfg_at, worklog=P.gates)
    except errs as exc:
        bad.append(f"AP2: verify_frozen(configs/at/frozen.json) failed: {exc}")
    bad += [f"AP2: {m}" for m in at_pins.verify_pins(root)]
    try:
        bad += code_files_problems(json.loads(P.freeze_l.read_text()), json.loads(P.freeze_t.read_text()))
    except (OSError, ValueError) as exc:
        bad.append(f"AP2: cannot compare the freezes' code_files: {exc}")
    return bad


# ----------------------------------------------------------------------------- AP3
GUARD_FILES = ("common.py", "at_protocol.py", "at_download.py", "at_predict.py", "at_read.py", "at_tables.py")


def guard_file_paths(root: Path, a6px_built: bool) -> list[Path]:
    names = list(GUARD_FILES) + (["a6px.py"] if a6px_built else [])
    return [C.AtPaths(root).atpk / n for n in names]


def check_ap3(root: Path, a6px_built: bool) -> list[str]:
    """A worklog review line holds the sha256 of all six guard and read files (seven with a6px.py)."""
    P = C.AtPaths(root)
    shas = []
    for f in guard_file_paths(root, a6px_built):
        if not f.exists():
            return [f"AP3: {f.name} is missing"]
        shas.append(C.sha256_path(f))
    ready = re.compile(re.escape(C.REVIEW_PREFIX) + r"\d{4}-\d{2}-\d{2}\): READY;")
    ok = [ln for ln in C.worklog_lines(P.worklog, C.REVIEW_PREFIX) if ready.match(ln) and all(s in ln for s in shas)]
    if not ok:
        return [f"AP3: no worklog line beginning {C.REVIEW_PREFIX!r} holds a READY verdict and the sha256 of every guard and read file"]
    return []


# ----------------------------------------------------------------------------- AP4
def check_ap4(root: Path) -> list[str]:
    """results/at/rehearsal/check.json: exact, both freeze hashes, identity checks passed, both Section 6 outputs."""
    P = C.AtPaths(root)
    try:
        c = json.loads(P.check_json.read_text())
    except (OSError, ValueError):
        return ["AP4: results/at/rehearsal/check.json is missing or unreadable"]
    bad = []
    if c.get(C.CHECK_EXACT) is not True:
        bad.append("AP4: check.json does not hold exact: true")
    try:
        if c.get(C.CHECK_FROZEN_L) != C.sha256_path(P.freeze_l):
            bad.append("AP4: check.json's AT freeze sha256 is not the freeze on disk")
        if c.get(C.CHECK_FROZEN_T) != C.sha256_path(P.freeze_t):
            bad.append("AP4: check.json's frozen_v3 sha256 is not the freeze on disk")
    except OSError as exc:
        bad.append(f"AP4: {exc}")
    ident = c.get(C.CHECK_IDENTITY)
    if not isinstance(ident, dict) or not ident or not all(v is True for v in ident.values()):
        bad.append("AP4: the identity checks are missing or not all true")
    outs = c.get(C.CHECK_OUTPUTS)
    if not isinstance(outs, list) or len(outs) != 2:
        bad.append("AP4: check.json must list the two Section 6 rehearsal outputs")
    else:
        for o in outs:
            try:
                if C.sha256_path(P.root / o["path"]) != o["sha256"]:
                    bad.append(f"AP4: rehearsal output {o['path']} differs from check.json")
            except (OSError, KeyError, TypeError):
                bad.append("AP4: a rehearsal output listed in check.json is missing")
    return bad


# ----------------------------------------------------------------------------- AP5
def check_ap5(root: Path) -> list[str]:
    try:
        C.require_row(root, C.ROW_READ)
    except C.AtRefusal as exc:
        return [f"AP5: {exc}"]
    return []


# ----------------------------------------------------------------------------- AP6 and the A6-px order (Section 7.3)
def _files_under(d: Path) -> list[Path]:
    d = Path(d)
    return [p for p in sorted(d.rglob("*")) if p.is_file()] if d.exists() else []


def a6px_score_files(root: Path) -> list[Path]:
    """Any file under results/fr-a6px/ or results/at/a6px/ counts as a selection or score file. The probe timing is
    elsewhere (results/at/a6px-probe/) and is not one."""
    P = C.AtPaths(root)
    return _files_under(P.fr_a6px) + _files_under(P.at_a6px)


def a6px_drop_allowed(root: Path) -> bool:
    return not a6px_score_files(root)


def a6px_rows_present(root: Path) -> list[str]:
    """Which of R42 / R43 (A6-px selections) are in the append-only label-touch file. Rows cannot be deleted, files can."""
    try:
        ids = {r["id"] for r in C.protocol.touch_rows(Path(root))}
    except (OSError, ValueError):
        return []
    return [r for r in (C.ROW_A6PX_FR, C.ROW_A6PX_AT) if r in ids]


def check_ap6(root: Path, a6px_approved: bool = True) -> list[str]:
    P = C.AtPaths(root)
    drop = C.worklog_lines(P.worklog, C.A6PX_DROP_PREFIX)
    go = parse_go_read(go_read_line(root) or "") or {}
    bad = []
    if not a6px_approved and not drop:
        # Decision 7 is approved; the only way to m = 6 is the probe-guard drop line. 'Rejected' may not be asserted
        # once A6-px has been selected (review B1).
        if a6px_score_files(root) or a6px_rows_present(root):
            bad.append("AP6: A6-px cannot be treated as rejected: an A6-px selection or score file, or row R42/R43, exists")
    if drop:
        rows = a6px_rows_present(root)
        if rows:
            bad.append(f"AP6: the A6-px drop line is refused: row {'/'.join(rows)} exists in the label-touch file")
        if not a6px_drop_allowed(root):
            bad.append("AP6: the A6-px drop line is refused: an A6-px selection or score file exists")
        if P.freeze_x.exists():
            bad.append("AP6: a drop line and configs/at/a6px_frozen.json both exist")
        if go.get("x"):
            bad.append("AP6: the GO line names an A6-px freeze although A6-px was dropped")
    elif a6px_approved:
        if not P.freeze_x.exists():
            bad.append("AP6: A6-px is approved: configs/at/a6px_frozen.json must exist, or the worklog must hold "
                       "an 'A6-px dropped (probe guard)' line")
        elif go.get("x") != C.sha256_path(P.freeze_x):
            bad.append("AP6: the GO line does not name configs/at/a6px_frozen.json's sha256")
    return bad


def check_a6px_order(root: Path, row_id: str) -> list[str]:
    """R42 and R43 need the 'A6-px probe' worklog line (and no drop line); R43 also needs results/fr-a6px/selection.json."""
    P = C.AtPaths(root)
    if row_id not in (C.ROW_A6PX_FR, C.ROW_A6PX_AT):
        raise ValueError(row_id)
    bad = []
    if not C.worklog_lines(P.worklog, C.A6PX_PROBE_PREFIX):
        bad.append(f"{row_id} needs the worklog line beginning {C.A6PX_PROBE_PREFIX!r}")
    if C.worklog_lines(P.worklog, C.A6PX_DROP_PREFIX):
        bad.append(f"{row_id}: A6-px was dropped by the probe guard; it is not built")
    if row_id == C.ROW_A6PX_AT and not (P.fr_a6px / "selection.json").exists():
        bad.append("R43 needs results/fr-a6px/selection.json (the French selection comes first)")
    return bad


# ----------------------------------------------------------------------------- AP7 (pure)
def ap7_problems(log_text: str, n_reads_started: int = 0) -> list[str]:
    """AP7 on the text of docs/test-split-access.log (fields: utc, country, split, n, limit, argv, reason).

    French test lines: exactly the three read-1 lines. Austrian test lines: the first is the select line of
    at_download.py, there is no second one, and at most one line per started read names at_read.py; none names
    anything else; every reason begins 'atpk:'. Any other line is a refusal."""
    bad: list[str] = []
    fr_seen: list[str] = []
    n_dl = n_rd = 0
    at_seen = False
    for i, ln in enumerate(l for l in log_text.splitlines() if l.strip()):
        f = ln.split("\t")
        if len(f) != 7:
            bad.append(f"AP7: line {i + 1} has {len(f)} fields, expected 7")
            continue
        utc, country, split, _n, _limit, argv, reason = f
        if split != "test":
            bad.append(f"AP7: line {i + 1} is not a test-split line")
        elif country == "FR":
            if utc[:19] in FR_READ1_UTC and utc[:19] not in fr_seen:
                fr_seen.append(utc[:19])
            else:
                bad.append(f"AP7: an unexpected French test line at {utc}")
        elif country == "AT":
            kind = "dl" if _DOWNLOAD_RE.search(argv) else "rd" if _READ_RE.search(argv) else None
            if not at_seen and kind != "dl":
                bad.append("AP7: an Austrian test line comes before the first at_download.py select line")
            at_seen = True
            if kind is None:
                bad.append(f"AP7: an Austrian test line at {utc} names neither at_download.py nor at_read.py")
            elif kind == "dl":
                n_dl += 1
                if n_dl > 1:
                    bad.append("AP7: a second at_download.py Austrian test line")
            else:
                n_rd += 1
                if n_rd > n_reads_started:
                    bad.append("AP7: more at_read.py Austrian test lines than started reads")
            if not reason.startswith("atpk:"):
                bad.append(f"AP7: the Austrian test line at {utc} has a reason that does not begin 'atpk:'")
        else:
            bad.append(f"AP7: a test-split line for country {country} at {utc}")
    if sorted(fr_seen) != sorted(FR_READ1_UTC):
        bad.append("AP7: the three French read-1 lines are not all present")
    return bad


def at_download_lines(log_text: str) -> int:
    """Number of Austrian test lines in the access log that name at_download.py (the select line of the test images)."""
    n = 0
    for ln in log_text.splitlines():
        f = ln.split("\t")
        if len(f) == 7 and f[1] == "AT" and f[2] == "test" and _DOWNLOAD_RE.search(f[5]):
            n += 1
    return n


def at_download_select_n(log_text: str) -> int | None:
    """The ``n`` field (records selected) of the Austrian at_download.py test select line, or None if there is none."""
    for ln in log_text.splitlines():
        f = ln.split("\t")
        if len(f) == 7 and f[1] == "AT" and f[2] == "test" and _DOWNLOAD_RE.search(f[5]):
            try:
                return int(f[3])
            except ValueError:
                return None
    return None


def check_ap7(root: Path) -> list[str]:
    P = C.AtPaths(root)
    try:
        text = P.access_log.read_text(encoding="utf-8")
    except OSError:
        return ["AP7: docs/test-split-access.log is missing or unreadable"]
    started = sum(1 for r in C.read_jsonl(P.test_reads) if r.get("status") == C.STATUS_STARTED)
    return ap7_problems(text, started)


# ----------------------------------------------------------------------------- GO-line hashes against files (used by at_predict / at_read)
def check_go_hashes(root: Path) -> list[str]:
    """The GO line's freeze and pins hashes equal the files on disk; frozen_v3 equals the design's constant."""
    P = C.AtPaths(root)
    line = go_read_line(root)
    go = parse_go_read(line or "")
    if go is None:
        return ["the GO AT-test-read line is missing or malformed"]
    bad = []
    try:
        if go["t"] != C.FROZEN_V3_SHA256 or go["t"] != C.sha256_path(P.freeze_t):
            bad.append("GO line: the transfer freeze hash is not frozen_v3's")
        if go["l"] != C.sha256_path(P.freeze_l):
            bad.append("GO line: the local freeze hash differs from configs/at/frozen.json")
        if go["pins"] != C.sha256_path(P.pins):
            bad.append("GO line: the pins hash differs from configs/at/atpk_pins.json")
        if go["x"] is None:
            if P.freeze_x.exists() and not C.worklog_lines(P.worklog, C.A6PX_DROP_PREFIX):
                bad.append("GO line: A6-px 'none' although configs/at/a6px_frozen.json exists")
        elif go["x"] != C.sha256_path(P.freeze_x):
            bad.append("GO line: the A6-px freeze hash differs from configs/at/a6px_frozen.json")
    except OSError as exc:
        bad.append(f"GO line: {exc}")
    return bad


# ----------------------------------------------------------------------------- combined
def unmet_test_preconditions(root: Path, *, a6px_approved: bool = True, verify=None) -> list[str]:
    """AP1-AP7 (and the GO-line hash agreement). Reads the worklog, the freezes, the pins and the access log; it
    never lists, sizes or opens a test-split file."""
    a6px_built = C.AtPaths(root).freeze_x.exists()
    out: list[str] = []
    out += check_ap1(root)
    out += check_ap2(root, verify)
    out += check_ap3(root, a6px_built)
    out += check_ap4(root)
    out += check_ap5(root)
    out += check_ap6(root, a6px_approved)
    out += check_ap7(root)
    if not out:
        out += check_go_hashes(root)
    return out


def require_test_preconditions(root: Path, **kw) -> None:
    unmet = unmet_test_preconditions(root, **kw)
    if unmet:
        raise C.AtRefusal("Austrian test preconditions unmet: " + " | ".join(unmet))


def entry_guard(root: Path, *, verify=None, prereg: bool = True, ap7: bool = True) -> None:
    """The first thing every atpk entry point does after parsing its arguments (Sections 2.4, 2.5, 2.9):
    refuse while the UNSEALED marker exists, verify frozen_v3, hold the PREREG/amendment lock, and check AP7."""
    C.require_not_unsealed(root)
    P = C.AtPaths(root)
    verify = verify or _default_verify()
    try:
        verify(Path(root), P.freeze_t)
    except (C.protocol.ProtocolError, OSError, KeyError, ValueError, AssertionError) as exc:
        raise C.AtRefusal(f"verify_frozen(frozen_v3) failed: {exc}") from exc
    if prereg:
        bad = check_prereg(root)
        if bad:
            raise C.AtRefusal("; ".join(bad))
    if ap7:
        bad = check_ap7(root)
        if bad:
            raise C.AtRefusal("; ".join(bad))
