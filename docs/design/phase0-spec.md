# Phase 0 specification: data layer and adjacent-parcel separability gate

**Status:** Proposed. Written 2026-12-01 by the spec author for the project-led build. Waiting on Fatimah's approval.
**Scope:** Part A covers the data-layer contract (`manifest.py`, `download.py`, `io.py`, tests). Part B is
the go/no-go separability check.
**Pre-registration:** Part B's definitions and thresholds are fixed by this file *before* anyone computes
any trajectory statistic on any chip. While writing this spec, no trajectory distance was computed
on any chip, train or val. The only real-data reads were structural, on two **train** masks
(FR_50570, AT_1433, both `train` in the URL list). Without git, the evidence that the thresholds came
first works like this:
1. When Fatimah approves this spec, the project lead records its sha256 and a UTC timestamp in
   `docs/worklog.md`.
2. `run_separability.py` takes a required `--spec-sha256 HEX` argument and refuses to run unless it
   equals the sha256 of `docs/design/phase0-spec.md` at run time.
3. The output JSON records the sha256 again.

Any edit to Part B after approval is a new protocol version. It gets a new worklog line saying why,
and every run's outputs are kept.

Conventions used throughout:
- `<root>` is the project root. It contains a space, so quote it in every shell command.
- The interpreter is `python3`. Every command that touches `data/raw/` runs
  with `-I`, so every script and test file starts with
  `sys.path.insert(0, str(Path(__file__).resolve().parents[N] / "src"))`, where N reaches `<root>`.
- No new dependencies. Use stdlib, numpy, scipy, h5py, tifffile, requests and matplotlib. Never use
  xarray, pandas or rasterio on the scored path.
- **Test-split rule:** no code path opens a test image or test mask unless it was selected through
  `manifest.select(..., allow_test=True, reason=...)`, and nothing in Phase 0 does that. The per-split
  `train.csv`, `val.csv` and `test.csv` are never read: they carry label-derived pixel counts.

---

## PART A: data-layer contract

### A1. `src/fieldseg/manifest.py`

**Source.** The official URL list is
`https://jeodpp.jrc.ec.europa.eu/ftp/public/JRC-OpenData/DRLL/AI4BOUNDARIES/sentinel2/ai4boundaries_ftp_urls_sentinel2_split.csv`
(research note 01, fact "Official split"). It is stored as
`<root>/data/raw/ai4boundaries/ai4boundaries_ftp_urls_sentinel2_split.csv`. Use https: plain http
returns 500 (research note 01). The rows themselves point at the legacy `.../ftp/jrc-opendata/...` path,
which serves over https (HTTP 200). Use those URLs verbatim; never rewrite them.

**Public API**

```python
OFFICIAL_MANIFEST_URL: str            # the URL above
MANIFEST_FILENAME = "ai4boundaries_ftp_urls_sentinel2_split.csv"
EXPECTED_COLUMNS = ("file_id", "split", "sentinel2_masks_file_url", "sentinel2_images_file_url")
VALID_SPLITS = ("train", "val", "test")          # "NA" exists in the file but is not selectable
COUNTRIES = ("AT", "ES", "FR", "LU", "NL", "SE", "SI")

# Permanently excluded from every selection, whatever the split. Their test-split data was read
# during the 2026-12-01 research sweep (research note 10: FR_52612 mask parsed, FR_10130 mask bytes
# pulled, FR_39382 imagery opened). Never remove an entry from this set.
EXCLUDED_FILE_IDS = frozenset({"FR_52612", "FR_10130", "FR_39382"})

@dataclass(frozen=True)
class ChipRecord:
    file_id: str      # e.g. "FR_50570"
    country: str      # file_id[:2]
    split: str        # "train" | "val" | "test" | "NA"
    image_url: str
    mask_url: str

class ManifestError(ValueError): ...
class TestSplitAccessError(PermissionError): ...

def fetch_manifest(dest_dir: Path, *, session=None, timeout=(10, 60)) -> Path
def load_manifest(path: Path, *, strict_counts: bool = True) -> list[ChipRecord]  # False only in tests
def select(records: Sequence[ChipRecord], *, country: str, split: str,
           allow_test: bool = False, reason: str | None = None,
           access_log: Path | None = None, limit: int | None = None) -> list[ChipRecord]
```

**`fetch_manifest`.** Downloads the official URL into `dest_dir/MANIFEST_FILENAME.part`, runs the
same validation as `load_manifest`, then renames the file into place atomically. If a valid file is
already there it returns that file without fetching. It returns the path. Log the file's sha256 and
byte size to stdout.

**`load_manifest`.** Parse with stdlib `csv.DictReader(newline="")`, never pandas: pandas reads the
literal `"NA"` as NaN (research note 10 guard 5). Validation raises `ManifestError` on any of these:
1. The header is not exactly `EXPECTED_COLUMNS`. Read no other column, ever.
2. `file_id` does not match `^[A-Z]{2}_[0-9]{1,6}$`, its prefix is not in `COUNTRIES`, or the
   `file_id` is duplicated. `file_id` becomes a path component, so this check is a security guard.
3. A URL does not match exactly, with `CC == file_id[:2]` and `ID == file_id`:
   - images: `^https://jeodpp\.jrc\.ec\.europa\.eu/ftp/jrc-opendata/DRLL/AI4BOUNDARIES/sentinel2/images/(CC)/(ID)_S2_10m_256\.nc$`
   - masks: `^https://jeodpp\.jrc\.ec\.europa\.eu/ftp/jrc-opendata/DRLL/AI4BOUNDARIES/sentinel2/masks/(CC)/(ID)_S2label_10m_256\.tif$`
   All 7,831 rows of the copy at `/tmp/ai4b_urls.csv` match this pattern (checked 2026-12-01).
4. `split` is not in `VALID_SPLITS + ("NA",)`.
5. The counts differ from those measured on the URL list: 7,831 rows; train 5,319 / val 1,140 /
   test 1,139 / NA 233; France train 1,497 / val 281 / test 299 / NA 1. A mismatch means the upstream
   file changed, so stop.

**`select`** returns records in CSV order. Rules:
- `split` and `country` are keyword-only and have **no default**. Omitting either raises `TypeError`.
  `country` must be in `COUNTRIES`. `split` must be in `VALID_SPLITS`; `"NA"` raises `ValueError`.
- `EXCLUDED_FILE_IDS` are dropped first, before `limit`, in every split.
- `split == "test"` raises `TestSplitAccessError` unless **all** of these hold:
  - `allow_test is True`;
  - `reason` is a string of at least 20 characters after `strip()`;
  - `access_log` is given.
  Before returning, `select` appends one line to `access_log` (append mode, then `flush` and
  `os.fsync`). The line is tab-separated: `utc_iso8601`, `country`, `split`, `n_selected`,
  `limit`, `" ".join(sys.argv)`, and `reason` with tabs and newlines replaced by spaces. If the log
  write fails, the error propagates and nothing is returned. The project's log path is
  `<root>/docs/test-split-access.log`. Callers pass it; the module never hard-codes it. Under ADR
  0003 clause 4 the project lead copies each line into `docs/worklog.md`.
- `limit` (int ≥ 1 or None) takes the first N records in CSV order. That is a label-free sample
  (research note 01). Random sampling is not offered.

### A2. `src/fieldseg/download.py`

**Layout.**
- `<root>/data/raw/ai4boundaries/images/<CC>/<file_id>_S2_10m_256.nc`
- `<root>/data/raw/ai4boundaries/masks/<CC>/<file_id>_S2label_10m_256.tif`

Filenames are built from the validated `file_id`, never taken from the URL path.

**Public API**

```python
EXPECTED_IMAGE_BYTES = 7_883_905              # every .nc measured so far (47 files, research note 01)
MIN_FREE_BYTES_DEFAULT = 20 * 10**9           # 20 GB (decimal)
MAX_WORKERS = 4

@dataclass
class DownloadReport: ...                     # fields listed below; to_json(path)

def download_chips(records: Sequence[ChipRecord], dest_root: Path, *, workers: int = 2,
                   min_free_bytes: int = MIN_FREE_BYTES_DEFAULT, max_attempts: int = 5,
                   session_factory=requests.Session, sleep=time.sleep) -> DownloadReport
def verify_image(path: Path) -> dict          # raises VerifyError
def verify_mask(path: Path) -> None           # raises VerifyError
def main(argv: list[str] | None = None) -> int
```

**CLI.**

```
python3 -I "<root>/src/fieldseg/download.py" --root "<root>" \
    --country FR --split val [--limit N] [--workers 1..4] [--fetch-manifest] \
    [--allow-test --reason "TEXT"]
```

- `--split` is required, with no default. The CLI goes through `manifest.select`, with
  `access_log=<root>/docs/test-split-access.log`.
- `--fetch-manifest` calls `fetch_manifest` first. Without it, the manifest must already exist.
- The report goes to `<root>/results/phase0/download_report_<CC>_<split>_<UTCstamp>.json`. Never
  overwrite an existing report.
- The script inserts `<root>/src` into `sys.path` itself and imports `fieldseg.manifest`.
- Exit codes: 0 = everything verified; 1 = some files failed; 2 = usage error or refused (bad split,
  test without allow); 3 = aborted by the disk guard.

**Behaviour.**
- **Concurrency.** A `ThreadPoolExecutor` with `workers` threads, where `1 ≤ workers ≤ 4`; any other
  value raises `ValueError`. Use one `requests.Session` per thread, with a generic `User-Agent:
  fieldseg-downloader/0.1`. At most 4 connections are open at once. Each record means two files,
  image then mask, fetched inside the same task.
- **Disk guard.**
  - Before starting: if `shutil.disk_usage(dest_root).free − n_missing_images × EXPECTED_IMAGE_BYTES
    − n_missing_masks × 250_000 < min_free_bytes`, abort before any request.
  - Before each file: if `free < min_free_bytes`, set an abort flag. Tasks not yet started are
    skipped; running ones finish their current file.
  - The report records `aborted=true` and `abort_reason`. Exit code 3.
- **Resume and idempotence.**
  - If the final file exists and verifies, skip it and count it as `already_present`.
  - Otherwise stream into `<final>.part` in 1 MiB chunks, with `timeout=(10, 60)`.
  - If `.part` already exists with size s > 0, send `Range: bytes=s-`:
    - 206: append;
    - 200: truncate and rewrite;
    - 416: delete `.part` and restart once.
  - After the download completes, verify, then `os.replace(.part, final)`. A file that fails
    verification is deleted and counts as one failed attempt.
- **Retry.** Up to `max_attempts` per file. Before attempt k+1, sleep `min(60, 2**k) × U(0.8, 1.2)`.
  - Retry on `requests.ConnectionError`, `Timeout`, `ChunkedEncodingError`, HTTP 429/500/502/503/504,
    and verification failure.
  - Do not retry on 403, 404 or any other 4xx; the failure is recorded immediately.
- **`verify_image`** opens the file with `h5py` and checks:
  - the variables `B2, B3, B4, B8, NDVI` are all present, each `(6, 256, 256) float32`;
  - `time[:] == [0, 31, 61, 92, 122, 153]`;
  - the byte size is exactly `EXPECTED_IMAGE_BYTES`. A different size is a failure: an unexplained
    size is a reason to stop and look.
  It returns imagery-only QC: NaN count per variable, and the count of exact `0.0` per reflectance
  band.
- **`verify_mask`** opens the file with `tifffile` and checks only for shape `(256, 256, 4)` and
  dtype float32. **It computes nothing from mask contents:** no emptiness, no counts. That keeps the
  download step label-blind for every split.
- **Report JSON:**
  - `started_utc`, `finished_utc`, `country`, `split`, `limit`, `workers`;
  - `n_selected`, `n_already_present`, `n_downloaded`, `n_failed`, `bytes_downloaded`;
  - `free_bytes_start`, `free_bytes_end`, `aborted`, `abort_reason`, `manifest_sha256`;
  - `failures`: a list of `{file_id, kind: "image"|"mask", url, http_status|null, error, attempts}`;
  - `image_qc`: a map from file_id to verify_image's dict.

Expected Phase-0 volume: 281 FR val chips × 7.88 MB ≈ 2.2 GB, plus masks of 40 MB or less. Measured
free space on 2026-12-01 was 33 GB, so this fits under the 20 GB guard.

### A3. `src/fieldseg/io.py`

**Chip contract**

```python
BANDS = ("B2", "B3", "B4", "B8")               # blue, green, red, NIR
DATES = (date(2019,3,1), date(2019,4,1), date(2019,5,1), date(2019,6,1), date(2019,7,1), date(2019,8,1))
TIME_OFFSETS = (0, 31, 61, 92, 122, 153)       # days since 2019-03-01, as stored

@dataclass(frozen=True)
class Chip:
    file_id: str
    refl: np.ndarray        # float32, shape (6, 4, 256, 256), axes (time, band, row, col);
                            # band order = BANDS; values AS STORED = reflectance x 10000
    ndvi_shipped: np.ndarray  # float32 (6, 256, 256); NaN kept as NaN, never filled
    x: np.ndarray           # float64 (256,), pixel-centre easting, EPSG:3035 m, increasing (+10)
    y: np.ndarray           # float64 (256,), pixel-centre northing, decreasing (-10): row 0 = north
    crs_wkt: str            # attribute "spatial_ref" of variable "spatial_ref"

def load_chip(path: Path) -> Chip
def valid_pixels(chip: Chip) -> np.ndarray    # bool (6, 256, 256)
def ndvi(chip: Chip) -> np.ndarray            # float32 (6, 256, 256), recomputed, NaN where invalid
def reflectance(chip: Chip) -> np.ndarray     # float32 (6, 4, 256, 256) = refl / 10000
```

**Chip guards.** Each raises `ChipIntegrityError`.
- C1. All five variables are present with shape `(6, 256, 256)` and dtype float32; `time` equals
  `TIME_OFFSETS`; `x[1] − x[0] == +10`; `y[1] − y[0] == −10`.
- C2. **Read with h5py raw.** h5py does not apply `_FillValue`. The declared fill of `0.0` never
  occurs in real data (research note 01). An exact `0.0` in a reflectance band is treated as missing; it
  is never used as a value.
- C3. `valid_pixels` is True only where all four reflectance bands are finite, none equals `0.0`,
  and `B4 + B8 > 0`. `ndvi` computes `(B8 − B4) / (B8 + B4)` in float64 and casts to float32, with
  NaN where the pixel is invalid. The ratio does not depend on scale, so ×10000 needs no correction.
  **The recomputed NDVI is the project's NDVI.** The shipped NDVI differs from it in a thin tail
  (research note 01) and is used only for guard C4.
- C4. **Image band-order and NDVI check, run on every load.** Take `med = median(|ndvi(chip) −
  ndvi_shipped|)` over pixels finite in both. If `med > 0.05`, raise. Measured medians were
  0.000–0.005 on 11 tiles. Swapping B4 and B8 flips the sign, which would give a median of about
  2·|NDVI|. Variables are read by name, so the only ordering risk is upstream mislabelling, and this
  check catches it.
- C5. **Scaling.** `refl` is returned as stored (×10000; B8 medians 90–3,354). Never mix it raw with
  NDVI (range −1 to 1) in one distance; research note 01 shows that turns the distance into a brightness
  detector. `reflectance()` divides by 10000. Any standardisation statistic is computed and frozen
  once, on pooled data, and never per tile.
- C6. **NaN policy.** Never fill with 0.0. Using the declared fill value as a fill makes NaN rates
  depend on the reader (research note 10). Consumers exclude invalid pixels. Interpolating across months
  is allowed later; Phase 0 does not need it.

**Mask contract.** The raw `tifffile.imread` array is `(256, 256, 4)` float32, with axes
`(row, col, band)`. **Band indices are 0-based in all code:**
`EXTENT = 0`, `BOUNDARY = 1`, `DISTANCE = 2`, `FIELD_ID = 3`. The paper numbers them 1–4. Write
"band 0..3" in code and docs, never "band 4".

```python
@dataclass(frozen=True)
class Mask:
    file_id: str
    extent: np.ndarray      # bool (256, 256)
    boundary: np.ndarray    # bool (256, 256); a ring ~2 px each side of the outline, straddling it
    distance: np.ndarray    # float32 (256, 256), 0 outside extent, values in [0, 1]
    field_id: np.ndarray    # int32 (256, 256), 0 = no field; IDs >= 2, NOT contiguous, may start at 3
    tiepoint: tuple[float, float]   # (ulx, uly) from ModelTiepointTag (33922)
    warnings: tuple[str, ...]       # non-fatal guard results (M7)
    pixel_scale: tuple[float, float]  # from ModelPixelScaleTag (33550); must be (10, 10)

@dataclass(frozen=True)
class FieldInfo:
    fid: int; n_pixels: int; n_core: int          # n_core = pixels with boundary == 0
    n_components_4: int; n_components_8: int      # connected components of THIS ID only
    touches_frame: bool                           # any pixel in row 0/255 or col 0/255

def load_mask(path: Path) -> Mask
def is_empty(mask: Mask) -> bool                  # not mask.extent.any()
def field_ids(mask: Mask) -> np.ndarray           # sorted unique(field_id[extent]); [] if empty
def field_table(mask: Mask) -> list[FieldInfo]
def check_alignment(chip: Chip, mask: Mask) -> None
```

**Mask guards.** Each raises `MaskIntegrityError` with a code. **Never permute bands automatically.**
Two train masks (FR_50570, AT_1433) were checked on 2026-12-01 against M4 and the zero-outside-extent part of M6, and both passed.

- M1. The shape is `(256, 256, 4)` and the dtype is float32.
- M2. The values of bands 0 and 1 are a subset of {0.0, 1.0}.
- M3. **Empty-mask rule.**
  - A mask is empty iff `raw[..., EXTENT].max() == 0`.
  - An empty mask must be all 0.0 in all four bands; otherwise raise. The 338 empty split tiles are
    byte-identical all-zero files, and band 3 is 0.0 there, **not −10000** (research note 01).
  - **Never detect fields or background with `!= -10000`.** On an empty tile that invents one field
    covering all 65,536 px.
- M4. **Decisive band-order test, non-empty masks.** `(raw[...,3] > 0) == (raw[...,0] == 1)` must
  hold exactly. If it fails while `(raw[...,3] > 0) == (raw[...,1] == 1)` holds, the error message
  says "bands 0 and 1 appear swapped".
- M5. Band 3 holds integer values of 2 or more inside the extent; outside it, values are in
  {−10000, 0}.
- M6. Band 2 is 0 wherever band 0 is 0. Its values lie in [0, 1], and it has **more than 2 distinct
  values**: it is continuous, while bands 0 and 1 are binary. Do **not** assert `distance > 0` inside
  the extent, or a per-field maximum of 1: both fail on SI_1696 (research note 01).
- M7 (**warning, not an error**). On non-empty masks, the fraction of boundary pixels that lie inside
  the extent should be strictly between 0 and 1 (measured 0.49–0.77): the ring straddles the
  outline. This is a heuristic resting on nine tiles. A violation is appended to `Mask.warnings`
  (a `tuple[str, ...]` field) and recorded in the preflight; it does not stop anything.
- `check_alignment` raises `AlignmentError` unless all of these hold: `pixel_scale == (10, 10)`;
  `|chip.x[0] − ulx − 5.0| < 1e-3`; `|uly − chip.y[0] − 5.0| < 1e-3`. AT_1433 measured exactly
  +5.0 / +5.0.

**The band-order check must be repeated on real data.** This is the first Phase-0 step after the
download. Load every downloaded FR val mask through `load_mask` and `check_alignment`, and write
`results/phase0/mask_preflight.json` with pass/fail per guard per chip and the empty count. **If
any non-empty mask fails M1–M6 or the alignment check, stop.** Compute no Part B statistic, and escalate to the
project lead and Fatimah with the failing file_ids. The per-split CSV count check that the reviewers
proposed is not available: those CSVs are off limits. M4 is the replacement. It ties the extent
band to the instance band exactly, which a swap cannot satisfy.

**Field rules.**
- A ground-truth field is a band-3 ID: `field_ids = unique(field_id[extent])`. **Never** use a
  connected component of the extent. Adjacent IDs touch with no gap: AT_1433 has 109 4-adjacent
  differing-ID pairs, and 105 IDs fuse into 38 blobs. **Never** use `max(field_id)` as a field count.
- A multipart ID (more than one 8-connected component) stays **one** field in `io`. Whether a
  consumer splits or excludes it is that consumer's decision. Part B's rule is in B2.
- `touches_frame` is reported, never acted on in `io`.

### A4. `tests/` (synthetic arrays only, no real data, no network)

Helpers write tiny synthetic `.nc` files (h5py, same variable names and attributes) and GeoTIFFs
(`tifffile.imwrite` with `extratags` for 33922/33550) into `tmp_path`. Network calls are mocked: a
fake session returns scripted status codes and bodies. `sleep` and `shutil.disk_usage` are injected
or monkeypatched.

| File | Must cover |
|---|---|
| `test_manifest.py` | Header mismatch raises. A bad `file_id` or a URL with the wrong host/path/ID raises. Duplicate IDs raise. The literal `"NA"` is read as the string "NA". `select()` without `split=` or without `country=` raises `TypeError`. `split="NA"` raises. `split="test"` raises in each case: no flag; flag with no reason; flag with a short reason; flag and reason with no log. Flag, reason and log together append exactly one well-formed line, and an unwritable log means nothing is returned. Each of the 3 excluded IDs, placed in synthetic `val` rows, never comes back, and exclusion happens before `limit`. CSV order is preserved. Count validation is skipped through a `strict_counts=False` test hook only. |
| `test_download.py` | `workers=5` or 0 raises. No more than 4 requests are ever in flight (a counter in the fake session). A `.part` resumes with a `Range` header, and a 206 appends. A 200 on resume truncates. A 416 restarts once. 503 then 200 succeeds after one backoff, and the sleep durations follow `min(60, 2**k)×[0.8, 1.2]`. A 404 is not retried. A verification failure deletes `.part` and retries. A file that exists and verifies is skipped. The disk guard aborts before any request, and aborts mid-run (exit 3, `aborted=true`). Report fields are present and counts add up. `verify_mask` does not compute emptiness (asserted by its returning None and the report holding no mask stats). |
| `test_io_chip.py` | Shape and axis order: the synthetic B4 at time 2, row 5, col 7 shows up at `refl[2, 2, 5, 7]`. DATES and offsets are checked, and a wrong `time` raises. An exact 0.0 in B8 makes that pixel invalid, and its NDVI is NaN. B4+B8 ≤ 0 is invalid. NDVI recomputation matches a closed form. A shipped-NDVI NaN stays NaN. Swapping B4 and B8 in the file triggers C4. `reflectance` = `refl`/10000. |
| `test_io_mask.py` | An all-zero mask: `is_empty` is True and `field_ids` is []. No path creates a field from band-3 zeros. Background of −10000 is handled. Non-contiguous IDs {3, 7, 12} enumerate exactly. Two IDs inside one connected extent blob give 2 fields. A two-piece ID gives 1 field with `n_components_8 == 2`. `touches_frame` is set. `n_core` excludes boundary pixels. Each guard fires on its own violation: M2 on a value of 0.5 in band 0; M3 on an "empty" mask with a nonzero band 2; M4 with bands 0/1 swapped, including the "swapped" message; M5 on a non-integer ID; M6 on band 2 nonzero outside the extent and on a binary band 2; M7 on a ring entirely inside the extent produces a warning, not an exception. Alignment passes at +5/+5 and fails at +15. |
| `test_separability.py` | Covered in B9. |

---

## PART B: adjacent-parcel separability check (go/no-go gate)

**Question.** On French **validation** chips, do neighbouring declared parcels have different
March–August 2019 trajectories? "Different" means: more than two halves of the *same* parcel differ.
Does six-date input separate them better than the best single date?

Code: `src/fieldseg/separability.py` (functions) and `scripts/run_separability.py` (driver). Run as:

```
python3 -I "<root>/scripts/run_separability.py" --root "<root>" --spec-sha256 HEX
```

The country (FR) and split (val) are hard-coded constants. Any other value is refused. The driver
asserts, through the manifest, that every chip it opens is `val`.

### B1. Chips

- **Chips:** every `select(records, country="FR", split="val")` record, in CSV order (281 chips;
  none is in `EXCLUDED_FILE_IDS`). Leave out chips whose download failed (count them) and empty
  masks (`is_empty`; count them). Nothing else is filtered: no visual QC, no cloud screening, no
  density criterion.
- **Precondition.** The `mask_preflight.json` gate (A3) has passed.

### B2. Fields: which ones qualify

For each non-empty chip:
- **Valid pixel:** `valid_pixels(chip)` is True at **all six** dates.
- **Core of field f:** `C_f = (field_id == f) & ~boundary & valid_all_dates`, with `n_f = |C_f|`.
  The in-extent part of the reference ring is the 1–2 px rim of each field. Removing it removes
  mixed edge pixels and about one pixel of Sentinel-2 registration error (research note 05). **No further
  erosion:** a 2-px erosion cuts the median core to 4 px on FR_50570 and 0 px on AT_1433.
- **A field qualifies** iff `n_f ≥ 20` **and** it is single-part (`n_components_8 == 1`).
  - 20 px is the smallest core that still leaves 8 px in each split half (B4). It is 0.2 ha of
    interior.
  - On the two train masks, a 20-px floor keeps 5 of 10 fields (FR_50570) and 45 of 105 (AT_1433).
  - **The gate therefore says nothing about fields smaller than this**, which is the fragmented case
    the project calls its thesis (project rule 3, README.md). The JSON reports the share of fields and of
    extent area that the floor drops.
- **Multipart IDs are excluded** from both the pairs and the noise reference (primary rule). The
  question is about variation inside *a single parcel*. A multipart ID may be a declaration unit
  spanning several physical fields; the îlot-vs-parcelle question is open (reviewers). That would
  inflate the within-field noise and blur the between-field contrast. Rates are reported with both
  4- and 8-connectivity. The findings' 8.5–28.4% figure did not state its connectivity.
- **Frame-touching fields are included** (primary rule). Truncation shortens a field but does not
  corrupt its mean trajectory: its pixels are still that parcel's pixels. The reviewers' symmetric
  frame rule concerns scoring predictions, which this check does not do. Size bins use the visible
  in-tile core.

### B3. Adjacency

Adjacency is computed on the full ID raster, before qualification. A pair is kept only if both of
its fields qualify.

- **Background** `Z = (field_id == 0)`.
- **Grow f through background by 2 steps** (geodesic dilation, 3×3 structuring element):
  `X0 = (field_id == f)`, `X_{k+1} = binary_dilation(X_k, 3×3) & (X0 | Z)` for k = 0, 1. Then
  `reach_f = binary_dilation(X2, 3×3)`.
- **Contact.** `contact(f→g) = |reach_f & (field_id == g)|`.
- f and g (f ≠ g) are **adjacent** iff `min(contact(f→g), contact(g→f)) ≥ 5`. Requiring 5 px
  (about 50 m of shared border) drops corner and point contacts.
- **Gap class.** `touching` if some pixel of f is 4-adjacent to a pixel of g; otherwise `near`
  (separated by 1–2 non-field pixels).
- **Why a 2-px gap.**
  - The reference boundary is a ring of about 2 px on each side of the outline. On AT_1433, ring
    pixels outside the extent lie 1–2 px from it (3,463 at 1 px, 410 at 2 px).
  - On FR_50570, no pair of IDs is 4-adjacent, but one pair is within a Chebyshev distance of 2. So
    French neighbours are often separated by one or two undeclared pixels, and a touching-only rule
    would miss them.
  - A gap wider than 2 px is a road, hedge or track, not a shared border.
  - Growth is restricted to background, so a third field in between blocks adjacency.
- **Primary population:** all adjacent pairs, `touching ∪ near`. Results are also reported per gap
  class.

### B4. Features, means and distances

Two features are computed per valid pixel:
- **NDVI (primary):** recomputed NDVI from `io.ndvi`, a 6-vector per pixel (one value per date).
- **REFL (secondary, not gated):** the four reflectance bands, robustly standardised per band. For
  each band b: `z = (DN − med_b) / IQR_b`, where `med_b` and `IQR_b` are computed once over **all
  valid pixels, all 6 dates, all used chips** (label-free, pooled, frozen before any distance). This
  gives a 24-vector per pixel, or a 4-vector per date. It answers "does one full four-band image do
  as well as six NDVI dates?", which is the fair single-image comparator.

**Split halves.** Within a core C_f with n_f pixels at coordinates (row, col):
- Centre the coordinates. Take the principal axis `a` = the eigenvector of their 2×2 covariance with
  the largest eigenvalue (`np.linalg.eigh`), with its sign fixed so that the first nonzero component
  is positive.
- If `λ1 − λ2 ≤ 1e-9·λ1`, use `a = (0, 1)`.
- Project `p = (coords − mean) · a`. Order the pixels by `np.lexsort((col, row, p))` (p is the
  primary key).
- Let `k = floor(0.4·n_f)`. `H1_f` = the first k pixels and `H2_f` = the last k. The middle 20% is
  dropped, so the halves are spatially separated, not interleaved.
- `μ(S)` = the mean feature vector over a pixel set S.

**Within-field distance (noise reference):** `w_f = D(μ(H1_f), μ(H2_f))`, one per qualifying field.

**Between-field distance:** `b_fg = D(μ(N_f^g), μ(N_g^f))`, where `N_f^g` is whichever of H1_f and
H2_f has its centroid nearer (Euclidean) to the centroid of C_g; ties go to H1. Both quantities
compare two means of about 0.4·n pixels each, one across a fake boundary and one across a real one.
Pixel counts are matched by construction. Also reported, but not gated: `b_fg_full = D(μ(C_f),
μ(C_g))`.

**Distances `D`** (all Euclidean):

| Name | Vector | Role |
|---|---|---|
| `NDVI6` | 6 NDVI means | **primary** |
| `NDVI1_t`, t = 0..5 | 1 NDVI mean at date t (absolute difference) | single-date comparators |
| `NDVImean` | the mean over 6 dates of the NDVI means (1 value) | averaging control |
| `NDVI6_inf` | max over t of the absolute NDVI difference | secondary |
| `REFL24` | 24 z-means | secondary |
| `REFL4_t` | 4 z-means at date t | secondary single-image comparator |

`NDVImean` is the averaging control. If six dates beat one date only because six values
average out noise, NDVImean will match NDVI6. A trajectory-*shape* effect requires NDVI6 to beat
NDVImean.

### B5. Statistics

Every statistic is computed per distance D, with its own noise reference. That makes 1-D, 6-D and
24-D results comparable: the threshold is a percentile of each one's own null, so dimension and units
cancel.

- **Size bins** (on core pixels): `small` = [20, 50), `medium` = [50, 200), `large` = [200, ∞). That is 0.2–0.5
  ha, 0.5–2 ha and ≥2 ha of interior. A **pair's bin** is the bin of `min(n_f, n_g)`; a **field's
  bin** is the bin of `n_f`.
- **Noise threshold:** `τ_D,bin` = the 95th percentile (numpy `method="linear"`) of the pooled
  `{w_f}` over qualifying fields in that bin, across all chips in the sample (or replicate).
  - Smaller halves are noisier, so a per-bin null stops small pairs looking "different" through
    noise alone.
  - If any bin has fewer than 100 null fields in the full sample, every bin uses the all-bins pooled
    τ instead, and the JSON says so.
- **Separable fraction:** `Sep_D = mean over qualifying adjacent pairs of 1[b_fg > τ_D,bin(pair)]`,
  pooled over all pairs of all chips. If the between and within distributions were identical,
  `E[Sep] = 0.05`. That is the chance floor, by construction.
- **Best single date:** `Sep_1best = max_t Sep_NDVI1_t`, with the argmax reported. Choosing the best
  in hindsight is deliberately conservative *against* the temporal claim (research note 01 (b): "report
  all six and quote its best").
- **Time gain:** `ΔT = Sep_NDVI6 − Sep_1best`. **Shape gain:** `ΔShape = Sep_NDVI6 − Sep_NDVImean`.
- **Secondary:**
  - `AUC_D` = P(b > w) + ½P(b = w), from Mann–Whitney, comparing pairs with fields within each bin,
    then pair-weighted across bins;
  - intact-field rate `R6` = the fraction of qualifying fields with at least one qualifying neighbour
    whose qualifying pairs are **all** NDVI6-separable;
  - `Sep_REFL24`, `max_t Sep_REFL4_t`, `Sep_NDVI6_inf`, and `Sep` using `b_full`.
- **Uncertainty:** a cluster bootstrap over **chips**, never over pairs (pairs on one chip share
  imagery and fields).
  - B = 2,000 replicates; `numpy.random.default_rng(20261201)`; resample used chips with
    replacement.
  - In each replicate, recompute every τ, Sep, max_t, ΔT, ΔShape, AUC and R from the replicate's own
    fields and pairs.
  - Report 95% percentile intervals (2.5 and 97.5). Point estimates come from the full sample, not
    from the bootstrap mean.
  - A replicate in which a bin has no pairs gives NaN for that bin. That bin's CI uses the finite
    replicates, and the count is reported.

**Breakdowns** (each reported with a CI):
- by size bin (small/medium/large);
- by gap class (touching/near);
- per date t (all six `Sep_NDVI1_t`);
- frame-touching versus not.

**Sensitivity rows** (not gated; they flag robustness):
1. multipart IDs included, using only their largest 8-component, which must itself have ≥20 core px;
2. frame-touching fields excluded;
3. `b_full` instead of matched halves.

If the verdict category (B6) computed from sensitivity row 1 or row 2 differs from the primary verdict,
`verdict.robust = false`, and that becomes an extra caveat. Row 3 is reported but does not enter
`robust`. It pairs full-core between-means with a half-mean null, a known directional mismatch, so a
flip there describes the estimator, not the data.

**Known biases of the noise reference.** Their net direction cannot be determined from this check,
so both are reported as limitations rather than corrected:
- (i) Each half-mean averages only about 0.4·n pixels, so both w and b carry more pixel noise than
  full-core means would. Matching makes this symmetric between w and b, but it compresses the
  contrast. The `b_full` row shows the size of this effect.
- (ii) **Geometry.** The within-field halves are the field's two ends along its principal axis, with
  the middle 20% removed between them. The between-field halves face each other across a 2–4 px
  ring. Spatial autocorrelation and residual-cloud artefacts make nearby means alike, so it can
  shrink w (anti-conservative) or shrink b more than w (conservative). The sign is unknown. As QC,
  the JSON reports the median centroid separation in px for within-field half pairs and for
  between-field half pairs (`qc.median_centroid_sep_within_px`, `qc.median_centroid_sep_between_px`),
  so a reader can see how far apart the two geometries are.
- (iii) Same-crop neighbours are indistinguishable by construction, and this dataset has no crop
  attribute to identify them (research note 02). They push Sep *down*, even for a perfect method.


### B6. Go/no-go rule (fixed now)

Evaluated in order on the primary population, feature NDVI. Sep = `Sep_NDVI6`.

**0. EVALUABILITY (precondition).** The outcome is **INCONCLUSIVE** if any of these holds:
- fewer than 100 chips contribute at least one qualifying pair;
- fewer than 500 qualifying pairs;
- fewer than 300 qualifying null fields.

Step 0 uses counts only, so it is checked before any distance is computed. If it fails, the driver
writes the `sample` and `qc` blocks and stops: no Sep, no CI, no other statistic. The gate is
undecided, and the matter goes to Fatimah. Any further run, whether on more chips or another region,
needs a new pre-registration (new spec version, new worklog sha256). A definition is never changed
to make the data suffice. An underpowered result is not a null.

**1. NO-GO** if the point estimate `Sep < 0.50`.

**2. GO** if **all** of these hold:
- `Sep ≥ 0.70` (point) and `CI_low(Sep) ≥ 0.60`;
- `CI_low(ΔT) > 0`: six dates beat the best single date;
- `CI_low(ΔShape) > 0`: trajectory shape adds beyond averaging;
- `verdict.robust == true`.

**3. GO-WITH-CAVEATS** otherwise, i.e. `Sep ≥ 0.50` and at least one GO condition fails. The JSON
lists the failed conditions as caveat codes:
- `C1 weak-premise`: Sep is in [0.50, 0.70), or `CI_low < 0.60`;
- `C2 no-time-gain`: `CI_low(ΔT) ≤ 0`;
- `C3 averaging-only`: `CI_low(ΔShape) ≤ 0`;
- `C4 not-robust`: applying steps 1–3 to sensitivity row 1 or row 2, with its own bootstrap, gives a different category.

**Why these numbers.** Each is either derived or a judgement; this section says which.
- **0.05 floor (derived).** Sep is defined at the within-field 95th percentile, so 0.05 is the
  value under "neighbours are no more different than halves of one field". Every threshold below
  sits far above it, so a NO-GO is a real negative, not a failure to beat chance.
- **0.50 and 0.70 (derived from fusion arithmetic, plus a judgement on the target).** A
  region-merging method fuses a field with a neighbour whenever their boundary is not separable. If
  a field has k qualifying neighbours and pairs behave independently, the chance it survives intact
  is about Sep^k. Mean neighbour degree, measured on train chip AT_1433, is k ≈ 2 (109 touching
  pairs among 105 IDs).
  - Sep = 0.70 gives about 0.49 intact: an oracle could keep about half the fields.
  - Sep = 0.50 gives about 0.25: even with oracle field interiors and oracle extent, three in four
    fields would fuse with a neighbour on the evidence of field-interior trajectories alone. Boundary-pixel
    cues such as roads and hedges are outside this check (B8).
  - The judgement is that "about half the fields recoverable by an oracle" is the least that makes
    a field-level result worth building towards. R6 is reported, so the independence assumption is
    checked rather than trusted. The thresholds still do not move after the run.
- **"CI excludes 0" for ΔT and ΔShape, not a minimum effect size (anchored to a cited fact).** The
  published temporal gains are small even with supervision: Waldner & Diakogiannis Table 5,
  single-date vs composite hit rate 0.990 vs 0.995; Diakogiannis Sentinel-2 2D vs 3D IoU 0.79 vs
  0.81 (reviewers; research note 03). Requiring a large gain would pre-decide the null. The question is
  whether any gain is measurable.
- **The counts in step 0 (judgement).** These are the minimum sample at which the 0.50/0.70 bands
  should be distinguishable under a chip-cluster bootstrap. They cannot be derived without the
  between-chip variance, which is unknown before the run. With 281 val chips minus about 13 empty ones (4.8% empty in
  France, research note 10), the expected sample comfortably exceeds them, so INCONCLUSIVE would signal a
  data problem.

**What each outcome means for the project**
- **GO.** Build the design as planned: a temporal-trajectory feature for Track A and Track B, with
  the same-track T=1 versus T=6 control. "Time adds" is supported at oracle level and can be stated
  as the hypothesis the pipeline tests.
- **GO-WITH-CAVEATS.** Build, but each caveat code changes the plan in writing before any pipeline
  number exists:
  - **C1:** expect heavy under-segmentation. Restrict every field-level claim to the size bins where
    `CI_low(Sep_bin) ≥ 0.60`, and say so on every table.
  - **C2:** the thesis sentence "time resolves what one image cannot" is not supported at oracle
    level. T=1 versus T=6 becomes a test with an expected null, and the headline becomes label-free
    delineation, not temporal superiority.
  - **C3:** a six-month mean NDVI may serve as well as the trajectory. Keep the mean as an explicit
    Track A arm.
  - **C4:** report the sensitivity that flips, next to every headline.
- **NO-GO.** Do not build the trajectory-merging method on this premise. The check itself is the
  reportable result: *"on French validation chips, Sep = x [CI] of adjacent declared parcels differ
  by more than within-parcel noise."* Return to Fatimah with three options:
  - change the feature, which needs a new ADR. If REFL24 passes where NDVI fails, that is evidence
    for re-specifying the feature, *but choosing the feature from this result is a validation-label
    touch*, allowed only under the weak claim;
  - change the region, under a new pre-registered run;
  - make the separability study the deliverable.

### B7. Outputs

- **`results/phase0/separability.json`** (one file; never overwrite: on a rerun, add `_v2` and so
  on):
  - `protocol`: the spec path, the spec sha256, the sha256 of `separability.py` and of
    `run_separability.py`, `run_utc`, the interpreter, and numpy/scipy versions;
  - `sample`: n listed, downloaded, failed, empty and used; `used_file_ids`;
  - `qc`: n fields; n and share of multipart (4- and 8-conn); frame-touching; share of fields and of
    extent area dropped by the core floor; n pairs per gap class before and after qualification; mean
    neighbour degree; the median centroid separation (px) of within-field half pairs and of
    between-field half pairs;
  - `definitions`: a dict holding one plain sentence per quantity (Sep, τ, w, b, ΔT, ΔShape, AUC, R6,
    bins, gap classes), copied from this spec;
  - `thresholds_used`: τ per distance per bin;
  - `primary`: Sep, Sep_1best (with its argmax date), ΔT, ΔShape, AUC_NDVI6 and R6, each as `{point,
    ci_low, ci_high}`;
  - `per_date`, `by_size_bin`, `by_gap_class`, `by_frame`, `secondary` and `sensitivity`, each with
    `{point, ci_low, ci_high, n_pairs, n_chips}`;
  - `bootstrap`: `{B, seed, method: "chip cluster, percentile", n_nan_replicates_per_bin}`;
  - `verdict`: `{outcome, rule_checks: {name: bool}, caveats: [codes], robust: bool}`.
- **`results/phase0/separability_pairs.csv`** and **`separability_fields.csv`**: one row per pair
  (chip, f, g, n_f, n_g, gap_class, contact, every b) and one row per field (chip, f, n_f, bin,
  multipart, frame, every w). These are for audit and figures, and they hold validation-derived data
  only.
- **Figures** in `results/figures/`. Every caption reads *"France validation split, reference field
  IDs used as an oracle; not a pipeline result"*.
  1. `phase0-sep-distributions.png`: ECDFs of b and w for NDVI6, one panel per size bin, with τ
     marked.
  2. `phase0-sep-time.png`: Sep with CI for each of the six single dates, NDVImean, NDVI6 and REFL24
     (dates on the x axis). The comparison against a single image is the headline figure.
  3. `phase0-sep-size.png`: Sep_NDVI6 and Sep_1best with CI per size bin, annotated with n pairs.
  4. `phase0-sep-example.png`: one chip chosen **deterministically** as the used chip whose count of
     qualifying pairs is the median (ties: first in CSV order), never chosen by eye. Field IDs, with
     pairs drawn separable/not, plus the mean NDVI trajectories of the most- and least-separable pair
     on that chip.

### B8. What this check does NOT show

- **It is an oracle upper bound.** It uses reference field IDs, the reference extent and exact
  interiors. A real method sees pixels and has to find the boundary itself. GO means "the signal
  exists", not "the method will recover it".
- **It ignores the boundary pixels' own signal**, such as a road or hedge visible in the ring. That
  is a cue a method can use and the check does not credit.
- **It says nothing about fields below 20 core px**, undeclared land, or multipart IDs (primary
  rule). Nor does it cover other countries, other years, or the test split.
- **It cannot separate "same crop" from "noise".** Without crop labels, a low Sep cannot be
  attributed to crop homogeneity or to composite artefacts.
- **It tunes nothing.** No number it produces (τ, Sep, the best date, the bins) may become a
  pipeline parameter. In particular, τ is not a merge threshold, and the argmax date is not the
  single-date baseline's month. The GO/NO-GO decision and any feature re-specification under NO-GO
  are design choices informed by **validation** ground truth. Log them in the label-touch table
  (ADR 0003) as such. That is compatible with the weak claim, and with the strong claim only because
  no parameter is set from it.

### B9. `tests/test_separability.py` (synthetic only)

- **Split halves:** deterministic; equal sizes `floor(0.4n)`; a horizontal strip splits into left
  and right; a square uses the `(0, 1)` axis rule; n = 20 gives 8 + 8.
- **Adjacency:**
  - two touching rectangles: `touching`, with the contact counted;
  - a 1-px or 2-px background gap: `near`;
  - a 3-px gap: not adjacent;
  - a diagonal corner contact: not adjacent, since contact < 5;
  - a third ID in the gap blocks adjacency;
  - multipart and small fields are dropped from the pairs but still block adjacency.
- **Known answers:**
  - identical trajectories plus i.i.d. noise in both fields gives Sep within [0.02, 0.09] over 50
    synthetic chips;
  - offset trajectories (ΔNDVI = 0.3 in every month) give Sep > 0.95;
  - a difference at date 3 alone, of about 2× the per-date noise standard deviation, gives
    `Sep_NDVI1_3 > Sep_NDVI6`, so ΔT < 0, which shows the rule can return a null;
  - a constant offset gives ΔShape ≈ 0, the averaging-only case.
- **Bootstrap:** one chip with 1,000 pairs counts as one resampling unit (the CI is wider than with
  pair resampling); the seed reproduces the result.
- **Verdict:** a table of synthetic summaries maps to INCONCLUSIVE, NO-GO, GO and every caveat
  code. Thresholds are read from module constants that equal this spec's values.
