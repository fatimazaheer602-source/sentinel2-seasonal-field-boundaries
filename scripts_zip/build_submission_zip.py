"""Build the single course-submission ZIP from an explicit allowlist (design Section 11, F15).

    .venv/bin/python -I -B scripts_zip/build_submission_zip.py                      # dry run (default)
    .venv/bin/python -I -B scripts_zip/build_submission_zip.py --build --out PATH.zip

The script LISTS paths (os.walk / stat) everywhere. It opens file CONTENTS only for allowlisted members, and only
in --build (to hash and store them) plus the four small id-list JSON files in configs/ and results/at/test/, which
it needs to decide which chips are validation chips. Nothing outside the allowlist is ever opened.

Order: allowlist selection (with explicit, named exclusions) -> independent hard-deny check over the final list ->
refuse the build if any denied path is present. Dry run reports violations instead of aborting.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AI = "data/raw/ai4boundaries"
STORED_EXT = {".nc", ".tif", ".png", ".npz", ".jpg", ".jpeg", ".pdf", ".woff", ".woff2", ".zip", ".gz"}

DENY_COMPONENTS = {"_superseded", "sealed", "object_tables", "tuples", ".venv", "__pycache__"}
DENY_SUBSTR = ["ref_rasters", "per_parcel.npz", "f6-test-", "floors_check.log"]
DENY_PREFIX = ["data/processed/demo/test/", "data/processed/demo/at-test/", "results/dryrun",
               "results/at/val/", "results/review-", "results/test/read_1/figures/", "tmp/drv_"]
DENY_BASENAME = {"db.sqlite3"}


def denied(rel: str) -> str | None:
    parts = rel.split("/")
    for p in parts:
        if p in DENY_COMPONENTS:
            return f"component {p}"
    for s in DENY_SUBSTR:
        if s in rel:
            return f"substring {s}"
    for p in DENY_PREFIX:
        if rel.startswith(p):
            return f"prefix {p}"
    if parts[-1] in DENY_BASENAME:
        return f"basename {parts[-1]}"
    if rel.endswith(".part"):
        return "*.part"
    return None


def walk(rel_dir: str, prune=()):
    """All files under rel_dir (relative to ROOT), with named directory pruning. Lists only."""
    base = ROOT / rel_dir
    if not base.is_dir():
        return
    for dp, dns, fns in os.walk(base):
        dns[:] = sorted(d for d in dns if d not in prune)
        for f in sorted(fns):
            yield (Path(dp) / f).relative_to(ROOT).as_posix()


def only(rel: str):
    return [rel] if (ROOT / rel).is_file() else []


def chip_id(name: str):
    m = re.match(r"([A-Z]{2}_\d+)_", name)
    return m.group(1) if m else None


def load_val_ids():
    fr = json.load(open(ROOT / "configs/chipsets.json"))
    at = json.load(open(ROOT / "configs/at/chipsets.json"))
    test = json.load(open(ROOT / "results/at/test/test_ids.json"))
    val = {}
    for k, d in (("FR", fr), ("AT", at)):
        val[k] = set(d["lf"]["ids"]) | set(d["chip_rule_exclusions"])
    return val, set(test["ids"])


def select():
    """Returns (groups: {group: [rel,...]}, missing: [str], problems: [str])."""
    g: dict[str, list[str]] = {}
    missing: list[str] = []
    problems: list[str] = []

    def add(group, paths):
        g.setdefault(group, []).extend(paths)

    def need(group, rel, many=False):
        p = [rel] if (ROOT / rel).is_file() else []
        if not p:
            missing.append(rel)
        add(group, p)

    # ---- code
    code_prune = {"__pycache__", ".pytest_cache"}
    for d in ("src", "scripts", "atpk", "webapp", "configs", "tests", "scripts_zip", "worked_maths", "post_read", "mosaic"):
        files = [f for f in walk(d, code_prune) if Path(f).name != "db.sqlite3"
                 and not f.endswith(".pyc") and Path(f).name != "zip_manifest_preview.txt"]
        if not files:
            missing.append(d + "/")
        add("code", files)
    root_files = sorted(f.name for f in ROOT.iterdir() if f.is_file()
                        and (fnmatch.fnmatch(f.name, "requirements*.txt") or f.name.startswith("README")))
    add("code", root_files)
    if not any(f.startswith("requirements") for f in root_files):
        missing.append("requirements*.txt")

    # ---- docs
    for d in ("decisions", "design", "worked-maths", "research", "poster", "explainer", "evidence", "tutorial"):
        files = list(walk("docs/" + d))
        if not files:
            missing.append(f"docs/{d}/")
        add("docs", files)
    for f in ("course-requirements.md", "problem-statement.md", "worklog.md", "at-gates.md", "test-split-access.log"):
        need("docs", "docs/" + f)

    # ---- data
    val, test_ids = load_val_ids()
    all_val = val["FR"] | val["AT"]
    for c in ("FR", "AT", "SI"):
        for f in walk(f"{AI}/images/{c}"):
            cid = chip_id(Path(f).name)
            if c == "SI" or cid in val[c]:
                add("data-images", [f])
    for f in walk(f"{AI}/masks"):
        cid = chip_id(Path(f).name)
        c = cid.split("_")[0] if cid else "?"
        if cid in test_ids or (c in val and cid not in val[c]):
            problems.append(f"mask id is not a validation id: {f}")
            continue
        add("data-masks", [f])
    need("data-other", f"{AI}/ai4boundaries_ftp_urls_sentinel2_split.csv")
    for d in ("data/raw/geoboundaries", "data/raw/naturalearth"):
        files = list(walk(d))
        if not files:
            missing.append(d + "/")
        add("data-other", files)
    need("data-other", "data/raw/README.md")
    need("data-other", "data/interim/README.md")
    need("data-other", "data/processed/README.md")
    for d in ("data/interim/punjab", "data/processed/demo/val", "data/processed/demo/synthetic", "data/processed/demo/pk",
              "data/interim/mosaic", "data/processed/demo/mosaic-pk", "data/processed/demo/mosaic-fr",
              "data/processed/demo/mosaic-at"):
        files = list(walk(d, {"_superseded"}))
        if not files:
            missing.append(d + "/ (not present)")
        add("data-demo" if "processed" in d else "data-other", files)

    # ---- results
    wanted = lambda n: n in ("tables.json", "tables.md", "summary.json", "MANIFEST.sha256") or \
        (n.startswith("READINGS") and n.endswith(".md"))
    for d in ("results/test/read_1", "results/at/test/read_2"):
        files = [f for f in walk(d, {"object_tables", "tuples", "figures"}) if wanted(Path(f).name)]
        if not files:
            missing.append(d + "/ (summary files)")
        add("results", files)
    add("results", [f for f in walk("results/figures") if "f6-test-" not in f])
    need("results", "results/at/test/test_ids.json")
    p = "results/test/predictions/chips.json"
    if (ROOT / p).is_file():
        add("results", [p])
    else:
        missing.append(p + " (optional)")
    pk = list(walk("results/pk"))
    if not pk:
        missing.append("results/pk/")
    add("results", pk)
    if not any(Path(f).name == "tiles.json" for f in pk):
        missing.append("results/pk/**/tiles.json (not present yet)")
    mos = list(walk("results/mosaic", {"_superseded"}))
    if not mos:
        missing.append("results/mosaic/")
    add("results", mos)
    need("results", "results/fr-a6px/selection.json")
    a6 = sorted(f for f in walk("results/at/a6px") if f.count("/") == 3 and f.endswith(".json"))
    add("results", a6)

    for k in g:
        g[k] = sorted(set(g[k]))
    return g, missing, problems


README = """# Submission: label-free agricultural field boundary delineation

Single-file submission for CSE-845 Applied Machine Learning. A satellite image alone cannot resolve a field border;
two adjacent fields with different phenology can. The pipeline delineates boundaries from a temporal spectral stack
with no labelled training data.

## What is inside
- `src/`, `scripts/`, `atpk/` (Austria and Punjab extension), `webapp/` (Django + Leaflet demo), `configs/`, `tests/`,
  `requirements*.txt`, `scripts_zip/` (the script that built this archive).
- `docs/`: decisions (ADRs), designs, worked maths with real values, course requirements, worklog, poster, explainer.
- `data/raw/ai4boundaries/`: Sentinel-2 images and masks of the VALIDATION chips (France, Austria, Slovenia), the
  manifest CSV, boundary files; `data/interim/punjab/` Punjab composites; `data/processed/demo/` demo exports
  (validation, synthetic, Punjab).
- `results/`: tables, readings, figures, selections and logs of the single test reads (numbers only), and Punjab outputs
  (unscored: no ground truth exists there).
- `SHA256SUMS.txt`: SHA-256 of every member.

## How to run and present the demo
See `docs/tutorial/demo-tutorial.md` (how to run and present the demo; facts in `docs/tutorial/facts.md`).

## Large-area demo blocks
4x4 adjacent 2.56 km tiles in Punjab (Sahiwal), France (Beauce) and Austria (Marchfeld), predicted per tile with the
French-frozen settings; unscored, no reference parcels. Code in `mosaic/`, outputs in `results/mosaic/{PK,FR,AT}/`,
composites in `data/interim/mosaic/` (`_test_extents_{FR,AT}.json` hold test-chip footprints only, from image
georeferencing, and back the no-overlap claim), demo exports in `data/processed/demo/mosaic-{pk,fr,at}/`. Rebuild with
`mosaic/build_block.py`, `mosaic/predict_block.py`, `mosaic/export_block.py`; see `docs/worklog.md`.

## Install and run
    python -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
Run the demo as described in `webapp/README.md` (migrate, `load_demo`, `runserver`). Load the large-area blocks with
`.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-pk/demo_manifest.json` (and the same for
`mosaic-fr` and `mosaic-at`). Anything that reads downloaded data
runs as `.venv/bin/python -I -B <script>`. The project path may contain spaces: quote it.

## Deliberately excluded, and why
- Sealed test labels (French and Austrian test masks and reference rasters): the test split was read once and its
  labels are not redistributed here.
- Test-split demo exports (`data/processed/demo/test/`, the Austrian test export): their reference outlines derive from
  test labels.
- Per-object tables, tuples, per-parcel arrays and `f6-test-*` figures (they draw test reference outlines).
- `webapp/db.sqlite3` (rebuild with `load_demo`), `.venv/`, caches.

## Re-downloading the test images
The id lists are `configs/chipsets.json`, `configs/at/chipsets.json` and `results/at/test/test_ids.json`.
France: `.venv/bin/python -I src/fieldseg/download.py --root <root> --country FR --split val|test [--limit N]`.
Austria: `.venv/bin/python -I -B atpk/at_download.py --split val|test --kind images [--root R] [--workers N]`
(test images need the protocol preconditions recorded in the worklog; test masks are never downloaded by these scripts
except by the single read script).
"""


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.1f} {u}"
        n /= 1024


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", default=True)
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    groups, missing, problems = select()
    members = [(f, g) for g, fs in groups.items() for f in fs]
    seen = set()
    members = [m for m in members if not (m[0] in seen or seen.add(m[0]))]
    sizes = {f: (ROOT / f).stat().st_size for f, _ in members}
    violations = [f"{f}  [{r}]" for f, _ in members if (r := denied(f))]
    violations += problems
    lines = []
    tot_n = tot_b = 0
    for g in sorted(groups):
        fs = [f for f, gg in members if gg == g]
        b = sum(sizes[f] for f in fs)
        tot_n += len(fs)
        tot_b += b
        lines.append(f"{g:14s} {len(fs):7d} files {human(b):>10s}")
    lines.append(f"{'TOTAL':14s} {tot_n:7d} files {human(tot_b):>10s}  (+ README_SUBMISSION.md, SHA256SUMS.txt)")
    lines.append(f"missing allowlisted paths: {len(missing)}")
    lines += ["  " + m for m in missing]
    lines.append(f"deny-check violations: {len(violations)}")
    lines += ["  " + v for v in violations]
    print("\n".join(lines))
    prev = ROOT / "scripts_zip/zip_manifest_preview.txt"
    prev.write_text("\n".join(lines) + "\n\nMEMBERS\n" + "\n".join(f"{g}\t{sizes[f]}\t{f}" for f, g in members) + "\n")
    if not a.build:
        return 0
    if violations:
        print("REFUSING BUILD: deny-check violations", file=sys.stderr)
        return 2
    if not a.out:
        print("--build needs --out", file=sys.stderr)
        return 2
    out = Path(a.out).resolve()
    if out.exists():
        print(f"refusing to overwrite {out}", file=sys.stderr)
        return 2
    sums = []
    with zipfile.ZipFile(out, "w") as z:
        for f, _ in members:
            h = hashlib.sha256()
            with open(ROOT / f, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            sums.append(f"{h.hexdigest()}  {f}")
            comp = zipfile.ZIP_STORED if Path(f).suffix.lower() in STORED_EXT else zipfile.ZIP_DEFLATED
            z.write(ROOT / f, f, compress_type=comp)
        z.writestr("README_SUBMISSION.md", README, compress_type=zipfile.ZIP_DEFLATED)
        sums.append(f"{hashlib.sha256(README.encode()).hexdigest()}  README_SUBMISSION.md")
        z.writestr("SHA256SUMS.txt", "\n".join(sorted(sums, key=lambda s: s.split('  ', 1)[1])) + "\n",
                   compress_type=zipfile.ZIP_DEFLATED)
    print("built", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
