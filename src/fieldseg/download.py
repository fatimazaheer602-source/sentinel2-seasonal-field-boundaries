"""Resumable, verified, disk-guarded downloader for AI4Boundaries chips.

Run as a script with the isolated interpreter:
    python3 -I src/fieldseg/download.py --root <root> --country FR --split val [--limit N]

Download verification is label-blind: masks are checked for shape and dtype only, never for content.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as _dt
import hashlib
import json
import os
import random
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

# Allow `python3 -I src/fieldseg/download.py`: -I ignores the script directory and PYTHONPATH.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import h5py  # noqa: E402
import requests  # noqa: E402
import tifffile  # noqa: E402

from fieldseg import manifest as _manifest  # noqa: E402
from fieldseg.manifest import ChipRecord, ManifestError, TestSplitAccessError  # noqa: E402

EXPECTED_IMAGE_BYTES = 7_883_905  # the size of 7,590 of 7,598 chips (research note 10)
# Explicit allow-list of the other sizes seen (research note 10: 8 odd chips, metadata-only difference, identical
# structure). FR_35945 (val) is 7,885,315 B; the seven others are 7,883,210 B. Any other size fails.
KNOWN_ODD_IMAGE_BYTES = frozenset({7_885_315, 7_883_210})
MIN_FREE_BYTES_DEFAULT = 20 * 10**9  # 20 GB (decimal)
MASK_BYTES_ESTIMATE = 250_000
MAX_WORKERS = 4
CHUNK_BYTES = 1 << 20
USER_AGENT = "fieldseg-downloader/0.1"
RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
IMAGE_VARS = ("B2", "B3", "B4", "B8", "NDVI")
REFLECTANCE_VARS = ("B2", "B3", "B4", "B8")
TIME_OFFSETS = (0, 31, 61, 92, 122, 153)


class VerifyError(Exception):
    """A downloaded file is not the file we expect."""


class _FileFailure(Exception):
    """Internal: a file could not be fetched (carries status and attempts)."""

    def __init__(self, error: str, http_status: int | None, attempts: int):
        super().__init__(error)
        self.error = error
        self.http_status = http_status
        self.attempts = attempts


class _Retryable(Exception):
    def __init__(self, error: str, http_status: int | None = None):
        super().__init__(error)
        self.error = error
        self.http_status = http_status


@dataclass
class DownloadReport:
    """Outcome of one download run. Counts are per file (two files per chip)."""

    started_utc: str = ""
    finished_utc: str = ""
    country: str | None = None
    split: str | None = None
    limit: int | None = None
    workers: int = 0
    n_selected: int = 0  # chips
    n_already_present: int = 0  # files
    n_downloaded: int = 0  # files
    n_failed: int = 0  # files
    n_skipped_aborted: int = 0  # files never attempted because the run aborted
    bytes_downloaded: int = 0
    free_bytes_start: int = 0
    free_bytes_end: int = 0
    aborted: bool = False
    abort_reason: str | None = None
    manifest_sha256: str | None = None
    failures: list[dict[str, Any]] = field(default_factory=list)
    image_qc: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_json(self, path: Path) -> None:
        """Write the report as JSON. Never overwrites an existing file."""
        with open(path, "x", encoding="utf-8") as fh:
            json.dump(dataclasses.asdict(self), fh, indent=2, sort_keys=True)
            fh.write("\n")


def _utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


# ----------------------------------------------------------------------------- verification


def verify_image(path: Path) -> dict:
    """Check a .nc chip structurally and return imagery-only QC. Raises VerifyError."""
    path = Path(path)
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise VerifyError(f"cannot stat {path}: {exc}") from exc
    if size != EXPECTED_IMAGE_BYTES and size not in KNOWN_ODD_IMAGE_BYTES:
        raise VerifyError(
            f"{path.name}: {size} bytes, expected {EXPECTED_IMAGE_BYTES} (or a known odd size {sorted(KNOWN_ODD_IMAGE_BYTES)})"
        )
    nan_count: dict[str, int] = {}
    zero_count: dict[str, int] = {}
    try:
        with h5py.File(path, "r") as f:
            for name in IMAGE_VARS:
                if name not in f:
                    raise VerifyError(f"{path.name}: variable {name} missing")
                ds = f[name]
                if ds.shape != (6, 256, 256) or ds.dtype != "float32":
                    raise VerifyError(f"{path.name}: {name} is {ds.shape} {ds.dtype}, expected (6, 256, 256) float32")
            if "time" not in f or [int(t) for t in f["time"][:]] != list(TIME_OFFSETS):
                raise VerifyError(f"{path.name}: time axis is not {TIME_OFFSETS}")
            for name in IMAGE_VARS:
                data = f[name][:]
                nan_count[name] = int((data != data).sum())
                if name in REFLECTANCE_VARS:
                    zero_count[name] = int((data == 0.0).sum())
    except VerifyError:
        raise
    except (OSError, KeyError, ValueError) as exc:
        raise VerifyError(f"{path.name}: cannot read as HDF5: {exc}") from exc
    return {"nan_count": nan_count, "zero_count": zero_count}


def verify_mask(path: Path) -> None:
    """Check a mask GeoTIFF for shape (256, 256, 4) and float32 only. Reads no label statistics."""
    try:
        arr = tifffile.imread(str(path))
    except Exception as exc:  # tifffile raises several types on truncated files
        raise VerifyError(f"{Path(path).name}: cannot read as TIFF: {exc}") from exc
    if arr.shape != (256, 256, 4) or arr.dtype != "float32":
        raise VerifyError(f"{Path(path).name}: {arr.shape} {arr.dtype}, expected (256, 256, 4) float32")


# ----------------------------------------------------------------------------- fetching


def _stream_to_part(session, url: str, part: Path, timeout=(10, 60)) -> int:
    """Stream url into part (resuming if possible). Returns bytes written; raises _Retryable or _FileFailure."""
    restarted = False
    while True:
        existing = part.stat().st_size if part.exists() else 0
        headers = {"Range": f"bytes={existing}-"} if existing > 0 else {}
        resp = session.get(url, headers=headers, stream=True, timeout=timeout)
        try:
            status = resp.status_code
            if status == 416 and existing > 0 and not restarted:
                part.unlink(missing_ok=True)  # stale or oversized partial: restart once
                restarted = True
                continue
            if status in RETRY_STATUS:
                raise _Retryable(f"HTTP {status}", status)
            if status not in (200, 206):
                raise _FileFailure(f"HTTP {status}", status, 0)
            mode = "ab" if (status == 206 and existing > 0) else "wb"
            written = 0
            with open(part, mode) as fh:
                for chunk in resp.iter_content(CHUNK_BYTES):
                    fh.write(chunk)
                    written += len(chunk)
            return written
        finally:
            resp.close()


class _Run:
    """Shared state for one download_chips call."""

    def __init__(self, min_free_bytes: int, max_attempts: int, session_factory, sleep, dest_root: Path, kind: str = "both"):
        self.kind = kind
        self.min_free_bytes = min_free_bytes
        self.max_attempts = max_attempts
        self.session_factory = session_factory
        self.sleep = sleep
        self.dest_root = dest_root
        self.abort = threading.Event()
        self.lock = threading.Lock()
        self.local = threading.local()
        self.report = DownloadReport()

    def session(self):
        if not hasattr(self.local, "session"):
            s = self.session_factory()
            try:
                s.headers["User-Agent"] = USER_AGENT
            except (AttributeError, TypeError):
                pass
            self.local.session = s
        return self.local.session

    def fetch_file(self, file_id: str, kind: str, url: str, final: Path) -> None:
        verifier: Callable[[Path], Any] = verify_image if kind == "image" else verify_mask
        rep = self.report

        if final.exists():
            try:
                qc = verifier(final)
                with self.lock:
                    rep.n_already_present += 1
                    if kind == "image":
                        rep.image_qc[file_id] = qc
                return
            except VerifyError:
                pass  # fall through: re-download over it

        if self.abort.is_set():
            with self.lock:
                rep.n_skipped_aborted += 1
            return
        if shutil.disk_usage(self.dest_root).free < self.min_free_bytes:
            with self.lock:
                if not self.abort.is_set():
                    rep.abort_reason = f"free disk space fell below {self.min_free_bytes} bytes"
                self.abort.set()
                rep.n_skipped_aborted += 1
            return

        final.parent.mkdir(parents=True, exist_ok=True)
        part = final.with_name(final.name + ".part")
        last_error, last_status = "no attempt made", None
        for attempt in range(1, self.max_attempts + 1):
            try:
                written = _stream_to_part(self.session(), url, part)
                try:
                    qc = verifier(part)
                except VerifyError as exc:
                    part.unlink(missing_ok=True)
                    raise _Retryable(f"verification failed: {exc}") from exc
                os.replace(part, final)
                with self.lock:
                    rep.n_downloaded += 1
                    rep.bytes_downloaded += written
                    if kind == "image":
                        rep.image_qc[file_id] = qc
                return
            except _FileFailure as exc:
                self._record_failure(file_id, kind, url, exc.http_status, exc.error, attempt)
                return
            except _Retryable as exc:
                last_error, last_status = exc.error, exc.http_status
            except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError) as exc:
                last_error, last_status = f"{type(exc).__name__}: {exc}", None
            if attempt < self.max_attempts:
                self.sleep(min(60, 2**attempt) * random.uniform(0.8, 1.2))
        self._record_failure(file_id, kind, url, last_status, last_error, self.max_attempts)

    def _record_failure(self, file_id, kind, url, status, error, attempts) -> None:
        with self.lock:
            self.report.n_failed += 1
            self.report.failures.append(
                {
                    "file_id": file_id,
                    "kind": kind,
                    "url": url,
                    "http_status": status,
                    "error": error,
                    "attempts": attempts,
                }
            )

    def fetch_record(self, rec: ChipRecord) -> None:
        cc = rec.country
        if self.kind in ("both", "images"):
            self.fetch_file(rec.file_id, "image", rec.image_url, self.dest_root / "images" / cc / f"{rec.file_id}_S2_10m_256.nc")
        if self.kind in ("both", "masks"):
            self.fetch_file(rec.file_id, "mask", rec.mask_url, self.dest_root / "masks" / cc / f"{rec.file_id}_S2label_10m_256.tif")


def download_chips(
    records: Sequence[ChipRecord],
    dest_root: Path,
    *,
    workers: int = 2,
    min_free_bytes: int = MIN_FREE_BYTES_DEFAULT,
    max_attempts: int = 5,
    session_factory=requests.Session,
    sleep=time.sleep,
    kind: str = "both",
) -> DownloadReport:
    """Download and verify the image and mask of every record.

    dest_root is the directory that holds ``images/<CC>/`` and ``masks/<CC>/``
    (``<root>/data/raw/ai4boundaries``). File names come from the validated file_id, not the URL.
    """
    if kind not in ("both", "images", "masks"):
        raise ValueError(f"kind must be images, masks or both, got {kind!r}")
    if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= MAX_WORKERS:
        raise ValueError(f"workers must be an int in 1..{MAX_WORKERS}, got {workers!r}")
    dest_root = Path(dest_root)
    dest_root.mkdir(parents=True, exist_ok=True)
    run = _Run(min_free_bytes, max_attempts, session_factory, sleep, dest_root, kind)
    rep = run.report
    rep.started_utc = _utc_now()
    rep.workers = workers
    rep.n_selected = len(records)
    rep.free_bytes_start = shutil.disk_usage(dest_root).free

    missing_images = sum(
        1 for r in records if kind in ("both", "images")
        and not (dest_root / "images" / r.country / f"{r.file_id}_S2_10m_256.nc").exists()
    )
    missing_masks = sum(
        1 for r in records if kind in ("both", "masks")
        and not (dest_root / "masks" / r.country / f"{r.file_id}_S2label_10m_256.tif").exists()
    )
    projected = rep.free_bytes_start - missing_images * EXPECTED_IMAGE_BYTES - missing_masks * MASK_BYTES_ESTIMATE
    if projected < min_free_bytes:
        rep.aborted = True
        rep.abort_reason = (
            f"projected free space {projected} bytes after download is below the guard of {min_free_bytes}"
        )
        rep.n_skipped_aborted = (2 if kind == "both" else 1) * len(records)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(run.fetch_record, records))
        if run.abort.is_set():
            rep.aborted = True
    rep.free_bytes_end = shutil.disk_usage(dest_root).free
    rep.finished_utc = _utc_now()
    return rep


# ----------------------------------------------------------------------------- CLI


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Download and verify AI4Boundaries chips.")
    p.add_argument("--root", required=True, type=Path, help="project root")
    p.add_argument("--country", required=True, choices=_manifest.COUNTRIES)
    p.add_argument("--split", required=True, help="train | val | test (test needs --allow-test and --reason)")
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--kind", choices=("images", "masks", "both"), default="both",
                   help="which files to fetch; the test split calls protocol.test_preconditions first")
    p.add_argument("--fetch-manifest", action="store_true")
    p.add_argument("--allow-test", action="store_true")
    p.add_argument("--reason", default=None)
    return p


def main(argv: list[str] | None = None) -> int:
    """CLI. Exit codes: 0 all verified, 1 some failed, 2 usage error or refused, 3 disk guard abort."""
    try:
        args = _build_parser().parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    root: Path = args.root
    raw_dir = root / "data" / "raw" / "ai4boundaries"
    if args.split == "test":
        # Section 12.1: the test split is closed until P1-P5 hold. Nothing is listed, sized or opened before this.
        from fieldseg import protocol as _protocol

        unmet = _protocol.test_preconditions(root, "test")
        if unmet:
            print("refused: test-split preconditions unmet: " + " | ".join(unmet), file=sys.stderr)
            return 2
    try:
        if args.fetch_manifest:
            manifest_path = _manifest.fetch_manifest(raw_dir)
        else:
            manifest_path = raw_dir / _manifest.MANIFEST_FILENAME
            if not manifest_path.exists():
                print(f"manifest not found at {manifest_path}; use --fetch-manifest", file=sys.stderr)
                return 2
        records = _manifest.load_manifest(manifest_path)
        chosen = _manifest.select(
            records,
            country=args.country,
            split=args.split,
            allow_test=args.allow_test,
            reason=args.reason,
            access_log=root / "docs" / "test-split-access.log",
            limit=args.limit,
        )
        report = download_chips(chosen, raw_dir, workers=args.workers, kind=args.kind)
    except (TestSplitAccessError, ManifestError, ValueError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2

    report.country, report.split, report.limit = args.country, args.split, args.limit
    hasher = hashlib.sha256()
    hasher.update(manifest_path.read_bytes())
    report.manifest_sha256 = hasher.hexdigest()
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = root / "results" / "phase0"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"download_report_{args.country}_{args.split}_{stamp}.json"
    report.to_json(out)
    print(
        f"selected={report.n_selected} present={report.n_already_present} downloaded={report.n_downloaded} "
        f"failed={report.n_failed} skipped={report.n_skipped_aborted} aborted={report.aborted} report={out}"
    )
    if report.aborted:
        return 3
    return 1 if report.n_failed else 0


if __name__ == "__main__":
    sys.exit(main())
