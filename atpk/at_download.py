"""Austrian downloads (Sections 2.3 step 1, 3.2, 8.2): ``manifest.select`` plus ``download.download_chips``.

    .venv/bin/python -I -B atpk/at_download.py --split val  --kind images|masks|both [--root R] [--workers N]
    .venv/bin/python -I -B atpk/at_download.py --split test --kind images [--resume-images]

- Validation masks need the label-touch row R38. Test images need AP1-AP7. Test masks are refused outright: only
  ``at_read.py`` downloads them, after its started line.
- Every call passes ``min_free_bytes = 15_000_000_000`` (Decision 4), printed.
- The test selection happens once, after every precondition holds; it writes ``results/at/test/test_ids.json``. A second
  call is refused (``--resume-images`` re-downloads the same ids without a second ``select``).
- The manifest is read from the local CSV; it is never fetched here.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import datetime as _dt  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fieldseg import download, manifest as M, select as S  # noqa: E402
from atpk import at_protocol as AP  # noqa: E402
from atpk import common as C  # noqa: E402

TEST_SELECT_REASON = "atpk: AT test images for the single Austrian read (design 2.3 step 1)"


def load_records(root: Path):
    """The local URL list. Never fetched here."""
    p = C.AtPaths(root).manifest_csv
    if not p.exists():
        raise C.AtRefusal(f"{p} is missing; this script never fetches the manifest")
    return M.load_manifest(p)


def val_records(root: Path, records=None):
    recs = records if records is not None else load_records(root)
    return M.select(recs, country="AT", split="val")


def write_report(root: Path, report, split: str, kind: str) -> Path:
    P = C.AtPaths(root)
    report.country, report.split = "AT", split
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = P.results_at / f"download_report_{split}_{kind}_{stamp}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    report.to_json(out)
    return out


def download_val(root: Path, kind: str, *, records=None, ids=None, workers: int = 2) -> tuple:
    """Download AT validation chips (all, or only ``ids``). Masks need row R38. Returns (report, report path)."""
    if kind not in ("images", "masks", "both"):
        raise ValueError(kind)
    root = Path(root)
    if kind in ("masks", "both"):
        C.require_row(root, C.ROW_PREFLIGHT)
        AP.write_amendment_lock(root)   # review FIX 1: the design/ADR/amendment state is recorded before the first mask byte
    chosen = val_records(root, records)
    if ids is not None:
        want = set(ids)
        chosen = [r for r in chosen if r.file_id in want]
        if len(chosen) != len(want):
            raise C.AtRefusal("some requested ids are not Austrian validation chips")
    print(f"free-space floor {C.MIN_FREE_BYTES} bytes (Decision 4); {len(chosen)} chips, kind {kind}")
    rep = download.download_chips(chosen, C.AtPaths(root).data, workers=workers, min_free_bytes=C.MIN_FREE_BYTES, kind=kind)
    return rep, write_report(root, rep, "val", kind)


def download_test_images(root: Path, *, records=None, resume: bool = False, workers: int = 2) -> tuple:
    """The only Austrian test download outside at_read.py, images only, behind AP1-AP7."""
    root = Path(root)
    P = C.AtPaths(root)
    AP.require_test_preconditions(root)  # before select: select writes the append-only access log
    if resume != P.test_ids.exists():
        raise C.AtRefusal("results/at/test/test_ids.json already exists: use --resume-images to continue"
                          if P.test_ids.exists() else "--resume-images needs results/at/test/test_ids.json")
    if not resume:
        # select appends to the append-only access log before test_ids.json exists. If an earlier call died between the
        # two, a second select would write a second at_download.py line and AP7 would refuse every later stage.
        try:
            prior = AP.at_download_lines(P.access_log.read_text(encoding="utf-8"))
        except OSError:
            prior = 0
        if prior:
            raise C.AtRefusal("the access log already holds an Austrian at_download.py test line but results/at/test/"
                              "test_ids.json does not exist: a second select would break AP7. Report this to Fatimah.")
    recs = records if records is not None else load_records(root)
    if resume:
        ids = json.loads(P.test_ids.read_text())["ids"]
        chosen = [r for r in recs if r.file_id in set(ids) and r.country == "AT" and r.split == "test"]
        if sorted(r.file_id for r in chosen) != sorted(ids):
            raise C.AtRefusal("test_ids.json does not match the manifest")
    else:
        chosen = M.select(recs, country="AT", split="test", allow_test=True, reason=TEST_SELECT_REASON,
                          access_log=P.access_log)
        ids = sorted(r.file_id for r in chosen)
        P.test_dir.mkdir(parents=True, exist_ok=True)
        with open(P.test_ids, "x", encoding="utf-8") as fh:
            json.dump({"country": "AT", "split": "test", "n": len(ids), "ids": ids, "ids_sha256": S.ids_sha256(ids)},
                      fh, indent=1)
    print(f"free-space floor {C.MIN_FREE_BYTES} bytes (Decision 4); {len(chosen)} test chips, images only")
    rep = download.download_chips(chosen, P.data, workers=workers, min_free_bytes=C.MIN_FREE_BYTES, kind="images")
    return rep, write_report(root, rep, "test", "images")


def download_test_masks(root: Path, chosen, *, workers: int = 2) -> tuple:
    """The Austrian test MASK download. Called only by at_read.py, after its started line (design 2.3 step 3); the
    command line of this script refuses test masks outright. ``chosen`` are the selected records of the predicted ids."""
    root = Path(root)
    print(f"free-space floor {C.MIN_FREE_BYTES} bytes (Decision 4); {len(chosen)} test masks")
    rep = download.download_chips(chosen, C.AtPaths(root).data, workers=workers, min_free_bytes=C.MIN_FREE_BYTES,
                                  kind="masks")
    return rep, write_report(root, rep, "test", "masks")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--split", required=True, choices=("val", "test"))
    ap.add_argument("--kind", required=True, choices=("images", "masks", "both"))
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--resume-images", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        if a.split == "test" and a.kind != "images":
            raise C.AtRefusal("Austrian test masks are fetched only inside at_read.py, after its started line")
        AP.entry_guard(root)
        records = load_records(root)
        ctx = C.load_context(root, at_val_ids=[r.file_id for r in val_records(root, records)])
        C.install_audit_hook(ctx)
        if a.split == "val":
            rep, out = download_val(root, a.kind, records=records, workers=a.workers)
        else:
            rep, out = download_test_images(root, records=records, resume=a.resume_images, workers=a.workers)
    except (C.protocol.ProtocolError, M.ManifestError, M.TestSplitAccessError, ValueError) as exc:
        return C.refuse_exit(exc)
    print(f"selected={rep.n_selected} present={rep.n_already_present} downloaded={rep.n_downloaded} "
          f"failed={rep.n_failed} skipped={rep.n_skipped_aborted} aborted={rep.aborted} report={out}")
    if rep.aborted:
        return 3
    return 1 if rep.n_failed else 0


if __name__ == "__main__":
    sys.exit(main())
