"""AI4Boundaries URL-list manifest: parsing, validation and guarded chip selection.

The only manifest used is the official URL list (columns file_id, split, mask URL, image URL).
The per-split train/val/test CSVs carry label-derived counts and are never read.
The test split cannot be selected without an explicit, logged, justified request.
"""

from __future__ import annotations

import csv
import datetime as _dt
import hashlib
import os
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

OFFICIAL_MANIFEST_URL = (
    "https://jeodpp.jrc.ec.europa.eu/ftp/public/JRC-OpenData/DRLL/AI4BOUNDARIES/"
    "sentinel2/ai4boundaries_ftp_urls_sentinel2_split.csv"
)
MANIFEST_FILENAME = "ai4boundaries_ftp_urls_sentinel2_split.csv"
EXPECTED_COLUMNS = ("file_id", "split", "sentinel2_masks_file_url", "sentinel2_images_file_url")
VALID_SPLITS = ("train", "val", "test")  # "NA" exists in the file but is not selectable
COUNTRIES = ("AT", "ES", "FR", "LU", "NL", "SE", "SI")

# Permanently excluded from every selection, whatever the split. Their test-split data was read
# during the 2026-12-01 research sweep (research note 10: FR_52612 mask parsed, FR_10130 mask bytes
# pulled, FR_39382 imagery opened; SI_1696 mask parsed, research note 01: 574 fields, ID range 2..592).
# Never remove an entry from this set.
EXCLUDED_FILE_IDS = frozenset({"FR_52612", "FR_10130", "FR_39382", "SI_1696"})

# Counts measured on the URL list on 2026-12-01. A mismatch means the upstream file changed.
EXPECTED_TOTAL_ROWS = 7831
EXPECTED_SPLIT_COUNTS = {"train": 5319, "val": 1140, "test": 1139, "NA": 233}
EXPECTED_FR_SPLIT_COUNTS = {"train": 1497, "val": 281, "test": 299, "NA": 1}

MIN_TEST_REASON_CHARS = 20

_FILE_ID_RE = re.compile(r"[A-Z]{2}_[0-9]{1,6}")
_URL_BASE = r"https://jeodpp\.jrc\.ec\.europa\.eu/ftp/jrc-opendata/DRLL/AI4BOUNDARIES/sentinel2"


@dataclass(frozen=True)
class ChipRecord:
    """One row of the URL list."""

    file_id: str  # e.g. "FR_50570"
    country: str  # file_id[:2]
    split: str  # "train" | "val" | "test" | "NA"
    image_url: str
    mask_url: str


class ManifestError(ValueError):
    """The manifest file is malformed or differs from the measured copy."""


class TestSplitAccessError(PermissionError):
    """A test-split selection was requested without the required flag, reason and log."""

    __test__ = False  # not a pytest test class, despite the name


def _sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _check_urls(file_id: str, image_url: str, mask_url: str) -> None:
    cc = file_id[:2]
    image_re = rf"{_URL_BASE}/images/{cc}/{file_id}_S2_10m_256\.nc"
    mask_re = rf"{_URL_BASE}/masks/{cc}/{file_id}_S2label_10m_256\.tif"
    if re.fullmatch(image_re, image_url) is None:
        raise ManifestError(f"{file_id}: image URL does not match the expected pattern: {image_url!r}")
    if re.fullmatch(mask_re, mask_url) is None:
        raise ManifestError(f"{file_id}: mask URL does not match the expected pattern: {mask_url!r}")


def load_manifest(path: Path, *, strict_counts: bool = True) -> list[ChipRecord]:
    """Parse and validate the URL list. Raises ManifestError on any deviation.

    Uses the stdlib csv module (pandas would turn the literal split "NA" into NaN).
    ``strict_counts=False`` is a test hook only.
    """
    records: list[ChipRecord] = []
    seen: set[str] = set()
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if tuple(reader.fieldnames or ()) != EXPECTED_COLUMNS:
            raise ManifestError(f"unexpected header {reader.fieldnames!r}; expected {EXPECTED_COLUMNS!r}")
        for line_no, row in enumerate(reader, start=2):
            if None in row or any(v is None for v in row.values()):
                raise ManifestError(f"line {line_no}: wrong number of fields")
            file_id = row["file_id"]
            if _FILE_ID_RE.fullmatch(file_id) is None:
                raise ManifestError(f"line {line_no}: bad file_id {file_id!r}")
            if file_id[:2] not in COUNTRIES:
                raise ManifestError(f"line {line_no}: unknown country in file_id {file_id!r}")
            if file_id in seen:
                raise ManifestError(f"line {line_no}: duplicate file_id {file_id!r}")
            seen.add(file_id)
            image_url = row["sentinel2_images_file_url"]
            mask_url = row["sentinel2_masks_file_url"]
            _check_urls(file_id, image_url, mask_url)
            split = row["split"]
            if split not in VALID_SPLITS + ("NA",):
                raise ManifestError(f"line {line_no}: bad split {split!r}")
            records.append(ChipRecord(file_id, file_id[:2], split, image_url, mask_url))

    if strict_counts:
        _check_counts(records)
    return records


def _check_counts(records: Sequence[ChipRecord]) -> None:
    if len(records) != EXPECTED_TOTAL_ROWS:
        raise ManifestError(f"{len(records)} rows; expected {EXPECTED_TOTAL_ROWS}. Upstream file changed: stop.")
    overall = Counter(r.split for r in records)
    if dict(overall) != EXPECTED_SPLIT_COUNTS:
        raise ManifestError(f"split counts {dict(overall)} differ from {EXPECTED_SPLIT_COUNTS}. Stop.")
    france = Counter(r.split for r in records if r.country == "FR")
    if dict(france) != EXPECTED_FR_SPLIT_COUNTS:
        raise ManifestError(f"France split counts {dict(france)} differ from {EXPECTED_FR_SPLIT_COUNTS}. Stop.")


def fetch_manifest(dest_dir: Path, *, session=None, timeout=(10, 60)) -> Path:
    """Download the official URL list into dest_dir, validate it, and return its path.

    A valid file already in place is returned without any request.
    """
    dest_dir = Path(dest_dir)
    final = dest_dir / MANIFEST_FILENAME
    if final.exists():
        try:
            load_manifest(final)
            return final
        except ManifestError:
            pass  # invalid copy: fall through and fetch a fresh one into .part
    dest_dir.mkdir(parents=True, exist_ok=True)
    part = dest_dir / (MANIFEST_FILENAME + ".part")
    if session is None:
        import requests

        session = requests.Session()
    resp = session.get(OFFICIAL_MANIFEST_URL, stream=True, timeout=timeout)
    try:
        resp.raise_for_status()
        with open(part, "wb") as fh:
            for chunk in resp.iter_content(1 << 20):
                fh.write(chunk)
    finally:
        resp.close()
    try:
        load_manifest(part)
    except ManifestError:
        part.unlink(missing_ok=True)
        raise
    os.replace(part, final)
    print(f"manifest {final} sha256={_sha256_of(final)} bytes={final.stat().st_size}")
    return final


def _one_line(text: str) -> str:
    return text.replace("\t", " ").replace("\r", " ").replace("\n", " ")


def select(
    records: Sequence[ChipRecord],
    *,
    country: str,
    split: str,
    allow_test: bool = False,
    reason: str | None = None,
    access_log: Path | None = None,
    limit: int | None = None,
) -> list[ChipRecord]:
    """Select chips of one country and one split, in CSV order.

    ``country`` and ``split`` have no default. The permanently excluded IDs are dropped before
    ``limit`` is applied. The test split needs allow_test=True, a reason of at least 20 characters
    and an access log; one line is appended and synced before anything is returned.
    """
    if country not in COUNTRIES:
        raise ValueError(f"country must be one of {COUNTRIES}, got {country!r}")
    if split not in VALID_SPLITS:
        raise ValueError(f"split must be one of {VALID_SPLITS}, got {split!r}")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
        raise ValueError(f"limit must be an int >= 1 or None, got {limit!r}")

    if split == "test":
        if allow_test is not True:
            raise TestSplitAccessError("test split refused: allow_test=True was not given")
        if not isinstance(reason, str) or len(reason.strip()) < MIN_TEST_REASON_CHARS:
            raise TestSplitAccessError(
                f"test split refused: reason must be a string of at least {MIN_TEST_REASON_CHARS} characters"
            )
        if access_log is None:
            raise TestSplitAccessError("test split refused: no access_log given")

    chosen = [
        r for r in records if r.country == country and r.split == split and r.file_id not in EXCLUDED_FILE_IDS
    ]
    if limit is not None:
        chosen = chosen[:limit]

    if split == "test":
        fields = [
            _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
            country,
            split,
            str(len(chosen)),
            str(limit),
            _one_line(" ".join(sys.argv)),
            _one_line(reason.strip()),
        ]
        with open(access_log, "a", encoding="utf-8") as fh:
            fh.write("\t".join(fields) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
    return chosen
