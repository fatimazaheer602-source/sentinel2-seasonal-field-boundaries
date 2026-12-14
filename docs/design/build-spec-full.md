# Full-scope build spec: training-free field delineation, AI4Boundaries France

**Status:** the single build authority from 2026-12-01 (docs/worklog.md; worklog entry
"Week cap removed; venv, scikit-learn, xarray and the web demo added"). It supersedes
`docs/design/build-spec-week.md` ("WS"; kept unchanged as the record, sha256 180fd430…). Where this
file and the long design (a draft not included in this repository; "LD") differ, this file wins. "LD x.y"
means carried over from the long design unchanged except as written here. Blocks marked
**VERBATIM** are copied byte for byte from WS. Section numbers *inside* a verbatim block are WS
numbers; the map is WS §2 → §3 here, WS §3 → §4, WS §4 → §6, WS §5 → §9, WS §6 → §10, WS §7 → §11.

**Rulings in force** (top entries of `docs/worklog.md`): no week cap; six NDVI values per pixel
recomputed from B8 and B4 (ADR 0009); the chip rule (Section 3.2); one logged grid extension
(Section 10.4); FR_52612, FR_10130, FR_39382 and SI_1696 are never used; the claim of Section 1;
Fatimah's additions: a pip venv separate from Anaconda, scikit-learn used for real, xarray where it
earns its place, the Django + Leaflet demo.

**Closed.** The test split. Nothing in this build downloads, lists, sizes or opens a test-split
file, or reads `train.csv`, `val.csv` or `test.csv`, before the worklog holds a line beginning
`GO test-read (Fatimah, ` (Section 12). Every validation number is a **selection number**. It is
never called a result.

**Quarantined, never opened by any person or script:** `/tmp/drv_full`, `/tmp/drv_dry`,
`/tmp/drv_dry2`, `results/review-week/correctness/floors_check.log`, and every score file of the
superseded week sweep: `results/val/sweep/{A6,A1,C6,A6LF}/`. From `results/val/`, only `cost.json`
and `sweep_timing.json` are cited, in Section 11; they hold timings and no score. All outputs of
this build go to new roots: `results/val-full/`, `results/rehearsal/`, `results/stress/`,
`results/figures/full/` and, after the GO, `results/test/`.

---

## 0. What changes from the week spec

| Item | Week spec | This spec |
|---|---|---|
| Scope | week cap; stop at the freeze | no cap; four tiers plus the demo; one sweep, one extension, one freeze for all of them (Section 5) |
| Environment | Anaconda base | project venv `.venv`, pinned `requirements.txt`, lock file recorded in the freeze (Section 2) |
| Chip sets | 281 LF / 265 scored; halt on a no-valid-month pixel | chip rule: 269 LF / 255 scored (Section 3) |
| Arms | A6, A1, C6, A6-LF, FG, FS | adds Amean, C6-LF, C6-LF-Esp (core); KM, GMM, KM-LF, GMM-LF, SKW, PCA (scikit-learn); Track B, E1 (boundary-first); SI stress row |
| Grids | flags only, never extended | one logged extension, edge-triggered and span-triggered, fixed numbers per axis (Section 10.4) |
| Evaluation | one secondary contrast; masked/unmasked verdict | Holm family of three, least-favourable-of-four verdict, block bootstrap, stratified analysis, sensitivity rows (Section 9) |
| Test protocol | written, not coded | coded, refusals enforced, rehearsed on validation to exact equality (Section 12) |
| Demo | cut | export to GeoJSON + PNG, Django + Leaflet, buildable now on a synthetic sample (Section 14) |
| xarray | not used | labelled chips, sweep-result datasets, per-label trajectories; never in the loader or hot loops (Section 8) |
| ADRs | 0003, 0010, 0011, 0012 | ADR 0013 (Proposed) supersedes the clauses this spec changes; written before G2 (Section 17) |

**Authorship and exposure (disclosure; carried into T7, Section 13.1).**
- This revision's author opened no R13–R15 output: no file under `/tmp/drv_full`, `/tmp/drv_dry`,
  `/tmp/drv_dry2`, no `floors_check.log`, and no score file of the week sweep. It read the worklog,
  which says those outputs exist, that a reviewer read the rehearsal's selected parameters and
  flags, and that the review left the finding "C6 fairness: its grid is unchanged by rule, and it
  may be under-searched". The worklog quotes no score, parameter value or flag from them.
- Whether the author of the first draft of this file read any R13–R15 output is **not recorded**.
  The project lead asks that author's run and writes the answer, or "unknown", into the worklog
  before G2; T7 prints it.
- The arm list, the Holm family and the extension triggers and values were fixed after the decision
  to allow one extension (R15, R23), and with the worklog's C6 finding known. The extension values
  are LD 5.3.c's, fixed in the long design before any score existed.

---

## 1. Claim and naming

The headline arms are **"training-free, validation-tuned"**: no model is trained, and free
parameters are selected on the 255 scored French validation chips (Section 3.3). The word
"label-free" may be attached only to the rows whose selection reads no ground truth: **A6-LF,
C6-LF, C6-LF-Esp, KM-LF, GMM-LF**. Every caption of such a row says, with the row's name:
*"label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed
constants, no selection); the NDVI feature was chosen after the validation-label separability gate,
and the grids were fixed by authors who knew label-derived field-size statistics."* No test-split
score informs any choice.

- "No ground truth at all" is never written. Forbidden unless qualified: "unsupervised",
  "label-free", "no ground truth". "Result" is never used for a validation number. "Phenology" never
  appears in a one-liner (WS 1).
- "Nothing is fitted to labels" is never written. The correct sentence is: "no model is trained; a
  small number of scalar parameters per arm (Section 6.0, column 'free') are selected on labelled
  French validation chips".
- **Arm names.** The long design's single-date edge baseline "C1" is renamed **E1**, so it never
  collides with **gate caveat C1** (Section 9.1, the C1 statement). Every other arm keeps its LD or
  WS name.
- **The designated method is A6, by design.** No score chooses it, and no winner is declared
  between arms (LD 5.1.f).
- **ADRs.** This section supersedes ADR 0003 clause 3 (only A6-LF may be called label-free). ADR
  0013 records that, with the other changes listed in Section 0; it is written before G2.

---

## 2. Environment

1. **Interpreter.** Everything runs in the project venv: `"<root>/.venv/bin/python"` (system Python
   3.10.12, created with `python -m venv`). The Anaconda base is never used or modified. Scripts
   that read `data/raw/` run as `.venv/bin/python -I -B <script> <args>` and insert `<root>/src`
   into `sys.path` themselves. Tests run as `.venv/bin/python -I -B -m pytest "<root>/tests"`.
2. **Install.** First build: `.venv/bin/pip install --only-binary=:all: -r requirements.txt`: wheels
   only, no compiler, no torch, no GPU package. If a pinned version has no wheel for this
   interpreter, the implementer stops and reports it. No substitute version is installed without an
   amendment to this spec. **Reproduction** (any later install, and a stranger's):
   `.venv/bin/pip install --only-binary=:all: -r requirements.lock`, because `requirements.txt` pins
   direct dependencies only and transitive versions float (today's venv holds pandas 2.3.3, joblib
   1.6.0, pillow 12.3.0, PyWavelets 1.8.0, all pulled in transitively).
3. **`requirements.txt`** (owner: DRIVER) holds these direct pins, and nothing else:
   `numpy==1.24.3, scipy==1.11.1, scikit-image==0.20.0, scikit-learn==1.3.0, networkx==3.4.2,
   h5py==3.9.0, tifffile==2023.4.12, imagecodecs==2023.3.16, threadpoolctl==3.5.0, requests==2.32.3,
   matplotlib==3.8.4, xarray==2024.6.0, pandas==2.2.2, h5netcdf==1.3.0, shapely==2.1.0,
   pyproj==3.6.1, rasterio==1.3.10, Django==5.2.8, pytest==8.3.3`. The file on disk today lacks three
   of these. DRIVER adds them:
   - `networkx==3.4.2`: `skimage.graph.RAG` needs it, and 3.4.2 is the last release supporting
     Python 3.10;
   - `imagecodecs==2023.3.16`: tifffile 2023.4.12 has no pure-Python LZW decoder, so it needs
     imagecodecs to decode the LZW masks (its own requirement is `imagecodecs>=2023.1.23`).
     2023.1.23 is on PyPI only as a source tarball (checked 2026-12-01), so
     `--only-binary=:all:` cannot install it. 2023.3.16 is the first later release with a
     `cp310-cp310-manylinux_2_17_x86_64.manylinux2014_x86_64` wheel (checked 2026-12-01);
   - `pandas==2.2.2`: xarray needs it.
4. **Lock.** After the install, `.venv/bin/pip freeze --all > requirements.lock` (owner: DRIVER).
   The freeze records the sha256 of `requirements.lock` and the runtime versions of python, numpy,
   scipy, scikit-image, scikit-learn, joblib, networkx, h5py, h5netcdf, tifffile, imagecodecs,
   xarray, pandas, threadpoolctl and matplotlib (`select.RUNTIME_PACKAGES`). `verify_frozen` refuses
   on any mismatch. It also reads every `name==version` line of `requirements.lock` and compares it
   with `importlib.metadata.version(name)` in the running interpreter; it refuses on any difference,
   and on any distribution installed in the venv that the lock does not list
   (`importlib.metadata.distributions()`, names compared after PEP 503 normalisation).
5. **scikit-image stays at 0.20.0.** The track code depends on its behaviour:
   - RAG does not set the node attribute `labels` (WS 4.1 step 3);
   - `slic` rescales with one global min/max (the m0/r correction);
   - `h_minima`'s default footprint is 8-connected;
   - `variation_of_information` works in log2.
6. **Threads.** Every process that segments or clusters sets `OMP_NUM_THREADS = OPENBLAS_NUM_THREADS
   = MKL_NUM_THREADS = 1` before importing numpy, and holds `threadpoolctl.threadpool_limits(1)`.
   This covers sweep workers, evaluation, prediction and export. KMeans and GaussianMixture are
   deterministic only at a fixed thread count, so the count is fixed at 1 everywhere. There are at
   most 6 worker processes, using the fork context. A heavy job does not start while `free -g` shows
   under 4 GB available. One heavy job runs at a time. Processes are stopped by PID only.
7. **Import boundary.** `src/fieldseg/` may import numpy, scipy, scikit-image, scikit-learn, h5py,
   tifffile and xarray (matplotlib in scripts only). It never imports django, shapely, pyproj or
   rasterio. Those live only in `webapp/` (the export and the demo). A main-suite test (D14)
   enforces this. The main suite never needs Django.
8. **Gate G0, environment** (before any new code is trusted):
   - (a) the existing main suite passes in the venv (232 tests at the last count), plus test D16
     (DRIVER, `tests/test_imports.py`): it writes a synthetic mask with `tifffile.imwrite(...,
     compression="lzw")`, using the same raw layout and GeoTIFF tags as conftest's `make_tif`, and
     reads it through `io.load_mask`; the arrays must equal the input. A missing or broken LZW codec
     therefore fails the suite, not only `env_check`;
   - (b) `scripts/env_check.py` (DRIVER) runs on the real files. It calls `io.load_chip` on all 281
     French validation images, and `io.load_mask` plus `io.check_alignment` on all 281 masks. It
     passes only if:
     - the empty-mask set equals the 15 of `results/phase0/mask_preflight_v2.json`;
     - `io.load_mask` on FR_16124 raises `MaskIntegrityError` with code `"M6"` and the M6 message
       that `mask_preflight_v2.json` records for it, and `mask_preflight_v2.json` records 25 extent
       pixels for FR_16124. No second reader counts its pixels (one loader authority);
     - nothing else fails.

     It writes `results/val-full/env_check.json`. It reads validation masks, so it is label-touch
     row R20 (Section 18). It exists because the synthetic suite does not exercise LZW decoding or
     the real HDF5 layout;
   - (c) in `webapp/tests`, `shapely.geos_version >= (3, 12, 0)` holds (`coverage_simplify` needs
     it), and `django`, `rasterio` and `pyproj` import.

---

## 3. Data and chip sets

### 3.1 Sources
French validation chips from `manifest.select(records, country="FR", split="val")`: 281 chips. None
is in `EXCLUDED_FILE_IDS = {FR_52612, FR_10130, FR_39382, SI_1696}`, which is never edited. Chips
are loaded with `fieldseg.io` only (one loader authority, LD 3.2.b). Images: `data/raw/ai4boundaries/
images/FR/<id>_S2_10m_256.nc`. Masks: `.../masks/FR/<id>_S2label_10m_256.tif`.

### 3.2 The chip rule (ruling, 2026-12-01)
**A chip is excluded from every chip set if any pixel has no valid month in all six dates.** It
reads the image only, uses `io.valid_pixels`, and is identical on every split (validation, test,
Slovenian stress set). Excluded chips are logged by name.
- Code: `features.unusable_pixel_count(chip) -> int` counts the pixels with no valid month. A chip
  is excluded iff the count is > 0.
- `scripts/chipsets.py` (DRIVER) reads the 281 French validation **images only** and writes
  `configs/chipsets.json`. It halts unless the excluded set is exactly the 12 of the worklog:
  FR_54479, FR_55553, FR_56404, FR_57485, FR_57516, FR_57774, FR_58045, FR_58319, FR_58916, FR_58917,
  FR_59452 and FR_59729.
- `features.ndvi_stack` keeps raising `UnusableChipError`, so an unusable chip reaching it is a
  defect that halts.
- WS 3's interpolation still fills the pixels that have at least one valid month.

### 3.3 Chip sets, computed by code
`configs/chipsets.json` (DRIVER) holds the following, each with the sha256 of `"\n".join(ids)`:
- **LF set:** 281 − 12 = **269** chips, sorted by file_id, formed with **no mask read**. It is used
  by the label-free rows and the PCA sample. (The span check uses the scored set, Section 10.3.)
- **Scored set:** LF set minus the empty masks (from `mask_preflight_v2.json`), minus `SCORED_EXCLUDE
  = {"FR_16124": "mask fails M6; Phase 0 waiver"}`: **255** chips, sorted.
- **LF-only:** 14 chips, the 13 empty masks plus FR_16124.
- **Chip-rule exclusions:** each excluded file_id with its count of no-valid-month pixels.
- **Chip centres:** per LF chip, `(mean(x), mean(y))` in EPSG:3035 metres, from the image. The block
  bootstrap and the exposure count use them.

Nothing else defines a chip set. `select.scored_ids`, `select.lf_ids` and every script read
`chipsets.json`. The sha256 of `chipsets.json` goes into the worklog before the probe.

### 3.4 Fragmented-field stress set (Tier 4; LD 8.1.a as pre-registered, plus the chip rule)
- **Source:** Slovenia, **train** split. These chips are never test chips and are never used for
  selection.
- **Masks first.** Take the first 10 SI train rows of the manifest in file order:
  `manifest.select(records, country="SI", split="train", limit=10)`. Today these are SI_1432,
  SI_1606, SI_1442, SI_896, SI_2370, SI_795, SI_1775, SI_989, SI_1737 and SI_2236. Download their
  **masks only**, with `download.py --kind masks` (DRIVER's change, Section 15).
- **Screen** each chip with `io.load_mask` guards M1–M6 and keep it only if:
  - it is not empty;
  - it has at least 20 reference parcels that do not touch the frame (`io.field_table`,
    `touches_frame` False).

  A guard failure excludes the chip, and the exclusion is logged.
- **Second batch.** If no chip of the batch qualifies, screen rows 11–20: SI_2141, SI_2457, SI_940,
  SI_1783, SI_816, SI_1282, SI_1516, SI_202, SI_555 and SI_2144. There are at most two batches;
  after that, escalate to the lead reviewer.
- **Images.** Download the images of the qualifying chips only (`--kind images`).
- **Chip rule and alignment.** Apply the chip rule and `check_alignment`; a failure excludes the chip,
  and the exclusion is logged.
- **The stress set** is the qualifying chips that remain, in manifest order, at most 20.
- **The figure chip** is the chip of the stress set with the smallest median parcel area (all of a
  parcel's pixels). Ties go to the lowest file_id.
- **Size:** at most 20 masks (about 0.25 MB each, 5 MB) plus at most 20 images (7,883,905 bytes
  each, 157.7 MB), so **at most about 163 MB**.
- `scripts/stress_screen.py` (DRIVER) writes `results/stress/stress_set.json`, with each chip's
  screening outcome. It reads SI train masks (label-touch row R24). The list is pinned in
  `frozen.json`.

### 3.5 Multi-country row: **not done**
The long design's row runs the French-frozen arms on every non-French validation chip:
- AT 305, ES 128, LU 23, NL 163, SE 192 and SI 48, which is **859 chips**;
- (7,883,905 + about 250,000) bytes each, which is **about 6.99 GB**.

That exceeds the 5 GB cap on new downloads, so the row is not built and is listed in Section 19. A
capped variant is a call open to overrule (Section 20).

### 3.6 The test split (for the read only, after the GO)
`manifest.select(..., split="test", allow_test=True, reason=..., access_log=<root>/docs/
test-split-access.log)` gives 299 French test rows, minus the 3 excluded, which is **296 chips**:
images about 2.33 GB, masks about 74 MB. These are not in any download budget of this build. They
are fetched only under Section 12.

---

## 4. Feature (ADR 0009; WS 3 stands)
- `stack = features.ndvi_stack(chip)`: float64 (6, H, W). This is NDVI recomputed from B8 and B4,
  with NaN months filled per pixel by `np.interp` over `TIME_OFFSETS`. There is no temporal
  smoothing, and the shipped NDVI is never used by a method.
- `f6 = features.feature(stack, range(6))`: (H, W, 6), divided by √6. A1 and E1 use
  `feature(stack, [t])` or `stack[[t]]`.
- **Amean** uses `features.feature_mean(stack)`, which is `stack.mean(axis=0)[..., None]`: (H, W, 1),
  D = 1, so the √D divisor is 1.
- **No z-scoring and no StandardScaler anywhere on the scored path.** NDVI has one unit across all
  six dates. Per-date standardisation would inflate the low-variance March date and break the
  common threshold units of WS 3 (Section 7.4).

---

## 5. Tiers, gates, and how an unfinished tier is excluded

| Tier | Contents | In the sweep? |
|---|---|---|
| **1 Core** | A6, A1, Amean, C6, C6-LF, A6-LF, C6-LF-Esp, FG, FS; references PIXEL and ONE (T3 only); the chip rule; the label-touch file; extension; freeze; the full validation evaluation (Holm family, H1 machinery, block bootstrap, stratified analysis, sensitivity rows); the French stress, hero, label-ceiling and forest figures; the test-read scripts and their rehearsal | yes |
| **2 scikit-learn** | KM, GMM, KM-LF, GMM-LF (in the sweep); SKW (derived at evaluation); the PCA figure; the k-curve figure | yes |
| **3 Boundary-first** | Track B, E1 | yes |
| **4 Out of distribution** | SI stress-set screening (before the freeze); the stress row and figure (after the freeze) | no (evaluation only) |
| **W Demo** | export, Django, Leaflet | no (reads frozen outputs only) |

Rules:
- **T-a. One sweep, one extension, one freeze.** Every arm of every tier that is built passes
  through the same probe, the same sweep, the same single extension step and the same freeze.
  - Label-free rows run in the sweep and, by rule, are never extended (Section 10.4).
  - Derived arms (FG, FS, SKW) follow frozen A6.
  - No second sweep, no second extension and no second freeze exist.
- **T-b. Clean exclusion before the sweep (gate G2).** A tier enters whole or not at all.
  - It enters iff, at G2:
    - every arm in it has code;
    - its Section 16 tests pass in the venv;
    - the lead reviewer has reviewed its fixtures;
    - the probe can run it.
  - DRIVER writes `configs/grids-full.json`, whose `arms` list holds exactly the arms of the tiers
    that pass. The project lead records its sha256 in the worklog before the probe.
  - A tier that does not pass appears nowhere afterwards: not in the sweep, the extension, the
    freeze or any table. It is listed as "not done" in the worklog and in Section 19's report line.
  - Nothing can be bolted on after the sweep, because there is nothing to bolt onto.
  - **A cost cut is not a tier exclusion.** The cost rule (Section 11.3) removes the named arms
    only. If Tier 2 passed G2, SKW and the PCA figure stay even when KM and GMM are cut (neither
    needs them). `val-k-curves.png` and T10's k columns exist only if KM or GMM ran.
- **T-c. Tier 4** needs its code complete and `stress_set.json` written before the freeze (the list
  is pinned). If not, the stress row is not done; it is never added after the freeze.
- **T-d. A later tier never changes an earlier number.**
  - Each arm's selection reads only that arm's counts.
  - The bootstrap index matrices depend only on the sorted scored ids.
  - The Holm family is fixed to the three core contrasts. Every later-tier contrast is descriptive.
  - The cost rule (Section 11.3) and the extension cost cap (Section 10.4) remove later-tier work
    before any core grid value.
  - Each arm's counts are deterministic (fixed seeds, 1 thread), so running arms together changes
    no count.
  - Test D7 checks that A6's selection is bitwise identical with and without the later-tier arms in
    the registry.
- **T-e. The demo is independent.**
  - It is built now on a synthetic sample (Section 14.7).
  - Its real export runs only after the freeze, from frozen predictions.
  - It never feeds a number.

---

## 6. Arms

Every arm returns an **int32 (H, W) label raster with labels 1..n, sequential**
(`relabel_sequential(L, offset=1)[0]`; `assert L.min() >= 1`). Every arm partitions the whole chip,
and there is no field/non-field step (LD 6.1). Connectivity is 4-neighbour everywhere.

### 6.0 Master table
Configs = configurations searched before the extension. Free = free axes.

| Arm | Tier | What it is | Free parameters | Base grid | Configs | Free | Question the row answers |
|---|---|---|---|---|---|---|---|
| **A6** | 1 | Track A on six NDVI dates (D = 6) | N, m0, τ | 3 × 3 × 37 | 333 | 3 | designated method; H1 |
| **A1** | 1 | the same track and code on one date (D = 1) | month, N, m0, τ | 6 × 333 | 1,998 | 4 | H1 control: do six dates beat the best one? |
| **Amean** | 1 | the same track on the six-date mean NDVI (D = 1) | N, m0, τ | 333 | 333 | 3 | is A6's gain trajectory shape, or noise averaging? (row restored after reading R12's gate numbers, Section 6.4) |
| **C6** | 1 | CEWS-inspired edge voting + watershed on six dates | σ_c, q_hi, σ_g, k | 2 × 3 × 3 × 21 | 378 | 4 | fair published baseline |
| **C6-LF** | 1 | C6 at fixed constants (LD 4.2) | none | 1 cell of C6's grid | 0 | 0 | the baseline with zero selection |
| **A6-LF** | 1 | A6's grid, Espindola F, no mask | N, m0, τ | A6 base | 333 | 3 | what the validation labels bought (A6 − A6-LF) |
| **C6-LF-Esp** | 1 | C6's grid, Espindola F, no mask | σ_c, q_hi, σ_g, k | C6 base | 378 | 4 | label-free baseline; A6-LF's opponent |
| **FG** | 1 | regular grid at frozen A6's per-chip count | none | derived | 0 | 0 | does A6 beat a grid with the same count? |
| **FS** | 1 | frozen A6's SLIC, unmerged | none | derived | 0 | 0 | what does the Ward merge contribute? |
| **KM** | 2 | k-means on per-pixel six-date trajectories, no spatial term, 4-connected components, then a minimum mapping unit | k, a | {2..12} × {1, 4, 9, 16, 25, 49} | 66 | 2 | what SLIC + Ward buys over per-pixel clustering with a minimum mapping unit (A6 − KM) |
| **GMM** | 2 | Gaussian mixture (EM), initialised from KM's fit, the same pipeline | k, a | {2..12} × {1, 4, 9, 16, 25, 49} | 66 | 2 | the same, with an MLE model and soft clusters |
| **KM-LF** | 2 | KM with k by silhouette, a = 1, no mask | k | {2..12} | 11 | 1 | label-free k for KM |
| **GMM-LF** | 2 | GMM with k by summed BIC, a = 1, no mask | k | {2..12} | 11 | 1 | label-free k for GMM |
| **SKW** | 2 | scikit-learn connectivity-Ward on frozen A6's superpixel means, count-matched to A6 | none | derived | 0 | 0 | cross-check of the project's Ward merge; what pixel-count weighting changes |
| **B** | 3 | Track B: temporal dissimilarity surface + watershed, no SLIC | σ_g, k | 3 × 21 | 63 | 2 | dissimilarity surface vs per-date edge voting (B − C6); boundary-first vs region-first on one feature (A6 − B) |
| **E1** | 3 | C6's machinery on one date (LD's "C1") | month, σ_c, q_hi, σ_g, k | 6 × 378 | 2,268 | 5 | does the temporal gain hold in the edge family (C6 − E1)? |
| A6@base, C6@base, KM@base, GMM@base | as X | X at `params_base`: the labelled argmax over X-LF's search space (Section 9.4) | none | derived | 0 | 0 | like-for-like "what the labels bought" (X@base − X-LF); descriptive rows only |
| PIXEL, ONE | 1 | degenerate references, not arms | none | n/a | 0 | 0 | T3 rows only: how boundary F1 scores degenerate output |

### 6.1–6.3 Track A, C6 and the floors (WS 4.1–4.3)

<!-- VERBATIM build-spec-week.md lines 70-114 begin -->
### 4.1 Track A (`track_a.py`), LD 4.1 with these specifics
1. `r = f.max() − f.min()`. If `r == 0`, return `np.ones((H, W), int32)`.
2. `S = slic(f, n_segments=N, compactness=m0 / r, sigma=0, max_num_iter=10, convert2lab=False,
   enforce_connectivity=True, min_size_factor=0.5, max_size_factor=3, start_label=1, channel_axis=-1)`.
   An (H, W, 1) input works (measured).
3. `G = skimage.graph.RAG(S, connectivity=1)`. On every node set `n` (pixel count, float), `s` (D-vector
   feature sum, float64, from `np.bincount`) **and `labels = [u]`**. In scikit-image 0.20.0, RAG does
   not set `labels`, and without it `merge_hierarchical` raises `KeyError: 'labels'` (measured).
4. Edge weight = Ward increment `w(a,b) = n_a·n_b/(n_a+n_b) · ‖s_a/n_a − s_b/n_b‖²`.
5. `merge_hierarchical(S, G, thresh=np.inf, rag_copy=False, in_place_merge=True, merge_func,
   weight_func)`. `merge_func(g, src, dst)` appends `(src, dst, g[src][dst]['weight'])` and then adds
   src's n and s into dst. It runs before `merge_nodes`, so `weight_func(g, src, dst, nbr)` returns
   `{'weight': ward(dst, nbr)}` on the merged sums (0.20.0 source). The log has exactly
   `n_superpixels − 1` entries (assert).
6. **Replay** (LD 4.1 step 7). For threshold τ, k(τ) = the index of the first log entry with weight ≥ τ
   (the log length if none). Union-find the first k(τ) entries (src into dst), map S through the
   roots, relabel sequentially. Never filter by `weight < τ`: the sequence is not monotone. k(τ) does
   not decrease as τ rises, so an implementation may sweep the sorted τ incrementally.
- `n_segments = 6000` yields about 6,900 superpixels (measured: 6,901–6,956).

### 4.2 C6, CEWS-lite (`cews.py`)
This is a re-implementation of Watkins & van Niekerk's CEWS Steps 1–3 on six NDVI dates, with
scikit-image watershed. The label-dependent Step 4 (CART cropland) is omitted. It is always described
as "CEWS-inspired re-implementation", never "CEWS". Input: `stack` (6, H, W).
1. `E_t = canny(stack[t], sigma=σ_c, low_threshold=q_hi − 0.10, high_threshold=q_hi,
   use_quantiles=True)` for t = 0..5. `Q = mean_t E_t` (float64).
2. If `Q.max() == Q.min()`, return ones. Otherwise `Q01 = (Q − Q.min()) / (Q.max() − Q.min())`. This
   equals LD 4.2's z-score-then-rescale, and is written this way so rounding is fixed.
3. `Gs = scipy.ndimage.gaussian_filter(Q01, sigma=σ_g, radius=5)` (11 × 11 window). `s = Gs.std()`.
   If `s == 0`, return ones.
4. `h = k·s`. `markers = label(h_minima(Gs, h, footprint=generate_binary_structure(2, 1)),
   connectivity=1)`. If `markers.max() == 0`, return ones (one segment; LD 4.2 step 6).
5. `L = watershed(Gs, markers, connectivity=1, watershed_line=False)`, then relabel.
- k grid: `k = 2**(i/2)` for i = −14..6 (21 values). Measured on two val chips, from imagery only: the
  marker count reaches 1,218/1,425 at i = −16 and 775/907 at i = −8, with σ_c = 1, q_hi = 0.85,
  σ_g = 1. At i = 8 it is 0 (one segment), and ptp(Gs)/s was 4.1–8.7, so i = 6 (k = 8) is near the
  top. **C6 may not reach the ≥ 1,000 span bound. That is reported, not repaired (Section 6.3).**

### 4.3 Floors (`floors.py`), LD 4.3
- **FG:** `a = max(1, int(np.floor(np.sqrt(H*W / n) + 0.5)))`, where n = frozen A6's segment count on
  that chip. `label = (i // a) * ceil(W / a) + (j // a) + 1`. Edge blocks are truncated.
- **FS:** `relabel_sequential(S)[0]` with A6's frozen N* and m0*. No τ is involved.
- Wording rule (LD 4.3.b): if the paired CI of A6 − FG or A6 − FS (masked or unmasked) contains 0 or
  lies below it, write "A6 did not beat a <regular grid | unmerged SLIC> floor with the same segment
  count".
<!-- VERBATIM end -->

Notes on the verbatim block:
- FG and FS, and the floor wording rule, apply to the full arm set unchanged.
- C6's k grid stays `2**(i/2)`, i = −14..6, with the measured caveat that C6 may not reach the
  ≥ 1,000 span bound. In this spec, a span failure triggers the single extension instead of only
  being reported (Section 10.4).

### 6.4 A1 and Amean
- **A1:** Track A with identical code on `feature(stack, [t])`. Month t ∈ {0..5} (Mar..Aug) is
  selected jointly on validation. The gate's argmax date is never used (phase0-spec B8).
- **Amean:** Track A with identical code on `feature_mean(stack)`, over A6's grid (N, m0, τ).
  - A6 − Amean isolates trajectory shape from averaging.
  - Amean − A1 isolates averaging from one date.
  - Gate fact (selection data, oracle): Sep_NDVImean is 0.380–0.431 in the gate's size bins, against
    Sep_NDVI6 at 0.573–0.616 (`separability_v2.json` `by_size_bin`). That is why the row is restored.
    It is not a prediction of any score.
  - **Declared label touch (R12).** The week spec cut this row citing another gate number (ΔShape
    CI_low 0.171); this spec restores it citing the numbers above. Both decisions read R12's
    label-derived numbers, and with the row go the Holm contrasts A6 − Amean and Amean − A1
    (Section 9.4). T6's Amean row prints: "row cut (week) and restored (full) after reading the
    validation-label separability gate (R12)".

### 6.5 C6-LF (fixed, label-free)
- `segment_c6(stack, sigma_c=1.0, q_hi=0.90, sigma_g=2.0, k=1.0)`.
- Provenance: σ_c 1 is the scikit-image default; q_hi 0.90 (low 0.80) is the a-priori pair; σ_g 2.0
  is a priori; k = 1 is Watkins's height rule. The caption says "adopted unmodified from Watkins
  where Watkins states a value; the rest a priori; not validated for this imagery".
- This configuration is one cell of C6's grid (k = 2^0, i = 0), so the sweep already computes its
  counts. It costs nothing new.

### 6.6 E1, the single-date edge baseline (LD 4.4 "C1", renamed)
- `segment_c6(stack[[t]], σ_c, q_hi, σ_g, k)`.
- With a single date, Q is that date's Canny map (0/1). Then the WS 4.2 steps 2–5 apply unchanged:
  `c6_surface` already loops over `stack.shape[0]`.
- Free parameters: month t ∈ {0..5} plus C6's four axes and grids, so 6 × 378 = 2,268
  configurations. This is a budget comparable to A1's 1,998.
- Ties (Section 10.1): k descending, σ_c descending, σ_g descending, q_hi descending, then month
  ascending.

### 6.7 Track B, the boundary-first track (the original plan, LD 4.4)
Input: `f = feature(stack, range(6))` (H, W, 6). There is no SLIC anywhere. For one chip and one
(σ_g, k):
1. **Neighbour dissimilarity.**
   - `dr = ‖f[:, :-1] − f[:, 1:]‖₂` over the last axis, shape (H, W−1).
   - `dd = ‖f[:-1, :] − f[1:, :]‖₂`, shape (H−1, W).
2. **Boundary surface.** `Dis(x)` is the mean of the in-chip 4-neighbour dissimilarities of x:
   - `S = zeros(H, W)`; `S[:, :-1] += dr`; `S[:, 1:] += dr`; `S[:-1, :] += dd`; `S[1:, :] += dd`;
   - `C` counts the same contributions (2 at corners, 3 on edges, 4 inside);
   - `Dis = S / C`.
3. If `Dis.max() == Dis.min()`, return `np.ones((H, W), int32)`. Otherwise
   `Q01 = (Dis − Dis.min()) / (Dis.max() − Dis.min())`.
4. `Gs = scipy.ndimage.gaussian_filter(Q01, sigma=σ_g, radius=5)`.
5. Then exactly C6 steps 3–5 (WS 4.2), through `cews.c6_from_surface(Gs, k)`:
   - `s = Gs.std()`; if s == 0, return ones;
   - h = k·s; markers from `h_minima` with the 4-connected footprint, labelled with connectivity 1;
     if there are none, return ones;
   - `watershed(Gs, markers, connectivity=1, watershed_line=False)`; relabel.

Details:
- Free parameters: σ_g ∈ {1.0, 2.0, 3.0} and k = 2^(i/2), i = −14..6: 63 configurations over 2 axes.
- Span axis: k. Ties: k descending, then σ_g descending.
- Deterministic: no randomness anywhere.
- Purpose: B and C6 feed the same marker and watershed stage, so B − C6 isolates "temporal
  trajectory dissimilarity" from "per-date edge voting". A6 − B contrasts region-first with
  boundary-first on the same feature.
- B's smaller budget (63 configurations over 2 axes) is printed beside every B contrast.

### 6.8 KM and GMM, per-pixel clustering with no spatial term (Tier 2)
Per chip, `X = f.reshape(-1, 6)` with `f = feature(stack, range(6))`: (65,536 × 6) float64, C order.
There is no scaler; Section 7.4 gives the reason.
- **KM:** `sklearn.cluster.KMeans(n_clusters=k, init="k-means++", n_init=10, max_iter=300,
  tol=1e-4, algorithm="lloyd", random_state=20261201).fit(X)`. The cluster map is
  `C = labels_.reshape(H, W)`.
- **GMM, initialised from KM's fit** (equal initialisation effort: both arms start from the best of
  KM's 10 k-means++ runs; Section 21, item 1):
  - From KM's `labels_` at the same k: `n_j = bincount(labels_, minlength=k)` (assert all > 0),
    `weights_init = n_j / 65536`, `means_init[j] = X[labels_ == j].mean(axis=0)`,
    `cov_j = (X_j − mean_j).T @ (X_j − mean_j) / n_j + 1e-6·I₆`,
    `precisions_init = np.stack([np.linalg.inv(cov_j) for j in range(k)])`. These are the
    quantities `init_params="kmeans"` computes from a hard assignment (up to scikit-learn's
    `10·eps` in n_j), taken from KM's best-of-10 assignment instead of a fresh single k-means run.
  - `sklearn.mixture.GaussianMixture(n_components=k, covariance_type="full", tol=1e-3,
    reg_covar=1e-6, max_iter=100, n_init=1, init_params="random_from_data", weights_init=...,
    means_init=..., precisions_init=..., random_state=20261201).fit(X)`. With all three inits given,
    `init_params` only draws k pixel indices whose result is overwritten (scikit-learn 1.3.0
    `_initialize`), so the fit is fixed by KM's labels.
  - `C = predict(X).reshape(H, W)`.
  - Also record `bic(X)` (on all pixels of the chip) and `converged_`. A non-converged fit is still
    used, and its count is printed.
- **Components:** `L0 = skimage.measure.label(C + 1, connectivity=1, background=0)`, so values 1..k
  with no background, then relabel sequentially. The components are
  the 4-connected components of the cluster map (`skarms.cluster_components`).
- **Minimum mapping unit a** (pixels; a = 1 means no cleanup). `skarms.mmu_merge(L0, a)`:
  1. Build once: `area[l]` (pixel count) and `shared[(l, m)]`, the number of 4-neighbour pixel pairs
     with one pixel in l and one in m (l ≠ m), from the right and down neighbour pairs.
  2. Put every label in a min-heap keyed `(area, label)`.
  3. Pop the smallest live entry (skip stale entries whose area changed or whose label is dead). If
     its area ≥ a, or only one live label remains, stop.
  4. Merge it into the neighbour m with the largest `shared[(l, m)]`; ties go to the lowest m. The
     neighbour keeps its label m. `area[m] += area[l]`; for each other neighbour n of l,
     `shared[(m, n)] += shared[(l, n)]`; delete l; push `(area[m], m)`. Go to 3.
  5. Map L0 through the merges and relabel sequentially (`relabel_sequential(..., offset=1)`).
  - The run for a larger a continues the run for a smaller a (the pop order does not depend on a;
    only the stopping point does), so one pass per (chip, k) yields all six a values in ascending
    order. Test K9 proves that equality against independent runs.
- **Grid.** k ∈ {2, 3, …, 12}, a ∈ {1, 4, 9, 16, 25, 49}: 66 configurations over 2 axes, one (k, a)
  per arm, not per chip. Ties (Section 10.1): smaller median `n_pred_total`, then a ascending, then
  k ascending. Span axis: k.
- **Measured span failure** (reviewer, image only, FR_11390, a = 1): KM gives 475 components at
  k = 2 and 10,224 at k = 12; GMM (with its former single init) gives 1,256 to 9,717. No k is
  expected to reach a median of ≤ 10 segments. The span check (Section 10.3) prints this as
  "span-limited (no k reaches ≤ 10 segments)". k's low side is bounded (k = 2 is the smallest
  clustering), so it is never extended.
- **Row question and caption:** "what SLIC + Ward buys over per-pixel clustering with a minimum
  mapping unit". Pre-registered failure mode: adjacent same-crop parcels fuse into one component,
  and larger k produces speckle that a removes only in part.
- **Determinism:** fixed `random_state`, 1 thread, pinned versions; `mmu_merge` has no randomness.

### 6.9 SKW, scikit-learn connectivity-constrained Ward (Tier 2, derived, evaluation time)
Per scored chip, with frozen A6's (N\*, m0\*) and its final label raster L_A6 (n_A6 segments):
1. `S = track_a.superpixels(f6, N*, m0*)`, relabelled sequentially to 1..n_sp.
2. `Xsp[j] = mean of f6 over superpixel j+1` (`np.bincount`), shape (n_sp, 6).
3. `A = track_a.superpixel_adjacency(S)`: a CSR matrix (n_sp × n_sp), symmetric, 1 where two
   superpixels meet across a 4-neighbour pixel pair. This is the RAG's edge set.
4. If n_A6 ≥ n_sp, SKW = S. If n_A6 == 1, SKW = ones. Otherwise run
   `sklearn.cluster.AgglomerativeClustering(n_clusters=n_A6, metric="euclidean", linkage="ward",
   connectivity=A, compute_full_tree="auto").fit(Xsp)` and set `SKW = labels_[S − 1] + 1`, relabelled.
5. **Agreement reported** over scored chips, per chip and as mean and median:
   - VI (`sum(skimage.metrics.variation_of_information(L_A6, SKW, ignore_labels=()))`, log2, 0 = identical);
   - ARI (`sklearn.metrics.adjusted_rand_score(L_A6.ravel(), SKW.ravel())`, 1 = identical).
6. SKW is scored like an arm and enters the descriptive contrast A6 − SKW.

What it shows:
- scikit-learn's Ward counts each superpixel as one sample, because `fit` takes no `sample_weight`;
  the project's Ward weights by pixel count (WS 4.1 step 4).
- With superpixels of equal size the two are the same algorithm. Test K6 proves the partitions are
  identical at every k, so the project's merge is Ward as scikit-learn implements it.
- On real chips the agreement measures what pixel-count weighting changes.

### 6.10 Label-free rows

**A6-LF** (WS 6.2, VERBATIM). Overrides inside the block: "281 LF chips" reads "269 LF chips";
"written into `grids.json`" reads "written into `grids-full.json`"; "A6's grid" is A6's base grid.

<!-- VERBATIM build-spec-week.md lines 220-236 begin -->
### 6.2 A6-LF: Espindola F, maximised (LD 5.2.a, 5.2.c)
For each LF chip and each g of A6's grid, `select.espindola_terms(f6, labels)` gives:
- `V` = mean over the D = 6 dims of `Σ_s n_s·var_s,d / Σ_s n_s` (`np.var`, ddof = 0).
- `I` = mean over dims of Moran's I of the segment means μ_s,d, unweighted by area:
  `I_d = (n_seg / W) · Σ_{(a,b)∈E} 2·z_a·z_b / Σ_s z_s²`, with `z_s = μ_s,d − mean_s μ_s,d`,
  E = the unordered pairs of distinct labels that meet across a 4-neighbour pixel pair, and
  W = 2·|E|. A dim with `Σ z² == 0` gives I_d = 0.
- `n_seg < 2` is a degenerate cell: F = 0, and it is left out of that chip's min and max.

Per chip, over the non-degenerate g: `F_V = (V_max − V)/(V_max − V_min)` and
`F_I = (I_max − I)/(I_max − I_min)`. Each is 0 for every g when max == min. `F = F_V + F_I`. Choose
the g with the largest mean F, dividing by all 281 LF chips. Ties are broken as in 6.1, using
`round(F, 4)` and the median segment count over the LF set. **Edge fallback:** if the chosen τ is the
first or last of the grid, keep N and m0 and choose the interior τ_i with the smallest mean over LF
chips of `sum(variation_of_information(L(τ_{i−1}), L(τ_{i+1}), ignore_labels=()))`. Ties go to the
larger τ. This criterion is written into `grids.json` before any sweep. The Spearman correlation
between mean F(g) and val F1(g) over A6's grid is reported and never used.
<!-- VERBATIM end -->

**C6-LF-Esp.**
- Espindola F, exactly as for A6-LF: `select.espindola_terms(f6, labels)` with the same f6 (D = 6),
  4-neighbour pair adjacency, degenerate cells, per-chip normalisation, and the mean over all 269 LF
  chips.
- It covers C6's **base** grid (378), on the LF set, with no mask.
- Ties: round(F, 4), then the smaller LF median segment count, then C6's keys.
- **Edge fallback on k** (LD 5.2.c): if the chosen k is the first or last of the k grid, keep σ_c,
  q_hi and σ_g, and choose the interior k_i with the smallest mean over LF chips of
  `sum(variation_of_information(L(k_{i−1}), L(k_{i+1}), ignore_labels=()))`. Ties go to the larger k.

**KM-LF.**
- For each LF chip and each k, compute
  `sklearn.metrics.silhouette_score(X[idx], C.ravel()[idx], metric="euclidean")`.
- The pixel sample is `idx = np.random.default_rng(20261201).choice(65536, 5000, replace=False)`,
  drawn once and used for every chip and every k.
- The silhouette is computed on the **cluster assignments in feature space**, never on the connected
  components. It is NaN if fewer than 2 clusters occur among the 5,000.
- Average only over the chips whose silhouette is non-NaN at **every** k, so every k is averaged
  over the same chips; print the number of chips dropped. Choose the k that maximises that mean.
- Ties: k ascending. An edge choice (k = 2 or 12) is flagged, never extended.
- KM-LF segments at a = 1 (no minimum mapping unit): a has no label-free criterion.

**GMM-LF.**
- For each LF chip and each k, take `bic(X)` on all 65,536 pixels.
- Choose `argmin_k Σ_chips BIC`. Ties: k ascending. An edge choice is flagged. GMM-LF segments at
  a = 1.
- **Pre-registered:** an edge choice is expected to be possible for both criteria (silhouette may
  favour small k; summed BIC over 65,536 pixels per chip may keep falling to k = 12). It is flagged
  and kept, never replaced.

**The criteria are frozen** in `grids-full.json` before any sweep (LD 5.2.e). Each is reported with
its Spearman correlation against the arm's val F1 over the base grid (for KM and GMM, at a = 1). The
correlation is never used. Each label-free row selects on its arm's **base grid only**, never on the
extended grid, because the extended grid was chosen by reading labels.

**Where the label-free inputs live.** In phase 1 of each worker, before `io.load_mask` is called for
that chip, the worker writes every label-free criterion to `results/val-full/sweep/LF/<arm>/<fid>.npz`
(`<arm>` ∈ {A6LF, C6LFEsp, KMLF, GMMLF}): Espindola V, I and n_seg per configuration; silhouette per
k; BIC and `converged_` per k. These values are never written into a counts npz or a `.nc` file.
`select_lf.py` reads only `sweep/LF/`, the LF ids of `configs/chipsets.json`, and chip images under
`data/raw/` (for the VI edge fallbacks). It installs two guards at start:
- an audit hook (`sys.addaudithook` on the `open` event) that refuses any path under
  `results/val-full/sweep/` outside `sweep/LF/`, any mask path (`masks/` or `*_S2label_*`; tifffile
  and `np.load` open through Python, so the event fires), and any `mask_preflight*.json`;
- a wrapper around `h5py.File` that refuses any `*.nc` or `*.h5` path under `results/`. It is needed
  because h5py opens files in C and raises **no** `open` audit event (checked 2026-12-01 in the venv:
  `h5py.File` and `xr.open_dataarray(engine="h5netcdf")` produced none). Chip images under
  `data/raw/` stay readable.

Test D17 runs it on synthetic files and asserts the imports, that each forbidden path raises
through the guard that covers it, and that a chip image opens.

### 6.11 PIXEL and ONE
- PIXEL is one segment per pixel. ONE is one segment per chip.
- They are generated in the scoring step, never stored as predictions, and are scored only in T3 as
  "degenerate reference, not an arm".
- They enter no contrast.

### 6.12 Dropped, with the arm that already answers the question

| Dropped | Why |
|---|---|
| B-vote (LD 4.4) | Its question, "per-date votes of dissimilarity", sits between B (dissimilarity, no vote) and C6 (per-date edge votes). B − C6 already answers dissimilarity against voting. |
| Multi-country row | Does not fit 5 GB (Section 3.5). |
| 24-band reflectance feature, frozen z-scaling, frozen-space gate | Overridden by the NDVI ruling (ADR 0009). |
| `rag_boundary` hybrid, felzenszwalb/quickshift, DBSCAN, normalised cuts, DTW/correlation distance, temporal-CV channel, upsampling, SAM/FTW rows, surrogate tree, supervised upper bound | LD 4.5 reasons stand. The supervised upper bound contradicts "training-free". |
| A per-pixel structured Ward (scikit-learn Ward on 65,536 pixels) | SKW answers the "is it Ward?" question at superpixel level for a fraction of the cost. |

---

## 7. scikit-learn: each real use and what it shows
research note 07 is the test: a use must produce a real row or a real figure.

1. **KM and GMM arms** (6.8): scored rows. A6 − KM and A6 − GMM show what SLIC + Ward buys over
   per-pixel clustering with a minimum mapping unit. This covers the k-means and MLE/EM bullets of
   the outline and Lecture04 s9.
2. **Choosing k with labels and without** (6.8, 6.10). The figure `val-k-curves.png` plots, against
   k:
   - validation F1 for KM and GMM;
   - KM's mean silhouette (Lecture04 s18–19);
   - GMM's summed BIC.

   The labelled argmax and the label-free choice are marked. Rows KM − KM-LF and GMM − GMM-LF are
   "what the labels bought" for clustering.
3. **SKW cross-check** (6.9). Test K6 proves the project's Ward merge equals scikit-learn's at equal
   superpixel sizes. The real-chip agreement (VI, ARI) and the A6 − SKW row show what pixel-count
   weighting changes (Lecture04 s15: Ward = smallest WCSS increase).
4. **PCA of the six-date stack, an analysis figure** (`val-pca.png`; never in the scored path):
   - **Sample:** per LF chip, the same 750 pixel indices
     `np.random.default_rng(20261201).choice(65536, 750, replace=False)`, giving 269 × 750 = 201,750
     rows of raw six-date NDVI.
   - **Fit:** `sklearn.decomposition.PCA(n_components=6, svd_solver="full", whiten=False)`. The fit is
     deterministic.
   - **Sign rule:** each component is flipped so that its largest-|loading| entry is positive.
   - **Panels:**
     - (a) `explained_variance_ratio_`;
     - (b) loadings against month (Mar..Aug) for PC1–PC3;
     - (c) PC1, PC2 and PC3 score maps of the first `val-examples` chip.
   - **Reading:** PC1 is expected to read as mean greenness and PC2 as an early-against-late
     contrast. Whatever the panels show is printed as measured.
   - Imagery only, no mask. PCA feeds no arm (LD 3.3.e).
5. **Metrics:** `silhouette_score` (KM-LF), `adjusted_rand_score` (SKW agreement), and
   `GaussianMixture.bic` (GMM-LF).
6. **Scaling, decided:** no `StandardScaler` for KM, GMM or PCA.
   - NDVI has one unit on all six dates. z-scoring each date would give the near-constant March date
     the same weight as the June–August dates that carry the contrast (gate: dT > 0), and would break
     the common threshold units shared with A6.
   - The /√6 on X is a uniform scale. It does not change the KMeans partition. For GMM it changes
     only `reg_covar`'s relative size, which is negligible: NDVI variance is about 0.03/6, against
     1e-6.
   - The report's syllabus table cites this decision against Lecture06 (normalisation and
     standardisation) as a deliberate "not needed, and why".

Not used, deliberately: decision trees, random forests, DBSCAN, association rules, L1/L2, GD/SGD
(LD Section 9 "NOT USED" rows stand).

---

## 8. xarray: where it earns its place, and where it is deliberately not used

**Used** (module `src/fieldseg/xlayer.py`, owner SEG):
1. **Labelled chips.** `chip_dataset(chip, stack=None) -> xr.Dataset`:
   - dims `time` (6), `y` (256), `x` (256), plus `band` for reflectance;
   - coords: `time` = datetime64 from `io.DATES`; `time_offset_days` = `io.TIME_OFFSETS`; `x`, `y` =
     `chip.x`, `chip.y` (EPSG:3035 pixel centres, m);
   - variables `refl` (time, band, y, x) float32 and `ndvi` (time, y, x) float64, which is
     `features.ndvi_stack(chip)`;
   - attrs `crs_wkt`, `epsg = 3035`, `file_id`.

   It is built from the guarded `io.Chip`, never by a second file reader. It is used by:
   - the figures: dates on axes, the NDVI small multiples, the PCA sample;
   - the export: the coordinates give the affine transform, the CRS comes from the attrs, and the
     month labels name the PNGs and the time slider;
   - Amean's figure panel: `ds.ndvi.mean("time")`.
2. **Sweep results as labelled datasets.** One DataArray per arm.
   - Dims: `chip`, then the arm's parameter axes in enumeration order, then
     `count = [TP, FP_masked, FP_unmasked, FN, n_pred_total]`. For example, A1 has
     (chip, month, N, m0, tau, count).
   - Built by `counts_dataset` and saved as `results/val-full/sweep/<arm>.nc`
     (`to_netcdf(engine="h5netcdf")`).
   - Counts are **int64** and never NaN. Every reduction passes `skipna=False`
     (`da.sum("chip", skipna=False)`, `median(..., skipna=False)`), because xarray's default skips
     NaN and would turn a missing cell into a smaller count silently.
   - Operations on it:
     - pooled F1 = `pooled_f1(da.sum("chip", skipna=False))`. `xlayer.pooled_f1` builds the summed
       counts into the dict form and calls `aggregate.METRICS["F1_masked"]` (or `"F1_unmasked"`);
       it never re-implements the formula. Test X5 checks bitwise agreement with
       `aggregate.METRICS` on seeded counts;
     - median counts = `da.sel(count="n_pred_total").median("chip", skipna=False)`;
     - the span check;
     - edge detection (is the argmax coordinate the first or last of its dim);
     - the sensitivity figures (`f1.isel(N=…, m0=…)`).
   - **Assembly of the effective grid** (`xlayer.assemble_effective`). The effective coordinates of
     each axis are read from `grids-full-ext.json` (sorted ascending, exactly the JSON floats). An
     int64 array of the effective shape is allocated with a sentinel of −1. Each configuration of the
     base sweep and of the extension sweep is placed by **integer position**, through a map from the
     configuration's tuple of per-axis **indices** into the effective axes (each value's index is
     found by position in the JSON list it came from, never by float equality). After filling, the
     code asserts that no cell holds −1 and that no cell was filled twice. `xr.concat`, `sortby`
     and float-label alignment are never used. Test X4 checks it.
   - The argmax with ties is computed on the stacked `config` dimension with WS 6.1's rules.
     Coordinates are always indexed by position (`isel`), never by float equality.
   - xarray 2024.6.0 has no DataTree, so there is one file per arm.
3. **Per-label trajectory summaries.** `label_trajectories(stack, labels) -> DataArray(label, time)`
   gives the mean NDVI per label per month, through `DataArray.groupby` on the label raster. It is
   used by the export (each polygon's `ndvi_mean` property) and by the hero figure.

**Deliberately not used:**
- in `io.load_chip`, which stays the only reader of chip files. Its guards (C1–C6, the time axis,
  NDVI agreement) are the loader authority (LD 3.2.b). A second reader (`xr.open_dataset`) would be
  a second, unguarded authority;
- inside sweep workers' per-configuration loops (segmentation, `score_chip`, Espindola), which take
  numpy arrays, are tested and hashed, and run 5,505 labellings per scored chip;
- in `metrics.py` and the bootstrap: 10,000 × 255 integer-indexed sums, where labels add nothing;
- in the scikit-learn arms, which take arrays;
- in the Django request path.

**Equality tests, required wherever an xarray path replaces a numpy path:**
- X1: `chip_dataset(...).ndvi` equals `features.ndvi_stack` exactly;
- X2: `label_trajectories` equals `np.bincount` means;
- X4: seeded int64 counts on a 3-chip × 3 × 4 × 43 effective grid (Track A shape after an m0 and a
  τ extension: two axes extended, so the new configurations form an L-shaped set), split into the
  base part (3 × 3 × 37) and the extension part, reassembled by `assemble_effective`: equal to the
  directly built array, bitwise, with identical coordinates; removing one extension configuration
  makes it raise;
- X5: `xlayer.pooled_f1` equals `aggregate.METRICS` on the same summed counts, bitwise;
- D6: selection over xarray equals the numpy selection, in the chosen index and the bitwise F1
  vector, on the base grid and on an assembled effective grid.

---

## 9. Evaluation

### 9.1 Metric definitions: WS 5, unchanged (VERBATIM)
Overrides inside the block:
- the scored set is the 255 chips of Section 3.3 (WS 5.5's "n = 265" reads "n = 255");
- the bootstrap matrix is saved at `results/val-full/boot_idx.npy`;
- on test, the chip-rule exclusion in 5.1 step 1 is the Section 3.2 rule.

<!-- VERBATIM build-spec-week.md lines 116-207 begin -->
## 5. Evaluation (ADRs 0010, 0011). Raster space only, no polygon library.

Inputs: `pred` (int, H × W, a full partition), `extent` (bool), `field_id` (int). Reference
`R = where(extent, field_id, 0)`. **Each nonzero R value is one reference parcel, even when it is
multipart** (LD 7.10.a). Areas are pixel counts (EPSG:3035, 1 px = 100 m² exactly).

### 5.1 Scoring area (applied per chip, in this order; LD 7.2)
1. **Chip eligibility:** the chip is in the scored set (Section 2), so it is not empty and not
   excluded. On test, add: not guard-failed and not unusable (exclude-and-log). Eligibility is the
   same for every arm, so arms stay paired. `score_chip` raises `EmptyReferenceError` if `extent` has
   no pixel.
2. **Frame flag:** an object (parcel or segment) is frame-touching if any of its pixels is in row 0,
   row H−1, column 0 or column W−1.
3. **Matching:** contingency of (R ≠ 0, P). Matched iff IoU > 0.5 strictly. In integers:
   `3·|r∩p| > |r| + |p|`. |p| is unclipped (the whole segment, outside extent and frame included).
   Uniqueness (Kirillov Theorem 1) is asserted per chip.
4. **Eligible prediction:** `2·|p ∩ extent| > |p|` (φ > 0.5). A matched p is always eligible.
5. **Classification, frame rule first:** a matched pair with r frame-touching is excluded; otherwise it
   is a TP, whatever p's flag. An unmatched r is excluded if frame-touching, otherwise FN. An unmatched
   p is excluded if frame-touching. Otherwise, masked mode: FP if eligible, **void** if not. Unmasked
   mode: FP.
6. `frame_rule=False` (fixtures only) treats no object as frame-touching.

### 5.2 Headline (one number)
**Micro object F1 at IoU > 0.5, masked:** `F1 = 2·TP / (2·TP + FP_masked + FN)`, summed over chips.
1 is perfect. It is always printed with TP, FP_masked and FN, and with unmasked F1 beside it.
Citations: matching and micro aggregation follow the FTW code at commit `eba8740` (strict > 0.5).
Uniqueness: Kirillov et al. 2019, Theorem 1. Void rule: Kirillov et al. 2019, rule (2), with void =
outside the extent, threshold 0.5. FTW's `get_object_level_metrics` is not called: it fuses adjacent
parcels.

### 5.3 Field-level set (all micro, pooled over chips)
| Metric | Formula | Perfect | Source |
|---|---|---|---|
| Object P, R, F1 (masked; unmasked) | P = TP/(TP+FP), R = TP/(TP+FN), F1 as 5.2 | 1 | FTW `eba8740`; Kirillov 2019 |
| OS | `1 − Σ_r |r∩p*(r)| / Σ_r |r|` | 0 | Persello & Bruzzone 2010 (Y′); segmetric `59501ce` |
| US | `1 − Σ_r |r∩p*(r)| / Σ_r |p*(r)|` (|p*| unclipped) | 0 | same |
| SQ | mean IoU over TP pairs; never shown without TP/FP/FN | 1 | Kirillov 2019 |
| Count ratio | `(TP + FP_masked) / (TP + FN)`, pooled and per-chip median | 1 | descriptive; departs from LD 7.5.4 (see below) |
| Recall per size bin | `TP_b / n_b` | 1 | LD 7.13 |

- Count ratio departs from LD 7.5.4: its numerator also counts a frame-touching p matched to an inner r
  (a TP), so it derives exactly from the tuple. The per-chip median skips chips with TP + FN = 0.
- OS and US sum over scored reference parcels: those not frame-excluded, so TP + FN of them.
  `p*(r) = argmax_p |r∩p|`, ties to the smallest label after `relabel_sequential(P)`. Every table
  prints "OS, US: 0 = perfect; formula 1 − overlap/area".
- **Size bins** by the parcel's full area (all pixels of the ID): XS < 50 px (< 0.5 ha), S 50–199,
  M 200–999, L ≥ 1000. Scored parcels only.
- Sensitivity row: **macro** object F1 (the per-chip mean), skipping chips with a zero denominator, with
  the count of skipped chips printed.

### 5.4 Pixel-level set: boundary P, R, F1 (LD 7.4, 7.6)
- Boundary raster for any label image L: `B[i,j] = L[i,j] ≠ L[i,j+1] or L[i,j] ≠ L[i+1,j]` (right
  and down neighbours only; never past the edge). The same function is applied to R and to P. The
  shipped `boundary` layer and `find_boundaries` are not used.
- `EDT_R = distance_transform_edt(~B_R)`, or `+inf` everywhere if B_R is empty. The same for EDT_P.
- Counted pixels: `B & (i ≥ d) & (i < H−d) & (j ≥ d) & (j < W−d)`.
- Masked precision domain: `distance_transform_edt(~extent) ≤ d`. Predicted boundary pixels outside
  it are void.
- `BP = |{z ∈ B_P,counted[∩ domain] : EDT_R(z) ≤ d}| / |B_P,counted[∩ domain]|` (masked; unmasked).
  `BR = |{z ∈ B_R,counted : EDT_P(z) ≤ d}| / |B_R,counted|`. `BF = 2·BP·BR/(BP+BR)`. 1 is perfect.
- **d = 2 px is primary**, as `≤ 2.0` (a stated departure from Csurka's strict `<`). d = 1 and 3 are
  reported. Sources: Csurka, Larlus & Perronnin, BMVC 2013 (definition); Persello et al., RSE 2019
  (tolerance from resolution); ESA Sentinel-2 L1C Data Quality Report (registration ~1 px). Never
  "boundary F1 as used by Waldner & Diakogiannis".

### 5.5 Per-chip tuple, aggregation, CI (LD 7.12 a–c)
- Store numerators and denominators, never ratios. Keys: `TP, FP_masked, FP_unmasked, FN, n_void,
  n_pred_total, n_ref_frame_excl, n_pred_frame_excl, sum_iou_tp, os_num, os_den, us_den,
  TP_XS, TP_S, TP_M, TP_L, n_XS, n_S, n_M, n_L`, and for d in {1, 2, 3}:
  `bp_num_m_d, bp_den_m_d, bp_num_u_d, bp_den_u_d, br_num_d, br_den_d`. The counts-only fast path
  (sweeps) returns `TP, FP_masked, FP_unmasked, FN, n_pred_total` with identical values.
- **Chip bootstrap:** `chips = sorted(scored file_ids)`, n = 265. `idx = np.random.default_rng(20261201)
  .integers(0, n, size=(10000, n))`, drawn once per split, saved to `results/val/boot_idx.npy`, and
  reused for every arm, metric, bin and contrast. Each replicate re-pools the sums of its rows (with
  multiplicity). `CI = np.percentile(stat, [2.5, 97.5], method="linear")`. The point estimate comes
  from the full sample.
- **Paired Δ:** the same `idx` rows for both arms, and the CI is on the difference. Two separate CIs
  are never compared by eye.
- A ratio with denominator 0 is NaN. NaN replicates are dropped from that statistic, and the count is
  printed beside it. No Wilcoxon test.

### 5.6 The C1 statement: printed verbatim under every field-level table and figure
> **Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle):** with six NDVI
> dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than
> within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin
> (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%,
> 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is
> expected. The gate bins are not this table's XS/S/M/L bins.

Source: `results/phase0/separability_v2.json` (`primary`, `by_size_bin`). Under-segmentation shows as
high US and a count ratio below 1. Neither is a defect of the evaluation.
<!-- VERBATIM end -->

### 9.2 Additions to the metric set (restored from LD; definitions only, all raster space)
1. **Unweighted OS/US** (LD 7.5.2 sensitivity row).
   - New tuple keys: `sum_os_r`, the sum over scored parcels of `1 − |r∩p*(r)|/|r|`, and `sum_us_r`,
     the sum of `1 − |r∩p*(r)|/|p*(r)|`.
   - Metrics: `OS_unweighted = sum_os_r / (TP + FN)` and `US_unweighted = sum_us_r / (TP + FN)`.
     0 is perfect.
2. **S-empty** (LD 7.9.a): for every arm, unmasked object P and F1 with the empty LF chips included.
   - On those chips every non-frame-touching segment is an FP: `metrics.score_empty(pred)` returns
     `FP_unmasked_empty` and `n_pred_empty`.
   - On validation, the empty chips are the 13 empty masks of the LF set; FR_16124 is not empty and
     stays excluded.
3. **Frame-off** (LD 7.8): H1's Δ, masked and unmasked, recomputed with `score_chip(...,
   frame_rule=False, counts_only=True)`. It never changes the declared verdict.
4. **Multipart-split** (LD 7.10.a, sensitivity row).
   - `metrics.split_multipart(field_id, extent)` gives every 4-connected component of each ID its own
     new ID: sequential, IDs ascending, components in `scipy.ndimage.label` raster order.
   - Every frozen arm is rescored against it, and T1's F1 (masked and unmasked) is reported beside the
     primary.
5. **Unmasked-objective row** (LD 2.2.b). For every tuned arm, the argmax of the unmasked validation
   objective over its effective grid is reported with its masked and unmasked val F1. It is never
   used for selection.
6. **Macro F1** (WS 5.3): kept.
7. **Block bootstrap** (LD 7.12.d).
   - Chips a and b are linked iff `Gap(a,b) = max(|cx_a − cx_b|, |cy_a − cy_b|) − 2560 ≤ 2560` metres
     (chip centres from Section 3.3).
   - Clusters are the connected components, sorted by smallest file_id.
   - `cidx = np.random.default_rng(20261202).integers(0, n_clusters, size=(10000, n_clusters))`.
   - A replicate takes every chip of every drawn cluster, with multiplicity. The replicate sums are
     the per-cluster sums indexed by `cidx` and summed.
   - The percentile, NaN and pairing rules are those of WS 5.5.
   - On validation the clusters come from the 255 scored val chips (`results/val-full/block_cidx.npy`);
     on test, from the scored test chips.

### 9.3 H1 and the declared verdict (LD 2.2, 2.2.a–c, 2.5; computed on test only)
- **H1:** holding the track, the per-date feature, the selection rule and the scoring fixed, six
  NDVI dates delineate French fields better than the best single date.
- **Primary test:** the paired 95% CI of Δ = F1(A6) − F1(A1). There are four computations:
  1. masked, tile bootstrap;
  2. unmasked, tile bootstrap;
  3. masked, block bootstrap;
  4. unmasked, block bootstrap.

  Each gives **SUPPORTED** if CI_low > 0, **NULL** if the CI contains 0 (0 included), and
  **REVERSED** if CI_high < 0.
- **The declared verdict is the least favourable of the four** (SUPPORTED > NULL > REVERSED). All
  four are printed beside it.
- The NULL and REVERSED sentences of LD 2.5 are used verbatim. No secondary metric qualifies the
  verdict (LD 2.2.c).
- If the masked and unmasked verdicts differ, the first screen says "the verdict depends on the
  evaluation mask" (LD 2.2.b).
- **On validation** the same four CIs are computed in T4 under the heading "validation: four H1
  computations, selection numbers; no verdict". The `outcome` fields are `null`.

### 9.4 Secondary contrasts
- **Holm family S** (core, fixed now; LD 2.3): A6 − Amean, Amean − A1 and A6 − C6, in masked object
  F1. Its caption says: "the Amean row, and with it A6 − Amean and Amean − A1, was cut (week spec)
  and restored (this spec) after reading the validation-label separability gate (R12)".
  - Per contrast: the paired 95% CI, the 1 − 0.05/3 percentile CI, the raw p
    (`p = min(1, 2·min(mean(Δ* ≤ 0), mean(Δ* ≥ 0)))` over the non-NaN replicates of the shared `idx`),
    and the Holm-adjusted p. Holm: sort ascending; adjusted p_(i) = max over k ≤ i of
    min(1, (3 − k + 1)·p_(k)).
  - A contrast "excludes 0 after Holm" iff its adjusted p < 0.05.
  - The unmasked counterparts are printed beside it. Any reading uses the less favourable to A6.
  - The LD 2.3 reading table is used verbatim, and "indistinguishable" never means "equal".
  - LD 2.3.b applies: the baseline may win, and the wording is fixed.
- **Descriptive** (95% paired CI, masked and unmasked; outside every family; captioned "descriptive,
  no multiplicity correction"):
  - Tier 1: A6 − A6-LF (what the validation labels bought); C6 − C6-LF-Esp; A6-LF − C6-LF-Esp (the
    fully label-free comparison); A6-LF − C6-LF; A6 − FG and A6 − FS (with the WS 4.3 floor
    wording).
  - Tier 2: A6 − KM; A6 − GMM; KM − KM-LF; GMM − GMM-LF; A6 − SKW.
  - Tier 3: B − C6; A6 − B; C6 − E1.
  - A contrast of a tier that is not built does not exist. `contrasts.descriptive_pairs(arms_built)`
    returns the pairs above, in this order, whose two arms are both in `arms_built`.
- **Like-for-like rows for "what the labels bought".** For each contrast X − X-LF where X is val-tuned
  and may have been extended (A6 − A6-LF, C6 − C6-LF-Esp, KM − KM-LF, GMM − GMM-LF), two rows are
  printed:
  - "X@base − X-LF": X at `params_base`, the labelled argmax (Section 10.1 objective and ties) over
    **exactly X-LF's search space**: for A6 and C6, the base grid (this equals the pass-1 argmax in
    `selection_pass1.json`); for KM and GMM, k ∈ {2..12} at a = 1, from the base counts. It is
    frozen as the derived arm `X@base` (Sections 6.0, 10.5). This is the like-for-like row: both
    sides searched the same configurations, one with labels and one without;
  - "X − X-LF", captioned "includes the label-triggered extension" (and, for KM and GMM, "and the
    label-selected a").
  - If `params_base` equals X's final choice, `X@base` is X and the first row says "choice unchanged
    by the extension".
- **Budget notes.** `contrasts.budget_note(frozen, a, b)` generates, for **every** contrast (H1, the
  Holm family including Amean − A1, and every descriptive pair including A6-LF − C6-LF-Esp and
  KM − GMM), the line "a: <configs_searched_effective> configs over <len(free_axes)> free axes
  (<free_axes>); b: …", from `frozen.json`. A6 also got design work that C6 did not (m0/r, √D); that
  sentence is printed beside every A6 − C6-family contrast. Any under-search or cost-cut flag from
  Section 10.4 is printed too.

### 9.5 Stratified analysis (LD 2.5.a, adapted to NDVI; always EXPLORATORY)
1. **Neighbours.** Scored reference parcels r and s are neighbours iff they are adjacent under
   phase0-spec B3 (`strata.adjacency`, equal to the gate's `adjacency`), computed on the chip's full
   `field_id` raster. Every scored, non-frame parcel takes part, and B3's qualification rules are not
   applied.
2. **Contrast.** For each scored parcel r: `min over scored neighbours s of |μ_r − μ_s|`, where μ is
   the mean NDVI over all of the parcel's extent pixels **in A1's frozen month**. With D = 1, ‖·‖/√1
   is the absolute difference. A parcel with no scored neighbour has no contrast; it is left out and
   counted.
3. **Tertiles.** `cuts = np.quantile(contrast, [1/3, 2/3], method="linear")` over every scored parcel
   with a contrast, pooled over the split's chips, computed once per split.
   `bin = np.digitize(contrast, cuts, right=True)`.
4. **Statistic.** Per tertile, Δrecall = recall(A6) − recall(A1), from pooled TP over pooled parcel
   count in the tertile. The CI uses the shared `idx`, with chips resampled and the cuts fixed.
5. **Holm** across the three tertiles. A pattern is described only if the lowest-contrast tertile's
   adjusted p is < 0.05; otherwise the text says "no tertile shows a distinguishable difference".

It never qualifies H1 and never appears on the README's first screen. It uses the per-parcel cache
`results/<split>/per_parcel.npz`, which holds per parcel: chip index, field_id, area, frame flag,
size bin, contrast, tertile, and the matched flag for A6 and for A1.

### 9.6 Stress-set row (Tier 4; LD 8.1.b)
- After the freeze, `scripts/evaluate_stress.py` (DRIVER) runs every frozen arm, with **French-frozen
  parameters** and no re-selection, on the stress set of Section 3.4.
- It writes one row group titled **"out-of-distribution, fragmented, Slovenian train chips,
  French-frozen, never used for selection"**: masked and unmasked object F1, OS, US, BF at 2 px and
  per-bin recall, each with a tile-bootstrap CI over the stress chips
  (`default_rng(20261201).integers(0, n, size=(10000, n))`, saved at `results/stress/boot_idx.npy`),
  and the chip count.
- The figure `stress-si.png` shows the figure chip:
  - true colour and NDVI;
  - frozen A6's prediction;
  - predicted and reference boundaries overlaid;
  - the count ratio;
  - histograms of reference and predicted segment areas with the size-bin edges marked.

  Caption: "parameters frozen on France; out-of-distribution; scores in the stress table".
- The French validation stress figure (WS 8.2 item 5, fixed rule) is kept in Tier 1.

### 9.7 What is computed on validation now, and what only in the test read
The last column is what `report.comparable_keys(tables)` returns: exactly the items marked
"yes | yes" in the validation and test columns (T6 included). `tables.json` is a dict whose top-level
keys are the item ids below, and nothing else: `build_tables` raises on any other key, so this
inventory stays complete. `check_rehearsal` compares the comparable keys only (Section 12.4).
Mapping to the tables of Section 13.1: T4 = `h1_four` + `holm` + `descriptive`; T8 = `sensitivity`
+ `unmasked_objective`; T9 = `strata`; T10 = `k_curves` + `skw_agreement`; T1, T2, T3, T5, T6 and
T7 are their own ids.

| Item id | Item | Validation (after the freeze, selection numbers) | Test read | Compared in the rehearsal |
|---|---|---|---|---|
| `T1`, `T2`, `T3`, `T5` | tables, all metric families, CIs | yes | yes | yes |
| `h1_four` | four H1 computations (tile and block, masked and unmasked) | yes, `outcome: null` | yes, with the **declared verdict** | yes (the rehearsal uses validation wording, so `outcome` is null on both sides) |
| `holm` | Holm family S and the reading table | yes, captioned "parameters selected on these chips; CIs optimistic" | yes, the reported reading | yes |
| `descriptive` | descriptive contrasts, like-for-like rows, budget notes | yes | yes | yes |
| `strata` | stratified analysis (EXPLORATORY) | yes | yes | yes |
| `sensitivity` | macro, unweighted OS/US, S-empty, frame-off, multipart-split | yes | yes | yes (S-empty: both sides find the 13 empty LF chips) |
| `block` | block-bootstrap clusters | val chips | test chips, plus the cluster count and the largest cluster | yes (both on val chips) |
| `skw_agreement` | SKW VI and ARI (Tier 2) | yes | yes | yes |
| `T6` | how parameters were set (from `frozen.json`) | yes | yes | yes |
| `T7` | label-touch log | yes | yes | no: each row's performed/planned status depends on when the table was rendered |
| `k_curves` | KM and GMM F1(k, a), silhouette(k), BIC(k) (Tier 2) | yes | no | no: needs the sweep and `sweep/LF/` files |
| `unmasked_objective` | unmasked-objective argmax row | yes (selection-side) | no | no: needs the sweep files, which the test scripts never read |
| `spearman` | Spearman correlations of the label-free criteria | yes | no | no: same reason |
| `exposure` | val–test exposure (Gap ≤ 2,560 m; Gap ≤ 0) | no | yes | no: test only; not computed in rehearsal mode |
| `test_exclusions` | test empty count, guard exclusions, chip-rule exclusions | no | yes | no: test only; not computed in rehearsal mode |
| `val_test_drop` | val-to-test F1 drop per arm (LD 2.4) | no | yes | no: test only; not computed in rehearsal mode |
| `f6_panels` | F6 test panels (4 chips, `default_rng(20261201)` over sorted scored test ids) | no | yes | no: test only; not computed in rehearsal mode |
| `stress` | stress row (SI train) | yes, after the freeze, in `results/stress/` | no | no: a separate script and file |

The rehearsal of the test scripts itself must make `check.json` report `exact: true` over the compared
keys (Section 12.4).

---

## 10. Selection, the one extension, the freeze

### 10.1 One validation objective (WS 6.1, extended to every tuned arm)
- Every tuned arm (A6, A1, Amean, C6, E1, B, KM, GMM) maximises **pooled masked micro object F1 at
  IoU > 0.5 over the 255 scored chips**, jointly over its whole effective grid.
- **Tie set:** `round(F1, 4) == round(F1_max, 4)`. The first tiebreak is the smaller median
  `n_pred_total` over scored chips. Then:
  - Track A (A6, A1, Amean): N descending, τ descending, m0 descending, month ascending (A1 only);
  - C6 and E1: k descending, σ_c descending, σ_g descending, q_hi descending, month ascending (E1
    only);
  - B: k descending, σ_g descending;
  - KM and GMM: a ascending, then k ascending.
- **Plateau:** the configurations within 0.01 of the maximum are drawn in the sensitivity figures
  and never change the choice.
- No winner is declared between arms.

### 10.2 Label-free rows
Section 6.10. They are selected on base grids by `scripts/select_lf.py` (DRIVER), which reads only
`results/val-full/sweep/LF/`, the LF ids of `chipsets.json` and images, and opens no label file or
label-derived file (Section 6.10, "Where the label-free inputs live"; test D17). Output:
`results/val-full/lf_selection.json`.

### 10.3 Span check (reads `n_pred_total` only)
- For every tuned arm: the median of `n_pred_total` over the **255 scored chips**, per configuration.
  An arm passes if some configuration of its grid has a median ≥ 1,000, and some has one ≤ 10.
- The scored-set membership is label-derived (R11), so this check is part of R23, not label-free.
  (A1, Amean, E1 and B never run on the 14 LF-only chips, so an LF-set span is impossible for them.)
- It is computed on the base grid after the first sweep, and again on the effective grid after the
  extension.
- Output: `results/val-full/span.json`.

### 10.4 The one logged grid extension (ruling 2026-12-01; a declared label touch, R23)

**Provenance (declared).** The decision to allow one extension (R23) was made after a reviewer had
read the superseded rehearsal's selected parameters and edge flags (R15). The triggers and values
below are LD 5.3.c's, fixed in the long design before any score existed; they are applied here by
rule.

**Triggers.** After the first full sweep and the pass-1 selection on the base grids,
`scripts/extend_grids.py` (DRIVER) checks every tuned arm that ran, on every non-categorical axis:
- **Edge trigger (reads validation F1):** if the pass-1 argmax is the first value of an axis, the low
  side is triggered; if it is the last value, the high side.
- **Span trigger (counts only)**, on the arm's span axis:
  - Track A (τ): if no configuration reaches a median count ≥ 1,000, extend τ's low side; if none
    reaches ≤ 10, extend τ's high side.
  - C6, E1 and B (k): if none reaches ≥ 1,000, extend k's low side; if none reaches ≤ 10, extend k's
    high side.
  - KM and GMM (k): if none reaches ≥ 1,000, extend k's high side. Their low side is bounded; a
    failure to reach ≤ 10 is flagged "span-limited (no k reaches ≤ 10 segments)" (Section 6.8).
  - KM and GMM's a axis is not a span axis: it is extended only by the edge trigger.

**Values.** Every triggered (arm, axis, side) receives exactly the values below, and nothing else.
Each value is defined by the exact Python expression in the table, evaluated once when DRIVER writes
`grids-full.json` at G2 (Section 5, T-b), and written into it as
`repr(float(expr))` (integers as JSON integers) before any sweep, so they are hashed with it. Code
reads every value from the JSON and never recomputes one. The decimals in brackets are for reading
only.

| Arms | Axis | Base | Low-side values | High-side values |
|---|---|---|---|---|
| A6, A1, Amean | N | {1500, 3000, 6000} | `750` | `12000` |
| A6, A1, Amean | m0 | {0.05, 0.16, 0.5} | `0.05/math.sqrt(10)` [0.0158114] | `0.5*math.sqrt(10)` [1.58114] |
| A6, A1, Amean | τ (span axis) | `np.logspace(-3, 3, 37)` (as stored in `grids.json`) | `10.0**(-4 + j/6)`, j = 0..5 [1e-4 … 6.81292e-4] | `10.0**(3 + j/6)`, j = 1..6 [1467.80 … 10000] |
| A1 | month | 0..5 | categorical: never | categorical: never |
| C6, E1 | σ_c | {1.0, 2.0} | `0.5` | `4.0` |
| C6, E1 | q_hi (low = q_hi − 0.10, computed as in WS 4.2) | {0.85, 0.90, 0.95} | `0.80` | **bounded**: flagged "edge-limited (bounded axis q_hi)" |
| C6, E1, B | σ_g (radius 5 fixed) | {1.0, 2.0, 3.0} | `0.5` | `4.0` (the 11 × 11 window truncates at 1.25σ; stated) |
| C6, E1, B | k (span axis) | `2.0**(i/2)`, i = −14..6 | `2.0**(i/2)`, i = −16, −15 [0.00390625, 0.00552427] | `2.0**(i/2)`, i = 7, 8 [11.3137, 16.0] |
| E1 | month | 0..5 | categorical: never | categorical: never |
| KM, GMM | k (span axis) | {2..12} | **bounded** (k = 2 is the smallest clustering): flagged | `13`, `14` |
| KM, GMM | a (minimum mapping unit, px) | {1, 4, 9, 16, 25, 49} | **bounded** (a = 1 is no cleanup): flagged | `100` |

**Rules.**
- **Caps.**
  - Each (arm, axis, side) is extended at most once, by exactly these values.
  - The arm's new grid is the Cartesian product of (old ∪ new) values on every axis. Only
    configurations not in the base grid are **scored**. For Track A, merge logs are not persisted
    (Section 19.7), so a new N or m0 value needs new logs, and **any new τ value needs every log of
    that feature set recomputed** (base logs included). The cost projection counts that.
  - σ_c has two values, so any choice sits on an edge. Its extension therefore fires whenever C6 or
    E1 runs; this is stated, not repaired.
  - **N cut by the cost rule.** If the cost rule (Section 11.3) removed N = 6000, N is never
    extended on either side for any Track A arm; the flag is "N cut by cost rule", replacing any N
    edge flag. If this applies to A1 or Amean, H1 and the Holm contrasts carry "control grid cut by
    cost rule".
- **Exempt.** Label-free rows (A6-LF, C6-LF, C6-LF-Esp, KM-LF, GMM-LF) are never extended: their
  selection must read no label, and the extended grid was chosen by labels. Derived arms (FG, FS,
  SKW) follow frozen A6.
- **Once, and provably once.**
  - `extend_grids.py` refuses (exit 2) if `results/val-full/extension_runs.jsonl` exists and has any
    line. That file is append-only.
  - It computes the effective grids in memory, writes `configs/grids-full-ext.json.tmp`, appends
    `{"utc", "grids_ext_sha256", "triggers"}` (the sha256 of the `.tmp` bytes) to
    `extension_runs.jsonl` and fsyncs it, then renames the `.tmp` to `configs/grids-full-ext.json`
    and writes `results/val-full/extension.json` (the triggers, the pass-1 argmax that triggered
    each, the cost projection and any cost cuts). If a crash leaves the line and the `.tmp`,
    `extend_grids.py --complete` only renames the `.tmp` whose sha256 equals the line; it never
    recomputes.
  - **It always writes `grids-full-ext.json`**, even when no trigger fires (the effective grid then
    equals the base grid). No branch returns to design.
  - The project lead writes one worklog line beginning `EXTENSION grids-full-ext.json sha256=<hex>`.
  - The extension sweep (`sweep_val.py --extension --grids-ext-sha256 HEX`), `select_params.py` and
    `verify_frozen` refuse unless: `extension_runs.jsonl` has exactly one line; the worklog has
    exactly one line beginning `EXTENSION grids-full-ext.json sha256=`; and that line's hash, the
    jsonl line's hash, the sha256 of `grids-full-ext.json` on disk and (for `verify_frozen`)
    `frozen.json`'s `grids_ext_sha256` are all equal. Test D15 deletes `grids-full-ext.json` after a
    run and re-runs `extend_grids.py`: exit 2.
- **Extension cost cap: ≤ 120 min on 6 workers, by a fixed formula and a fixed cut order.**
  - **Timings.** Each sweep worker writes its own per-chip timings into the chip's counts npz
    (`timing`: per Track A feature set and (N, m0), the merge-log-plus-replay seconds; per C6, E1
    and B configuration, the mean segmentation seconds; per KM/GMM k, fit seconds; per (k, a) pass,
    the `mmu_merge` seconds). Values not in the base grid were timed by the probe on its 6 chips,
    image-only (Section 11.3, "extension timings" in `cost.json`). The projection reads base timings
    as the mean over the 255 scored-chip npz of the first sweep, and new-value timings from
    `cost.json`. It never reads `sweep_timing.json`, which a crashed run leaves partial.
  - **Formula** (serial seconds per scored chip, summed over arms; minutes =
    255 × total / 3.4 / 60; LF-only chips add nothing, because label-free rows are never extended):
    - Track A arm X with feature sets F_X (A6 and Amean: 1; A1: 6 months): let LOGS be every
      (N, m0) of X's effective grid if τ gained any value, else every (N, m0) of the effective grid
      that is not in the base grid. Seconds = |F_X| × Σ_{(N,m0) ∈ LOGS} t_log(N, m0) +
      0.0031 × (|effective configs| − |base configs|).
    - C6, E1, B: (t_cfg + 0.0031) × (|effective| − |base|), with t_cfg the arm's mean
      per-configuration segmentation time (E1: per month and configuration).
    - KM, GMM: Σ_{new k} t_fit(k) + t_mmu × (number of new (k, a) pairs) + 0.0031 × (new configs).
      GMM's initialisation needs KM's fit at the same k, so if GMM gains a k that KM does not,
      KM's t_fit(k) is counted under GMM too.
  - **Cut order**, applied one step at a time until the projection is ≤ 120 min (each removal is
    flagged "extension cut by cost rule" on that arm and axis):
    1. E1's extension;
    2. B's extension;
    3. KM's and GMM's extensions;
    4. the value N = 12000, from every Track A arm;
    5. the m0 extension values, from every Track A arm;
    6. C6's σ_g extension;
    7. C6's q_hi extension;
    8. C6's σ_c extension;
    9. the extension of every arm except A6 (τ and k, the span axes, are kept until this step);
    10. whatever remains of A6's extension is run, whatever its projection.
  - Steps 1–3 remove later-tier work before any core value (T-d). The order is fixed now; the cuts
    read timings only. Nothing halts.
- **After the extension.**
  - Final selection runs on the effective grid with the same objective and tie rules.
  - An argmax on an edge of the effective grid is only flagged "edge-limited (<axis>)". A span
    failure is flagged "span-limited". Nothing is extended again.
  - Flag propagation:
    - A1 or Amean edge-limited, or its extension cut (step 4, 5 or 9): "control under-searched" on
      H1 and on every Holm contrast that involves it;
    - C6 edge-limited or its extension cut: "baseline under-searched" on every C6 contrast;
    - E1: "control under-searched" on C6 − E1.

### 10.5 The freeze (`scripts/select_params.py` → `configs/frozen.json`)
`frozen.json` is never overwritten. A second freeze goes to `frozen_v2.json` with a worklog reason.
Its contents:
- `spec_sha256` (this file), `grids_sha256` (`grids-full.json`), `grids_ext_sha256`,
  `chipsets_sha256`, `cost_sha256`, `extension_sha256`, `requirements_lock_sha256`, `manifest_sha256`;
- `arms_in_build` (by tier) and `arms_not_built` (with reasons);
- `extension_runs`: the single line of `extension_runs.jsonl`, copied;
- per arm:
  - `params`;
  - `mechanism` (`val-F1` | `espindola` | `vi-stability` | `silhouette` | `bic` | `fixed` |
    `derived`);
  - `configs_searched_base` and `configs_searched_effective`;
  - `free_axes`;
  - `flags` (span-limited, edge-limited axes, bounded axes, extension triggers, cost cuts);
  - `val_F1_masked_chosen`;
  - for A6, C6, KM and GMM, also `params_base` (Section 9.4, like-for-like rows). `segment_frozen`
    emits it as the derived arm `X@base`;
- `scored_val_chips` and `lf_chips`, each with ids and sha256; `stress_chips` (Tier 4) with sha256;
- `seeds`: bootstrap 20261201, block 20261202, silhouette 20261201, PCA 20261201, examples 20261201.
  `B` = 10000;
- `code_files` = {relpath: sha256} and `code_sha256`, over every `src/fieldseg/*.py` (including
  `protocol.py`), every
  `scripts/*.py`, `configs/grids.json`, `configs/grids-full.json`, `configs/grids-full-ext.json`,
  `configs/chipsets.json`, `requirements.txt` and `requirements.lock`. The recipe is WS 6.4's:
  relative POSIX paths, no `__pycache__`;
- `runtime` (Section 2.4);
- `derived_files` sha256: `cost.json`, `span.json`, `lf_selection.json`, `selection_pass1.json`,
  `extension.json`, `extension_runs.jsonl`, `selection.json`, every `results/val-full/sweep/*.nc`, and
  the sorted list of `results/val-full/sweep/LF/*/*.npz` hashes (one sha256 over
  `"<sha256>  <relpath>"` lines);
- `label_touch`: the number of rows and the sha256 of the canonical JSON of the rows at freeze time.
  Later rows may be appended; `verify_frozen` checks that this prefix is unchanged.

The project lead copies `code_sha256` and the sha256 of `frozen.json` into the worklog. Files added
after the freeze (the demo, any review file) are not in `code_files`, so they never break
verification.

### 10.5a After the freeze: an evaluation-code fix, never a segmentation change
If the rehearsal (Section 12.4) or the lead review exposes a defect in evaluation or protocol code
(`metrics.py`, `aggregate.py`, `strata.py`, `contrasts.py`, `report.py`, `protocol.py`, or the
evaluation or test scripts), the fix proceeds as follows:
- A new fixture must first fail on the old code.
- The fix is frozen as `configs/frozen_v2.json`. `select_params.py --refreeze` copies every
  arm's `params`, `params_base` and `mechanism` from `frozen.json` and checks that they are
  byte-identical. **`--refreeze` never loads a sweep npz or `.nc` file**: it copies parameters,
  recomputes `code_files` and checks the other hashes only, so the sweep resume key (10.5b) is never
  involved.
- **If `metrics.py` changed,** `frozen_v2.json` records `"selection_metric_code": "pre-fix
  metrics.py, sha256 <old>"`: the selection objective was computed with the pre-fix metric, and no
  re-selection happens. T6 prints that sentence.
- The changed files and the reason go in the worklog.
- `evaluate_val.py` and the rehearsal are re-run, and both outputs are kept.

Any change to segmentation or selection code (`features`, `track_a`, `cews`, `trackb`, `skarms`,
`floors`, `select`, `frozen_run.segment_frozen`) after the freeze is **forbidden**; it would need
a re-sweep, which does not exist (T-a). Every script that reads a freeze takes `--frozen PATH`.
P3 and P5 read the file passed in, never a hard-coded `frozen.json`.

### 10.5b Sweep-file integrity (closes the week review's open resume-key finding)
- Every per-chip npz written by the sweep stores `key = sha256(grids_sha256 | arms_run | file_id |
  code_sha256(KEY_FILES))`.
- `KEY_FILES` is this explicit list, the modules that determine a count:
  `src/fieldseg/{io, manifest, features, track_a, cews, trackb, skarms, metrics, select}.py`, plus
  `scripts/sweep_val.py`, `configs/grids-full.json` and `configs/chipsets.json`. The extension sweep
  adds `configs/grids-full-ext.json`. `src/fieldseg/protocol.py` (the test preconditions, the
  label-touch helpers) is imported by the sweep but deliberately **not** in `KEY_FILES`: it changes
  no count, and a fix to a refusal must not invalidate a 3-hour sweep. It is in `code_files`
  (10.5), so any change to it after the freeze goes through 10.5a.
- The resume logic, the assembly into `<arm>.nc` and every selection script recompute the key
  now and **refuse** any npz whose stored key differs. Counts from two code versions therefore
  can never mix.

### 10.6 The label-touch file (`configs/label_touch.json`, owner EVAL)
- It is a JSON list of rows: `{"id", "date", "what", "labels_read", "split", "used_for",
  "revisited_after_score", "evidence"}`.
  - `evidence` is a path, or `"worklog: <entry title>"`.
  - A planned row's evidence is the output file of the step. T7 prints a row as "performed" iff its
    evidence exists, and as "planned" otherwise.
- The file is append-only, and no row is ever edited.
- Every script that reads a label calls `protocol.require_touch(root, "<id>")` and refuses (exit 2) if
  its row is absent. The row therefore exists before the touch. The row ids per script are:
  - R20 `env_check.py`;
  - R21 `sweep_val.py` (the scored phase);
  - R23 `extend_grids.py` and `sweep_val.py --extension`;
  - R24 `stress_screen.py`;
  - R25 `evaluate_val.py` and `make_figures.py`;
  - R26 the rehearsal;
  - R27 `evaluate_stress.py`;
  - R28 the export of reference layers;
  - R29 `evaluate_test.py`;
  - R30 `webapp/fieldexport/build.py` on a test run (it opens no mask; the row records that it reads
    read-1 artefacts).
- Rows R01–R30 are in Section 18. EVAL writes the file, all 30 rows, **at G0, before
  `env_check.py` runs**, because `env_check.py` calls `require_touch(root, "R20")`. The file's
  content is fixed by Section 18, so it needs no other G1 code.

---

## 11. Sweep budget, with the arithmetic

### 11.1 Measured inputs (no score involved)
- (a) `results/val/cost.json`, the week probe: serial, BLAS 1 thread, first 6 LF chips, no mask.
  Mean seconds per chip:
  - Track A: one full set of 9 merge logs with 37-τ replays: N1500 0.759, N3000 1.042, N6000 2.287;
    sum **4.089 s** per feature set. D = 1 costs the same as D = 6: A1's six months took 24.266 s.
  - Espindola: 2.034 s per 333 labellings, so **6.11 ms per labelling**.
  - C6: 10.433 s per 378 configurations, so **27.6 ms per configuration** (mostly h_minima and
    watershed).
- (b) Counts-only metrics: **3.1 ms per labelling** (research note 10).
- (c) Pool speedup **3.4×** on 6 workers. Measured check: the week sweep projected 64.4 min and took
  about 51.9 min of wall time (3,113 s for 269 chips, halts and wasted work included). That is an
  effective speedup of about 4.06×, so 3.4× is conservative.
- (d) One chip, measured by the reviewer of the first draft (FR_11390, image only, serial, 1
  thread, this spec's estimator arguments; not a probe output): KM 11 fits **4.58 s**; GMM 11 fits
  plus predict plus `bic` **11.37 s** (with its former `init_params="kmeans"`, n_init 1);
  silhouette 11 × 5,000 px **3.56 s**.
- (e) Not measured, so the probe measures them: the KM and GMM fits on 6 chips, GMM initialised
  from KM, `mmu_merge`, the Track B surface, Espindola on C6 labellings, and every extension value
  (Section 11.3).

### 11.2 Arithmetic per chip (serial seconds) and in total
Scored chips: 255. LF-only chips: 14.

| Arm | Per scored chip | Per LF-only chip | Basis |
|---|---|---|---|
| A6 | 4.089 + 333 × 0.0031 = 5.121 | 4.089 (segmentation for A6-LF) | measured |
| A6-LF (Espindola) | 2.034 | 2.034 | measured |
| A1 | 24.266 + 1,998 × 0.0031 = 30.459 | 0 | measured |
| Amean | 5.121 | 0 | measured (D = 1 costs the same) |
| C6 (C6-LF included) | 10.433 + 378 × 0.0031 = 11.604 | 10.433 | measured |
| C6-LF-Esp | 378 × 0.00611 = 2.309 | 2.309 | estimate from (a) |
| **Tier 1** | **56.650** | **18.865** | 255 × 56.650 + 14 × 18.865 = 14,710 s → **72.1 min** on 6 workers |
| KM (11 fits, n_init 10; 66 configs) | 4.58 + 66 × 0.0031 = 4.785 | 4.58 | one chip, FR_11390 (reviewer) |
| GMM (11 fits, init from KM; predict; `bic`; 66 configs) | 11.37 + 66 × 0.0031 = 11.575 | 11.37 | one chip, FR_11390 (reviewer, former init) |
| KM-LF silhouette (GMM-LF's BIC is inside GMM's row) | 3.56 | 3.56 | one chip, FR_11390 (reviewer) |
| `mmu_merge`, 22 nested passes (11 k × KM, GMM) | not measured | 0 | the probe measures it |
| **Tier 2** | **19.919** + `mmu_merge` | **19.51** | 255 × 19.919 + 14 × 19.51 = 5,353 s → **26.2 min** (plus `mmu_merge`) |
| B (63 configs) | 63 × 0.0276 + 63 × 0.0031 = 1.934 | 0 | upper bound from C6's per-config cost |
| E1 (2,268 configs) | 6 × 10.433 + 2,268 × 0.0031 = 69.626 | 0 | upper bound (watershed cost per config, times 6 months) |
| **Tier 3** | **71.560** | 0 | 18,248 s → **89.4 min** |
| **All tiers** | **148.129** | **38.375** | 14,710 + 5,353 + 18,248 = 38,310 s serial / 3.4 = 11,268 s → **187.8 min ≈ 3 h 8 min** (plus `mmu_merge`) |

Notes:
- That is within the 4-hour budget with about 52 min of margin. The Tier 2 rows are one chip
  measured by a reviewer, and `mmu_merge` is unmeasured. If Tier 2 cost 3× its row, the total is
  187.8 + 2 × 26.2 = 240.3 min, at the cap; the probe and the cost rule decide.
- Labellings counted per scored chip: 333 + 1,998 + 333 + 378 + 2,268 + 63 + 66 + 66 = **5,505**.
- **Evaluation after the freeze:** predictions for every frozen arm (up to 16, plus up to 4 `X@base`
  derived arms) on the 269 LF chips take about 6 s per chip. Full tuples, object tables and the
  per-parcel cache take about 1 s per scored chip. That is about 1,900 s serial, **about 9 min** on
  6 workers (estimate).
- The rehearsal repeats it on the same 269 chips: about 10 min. Bootstrap, contrasts and figures:
  under 15 min. The probe (6 chips × about 148 s, serial): **about 15 min**, plus the extension
  timings it also measures. The extension sweep: ≤ 120 min by its cap.

### 11.3 The cost rule (label-blind; replaces WS 7's 85-minute rule)
- **Probe.** `sweep_val.py --probe --grids-sha256 HEX` runs every arm in `grids-full.json`, serially,
  on the first 6 LF chips by sorted file_id (FR_11390, FR_12063, FR_12606, FR_12764, FR_12780,
  FR_13145).
  - It runs every segmentation and every label-free criterion, and **opens no mask**.
  - It adds 3.1 ms per labelling for metrics.
  - Projection = (255 × scored-chip seconds + 14 × LF-only seconds) / 3.4 / 60.
  - **Extension timings** (for Section 10.4 only; not in this projection), image-only, on the same
    6 chips: one merge log with its full τ replay on A6's feature for every (N, m0) in
    {750, 1500, 3000, 6000, 12000} × (m0 base ∪ extension values) that is not in the base grid (16
    pairs, N = 750 and N = 12000 and both new m0 values among them); KM and GMM fits at k = 13 and
    14; one `mmu_merge` pass to a = 100 per k. They go into `cost.json` under
    `extension_timings`.
- **If the projection is over 240 min,** remove whole arms, highest tier first, until it is ≤ 240:
  E1; then B; then GMM with GMM-LF; then KM with KM-LF.
  - If Tier 1 alone still projects over 240 min, drop N = 6000 from A6, A1, Amean and A6-LF (FS
    follows A6). This is the only core cut, and it is decided on core timings alone.
  - If it is still over, halt and escalate to the lead reviewer. This is before the sweep, so no label has been
    read by this build when it fires.
- **Output.** It writes `results/val-full/cost.json` (never overwritten): the timings, the
  projections, `arms_run` and the removals. The sweep refuses to start without it.
- **Accounting.** Removed arms are "not built (cost rule)". They are excluded before the sweep,
  exactly like an unfinished tier.
- **Memory.** About 170 MB per worker, plus cached label rasters, which are reused for scoring once
  the mask is open:
  - Track A and C: uint16, with `assert max ≤ 65535`, about 90 MB;
  - KM and GMM: int32, about 6 MB.

  That is under 2 GB at 6 workers. The sweep refuses if `MemAvailable` is under 4 GB.
- **Disk.** Counts npz about 216 KB raw per scored chip, so 15–55 MB compressed. Predictions after
  the freeze: int32 compressed, about 100–350 MB. The rehearsal holds a second copy.

---

## 12. Test protocol (coded and rehearsed in this build; executed only after Fatimah's GO)

### 12.1 Preconditions, checked by code
`protocol.test_preconditions(root, mode)` returns the list of unmet conditions. `download.py --split
test`, `predict_test.py` and `evaluate_test.py` refuse (exit 2) unless it is empty.
- **P1.** `docs/worklog.md` holds a line beginning `GO test-read (Fatimah, `. The project lead writes
  it only from Fatimah's own words.
- **P2.** The worklog holds a line beginning `SCRATCH-INVENTORY test-files-removed (Fatimah, `. The
  `/tmp` scratch still holds SI_1696.
- **P3.** `verify_frozen` passes. It checks every hash of Section 10.5, the runtime versions, the
  installed set against `requirements.lock` (Section 2.4), the single extension (Section 10.4) and the
  label-touch prefix.
- **P4.** The worklog holds a line beginning `TEST-SCRIPTS reviewed (lead review, ` that contains the
  sha256 of `predict_test.py` and of `evaluate_test.py`. Each script checks that its own bytes match.
- **P5.** `results/rehearsal/check.json` holds `"exact": true` and the current `frozen.json` sha256.

### 12.2 Predict, from images only
1. `download.py --root <root> --country FR --split test --kind images --allow-test --reason "<≥20
   chars>"`. `manifest.select` logs the access to `docs/test-split-access.log`: 296 chips.
2. `predict_test.py --frozen configs/frozen.json --expect-frozen-sha256 <h>`:
   - It refuses if any FR test mask exists. It checks by listing the names in `masks/FR/` against
     the test ids, and never opens a mask.
   - For each test chip, sorted: `io.load_chip` guards (a failure is excluded and logged), then the
     chip rule (excluded and logged), then `frozen_run.segment_frozen(chip, stack, frozen)` for every
     frozen arm.
   - It writes `results/test/predictions/<arm>/<fid>.npz` (key `labels`, **int32**), `chips.json`
     (scored ids, centres, exclusions with reasons) and `MANIFEST.sha256` (sorted
     `"<sha256>  <relpath>"` lines for every file).
   - `h_pred = sha256(MANIFEST.sha256)` is printed. The project lead writes `PREDICTIONS test
     h_pred=<hex>` into the worklog.

### 12.3 Score: one logged read
1. `download.py ... --kind masks`, which is part of the read.
2. `evaluate_test.py --frozen ... --predictions-sha256 <h_pred>`:
   - **Refusals.** It refuses unless:
     - P1–P5 hold;
     - h_pred and every file hash recompute;
     - the worklog `PREDICTIONS` line matches.

     It also refuses if `results/test/test_reads.jsonl` already has a read 1 (started or
     completed), unless `--read 2` is given and the worklog holds `GO test-read-2 (Fatimah, `.
   - **The started line.** It appends `{"read": k, "utc", "code_sha256", "frozen_sha256", "h_pred",
     "status": "started"}` and fsyncs it **before opening any mask**.
   - **Guards.** It runs the mask guards on every chip (a failure is excluded and logged,
     identically for every arm) and counts the empty chips.
   - **Scoring** reads only the hashed predictions and never segments.
   - **Outputs.** It computes every item of Section 9.7's test column through
     `report.build_tables(..., split="test", rehearsal=False, ...)`, including the declared verdict,
     and writes `results/test/read_<k>/` (`tables.json`, `tables.md`, `summary.json`,
     `per_parcel.npz`, `figures/`). For the demo it also writes, from data it already holds:
     `tuples/<arm>.npz` (as on validation); `object_tables/<arm>/<fid>.json`
     (`metrics.object_tables` for every frozen arm and scored chip); and `ref_rasters/<fid>.npz`
     (`extent`, `field_id`, as returned by `io.load_mask`, for every scored chip). All are listed with
     their sha256 in `read_<k>/MANIFEST.sha256`, written before the completed line.
   - **The completed line.** It appends `status: "completed"`.
3. **Any invocation that opens a mask is the read, a crash included.**
4. A second read is allowed only for a proven evaluation bug (a new fixture fails on the old code) or
   a crash (LD 7.15.c b and c), and only with Fatimah's `GO test-read-2` line. It never adds arms;
   there are none to add (T-b). Both outputs are reported.

### 12.4 Rehearsal on validation (part of the build; must reproduce the validation tables exactly)
1. `evaluate_val.py` itself works predict-then-score:
   - `frozen_run.predict_split` writes `results/val-full/predictions/` for all 269 LF chips, with a
     `MANIFEST.sha256`;
   - `report.score_predictions` scores the 255. It writes `results/val-full/tuples/<arm>.npz`, one
     array per `TUPLE_KEYS` key in sorted-chip order, plus `chips` (the sorted id array), and
     `results/val-full/per_parcel.npz`. The export (Section 14.2) and the bootstrap read these;
   - `report.build_tables(..., split="val", rehearsal=False, ...)` writes
     `results/val-full/tables.json`.
2. `predict_test.py --rehearse-val` writes `results/rehearsal/predictions/` for **all 269 LF ids**,
   through the same code path, and refuses any id outside `frozen.json`'s `lf_chips`. Then
   `evaluate_test.py --rehearse-val --predictions-sha256 <h>` scores them exactly as on test: it
   loads every mask through `io.load_mask`, finds the empty chips and the guard-failed chips from
   the masks (FR_16124 fails M6 and is excluded as guard-failed, as on test), scores the rest, and
   computes S-empty on the empty chips. It writes `results/rehearsal/tables.json` through
   `report.build_tables(..., split="val", rehearsal=True, ...)`, which uses the validation titles and
   wording and **does not compute** the test-only items of Section 9.7.
   - Rehearsal mode needs only P3. It never touches `results/test/`, and logs to
     `results/rehearsal/rehearsal_reads.jsonl`.
3. `scripts/check_rehearsal.py`:
   - asserts that the rehearsal's scored set equals `chipsets.json`'s 255, its empty set equals the
     13 empty LF chips, and its guard-failed set equals {FR_16124};
   - compares the two `tables.json` files over `report.comparable_keys(tables)` only (Section 9.7):
     identical keys and strings beneath them, and every number **bitwise equal** (`float.hex`
     equality; NaN equals NaN);
   - lists, in `check.json`, every top-level key not compared, with its reason from Section 9.7.

   It writes `results/rehearsal/check.json` (`exact`, `n_values_compared`, `first_mismatch`,
   `excluded_keys`). `exact: false` blocks P5.

---

## 13. Outputs

### 13.1 Tables
Files: `results/val-full/tables.md` and `tables.json`. Every title reads "France validation (255
chips): selection numbers, not results".

| Table | Contents |
|---|---|
| T1 headline | as WS 8.1, per arm |
| T2 field-level | as WS 8.1, plus OS and US unweighted |
| T3 pixel-level | as WS 8.1, plus PIXEL and ONE |
| T4 contrasts | four H1 computations; Holm family S; descriptive set (Section 9.4) |
| T5 recall per size bin | as WS 8.1 |
| T6 how parameters were set | per arm: base grid, extension values applied, mechanism, data read, configs base and effective, free axes, flags; the Amean row's R12 sentence (Section 6.4); after a 10.5a metrics fix, the "pre-fix metrics.py" sentence |
| T7 label-touch log | rendered from `configs/label_touch.json`, followed by Section 0's "Authorship and exposure" paragraph and the worklog's answer about the draft author |
| T8 sensitivity | macro F1; unweighted OS/US; frame-off Δ; S-empty; multipart-split; unmasked-objective argmax |
| T9 stratified | EXPLORATORY (Section 9.5) |
| T10 scikit-learn | KM and GMM F1(k, a), silhouette(k), BIC(k), the chosen (k, a) (labelled) and k at a = 1 (label-free), with the dropped-chip count of the silhouette mean; SKW agreement, VI and ARI as mean and median |

- T1, T2, T4 and T5 carry the C1 statement.
- Every table prints IoU > 0.5 strict, masked or unmasked, the directions, n chips and n scored
  parcels.
- The stress table is a separate file pair, `results/stress/tables.{md,json}`.

### 13.2 Figures
Files: `results/figures/full/`. Viridis-family sequential colour maps; a diverging map only for
signed differences; never rainbow. The WS 8.2 caption rules stand.
1. `val-sensitivity.png`: A6, Amean and A1 (at its month): F1 against τ per (N, m0), and against the
   median count. Extension values and the chosen configuration are marked, and the plateau is drawn.
2. `val-months.png`: best F1 per month for A1 and E1, beside A6, Amean and C6.
3. `val-size-bins.png`.
4. `val-examples.png`: 4 chips, `default_rng(20261201).choice(sorted scored ids, 4, replace=False)`;
   true colour, then the boundaries of A6, A1, C6, KM and B over the reference.
5. `val-stress.png`: the French stress chip, by the WS 8.2 rule.
6. `val-forest.png`: every contrast's paired Δ with its CI, masked and unmasked; the Holm family
   marked.
7. `val-hero.png` (LD F1, NDVI version):
   - From `results/phase0/separability_pairs_v2.csv`, take the rows with `qualifies_primary` true,
     sort by `b_NDVI6` (then chip, f, g), and pick the lower-median pair.
   - If its chip is outside the LF set, take the next pair in that order.
   - Plot the two parcels' mean NDVI trajectories, using `xlayer.label_trajectories`, with the
     location marked. The caption is the gate's oracle wording (R25).
8. `val-label-ceiling.png` (LD F10): k = 3 chips by largest U and 3 by largest M, with 64 × 64 crops.
9. `val-strata.png` (EXPLORATORY).
10. `val-pca.png` (Tier 2).
11. `val-k-curves.png` (Tier 2; only if KM or GMM ran): F1 against k at the chosen a, and at a = 1.
12. `val-skw.png` (Tier 2): histograms of per-chip VI and ARI, plus one chip with A6 and SKW side by
    side.
13. `stress-si.png` (Tier 4).

---

## 14. The demo (Tier W)

### 14.1 Principle
- The pipeline runs offline. The export writes files. Django indexes them in SQLite and serves them
  to Leaflet.
- **No image processing happens in a request.**
- **Every number shown comes from the unsimplified rasters**, through `fieldseg.metrics`. Exported
  geometry is for display only and never reaches a metric.
- No test chip appears before the GO and the read. After the read, test chips can be exported as a
  separate run whose banner says "France test split: results, read once". That export reads only the
  hashed artefacts of `results/test/read_1/` (Section 12.3: `tuples/`, `object_tables/`,
  `ref_rasters/`, checked against `read_1/MANIFEST.sha256`) and the hashed test predictions. It
  never calls `io.load_mask` on a test id: `build.py --split test` refuses any other source, and a
  test id passed to the mask path raises. Label-touch row R30.

### 14.2 Export (`webapp/fieldexport/`, a plain Python package with no Django import)
Run as `.venv/bin/python -I -B "<root>/webapp/fieldexport/build.py" --frozen configs/frozen.json
--predictions results/val-full/predictions --tuples results/val-full/tuples --out
data/processed/demo/val`. Under `-I`, `build.py` inserts `<root>/webapp` and `<root>/src` into
`sys.path` itself. It first calls `fieldseg.frozen_run.verify_frozen` and refuses on any mismatch.
Per chip:
1. **Inputs:** the int32 label raster of each exported arm; `xlayer.chip_dataset(io.load_chip(...))`
   (x, y, CRS); for labelled validation chips, `io.load_mask` (R28); for test chips,
   `read_1/ref_rasters/<fid>.npz` and `read_1/object_tables/` only (R30).
2. **Polygons:** `rasterio.features.shapes(L, connectivity=4, transform=T)` with
   `T = rasterio.transform.from_origin(x[0] − 5, y[0] + 5, 10, 10)` (pixel centres to the upper-left
   corner).
   - Polygons are grouped by value into a Polygon or MultiPolygon. A multipart reference ID gives a
     MultiPolygon.
   - Rings are kept, so a segment with holes keeps its interior rings.
3. **Topology-preserving simplification** in EPSG:3035 metres:
   `shapely.coverage_simplify(geoms, tolerance=10.0, simplify_boundary=True)`.
   - Ten metres is one pixel. It removes single-pixel stair steps. It is a display constant
     [a priori].
   - The output must satisfy `shapely.coverage_is_valid(result)`. Otherwise that chip's layer is
     exported unsimplified, and the event is logged in the manifest.
   - The prediction layer and the reference layer are simplified as separate coverages.
4. **Reprojection:** `pyproj.Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)`,
   applied with `shapely.transform` (interleaved=False). Coordinates are in [lon, lat] order, rounded
   to 6 decimals.
5. **GeoJSON:** RFC 7946, with no `crs` member. One FeatureCollection per (chip, layer):
   `pred_<ARM>.geojson` for each exported arm, and `ref.geojson` on labelled chips only.
6. **Rasters for the map:**
   - Each NDVI month (6) and a true-colour image (July B4/B3/B2, the chip's 2nd–98th percentile
     stretch) is warped with `rasterio.warp.reproject(..., dst_crs="EPSG:3857",
     resampling=Resampling.nearest)`. The destination grid is
     `rasterio.warp.calculate_default_transform(src_crs="EPSG:3035", dst_crs="EPSG:3857", width=256,
     height=256, left=x[0] − 5, bottom=y[-1] − 5, right=x[-1] + 5, top=y[0] + 5)`; its transform,
     width and height are used unchanged (no resolution argument).
   - Each is written as an RGBA PNG: viridis for NDVI on the fixed range [−0.2, 1.0], alpha 0
     outside the chip.
   - The bounds go to the manifest in lon/lat. The warp is required: an EPSG:3035 square drawn as an
     axis-aligned `L.imageOverlay` in France would be rotated by several degrees, which is tens of
     pixels off at the chip edge.
7. **Footprint:** the four chip corners reprojected. Each chip's `bbox_wgs84` is recorded.

**Properties.**
- **Each predicted polygon:** `chip_id, split, arm, label, area_px, area_ha (= area_px × 0.01),
  touches_frame, status ∈ {TP, FP, void, frame, none}` (`none` on unlabelled chips), `matched_ref`
  (field_id or null), `iou` (4 decimals or null), `best_for_refs` (the number of scored references r
  with p\*(r) = this segment), `under_seg` (`best_for_refs ≥ 2`), and `ndvi_mean` (6 values, 4
  decimals).
- **Each reference polygon:** `chip_id, field_id, area_px, area_ha, size_bin (XS|S|M|L),
  touches_frame, multipart` (more than one 4-connected component), `ndvi_mean`, and `per_arm`:
  `{ARM: {status ∈ {TP, FN, frame}, best_pred, iou_best, os_r, us_r}}`. Here `os_r = 1 −
  |r∩p*|/|r|` and `us_r = 1 − |r∩p*|/|p*|`; they are null when the reference is frame-excluded.
- They are computed by `fieldseg.metrics.object_tables` (EVAL) on the unsimplified rasters, with the
  same rules as `score_chip`, and by `xlayer.label_trajectories`.

**Per-chip numbers.** From `results/val-full/tuples/<arm>.npz`: per arm, chip-level `F1_masked,
F1_unmasked, P_masked, R, OS, US, BF_2, TP, FP_masked, FP_unmasked, FN, n_pred_total, n_ref_scored`.
A zero denominator gives null.

**Demo chip set, by fixed rule:**
- footprints for all 281 FR val chips:
  - 255 scored, labelled;
  - 14 LF-only, in the unlabelled view: the 13 empties captioned "no declared reference parcels", and
    FR_16124 captioned "excluded from scoring (Phase 0 waiver); reference not shown";
  - 12 chip-rule exclusions, shown grey and captioned "excluded: pixels with no valid month", with no
    layers;
- detailed layers for the 40 scored chips of
  `sorted(default_rng(20261201).choice(sorted scored ids, 40, replace=False))`, plus the 4
  `val-examples` chips, plus the French stress chip, plus all 14 LF-only chips (predictions and NDVI
  only);
- exported arms: every frozen arm except PIXEL and ONE.

**Size rule (pre-registered).**
1. Any exported arm whose median frozen segment count over the scored chips exceeds 2,000 gets
   prediction layers only on the 4 `val-examples` chips; its chip-level numbers still cover every
   chip. Each such arm is logged in the manifest (`"layers_limited": "median segment count > 2,000"`).
2. If the total is still over 300 MB, the 40 seeded chips are reduced to the first 20 of the seeded
   draw order (before sorting), logged in the manifest.
3. If it is still over 300 MB, the export halts and reports. Nothing is cut silently.

**`demo_manifest.json`:** `run_id` (`"val-" + frozen_sha256[:12]`), `split`, `banner`,
`frozen_sha256`, `code_sha256`, `created_utc`, `arms`, and `chips`: a list of `{file_id, country,
labelled, scored, note, bbox_wgs84, footprint (GeoJSON Polygon), layers: [{name, kind, arm, month,
sha256, n_features}], scores: {ARM: {…}}}`.

### 14.3 What the map shows
- **Basemap:** OpenStreetMap standard tiles, `https://tile.openstreetmap.org/{z}/{x}/{y}.png`, max
  zoom 19. Licence line, verbatim: `&copy; <a href="https://www.openstreetmap.org/copyright">
  OpenStreetMap</a> contributors`. OSM data is ODbL, and the tiles are used under the OSMF tile usage
  policy (light, local demo use).
- **Data attribution line**, verbatim on every page: "Imagery and reference parcels: AI4Boundaries
  (d'Andrimont et al., 2023, Earth Syst. Sci. Data 15, 317–329). Contains modified Copernicus
  Sentinel-2 data (2019). Reference parcels are farmer declarations. Dataset licence: see the
  dataset's terms (not yet verified for redistribution)."
- **Banner** on every screen:
  - val runs: "France validation split. These are selection numbers, not results: parameters were
    chosen on these same chips.";
  - the synthetic run: "Synthetic sample: not real data, not a result.";
  - the unlabelled view: "No reference data for these chips: predictions only; no score exists."
- **Main view (`/`):**
  - chip footprints over the basemap, coloured by the selected arm's chip-level masked F1 (viridis;
    grey where null);
  - an arm selector (default A6);
  - clicking a chip loads its predicted segments for the arm, styled by `status`: TP #1f5fa6; FP
    #d9822b; void #9e9e9e at 50% fill; frame as a dashed outline #3d3d3d. Segments with `under_seg`
    get a thick dashed outline ("merges ≥ 2 parcels");
  - a "reference parcels" toggle (labelled chips only), with "colour references by": matched/missed
    (TP or FN for the arm), over-segmentation `os_r`, or under-segmentation `us_r` (viridis,
    0 = perfect);
  - the six-month NDVI as a time slider (labels 2019-03-01 … 2019-08-01) over the warped PNGs, plus a
    small-multiples strip of 6 thumbnails in the side panel; a true-colour toggle; an opacity slider.
- **Side panel:**
  - the chip id and its split;
  - per-arm chip-level numbers, captioned "chip-level, selection number; F1 1 = perfect, OS and US
    0 = perfect";
  - the C1 statement, collapsed.
- **Popups:** the polygon's properties and a 6-point NDVI sparkline (inline SVG).
- **Unlabelled view (`/unlabelled/`):** a separate page with its own banner, showing only the LF-only
  chips. It has predictions and NDVI, and no reference toggle and no scores.
- **About (`/about/`):**
  - the method in five lines;
  - T6, how parameters were set, from `frozen.json`;
  - T7, the label-touch log;
  - the attribution and licence lines;
  - "training code and pretrained models: N/A by design".

### 14.4 Django
- **Layout:**
  - `webapp/manage.py`, which inserts its own directory into `sys.path`;
  - `webapp/fieldsite/` (`settings.py`, `urls.py`, `wsgi.py`);
  - `webapp/fieldmap/`:
    - `apps.py`, `models.py`, `views.py`, `urls.py`, `tests.py`;
    - `management/commands/load_demo.py`;
    - `migrations/`;
    - `templates/fieldmap/{base,map,unlabelled,about}.html`;
    - `static/fieldmap/{map.js,map.css}`.
- **Settings:**
  - `INSTALLED_APPS = ["django.contrib.contenttypes", "django.contrib.staticfiles", "fieldmap"]`;
  - SQLite at `webapp/db.sqlite3`;
  - `DEMO_DATA_DIR = <root>/data/processed/demo`, overridable by the environment variable
    `FIELDMAP_DATA_DIR`;
  - `DEBUG = True` and `ALLOWED_HOSTS = ["127.0.0.1", "localhost"]` (local only);
  - `SECRET_KEY` from the environment variable `FIELDMAP_SECRET_KEY`, else a constant marked
    "dev only".
- **Leaflet 1.9.4** loads from unpkg with the SRI hashes published on leafletjs.com's download page.
  WEB copies those hashes and never computes or guesses them.
- **Models (the database holds the index and the numbers; files hold geometry and pixels):**
  - `ExportRun(run_id unique slug, split, banner, frozen_sha256, code_sha256, manifest_sha256,
    created_utc)`;
  - `Chip(run FK, file_id, country, labelled bool, scored bool, note, west, south, east, north float,
    footprint TextField[GeoJSON])`, unique (run, file_id);
  - `Layer(chip FK, name, kind ∈ {pred, ref, ndvi, truecolour}, arm null, month null, relpath,
    sha256, n_features null)`;
  - `ChipScore(chip FK, arm, F1_masked, F1_unmasked, P_masked, R, OS, US, BF_2 (float null), TP,
    FP_masked, FP_unmasked, FN, n_pred_total, n_ref_scored (int))`.
  - There is no GeoDjango, so there is no GDAL dependency in Django.
- **Loading:** `python -I webapp/manage.py load_demo <path/to/demo_manifest.json>`.
  - It verifies every listed file's sha256 and refuses on any mismatch.
  - It replaces the run with the same `run_id`, inside one transaction.
  - Files stay where the export wrote them.
- **URLs:**
  - `/` and `?run=<run_id>`: the map; the default is the newest val run;
  - `/unlabelled/`;
  - `/about/`;
  - `/api/runs/`;
  - `/api/<run_id>/chips.geojson`: footprints plus chip-level numbers, built from the DB;
  - `/api/<run_id>/chips/<file_id>/`: JSON with the metadata, scores and layer URLs;
  - `/api/<run_id>/chips/<file_id>/<layer_name>`: a `FileResponse` of a Layer row's file.
- **Validation in the views:**
  - `file_id` must match `^[A-Z]{2,3}_[0-9]{1,6}$`;
  - `layer_name` must be a `Layer.name` of that chip, so only DB-listed files are served;
  - the resolved path must lie inside `DEMO_DATA_DIR`;
  - otherwise the view returns 404.
- **Views** import only Django and the standard library: no numpy, rasterio, shapely or pyproj
  (test W12).

### 14.5 What is a model and what is a file
- **Models:** runs, chips, layer index rows and chip-level numbers, all small and queryable.
- **Files:** GeoJSON layers and PNGs, which are large, immutable and served as they are.
- The demo never recomputes a number. Changing a number means re-exporting and re-loading.

### 14.6 Tests (`webapp/tests/`, run with `.venv/bin/python -I -B -m pytest "<root>/webapp/tests"`; Django tests with `.venv/bin/python -I "<root>/webapp/manage.py" test fieldmap`)
The main suite never imports Django or the export package.

### 14.7 Synthetic sample (buildable today)
`fieldexport.synthetic.make_sample(out_dir) -> Path` writes, deterministically with no RNG, a
complete export in the real format: run_id `synthetic-0001`, split `synthetic`, and two chips.
Coordinates: chip x = 4,321,005 + 10·j and y = 3,209,995 − 10·i (pixel centres), so the upper-left
corner of SYN_0001 is exactly the EPSG:3035 natural origin (4,321,000, 3,210,000), which is
(lon 10°, lat 52°). SYN_0002 sits 4,000 m east.
- **SYN_0001 (labelled), 256 × 256:**
  - Extent: rows 64–191 × cols 64–191 only. Reference IDs: 11 (rows 64–127, cols 64–127), 12 (rows
    64–127, cols 128–191), 13 (rows 128–191, cols 64–127), 14 (rows 128–191, cols 128–191); each is
    4,096 px.
  - Prediction (one arm, `A6`):
    - label 1 = everything outside the 128 × 128 block (a frame-touching ring with a hole);
    - label 2 = parcel 11 exactly;
    - label 3 = rows 64–127 × cols 128–159;
    - label 4 = rows 64–127 × cols 160–191;
    - label 5 = rows 128–191 × cols 64–191.
  - NDVI month t = 0.1 + 0.1·t inside 11, 0.6 − 0.08·t inside 12, 0.3 elsewhere.
- **SYN_0002 (unlabelled), 256 × 256:** label 1 where i + j < 256, else label 2 (a staircase). There
  is no mask. NDVI is a ramp, 0.1 + 0.002·j, constant in time.

The expected values are in Section 16 (W1–W12, E15–E16).

---

## 15. File ownership (no overlap) and public signatures

Nobody edits `io.py`, `manifest.py`, `__init__.py`, `tests/conftest.py`, `src/fieldseg/README.md`,
`docs/design/phase0-spec.md` or `scripts/phase0_separability.py`. Each implementer edits only its own files.
A file it did not create in this run and does not own is superseded with a suffixed copy, never
overwritten. 

### SEG
- **Owns** `src/fieldseg/features.py`, `track_a.py`, `cews.py`, `floors.py`, and new `trackb.py`,
  `skarms.py` and `xlayer.py`.
- **Tests:** `tests/test_features.py`, `test_track_a.py`, `test_cews.py`, `test_floors.py`, and new
  `test_trackb.py`, `test_skarms.py` and `test_xlayer.py`.

```python
# features.py (existing signatures unchanged)
def unusable_pixel_count(chip: io.Chip) -> int                 # pixels with no valid month in all six dates
def feature_mean(stack: np.ndarray) -> np.ndarray              # float64 (H,W,1) = stack.mean(axis=0)[..., None]
# track_a.py (existing unchanged)
def replay_k(log: MergeLog, ks: Sequence[int]) -> list[np.ndarray]   # union-find the first n_sp - k entries; int32 1..k
def superpixel_adjacency(S: np.ndarray) -> scipy.sparse.csr_matrix   # (n,n) symmetric 0/1; label j+1 -> row j
# trackb.py
def dissimilarity(f: np.ndarray) -> np.ndarray                  # float64 (H,W), Section 6.7 steps 1-2
def b_surface(f: np.ndarray, sigma_g: float) -> np.ndarray | None   # Gs, or None if Dis is constant
def segment_b(f: np.ndarray, sigma_g: float, k: float) -> np.ndarray
# skarms.py
KM_KW: dict; GMM_KW: dict; AGG_KW: dict; PCA_KW: dict           # exactly the arguments of Sections 6.8, 6.9, 7.4 (GMM_KW without the three *_init)
SIL_N = 5000; SIL_SEED = 20261201; PCA_PER_CHIP = 750; PCA_SEED = 20261201
MMU_BASE = (1, 4, 9, 16, 25, 49)
def pixels(f: np.ndarray) -> np.ndarray                         # (H*W, D) float64, C order
def kmeans_clusters(f: np.ndarray, k: int) -> np.ndarray        # int (H,W), ids 0..k-1
def gmm_init(X: np.ndarray, km_labels: np.ndarray, k: int) -> dict   # weights_init, means_init, precisions_init (Section 6.8)
def gmm_clusters(f: np.ndarray, k: int, km_labels: np.ndarray) -> tuple[np.ndarray, float, bool]   # ids, bic(X), converged_
def cluster_components(C: np.ndarray) -> np.ndarray             # int32 1..n, 4-connected components
def mmu_merge(L0: np.ndarray, a: int) -> np.ndarray             # int32 1..m, Section 6.8 steps 1-5
def mmu_series(L0: np.ndarray, a_values: Sequence[int]) -> list[np.ndarray]   # one nested pass; equals [mmu_merge(L0, a) for a in sorted a_values]
def silhouette_indices(n_pixels: int = 65536) -> np.ndarray      # the fixed 5,000 indices
def silhouette_fixed(f: np.ndarray, C: np.ndarray) -> float     # NaN if < 2 clusters in the sample
def skw_labels(f: np.ndarray, S: np.ndarray, n_clusters: int) -> np.ndarray   # Section 6.9 steps 1-4
def pca_sample_indices() -> np.ndarray                          # the fixed 750 indices
def pca_ndvi(X: np.ndarray) -> dict                             # {"explained_variance_ratio": (6,), "components": (6,6) sign-fixed, "mean": (6,)}
# xlayer.py
def chip_dataset(chip: io.Chip, stack: np.ndarray | None = None) -> xr.Dataset
def label_trajectories(stack: np.ndarray, labels: np.ndarray) -> xr.DataArray     # dims (label, time)
def counts_dataset(counts: np.ndarray, chips: Sequence[str], axes: dict[str, Sequence]) -> xr.DataArray  # dims (chip, *axes, count); int64
def assemble_effective(parts: Sequence[tuple[np.ndarray, Sequence[tuple[int, ...]]]], chips: Sequence[str], axes_eff: dict[str, Sequence]) -> xr.DataArray
    # parts: (counts (n_chips, n_cfg, 5) int64, per-config index tuples into axes_eff); fill by position; assert none unfilled or doubly filled
def pooled_f1(summed: xr.DataArray, masked: bool = True) -> xr.DataArray   # calls aggregate.METRICS["F1_masked" | "F1_unmasked"]
```

### EVAL
- **Owns** `src/fieldseg/metrics.py`, `aggregate.py`, and new `strata.py` and `contrasts.py`, plus
  `configs/label_touch.json`.
- **Tests:** `tests/test_metrics.py`, `test_aggregate.py`, and new `test_strata.py`,
  `test_contrasts.py` and `test_label_touch.py`.

```python
# metrics.py (existing unchanged; TUPLE_KEYS gains "sum_os_r", "sum_us_r")
def object_tables(pred, extent, field_id, *, frame_rule: bool = True) -> tuple[list[dict], list[dict]]
    # per reference: field_id, area_px, size_bin, touches_frame, multipart, status (TP|FN|frame), best_pred, iou_best, os_r, us_r
    # per prediction: label, area_px, touches_frame, status (TP|FP|void|frame), matched_ref, iou, best_for_refs, under_seg
def score_empty(pred) -> dict[str, int]                         # FP_unmasked_empty, n_pred_empty
def split_multipart(field_id, extent) -> np.ndarray             # int32; new sequential ids per 4-connected component
# aggregate.py (existing unchanged; METRICS gains "OS_unweighted", "US_unweighted")
def block_clusters(ids: Sequence[str], cx, cy, gap_m: float = 2560.0) -> list[list[int]]
def block_indices(n_clusters: int, B: int = 10000, seed: int = 20261202) -> np.ndarray
def cluster_table(table: dict[str, np.ndarray], clusters) -> dict[str, np.ndarray]   # per-cluster sums
def boot_p(reps: np.ndarray) -> float
def holm(p: Sequence[float]) -> list[float]
def h1_outcome(lo: float, hi: float) -> str                     # SUPPORTED | NULL | REVERSED
def least_favourable(outcomes: Sequence[str]) -> str
# strata.py
def adjacency(field_id: np.ndarray) -> dict[tuple[int, int], tuple[int, str]]   # == phase0 B3
def neighbour_contrast(field_id, extent, ndvi_month, scored: set[int]) -> tuple[dict[int, float], int]  # contrasts, n_without
def tertile_cuts(values) -> tuple[float, float]
def tertile_bin(values, cuts) -> np.ndarray
# contrasts.py
HOLM_FAMILY = (("A6", "Amean"), ("Amean", "A1"), ("A6", "C6"))
def descriptive_pairs(arms_built: set[str]) -> tuple[tuple[str, str], ...]   # Section 9.4 order, both arms built; includes X@base − X-LF rows
def budget_note(frozen: dict, a: str, b: str) -> str              # from configs_searched_effective and free_axes of both sides
def h1_four(t_a6, t_a1, idx, clusters: list[list[int]], cidx: np.ndarray) -> dict   # tile and block, masked and unmasked
def holm_rows(tables: dict, idx) -> list[dict]
def descriptive_rows(tables: dict, idx, pairs) -> list[dict]
def strata_rows(per_parcel: dict, idx) -> list[dict]
```

### DRIVER
- **Owns:**
  - `src/fieldseg/select.py`, and new `frozen_run.py`, `report.py` and `protocol.py`;
  - `src/fieldseg/download.py`, for the `--kind images|masks|both` change only (default `both`; the
    test split also calls `test_preconditions`);
  - `requirements.txt`, `requirements.lock`;
  - `configs/grids-full.json`, `configs/grids-full-ext.json`, `configs/chipsets.json`,
    `configs/frozen.json`;
  - every existing `scripts/*.py` except `phase0_separability.py`, edited in place to the full arm
    registry. Their `SPEC` path becomes `build-spec-full.md`, and their default out-root becomes
    `results/val-full`;
  - new scripts: `env_check.py`, `chipsets.py`, `extend_grids.py`, `stress_screen.py`,
    `evaluate_stress.py`, `predict_test.py`, `evaluate_test.py`, `check_rehearsal.py`;
  - everything under `results/val-full/`, `results/rehearsal/`, `results/stress/`,
    `results/figures/full/` and, after the GO, `results/test/`.
- **Tests:** `tests/test_select.py`, `test_freeze.py`, and new `test_registry.py`,
  `test_extension.py` (D2–D5, D15), `test_testread.py`, `test_download_kind.py` and
  `test_imports.py` (D14, D16, D17).

```python
# select.py (existing helpers kept)
@dataclass(frozen=True)
class ArmSpec: name: str; tier: int; kind: str; axes: tuple[str, ...]; tie_keys: tuple[tuple[str, str], ...]; span_axis: str | None
ARMS: dict[str, ArmSpec]                                         # Section 6.0
RUNTIME_PACKAGES: tuple[str, ...]                                # Section 2.4 (joblib included)
def load_chipsets(root: Path) -> dict
def enumerate_grid(arm: str, grid: dict) -> list[tuple]
def select_arm(counts: xr.DataArray, arm: str) -> dict           # chosen, index, F1 vector (via xlayer.pooled_f1), ties, plateau, edges
def span_check(median_counts: xr.DataArray) -> dict
def cost_plan(proj_min: dict[str, float], core_without_n6000_min: float, cap: float = 240.0) -> dict   # Section 11.3: arms_run, removals, core cut, halt
def extension_plan(arm: str, grid: dict, pass1: dict, span: dict, ext_table: dict, n6000_cut: bool) -> dict
def extension_cost_plan(plans: dict[str, dict], timings: dict, cap_min: float = 120.0) -> dict   # Section 10.4 formula and cut order; never halts
# protocol.py (outside KEY_FILES; Section 10.5b)
def test_preconditions(root: Path, mode: str) -> list[str]       # mode in {"test", "rehearsal"}
def require_touch(root: Path, row_id: str) -> None
def check_single_extension(root: Path, frozen: dict | None = None) -> None   # Section 10.4 "Once, and provably once"; raises on any failure
# frozen_run.py
def verify_frozen(root: Path, frozen_path: Path, out_root: Path | None = None) -> dict
def segment_frozen(chip: io.Chip, stack: np.ndarray, frozen: dict) -> dict[str, np.ndarray]   # int32 per frozen arm
def predict_split(chips, out_dir: Path, frozen: dict, workers: int = 6) -> str   # returns h_pred
def check_manifest(out_dir: Path, h_pred: str) -> None
# report.py
def score_predictions(pred_dir: Path, chip_ids, mask_loader, frozen: dict) -> tuple[dict, dict]   # tuples per arm (+PIXEL, ONE); per-parcel cache
def build_tables(tuples: dict, per_parcel: dict, idx: np.ndarray, block: dict, frozen: dict, split: str, rehearsal: bool, extras: dict) -> dict
    # block = {"clusters": list[list[int]] (aggregate.block_clusters), "cidx": np.ndarray (block_indices)}
    # split in {"val", "test"}; rehearsal=True only with split="val" (Section 12.4)
    # extras keys (absent key = item not computed):
    #   "s_empty": {arm: {"FP_unmasked_empty": int, "n_pred_empty": int}, "_n_chips": int}
    #   "frame_off": {arm: tuple dict, counts-only, frame_rule False}  (A6, A1)
    #   "multipart": {arm: tuple dict against split_multipart references}
    #   "skw_agreement": {"chips": [...], "vi": np.ndarray, "ari": np.ndarray}   (Tier 2)
    #   "unmasked_objective": {arm: {...}}, "spearman": {arm: float}             (split val, rehearsal False only)
    #   "exposure", "test_exclusions", "val_test_drop", "f6_panels"               (split test only)
def comparable_keys(tables: dict) -> list[str]                    # the Section 9.7 item ids marked "yes | yes", present in tables
def render_markdown(tables: dict) -> str
```

### WEB
- **Owns** everything under `webapp/` (including `webapp/README.md`) and `data/processed/demo/`.
- **Tests:** `webapp/tests/` and `webapp/fieldmap/tests.py`.

```python
# webapp/fieldexport/polygons.py
def affine(x: np.ndarray, y: np.ndarray) -> "rasterio.Affine"
def polygonize(labels: np.ndarray, x, y) -> list[tuple[int, "shapely.Geometry"]]   # EPSG:3035, connectivity 4
def simplify_coverage(geoms, tolerance_m: float = 10.0) -> tuple[list, bool]       # (geoms, simplified?)
def to_wgs84(geoms) -> list                                                       # lon/lat, 6 decimals
def feature_collection(features: list[dict]) -> dict                             # RFC 7946
# webapp/fieldexport/rasters.py
def warp_png(band: np.ndarray, x, y, *, cmap: str | None, vmin: float, vmax: float, out: Path) -> tuple[float, float, float, float]  # lon/lat bounds
def truecolour_png(chip, out: Path) -> tuple[float, float, float, float]
# webapp/fieldexport/build.py
def export_chip(fid: str, split: str, ds, layers: dict[str, np.ndarray], mask, scores: dict, out_dir: Path) -> dict   # manifest entry; on split "test", mask comes from read_1/ref_rasters only
def main(argv=None) -> int
# webapp/fieldexport/synthetic.py
def make_sample(out_dir: Path) -> Path                                            # path of demo_manifest.json
```

---

## 16. Synthetic tests (expected values worked by hand; the lead reviewer reviews the fixtures before code)
The existing WS 11 tests (E1–E14, A1–A6, F1–F2, T1–T4, C1–C4, G1–G2, S1–S5) and the 138 Phase 0
tests stay and must pass in the venv.

**SEG**

| # | Input | Must hold |
|---|---|---|
| F3 | any stack | `feature_mean(stack)` equals `stack.mean(axis=0)[..., None]` exactly |
| F4 | `make_nc` chip with B8 = 0 at pixel (5,5) in all 6 months; then valid in month 2 only | `unusable_pixel_count` = 1; then 0 |
| T5 | WS T1's S and log | `replay_k`: k = 4 gives the 4 blocks; k = 3 merges {1,2}; k = 2 gives top/bottom; k = 1 gives one segment |
| T6 | WS T1's S | `superpixel_adjacency`: 4 × 4, symmetric; edges (1,2), (1,3), (2,4), (3,4); nnz 8 |
| B1 | f (2×3, D=1) = [[0,1,1],[0,0,3]] | `dissimilarity` = [[0.5, 0.666667, 1.0], [0.0, 1.333333, 2.5]] (atol 1e-6) |
| B2 | constant f | `segment_b` gives all ones |
| B3 | seeded random 32×32×6 f | `segment_b(2·f) == segment_b(f)` exactly |
| B4 | 32×32×6: cols 0–15 trajectory [0.1..0.6], cols 16–31 [0.6..0.1]; σ_g 1, k 2^−7 | 2 segments; cols 0–13 in one, cols 18–31 in the other |
| B5 | any | int32, min 1, sequential, shape kept |
| K1 | C = [[0,0,1],[1,0,1]] | `cluster_components`: 3 components, labels {1,2,3} |
| K2 | 32×32×6 two halves (constant trajectories a and b, plus default_rng(0) noise s.d. 0.001); k = 2 | KM components equal the halves (VI 0) |
| K3 | K2 twice | identical outputs |
| K4 | K2 input; GMM, k = 2, `km_labels` from KM | halves; BIC finite; converged True |
| K5 | K2 input | `silhouette_fixed` > 0.9; with all pixels in one cluster: NaN |
| K6 | 16×16, S = 4×4 grid of 4×4 blocks (16 equal superpixels), block features default_rng(0).random((4,4,2)) | for every k in 1..16: `skw_labels(f, S, k)` vs `replay_k(merge_log(f, S), [k])`: VI sum = 0 |
| K7 | X = 0.3 + outer(default_rng(0).normal(size=1000), v), v = [1,2,3,0,0,0]/√14 | `pca_ndvi`: ratio[0] > 1 − 1e-12; components[0] = [0.267261, 0.534522, 0.801784, 0, 0, 0] (atol 1e-9) |
| K8 | L0 (4×4) rows: [1,1,2,2], [1,3,2,2], [1,1,2,2], [4,4,4,4]. Areas 5, 6, 1, 4; shared pairs (1,2) 2, (1,3) 3, (2,3) 1, (1,4) 2, (2,4) 2 | `mmu_merge(L0, 1)` = L0. a = 4: label 3 merges into 1 (3 pairs against 1), then label 4 (area 4) stops it: rows [1,1,2,2] ×3, [3,3,3,3]. a = 5: label 4 ties 1 and 2 at 2 pairs each and goes to 1: rows [1,1,2,2] ×3, [1,1,1,1]. a = 9: label 2 (area 6) merges into 1: all ones |
| K9 | C = `default_rng(0).integers(0, 4, (32, 32))`, L0 = `cluster_components(C)` | `mmu_series(L0, (1, 4, 9, 16, 25, 49, 100))` equals `[mmu_merge(L0, a) for a in ...]`, array-equal for every a; segment counts non-increasing in a |
| K10 | K2 input, KM k = 2 | `gmm_init`: weights [0.5, 0.5]; `means_init[j]` equals `X[labels == j].mean(0)` (atol 1e-12); `gmm_clusters` twice gives identical ids, BIC and converged |
| X1 | `make_nc` chip | `chip_dataset`: sizes time 6, y 256, x 256; `ds.x == chip.x`; `ds.ndvi` array_equal to `ndvi_stack(chip)`; `attrs["epsg"] == 3035`; time = `io.DATES` as datetime64 |
| X2 | seeded label raster and stack | `label_trajectories` equals `np.bincount` means (atol 1e-12) |
| X3 | seeded counts (3 chips, 2 × 1 × 3 grid) | `counts_dataset` → NetCDF (h5netcdf) → open: identical values and coords |
| X4 | seeded int64 counts, 3 chips × 3 (N) × 4 (m0) × 43 (τ) effective grid; base part 3 × 3 × 37 plus the extension part (m0 low, τ high) | `assemble_effective` equals the directly built array bitwise, same coords, dtype int64; dropping one extension config raises; feeding one config twice raises |
| X5 | seeded int64 summed counts | `xlayer.pooled_f1` equals `aggregate.METRICS["F1_masked"]` and `["F1_unmasked"]` bitwise |

**EVAL** (frame rule on where stated)

| # | Input | Must hold |
|---|---|---|
| E15 | SYN_0001 prediction and reference (frame on) | `object_tables`: refs 11 TP (iou 1, os 0, us 0); 12 FN (best_pred 3, os 0.5, us 0); 13 and 14 FN (best_pred 5, os 0, us 0.5). Preds 1 frame; 2 TP; 3, 4, 5 FP; pred 5 `best_for_refs` 2, `under_seg` True. `score_chip`: TP 1, FP_masked 3, FP_unmasked 3, FN 3, F1 0.25, OS = 1 − 14336/16384 = 0.125, US = 1 − 14336/22528 = 4/11 = 0.363636, count ratio 1, n_pred_total 5, n_pred_frame_excl 1 |
| E16 | E15 | sum_os_r 0.5, sum_us_r 1.0, TP + FN 4, so OS_unweighted 0.125 and US_unweighted 0.25 |
| E17 | WS E10, frame off, then `split_multipart` | unsplit: TP 0, FN 1, FP_masked 2; split: TP 2 (IoU 1.0 and 24/40 = 0.6), FN 0, FP_masked 0 |
| E18 | 10×10 pred: label 1 is the border ring, label 2 the interior 4×4 block | `score_empty`: FP_unmasked_empty 1, n_pred_empty 2 |
| A7 | p = [0.01, 0.04, 0.03] | `holm` = [0.03, 0.06, 0.06] |
| A8 | reps [−1,1,2,3]; [1,2,3,4]; [NaN,−1,1] | `boot_p` = 0.5; 0.0; 1.0 |
| A9 | ids FR_1..FR_4 at (0,0), (5120,0), (10241,0), (0,5121) | clusters [[0,1],[2],[3]] (Gap 2560 links; 2561 does not) |
| A10 | `block_indices(3, B=4)` | equals `default_rng(20261202).integers(0, 3, size=(4, 3))` |
| A11 | (0.0, 0.03); (1e-9, 0.03); (−0.05, −1e-9); least_favourable([SUPPORTED, NULL, SUPPORTED, REVERSED]) | NULL; SUPPORTED; REVERSED; REVERSED |
| A12 | every cluster a single chip | the block CI equals the tile CI computed with the same index matrix |
| S6 | conftest `good_mask_raw` IDs; seeded random 32×32 six-ID raster | `strata.adjacency` == `phase0_separability.adjacency` (dict equality; the script imported by path) |
| S7 | 8×8: cols 0–3 ID 2 (NDVI 0.2), cols 4–7 ID 3 (NDVI 0.5), extent everywhere, scored {2, 3}; then 8×14: cols 0–3 ID 2 (0.2), cols 4–7 ID 3 (0.5), cols 8–10 background (extent False, field_id 0), cols 11–13 ID 4 (0.9), scored {2, 3, 4} | first: {2: 0.3, 3: 0.3}, n_without 0. Second: {2: 0.3, 3: 0.3}; 4 absent; n_without 1 |
| S8 | [1,2,3,4,5,6] | cuts (8/3, 13/3); bins [0,0,1,1,2,2] |
| L1 | `configs/label_touch.json` | ids R01..R30 present, unique and in order; every row has every key; the file parses as a list |

**DRIVER**

| # | Input | Must hold |
|---|---|---|
| D1 | synthetic manifest: 4 FR val chips, one with a pixel invalid in all months; preflight with one empty | LF 3; scored 2; sha256 of the ids |
| D2 | A6 pass-1 chosen (N 3000, m0 0.05, τ 1000); span passes | triggers m0 low and τ high; effective grid 3 × 4 × 43 = 516 configs; 183 new |
| D3 | C6 chosen q_hi 0.95; A1 month 5; KM (k 2, a 1) | no extension on those axes; flags "edge-limited (bounded axis q_hi)", bounded k and bounded a; month never |
| D4 | (i) Track A max median count 900, interior argmax. (ii) cost rule removed N = 6000; A6 pass-1 N = 3000 (top of {1500, 3000}), interior m0 and τ; A1 pass-1 N = 1500 | (i) only τ's low side is extended. (ii) no N value is added for any Track A arm; A6 and A1 carry "N cut by cost rule" and no N edge flag; H1 and the Holm contrasts with A1 carry "control grid cut by cost rule" |
| D5 | `extension_runs.jsonl` has one line | `extend_grids.py` exits 2 |
| D6 | seeded random counts for every registry arm, on the base grid and on an assembled effective grid | xarray selection equals numpy selection: chosen index and bitwise F1 vector |
| D7 | registry core-only vs full | A6's selection is identical |
| D8 | `cost_plan` with projected minutes per unit (core = Tier 1): (i) core 150, E1 90, B 10, GMM+GMM-LF 30, KM+KM-LF 20 (total 300); (ii) core 200, E1 30, B 20, GMM+GMM-LF 40, KM+KM-LF 10 (total 300); (iii) core 260, core without N 6000 200, E1 10, B 5, GMM+GMM-LF 5, KM+KM-LF 5 (total 285); (iv) as (iii) but core without N 6000 250 | (i) removals [E1]; total 210; core cut none. (ii) removals [E1, B, GMM+GMM-LF]; totals 270, 250, 210; KM and KM-LF run. (iii) removals [E1, B, GMM+GMM-LF, KM+KM-LF, N 6000]; totals 275, 270, 265, 260, 200; core cut "N = 6000 dropped (cost rule)"; `arms_run` = Tier 1. (iv) halt: exit 2 with "escalate" |
| D9 | no GO line; a test-mask name present; frozen mismatch; second read without GO-2 | `predict_test` / `evaluate_test` exit 2; with a monkeypatched mask loader, the `started` line exists before its first call |
| D10 | 3 synthetic chips (`make_nc`, `make_tif`), tiny frozen.json (A6, A1, C6, FG, FS) | `check_rehearsal` gives exact true; changing one prediction byte makes `evaluate_test` refuse (hash) |
| D10b | D10 plus a 4th LF chip whose mask is empty; the validation tables also carry `unmasked_objective`, `spearman`, `k_curves` and `T7` | rehearsal predicts 4 chips, finds 1 empty, scores 3; `sensitivity` (with S-empty) is present on both sides and equal; `exact` true; `excluded_keys` lists `unmasked_objective`, `spearman`, `k_curves` and `T7` with their reasons; an id outside `lf_chips` is refused; `build_tables` given an unknown top-level key raises |
| D11 | label-touch row missing | the script exits 2 |
| D12 | fake_net | `--kind images` fetches images only; `--kind masks` masks only; `--split test` is refused without the preconditions |
| D13 | frozen.json | holds every package of `RUNTIME_PACKAGES` (joblib included); `verify_frozen` refuses after one byte of `requirements.lock` changes, and when a monkeypatched `importlib.metadata.version` reports one package at a version other than the lock's |
| D14 | the source of `src/fieldseg/*.py` | imports no django, shapely, pyproj or rasterio |
| D15 | a completed `extend_grids.py` run on synthetic pass-1 data P (worklog line written); then delete `grids-full-ext.json` and re-run | exit 2. Then delete both `grids-full-ext.json` and `extension_runs.jsonl` and re-run on pass-1 data P′ with a different trigger: the new hash differs from the worklog line, so `select_params.py` and `verify_frozen` refuse. (A byte-identical re-run on P reproduces the same file and hash: it is the same extension, and harmless.) |
| D16 | a mask written with `tifffile.imwrite(..., compression="lzw")` in `make_tif`'s layout and tags | `io.load_mask` returns arrays equal to the input |
| D17 | synthetic `sweep/LF/`, a counts npz, a `.nc`, a mask and a `mask_preflight_v2.json` under a temp root | `select_lf.py` imports no label module and succeeds from `sweep/LF/`; under its audit hook, opening each of the four forbidden paths raises |

**WEB**

| # | Input | Must hold |
|---|---|---|
| W1 | EPSG:3035 (4321000, 3210000) | `to_wgs84` gives (10.0, 52.0) within 1e-9° |
| W2 | SYN_0001 prediction | 5 features; label 1 has 1 interior ring; areas in 3035: label 2 409,600 m², label 5 819,200 m², label 1 4,915,200 m² |
| W3 | SYN_0001 | the 5 polygons' areas sum to 6,553,600 m²; `coverage_is_valid` before and after; rectangle areas unchanged by `coverage_simplify(10)` |
| W4 | SYN_0002 | label 1 has more than 500 vertices before and fewer than 20 after; coverage valid; summed area 6,553,600 ± 1 m² |
| W5 | SYN_0001 export | properties as in E15; chip numbers TP 1, FP_masked 3, FN 3, F1_masked 0.25, OS 0.125, US 0.363636 |
| W6 | SYN_0001 with simplification off | every property identical to W5 |
| W7 | GeoJSON | no `crs` member; [lon, lat] with 6 decimals; SYN_0001 footprint upper-left [10.0, 52.0] |
| W8 | NDVI PNG of SYN_0001 | RGBA; alpha 0 outside the chip; bounds contain the footprint; nearest resampling, so the warped values before the colour map are a subset of the input values |
| W9 | manifest | every sha256 correct; `load_demo` refuses after one byte changes |
| W10 | GET `/` on the synthetic run | 200; the page contains "Synthetic sample: not real data, not a result" |
| W11 | API | `chips.geojson` has 2 features; SYN_0002 labelled false with no scores; its `ref.geojson` gives 404; layer name `../x` gives 404 |
| W12 | `fieldmap/views.py` source | imports nothing outside Django and the standard library |
| W13 | environment | `shapely.geos_version >= (3, 12, 0)`; django, rasterio and pyproj import |
| W14 | a synthetic test-split export from fake `read_1/` artefacts (SYN_0001's reference as `ref_rasters`, its object tables), with `io.load_mask` monkeypatched to raise | export completes, properties equal W5's, `load_mask` never called; with one `read_1` file's byte changed, `build.py` exits 2 |

---

## 17. Build order and gates
| Gate | Work | Exit |
|---|---|---|
| G0 | venv, requirements and lock (Section 2.2–2.4); main suite plus D16 (LZW); EVAL writes `configs/label_touch.json` (R01–R30, Section 18) and test L1; `env_check.py` (R20); WEB environment test W13 | suite passes in the venv; L1 and D16 pass; env_check passes; worklog line |
| G1 | code, in parallel. SEG: features, Track B, scikit-learn arms, xlayer. EVAL: metrics additions, aggregate, strata, contrasts. DRIVER: chipsets, registry, frozen_run, report, extension, test scripts, `download --kind`. WEB: export plus Django on the synthetic sample | each role's Section 16 tests pass |
| G2 | sweep gate: the lead reviewer reviews the fixtures; `chipsets.py`; `grids-full.json` with the tiers that pass (T-b) and every value of Section 10.4 as `repr(float(expr))`; ADR 0013 written (Proposed; the project lead transcribes it after proving 0013 is free with `ls docs/decisions/`); the worklog answer about the draft author's R13–R15 reads (Section 0) | sha256 of `chipsets.json` and `grids-full.json` in the worklog; ADR 0013 on disk |
| G3 | probe (Section 11.3); `free -g` ≥ 4 GB; Fatimah's go for the multi-hour run (time estimate shown) | `cost.json`; `arms_run` in the worklog |
| G4 | the sweep (about 3 h) | npz for 269 + 255 chips; assembled `<arm>.nc`; wall time logged |
| G5 | `select_lf.py`; pass-1 selection (`selection_pass1.json`); `extend_grids.py` (R23); then `free -g` ≥ 4 GB available and **Fatimah's go, with the projected minutes from `extension.json` shown**, before the extension sweep (≤ 2 h); final selection | the `EXTENSION grids-full-ext.json sha256=` line in the worklog before the extension sweep; `selection.json` |
| G6 | `stress_screen.py` (Tier 4, R24); freeze | `frozen.json`; its sha256 and `code_sha256` in the worklog |
| G7 | `evaluate_val.py`, figures, `evaluate_stress.py`, rehearsal (269 LF chips) and `check_rehearsal.py`, the real export and `load_demo`, the lead review of the outputs | `check.json` exact over the compared keys; the review verdict in the worklog |
| G8 | the test read | only after P1–P5, and Fatimah's GO |

---

## 18. Label-touch rows (contents of `configs/label_touch.json`; complete from Phase 0 to now)
"done" rows cite the worklog. "planned" rows cite their evidence file.

| id | what | labels read (split) | used for | revisited after a score? | evidence |
|---|---|---|---|---|---|
| R01 | FR_52612 test mask parsed (63 fields, extent 0.296) | test | nothing; chip excluded (Fatimah 2026-12-01) | n/a | worklog: research sweep finished |
| R02 | FR_10130 test mask bytes pulled, not parsed | test | nothing; excluded | n/a | same |
| R03 | FR_39382 test imagery opened | test (image) | nothing; excluded | n/a | same |
| R04 | every test mask classified empty or non-empty by file size (44 empty) | test | nothing chosen; known when the empty-chip rule was fixed; disclosed | n/a | same |
| R05 | `test.csv` read in full, including the label-derived pixel counts | test | nothing chosen; known to the authors of the LD Appendix B constants; disclosed | n/a | same |
| R06 | SI_1696 test mask parsed (research sweep) | test | nothing; SI_1696 excluded | n/a | worklog: Phase 0 built |
| R07 | size-only reads of the FR_30411, SE_18562 and ES_2180 test images | test (file size) | nothing; disclosed | n/a | same |
| R08 | Phase 0 review: one `ls -la` of `/tmp/ai4b_verify/data2`, its output cut before SI_1696; one `find -name` printed the name; nothing opened | test (file name) | nothing | n/a | same |
| R09 | grid, bin and span constants (LD Appendix B; WS 6.3) | train, val and test size statistics known to the authors | N grid, size bins, span bounds, empty rule | no | design docs |
| R10 | pilot segment counts and NDVI s.d. on FR_11390 and FR_12063 | none (imagery only) | τ, m0 and k ranges | no | WS 6.3 |
| R11 | Phase 0 mask preflight: guards M1–M7, 15 empty, FR_16124 waiver | FR val masks | scored set; halt or continue | no | `results/phase0/mask_preflight_v2.json` |
| R12 | Phase 0 separability gate, NDVI (v1 and v2 runs) | FR val masks | building Track A; choosing NDVI over 24 bands (ADR 0009); the gate caveat C1 wording; cutting (week) and restoring (full) the Amean row, and with it the Holm contrasts A6 − Amean and Amean − A1 | no | `results/phase0/separability_v2.json` |
| R13 | week build: the driver probe of the FR_11390 mask; two 9-chip dry runs (`/tmp/drv_dry`, `/tmp/drv_dry2`) | FR val masks | nothing; quarantined | no | worklog: week-scale build |
| R14 | week sweep runs 1–3: counts on 255 scored chips (pre-fix code) | FR val masks | nothing; superseded and never read | no | same |
| R15 | 255-chip rehearsal in `/tmp/drv_full` (selection, freeze, tables, figures); the reviewer's read of its parameters and flags; the 43- and 255-chip floors checks; the agreement numbers on 43 chips, which the project lead read and reported to Fatimah | FR val masks | no parameter chosen; quarantined | yes: the chip rule (R18) and the decision to allow one grid extension (R23) were made after a reviewer had read the rehearsal's selected parameters and edge flags; the extension values are LD 5.3.c's, fixed before any score. Authorship disclosure: Section 0 | worklog: Fatimah's rulings on the halted sweep |
| R16 | fix engineer: a three-mask smoke run (FR_11390, FR_12063, FR_12606) with placeholder parameters, output deleted | FR val masks | nothing | no | worklog: week-scale build |
| R17 | integrity review: an audit-hook trace confirming the LF selection opened no mask | none | confirmation only | no | same |
| R18 | chip rule: the 12 chips excluded (Section 3.2) | none (image only) | every chip set, every split | decided after R15's scores existed; its stated reasons do not depend on them | worklog: Fatimah's rulings on the halted sweep |
| R19 | week French stress-chip rule (kept as `val-stress.png`) | FR val masks | figure only | no | WS 8.2 |
| R20 | `env_check.py`, the real-file check in the venv | FR val masks | environment gate only (must equal R11) | no | `results/val-full/env_check.json` |
| R21 | full sweep: the validation objective's counts on the 255 scored chips | FR val masks | every val-tuned parameter (A6, A1, Amean, C6, E1, B, KM, GMM) | no | `results/val-full/sweep/` |
| R22 | label-free selections A6-LF, C6-LF-Esp, KM-LF, GMM-LF, from `sweep/LF/` only; C6-LF fixed | none | those rows' parameters | no | `results/val-full/lf_selection.json` |
| R23 | the one logged grid extension (the edge trigger reads val F1; the span trigger reads counts over the label-derived scored set) | FR val masks | which axes extend, once | once, by rule; the decision to allow it came after R15 (see R15) | `results/val-full/extension.json` |
| R24 | SI stress-set screening (≥ 20 non-frame parcels; figure chip) | SI train masks | which chips form the OOD set | no | `results/stress/stress_set.json` |
| R25 | validation evaluation after the freeze: tables, Holm, stratified analysis, sensitivity rows, block bootstrap, figures including the hero pair from the R12 pair table and the F10 crops | FR val masks; gate pair table | reporting only | never | `results/val-full/tables.json` |
| R26 | rehearsal of the test scripts on validation | FR val masks | reproducing the tables exactly; nothing chosen | never | `results/rehearsal/check.json` |
| R27 | SI stress-row scoring | SI train masks | reporting only (OOD row) | never | `results/stress/tables.json` |
| R28 | demo export: reference layers, per-object statuses, chip numbers | FR val masks | display only | never | `data/processed/demo/val/demo_manifest.json` |
| R29 | test read 1 (after the GO) | FR test masks | reporting only | never | `results/test/test_reads.jsonl` |
| R30 | demo export of test chips from read-1 artefacts (`read_1/tuples`, `object_tables`, `ref_rasters`); no mask opened | FR test reference data, as already read by R29 | display only | never | `data/processed/demo/test/demo_manifest.json` |

---

## 19. Not in scope, with reasons
1. **Multi-country row.** 859 chips, about 6.99 GB, over the 5 GB cap (Section 3.5).
2. **24-band reflectance feature, frozen z-scaling, frozen-space gate.** Overridden by the NDVI ruling
   (ADR 0009).
3. **B-vote.** Its question is answered by B − C6 (Section 6.12).
4. **Other LD 4.5 dropped arms:** felzenszwalb/quickshift, DBSCAN, normalised cuts, DTW, temporal CV,
   upsampling, SAM, FTW, the surrogate tree. The **supervised upper bound** contradicts
   "training-free".
5. **Per-pixel structured Ward.** SKW answers the question more cheaply.
6. **Any late arm.** A second sweep, a second extension, a second freeze, a read slot for late arms:
   none of these exist (T-a, T-b).
7. **Persisted merge logs.** About 25 MB per chip, about 6 GB in total, on a 95%-full disk. Logs
   are recomputed instead.
8. **Report, slides, README rewrite, syllabus table, pipeline diagram F2.** The Phase 5 write-up,
   outside this build.
9. **Public hosting, GitHub Pages, git repo.** Each needs Fatimah's calls: the repo, the AI4Boundaries
   licence, the course rules. The demo runs locally.
10. **Unlabelled full Sentinel-2 scenes.** They would need compositing and cloud masking that no ADR
    covers. The unlabelled view uses the 14 LF-only chips.
11. **Test chips in the demo before the read; any test-split access before Fatimah's GO.**
12. **Per-country re-tuning, or any parameter set on Slovenian data.**
13. **GPU, torch, or any trained model.**

---

## 20. Calls made on Fatimah's behalf (open to overrule)
1. The single extension has two triggers: the label-informed edge and the label-free span. It is
   still one logged extension (R23).
2. The cost rule and the extension cap cut later tiers before any core grid value. This is what
   keeps earlier numbers unchanged.
3. Multi-country is not done. Alternative: the first 100 val chips per country (AT 100, ES 100,
   LU 23, NL 100, SE 100, SI 48 = 471 chips, about 3.83 GB) as a fixed-rule sample.
4. B-vote is dropped. C6-LF is kept, at zero cost.
5. KM and GMM run per chip, with k ∈ {2..12} and a minimum mapping unit a ∈ {1, 4, 9, 16, 25, 49}
   as one (k, a) per arm, and no StandardScaler. GMM is initialised from KM's best-of-10 fit
   instead of running 10 inits of its own (Section 21, item 1).
6. SKW is count-matched to A6 and unweighted by pixels. Its equality is proven only at equal
   superpixel sizes.
7. The single-date edge arm is renamed E1.
8. The stratified analysis also runs on validation after the freeze, exploratory and captioned.
9. Demo: 40 seeded chips plus the examples, the stress chip and the LF-only chips; OSM basemap;
   simplification tolerance 10 m. The AI4Boundaries licence is unverified, so the demo stays local.
10. There is one test read. A second needs Fatimah's go and is only for a proven bug or a crash.
11. Pins added: networkx 3.4.2, imagecodecs 2023.3.16 (2023.1.23 has no wheel), pandas 2.2.2.
    Reproduction installs from `requirements.lock`.
12. New output roots, `results/val-full/` and the others; the week's score files are never read.
13. The extension cost cap never halts: a fixed cut order ends with A6's extension alone
    (Section 10.4). The alternative, a halt, would be a label-informed redesign after pass-1 F1.
14. The demo's size rule: arms with a median frozen segment count over 2,000 get layers on the 4
    example chips only; then 20 seeded chips instead of 40.
15. Whether the draft's author read any R13–R15 output is not recorded; the project lead records the
    answer, or "unknown", before G2 (Section 0).

---

## 21. Objections not adopted (as written)

1. **"Set GMM n_init = 10 to match KM."** Adopted in aim, not as written. The aim is equal
   initialisation effort for the two clustering arms. The reviewer measured GMM at 11.37 s per chip
   for 11 fits with one init (FR_11390). Ten inits would cost roughly ten times the fitting part,
   about +100 s per chip, or about 269 × 100 / 3.4 / 60 ≈ 132 min more (an estimate, not measured).
   That would take the 187.8-min projection over 240, and the cost rule would remove E1 first
   (Section 11.3). Instead GMM starts from KM's best-of-10 assignment (Section 6.8). Both arms then
   start from the same 10 k-means++ runs, at about the cost of one GMM fit. The rejected
   alternative, n_init = 10, is item 5 of Section 20: Fatimah may overrule it, and the cost rule
   would then apply.

2. **"State whether the author of build-spec-full.md read any R13–R15 output."** Answered as far as
   it can be known. This revision's author read none (Section 0). The draft's author's reads are not
   recorded, and this revision cannot see them. The project lead records the answer, or "unknown",
   before G2, and T7 prints it.

Every other objection of the review of 2026-12-01 is adopted in the text of the rule it attacked.
