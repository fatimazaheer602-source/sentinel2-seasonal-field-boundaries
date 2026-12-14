# webapp: export package and Django + Leaflet demo

Spec: `docs/design/build-spec-full.md` Section 14. The pipeline runs offline and writes files. Django indexes them in
SQLite and serves them to Leaflet. **No image processing happens in a request.** The demo is built and tested on a
deterministic two-chip synthetic sample only. No real export exists yet. It runs only after the freeze and `verify_frozen`,
and it stays local, because the AI4Boundaries licence is recorded as unverified (`docs/open-questions.md`).

## Layout

    fieldexport/        plain Python, no Django import
      polygons.py       labelled raster -> polygons (rasterio.features.shapes, 4-connected), node insertion on shared edges,
                        shapely coverage_simplify at 10 m, reprojection 3035 -> 4326 with pyproj, RFC 7946 GeoJSON
      rasters.py        NDVI and true-colour PNGs, warped to EPSG:3857 (256 x 256, calculate_default_transform)
      build.py          the export: chip sets, layers, scores, the manifest with a sha256 per file, the size rule, the test-read guards
      banners.py        the fixed banner text for each split
      synthetic.py      the deterministic two-chip sample (SYN_0001, SYN_0002)
    fieldsite/          Django settings, urls, wsgi
    fieldmap/           models, views, urls, templates, static (Leaflet 1.9.4 vendored with its licence and VENDORED.txt),
                        management/commands/load_demo.py
    tests/              pytest: export tests (W1-W8, W12-W14), with conftest.py and helpers.py
    fieldmap/tests.py   Django tests: load_demo (W9), every URL (W10, W11), no view opens an image or mask

## Commands (from the project root; quote the path, it contains a space)

    PY=".venv/bin/python"

    # synthetic sample: writes data/processed/demo/synthetic/ (deterministic)
    $PY -I -B webapp/fieldexport/synthetic.py
    $PY -I -B webapp/manage.py migrate
    $PY -I -B webapp/manage.py load_demo data/processed/demo/synthetic/demo_manifest.json
    $PY -I -B webapp/manage.py runserver 127.0.0.1:8000

    # tests
    $PY -I -B -m pytest -p no:cacheprovider webapp/tests -q       # 30 passed on the last run
    $PY -I -B webapp/manage.py test fieldmap                       # 21 OK on the last run

    # real export, validation split, only after the freeze (R28; build.py refuses without it).
    # FROZEN is the current freeze: the highest-numbered configs/frozen_v<n>.json recorded by a worklog FROZEN-V<n> line
    # (configs/frozen_v3.json after the pre-read refreeze). Pass a --stress-chip too (the figure rule's id; see the root README).
    FROZEN="configs/frozen_v3.json"
    $PY -I -B webapp/fieldexport/build.py --frozen "$FROZEN" \
        --predictions results/val-full/predictions --tuples results/val-full/tuples \
        --images-dir data/raw/ai4boundaries/images/FR --masks-dir data/raw/ai4boundaries/masks/FR \
        --out data/processed/demo/val
    $PY -I -B webapp/manage.py load_demo data/processed/demo/val/demo_manifest.json

`build.py --split test` is the test-read export (R30). It needs Fatimah's explicit go and the read-1 artefacts. It is
not run.

## What the demo shows

- Footprints of the chips, coloured by the chip's F1 (validation numbers are selection numbers, and the page says so).
- Per-arm segments, styled as TP, FP, void, frame and under-segmentation.
- Reference toggles (matched, over-segmented, under-segmented), an NDVI time slider, and the C1 statement.
- An About page with T6 (the freeze, shown only when the `configs/frozen*.json` file's sha256 equals the run's
  `frozen_sha256`; otherwise "freeze for this run was not found") and T7 (from `configs/label_touch.json`).
- An unlabelled view of the LF-only chips.
- Numbers shown on the page are computed on the unsimplified rasters by `metrics.object_tables`. Simplification affects
  only the drawn polygons.

## Guards

- `build.py` requires the R28 label-touch row (R30 for the test split) after `verify_frozen` and before any mask is opened.
  The hash check is `verify_frozen` from `fieldseg.frozen_run`.
- `build.py` never calls `io.load_mask` on a test id. `_load_mask_for` raises `PermissionError` for any test id. Test chips
  come only from the hashed read-1 artefacts (`ref_rasters`, `object_tables`, `tuples`).
- The test split: a `ValueError` is raised in `export_chip` unless the reference is a `RefRaster` built from read-1 artefacts.
- `load_demo` refuses a manifest outside `DEMO_DATA_DIR` (set `FIELDMAP_DATA_DIR` to use another root), and refuses a manifest
  whose banner is not the fixed banner for its split.
- Every file in the manifest is listed with its sha256. `load_demo` verifies each one.
- The pre-registered size rule (spec 14.2): an arm with a median segment count over 2,000 gets layers on the 4 example chips
  only, then on 20 seeded chips instead of 40 if the total is over 300 MB, and the export halts only after that. 300 MB is
  **decimal**: `SIZE_LIMIT_BYTES = 300_000_000` (Fatimah, 2026-12-02; the earlier 300 x 1024 x 1024 read it as MiB). The total is
  the size of every file under the output folder before `demo_manifest.json` is written, measured by `_dir_bytes`. The rule is tested through its parts (`limited_arms`,
  `seeded_draw`). It has not been run end to end on real data.

## Inputs the real export reads (assumed; confirm when the artefacts exist)

These formats were written from the design. The real artefacts do not exist yet, so none has been checked against a real file.

- `configs/chipsets.json` (version 2) with keys `scored` and `lf_only` (each a dict holding `ids`) and `chip_rule_exclusions` (a dict id -> count; the older key `excluded` is accepted when it is the one present).
- `<predictions>/<arm>/<fid>.npz` with key `labels`.
- `<tuples>/<arm>.npz` with `chips` plus one array per tuple key.
- `MANIFEST.sha256` lines of the form `<sha256>  <relative path>`.
- Read-1 `object_tables` as JSON `{refs, preds}`.
- Arm names (S8): the manifest's `arms`, every layer's and score's `arm` field, the GeoJSON `arm` property and the keys of a
  reference's `per_arm` carry the **frozen arm names** (`A6-LF`, `KM@base`, `C6-LF-Esp`), read from the freeze passed to
  `--frozen` through `select.arm_file`. The files on disk keep their stems (`pred_A6LF.geojson`, `tuples/KM_at_base.npz`). An arm
  the freeze does not list keeps its stem.
- `frozen.json`: the schema is not published. The About page dumps it as it is.
- The manifest's `code_sha256` is the export's own hash: the sha256 over `src/fieldseg/*.py` and `webapp/fieldexport/*.py`. It is not `frozen.json`'s `code_sha256`; that one is written beside it as `frozen_code_sha256`, and `code_sha256_scope` says so in the manifest. `frozen_sha256` is the sha256 of the frozen file passed with `--frozen`.
- The French stress chip is passed with `--stress-chip` (the main README computes its id with the figure rule). The export of an SI chip through this path is unverified.

## Known limits

- Polygonisation adds nodes on shared edges after `rasterio.features.shapes`. Without that, the raw output fails
  `shapely.coverage_is_valid`, which the export requires before simplification.
- `simplify_coverage` falls back to the unsimplified geometries when `coverage_is_valid` fails or any result is empty.
- The bounds of the warped image contain the footprint only to within about one destination pixel (about 16 m, about 1e-4
  degrees). The test uses that tolerance. The overlay bounds are the true extent of the warped grid.
- Manifest layers carry an extra `bounds` field (lon/lat, rasters only), which the map needs for `imageOverlay`.
- The true-colour stretch uses one 2nd to 98th percentile pair for the three bands together.
- Leaflet 1.9.4 is vendored, not loaded from a CDN. `VENDORED.txt` records the sha256 of the downloaded bytes. No published
  1.9.4 hash was compared, because the download page lists only 2.0.0-beta.5 hashes.
- `ALLOWED_HOSTS` includes `testserver` so Django's test client works.
- The web implementer ran the dev server on the synthetic sample and a browser check at 1366 x 768. The only console error was a
  favicon 404. No real-data page has been rendered.
