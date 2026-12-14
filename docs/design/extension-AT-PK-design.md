# Extension design: Austria (transfer plus local tuning), Punjab (unscored map tiles), France coverage figure

**Status:** Proposed, 2026-12-03; revised 2026-12-04. Fatimah accepted the recommendations of
Decisions 1–16 on 2026-12-04, subject to the review fixes of `docs/design/extension-AT-PK-REVIEW.md`.
Those fixes are applied in this revision (Section 15 maps each one). On 2026-12-04 Fatimah also ruled
Decisions 15, 17, 18 and the new 19 (Section 13). No decision is open. Once the `PREREG` line is
written, this file becomes the pre-registration for the Austrian test read. It is binding from the worklog `PREREG` line
(Section 2.6), which must be written before the first Austrian validation mask is downloaded.

**Relation to the build authority.** `docs/design/build-spec-full.md` ("BS") still governs France,
the frozen code and every French file. This file governs only the new work: Austria (AT), Punjab
(PK) and the France coverage figure. Nothing here changes a French rule, a French number, a French
file or the frozen code. Where this file reuses a BS rule, it cites the section ("BS 10.4"). Where
it departs from one for Austria, it says so.

**Decisions taken by Fatimah on 2026-12-03, which this design implements:**
1. Austria as **transfer plus local tuning**: (a) France-frozen settings applied unchanged; (b)
   settings selected on Austrian validation by the same rules, frozen, then scored once on Austrian
   test.
2. A few Punjab tiles as **unscored** examples on the web map.
3. A France coverage figure.

She would like A6 to do better against C6. Any A6 change may be developed only on validation data,
and a "beats the baseline" claim can only come from a fresh pre-registered read. French test is
never re-scored.

---

## 0. Summary

1. Austrian validation (305 chips) is used **only** to select local parameters, by the unchanged
   French procedure: same base grids, its own single extension, its own freeze.
2. Austrian test (319 chips) is read **once**. In that one read, both the transfer predictions
   (`configs/frozen_v3.json`) and the local predictions (`configs/at/frozen.json`) are scored on the
   same chips, so every transfer–local contrast is paired.
3. No frozen_v3 configuration's Austrian-validation score is extracted, printed, compared or
   used (Section 2.1 states exactly which such numbers exist on disk and why).
4. The frozen code is reused unchanged. The French sweep, selection, extension and freeze scripts
   already take `--cfg-root`, `--out-root` and `--worklog`, so they run for Austria against
   `configs/at/` and `results/at/val/`.
5. New code lives in a new top-level package, `atpk/`, outside the hashed globs. A pins file records
   its hashes. There is no `frozen_v4.json`.
6. The machine-read Austrian gate lines go in a separate ledger, `docs/at-gates.md`. A second
   `EXTENSION` or `FROZEN` line in `docs/worklog.md` would break French `verify_frozen`.
7. Three hazards are handled:
   - `download.py --split test` currently passes for any country, because the French P1–P5 are all
     met. Frozen code cannot close this, so it is a procedural rule; a breach is **detected** by
     the access-log check AP7 at the next atpk command (Section 2.5);
   - the downloader's 20 GB free-space floor would abort the Austrian test download (Decision 4);
   - `predict_test.py` and `evaluate_test.py` are hard-wired to France, so atpk replaces them.
8. Hypotheses, reading tables and fixed sentences are fixed in Section 6, before any Austrian score
   exists. Every post-read statement is generated mechanically from the Section 6.7 outcome table;
   no reading is left to judgement. No Austrian file is on disk today: `data/raw/ai4boundaries/images/` holds only `FR` and
   `SI`.
9. Punjab: 6 tiles, 2019, March–August. They are built from Sentinel-2 L2A COGs (Element 84 Earth
   Search, no account) on the native UTM 43N grid, approximating the AI4Boundaries compositing
   chain. They are chosen by a seeded rule over three named districts and segmented with frozen_v3
   A6 and C6. They carry an "unscored illustration, no ground truth" caption.
10. Compute: about 5 h of mostly unattended Austrian pre-read compute and about 1 h for the read.
    Downloads: about 4.99 GB for Austria, under 0.1 GB stored for Punjab (more transferred). Django
    comes last.

---

## 1. What is fixed and what the code allows (facts, with sources)

### 1.1 The finished French study
- Freeze: `configs/frozen_v3.json`, sha256 `5582f6e8ad5e45f3e000c6d3df8f62ce87b4c1644e9c93ff7291ba46f5cd0dd4`,
  code_sha256 `5bf9a9ed…38ea4` (worklog `FROZEN-V3`). It has 20 arms.
- Relevant frozen parameters:
  - A6: N 12000, m0 0.16, τ 0.681, flag "edge-limited (N)";
  - A1: month 4 (July);
  - C6: σ_c 0.5, q_hi 0.80, σ_g 1.0, k 0.707, flags edge-limited (σ_c), edge-limited (q_hi),
    baseline under-searched.
- Test read 1 (2026-12-02), 269 scored chips (`results/test/read_1/READINGS.md`):
  - H1 SUPPORTED: masked Δ(A6 − A1) 0.1432 [0.1320, 0.1540];
  - A6 − C6: masked −0.0210 [−0.0319, −0.0095], unmasked +0.0186 [0.0103, 0.0270];
  - A6 XS recall 0.0197; US 0.805; count ratio 0.587.
- Slovenian stress row (`results/stress/tables.md`), 10 SI train chips, French-frozen, median
  non-frame parcel 28–67 px (`stress_set.json`):
  - A6: masked F1 0.1251 [0.0854, 0.1679], US 0.9319, XS recall 0.0127, S recall 0.1579;
  - C6: masked F1 0.1001.

### 1.2 What the frozen code permits
- **Hashed globs.** `select.code_relpaths` hashes every `src/fieldseg/*.py`, every `scripts/*.py`,
  `configs/grids.json`, `grids-full.json`, `grids-full-ext.json`, `chipsets.json`,
  `requirements.txt` and `requirements.lock`.
  - `frozen_run.verify_frozen` refuses on a changed file **and** on any file in those globs that
    the freeze does not list ("code file not in the freeze").
  - It also refuses on any installed distribution that `requirements.lock` does not list.
  - Consequence: no new file in `src/fieldseg/` or `scripts/`, and no new package in `.venv`.
- **Path hooks.** Every script that calls `protocol.add_path_args` takes `--cfg-root`,
  `--out-root` and `--worklog`:
  - `sweep_val.py`, `select_lf.py`, `select_params.py`, `extend_grids.py` and `evaluate_val.py`
    read their chip sets only from `<cfg>/chipsets.json` and their grids from `<cfg>/grids-full*.json`;
  - they write only under `<cfg>` and `<out>` (checked by grep: no hard-coded `results/` path in
    these five scripts);
  - the dry run used this hook (README "Dry run").
- **Chip paths** are country-neutral: `protocol.Paths.img/msk` use `fid[:2]`.
- **Worklog line rules** (`protocol.py`):
  - `check_single_extension` requires **exactly one** line beginning
    `EXTENSION grids-full-ext.json sha256=` in the worklog it is given;
  - `current_freeze` takes the highest-numbered `frozen(_v<n>).json` in the cfg directory, and
    accepts it only if a line beginning `FROZEN ` or `FROZEN-V<n> ` records its hash.

### 1.3 France-specific pieces, file by file

| File | France-specific content | Effect on Austria | Remedy |
|---|---|---|---|
| `manifest.py` | `EXPECTED_FR_SPLIT_COUNTS`; `EXCLUDED_FILE_IDS` (no AT id) | none: AT rows are already validated by `load_manifest` (URL pattern by country code), and `select(country="AT")` works | reuse |
| `download.py` | CLI floor `MIN_FREE_BYTES_DEFAULT = 20 GB`, no CLI override; the `--split test` gate calls the **French** `test_preconditions`, which are all met since read 1 | the CLI would download AT test files today with no new GO; the 20 GB floor aborts the AT test download (Section 8.2) | the CLI is never used for AT; `atpk/at_download.py` calls `download_chips(..., min_free_bytes=X)` behind its own gate |
| `io.py` | none; reads but does not check the CRS; enforces the time axis and the ±10 m steps | serves AT and PK unchanged | atpk adds an explicit EPSG:3035 check for AT |
| `features`, `track_a`, `cews`, `trackb`, `skarms`, `floors`, `metrics`, `aggregate`, `contrasts`, `strata`, `frozen_run` | none | reuse by import | reuse |
| `select.py` | `lf_ids()` hard-codes FR (not used by the scripts, which read `chipsets.json`); `SCORED_EXCLUDE = {FR_16124}` (harmless); `build_grids_full` writes `n_scored 255` | AT needs its own grids file with AT counts | `atpk/at_grids.py` |
| `protocol.py` | GO, EXTENSION, FROZEN and PREDICTIONS prefixes; `label_touch.json` path; scripts call `require_touch` with French row ids (R21, R23, R25) | AT lines must not use French prefixes in `docs/worklog.md` | separate ledger `docs/at-gates.md`; AT rows checked by atpk before each reused script runs |
| `report.py` | titles "France validation" / "France test split"; French C1 and Limits text | AT tables would be mistitled | `atpk/at_tables.py` builds and titles the AT tables |
| `scripts/chipsets.py` | FR only; halts unless the 12 French exclusions; asserts 269/255/14; no `--cfg-root` | unusable for AT | `atpk/at_chipsets.py` |
| `scripts/predict_test.py` | `country="FR"` hard-coded | unusable for AT | `atpk/at_predict.py` |
| `scripts/evaluate_test.py` | row R29; French val tuples for the val–test drop; P5 reads `results/rehearsal/check.json`; French titles | unusable for AT | `atpk/at_read.py` |
| `scripts/stress_screen.py`, `evaluate_stress.py`, `make_figures.py` | SI or FR | not used | none |
| `webapp/fieldexport/polygons.py`, `rasters.py` | `EPSG:3035` hard-coded as the source CRS | correct for AT (EPSG:3035), wrong for PK | a new CRS-aware export module for PK (Section 9.10) |

---

## 2. Integrity

### 2.1 Split roles

| Split | Role | Labels read | When |
|---|---|---|---|
| AT train (1,467) | unused. Too large for the disk (about 11.6 GB) and not needed: nothing is trained | never | never |
| AT val (305) | **local selection only**: chip sets, sweep, label-free selection, the single extension, the freeze, the rehearsal of the AT read code | yes (rows R38–R41, R44) | after `PREREG` |
| AT test (319) | **one read**, scoring both freezes (transfer T = frozen_v3; local L = AT freeze), and A6-px if built | yes, once (row R45) | after `GO AT-test-read` |
| FR val (269 LF / 255 scored) | already consumed by the French selection. Reused for: the rehearsal of the transfer path (no new information: it reproduces `results/rehearsal/tables.json`); A6-px τ selection only (R42), if Decision 7 allows it. The algorithm of Section 7.1 does not change after any A6-px score | yes (R44; R42 if A6-px) | any time after code; R42 only after the Stage E1 A6-px probe result is logged |
| FR test | **sealed. Never re-scored, never re-opened.** The masks and read-1 reference rasters are already sealed outside the project (Section 2.4). Of the remaining read-1 artefacts, the image-only `results/test/predictions/chips.json` (`predicted`, `centres`) is used for the coverage figure (Section 10). Label-derived files are read only by the one-time display export of Section 2.9 (R30, R47; Stage H). Nothing else | no new read; R30/R47 display export only | Stage H only (Section 2.9) |

**Why transfer is scored on AT test and not on AT val.**
- A transfer score on AT val would be a second "transfer number" that a person sees before local
  tuning. It cannot change the transfer parameters, which are frozen. It could influence the
  choices still open before the AT freeze: which arms to tune, whether to build A6-px, how to word
  readings.
- Scoring transfer and local on the **same** AT test chips gives a paired contrast,
  local − transfer ("what local tuning bought"). Different chips for the two would not.
- Rule: **no frozen_v3 configuration's AT-validation score is extracted, printed, compared or
  used.** What exists on disk anyway, stated plainly:
  - The AT base grids are the French base grids, so the AT sweep files and the reused
    `select_params.py`'s `selection.json` (which stores the full F1 vector per arm,
    `sel_to_json`, scripts/select_params.py:72-77) necessarily contain the AT-validation F1 of
    every frozen_v3 configuration that lies in the AT grid: at least A1^T and Amean^T, and A6^T
    if the AT extension adds N 12000.
  - The AT `evaluate_val` tables (R44) contain every arm whose parameters coincide in both freezes
    (at least C6-LF, fixed constants in both).
  - These are selection numbers. No script, table or person indexes them at a frozen_v3
    configuration. `at_tables.py` and every atpk script refuse an argument naming
    `configs/frozen_v3.json` together with an AT validation chip set, except the rehearsal's
    T := L mode, which loads only the AT freeze (Section 5.6). The val–test drop has no T row.

**Why one read and not two.** Transfer predictions could be scored earlier, since they do not
depend on AT val. But a transfer result seen before the AT freeze would expose the AT test labels'
verdict on A6 versus C6 before local tuning ends. One read after both freezes keeps both results
blind.

### 2.2 Prior exposure of Austrian data (disclosed, not remedied)
- **R05:** `test.csv` was read in full during research, and it holds label-derived per-chip pixel
  counts for **every** country's test chips, Austria included.
- **R04:** the empty-mask census of every test mask, by file size (44 empty across all countries).
- **R09:** the grid and size constants were fixed by authors who knew train, val and test size
  statistics. The research notes quote a median of about 45 px per field, measured on a few AT
  train tiles; it is not established for the AT split.
- The research notes also hold Austria-wide aggregates computed over all splits, test included
  (80 empty tiles; a median of 156 parcels per cell), derived from R04/R05. Neither number may
  enter any Austrian threshold, caption or projection; planning uses French rates (Section 5.1).
- Nothing in this design is chosen from those reads. This design's author did not open `test.csv`.
- Every Austrian chip id named in the research notes is in **train**, checked on the URL list's
  `split` column only: AT_1433, AT_7660, AT_4830, AT_608, AT_7502. No AT val or AT test chip was
  opened by anyone, so no Austrian chip needs excluding by name. `EXCLUDED_FILE_IDS` is untouched.

### 2.3 Predict, then score: the Austrian test protocol
These steps run only after the preconditions of Section 2.5.
1. `atpk/at_download.py --split test --kind images`:
   - runs `manifest.select(records, country="AT", split="test", allow_test=True, reason="atpk:
     <≥ 20 chars>", access_log=docs/test-split-access.log)`, which appends a logged line;
   - writes the selected ids to `results/at/test/test_ids.json` (the only AT test id list; later
     steps read it and do not call `manifest.select` again until the read);
   - then calls `download_chips(kind="images", min_free_bytes=<Decision 4>)`.
2. `atpk/at_predict.py`:
   - It refuses if any AT test mask or `.part` file exists for any id in `test_ids.json`, checked by
     name with `os.path.exists`; nothing is opened or listed.
   - Per test chip, sorted: `io.load_chip` guards, the EPSG:3035 check and the chip rule (each
     excluded and logged). Then:
     - `frozen_run.predict_split(chips, results/at/test/predictions/T, frozen_v3)`;
     - `predict_split(chips, .../L, configs/at/frozen.json)`;
     - the A6-px and C6x frozen settings, if built, through `atpk/a6px.py` → `.../X/`. X cannot
       go through `segment_frozen`, which raises on an unknown arm (src/fieldseg/frozen_run.py:181),
       so `a6px.py` writes the equivalent `X/chips.json` (`predicted`, `centres`, `exclusions`,
       `arms`).
   - `predict_split` writes one `chips.json` and one `MANIFEST.sha256` per freeze directory
     (frozen_run.py:245-267).
   - **Binding the freezes to the predictions (B3).** Before the top-level manifest, `at_predict.py`
     writes `predictions/freezes.json` = `{"T": <sha256 of the freeze file it loaded>, "L": …,
     "X": … | null, "atpk_pins": <sha256 of configs/at/atpk_pins.json>}`. It also writes
     `predictions/structure.json`: the block-bootstrap cluster count and largest cluster on the
     predicted set (image-only centres; review N1).
   - Then it writes one top-level `predictions/MANIFEST.sha256` with `frozen_run.write_manifest`
     and prints `h_pred`, the sha256 of that file. `write_manifest` lists every file in the tree
     except files named `MANIFEST.sha256` (frozen_run.py:235-242), so it covers every prediction
     npz, every per-freeze `chips.json`, `freezes.json` and `structure.json`. The per-freeze
     manifests are not themselves listed; nothing depends on them.
   - The project lead writes the worklog line `PREDICTIONS AT-test h_pred=<hex>` before any mask
     download. That line must not start with the French prefix `PREDICTIONS test h_pred=`, and
     it does not.
3. `atpk/at_read.py --predictions-sha256 <h_pred>` is the read. **It downloads the AT test masks
   itself**, after its started line. No separate mask-download step exists, so the mask download
   is formally part of the read (as BS 12.3.1 treats it):
   - It refuses unless the Section 2.5 preconditions hold, `h_pred` recomputes, and the worklog
     `PREDICTIONS AT-test` line matches.
   - It refuses unless `predictions/freezes.json` (inside h_pred) gives T, L and X hashes equal to
     the freeze files on disk **and** to the hashes in the `GO AT-test-read` line, and unless each
     of `T/`, `L/` and `X/` has a `chips.json` whose `arms` equals the arm list of the freeze it
     names. X is null in both places, or a hash in both.
   - It refuses if `results/at/test/test_reads.jsonl` already holds a counted read 1, unless it is
     given `--read 2` and the worklog holds `GO AT-test-read-2 (Fatimah, `.
   - **Pre-started checks (B2, F5).**
     - By name only (`os.path.exists`; nothing opened or listed), no AT test mask and no `.part`
       file exists for any predicted id.
     - The `download_chips` projection, computed the same way (free bytes − n_missing × 250,000,
       `MASK_BYTES_ESTIMATE`, src/fieldseg/download.py:42), is at least the floor + 1 GB.
     - Otherwise it refuses with exit 2 and writes no started line.
   - No HEAD request, size query or listing of any AT test mask URL or directory is made by any
     atpk code before the started line. A mask's size is label information (an empty mask is
     2,311 B), which is how R04 counted empties.
   - It appends and fsyncs `{"read": 1, "utc", "atpk_sha256", "frozen_T_sha256", "frozen_L_sha256",
     "frozen_X_sha256" | null, "h_pred", "status": "started"}` **before any AT test mask is
     downloaded or opened**. The freeze hashes are taken from `freezes.json`.
   - Then it runs `manifest.select(country="AT", split="test", allow_test=True, reason="atpk: …",
     access_log=...)` (logged) and `download_chips(kind="masks", min_free_bytes=<Decision 4>)` for
     the predicted ids.
   - **Void read (F5).** A started read is void only if `download_chips` stopped at its projection
     check before making any request. Its report must show `aborted: true`, an `abort_reason`
     beginning "projected free space", `n_downloaded == 0`,
     `n_failed == 0`, an empty `failures` list, `n_already_present == 0`, and every file counted in
     `n_skipped_aborted` (download.py:327-333). `at_read.py` then appends `status: "void"` with the
     report, and stops. A re-run is read 1 again, after the project lead writes the worklog line
     `AT-test-read void (<reason>)`. **Every other started read counts**, including a network
     failure or a per-file abort. `download_chips` deletes a `.part` that fails verification
     (download.py:246-249) and counts only verified files, so absence on disk does not prove that
     no byte arrived. A re-run of a counted read is read 2 under `GO AT-test-read-2`.
   - It runs the mask guards and `check_alignment` on every chip. Empty and guard-failed chips are
     excluded and logged, identically for every arm and both freezes.
   - It scores only the hashed predictions and computes the items of Section 6.
   - It writes `results/at/test/read_1/`:
     - `tables.json`, `tables.md`, `summary.json`;
     - `tuples/{T,L,X}/<arm>.npz`;
     - `ref_rasters/<fid>.npz`;
     - `object_tables/` (gzip JSON, demo arms only; Section 8.3);
     - `MANIFEST.sha256`.
   - It then appends `status: "completed"`.
4. Any invocation that downloads or opens an AT test mask is the read, a crash included (BS
   12.3.3), except the void case above. `at_download.py` refuses `--split test --kind masks`
   outright. A second read needs `GO AT-test-read-2 (Fatimah, ` and is allowed only for a proven
   evaluation bug or a crash. Both outputs are reported.
5. **After the read (B2).**
   - After the completed line, the audit hook refuses every AT test mask in every atpk process,
     except `at_read.py --read 2` under a `GO AT-test-read-2` line.
   - At Fatimah's word, the AT test masks are then sealed outside the project with the 2026-12-03
     French procedure: copy to `<path-to-sealed-folder>/ai4boundaries-AT-test-masks/`
     with a SHA256SUMS file, verify every copy, remove the originals.
   - `results/at/test/read_1/ref_rasters/` is sealed the same way once R46 (the AT demo export) has
     run.

### 2.4 How the French sealed labels stay untouched
- **The French test labels are already out of the project.** On 2026-12-03, before this design
  was written, they were moved (worklog bullet "Seal, decisions and new direction, 2026-12-03"):
  - all 296 French test masks were copied, checksum-verified, to
    `<path-to-sealed-folder>/ai4boundaries-FR-test-masks/` and removed from
    `data/raw/ai4boundaries/masks/FR/`, which now holds only the 281 French validation masks;
  - the 269 read-1 reference rasters were copied, checksum-verified, to
    `<path-to-sealed-folder>/FR-test-read1-ref_rasters/` and removed from
    `results/test/read_1/ref_rasters/`. `results/test/read_1/MANIFEST.sha256` still lists them.
- **Audit hook.** Every atpk entry point still installs an audit hook (`sys.addaudithook`, the same
  mechanism as `protocol.install_label_free_guards`). Nothing in the project can open a French
  test label today, but the hook still adds protection: the French `download.py --split test` gate
  is open (Section 1.3), so a mistaken command could re-download French test masks into
  `masks/FR/`. The hook refuses to open:
  - any path under `data/raw/ai4boundaries/masks/FR/` whose id is not in `configs/chipsets.json`'s
    `lf.ids` (the 269 FR val LF chips). This catches any re-downloaded French test mask;
  - any path under `<path-to-sealed-folder>/` (both sealed folders) and any
    path under `results/test/read_1/ref_rasters/`;
  - any path under `masks/AT/` for an AT test id (the `.part` file included) before
    `results/at/test/test_reads.jsonl` holds a `started` line. `at_read.py` writes that line
    before its own mask download (Section 2.3 step 3), so the hook never blocks the read itself;
  - any AT test mask after the `completed` line, except in `at_read.py --read 2` (Section 2.3
    step 5);
  - any path under `data/processed/demo/test/` (display layers derived from French test labels;
    Section 2.9) and any path under `data/processed/demo/at-test/` (the AT reference outlines from
    R46).
- **Unseal marker.** Every atpk entry point refuses to start while `results/test/read_1/UNSEALED`
  exists (Section 2.9).
- **What the hook covers, exactly (F11).**
  - It covers Python-level `open` in atpk processes and their forked workers only.
  - It does not cover `subprocess` children (the five reused French scripts, which `at_run.py`
    starts as subprocesses) or C-level opens (h5py, GDAL/rasterio). Masks are read with
    `tifffile`, which opens through Python, so the hook sees them. No atpk code opens a mask with
    rasterio.
  - The reused scripts are protected by their own chip lists (they read only
    `configs/at/chipsets.json`) and by AP7's detection check. Running them other than through
    `at_run.py` is a procedural breach, not a code-prevented one.
- **Id guard.**
  - In test mode, `at_read.py` and `at_predict.py` accept only ids that start with `AT_` and come
    from the logged AT test selection.
  - In `--rehearse-val` mode they accept only ids in the LF list of the `chipsets.json` for the
    path being rehearsed:
    - `configs/chipsets.json` (French validation) for the transfer path T;
    - `configs/at/chipsets.json` (Austrian validation) for the local path L.
  - Any other id is refused. A French test id is therefore impossible in every mode.
- **Display-only reads.** The coverage figure reads only `configs/chipsets.json` (`lf`, `centres`)
  and `results/test/predictions/chips.json` (`predicted`, `centres`), both image-derived. It reads
  no exclusion list, no mask and no reference raster, so it is not a label touch.
- **No atpk step needs a sealed file.** If one ever seems to, the step stops and asks Fatimah.
  Unsealing is her decision alone.
- **Integrity checks around FR files.**
  - `verify_frozen(frozen_v3)` is called at the start of every AT stage. It must still pass, which
    proves no frozen file changed.
  - The French files `results/test/test_reads.jsonl`, `results/test/read_1/` and
    `results/rehearsal/` are never written by atpk or any analysis. The only writes to
    `results/test/read_1/` are those of the Section 2.9 window (the `UNSEALED` marker and the 269
    working copies), both removed at its end.

### 2.5 Austrian test preconditions (checked by code in `atpk/at_protocol.py`)
- **AP1.** `docs/worklog.md` holds a line beginning `GO AT-test-read (Fatimah, `. The project lead
  writes it only from Fatimah's own words.
- **AP2.**
  - `verify_frozen(frozen_v3)` passes on the French roots.
  - `verify_frozen(configs/at/frozen.json, out=results/at/val, cfg=configs/at,
    worklog=docs/at-gates.md)` passes.
  - `configs/at/atpk_pins.json` recomputes: the sha256 of every `atpk/*.py`, of this file, of ADR
    0014, of both freezes and of the A6-px freeze if one exists.
  - Every `.py` entry in the AT freeze's `code_files` equals frozen_v3's. This proves the same
    pipeline code produced both freezes.
- **AP3.** `docs/worklog.md` holds a line beginning `AT-TEST-SCRIPTS reviewed (independent review, `
  that contains the sha256 of all six guard and read files: `atpk/common.py`,
  `atpk/at_protocol.py`, `atpk/at_download.py`, `atpk/at_predict.py`, `atpk/at_read.py` and
  `atpk/at_tables.py`. Each of the three entry scripts recomputes all six and refuses on any
  mismatch. If A6-px is built, `atpk/a6px.py` is a seventh hash on the same line.
- **AP4.** `results/at/rehearsal/check.json` holds `"exact": true`, the AT freeze sha256 and the
  frozen_v3 sha256, and the two Section 6 rehearsal outputs exist with their identity checks
  passed (Section 5.6).
- **AP5.** `configs/label_touch.json` holds row R45 (`protocol.require_touch`). R46, the later demo
  export, is checked by the export, not by the read.
- **AP6.** If Decision 7 approved A6-px, then either `configs/at/a6px_frozen.json` exists and is
  named in the GO line, or the worklog holds an `A6-px dropped (probe guard)` line written before
  any A6-px selection or score file existed, as Section 7.3 point 3 requires.
  - A drop line is refused once any A6-px **selection or score** file exists under
    `results/fr-a6px/` **or** `results/at/a6px/`.
  - The E1 probe writes only its timing, to `results/at/a6px-probe/timing.json`, and the worklog
    line `A6-px probe …` (Section 2.6). Neither counts as a score.
  - `a6px.py` refuses R42 and R43 without the `A6-px probe` line, and refuses R43 before
    `results/fr-a6px/selection.json` exists.
- **AP7 (access-log check; B2, N4).** `docs/test-split-access.log` has the fields utc, country,
  split, n, limit, argv, reason (src/fieldseg/manifest.py:214-222). The check reads only those:
  - **FR test lines:** exactly the three read-1 lines of 2026-12-02 (utc 11:23:35, 11:25:48,
    11:42:52). Any other FR test line is a refusal.
  - **AT test lines (ordinal rule):** the first AT test line in the log must be the select line
    of `atpk/at_download.py --split test`, which runs only after AP1 (the GO line) holds. Any AT
    test line before it is a refusal. After it: no second `atpk/at_download.py` line, at most one
    line per permitted read naming `atpk/at_read.py` (two for a void read 1 plus its re-run), and
    none naming anything else. Each line's reason begins `atpk:`. (Timestamps are not compared:
    the GO line carries a date only.)
  - Any other line is a refusal (exit 2) and is reported to Fatimah.
  - AP7 is checked by `at_download.py`, `at_predict.py`, `at_read.py` and `at_run.py` at every
    Austrian stage, so a stray French or Austrian test call is seen at the next atpk command.
- The download wrapper (`--split test --kind images`), `at_predict.py` and `at_read.py` refuse
  (exit 2) unless AP1–AP7 hold.
- **Rule.** `src/fieldseg/download.py --country AT --split test`, `scripts/predict_test.py` and
  `scripts/evaluate_test.py` are **never** run for Austria. Each would pass or misbehave under the
  French gate, which is already open. Frozen code cannot prevent it, so this is a procedural rule.
  A breach is **detected** by AP7, because every test-split `select` writes a line with its argv
  to `docs/test-split-access.log` (manifest.py:213-226).

### 2.6 Gate lines and ledgers (exact formats; no model names)
**`docs/worklog.md`.** Narrative, GO lines and the read record. Written by the project lead. GO
lines are written only from Fatimah's own words.
- `PREREG AT-PK design sha256=<hex> adr0014 sha256=<hex>`: written after Fatimah accepts this design
  and **before the first AT val mask download**.
- **Frozen text after PREREG.** Decisions 15, 17, 18 and 19 were ruled on 2026-12-04, and the
  rulings are written into Section 13, **before** the `PREREG` line. After `PREREG`, neither this file nor ADR 0014 is
  edited at all, the ADR Status line included. A later acceptance is recorded only as a worklog
  line `ADR 0014 accepted (Fatimah, YYYY-MM-DD)`. (The hash locks below and AP2's pins would
  otherwise refuse every later stage.)
- **Amendments (F10).**
  - **No amendment is possible after the first AT validation mask download.** `at_chipsets.py`
    stage 2 (the first mask download) records the sha256 of the design file and of ADR 0014 in
    `results/at/val/mask_preflight_at.json`. Every later atpk stage refuses unless both files
    still have those hashes and they equal the hashes on the `PREREG AT-PK design` line.
  - Before that download, an amendment is a new file `docs/design/extension-AT-PK-design-amend-<n>.md`
    with its own `PREREG AT-PK amend-<n> sha256=<hex>` line. It must list every label-derived fact
    seen since the previous `PREREG` line (with these rules, there can be none: no AT label is read
    before the first mask download).
  - A defect found later is handled only by the BS 10.5a refreeze rule (parameters byte-identical)
    or waits for Fatimah's written ruling, recorded as a worklog line `AT-RULING (Fatimah, YYYY-MM-DD):
    "<words>"`. A ruling never changes Section 6.
- `GO AT-sweep (Fatimah, YYYY-MM-DD): "<Fatimah's words>"; projection <m> min; memory available <g> GB`.
- `GO AT-extension-sweep (Fatimah, YYYY-MM-DD): "<words>"; projected <m> min after cuts (cap 120)`.
- `A6-px probe YYYY-MM-DD: mean <s> s per chip (first 6 AT LF chips)`: written at Stage E1 (R6).
- `A6-px dropped (probe guard) YYYY-MM-DD: mean <s> s per chip > 30 s`: only before any A6-px
  selection or score file exists (Section 7.3).
- `AT-TEST-SCRIPTS reviewed (independent review, YYYY-MM-DD): <verdict>; common.py sha256=<hex>
  at_protocol.py sha256=<hex> at_download.py sha256=<hex> at_predict.py sha256=<hex> at_read.py
  sha256=<hex> at_tables.py sha256=<hex> [a6px.py sha256=<hex>]; report <path>`.
- `GO AT-test-read (Fatimah, YYYY-MM-DD): "<Fatimah's words verbatim>". AT read 1; transfer
  configs/frozen_v3.json sha256=5582f6e8ad5e45f3e000c6d3df8f62ce87b4c1644e9c93ff7291ba46f5cd0dd4;
  local configs/at/frozen.json sha256=<hex>; A6-px configs/at/a6px_frozen.json sha256=<hex> | none;
  pins configs/at/atpk_pins.json sha256=<hex>; pre-registration sha256=<hex>.`
  The pre-registration hash is the sha256 of `docs/design/extension-AT-PK-design.md` exactly as
  hashed on the `PREREG AT-PK design sha256=` line. `at_read.py` (and `at_predict.py`) check that
  it equals that PREREG value and the file's current sha256, and refuse otherwise.
- `PREDICTIONS AT-test h_pred=<hex>`: nothing may follow the hex.
- `AT-test-read void (<reason>)`: only for a void read (Section 2.3 step 3).
- `GO AT-test-read-2 (Fatimah, `: a proven bug or a crash only.
- `GO PK-tiles (Fatimah, YYYY-MM-DD): "<words>"; pilot <bytes> transferred, <min> min`.
- `GO FR-test-demo-unseal (Fatimah, YYYY-MM-DD): "<words>"`, then `FR-REF-UNSEAL start (…)`, and
  `FR-REF-UNSEAL end (…)` or `FR-REF-UNSEAL aborted (<reason>)` (Section 2.9).
- A copy of every AT ledger line, prefixed `- AT ledger: `. It must **never** begin with
  `EXTENSION`, `FROZEN`, `GO test-read`, `PREDICTIONS test` or the French review prefix
  (`protocol.REVIEW_PREFIX`).

**`docs/at-gates.md`.** A new file holding the machine-read AT lines. It is passed as `--worklog` to
every reused French script for Austria, and holds only lines in the French formats:
- `EXTENSION grids-full-ext.json sha256=<hex>`: exactly one, the AT extension;
- `FROZEN frozen.json sha256=<hex> code_sha256=<hex>`: the AT freeze;
- `FROZEN-V<n> frozen_v<n>.json sha256=<hex> code_sha256=<hex>`: only if a BS 10.5a-style AT
  refreeze happens.

It never holds a French line, and `docs/worklog.md` never holds an un-prefixed AT copy. The AT
freeze is `configs/at/frozen.json`, **never** `configs/frozen_v4.json`: `current_freeze` would treat
a `frozen_v4.json` in `configs/` as the French refreeze chain.

### 2.7 Label-touch rows: Fatimah appends them
- `configs/label_touch.json` is append-only, and implementers may not edit it. **Fatimah appends** the rows
  of Appendix A verbatim, by hand, before the step that needs each one. Each atpk step calls
  `protocol.require_touch(root, "<id>")` and refuses until its row exists.
- The ids are fixed now (R36–R47; R42 and R43 only if A6-px is approved; R47 is the one-time
  French unseal of Section 2.9). If an id is taken when
  Fatimah appends, the next free ids are used, and the constants in `atpk/common.py` change **before**
  any code runs.
- Appending rows keeps the French freeze valid: `verify_frozen` checks only that the first 35 rows
  (the prefix at the freeze) are unchanged.
- The reused French scripts also check their own French row ids (R21, R23, R25), which exist.
  Their AT touch is recorded by the AT rows, and `atpk/at_run.py` refuses to call a reused script
  until the matching AT row exists.

### 2.8 Logs
- `docs/test-split-access.log`: shared and append-only. AT lines carry country `AT`.
- `results/at/test/test_reads.jsonl`: AT only. The French `results/test/test_reads.jsonl` is never
  written.
- `results/at/rehearsal/rehearsal_reads.jsonl`: the AT read code's rehearsals.

### 2.9 One-time unseal for the French test demo export (Decision 17, ruled 2026-12-04: option b)
Fatimah chose option (b) on 2026-12-04, against the design's recommendation of (c). The read-1
reference rasters are unsealed **once**, for one logged, display-only French test demo export
(R30, the export that was planned for read 1 and never run), and then re-sealed. This subsection
fixes the procedure.

**When: the first step of Stage H, after the Austrian read is complete.** Why this is the safest
time:
- **One unseal only; the export code is pinned (R1).** `build.py`, `polygons.py` and `rasters.py`
  are not edited (Section 3.2). Their sha256 on 2026-12-04 are
  b38b1aae42b6463118345948cdf0c121958c694b75e11870849898dc23305160,
  e7fc9707adcc0844488de67b37927edb13aa9ffc3a393c24aaf4c1d8439a9a91 and
  5c544e57d915f1d51430ca75e61d6a8aaa1fea48e8df7fc7445f2b34534fa035. Step 0 checks all three, and
  any mismatch stops the unseal. `banners.py` may gain new keys only; its `"test"` string stays
  byte-identical. The unseal is in Stage H so that every other layer is final.
- **No overlap with Austrian integrity rules.** After Stage F, no Austrian test-stage atpk process
  remains to be run, and the `UNSEALED` marker refuses every atpk entry point. The unseal
  window then cannot overlap any step whose integrity depends on the French rasters being absent.
- **Django is built last anyway** (Section 11), so every layer is built once from final artefacts.
- The French test images (2.33 GB), predictions and read-1 `object_tables` and `tuples` stay on
  disk until then; they are inputs of the export.

**Who appends which label-touch row.** R30 already exists in `configs/label_touch.json` (dated
2026-12-01): "demo export of test chips from read-1 artefacts (read_1/tuples, object_tables,
ref_rasters); no mask opened", and `build.py --split test` refuses without it. **Fatimah appends
R47** (Appendix A) by hand before the unseal. It records the custody event: the rasters leave the
sealed folder once, for this export only. The id R47 is reused: the earlier R47 draft for the
coverage figure was never appended and is void since Decision 15.

**The steps (project lead; one sitting, target under 30 minutes; nothing else runs).**
0. **Preconditions.**
   - Fatimah's worklog line `GO FR-test-demo-unseal (Fatimah, YYYY-MM-DD): "<Fatimah's words>"` exists.
   - Rows R30 and R47 exist.
   - Stage F is complete (`results/at/test/test_reads.jsonl` holds `completed`).
   - `verify_frozen(frozen_v3)` passes.
   - `free -g` ≥ 4 GB, and the export's 300 MB size cap fits the free disk.
   - The sha256 of `webapp/fieldexport/build.py`, `polygons.py` and `rasters.py` equal the three
     values pinned above (R1).
   - In `results/test/read_1/`, `grep -v '  ref_rasters/' MANIFEST.sha256 | sha256sum -c --quiet -`
     exits 0. In `results/test/predictions/`, `sha256sum -c --quiet MANIFEST.sha256` exits 0.
   - `data/processed/demo/test/` does not exist.
   - The webapp tests (`webapp/tests`) pass.
   - No AT test mask exists under `masks/AT/` (checked by name), or Fatimah has recorded in the
     worklog that the masks stay until later. No `GO AT-test-read-2` line is waiting for a
     completed read 2.
   - The project lead lists running processes with `ps -eo pid,args` and records that no project
     Python process is running: no atpk entry point, no reused French script, no Django server, no
     other export. If any is running, stop and ask; never `pkill`.
1. **Open the window.**
   - Write the marker file `results/test/read_1/UNSEALED` (JSON: utc, the GO line, the purpose
     "R30 display-only export").
   - Write the worklog line `FR-REF-UNSEAL start (YYYY-MM-DD HH:MM UTC): 269 ref_rasters for R30
     export; build.py sha256=<hex>; polygons.py sha256=<hex>; rasters.py sha256=<hex>; sealed
     SHA256SUMS sha256=<hex>; MANIFEST.sha256 sha256=<hex>`.
2. **Verify the sealed masters before copying.**
   - In `<path-to-sealed-folder>/FR-test-read1-ref_rasters/`,
     `sha256sum -c SHA256SUMS` reports 269 OK and nothing else.
   - The 269 lines of `SHA256SUMS` equal the 269 `ref_rasters/<fid>.npz` lines of
     `results/test/read_1/MANIFEST.sha256`, compared as the set of (sha256, file basename) pairs,
     with the `ref_rasters/` prefix stripped from the MANIFEST side (with `awk` and `diff`; the diff
     is empty). The worklog does not record the name format of `SHA256SUMS`, so the basename is
     compared.
   - Any mismatch: stop, remove the marker, write `FR-REF-UNSEAL aborted (<reason>)`, and report to
     Fatimah. Nothing is copied.
3. **Copy, never move.** Copy the 269 files into `results/test/read_1/ref_rasters/`. The sealed
   folder is only read; it stays the master. In `results/test/read_1/`,
   `grep ' ref_rasters/' MANIFEST.sha256 | sha256sum -c -` reports 269 OK.
4. **Export (R30).** `webapp/fieldexport/build.py --split test --frozen configs/frozen_v3.json
   --predictions results/test/predictions --read-dir results/test/read_1 --images-dir
   data/raw/ai4boundaries/images/FR --out data/processed/demo/test`, run with
   `.venv/bin/python -I -B` from the project root, the same way as the validation export (R28).
   - It verifies `read_1/MANIFEST.sha256` and the predictions manifest itself
     (`verify_hash_manifest`), refuses without R30, and never calls `io.load_mask` on a test chip.
   - It is not an atpk process: it does not import atpk and installs no atpk hook, so it needs no
     exemption from the atpk audit hook. The hook's refusal of `results/test/read_1/ref_rasters/`
     stays unconditional.
   - It calls no `manifest.select`, so it writes no line to `docs/test-split-access.log`, and AP7 is
     unaffected.
5. **Re-seal.**
   - In the sealed folder, `sha256sum -c SHA256SUMS` again reports 269 OK: the masters were not
     touched.
   - Delete the 269 working copies and the empty `results/test/read_1/ref_rasters/` directory.
     Confirm that the directory no longer exists.
   - Delete the marker file.
   - Write the worklog line `FR-REF-UNSEAL end (YYYY-MM-DD HH:MM UTC): export
     data/processed/demo/test/demo_manifest.json sha256=<hex>; 269 working copies removed; sealed
     SHA256SUMS verified 269 OK`.
   - If the export failed, step 5 still runs at once, and `data/processed/demo/test/` is also
     deleted. This is part of the logged procedure under the GO line. A second attempt needs a new
     `GO FR-test-demo-unseal` line and repeats steps 0–5.

**What the export may compute (R2).** It computes no score, aggregate, CI or contrast, and opens
no mask. From the stored read-1 artefacts it derives display values only:
- per-chip metric values from the stored tuple counts through `aggregate.METRICS`
  (`chip_numbers`, webapp/fieldexport/build.py:85-94), for all 269 scored chips;
- polygon geometry, areas and NDVI means of the predicted segments and of the reference fields
  (`polygonize`, and `xlayer.label_trajectories` on the reference raster, build.py:221);
- match statuses copied from `object_tables`.

`metrics.object_tables` is never called on a test chip: every layer arm's tables come from
`read_1/object_tables`. `verify_hash_manifest(read)` hashes all 269 copies, but only the detailed
chips (at most 44) are decoded. Nothing is chosen from any of these values. The banner is the
existing "France test split: results, read once".

**Guard against any other reader while the rasters are unsealed.**
- **Code (atpk).** Every atpk entry point, `at_run.py` included, refuses to start while
  `results/test/read_1/UNSEALED` exists (test AT-T3b). The atpk hook also refuses every path under
  `results/test/read_1/ref_rasters/` unconditionally.
- **Procedure.** The process check of step 0 is repeated just before step 5. Nothing else is
  started during the window. No reused French script reads `ref_rasters` (only
  `evaluate_test.py` wrote them, and it is never run again).

**What remains afterwards.** `data/processed/demo/test/` holds display layers derived from French
test labels: the reference outlines. They are display-only.
- The atpk audit hook refuses every path under `data/processed/demo/test/`.
- No analysis reads them.
- The course ZIP does not include test-split demo exports (French or Austrian). They can be
  rebuilt only by repeating this logged procedure.

---

## 3. Code: reuse the frozen code, add `atpk/` outside the hash

### 3.1 Decision
**Reuse by import and by unchanged script invocation. Write new driver code outside the hashed
paths. There is no `frozen_v4`.**
- A `frozen_v4` holding Austrian drivers would need new files in `scripts/` or `src/fieldseg/`.
  Those would break `verify_frozen(frozen_v3)` ("code file not in the freeze"), and with it the
  transfer predictions, the French demo export and every French re-run.
- The AT freeze written by the reused `select_params.py` (`configs/at/frozen.json`) records
  `code_files` over the same globs. Every `.py` hash in it must equal frozen_v3's (AP2). Only the
  config entries differ, because `code_overrides` maps them to `configs/at/`.
- The new code is pinned by `configs/at/atpk_pins.json`, written by `atpk/at_pins.py` right after
  the AT freeze and checked at every later AT stage.

### 3.2 New files (owners: an implementer writes them; an independent reviewer reviews them)
`atpk/` is a plain directory with `__init__.py`. Every entry script inserts `<root>/src` and
`<root>` into `sys.path` itself, sets the thread variables of BS 2.6, and runs as
`.venv/bin/python -I -B atpk/<script>.py <args>`.

| File | Does |
|---|---|
| `common.py` | paths; AT row ids; the ledger and worklog prefixes of Section 2.6; the audit hook of Section 2.4; refusal helpers |
| `at_protocol.py` | AP1–AP7; the amendment-hash check of Section 2.6 |
| `at_download.py` | `manifest.select` plus `download.download_chips(kind, min_free_bytes)` for AT val, and AT test **images** only behind AP1–AP7 (AT test masks are fetched only inside `at_read.py`); every `select` reason begins `atpk:`; writes `results/at/download_report_*.json` |
| `at_chipsets.py` | stage 1 (images only): chip rule, EPSG:3035 check, centres. Stage 2 (masks; R38): `io.load_mask` guards M1–M6, `check_alignment`, empty flag → `results/at/val/mask_preflight_at.json`. Writes `configs/at/chipsets.json` in the French schema plus one extra key, `load_guard_exclusions: {id: reason}` (image load-guard failures, excluded from `lf`; the reused scripts ignore it, because `select.load_chipsets` is a plain `json.loads`). Guard-failed and empty chips leave `scored` and go to `lf_only`, `guard_failed` and `empty_lf` |
| `at_grids.py` | writes `configs/at/grids-full.json` as a copy of `configs/grids-full.json`, changing only `arms` (Decision 2), `cost.n_scored` and `cost.n_lf_only`; refuses if any other value would differ |
| `at_run.py` | runs the reused scripts (`sweep_val.py`, `select_lf.py`, `select_params.py`, `extend_grids.py`, `evaluate_val.py`) as subprocesses with `--cfg-root configs/at --out-root results/at/val --worklog docs/at-gates.md`, after checking the AT row and the GO line for that step |
| `at_pins.py` | writes and verifies `configs/at/atpk_pins.json` |
| `at_predict.py` | Section 2.3 step 2; rehearsal mode (Section 5.6) |
| `at_read.py` | Section 2.3 step 3 (pre-started checks, started line, mask download, void rule, scoring); rehearsal mode |
| `at_tables.py` | the pre-registered AT computations of Section 6 (calls `aggregate`, `contrasts`, `report.Boot`-level helpers; owns titles and fixed sentences) |
| `a6px.py` | only if Decision 7 approves it: A6-px and C6x segmentation, their sweep, selection, single extension and freeze (Section 7). It writes **only** under `results/fr-a6px/` and `results/at/a6px/` (and `X/` in the AT test predictions), never under `results/at/val/`: `verify_frozen` with an out-root pins every `sweep/*.nc` and the `sweep/LF` tree (src/fieldseg/frozen_run.py:37-43, 107-116), so a file added there would break AP2 |
| `pk_stac.py`, `pk_tiles.py`, `pk_composite.py`, `pk_predict.py` | Punjab (Section 9); `requests` and `rasterio` only |
| `fr_coverage.py` | the coverage figure (Section 10) |
| `tests/` | the tests of Section 3.3, run with `.venv/bin/python -I -B -m pytest "<root>/atpk/tests"` |

Web (owned by the web implementer, outside the hash):
- a new `webapp/fieldexport/build_crs.py`, a CRS-aware export for PK;
- a new AT test export entry that reads only AT read-1 artefacts;
- view and template changes for the new runs, with the webapp suites re-run;
- new keys in `webapp/fieldexport/banners.py` for the AT test and Punjab runs (R18):
  `load_demo` refuses any split not in `BANNERS`
  (webapp/fieldmap/management/commands/load_demo.py:45-46). The existing keys, the `"test"`
  string included, stay byte-identical (Section 2.9, R1).

Existing export functions are copied into the new modules, not edited in place.

Forbidden in this work: any edit to `src/`, `scripts/`, `configs/*.json` (French), `tests/`,
`requirements*`, `results/test/` (except the Section 2.9 window), `results/val-full/`,
`results/rehearsal/` or `results/stress/`; any edit to `webapp/fieldexport/build.py`, `polygons.py`
or `rasters.py` (Section 2.9, R1);
any new package in `.venv`.

### 3.3 Tests (written before the code they test)
- **AT-T1.** Run on the French inputs (FR val images and `mask_preflight_v2.json`, applying
  `SCORED_EXCLUDE`), `at_chipsets.py` reproduces `configs/chipsets.json` byte-for-byte (sha256
  `fcda3478…`), apart from the extra empty `load_guard_exclusions` key. This tests the shared
  schema path only.
- **AT-T1b (the Austrian path).** On synthetic chips and masks: an empty mask lands in `empty_lf`;
  an M6 failure and a misaligned mask land in `guard_failed`; an image that fails a load guard
  lands in `load_guard_exclusions` and not in `lf`.
- **AT-T2.** `at_grids.py` output differs from `configs/grids-full.json` only in `arms`,
  `cost.n_scored` and `cost.n_lf_only`.
- **AT-T3.** The audit hook refuses an FR test mask path under `masks/FR/` (a re-download), any
  path under the sealed folder or `results/test/read_1/ref_rasters/`, an AT test mask path
  before the `started` line, and an AT test mask path after the `completed` line (outside
  `--read 2`).
- **AT-T3b.** With `results/test/read_1/UNSEALED` present, every atpk entry point (including
  `at_run.py`) refuses to start. The hook refuses a path under `data/processed/demo/test/` and a
  path under `data/processed/demo/at-test/`.
- **AT-T4.** `at_read.py` refuses: without the GO line; without the PREDICTIONS line; with an
  existing counted read 1; on any non-`AT_` id; when `freezes.json` disagrees with the files on
  disk or with the GO line; when a freeze directory's `arms` differs from its freeze; when an AT
  test mask or `.part` exists before the started line; when the projection is below floor + 1 GB.
- **AT-T4b (void read).** A fake `download_chips` report that matches the void definition gives
  `status: "void"`; any report with one request made, one byte, one failure or one file present
  gives a counted read.
- **AT-T4c (AP7).** On synthetic access logs: the three French read-1 lines pass; a fourth FR test
  line, an AT test line before the first `at_download.py` line, a second `at_download.py` line,
  an AT line naming any other script, and a reason not beginning `atpk:` are each refused.
- **AT-T4d (AP6, amendments).** A drop line written after an A6-px score file exists is refused,
  under `results/fr-a6px/` or under `results/at/a6px/`. R42 without the `A6-px probe` line is
  refused, and R43 before `results/fr-a6px/selection.json` exists is refused. A changed design or
  ADR hash after `mask_preflight_at.json` exists is refused.
- **AT-T5.** The 97.5% CI uses `np.percentile(ok, [1.25, 98.75], method="linear")` over the
  non-NaN replicates `ok`, as Section 6.1 binds. The Holm
  adjustment over 6 (or 9) contrasts, in each of the four computations, matches hand-worked
  fixtures. One fixture has a 95% CI that excludes 0 and a 97.5% CI that does not: the primary
  must be NULL there. This catches any reuse of `contrasts.h1_four`, which works on 95% bounds.
  Another fixture has one all-NaN contrast: its p stays NaN, m still counts it, and its outcome
  follows "Undefined computation" (R8).
- **AT-T5b (full outcome table).** For every row of the Section 6.7 outcome table, a synthetic
  input produces exactly that row's declared outcome and sentence, with the slots filled by the
  quoted-computation rule.
- **AT-T6.** The baseline-claim rule (Section 6.3) gives BEATS, INDISTINGUISHABLE, LOSES and the
  mixed case on synthetic replicate arrays.
- **AT-T7.** The reading-table mapping (Section 6.3) returns the declared row and the printed
  alternatives on synthetic inputs.
- **AT-T8.** The FR main suite (`tests/`, 383 at the last count) still passes, and
  `verify_frozen(frozen_v3)` still passes after `atpk/` exists.
- **PK-T1.** On a synthetic 5-scene stack, the composite chain matches hand-computed values.
- **PK-T2.** A written PK `.nc` passes `io.load_chip`, including guard C4.
- **PK-T3.** The tile rule is deterministic: the same seed and inputs give the same candidates.

---

## 4. Austrian data format: what is known now, and what the first download must check

**Known without downloading** (research note 01, measured on 11
tiles across all 7 regions, including AT_1433, train; and the code):
- Five variables B2, B3, B4, B8 and NDVI, each (6, 256, 256) float32. The file is 7,883,905 bytes.
- `time = [0, 31, 61, 92, 122, 153]`, units "days since 2019-03-01", on 11 of 11 tiles.
- `io.load_chip` and `download.verify_image` both refuse any other time axis, so a mismatch fails
  at download, not later.
- CRS EPSG:3035 as WKT in `spatial_ref`, dx +10 and dy −10, pixel-aligned with the mask (+5 m
  offsets).
- Reflectance ×10000; NaN only in the shipped NDVI; no 0.0 values.
- Masks: 4-band float32 LZW GeoTIFF, nodata −10000.
- The compositing chain is the same for every country:
  - Sen2Cor L2A; SCL clear classes 2, 4, 5, 6, 7;
  - Hampel filter (40 d; 2σ NIR, 3σ red);
  - linear interpolation; 5-day mean cubes; Savitzky–Golay 7+7, order 2;
  - monthly median; resampling to EPSG:3035 with an unknown kernel.
- Austrian fields may be smaller than French ones: a median of about 45 px per field against
  62.5 px was measured on a few AT train tiles (research note 01); it is not established for the AT
  split. Austria is still a GSAA (farmer-declaration) landscape. It counts as
  a second pipeline-validation region (project rule 3, README.md), not the smallholder case.

**Checked on the first AT download**, written to `results/at/val/format_check.json`. A failure
halts and is reported, except where an exclusion rule is named.
1. Download report: `n_failed == 0`, and every image size is in `download.py`'s allow-list.
2. `verify_image` passes: variables, shape, dtype, time axis.
3. `io.load_chip` passes on every chip, with guards C1 and C4. A failure is **excluded and logged**
   (test-style), not a halt. The count is reported.
4. The CRS WKT contains `AUTHORITY["EPSG","3035"]` (atpk check; `io` does not check it). x and y
   are 256 long with steps +10 and −10.
5. The chip rule: the count and ids of chips with any no-valid-month pixel. There is **no expected
   list**: the French 12-chip halt does not apply. Alpine March snow or the −9999 fill may raise
   the count; any exclusion rate above 20% is reported to Fatimah before Stage E.
6. Per-chip NaN and zero counts from `image_qc` (expect zero NaN in the bands, as measured).
7. Masks: `verify_mask` (shape and dtype); `load_mask` guards M1–M6 (a failure excludes and logs);
   `check_alignment`; the empty count.
8. The AT val chip count after each exclusion, used in the probe's projection.

---

## 5. Austrian local tuning: the French procedure, applied once

### 5.1 Chip sets (`configs/at/chipsets.json`)
- **LF set:** AT val chips (305, minus any `EXCLUDED_FILE_IDS`, of which there are none for AT),
  minus chip-rule exclusions and load-guard failures. Image-only, sorted.
- **Scored set:** LF minus empty masks minus mask-guard failures (R38). There is no named waiver;
  every guard failure is excluded and logged.
- **Centres:** EPSG:3035 means of x and y, as in BS 3.3.
- **Planning estimate:** about 291 LF chips and 276 scored (French rates: 4.3% chip-rule
  exclusions, 5.3% empty). The probe uses the real counts.

### 5.2 Arms and grids
- `configs/at/grids-full.json` is the French `grids-full.json` with every grid value, extension
  value, criterion and seed identical. Only the `arms` list (Decision 2) and the counts in the cost
  block change. Its sha256 goes into the worklog before the probe.
- **Recommended arm list (Decision 2): all 16 French arms.** That makes "the same selection rules"
  literal, and the unchanged cost rule (BS 11.3, cap 240 min) then decides.
- The tie rules, plateau, span check, extension triggers, extension values, cut order and 120-min
  extension cap are BS 10.1–10.4, unchanged. AT runs its own **single** extension, logged in
  `results/at/val/extension_runs.jsonl` and in `docs/at-gates.md`.
- No Tier 4 (stress) row exists for AT: `select_params.py` runs without `--stress-set` and records
  it as not built.

### 5.3 Order (each step through `atpk/at_run.py`)
1. **Probe:** `sweep_val.py --probe` on the first 6 AT LF chips; image-only → `results/at/val/cost.json`.
2. **Fatimah's GO** for the sweep, with the projection shown.
3. **Sweep (R39)** → `results/at/val/sweep/`.
4. `select_lf.py` (R40); `select_params.py --pass1`; `extend_grids.py` once (R41).
5. The project lead copies the printed `EXTENSION …` line into `docs/at-gates.md`, plus a
   `- AT ledger:` copy into the worklog.
6. **Fatimah's GO** for the extension sweep, with the projected minutes shown.
7. Extension sweep.
8. Final selection and freeze → `configs/at/frozen.json`. The `FROZEN …` line goes into
   `docs/at-gates.md`.
9. `at_pins.py`.

### 5.4 Austrian validation numbers
- Selection numbers, never results. They are never presented on the poster or the README first
  screen as performance.
- `evaluate_val.py` runs on AT val (R44) only to feed the rehearsal and the val–test drop row. Its
  internal titles say "France validation" because `report.py` is frozen. That file is internal,
  and `at_tables.py` retitles anything shown.

### 5.5 What is never done on AT val
- Extracting, printing, comparing or using any frozen_v3 configuration's score (Section 2.1 lists
  the ones that exist on disk anyway).
- A second extension or a second freeze, except a BS 10.5a-style evaluation-code refreeze,
  `configs/at/frozen_v2.json`, with parameters byte-identical.
- Any change to this design or ADR 0014 after the first AT val mask download (Section 2.6).

### 5.6 Rehearsal of the AT read code (AP4)
- **Local path.**
  - `at_predict.py --rehearse-val` writes L predictions for all AT val LF chips through the same
    code path.
  - `at_read.py --rehearse-val` scores them.
  - The scored set, empties and guard failures must equal `configs/at/chipsets.json`.
  - Every number that `at_tables.py` derives in a key shared with `evaluate_val.py`'s
    `results/at/val/tables.json` must be bitwise equal (`float.hex`; NaN equals NaN), over
    `report.comparable_keys`.
- **Transfer path.** The same scripts run with T = frozen_v3 on **French** val LF chips (269). The
  comparable keys must equal `results/rehearsal/tables.json` bitwise. No new label information:
  these numbers are already on disk. Row R44.
- **Cross-freeze code.** Run with L := T on French val, every cross-freeze Δ must be exactly 0 and
  every CI exactly [0, 0].
- **The Section 6 machinery (B4).** The bitwise checks above cover only keys that `evaluate_val`
  also computes. The new statistics (97.5% primaries, Holm over 6 or 9 in four computations, the
  reading table, the baseline and A6-px rules, the fixed sentences) live only in `at_tables.py`,
  so they are rehearsed separately:
  - `at_read.py --rehearse-val` emits the **full** Section 6 structure: primaries at 97.5%, S-AT
    with Holm per computation, reading rows, baseline and A6-px outcomes, and the Section 6.7
    sentences with their slots filled. Every declared outcome is replaced by `null`, and the
    heading is "validation: selection numbers; no verdict".
  - It runs in exactly two ways:
    - on French validation with L := T (frozen_v3 in both slots);
    - on AT validation with T := L (the AT freeze in both slots).
    Neither computes a frozen_v3 score on any AT chip (Section 2.1).
  - Identity checks: under L := T on French validation, contrasts 4–6 equal contrasts 1–3
    bitwise, and H-L equals H-T bitwise. Under T := L on AT validation, the same holds the other
    way round.
  - Contrasts 7–9 are rehearsed only in the AT-validation T := L mode, with X =
    `a6px_frozen.json`'s local entry. The French-validation L := T mode emits them as `null` with
    the note "not applicable" (R9).
  - The independent reviewer reads both outputs before writing the AP3 line. Nobody else reads
    the AT-validation output; its numbers are selection numbers and are never quoted.
- `atpk` writes `results/at/rehearsal/check.json` with `exact`, `n_values_compared`,
  `first_mismatch`, the identity-check results, the paths and sha256 of the two Section 6
  rehearsal outputs, and both freeze hashes.

---

## 6. Pre-registered hypotheses and reading rules (Austrian test read only)

Written 2026-12-03; made fully mechanical on 2026-12-04 after the independent review (B5, F8, F9).
No Austrian score exists. **Every post-read statement is produced by `at_tables.py` from
`tables.json` through the rules and the outcome table of Section 6.7. No reading is left to
judgement.** `READINGS-AT.md` copies the generated sentences and adds nothing that is not in
Section 6.7.

### 6.1 Notation and machinery
- **Freezes:**
  - **T** = `configs/frozen_v3.json` (France-selected, transfer);
  - **L** = `configs/at/frozen.json` (AT-val-selected, local);
  - **X** = `configs/at/a6px_frozen.json` (A6-px and C6x, local; only if Decision 7 approves it).
- `A^F` is arm A under freeze F. A1^T's month is 4 (July, selected on French validation). A1^L's
  month is whatever the AT selection picks, named in every sentence.
- **Scored chips:** AT test chips that pass every image guard, the chip rule and every mask guard,
  and are not empty. The same set for every arm and every freeze, so all contrasts are paired.
  `n` is printed everywhere.
- **Metrics:** BS 9.1 and 9.2 unchanged (micro object F1 at IoU > 0.5 strict, masked headline,
  unmasked beside it, the full field- and pixel-level sets).
- **Tile bootstrap:** `idx = default_rng(20261201).integers(0, n, size=(10000, n))` over the sorted
  scored AT test ids.
- **Block bootstrap:** BS 9.2.7 on AT test centres, `default_rng(20261202)`. The cluster structure
  on the predicted set is recorded before the read in `predictions/structure.json` (Section 2.3).
  Because every verdict is the least favourable of four computations, a degenerate block bootstrap
  can only downgrade an outcome, never create one.
- **Raw p:** `p = min(1, 2·min(mean(Δ* ≤ 0), mean(Δ* ≥ 0)))` over the non-NaN replicates, that is
  `aggregate.boot_p`.
- **CIs and Holm, pinned (R8).** Every percentile CI is taken over the non-NaN replicates `ok`, as
  `aggregate._ci` does.
  - The 97.5% CI is `np.percentile(ok, [1.25, 98.75], method="linear")`.
  - `<K>` is `np.percentile(ok, contrasts._holm_percentiles(m), method="linear")`, that is
    [100·0.025/m, 100·(1 − 0.025/m)].
  - The 95% CI is `np.percentile(ok, [2.5, 97.5], method="linear")`.
  - Holm is `aggregate.holm` over the m raw p of each computation. An undefined p stays NaN, m
    counts it, and its outcome follows "Undefined computation" below.
- **"Indistinguishable"** means the relevant CI contains 0 or the adjusted p is ≥ 0.05. It never
  means "equal".
- **Four computations** of any contrast, always numbered and named this way:
  (1) "masked, tile bootstrap"; (2) "unmasked, tile bootstrap"; (3) "masked, block bootstrap";
  (4) "unmasked, block bootstrap".
- **Aggregated outcomes (B5.2).** For any item with an ordered outcome scale:
  - **declared** = the least favourable of computations 1–4;
  - **masked** = the least favourable of 1 and 3; **unmasked** = of 2 and 4;
  - **tile** = of 1 and 2; **block** = of 3 and 4.
- **Qualifiers (B5.2).** For every declared item:
  - Q-MASK, "this outcome depends on the evaluation mask (masked: <masked outcome>; unmasked:
    <unmasked outcome>)", is printed iff masked ≠ unmasked;
  - Q-BOOT, "this outcome depends on the bootstrap (tile: <tile outcome>; block: <block
    outcome>)", is printed iff tile ≠ block;
  - both are printed when both conditions hold.
- **Quoted computation (B5.1).** The Δ, CI and p quoted in any sentence are those of the
  **lowest-numbered computation whose outcome equals the declared outcome**. Its name is printed
  in the sentence. This applies to the primaries, the reading table, the baseline outcomes and the
  A6-px outcomes.
- **Undefined computation.** If every bootstrap replicate of a contrast is NaN in a computation,
  that computation's outcome is the middle value of its scale (NULL, INDISTINGUISHABLE, or R5
  for the reading table), and the fixed note "computation <c> undefined: every replicate was NaN"
  is printed.
- **CI and decision at the boundary.** Holm decisions use the adjusted p. The printed CIs are
  percentile CIs. If a printed CI's relation to 0 disagrees with the decision (possible only where
  an endpoint touches 0 at the bootstrap's resolution), the sentence adds the fixed clause "(the
  CI endpoint meets 0 at the bootstrap's resolution)". The decision stands.

### 6.2 Primary hypotheses: two separate verdicts, Bonferroni over the two
**H-T (transfer).** With France-frozen parameters, six NDVI dates delineate Austrian fields better
than the single month selected on French validation (July):
Δ_T = F1(A6^T) − F1(A1^T).

**H-L (local).** With parameters selected on Austrian validation by the French rules, six NDVI dates
delineate Austrian fields better than the single month selected on Austrian validation:
Δ_L = F1(A6^L) − F1(A1^L).

Rules for each, separately:
- Each of the four computations gives:
  - **SUPPORTED** if the **97.5%** paired CI (percentiles 1.25 and 98.75) has CI_low > 0;
  - **NULL** if it contains 0;
  - **REVERSED** if CI_high < 0.
- The 97.5% level is Bonferroni over the two primaries (family-wise 0.05). The 95% CI is printed
  beside it for comparison with France and decides nothing. `contrasts.h1_four`, which works on
  95% bounds, is **not** used for these verdicts (AT-T5).
- Scale: SUPPORTED > NULL > REVERSED. Declared verdict, qualifiers and quoted computation follow
  Section 6.1. All four per-computation verdicts are printed.
- No secondary metric qualifies a primary verdict (LD 2.2.c). A primary sentence is never followed
  by "however", "but" or "although" plus a secondary metric.

The fixed sentences are P-T-S, P-T-N, P-T-R, P-L-S, P-L-N and P-L-R in Section 6.7.

### 6.3 Secondary family S-AT (Holm)
**Members, fixed now** (Δ in object F1):
1. A6^T − Amean^T;
2. Amean^T − A1^T;
3. A6^T − C6^T;
4. A6^L − Amean^L;
5. Amean^L − A1^L;
6. A6^L − C6^L.

If Decision 7 approves A6-px, three more are added:
7. A6-px^L − C6^L;
8. A6-px^L − C6x^L;
9. A6-px^L − A6^L.

**The family size m is fixed by rule, not by choice (B1).**
- m = 9 if Decision 7 approved A6-px, unless the worklog holds an `A6-px dropped (probe guard)`
  line written before any A6-px score existed (Section 7.3; AP6).
- m = 6 if Decision 7 rejected A6-px, or with that probe-guard drop line.
- No other drop exists. The `GO AT-test-read` line names `a6px_frozen.json` exactly when m = 9.

**Holm.** In **each** of the four computations separately: sort the m raw p ascending; the adjusted
p_(i) = max over k ≤ i of min(1, (m − k + 1)·p_(k)). A contrast "excludes 0 after Holm" in that
computation iff its adjusted p < 0.05. Printed per contrast and computation:
- Δ;
- the 95% CI;
- the 1 − 0.05/m CI, labelled "<100(1 − 0.05/m)>% CI" (99.17% for m = 6, 99.44% for m = 9);
- raw p;
- adjusted p.

**Caption on every S-AT table (N6):** "Holm is applied separately in each of the four
computations, masked and unmasked, tile and block bootstrap. In the French read, Holm was applied
to tile-bootstrap computations only, per mask; the Austrian procedure is stricter and the two are
not the same procedure."

**Reading table** (LD 2.3 rows), applied per freeze F ∈ {T, L} and per computation. Each "<" or ">"
means "excludes 0 after Holm, in that direction":

| Rank | Pattern (per computation) | Reading |
|---|---|---|
| R1 | A6 > Amean and Amean > A1 | Temporal trajectory information helps beyond averaging |
| R2 | A6 > Amean, and Amean − A1 not excluding 0 | Not resolved; A6 beats the average, the average vs one month is indistinguishable |
| R3 | Amean > A1, and A6 − Amean not excluding 0 | Consistent with noise averaging (Waldner's consensus effect); trajectory information not shown |
| R5 | any pattern not matched by R1–R3 or R4 | Not resolved at n = <n> |
| R4 | the freeze's **declared** primary verdict (H-T for T, H-L for L) is NULL or REVERSED, **and** both A6 − Amean and Amean − A1 do not exclude 0 in this computation | No temporal gain was detected at 10 m for this track; this is absence of evidence, not evidence of equality |

- **Order (scale):** R1 > R2 > R3 > R5 > R4. R4 is checked first; a computation that matches R4
  is R4 even if it also matches R5 (B5.5). A REVERSED primary can therefore never yield a more
  favourable reading than a NULL one.
- **Declared reading** for freeze F = the lowest-ranked row over the four computations. The rows of
  all four are printed beside it. Qualifiers and quoted computation follow Section 6.1.
- With R4 under a REVERSED declared primary, the P-x-R sentence is printed again directly after
  the reading.
- This closes French READINGS open issue (a) for Austria.

**Baseline outcome (A6 against C6)**, per freeze F, for contrast A6^F − C6^F, per computation:
- **BEATS** if it excludes 0 after Holm with Δ > 0;
- **LOSES** if it excludes 0 after Holm with Δ < 0;
- **INDISTINGUISHABLE** otherwise.

Scale: BEATS > INDISTINGUISHABLE > LOSES. Declared outcome, qualifiers and quoted computation
follow Section 6.1. So BEATS needs all four computations, and LOSES needs any one. This closes
French open issues (b) and (d) for Austria.

**No freeze-shopping (B5.4).** Whenever a baseline sentence is printed for one freeze, anywhere
(tables, README, poster, demo), the other freeze's declared baseline sentence is printed beside it,
in the same font and the same panel.

**A6-px outcomes (B5.3), only when m = 9.**
- Contrasts 7 (A6-px^L − C6^L) and 8 (A6-px^L − C6x^L) each get a baseline outcome by the rule
  above (BEATS / INDISTINGUISHABLE / LOSES).
- "A6-px beats the baseline" may be written only if **both** 7 and 8 are declared BEATS.
- Contrast 9 (A6-px^L − A6^L): **IMPROVES** iff it excludes 0 after Holm with Δ > 0 in all four
  computations; **WORSE** iff it excludes 0 after Holm with Δ < 0 in any one; otherwise
  **INDISTINGUISHABLE**. Scale IMPROVES > INDISTINGUISHABLE > WORSE; Section 6.1 applies.

**Which claims may be written where.** "A6 beats the baseline", or any paraphrase, may appear on
the poster, the README or the demo only as the generated B-x-BEATS sentence, beside the other
freeze's sentence. "A6-px improved A6" or any paraphrase may appear only as the generated X9-IMP
sentence. No other claim of superiority is written.

### 6.4 Descriptive rows (95% paired CI, masked and unmasked; "descriptive, no multiplicity correction")
- **Per freeze:** every pair of BS 9.4's descriptive list whose two arms are built
  (`contrasts.descriptive_pairs`), with the like-for-like `X@base` rows and the budget notes, and
  the floor wording rule (BS 6.1–6.3, WS 4.3).
- **What local tuning bought (F8; Decision 18, ruled 2026-12-04: descriptive only):** X^L − X^T for
  X ∈ {A6, A1, Amean, C6, C6-LF, A6-LF, C6-LF-Esp, KM, KM-LF, GMM, GMM-LF, B, E1, SKW}, each when
  both freezes built X.
  - Each row carries "descriptive, no multiplicity correction".
  - If X^L's parameters equal X^T's (the arm's `params` objects compare equal as JSON), the row
    prints "same parameters selected; identical predictions" and no CI. C6-LF is always such a
    row (fixed constants in both freezes).
  - Otherwise the only allowed sentence is D-LT: "Local re-selection on Austrian validation changed
    F1(<X>) by <x> [<a>, <b>] (95% paired CI, descriptive; <computation>)", printed for
    computations 1 and 2.
  - No sentence anywhere says local tuning "improved", "helped", "hurt" or "did not matter".
  - The LF rows are captioned "what label-free re-selection on Austrian images bought".
- **A6-px rows (R9), only when m = 9:** A6-px^T − A6^T and A6-px^L − A6-px^T, descriptive, 95%
  paired CI, with the fixed sentences D-PX-T and D-PX-LT of Section 6.7, printed for computations
  1 and 2. These are the only places A6-px^T appears.
- **Transfer drop:** the French test A6 F1 (0.2840 masked, read 1) beside AT test A6^T. Captioned
  "different chips; not a paired contrast; no CI on the difference".
- **Val–test drop (LD 2.4)** for L only: AT val (selection numbers) against AT test. There is no T
  row, by the rule of Section 2.1.
- **Exposure:** AT test chips within 2,560 m (gap) and 0 m of an AT val chip.
- **Exclusions:** empty, guard-failed and chip-rule chips, by name.

### 6.5 Captions printed under every AT field-level table
1. The French gate caveat C1, verbatim (`report.C1`), followed by: "No Austrian separability gate
   was run. C1 is a French validation measurement, printed for context, not as an Austrian fact."
2. "Austrian parcels are farmer declarations (GSAA) in an EU landscape. Like the French ones, they
   validate the pipeline; they do not settle the fragmented or smallholder case."
3. The label-free row caption of BS 1, with "French" or "Austrian" as the freeze requires.
   `at_tables.py` does **not** print `report.py`'s `c6_lf_note` (src/fieldseg/report.py:387). The
   AT C6-LF caption is: "C6-LF: fixed constants set before any score (σ_c 1.0, the scikit-image
   default; q_hi 0.90 and σ_g 2.0, a priori; k = 1, a priori); not validated for this imagery."
   It is followed by the marker footnote of item 6.
4. Titles:
   - "Austria test split (<n> chips): results of the single Austrian read; transfer (parameters
     frozen on French validation)";
   - "… local (parameters selected on Austrian validation)".
5. On S-AT tables, the Holm caption of Section 6.3.
6. **Marker footnote (Decision 19).** On every table, sentence and caption that shows C6, C6@base,
   E1, B, C6-LF, or any other arm built on the same marker step (C6-LF-Esp, C6x): "Markers from
   scikit-image h_minima (minima of depth >= h, plus every global-minimum plateau). This is the
   library's behaviour; a textbook (Soille) h-minima would merge separate zero plateaus. C6 is used
   exactly as frozen." No text calls k = 1 "Watkins's height rule adopted unmodified".
7. **GMM footnote.** This is a wording correction ordered by the project lead after the gap audit
   (G5 contradicted the specification's claim that the effect was too small to matter). It is not part of
   Fatimah's Decision 19. On every table that shows GMM or GMM-LF: "GMM uses reg_covar = 1e-6, fixed
   before any score. Because the features are divided by sqrt(6), this variance floor is six times
   larger relative to the data than on raw NDVI. Measured on French validation chips (gap audit
   G5), two separate effects: that scaling choice, with reg_covar fixed, moved 0.4–4.2% of pixels
   between GMM clusters; lowering reg_covar from 1e-6 to 1e-8 moved 0.5–5.6% of pixels. Neither
   was measured on Austrian chips." That effect is not described as small or as without effect.

### 6.6 Not computed in the AT read
- Stratified analysis.
- `k_curves`.
- `unmasked_objective` (it needs sweep files; the AT selection side prints it on validation).
- The SI stress row.
- Any French number other than the quoted read-1 A6 F1.
- Any new metric. Only BS 9 metrics are computed.

### 6.7 Complete outcome table (every post-read statement)
Slots: `<x>`, `<a>`, `<b>` are Δ and the CI of the quoted computation; `<c>` is its name; `<n>` the
number of scored chips; `<m>` the family size; `<p>` the adjusted p; `<F>` is "parameters frozen
on French validation" (T) or "parameters selected on Austrian validation by the French selection
rules" (L); `<M>` is "the single month selected on French validation (July)" (T) or "the single
month selected on Austrian validation (<month>)" (L); `<K>` is "<100(1 − 0.05/m)>% CI". In
B-x-BEATS, X7/X8-BEATS and X9-IMP, `<x_m> [<a_m>, <b_m>]` is computation 1's Δ and 95% CI,
`<x_u> [<a_u>, <b_u>]` is computation 2's, and `<p>` is the largest adjusted p over the four
computations (R7). Every
sentence is followed by the Q-MASK / Q-BOOT qualifiers when their conditions hold.

| Item | Outcome | Id | Fixed sentence |
|---|---|---|---|
| H-T / H-L | SUPPORTED | P-T-S / P-L-S | "On Austrian test chips, with <F>, six NDVI dates delineated fields better than <M>: ΔF1 = <x>, 97.5% CI [<a>, <b>] (<c>, n = <n> chips)." |
| H-T / H-L | NULL | P-T-N / P-L-N | "On Austrian test chips, with <F>, six monthly NDVI composites did not measurably improve delineation over <M> (ΔF1 = <x>, 97.5% CI [<a>, <b>]; <c>, n = <n> chips)." |
| H-T / H-L | REVERSED | P-T-R / P-L-R | "On Austrian test chips, with <F>, <M> delineated fields better than six monthly NDVI composites (ΔF1 = <x>, 97.5% CI [<a>, <b>]; <c>, n = <n> chips)." |
| Reading (T / L) | R1 | RD-x-1 | "Reading for <F>: temporal trajectory information helps beyond averaging (A6 − Amean ΔF1 = <x1> [<a1>, <b1>]; Amean − A1 ΔF1 = <x2> [<a2>, <b2>]; <K>s, <c>; Holm over <m> contrasts)." |
| Reading | R2 | RD-x-2 | "Reading for <F>: not resolved; A6 beats the average of the six months, and the average against one month is indistinguishable (same slots as RD-x-1)." |
| Reading | R3 | RD-x-3 | "Reading for <F>: consistent with noise averaging (Waldner's consensus effect); trajectory information was not shown (same slots)." |
| Reading | R5 | RD-x-5 | "Reading for <F>: not resolved at n = <n> (same slots)." |
| Reading | R4 | RD-x-4 | "Reading for <F>: no temporal gain was detected at 10 m for this track; this is absence of evidence, not evidence of equality (same slots)." Followed by P-x-R when the declared primary is REVERSED. |
| Baseline (T / L) | BEATS | B-x-BEATS | "On Austrian test chips, with <F>, A6 delineated fields better than C6, the CEWS-inspired re-implementation used as baseline, in all four computations after Holm correction over <m> contrasts (masked ΔF1 = <x_m> [<a_m>, <b_m>]; unmasked <x_u> [<a_u>, <b_u>]; 95% tile-bootstrap CIs; adjusted p ≤ <p>)." |
| Baseline | INDISTINGUISHABLE | B-x-IND | "On Austrian test chips, with <F>, A6 and the CEWS-inspired baseline C6 were not distinguishable after Holm correction over <m> contrasts (<c>: ΔF1 = <x>, <K> [<a>, <b>]; adjusted p = <p>). This does not mean they are equal." |
| Baseline | LOSES | B-x-LOSES | "On Austrian test chips, with <F>, the CEWS-inspired baseline C6 outperformed the designated method A6 (<c>: ΔF1 = <x>, 95% CI [<a>, <b>]; adjusted p = <p>)." |
| Baseline, always | any | B-x-NOTE | "A6 also got design work that C6 did not (the m0/r compactness scaling and the sqrt(D) feature divisor)." + the `contrasts.budget_note` text for the pair from that freeze + "C6 is a re-implementation inspired by CEWS, not CEWS itself." + the marker footnote of Section 6.5 item 6. The other freeze's B sentence is printed beside it (Section 6.3). |
| A6-px vs C6 (7), vs C6x (8) | BEATS / INDISTINGUISHABLE / LOSES | X7-… / X8-… | The B-x sentences with "A6-px (pixel-level Ward, designed after the French test read)" in place of "A6", "<F>" = L, and, for 8, "C6x, the CEWS-inspired baseline with its matched extra grid step" in place of C6. |
| A6-px combined | 7 and 8 both BEATS | X78-BEATS | "A6-px beat both baselines on Austrian test chips. A6-px is a variant designed after the French test read showed C6 ahead on masked F1; this Austrian read is its first test." Printed only in that case; otherwise nothing is printed for the combination. |
| A6-px vs A6 (9) | IMPROVES | X9-IMP | "On Austrian test chips, A6-px (pixel-level Ward, designed after the French test read) delineated fields better than A6 with parameters selected on Austrian validation, in all four computations after Holm correction over <m> contrasts (masked ΔF1 = <x_m> [<a_m>, <b_m>]; unmasked <x_u> [<a_u>, <b_u>]; 95% tile-bootstrap CIs)." |
| A6-px vs A6 (9) | INDISTINGUISHABLE | X9-IND | "On Austrian test chips, A6-px and A6 (parameters selected on Austrian validation) were not distinguishable after Holm correction over <m> contrasts (<c>: ΔF1 = <x>, <K> [<a>, <b>]; adjusted p = <p>). This does not mean they are equal." |
| A6-px vs A6 (9) | WORSE | X9-WORSE | "On Austrian test chips, A6 with parameters selected on Austrian validation delineated fields better than A6-px (<c>: ΔF1 = <x>, 95% CI [<a>, <b>]; adjusted p = <p>)." |
| A6-px descriptive (R9), m = 9 only | A6-px^T − A6^T | D-PX-T | "A6-px with parameters frozen on French validation minus A6 with parameters frozen on French validation was <x> [<a>, <b>] (95% paired CI, descriptive, no multiplicity correction; <c>)." Printed for computations 1 and 2. |
| A6-px descriptive (R9), m = 9 only | A6-px^L − A6-px^T | D-PX-LT | "A6-px with parameters selected on Austrian validation minus A6-px with parameters frozen on French validation was <x> [<a>, <b>] (95% paired CI, descriptive, no multiplicity correction; <c>)." Printed for computations 1 and 2. |
| A6-px, m = 6 with drop line | — | X-DROP | "A6-px was dropped before any score existed, by the pre-registered probe-time guard (<s> s per chip > 30 s); it was not tested." |
| X^L − X^T | same parameters | D-LT-SAME | "<X>: same parameters selected on both sides; identical predictions." |
| X^L − X^T | otherwise | D-LT | "Local re-selection on Austrian validation changed F1(<X>) by <x> [<a>, <b>] (95% paired CI, descriptive; <c>)." |
| Any item | an undefined computation | U | "computation <c> undefined: every replicate was NaN." |

**Print order on the first screen of `tables.md`, the README and the poster panel:** P-T, P-L;
B-T and B-L side by side with their notes; RD-T, RD-L; X7, X8, X78, X9 or X-DROP; then the D-LT
rows and the other descriptive rows. Nothing is printed between a sentence and its qualifiers.

---

## 7. An A6 improvement: in scope only as one pre-declared, bounded variant (Decision 7)

**Why it is a declared label touch.**
- The wish to improve A6 comes from French test read 1, where A6 − C6 was masked −0.0210.
- Any variant designed now is test-informed. Row R37 records that, with
  `revisited_after_score: yes`.
- This is allowed only because the claim comes from a **fresh** read: AT test, which nobody has
  opened.

**Recommendation.** At most one variant, fixed now:
- **A6-px**, pixel-level Ward with no SLIC;
- a matched opponent, **C6x**, for fairness.

The French test read is not used for anything further. A6-px is never scored on French test.

### 7.1 A6-px (fixed before any A6-px score)
- **Motivation from a recorded flag, not from a new test number.**
  - Frozen A6 chose N = 12000, the largest extension value. Its flag is "edge-limited (N)".
  - N → H·W (65,536) is the limit of that axis: every pixel is its own superpixel.
  - So A6-px is the endpoint of A6's own edge-limited axis, implemented without SLIC.
- **Algorithm.**
  - Feature `f = features.feature(stack, range(6))` (H, W, 6), as A6.
  - `sklearn.cluster.ward_tree(f.reshape(-1, 6), connectivity=grid_to_graph(256, 256),
    return_distance=True)`, which uses 4-connectivity.
  - Each merge's Ward increment Δ is recovered from the returned distance by the factor that a
    hand-worked fixture pins (expected Δ = d²/2; the fixture decides).
  - Replay as BS 6 / WS 4.1 step 6: k(τ) is the index of the first merge with Δ ≥ τ; union-find
    the first k(τ) merges; relabel sequentially.
- **Free axis:** τ only, on A6's base τ grid `np.logspace(-3, 3, 37)`. Ties: τ descending.
- **The single extension**, by the BS 10.4 rule: edge trigger plus span trigger on τ, with the
  table's τ values. It runs once per selection (France and Austria each), logged in that
  selection's own `extension_runs.jsonl`.
- **Cost guard (label-blind; the only allowed drop, B1).** The mean serial time of `atpk/a6px.py`
  segmentation on the first 6 AT LF chips is measured at Stage E1, together with the main probe,
  with `OMP_NUM_THREADS=1`, no other heavy job running and `free -g` ≥ 4 GB, **before any A6-px
  score of any kind exists**. The timing goes to `results/at/a6px-probe/timing.json`, and the
  project lead writes the line `A6-px probe …` (Section 2.6). If the mean is over 30 s per chip,
  the project lead also writes `A6-px dropped (probe guard) …` and A6-px is not built. The independent review measured `ward_tree` on a
  synthetic 256 × 256 × 6 array at 2.2 s and 219 MB peak (review N2), so the guard is not
  expected to fire.
- **Where it runs:** `atpk/a6px.py`. It cannot run through `sweep_val.py`, whose arm registry is in
  hashed code. It writes only under `results/fr-a6px/` and `results/at/a6px/` (and the AT test
  `predictions/X/`), never under `results/at/val/` (F7; Section 3.2). Counts come from `metrics.score_chip(..., counts_only=True)`. Selection uses
  `select.argmax_with_ties` with the BS 10.1 objective.

### 7.2 C6x (matched opponent)
- C6's French choice sat on two extension edges: σ_c 0.5 and q_hi 0.80.
- **C6x's grid, fixed absolutely (F7):** C6^L's effective grid (base plus its AT extension) with
  σ_c ∪ {0.25} and q_hi ∪ {0.75}, the low threshold being q_hi − 0.10 for every q_hi, as in C6.
  This holds whatever C6^L chose; it does not depend on C6^L sitting on an edge.
- C6x is selected on AT val by the same objective and tie rules.
- It is not extended again: it is itself the matched extension.
- Its budget note states the configuration counts of A6-px and of C6x.

### 7.3 Data use and order
1. **French val (R42).**
   - A6-px τ is selected on the 255 scored FR val chips; this is the transfer freeze of A6-px.
   - No variant may be added, and no grid changed, after reading any A6-px French val F1, except
     by the single extension rule.
   - There is no kill rule: A6-px goes to the read whatever its validation number.
   - R42 starts only after the Stage E1 A6-px probe result is logged in the worklog.
   - Before R42 starts, the A6-px tests (Δ = d²/2 fixture, replay, union-find) must pass. A
     failing test or a crash before R42 is a defect to fix, not a reason to drop.
2. **AT val (R43).** A6-px and C6x are selected on the AT scored val chips. They are frozen
   together in `configs/at/a6px_frozen.json`, which holds the French-selected τ, the
   Austrian-selected τ, C6x's parameters, the grids, both extension records and the code hash of
   `atpk/a6px.py`.
3. **Whole or not at all, and not by choice (B1).**
   - A6-px may be dropped **only** for the probe guard of Section 7.1, measured at Stage E1 before
     any A6-px score of any kind exists.
   - **Once the first A6-px French validation score exists, A6-px is frozen and named in
     `GO AT-test-read`, whatever happens.** A crash or defect found after that point is fixed under
     the BS 10.5a rule (evaluation-code fix, selected parameters byte-identical), or the read waits
     for Fatimah's written `AT-RULING` line. A ruling may fix code; it may not drop A6-px or change
     m.
   - `at_protocol.py` enforces the order (AP6): a drop line is refused once any A6-px selection or
     score file exists under `results/fr-a6px/` or `results/at/a6px/`. `a6px.py` refuses R42 and
     R43 without the `A6-px probe` line, and R43 before `results/fr-a6px/selection.json` exists. A dropped A6-px is "not built", never read on AT test, and reported with
     the X-DROP sentence.
   - It is **never** added after the read. A later fresh test would need another country's test
     split and a new design.
4. **In the read.**
   - A6-px^T (French τ) appears only in the two descriptive rows of Section 6.4 (R9).
   - A6-px^L, C6x^L and contrasts 7–9 are in family S-AT.

---

## 8. Compute and disk

### 8.1 Measured inputs (no score involved)
- French probe (`results/val-full/cost.json`), serial seconds per chip:
  - core (A6, A1, Amean, C6, C6-LF, A6-LF, C6-LF-Esp): 54.35 scored, 18.05 LF-only;
  - E1: 53.19;
  - GMM: 11.36 scored, 10.85 LF-only;
  - KM: 7.59 scored, 7.10 LF-only;
  - B: 2.06.
- Pool speedup 3.4 on 6 workers. The French sweep projected 163.1 min and took 149.2 min, a ratio
  of 0.915.
- French extension sweep: 59.0 min (255 chips). French probe: 12.9 min.
- French test read: images 2,333,635,185 B in 123 s (about 19 MB/s, 2 workers); predictions for
  296 chips × 20 arms in 16.4 min; masks about 1.3 min; scoring 4.8 min.
- `evaluate_val` first run: 17.2 min. Rehearsal prediction: 14.5 min for 269 chips.

### 8.2 Disk (2026-12-04: 21,036,212,224 B free, about 21.0 GB, decimal; earlier 23.56 GB on 2026-12-03)

| Item | Bytes |
|---|---|
| AT val images, 305 × 7,883,905 | 2,404,591,025 (2.40 GB) |
| AT val masks, about 112 KB each (French test average) | about 34 MB |
| AT test images, 319 × 7,883,905 | 2,514,965,695 (2.51 GB) |
| AT test masks | about 36 MB |
| **AT downloads** | **about 4.99 GB** |
| AT sweep npz (incl. extension) | about 85–110 MB |
| AT val predictions (evaluate_val) + rehearsal (L on AT val, T on FR val) | about 220 MB |
| AT test predictions (T, L, X) | about 160 MB |
| AT read outputs (object tables gzip, demo arms only; ref rasters) | about 150–400 MB |
| AT demo export | ≤ 300 MB (BS 14 size rule) |
| PK composites (6 × about 7.9 MB) + district boundaries + Natural Earth outline | under 100 MB |
| FR test demo export (Section 2.9) | ≤ 300 MB |
| 269 temporary reference-raster copies (Section 2.9; deleted at its end) | at most about 160 MB (upper bound: two uncompressed 256 × 256 arrays per chip) |
| **Total new** | **about 6.5–6.9 GB (downloads and outputs, the FR export and temporary copies included) → about 14 GB free after, before Fatimah frees space.** If space is short, the `at_read.py` pre-start check refuses rather than proceeds (Section 2.3 step 3) |

**The downloader floor bites.** `download_chips` aborts if projected free space falls below
`min_free_bytes`, which the CLI fixes at 20 GB. At about 21.0 GB free (2026-12-04, R17):
- AT val images: 21.04 − 2.40 − 0.08 → about 18.6 GB projected. That passes only under the 15 GB
  floor of Decision 4.
- At Stage F, after AT val, the sweep and val outputs and the test images and predictions, the
  projection is about 21.04 − 2.40 − 0.03 − 0.1 − 0.22 − 2.51 − 0.16 ≈ 15.6 GB. The `at_read.py`
  pre-start check (floor + 1 GB = 16 GB) would refuse, safely.
- **Fatimah will free space before the Austrian download** (at least about 1.5 GB; 2 GB gives a
  margin), so that the Stage F check passes.
- Decision 4: `at_download.py` passes `min_free_bytes = 15_000_000_000`, written in code and
  printed, or Fatimah frees space first.
- Candidates to free, none deleted by an implementer:
  - `data/processed/demo/val-frozen-v2` (304 MB, superseded export);
  - the `frozen-v1/` and `frozen-v2/` copies under `results/`.
  - The French test images (2.33 GB) are **not** a candidate. **No French test demo layer exists
    (F2):** R30, the French test demo export, was planned but never run
    (`data/processed/demo/` holds only `synthetic`, `val` and `val-frozen-v2`), and its input, the
    read-1 `ref_rasters`, is now sealed. Decision 17 (ruled 2026-12-04, option b) builds it once,
    in Stage H, by the one-time unseal of Section 2.9. The French test images, predictions,
    `tuples` and `object_tables` are kept until then because the export reads them.

### 8.3 Object tables
French `read_1/object_tables` is 1.6 GB of plain JSON for 20 arms. The AT read writes gzip JSON only
for the arms the demo shows (A6, A1, C6, Amean under T and L, plus A6-px and C6x). The size rule
lives in `at_read.py`, and the read's MANIFEST lists every file.

### 8.4 Fixed reduced-chip rule (only if Decision 3 picks it)
- `ids = sorted(<split ids>)`.
- `keep = sorted(ids[i] for i in default_rng(S).choice(len(ids), 200, replace=False))`, with
  S = 20261203 for AT val and S = 20261204 for AT test.
- The test ids are listed only after `GO AT-test-read`, through the logged `manifest.select`.
- It saves about 0.9 GB per split and about 30% of the sweep time. The CIs widen by about 15%.

### 8.5 Wall-clock per stage (6 workers, one heavy job at a time, `free -g` ≥ 4 GB before each)
Planning counts: AT val about 276 scored and 15 LF-only; AT test about 305 predicted.

| Stage | Estimate | Basis |
|---|---|---|
| AT val images + chip rule; masks + preflight | 5–15 min | 19 MB/s measured; 305 loads |
| Probe | about 13 min | French 12.9 min |
| Sweep, all 16 arms | **about 160 min** (projection 176.6 min) | (276 × 128.55 + 15 × 36.0) s / 3.4 / 60 × 0.915 |
| Sweep without E1 | about 96 min (projection 104.6 min) | same, E1 removed |
| Sweep, Tier 1 only | about 69 min | same |
| LF selection, pass 1, extension plan | under 5 min | |
| Extension sweep | about 55–70 min (capped at 120 projected) | French 59 min × 276/255 |
| Freeze, pins | under 5 min | |
| `evaluate_val` (AT) | about 19 min | French 17.2 min |
| Rehearsal (L on AT val, T on FR val, scoring, check) | about 40 min | French 14.5 + 3 min per path |
| A6-px and C6x, if approved (FR val + AT val) | 0.5–1.5 h | A6-px unmeasured (probe); C6x ≈ 27 ms per configuration |
| **AT pre-read total** | **about 5 h (all arms) or 3.7 h (no E1)**, mostly unattended; about 5.5–6.5 h with A6-px (R19) | |
| AT test images | 3–10 min | |
| Predictions T (20 arms) + L (about 20 arms) + X | about 40 min | 16.4 min per 296 chips per freeze |
| Masks + read | about 15 min | French 1.3 + 4.8 min, ×2 freezes |
| READINGS-AT (copies the Section 6.7 sentences that `at_tables.py` generates; no judgement) | about 30 min | |
| Punjab pilot tile | 15–60 min, network-bound | Section 9.8 |
| Punjab remaining 5 tiles | 1–5 h, network-bound, light CPU | |
| Coverage figure | under 15 min | |
| Exports + `load_demo` + webapp tests | about 30 min | French 4.1 min export |

Memory: about 2 GB for a 6-worker sweep (BS 11.3). Punjab compositing holds about 0.2 GB per tile.
Punjab downloads do not overlap a sweep (one heavy job at a time).

---

## 9. Punjab, Pakistan: unscored map tiles

### 9.1 Purpose and wording
- Punjab shows the method where it would be needed: a landscape with no parcel register and small
  fields.
- **No ground truth exists, so no number is computed, shown or implied.** These tiles are not a
  result, not a test and not a stress row. They inform no choice.

### 9.2 Imagery source
- **Element 84 Earth Search** STAC API, `https://earth-search.aws.element84.com/v1`, collection
  `sentinel-2-l2a`. Sentinel-2 L2A COGs, public HTTPS, no account, no token.
- Search: `requests.post(<api>/search, json={...})`. Reads: `rasterio` windowed reads over HTTPS.
  Both are already pinned, so nothing is added to `.venv`. `pystac-client` and
  `planetary-computer` must **not** be installed: `verify_frozen` refuses unlisted distributions.
- **Fallback:** Microsoft Planetary Computer STAC (`sentinel-2-l2a`), with a SAS token from its
  anonymous token endpoint fetched with `requests`. Used only if Earth Search lacks 2019 items for a
  chosen tile.
- **Pilot checks (F12.3).** Nothing in the repository verifies the Earth Search facts, so the
  pilot establishes them from item metadata only, and the results are written into
  `configs/pk/tile_rule.json` (and re-hashed into the worklog) **before the other five tiles are
  fetched**:
  - the asset keys (Earth Search v1 names expected: `blue`, `green`, `red`, `nir`, `scl`);
  - which single collection holds 2019 items for the chosen MGRS tiles (for example
    `sentinel-2-l2a`, or a reprocessed collection-1 variant). That one collection is then fixed;
  - which item property, if any, records whether the +1000 BOA offset was already removed (a name
    like `earthsearch:boa_offset_applied` is the one to look for). The offset rule of Section 9.3
    names that property.
  - `s2:processing_baseline` and the offset property are logged per item.
- **Attribution line:** "Contains modified Copernicus Sentinel-2 data (2019), accessed through
  Element 84 Earth Search (AWS Registry of Open Data)."

### 9.3 Year and months
**2019, March–August, the same six calendar months as the frozen method.**
- **Same months.** The loader enforces `time = [0, 31, 61, 92, 122, 153]`. Another window would
  need a false time axis or a code change. These offsets are identical in any non-leap year, so the
  year is not forced by the code.
- **2019.**
  - It is the tuning season.
  - It predates processing baseline 04.00 (January 2022), which added a +1000 BOA offset to L2A
    values. 2019 items should be baseline 02.xx with no offset.
  - Rule: an item has 1000 subtracted (values ≤ 0 then set to missing) iff its
    `s2:processing_baseline` is ≥ 04.00 **and** the offset property named by the pilot check
    (Section 9.2) does not say the offset was already removed. If the pilot finds no such property
    in the fixed collection, the rule is baseline ≥ 04.00 alone. Each item's baseline and offset
    property are logged.
- **What March–August means in Punjab.** It spans the rabi harvest (wheat, about April–May) and
  kharif establishment (cotton and rice, about May–July). Neighbouring fields differ in harvest and
  sowing dates, which is temporal contrast the method can use. July and August are monsoon months
  with heavy cloud, so they rest more on interpolation. This is stated in the caption notes and is
  not "fixed" by moving months.

### 9.4 Grid and CRS
- **Native UTM zone 43N, EPSG:32643, on the Sentinel-2 10 m tile grid. No resampling.**
- EPSG:3035 is wrong in Punjab. It is centred at 52°N 10°E. At about 31°N 73°E the angular distance
  from the centre is about 50°, so the LAEA scale factors are about 0.91 radially and 1.10
  tangentially (about 20% anisotropy). The grid is also strongly rotated from north. Fields laid
  out on a north–south square survey grid would turn into staircases.
- **What the frozen code assumes**, from the code:
  - `io.load_chip` needs x and y of length 256, steps +10 and −10, and a WKT under `spatial_ref` or
    `crs_wkt`. It does not check which CRS.
  - Segmentation uses only the pixel grid.
  - EPSG:3035 is assumed only by the chip centres for the block bootstrap (unused here) and by the
    web export (`polygons.py`, `rasters.py`). Hence the new CRS-aware export.
- All three districts of Section 9.6 lie east of 72°E, inside zone 43.
- B2, B3, B4 and B8 are native 10 m. SCL is native 20 m; each SCL pixel maps exactly onto 2 × 2
  ten-metre pixels (nearest neighbour, as AI4Boundaries did).

### 9.5 Composites: approximate the AI4Boundaries chain (Decision 12)
Written now, before any Punjab pixel is fetched.
1. **Scenes.** All items of the chip's MGRS tile with datetime from 2019-01-01 to 2019-10-31.
   - The margins of about 2 months cover the ±20-day Hampel window, the ±35-day Savitzky–Golay
     window and interpolation anchors.
   - AI4Boundaries padded with December 2018 and January 2020 for the same edge reason. Their
     longer padding is not reproduced (deviation D1).
2. **Per item.** Read the SCL window first.
   - Clear = SCL ∈ {2, 4, 5, 6, 7}, AI4Boundaries' list, copied as stated.
   - If under 1% of the window is clear, skip the item; it adds nothing.
   - Otherwise read B02, B03, B04 and B08. A pixel is missing where it is not clear or where its
     DN = 0.
3. **Hampel filter** on B4 and B8 over each pixel's clear-observation series. Window ±20 days;
   threshold 3σ for red and 2σ for NIR, with σ = 1.4826·MAD. An observation flagged in either band
   is removed from **all** bands (deviation D2: the paper does not say).
4. **NDVI** is computed per kept observation from B8 and B4.
5. Per variable (B2, B3, B4, B8, NDVI):
   - daily series by linear interpolation between kept observations, with end extrapolation as the
     nearest kept value;
   - means over 5-day bins from 2019-01-01;
   - a single-pass Savitzky–Golay filter, window 15 bins (7 + 1 + 7), order 2
     (`scipy.signal.savgol_filter`). "Recursive" Savitzky–Golay is not reproduced (deviation D3);
   - the monthly median over the bins whose centre falls in March … August.
   - **No reprojection or resampling** (deviation D4). AI4Boundaries resampled its composites to
     EPSG:3035 with an unknown kernel, so these composites can be sharper than the data A6 was
     tuned on.
6. A pixel with no kept observation in the whole window gets 0.0 in every band and month. The chip
   rule then excludes the chip.
7. **File**, so that `io.load_chip` accepts it unchanged:
   - name `data/interim/punjab/images/PK/PK_<d><k>_S2_10m_256.nc` (d = district 1–3, k = 1–2);
   - netCDF4 written with xarray and h5netcdf (both pinned);
   - variables B2, B3, B4, B8 and NDVI, float32, shape (6, 256, 256), reflectance ×10000 (L2A DN);
   - `time` = [0, 31, 61, 92, 122, 153] with units "days since 2019-03-01";
   - x increasing and y decreasing, at pixel centres in EPSG:32643 metres;
   - a `spatial_ref` variable whose `spatial_ref` and `crs_wkt` attributes hold the EPSG:32643 WKT;
   - 0.0 means missing.
8. **Verify:** `io.load_chip` passes, including C4, which compares the composited NDVI with the
   NDVI recomputed from the composited bands, and `features.unusable_pixel_count == 0`.

**Disclosed:** a different smoothing changes the composites' noise level. Track A's τ is a Ward
increment in NDVI² units, tuned on AI4Boundaries composites, so its effective scale on these tiles
is not validated. **Alternative (Decision 12):** a plain monthly median of clear observations.
It is simpler, but noisier than the tuning data, so A6 would over-segment more.

### 9.6 Tile choice: a fixed written rule over named districts
- **Districts:** Faisalabad, Sahiwal and Okara, in that order. All three are central Punjab
  canal-colony districts with the rectangular murabba–killa survey layout, and all lie in UTM 43N.
- **Boundaries:** geoBoundaries gbOpen, Pakistan ADM2, in **GeoJSON** (read with `json` and
  `shapely`; no shapefile reader is pinned), fetched once into `data/raw/geoboundaries/PAK_ADM2/`.
  Its sha256 and licence are recorded.
  - If the three names are not found exactly, the rule halts and asks. There is no fuzzy matching.
  - Alternative source: OCHA HDX COD-AB.
- **Candidates for district d** (index 0, 1, 2): uniform points in the district polygon, by
  rejection sampling from its EPSG:4326 bounding box (lon_min, lat_min, lon_max, lat_max).
  `rng = np.random.default_rng(20261301 + d)`; each draw is `u = rng.uniform(size=2)`, giving
  lon = lon_min + u[0]·(lon_max − lon_min) and lat = lat_min + u[1]·(lat_max − lat_min). A draw
  outside the polygon is discarded and does not count. Candidates are taken in draw order, at
  most 30 per district. (Seeds 20261301–20261303 are used for nothing else in this design.)
- **The chip of a candidate** is the 256 × 256 cell of the 256-pixel lattice anchored at the
  upper-left corner of the MGRS tile that contains the point. The tile footprints and upper-left
  corners come from the STAC items' `proj:epsg` and `proj:transform` (image metadata only). The
  tile is chosen as the zone-43 tile whose lattice cell lies wholly inside the tile, with the point
  farthest from the tile edge; ties go to the smallest tile id. A lattice cell then sits inside one
  COG internal block whenever the block size is a multiple of 256.
- **Accept the candidate iff:**
  1. the chip square lies wholly inside the district polygon;
  2. it does not overlap an accepted chip;
  3. **green screen** (image-only, one scene): take the item dated 2019-02-01 to 2019-03-15 with the
     largest clear fraction in the chip window. Accept iff the clear fraction is ≥ 0.90 and at least
     60% of the clear pixels have NDVI ≥ 0.40. This is wheat green-up; the thresholds are a priori.
     The screen excludes towns, water and bare land without looking at fields;
  4. after compositing, the chip rule passes. A failure is logged and the next candidate is tried.
- **The first 2 accepted per district** make **6 tiles**. If a district yields fewer than 2 in 30
  candidates, the rule stops and reports. Nothing is relaxed without Fatimah.
- **Pinning.** The rule, the seeds, the thresholds, the district names and the boundary-file sha256
  go into `configs/pk/tile_rule.json`. Its sha256 goes into the worklog before any imagery is
  fetched. The screening outcome of every candidate is logged to `results/pk/tiles.json`.

### 9.7 Segmentation
- `frozen_run.segment_frozen(chip, stack, frozen_v3)`, through `atpk/pk_predict.py`.
  `verify_frozen(frozen_v3)` runs first.
- **Shown:** A6 and C6, the designated method and the baseline, both France-frozen. The AT-local
  freeze is not shown: choosing between freezes by how the pictures look would be eye-picking
  (Decision 14).
- Predictions go to `results/pk/predictions/`, with a MANIFEST.

### 9.8 Cost
- About 60 acquisition dates in January–October per MGRS tile; up to about 120 where two orbits
  overlap.
- Per item: one SCL block (under 1 MB), then 4 band blocks (about 1–2 MB each) if it passes the 1%
  test.
- Estimate: 0.2–1 GB transferred and 5–20 min per tile, dominated by request latency. About 8 MB
  stored per tile.
- **Pilot:** one tile, the first accepted in Faisalabad, with the bytes transferred and the minutes
  measured. Fatimah's `GO PK-tiles` follows before the other five.

### 9.9 The field-size problem, and the caption
- A killa, the local unit of the land survey, is 1 acre, 0.405 ha, about 40 Sentinel-2 pixels
  (about 6 × 7 px). That is inside the XS bin (< 50 px). A murabba of 25 killas is about 10 ha,
  about 1,000 px.
- **What the Slovenian stress row predicts.** On the most fragmented labelled chips available
  (median parcel 28–67 px), French-frozen A6 recalled 1.3% of XS parcels (0.0127 [0.0054, 0.0215])
  with US 0.93. On French test, XS recall was 2.0%.
- **What may happen on Punjab (not measured).** The XS results above suggest that single killas
  will rarely be delineated on their own, so segments may group several killas (along murabba
  lines, watercourses or crop-timing blocks). But τ's scale on these composites is not validated
  (deviations D1–D4), so A6 may also split fields. Nothing here measures which. Neither the
  caption nor the map may suggest field-level delineation.
- **Caption, fixed.** On every Punjab panel, popup and page banner:
  > "Unscored illustration, no ground truth. Punjab, Pakistan, 2019: six monthly Sentinel-2
  > composites built for this demo by an approximation of the AI4Boundaries recipe. Segments from A6
  > (and the baseline C6) with parameters frozen on French validation; nothing was tuned here and
  > no score exists. The local survey unit, the killa (0.405 ha, about 40 pixels), is below the
  > parcel size the method resolved in France (2% of parcels under 0.5 ha recalled, France test) and
  > in the Slovenian stress chips (1%). The merge threshold's scale on these composites is not
  > validated. Segments may group several fields or split one; nothing here measures which."

### 9.10 Web export for Punjab
- `webapp/fieldexport/build_crs.py` (new). It takes the source CRS from the chip's `crs_wkt`, not
  a constant:
  - polygons: `polygons.polygonize` (CRS-neutral), then `shapely.coverage_simplify` (10 m), then a
    `pyproj` transform from that CRS to EPSG:4326;
  - rasters: `rasterio.warp.reproject` from that CRS to EPSG:3857.
- Run id: `pk-unscored-<frozen_v3 sha256[:12]>`. Split: `unlabelled`.
- Banner: "Unscored illustration: no ground truth exists for these tiles. Parameters frozen on
  France; not a result."
- No `ChipScore` rows exist, so no "selection number" caption can appear.
- Prediction properties use `status = none`. There is no reference toggle.

---

## 10. France coverage figure

- **What is plotted: 551 tiles, all from image-only lists (F13).**
  - The 269 French validation LF chips: `configs/chipsets.json`, `lf`, with `centres`.
  - The 282 French test chips that passed the image-only chip rule:
    `results/test/predictions/chips.json`, `predicted`, with `centres` (written from images by the
    prediction step, before any test mask existed).
  - No exclusion list and no label-derived file is read, so the figure is **not a label touch**
    and needs no label-touch row.
  - Using the same kind of set on both sides avoids mixing an image-only validation set (which
    still holds 13 empty-mask chips and FR_16124) with a label-filtered test set.
  - Each tile is drawn as its true 2,560 m square in EPSG:3035, coloured by split, over a France
    outline: Natural Earth admin-0 in **GeoJSON** (public domain), fetched once into
    `data/raw/naturalearth/`, clipped to metropolitan France (the Natural Earth France polygon
    includes overseas départements).
- **Arithmetic, printed in the caption.**
  - 551 × 6.5536 km² = 3,611.0 km².
  - France's utilised agricultural area is about 26.7 Mha, 267,000 km². Source: the 2020
    agricultural census, provisional result for metropolitan France (vie-publique.fr,
    "Recensement agricole : comment l'agriculture évolue depuis 10 ans"; INSEE 7728893 cites about
    49% of the territory). The final Agreste figure may differ slightly. So the tiles cover at
    most **1.35%**, written "at most 1.4%".
  - "At most", because the tiles also contain forest, towns and water.
- **Caption.** "Where the French numbers come from: 551 Sentinel-2 tiles of 2.56 × 2.56 km (269
  validation and 282 test tiles that passed the image-only chip rule), at most 1.4% of France's
  farmland. They are the AI4Boundaries sample, whose split into validation and test is random;
  results describe these tiles."
  - The earlier wording "random sample" is dropped: the sources support a random split, not a
    random sample of grid cells.
  - The scored subsets (255 validation, 269 test) are a subset of these 551 tiles; the caption
    does not claim every plotted tile was scored.
- Output: `results/figures/ext/fr-coverage.png`. Script `atpk/fr_coverage.py`. It needs no mask
  and no reference raster (both sealed outside the project).
- **Decision 15, ruled 2026-12-04.** Fatimah confirmed 551 tiles from image-only lists, "at most
  1.4%", with no label-touch row. (Her first wording was "the 538 used tiles, at most about 1.3%";
  those 538 needed the read-1 test exclusion list.)
- **Optional second panel after the AT read:** the AT tiles likewise. Austria's utilised
  agricultural area is about 2.6 Mha (to be confirmed). The AT test centres come from AT
  `chips.json`, after the read.

---

## 11. What the course deliverables gain

Measured against `docs/course-requirements.md`:
- **Authentic data, clearly sourced.** The coverage figure makes the sample's extent explicit.
  Austria is a second real dataset under the same protocol.
- **Clustering.** A6 is connectivity-constrained Ward (agglomerative clustering). KM and GMM are
  re-tuned on Austria if Decision 2 keeps all arms. The Austrian rows show whether the clustering
  choice travels.
- **Meaningful results and practical interpretation.**
  - Transfer against local is the practical question: does a method tuned in one country work in
    another without labels there?
  - Punjab shows the intended use case honestly: unscored, with the field-size limit stated.
- **Own contribution and improvement.** A6-px, if approved, is a pre-registered improvement
  attempt with a fresh read. Whatever its outcome, it is reported under fixed sentences.

**Poster panels (new).**
1. "Where the numbers come from": the France coverage map, plus Austria after the read.
2. "Does it travel?": the generated P-T and P-L sentences with ΔF1 and CIs; the B-T and B-L
   baseline sentences side by side (Section 6.3); the D-LT rows for A6 and C6, marked
   "descriptive, no multiplicity correction".
3. "Where it is needed": one Punjab tile (true colour, NDVI strip, A6 segments) with the fixed
   caption and a killa-versus-pixel scale bar.
4. A6-px: the generated X7, X8, X78 and X9 sentences, or X-DROP.

**Web layers (new runs).**
- Austria test, read once: the banner "Austria test split: results, read once; transfer and local
  parameters", built from AT read-1 artefacts only, with no mask opened (R46).
- Punjab, unscored (Section 9.10).
- The 551 French footprints as a coverage layer.
- France test split, read once: built once from the read-1 artefacts by the one-time unseal of
  Section 2.9 (Decision 17, option b), under the existing banner "France test split: results, read
  once". The demo today has French validation layers only (F2).

**The single ZIP (F15).** `docs/course-requirements.md` requires "Dataset and code … in a single
file". The ZIP holds:
- the code (`src/`, `scripts/`, `atpk/`, `webapp/`, `configs/` including `configs/at/` and
  `configs/pk/`, `requirements*.txt`, tests);
- the FR and AT chip id lists (`configs/chipsets.json`, `configs/at/chipsets.json`,
  `results/at/test/test_ids.json`) with the download scripts, so the AI4Boundaries data can be
  fetched again;
- the Punjab tile rule and its six composites (under 0.1 GB);
- from `results/`: `tables.json`, `tables.md`, `READINGS*.md` and `results/figures/`;
- the downloaded AT chips (about 5 GB) only if Fatimah wants the data inside the ZIP.
- **Never included:** any sealed test label (French or Austrian masks or reference rasters), any
  test-split demo export (`data/processed/demo/test/`, the AT test export; their reference outlines
  derive from test labels), any quarantined path, `.venv/`;
- also excluded (R16): `read_1/object_tables`, `tuples` and `per_parcel.npz` (French and AT);
  `results/test/read_1/figures/f6-test-*.png` (R36; these draw test reference outlines);
  `webapp/db.sqlite3` (rebuilt with `load_demo`; after `load_demo` it holds the test runs'
  per-chip scores).

**Order.** The Django export and load come **last**, after the AT read and the Punjab composites, so
that every layer is built once from final artefacts. The ZIP is built after that.

---

## 12. Staged plan, gates and estimates

| Stage | Work | Who | Time | Exit gate (exact) |
|---|---|---|---|---|
| **A. Rulings and pre-registration** | Fatimah rules on Section 13 (Decisions 1–16 accepted 2026-12-04 subject to the review fixes; 15, 17, 18 and 19 ruled 2026-12-04); ADR 0014's acceptance is recorded only as the worklog line of Section 2.6; Fatimah appends rows R36–R41 and R44–R46 (R47 before Stage H; R42–R43 at Stage E5, R19) | Fatimah; project lead records | about 30 min of reading | Decisions 15, 17, 18 and 19 ruled (2026-12-04) and written into Section 13; then worklog `PREREG AT-PK design sha256=… adr0014 sha256=…`; rows present; `verify_frozen(frozen_v3)` passes. Neither file is edited after this line |
| **B. Code** | `atpk/` and its tests; web export modules | implementer; independent reviewer | 6–10 implementer-hours, plus 1–2 h review | `atpk/tests` pass; French `tests/` pass (383); `verify_frozen(frozen_v3)` passes; review verdict in the worklog |
| **C. Coverage figure** | `fr_coverage.py` (image-only; no label-touch row) | implementer | under 15 min | PNG and caption written; sha256 in the worklog |
| **D. AT validation data** | val images → chip rule (image-only) → val masks → preflight (R38) → `configs/at/chipsets.json` → `configs/at/grids-full.json` | project lead runs | 5–15 min | `format_check.json` passes (Section 4); sha256 of both config files in the worklog and in `docs/at-gates.md`; any exclusion rate above 20% reported to Fatimah |
| **E1. Probe** | `sweep_val.py --probe` (image-only); if A6-px is approved, the A6-px probe-time guard (Section 7.1) on the same 6 chips | project lead | about 13 min | `cost.json`; `arms_run` and projection in the worklog; the A6-px mean time, and the drop line only if it is over 30 s |
| **E2. Sweep** | after `GO AT-sweep (Fatimah, …)` and `free -g` ≥ 4 GB | project lead | about 160 min (all arms) | npz for every scored and LF chip; wall time logged; an independent sweep audit (determinism re-run of 3 chips by fixed rule) |
| **E3. Extension** | `select_lf`, pass 1, `extend_grids` (once; R41); `EXTENSION` line into `docs/at-gates.md`; then `GO AT-extension-sweep (Fatimah, …)`; extension sweep | project lead | about 60 min | exactly one `EXTENSION` line in `docs/at-gates.md` |
| **E4. Freeze** | `select_params.py`; `FROZEN` line into `docs/at-gates.md`; `at_pins.py` | project lead | under 5 min | AP2 passes |
| **E5. A6-px** (only if approved and not dropped at E1) | Fatimah appends R42–R43; A6-px tests pass; French val selection (R42, needs the `A6-px probe` line); AT val selection with C6x (R43, needs `results/fr-a6px/selection.json`); `a6px_frozen.json`; pins updated | implementer | 0.5–1.5 h compute | the freeze exists. No drop is possible at this stage (Section 7.3) |
| **E6. Rehearsal and review** | `evaluate_val` on AT (R44); `at_predict` and `at_read --rehearse-val` (L on AT val, T on FR val, identity checks); the two Section 6 rehearsal outputs (L := T on FR val, T := L on AT val) | project lead; independent reviewer | about 1 h 15 min | `results/at/rehearsal/check.json` exact with identity checks passed; `AT-TEST-SCRIPTS reviewed (independent review, …)` line with all six (or seven) hashes |
| **F. AT test read** | after `GO AT-test-read (Fatimah, …)` and AP1–AP7: images (Decision 4 floor) → `at_predict` (with `freezes.json`, `structure.json`) → `PREDICTIONS AT-test h_pred=` line → `at_read` (R45: pre-started checks, started line, mask download, scoring) → at Fatimah's word, seal the AT test masks | project lead | about 1 h, plus about 30 min to copy the generated sentences | `test_reads.jsonl` started and completed (or void and re-run); read MANIFEST; `READINGS-AT.md` holding only the Section 6.7 sentences generated by `at_tables.py` |
| **G. Punjab** | `tile_rule.json` sha256 in the worklog → boundaries → pilot tile → `GO PK-tiles (Fatimah, …)` → 5 tiles → `pk_predict` | implementer; project lead | pilot 15–60 min; rest 1–5 h, network-bound | every tile passes `io.load_chip` and the chip rule; `tiles.json` logs every candidate |
| **H. Demo** | first, the one-time French unseal → R30 export → re-seal (Section 2.9; R47; `GO FR-test-demo-unseal`), alone; then AT test export (R46), then seal the AT read-1 `ref_rasters`; PK export; coverage layer; `load_demo`; webapp and Django tests | project lead (unseal window); web role | about 1 h | `FR-REF-UNSEAL end` line with 269 working copies removed and the sealed SHA256SUMS verified; endpoints return 200; banners and captions as in Sections 9.9, 9.10 and 11 |
| **I. Poster, write-up and ZIP** | panels of Section 11; the single ZIP (Section 11) | documentation writer, from decided facts | | captions carry the fixed sentences; ZIP holds no sealed file |

- Stage G can run any time after B. It does not overlap E2, E3 or F (one heavy job at a time).
- Stage C can run any time after B.
- Stage F never starts before E4, E6 and, if approved, E5.

---

## 13. Decisions needing Fatimah

**Status, 2026-12-04.** Fatimah accepted the recommendations of Decisions 1–16 on 2026-12-04, subject
to the independent review (`docs/design/extension-AT-PK-REVIEW.md`). The review fixes changed the
wording of Decisions 1, 4, 6, 7, 8, 12 and 15 (marked "changed 2026-12-04"). On 2026-12-04 Fatimah
also ruled Decision 15 (551 tiles), Decision 17 (option b, against the recommendation), Decision 18
(descriptive only) and the new Decision 19 (C6 unchanged, with the h_minima footnote). No decision
is open.

Consequences of accepting 1–16 (R13):
- A6-px is approved (m = 9 unless the E1 probe guard fires);
- all 16 arms; all chips;
- the 15 GB floor applies to every `at_download.py` call and to `at_read.py`.

1. **Austrian split roles** (changed 2026-12-04). AT validation (305) is used only to select local
   parameters. AT test (319) is read once, scoring both the France-frozen (transfer) and the
   Austria-selected (local) predictions. Both freezes are hashed, and bound to the predictions by
   `freezes.json` inside h_pred, before any Austrian test mask is downloaded. No frozen_v3
   configuration's AT-validation score is extracted, printed, compared or used (some exist on disk
   by construction; Section 2.1). *Recommendation: accept.*
2. **Arms tuned locally on Austria.** *Recommendation:* all 16 French arms, through the unchanged
   cost rule (sweep about 2 h 40 min, extension about 1 h), so "the same selection rules" is
   literal. *Fallback:* drop E1 (sweep about 1 h 35 min). C6 − E1 then has no local row.
3. **Austrian chip counts.** *Recommendation:* all chips (305 val, 319 test; about 4.99 GB of
   downloads). *Fallback:* the seeded 200 + 200 rule of Section 8.4.
4. **Disk floor for the Austrian test download** (changed 2026-12-04: figures only). The downloader refuses below 20 GB projected free.
   On 2026-12-04, with about 21.0 GB free (21,036,212,224 B), even the AT val images project to
   about 18.6 GB, and at Stage F the projection is about 15.6 GB, below the `at_read.py` pre-start
   check of 16 GB (Section 8.2).
   *Recommendation (accepted):* the AT download wrapper uses a written 15 GB floor (decimal).
   **Fatimah will also free space before the Austrian download** (at least about 1.5 GB; candidates
   in Section 8.2). No implementer deletes anything.
5. **Multiplicity of the two primary hypotheses.** *Recommendation:* H-T and H-L are two separate
   verdicts. Each is the least favourable of four computations, judged on a 97.5% CI (Bonferroni
   over the two). The 95% CI is printed beside it for comparison with France.
6. **When "A6 beats the baseline" may be written** (changed 2026-12-04). *Recommendation:* only as
   the generated B-x-BEATS sentence, which requires A6 − C6 positive and excluding 0 after Holm
   (6 or 9 contrasts) in all four computations under the freeze named. The other freeze's baseline
   sentence is always printed beside it. Mixed outcomes print every "depends on the evaluation
   mask" / "depends on the bootstrap" qualifier whose condition holds. Every post-read statement
   comes from the Section 6.7 outcome table. This also settles the French READINGS open issues
   (a), (b) and (d) for Austria.
7. **An A6 improvement** (changed 2026-12-04). *Recommendation:* allow exactly one pre-declared
   variant, A6-px (pixel-level Ward with no SLIC, the endpoint of A6's edge-limited N axis), with
   a matched opponent C6x. It is selected on French validation (transfer τ) and on Austrian
   validation (local). The only allowed drop is the 30 s per chip probe-time guard, measured at
   Stage E1 before any A6-px score exists. Once the first A6-px French validation score exists, it
   is frozen and read, whatever happens; a later defect is fixed with parameters byte-identical or
   waits for Fatimah's written ruling, which cannot drop it. It is disclosed as motivated by French
   test read 1. *Alternative:* no variant; A6 as frozen gets its fresh chance through local tuning
   alone.
8. **Label-touch rows** (changed 2026-12-04). *Recommendation:* Fatimah appends Appendix A's rows
   verbatim, by hand:
   - R36–R41 and R44–R47 (R37 now names every French test number that was read; R47 is now the
     one-time unseal for the French test demo export of Decision 17, appended before Stage H; the
     earlier R47 draft for the coverage figure was never appended and is void);
   - R42–R43 only with Decision 7, appended at Stage E5 (after the E1 probe), not at Stage A (R19);
   - R36 records the post-read F6 panels, which the worklog flagged as unrecorded.

   No implementer edits `configs/label_touch.json`.
9. **Gate ledger.** *Recommendation:*
   - the machine-read Austrian lines (`EXTENSION`, `FROZEN`) live in a new `docs/at-gates.md`;
   - `docs/worklog.md` carries the new GO, PREREG and PREDICTIONS prefixes of Section 2.6 and
     prefixed prose copies;
   - the AT freeze lives in `configs/at/`, never as `configs/frozen_v4.json`.
10. **French test labels: settled, no decision needed.** On 2026-12-03 Fatimah had all 296 French
    test masks and the 269 read-1 reference rasters sealed (copied, checksum-verified, originals
    removed) to `<path-to-sealed-folder>/`. `data/raw/ai4boundaries/masks/FR/`
    now holds only the 281 French validation masks. The atpk audit hook is kept because it stops a
    re-downloaded French test mask or a sealed path from being opened (Section 2.4).
11. **Punjab imagery and season.** *Recommendation:*
    - Sentinel-2 L2A COGs from Element 84 Earth Search (no account; `requests` and `rasterio`
      only; no new package);
    - year 2019, March–August;
    - the native UTM 43N 10 m grid (EPSG:32643), not EPSG:3035.
12. **Punjab compositing.** *Recommendation:* approximate the documented AI4Boundaries chain, with
    deviations D1–D4 listed (Section 9.5; changed 2026-12-04: D4, no resampling, added). The
    offset rule and the collection are fixed by the pilot checks of Section 9.2 before the other
    five tiles. *Alternative:* a plain monthly median of clear
    observations. It is simpler, but noisier than the data A6 was tuned on.
13. **Punjab tiles.** *Recommendation:* 6 tiles, 2 each in Faisalabad, Sahiwal and Okara, by the
    seeded rule and image-only green screen of Section 9.6. The rule is hashed before any imagery
    is fetched. One pilot tile comes first, with its cost shown before the other five.
14. **What the Punjab layers show.** *Recommendation:* A6 and C6 with frozen_v3 parameters only, plus
    NDVI and true colour, under the fixed caption of Section 9.9. No Austria-local layer.
15. **France coverage figure** (changed 2026-12-04). **Ruled by Fatimah 2026-12-04: 551 tiles from
    image-only lists, "at most 1.4%", no label-touch row.** Fatimah asked for
    "the 538 used tiles, at most about 1.3%". Those 538 mix the image-only validation list with
    the label-filtered scored test list, and drawing them needs the read-1 test exclusion list.
    *Recommendation:* plot **551** tiles from image-only lists: the 269 validation LF chips plus
    the 282 test chips that passed the image-only chip rule. That is 3,611.0 km², at most 1.35%
    ("at most 1.4%") of the 26.7 Mha utilised agricultural area (2020 agricultural census,
    provisional result for metropolitan France, via vie-publique.fr; the final Agreste figure may
    differ slightly). No label-touch row is needed. *Alternative (not chosen):* the 538 tiles (at most
    1.32%), which would have needed a display-only label-touch row.
16. **ADR 0014 status and poster scope.** *Recommendation:* accept ADR 0014. Add the panels of
    Section 11, with the Austria panel only after the read and the Punjab panel captioned as fixed.
17. **A French test layer in the demo** (new 2026-12-04; review F2). **Ruled by Fatimah 2026-12-04:
    option (b), against the recommendation below.** The procedure is fixed in Section 2.9: a
    one-time unseal, the R30 export and a re-seal in Stage H, with row R47. Background: No French test demo layer
    exists: R30 (the French test demo export) was planned but never run, and its input, the read-1
    reference rasters, is now sealed. Options:
    - (a) show the French test predictions and the per-chip scores from the stored derived read-1
      files (`results/test/predictions/`, `tuples/`, `per_parcel.npz`, `tables.json`), with no
      reference outlines; no unseal. A new display-only label-touch row is needed, because
      per-chip scores are label-derived;
    - (b) unseal the reference rasters for one logged, display-only R30 export, then re-seal them
      with the same checksum procedure;
    - (c) no French test layer: French test results appear as tables and READINGS only.
    *Recommendation: (c).* The French test read is complete and reported. A map layer adds no
    information to the course deliverables that the tables lack. Option (b) reopens custody of
    sealed labels for a display. Option (a) shows predictions without the outlines that make them
    readable, beside validation layers that have outlines. If Fatimah wants a French test map, (a)
    is preferred over (b).
18. **"What local tuning bought": descriptive or tested** (new 2026-12-04; review F8). **Ruled by
    Fatimah 2026-12-04: descriptive only (the recommendation).** X^L − X^T is
    the headline question of panel 2. *Recommendation:* keep it descriptive: 95% paired CI, no
    multiplicity correction, the single fixed D-LT sentence, and "same parameters selected;
    identical predictions" when the parameters coincide. No "improved" or "helped" wording. The
    primaries H-T and H-L and the per-freeze baseline outcomes already answer "does it travel"
    under correction. *Alternative:* promote A6^L − A6^T into S-AT (m becomes 7, or 10 with
    A6-px), which buys a corrected statement about local tuning at the cost of a stricter Holm
    threshold for every other contrast. The choice must be made before the `PREREG` line.
19. **C6 marker step and the GMM regulariser** (new; **ruled by Fatimah 2026-12-04**). Background:
    the independent gap audit (`results/review-full/final-audit/gaps/GAPS.md`, G1 and G5).
    - **G1.** scikit-image 0.20 `h_minima` keeps the minima of depth ≥ h **and every
      global-minimum plateau**. The smoothed surface Gs is exactly 0 more than about 5 px from any
      edge vote, so each separate zero plateau becomes its own marker whatever k is. A textbook
      (Soille) h-minima would merge them (median ARI against the textbook version: C6 0.815, E1
      0.70). The code matches the specification exactly; this is library behaviour, not a bug.
    - **Ruling:** C6 stays exactly as frozen, in France and in Austria. No textbook variant is
      added. Every C6, E1, B and C6-LF caption in the Austrian reading (and C6-LF-Esp and C6x,
      which share the marker step) carries the footnote "markers from scikit-image h_minima
      (minima of depth >= h, plus every global-minimum plateau)" (Section 6.5 item 6). No text
      calls k = 1 "Watkins's height rule adopted unmodified".
    - **G5 (not part of this ruling).** The GMM reg_covar footnote (Section 6.5 item 7) is a
      wording correction ordered by the project lead after the gap audit, because G5 contradicted
      the specification's claim that the effect was too small to matter. It is not part of Fatimah's Decision
      19. Two separate measurements, both on French validation chips: the /sqrt(6) scaling with
      reg_covar fixed moved 0.4–4.2% of pixels; lowering reg_covar from 1e-6 to 1e-8 moved 0.5–5.6%.
      reg_covar was fixed a priori, so integrity holds.

---

## 14. Not in scope
- Any re-score or re-read of French test; any change to a French freeze, file or number.
- AT train; any training; any trained or supervised product. ESA WorldCover is not used for
  Punjab tile choice, because it is a supervised classifier's output.
- A second Austrian extension or freeze, or a second A6 variant.
- An Austrian separability gate. C1 is printed with the "no Austrian gate" sentence instead.
- Scoring Punjab in any way, or showing Punjab next to any number.
- Public hosting. The demo stays local, as in BS 19.9.

---

## 15. Review resolution (2026-12-04)

The independent review `docs/design/extension-AT-PK-REVIEW.md` (verdict READY-WITH-FIXES) was
checked against the code before applying it. Every blocker and fix is applied; the table names the
changed sections of this file and of ADR 0014.

| Item | Resolution | Where |
|---|---|---|
| B1 | The only allowed A6-px drop is the probe-time guard, measured at Stage E1 before any A6-px score exists; R42 starts only after that result is logged. Once the first French validation score exists, A6-px is frozen and read; later defects are fixed with parameters byte-identical or wait for an `AT-RULING`, which cannot drop it. `at_protocol.py` refuses a drop line once any `results/fr-a6px/` file exists (AP6, test AT-T4d). m is fixed by rule. | 2.5 AP6; 2.6 (drop and ruling lines); 3.3 AT-T4d; 6.3 (family size); 7.1 cost guard; 7.3 step 1 and point 3; 12 (E1, E5); 13 Decision 7; ADR Decision 6 |
| B2 | Pre-started by-name check for masks and `.part` files in `at_read.py`; no HEAD, size query or listing before the started line; AP7 access-log check (FR lines allow-listed; AT lines by an ordinal rule; reason prefix `atpk:`), code-enforced at every atpk stage with test AT-T4c; post-read hook refusal and sealing of AT test masks and AT `ref_rasters`. The never-run rule for three French scripts is stated as procedural, with AP7 as its detection. | 0 item 7; 2.3 steps 1–3 and 5; 2.4; 2.5 AP7 and Rule; 3.3 AT-T3, AT-T4, AT-T4c; 12 (F, H); ADR Decision 3, Negative |
| B3 | `at_predict.py` writes `predictions/freezes.json` (freeze hashes and pins hash) inside h_pred; `at_read.py` refuses unless it matches the files and the GO line, and each freeze directory's `arms` equals its freeze; X written by `a6px.py` with an equivalent `chips.json`. | 2.3 steps 2–3; 3.3 AT-T4; 13 Decision 1; ADR Decision 1 and 3 |
| B4 | Full Section 6 rehearsal (all outcomes null) on FR val with L := T and on AT val with T := L, with bitwise identity checks; 95%-vs-97.5% fixture; AP3 line hashes six guard and read files (seven with `a6px.py`). | 2.5 AP3, AP4; 2.6 review line; 3.3 AT-T5, AT-T5b; 5.6; 12 (E6) |
| B5 | Quoted-computation rule; masked/unmasked/tile/block defined; both qualifiers printed when both hold; contrast 9 IMPROVES / INDISTINGUISHABLE / WORSE with sentences; other freeze's baseline sentence always printed beside; R4 on declared NULL or REVERSED, checked before R5; complete outcome table 6.7. | 6.1, 6.2, 6.3, 6.7; 13 Decision 6 |
| F1 | Claim reworded: no frozen_v3 configuration's AT-validation score is extracted, printed, compared or used; what exists on disk is stated. | 0 item 3; 2.1; 5.5; 6.4; 13 Decision 1; ADR Context/Decision 1 |
| F2 | "French test demo layers were built" corrected: none exists; R30 never ran; input sealed. New Decision 17 with options (a)/(b)/(c); ruled (b) 2026-12-04, procedure in 2.9. | 2.9; 8.2; 11 (web layers); 12 (H); 13 Decision 17; ADR Decision 12 |
| F3 | R37 names every French test number read and changes `used_for`. | Appendix A R37; 13 Decision 8 |
| F4 | French validation use is "A6-px τ selection only (R42)"; algorithm fixed before any score. | 2.1; Appendix A R42 |
| F5 | Pre-started projection check (floor + 1 GB); exact void-read definition and `AT-test-read void` line; every other started read counts. | 2.3 step 3 and 4; 2.6; 3.3 AT-T4, AT-T4b |
| F6 | AT-T1b on synthetic masks; `load_guard_exclusions` key in the AT schema. | 3.2 (`at_chipsets.py`); 3.3 AT-T1, AT-T1b |
| F7 | `a6px.py` writes only under `results/fr-a6px/`, `results/at/a6px/` and `predictions/X/`; C6x grid fixed absolutely; budget note gives configuration counts. | 3.2 (`a6px.py`); 7.1; 7.2 |
| F8 | X^L − X^T rows: single descriptive D-LT sentence, "same parameters" rule, no "improved/helped" wording. Promotion into S-AT offered as Decision 18. | 6.4; 6.7; 11 (panel 2); 13 Decision 18 |
| F9 | INDISTINGUISHABLE sentences print the 1 − 0.05/m CI, labelled, and the adjusted p. | 6.3; 6.7 (B-x-IND, X9-IND) |
| F10 | No edit of the design or ADR after PREREG (open decisions ruled first; later acceptance only as a worklog line); no amendment after the first AT val mask download, enforced by recording the design and ADR hashes in `mask_preflight_at.json` and refusing any later change (AT-T4d); before it, an amendment file lists label-derived facts seen; later defects only via BS 10.5a or `AT-RULING`, which never changes Section 6. | 2.6; 3.3 AT-T4d; 5.5; ADR Decision 4 |
| F11 | Hook reach stated exactly: Python `open` in atpk processes and forked workers only; not subprocess children or C-level opens; reused scripts protected by chip lists and AP7. | 2.4; ADR Decision 3 |
| F12 | Caption no longer asserts grouping; D4 added; pilot checks fix the collection and the offset property before the other five tiles; GeoJSON for boundaries and outline, metropolitan clip; tile geometry from `proj:epsg` / `proj:transform`; draw specified in EPSG:4326 with `rng.uniform(size=2)`; seeds 20261301 + d. | 9.2; 9.3; 9.5; 9.6; 9.9; 10; 13 Decision 12 |
| F13 | Coverage figure uses image-only lists on both sides: 551 tiles, 3,611.0 km², at most 1.35% ("at most 1.4%"); no label-touch row (ruled 2026-12-04); the id R47 is reused for the Section 2.9 unseal; caption no longer says "random sample". | 2.1; 2.4; 10; 11; 12 (C); 13 Decision 15; Appendix A note; ADR Decision 9 |
| F14 | ADR wording: F1 claim, `freezes.json` binding, 45 px hedge, AP7 detection. 45 px hedge also in 2.2 and 4. | 2.2; 4; ADR Context, Decision 1, Negative |
| F15 | Single ZIP contents planned; sealed labels never included. | 11; 12 (I) |

**Notes.**
- N1 adopted: the cluster structure is recorded before the read in `predictions/structure.json`
  (2.3 step 2; 6.1).
- N2 recorded in 7.1 (cost guard). N3 and N8: no change.
- N4 adopted: AP7 also checks FR test lines against the three read-1 lines (2.5).
- N5 adopted: the Austria-wide aggregates may not enter any threshold, caption or projection (2.2).
- N6 adopted: the S-AT caption states that Holm in all four computations departs from France (6.3,
  6.5).
- N7: already disclosed; restated in 2.4 (hook reach).

**Rulings recorded after the review (2026-12-04).** Decision 15 (551 image-only tiles): Sections
10, 13. Decision 17 (option b): new Section 2.9; 2.4 (hook and marker); 2.6 (worklog lines); 3.3
(AT-T3b); 8.2; 11; 12 (A, H); 13; Appendices A and B. Decision 18 (descriptive): 6.4, 13. Decision 19
(C6 unchanged; marker footnote): 6.5 item 6, 6.7 (B-x-NOTE), 13. The GMM footnote (6.5 item 7) is an
project lead wording correction after gap audit G5, not part of Decision 19.

**Re-check resolution (2026-12-04).** The re-check `docs/design/extension-AT-PK-RECHECK.md`
(verdict LOCK-AFTER-FIXES) was checked against the code it cites before applying it:
- `build.py:85-94` (`chip_numbers`) and `:221` (`label_trajectories`);
- `contrasts.py:167-169` (`_holm_percentiles`), `aggregate.boot_p` and `aggregate.holm`;
- `report.py:387` (`c6_lf_note`);
- the frozen_v3 arm entries (`params` key; the C6-LF constants);
- `load_demo.py:45-46`; `frozen_run.py:103-106`;
- the three export-module hashes, the G5 table and `webapp/db.sqlite3`.

Every item holds. No rebuttal.

| Item | Applied | Where |
|---|---|---|
| R1 | Export code pinned by hash; `banners.py` new keys only; the step 0 check; the start line carries three hashes | 2.9 (When, steps 0–1); 3.2 (Forbidden) |
| R2 | Export claim corrected: no score, aggregate, CI or contrast; display values listed | 2.9 (What the export may compute); Appendix A R47; ADR 12 |
| R3 | Step 0 manifest checks, no prior `demo/test/`, webapp tests; basename-pair comparison; failed export deletes `demo/test/` | 2.9 steps 0, 2, 5 |
| R4 | Overlap claim corrected; AT test mask and read-2 checks added to step 0 | 2.9 (When, step 0) |
| R5 | Carve-outs for the unseal window | 2.1 (FR test row); 2.4 (Integrity checks); 3.2 (Forbidden) |
| R6 | AP6 covers `results/fr-a6px/` and `results/at/a6px/`; the `A6-px probe` line; R42/R43 order enforced by `a6px.py` | 2.5 AP6; 2.6; 3.3 AT-T4d; 7.1; 7.3; 12 (E5); Appendix B; ADR 6 |
| R7 | BEATS / IMPROVES slots defined | 6.7 slot list |
| R8 | CI percentiles, NaN handling and Holm pinned; all-NaN fixture | 6.1; 3.3 AT-T5 |
| R9 | A6-px^T kept, in two descriptive rows; contrasts 7–9 rehearsed only in T := L on AT validation | 6.4; 7.3 point 4; 5.6 |
| R10 | D-LT equality on `params`; arm list completed | 6.4 |
| R11 | AT C6-LF caption given verbatim (no `c6_lf_note`); C6@base added to the marker scope | 6.5 items 3, 6 |
| R12 | GMM footnote rewritten as a project lead wording correction, not part of Decision 19, with the two G5 measurements kept separate and labelled "French validation chips" | 6.5 item 7; 13 Decision 19; ADR 11 |
| R13 | Stale ruling text fixed; Stage A no longer sets ADR status; consequences of accepting 1–16 listed | 12 (A); 13 status; 15 (F13 row); ADR header, Decision 4 |
| R14 | Amendment lock compares against the `PREREG AT-PK design` line | 2.6 |
| R15 | Hook also refuses `data/processed/demo/at-test/` | 2.4; 3.3 AT-T3b; ADR 3 |
| R16 | ZIP inclusions and exclusions named | 11 |
| R17 | Disk at about 21.0 GB (2026-12-04); Stage F projection about 15.6 GB; Fatimah frees space before the Austrian download; FR export and temporary copies added | 8.2; 13 Decision 4; ADR Context and Negative |
| R18 | New `banners.py` keys for the AT and Punjab runs | 3.2 (Web) |
| R19 | R47 evidence is a single path; R42–R43 appended at E5; void `abort_reason`; compute with A6-px; Appendix B lists two more French prefixes | Appendix A; 12 (A, E5); 13 Decision 8; 2.3 step 3; 8.5; Appendix B |

**Rebuttals.** None. Every cited code fact that this revision relies on was checked:
- `scripts/select_params.py:72-77` (`sel_to_json` stores the F1 vector);
- `src/fieldseg/aggregate.py:85` and `src/fieldseg/contrasts.py:13-15, 183-199` (95% CI, three-contrast tile-only Holm);
- `src/fieldseg/frozen_run.py:181` (unknown arm raises) and `:245-267` (`predict_split` writes one `chips.json` and manifest per directory, with no freeze hash);
- `src/fieldseg/download.py:42` (`MASK_BYTES_ESTIMATE = 250_000`), `:216-223`, `:231-237`, `:246-253` and `:319-333`;
- `src/fieldseg/manifest.py:213-226` (access-log fields);
- `scripts/chipsets.py:53-56` (schema without a load-guard field);
- `results/test/predictions/chips.json` (282 predicted); `data/processed/demo/` (no test run); `docs/test-split-access.log` (three FR lines).

One refinement, not a disagreement: in B2's AP7, `at_predict.py` does not call
`manifest.select` at all. It reads `results/at/test/test_ids.json`, which `at_download.py` writes.
So AP7 allows no `at_predict.py` line.

---

## Appendix A. Label-touch rows for Fatimah to append (verbatim JSON objects; `date` = the day appended)

R47 is the one-time unseal for the French test demo export (Decision 17, option b; Section 2.9).
Fatimah appends it before Stage H. The earlier R47 draft for the coverage figure was never appended,
and it is void because Decision 15 chose image-only lists. R30 already exists (2026-12-01) and is not
re-appended.

```json
{"id": "R36", "date": "YYYY-MM-DD", "what": "F6 test panels drawn after French test read 1 by post_read/make_f6_panels.py from read-1 ref_rasters (4 chips), before those rasters were sealed outside the project on 2026-12-03; no mask file opened", "labels_read": "FR test reference rasters (read-1 artefacts)", "split": "test", "used_for": "figure only", "revisited_after_score": "drawn after read 1; display only", "evidence": "results/test/read_1/figures/f6-test-panels.png"}
{"id": "R37", "date": "YYYY-MM-DD", "what": "decision to add Austria and to propose one A6 variant (A6-px with matched C6x), taken after reading the full French read-1 READINGS, including A6 - C6 (masked -0.0210, unmasked +0.0186), A6's under-segmentation (US 0.805, count ratio 0.587) and its XS recall (0.0197)", "labels_read": "FR test results (read-1 tables and READINGS)", "split": "test", "used_for": "scope of the extension; the A6-px proposal and its direction", "revisited_after_score": "yes: decided after FR test read 1", "evidence": "docs/design/extension-AT-PK-design.md"}
{"id": "R38", "date": "YYYY-MM-DD", "what": "AT validation mask preflight: guards M1-M6, alignment, empty detection", "labels_read": "AT val masks", "split": "val", "used_for": "AT scored set", "revisited_after_score": "no", "evidence": "results/at/val/mask_preflight_at.json"}
{"id": "R39", "date": "YYYY-MM-DD", "what": "AT local sweep: the validation objective's counts on the AT scored validation chips (scripts/sweep_val.py with --cfg-root configs/at; its built-in check names R21)", "labels_read": "AT val masks", "split": "val", "used_for": "every AT-local val-tuned parameter", "revisited_after_score": "no", "evidence": "results/at/val/sweep/"}
{"id": "R40", "date": "YYYY-MM-DD", "what": "AT label-free selections (A6-LF, C6-LF-Esp, KM-LF, GMM-LF) from results/at/val/sweep/LF only", "labels_read": "none", "split": "val", "used_for": "those rows' AT-local parameters", "revisited_after_score": "no", "evidence": "results/at/val/lf_selection.json"}
{"id": "R41", "date": "YYYY-MM-DD", "what": "AT single logged grid extension (edge trigger reads AT val F1; span trigger reads counts over the AT scored set)", "labels_read": "AT val masks", "split": "val", "used_for": "which axes extend, once, for AT", "revisited_after_score": "once, by rule", "evidence": "results/at/val/extension.json"}
{"id": "R42", "date": "YYYY-MM-DD", "what": "A6-px tau selection only (single extension) on the 255 scored French validation chips; transfer freeze of A6-px; the algorithm was fixed before any A6-px score", "labels_read": "FR val masks", "split": "val", "used_for": "A6-px French-selected tau", "revisited_after_score": "yes: the variant was proposed after FR test read 1 (R37)", "evidence": "results/fr-a6px/selection.json"}
{"id": "R43", "date": "YYYY-MM-DD", "what": "A6-px and C6x selection on the AT scored validation chips", "labels_read": "AT val masks", "split": "val", "used_for": "A6-px and C6x AT-local parameters", "revisited_after_score": "yes: the variant was proposed after FR test read 1 (R37)", "evidence": "results/at/a6px/selection.json"}
{"id": "R44", "date": "YYYY-MM-DD", "what": "AT validation evaluation after the AT freeze (scripts/evaluate_val.py with --cfg-root configs/at; its built-in check names R25) and the rehearsal of the AT read code: local path on AT val, transfer path on FR val (reproduces results/rehearsal/tables.json)", "labels_read": "AT val masks; FR val masks", "split": "val", "used_for": "reproducing tables exactly; val-test drop row; nothing chosen", "revisited_after_score": "never", "evidence": "results/at/rehearsal/check.json"}
{"id": "R45", "date": "YYYY-MM-DD", "what": "Austrian test read 1 (after GO AT-test-read): transfer and local freezes scored on the same chips", "labels_read": "AT test masks", "split": "test", "used_for": "reporting only", "revisited_after_score": "never", "evidence": "results/at/test/test_reads.jsonl"}
{"id": "R46", "date": "YYYY-MM-DD", "what": "demo export of AT test chips from AT read-1 artefacts (tuples, object tables, ref rasters); no mask opened", "labels_read": "AT test reference data, as already read by R45", "split": "test", "used_for": "display only", "revisited_after_score": "never", "evidence": "data/processed/demo/at-test/demo_manifest.json"}
{"id": "R47", "date": "YYYY-MM-DD", "what": "one-time unseal of the 269 French read-1 reference rasters for the display-only French test demo export (R30): copied from the sealed folder, verified against SHA256SUMS and results/test/read_1/MANIFEST.sha256, read only by webapp/fieldexport/build.py --split test, then the working copies deleted and the sealed masters re-verified; no mask opened; no new score or aggregate computed", "labels_read": "FR test reference rasters (read-1 artefacts, as already read by R29)", "split": "test", "used_for": "display only (demo layers)", "revisited_after_score": "after read 1; display only", "evidence": "data/processed/demo/test/demo_manifest.json"}
```

## Appendix B. Gate-line prefixes and the French prefixes they must not collide with

| New line (where) | Must not start with (French, `protocol.py`) |
|---|---|
| `PREREG AT-PK design sha256=`, `PREREG AT-PK amend-<n> sha256=` (worklog) | none |
| `A6-px probe `, `A6-px dropped (probe guard) `, `AT-test-read void (`, `AT-RULING (Fatimah, ` (worklog) | none |
| (all new lines, worklog) | also `SCRATCH-INVENTORY` and `DRAFT-AUTHOR-EXPOSURE`, which French code parses; none of the new lines starts with either (R19) |
| `GO FR-test-demo-unseal (Fatimah, `, `FR-REF-UNSEAL start (`, `FR-REF-UNSEAL end (`, `FR-REF-UNSEAL aborted (` (worklog) | `GO test-read (Fatimah, `, `GO test-read-2 (Fatimah, ` (no collision) |
| `GO AT-sweep (Fatimah, `, `GO AT-extension-sweep (Fatimah, `, `GO AT-test-read (Fatimah, `, `GO AT-test-read-2 (Fatimah, `, `GO PK-tiles (Fatimah, ` (worklog) | `GO test-read (Fatimah, `, `GO test-read-2 (Fatimah, ` |
| `AT-TEST-SCRIPTS reviewed (independent review, ` (worklog) | `protocol.REVIEW_PREFIX` |
| `PREDICTIONS AT-test h_pred=` (worklog) | `PREDICTIONS test h_pred=` |
| `- AT ledger: …` (worklog copies) | `EXTENSION grids-full-ext.json sha256=`, `FROZEN `, `FROZEN-V<n> ` |
| `EXTENSION grids-full-ext.json sha256=` and `FROZEN …` (**only** in `docs/at-gates.md`) | nothing in `docs/at-gates.md` is French |
