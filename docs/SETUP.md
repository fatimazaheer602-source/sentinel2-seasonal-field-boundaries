# Setup guide

This guide takes a new person from an empty folder to the running web map, the tests and the poster. All
commands are run from the repository root (the folder that contains `README.md`). If your path contains a space,
keep it in double quotes in every command.

## 1. Prerequisites

| Need | Why | Notes |
|---|---|---|
| Python 3.10 | Everything | The project was built and tested on Python 3.10.12. Other versions are untested; the pinned wheels (numpy 1.24.3, scipy 1.11.1, rasterio 1.3.10 and others) may not exist for them. |
| pip with binary wheels | Installing the pinned packages | No compiler is needed. No GPU and no PyTorch. |
| About 4 GB of free RAM | The heavy pipeline steps | The web app and the tests need far less. |
| Node.js, Google Chrome, `pdftoppm` and `pdfinfo` (poppler) | Only to rebuild the poster | Optional. Section 7. |

Works on Linux, macOS and Windows. The commands below are written for Linux and macOS. On Windows (PowerShell or
Command Prompt) replace `.venv/bin/python` with `.venv\Scripts\python`, and set environment variables with
`set NAME=value` (Command Prompt) or `$env:NAME="value"` (PowerShell) instead of `NAME=value command`. The poster
build script is a bash script, so use WSL or Git Bash for it.

Every project script is run as `python -I -B <script> <arguments>`. `-I` stops Python from importing code from the
current folder or from `PYTHONPATH`; this matters because the scripts read downloaded data. `-B` stops it writing
`__pycache__`. The scripts add `src/` to the import path themselves.

## 2. Create the environment

```
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.lock
```

`requirements.lock` holds the exact versions of everything in the author's environment (including pip 26.3), and it
is what to install.

`requirements.txt` lists only the direct packages. Installing from it alone picks up newer versions of some indirect
packages; the checks on frozen settings then refuse to run and part of `tests` fails.

## 3. Get the data

The code never reads from a hardcoded data path. Data is expected under `data/`. There are two ways to get it.

### 3a. Download the dataset (recommended)

On Linux:

```
sh download_data.sh
```

On Windows (Command Prompt):

```
download_data.bat
```

The script checks the free disk space (about 11 GB is needed while it runs), downloads
`sentinel2-seasonal-field-boundaries-dataset.zip` (5.24 GB), checks its size and sha256, unpacks it into `data/` and
then deletes the ZIP. If it is interrupted, run it again: it continues where it stopped. `--keep-zip` keeps the ZIP
and `--verify` checks every unpacked file.

If the download fails, download the file in a web browser from <https://drive.google.com/open?id=1s4hbbZT5V7Su5gSs0iL2nH10tx2_NDbU>
and run `sh download_data.sh --zip /path/to/sentinel2-seasonal-field-boundaries-dataset.zip` (Windows:
`download_data.bat --zip C:\path\to\sentinel2-seasonal-field-boundaries-dataset.zip`).

The dataset holds the data the demo and the validation steps need:

- `data/processed/demo/`: the prepared display files the web map serves,
- `data/interim/`: the large-area mosaics and the Punjab tiles,
- `data/raw/ai4boundaries/`: the validation image chips and masks (France, Austria), plus 10 Slovenian
  training-split chips used only for the qualitative stress figure.

It holds no test-split images or reference masks. When it is unpacked, continue at section 4.

### 3b. Re-download from the source

Chips come from the AI4Boundaries open-data server of the European Commission Joint Research Centre. The official
URL list is already in the repository:
`data/raw/ai4boundaries/ai4boundaries_ftp_urls_sentinel2_split.csv`. Downloads resume if interrupted, and every file
is verified. Do not download the source server's dataset zips: fetch chips with these scripts.

France, validation split (images and masks):

```
.venv/bin/python -I src/fieldseg/download.py --root . --country FR --split val --kind both
```

Options (from `--help`): `--country` is one of AT, ES, FR, LU, NL, SE, SI; `--split` is train, val or test;
`--kind` is images, masks or both; `--limit N` fetches only N chips (useful for a trial, for example
`--limit 10`); `--workers N` sets parallel downloads (default 2).

Austria, validation split:

```
.venv/bin/python -I atpk/at_download.py --root . --split val --kind both
```

Austria needs `--split val` or `--split test`; `--kind` is images, masks or both; `--resume-images` and `--workers`
are optional.

Files land in `data/raw/ai4boundaries/images/<country>/` and `.../masks/<country>/`.

**The test split is reserved.** The French and Austrian test splits were each read once, after the settings were
frozen, and the read is logged in `docs/worklog.md` and `docs/test-split-access.log`. The French download script
(`src/fieldseg/download.py`) refuses the test split unless `--allow-test` and a `--reason` of at least 20
characters are given; the Austrian one (`atpk/at_download.py`) only fetches test images when its recorded
pre-conditions hold and never fetches test masks. Do not download it to "try things": a second read would no longer be a clean test. The test
results you need are already in `results/test/read_1/` and `results/at/test/read_2/`.

The demo's prepared display files (`data/processed/demo/`) and the mosaics are produced by the build steps in
section 6. Re-creating them from scratch also needs Sentinel-2 composites that are not downloadable with the
scripts above. Use the dataset ZIP for those.

## 4. Run the web app

The web app is Django plus Leaflet. It never processes images while serving a page: the pipeline writes files, and
Django indexes them in SQLite (`webapp/db.sqlite3`, created on first use and not tracked in git).

```
# 1. create the database
.venv/bin/python -I -B webapp/manage.py migrate

# 2. load each prepared run (each command checks the sha256 of every file it lists)
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/val/demo_manifest.json
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/pk/demo_manifest.json
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-pk/demo_manifest.json
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-fr/demo_manifest.json
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-at/demo_manifest.json

# 3. start the server
.venv/bin/python -I -B webapp/manage.py runserver 127.0.0.1:8000
```

Open <http://127.0.0.1:8000/>. Use `127.0.0.1` or `localhost`; the server rejects other host names.

What each run is: `val` is the French validation tiles, `pk` the six unscored Punjab tiles, and `mosaic-pk`,
`mosaic-fr`, `mosaic-at` the three 10 km large-area blocks (Sahiwal, Beauce, Marchfeld). Loading a run twice
replaces it, so repeating a command is safe. If a checksum does not match, the command refuses the whole run:
unpack the dataset ZIP again, and do not edit the files. There is also an optional `data/processed/demo/synthetic/` run (two
synthetic tiles) that can be loaded the same way if its folder is present.

The Austrian test run (`data/processed/demo/at-test/`) is deliberately not in the dataset ZIP, because its reference
outlines come from the test split. Without it, the Austria card on the start screen and the Austria navigation link
are hidden, so the app as shipped shows France (validation tiles), Punjab and the three large areas (the Marchfeld
block is in Austria, but it is listed under Large areas). The Austria test results are in
`results/at/test/read_2/tables.md` and on the Full details page. Everything else works.

Pages (top navigation):

| Page | Address | What it is |
|---|---|---|
| Overview | `/overview/` | Plain-language story: the problem, what was done, no training, results, where it struggles |
| How to read this map | shown on map pages | A short guide to the colours and controls |
| Regions (France, Austria, Punjab, Large areas) | `/` and the region links | The interactive map with side-by-side and score panels |
| Dashboard | `/dashboard/` | Segment size and greenness statistics per region |
| Full details | `/method/` | Every number, with interactive figures |
| About | `/about/` | The frozen settings and what was and was not used |

The tutorial [`docs/tutorial/demo-tutorial.md`](tutorial/demo-tutorial.md) walks through every page with screenshots.

## 5. Run the tests

There are several suites. Set the thread limits as shown to keep memory use low. On Windows use `set` as described in
section 1.

```
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 .venv/bin/python -I -B -m pytest -p no:cacheprovider tests -q
.venv/bin/python -I -B -m pytest -p no:cacheprovider atpk/tests -q
.venv/bin/python -I -B -m pytest -p no:cacheprovider vizdata/tests -q
.venv/bin/python -I -B -m pytest -p no:cacheprovider webapp/tests -q
.venv/bin/python -I -B -m pytest -p no:cacheprovider mosaic/tests -q
.venv/bin/python -I -B -m pytest -p no:cacheprovider worked_maths -q
.venv/bin/python -I -B webapp/manage.py test fieldmap
```

The main suite (`tests/`) uses synthetic data only and takes a few minutes (383 tests).

Expected on a fresh checkout without the dataset ZIP data (counts as observed when this guide was written):

| Suite | Result |
|---|---|
| `atpk/tests` | 272 passed, 1 skipped (needs French validation images) |
| `webapp/tests` | 92 passed |
| `mosaic/tests` | 15 passed |
| `fieldmap` (Django) | 86 tests OK |
| `vizdata/tests` | 25 passed, 4 skipped (the skips need the demo database or raw images) |

Known failures in the published copy (not bugs in the method):

- `worked_maths/test_compute.py` (3 errors, `ProtocolError`): the worked-maths script checks that the frozen
  settings file still has the sha256 recorded before the test read. Wording in some source and configuration files
  was edited when this public copy was prepared, so the pinned hashes in `configs/frozen*.json` and
  `configs/at/*.json` no longer match. This is expected in the public copy (see the "Public-copy note" at the end of
  `docs/worklog.md`); the numbers themselves are unchanged. The other 13 tests in `worked_maths/` pass.
- `post_read/test_make_f6_panels.py` (1 failure): it needs a French test-split image
  (`data/raw/ai4boundaries/images/FR/FR_17049_S2_10m_256.nc`), which is not distributed.

Every other test in the suites above passes.

## 6. Reproduce the pipeline (overview)

This is a map of the main scripts in order, with the exact commands for the first steps. The full run is
protocol-gated: later steps check the worklog and the label-touch register and refuse to start without the
recorded pre-conditions, which exist to stop anyone tuning on test data. The complete annotated command list, with
the checks, is in [`docs/PROJECT-NOTES.md`](PROJECT-NOTES.md) (section "Full validation run"); read it before
running anything heavy. A full French validation sweep takes roughly 2.5 hours on 6 CPU workers.

The scripts below read the search grid hash `G` and the current freeze file (`configs/frozen_v3.json`).

```
# 1. check the environment and chip lists (images only)
.venv/bin/python -I -B scripts/env_check.py
.venv/bin/python -I -B scripts/chipsets.py --out configs/chipsets.json

# 2. write the search grids
.venv/bin/python -I -B scripts/make_grids_full.py --out configs/grids-full.json
G=$(sha256sum configs/grids-full.json | cut -d' ' -f1)       # on macOS: shasum -a 256

# 3. sweep the validation chips, then select settings
.venv/bin/python -I -B scripts/sweep_val.py --grids-sha256 "$G" --workers 6
.venv/bin/python -I -B scripts/select_lf.py --grids-sha256 "$G" --workers 6
.venv/bin/python -I -B scripts/select_params.py --grids-sha256 "$G" --pass1
.venv/bin/python -I -B scripts/extend_grids.py --grids-sha256 "$G"

# 4. freeze, then score validation and draw figures
.venv/bin/python -I -B scripts/evaluate_val.py --frozen configs/frozen_v3.json --workers 6
.venv/bin/python -I -B scripts/make_figures.py --frozen configs/frozen_v3.json

# 5. predict and score the test split (one read only; reserved, see section 3b)
#    scripts/predict_test.py, scripts/evaluate_test.py
```

Austria and Punjab: `atpk/at_run.py` wraps the same scripts for Austria and checks the gates for each step
(`.venv/bin/python -I -B atpk/at_run.py <step> --print-only` shows what a step would run without starting it; steps
are probe, sweep, assemble, select-lf, select-pass1, extend, extend-complete, ext-sweep, select-final, evaluate).
`atpk/pk_predict.py` and `atpk/pk_tiles.py` handle the unscored Punjab tiles. `mosaic/build_block.py`,
`mosaic/predict_block.py` and `mosaic/export_block.py` build the 10 km large-area blocks (each takes
`--region`).

Web export and precomputed figure data:

```
.venv/bin/python -I -B webapp/fieldexport/build.py --frozen configs/frozen_v3.json \
    --predictions results/val-full/predictions --tuples results/val-full/tuples \
    --images-dir data/raw/ai4boundaries/images/FR --masks-dir data/raw/ai4boundaries/masks/FR \
    --stress-chip <FR chip id> --out data/processed/demo/val
.venv/bin/python -I -B vizdata/dashboard.py --root "$PWD" --db webapp/db.sqlite3 --out webapp/fieldmap/static/fieldmap/viz
.venv/bin/python -I -B vizdata/results_figs.py --root "$PWD" --out webapp/fieldmap/static/fieldmap/viz/method
```

The validation outputs under `results/val-full/` and the export are produced by the steps above and are not
tracked in git (they are ignored by `.gitignore`).

## 7. Rebuild the poster

Needs Node.js (v20 was used), Google Chrome or Chromium (`google-chrome` on the path), and poppler-utils (`pdfinfo`,
`pdftoppm`). Linux or macOS shell. Install the KaTeX module once, at the repository root (`package.json` pins it):

```
npm install
```

`docs/poster-v3/` is the current poster, and `docs/poster/` and `docs/poster-v2/` are earlier versions.

Poster 2 (`docs/poster-v2/`, A0 portrait; an earlier version):

```
bash docs/poster-v2/scripts/build.sh
```

This renders `poster.src.html` to `poster.html`, prints `poster.pdf` with headless Chrome, and writes
`poster-preview.png`. It produces a one-page A0 PDF. `bash docs/poster-v2/scripts/measure.sh` prints, per column,
the content height against the space available.

Poster 1 (`docs/poster/`) has no one-step build script. The two steps it uses are
`node docs/poster/scripts/build_poster.js docs/poster node_modules/katex 13` (the last argument is the body font
size in points; the poster was built at 13) and printing `poster.html` to PDF with Chrome's `--print-to-pdf`. The
figure width variables (`FIGVARS`) shown in the committed `poster.html` are
`--w1:110mm;--w7:100mm;--w4:220mm;--w2:170mm;--w6:160mm;`. To check the fit, run
`FIGVARS='--w1:110mm;--w7:100mm;--w4:220mm;--w2:170mm;--w6:160mm;' bash docs/poster/scripts/measure.sh 13`.
Poster 1 is kept for the record.

## 8. Where to start reading

1. **The poster**: [`docs/poster-v3/poster.pdf`](poster-v3/poster.pdf), the whole project on one page.
2. **The tutorial**: [`docs/tutorial/demo-tutorial.md`](tutorial/demo-tutorial.md), a tour of the web map.
3. **The decisions**: [`docs/decisions/`](decisions/) holds one short record for each design, method and
   evaluation choice, with the reasoning. Start with `docs/decisions/README.md`.
4. **The worked maths**: [`docs/worked-maths/worked-maths.md`](worked-maths/worked-maths.md) follows one real tile
   through SLIC and Ward merging with real numbers, every value cross-checked by code.
5. **The results tables**: [`results/test/read_1/tables.md`](../results/test/read_1/tables.md) (France) and
   [`results/at/test/read_2/tables.md`](../results/at/test/read_2/tables.md) (Austria).
6. **The detailed notes**: [`docs/PROJECT-NOTES.md`](PROJECT-NOTES.md), the long internal README with every arm,
   check and command.

## 9. Licence and data credit

Imagery and reference parcels: AI4Boundaries (European Commission Joint Research Centre), CC BY 4.0. Contains
modified Copernicus Sentinel data 2019. Leaflet 1.9.4 is bundled under `webapp/fieldmap/static/` with its licence.
Downloaded data is untrusted input: keep it under `data/raw/`, never commit it, and read it only with `python -I`.
