# fieldseg: the pipeline package

The full-scope build is written and tested: the Phase 0 data layer, the arms (Track A, C6, Track B, KMeans,
GaussianMixture, connectivity-constrained Ward, E1), the floors, the scoring and aggregation, the selection and
freeze, the statistics and the report. The test suite (`tests/`, 362 passing on the last full run) uses synthetic
data only. **No validation sweep has run, no parameter is frozen, and there are no results.** The status and the
gate conditions are in `docs/open-questions.md` and the 2026-12-01 worklog entry.

`__init__.py` exports only `manifest`, `download` and `io` (`__all__`). Every other module is imported by path, for
example `from fieldseg import features, track_a`. The scripts in `scripts/` add `src/` to `sys.path` themselves.
Data paths are always passed as arguments. Nothing in this package hard-codes a path under `data/`.

## Phase 0: the data layer

- `manifest.py`: which chips may be used.
  - `load_manifest` validates the official URL list with the stdlib `csv` module: exact header, `file_id`
    format, the URL pattern for each chip, and the split counts. It reads only the four allowed columns.
  - `fetch_manifest` downloads the list atomically, then validates it.
  - `select` is the only way to choose chips. `country` and `split` are required keyword arguments.
    `EXCLUDED_FILE_IDS` (FR_52612, FR_10130, FR_39382, SI_1696) are dropped before any `limit`. The test split is
    refused unless an explicit flag, a reason of 20 or more characters, and an access log are all given, and each
    such selection is appended to the log.
- `download.py`: fetches chips and verifies them.
  - `download_chips` runs with 1 to 4 workers (default 2). It resumes partial files with HTTP `Range`, retries with
    backoff on connection errors, timeouts and 429/5xx, and checks free disk space before the run and before each file.
  - `--kind images|masks|both` (default both) selects what is fetched. It cannot fetch by chip id: a batch pulls
    all of its images. Known gap, disclosed in the worklog.
  - `verify_image` checks the five variables, their shape, the time axis, and the file size against an allow-list
    (exactly 7,883,905 bytes, or 7,885,315 or 7,883,210). `verify_mask` checks shape and dtype only. It computes
    nothing from the mask contents.
  - Command line: `.venv/bin/python -I src/fieldseg/download.py --root <root> --country FR --split val [--limit N] [--workers 1..4] [--kind ...] [--fetch-manifest]`.
    Exit codes: 0 all verified, 1 some failed, 2 usage error or refused, 3 aborted by the disk guard.
    The test split needs `--allow-test` and `--reason`, and is not used for any fetch in this project.
- `io.py`: reads chips and masks, with integrity guards.
  - `load_chip` returns reflectance `(6, 4, 256, 256)` (time, band, row, col) for B2, B3, B4, B8, stored as reflectance
    times 10,000. It also returns the shipped NDVI, the pixel coordinates and the CRS (stored as `spatial_ref` or `crs_wkt`).
  - `valid_pixels` marks a pixel valid only when all four bands are finite, none is exactly 0.0, and B4 + B8 > 0.
    `ndvi` recomputes NDVI from B4 and B8 in float64. `reflectance` divides by 10,000.
  - Chip guards C1 to C6 raise `ChipIntegrityError`. Guard C4 compares the recomputed NDVI with the shipped NDVI and
    catches a swapped B4/B8. Phase 0's image QC did not test for the -9999 nodata fill. The validation sweep found it in
    12 chips, and the chip rule (below) excludes them.
  - `load_mask` returns the extent, boundary, distance and field-ID layers (band indices 0 to 3). Guards M1 to M6 raise
    `MaskIntegrityError` with a code and never permute bands. M7 is a warning only.
  - `is_empty`, `field_ids`, `field_table` and `check_alignment` are the field-level helpers.
  - **One guarded reader.** `io.load_chip` stays the only reader of chips. xarray is not used to open chips
    (ADR 0013, xarray use).

## The chip rule and the chip sets

- A chip is excluded from every chip set, on every split, if any pixel has no valid month in all six dates. It reads
  images only. `features.UnusableChipError` is raised for such a pixel.
- The rule removes 12 French validation chips, logged by name in the worklog (2026-12-01). The LF set has 269 chips;
  the scored set has 255 (the LF set, minus 13 empty masks, minus FR_16124).
- `scripts/chipsets.py` writes the chip sets from images only, and halts unless the exclusions are exactly the 12.
  `select.py` holds `SCORED_EXCLUDE = {"FR_16124": "mask fails M6; Phase 0 waiver"}`, `lf_ids`, `scored_ids`, `ids_sha256`.

## Features and the arms

- `features.py`: the six-month NDVI stack and the feature (ADR 0009).
  - `ndvi_stack(chip)` returns float64 `(6, H, W)`: NDVI from `io.ndvi`, with each pixel's NaN months filled by
    `np.interp` over `TIME_OFFSETS` (0, 31, 61, 92, 122, 153 days), holding the nearest valid value beyond the ends.
  - `feature(stack, months)` returns float64 `(H, W, D)`: the chosen months, moved to the last axis and divided by
    `sqrt(D)`. There is no z-scoring.
- `track_a.py`: Track A (SLIC, a 4-neighbour RAG, Ward-increment merge, threshold replay).
  - `superpixels(f, n_segments, m0)`: SLIC with compactness m0/r, int32 labels from 1.
  - `merge_log(f, S)` returns a `MergeLog`. `replay(log, taus)` returns one int32 raster per tau, equal to a fresh
    `merge_hierarchical` at each tau (checked on FR_11390 at six tau values).
  - `segment_track_a(f, n_segments, m0, tau)` runs the whole chain for one configuration. Used by A6, A1 and Amean.
- `cews.py`: C6, a CEWS-inspired re-implementation of Steps 1-3 on the six NDVI dates, with watershed. The
  label-dependent Step 4 is omitted. Never called "CEWS".
  - `c6_surface(stack, sigma_c, q_hi, sigma_g)`, `c6_from_surface(Gs, k, shape=(256, 256))`, `segment_c6(...)`.
- `trackb.py`: Track B. A temporal neighbour-dissimilarity surface and an h-minima watershed, with no SLIC.
  - `dissimilarity(f)`, `b_surface(f, sigma_g)`, `segment_b(f, sigma_g, k)`.
- `skarms.py`: the scikit-learn arms, each wrapped in `threadpool_limits(1)`. Takes arrays, not files.
  - `kmeans_clusters(f, k)` (KMeans, n_init 10), `gmm_init` and `gmm_clusters` (GaussianMixture initialised from KM's
    best-of-10 assignment; `ConvergenceWarning` suppressed, `converged_` returned for counting).
  - `cluster_components`, `mmu_merge(L0, a)` and `mmu_series(L0, a_values)` (4-connected components, then the minimum-mapping-unit
    merge; `mmu_series` returns its list in ascending-a order).
  - `silhouette_indices(n_pixels)` and `silhouette_fixed(f, C)`: silhouette on feature-space cluster labels, 5,000 fixed
    pixels (KM-LF). For inputs smaller than 65,536 pixels, the draw is `min(5000, n_pixels)` indices from the same generator.
  - `skw_labels(f, S, n_clusters)`: `AgglomerativeClustering` (Ward, superpixel connectivity) on frozen A6's superpixels.
  - `pca_ndvi(X)`: PCA (six components, full SVD) on the fixed pixel sample, for the analysis figure only.
- `floors.py`: the two floors, derived from frozen A6 and with no free parameter.
  - `floor_grid(shape, n_target)`: a regular square grid. `floor_slic(f, n_segments, m0)`: A6's SLIC with no merge.
- `select.py`: the selection helpers for the sweep, the selection and the freeze (ADR 0012).
  - Enumeration: `enum_a6`, `enum_a1`, `enum_c6`, `n_list` (the cost rule drops N = 6000 when asked), `arm_axes`, `enumerate_grid`.
  - Label-free criteria: `espindola_terms(f, labels)` and `espindola_select` (Espindola F, mean per configuration).
    `vi_pair`, `vi_stability_row`, `vi_pick`, `vi_fallback` implement the variation-of-information fallback for an edge tau.
  - Selection: `argmax_with_ties`, `tie_set` (the tie rule), `select_arm`, `span_check`, `edge_flags` (edge-limited
    and span-limited flags; month is never flagged), `cost_plan`, `extension_plan`, `extension_cost_plan`,
    `project_extension` (the one logged extension: triggers, cut order, 120-min cap).
  - Grids: `build_grids_full(base, arms)` writes the full-scope grid values once, as floats. `load_chipsets`.
  - Hashing and pins: `code_hash`, `code_relpaths`, `sha256_file`, `runtime_versions`, `runtime_mismatches`,
    `lock_mismatches(lock_path)` (checks the installed set against `requirements.lock`).
- `metrics.py`: per-chip scoring in raster space (ADRs 0010 and 0011).
  - `score_chip(pred, extent, field_id, *, frame_rule=True, counts_only=False)` returns the per-chip tuple of
    numerators and denominators (TP, FP_masked, FP_unmasked, FN, void and frame counts, OS and US terms, size-bin
    counts, boundary counts at d = 1, 2, 3, and the masked and unmasked OS and US sums). The counts-only path is the
    fast path the sweep uses.
  - `object_tables(pred, extent, field_id, *, frame_rule=True)` returns the per-object rows for the reference and the
    prediction. `score_empty(pred)` scores an empty reference. `split_multipart(field_id, extent)` marks whole multipart IDs.
  - `boundary_counts`, `size_bin` (XS < 50, S 50-199, M 200-999, L >= 1000 pixels). Constants `TUPLE_KEYS`, `COUNT_KEYS`,
    `D_TOL = (1, 2, 3)`.
- `aggregate.py`: pooling and uncertainty, from the per-chip tuples.
  - `stack_tuples`, `pooled`, `per_chip`, `macro`, `chip_median` (the count ratio uses the per-chip median).
  - `METRICS` is the name-to-formula map that every other module uses. It includes `OS_unweighted` and `US_unweighted`.
  - `boot_indices(n, B=10000, seed=20261201)` and `bootstrap_ci`, `paired_delta_ci` (2.5 and 97.5 percentiles, linear interpolation).
  - Block bootstrap: `block_clusters(ids, cx, cy, gap_m=2560)` links chips within a 2,560 m gap; `block_indices`
    (seed 20261202); `cluster_table`.
  - Holm and the H1 verdict: `boot_p`, `holm(p)` (a NaN p-value stays NaN and still counts toward m), `h1_outcome`, `least_favourable`.
- `xlayer.py`: the xarray layer. It is used for figures, for the per-arm counts and for assembling the extended grid.
  - `chip_dataset(chip, stack=None)`: a labelled Dataset (time, y, x; EPSG:3035 coordinates; CRS attributes). Its
    `refl` variable holds reflectance 0..1 (float32, dimensions time, band, y, x), not the stored x10000 scale.
  - `label_trajectories(stack, labels)`: DataArray.groupby on the label raster, for polygon NDVI means.
  - `counts_dataset(counts, chips, axes)`: one int64 DataArray per arm. The arm's NetCDF file is written with h5netcdf.
  - `assemble_effective(parts, chips, ...)`: fills the extended grid by integer position, asserts every cell is filled
    exactly once, and raises `AssemblyError` (a subclass of AssertionError and ValueError) on an unfilled cell, a double
    fill or an out-of-range index. It never uses `xr.concat`, `sortby` or float-label alignment.
  - `pooled_f1(summed, masked=True)`: delegates to `aggregate.METRICS`, so the F1 formula lives in one place.
  - Every reduction uses `skipna=False`.
- `strata.py`: the stratified analysis (exploratory). `adjacency(field_id)` is a verbatim copy of the Phase 0 adjacency,
  because a script cannot be imported from the package. `neighbour_contrast`, `tertile_cuts`, `tertile_bin` (returns -1 for NaN;
  otherwise the values follow `np.digitize(right=True)`).
- `contrasts.py`: the descriptive and H1 contrasts.
  - `HOLM_FAMILY = (("A6","Amean"), ("Amean","A1"), ("A6","C6"))`, masked object F1.
  - `h1_four(t_a6, t_a1, idx, clusters, cidx, *, declare=True)`: the four H1 computations (tile and block bootstrap, masked and
    unmasked) and the least favourable verdict. With `declare=False` the outcomes are None.
  - `holm_rows`, `descriptive_pairs`, `descriptive_rows`, `strata_rows`, `budget_note` (generated from `frozen.json`; discloses
    every edge-limited, span-limited, bounded-axis and extension-cut flag of either side).
- `report.py`: the tables and the captions.
  - `build_tables(tuples, per_parcel, idx, block, frozen, split, ...)` builds T1 to T10 (T8 and T10 are complete).
    `render_markdown(tables)` is a plain rendering; the captions are the spec's wording. `C1` is printed after T4, T8,
    T9 and T10 and in every F1, recall, OS and US figure caption. `LF_CAPTION` is printed under the LF tables.
  - `score_predictions(pred_dir, chip_ids, mask_loader, frozen, *, image_loader=None)`, `evaluate_split`,
    `sensitivity_extras`, `skw_agreement`, `write_tuples`, `read_tuples`, `make_mask_loader`, `dump_json`.
  - `draft_author_answer(worklog)` reads the worklog line that answers the draft-author question, or returns "unknown".
    The line itself is the project lead's to write.
- `frozen_run.py`: the freeze and the prediction path.
  - `build_pins(root, cfg, out, worklog)` writes the pins into `frozen.json`: code hashes, derived-file hashes, runtime versions.
  - `verify_frozen(root, frozen_path, out_root=None, *, cfg=None, ...)`: refuses on any changed code file, changed key file,
    changed derived file, or runtime mismatch.
  - `segment_frozen(chip, stack, frozen)` runs the frozen arms for one chip. `predict_split(chips, out_dir, frozen, workers=6)`
    writes predictions and a hashed `MANIFEST.sha256` (`write_manifest`, `check_manifest`).
- `protocol.py`: the protocol and the guards shared by every script.
  - Worklog prefixes the code reads at the start of a line: `GO test-read (Fatimah, ` (the single test read),
    `GO test-read-2 (Fatimah, ` (a second read), `SCRATCH-INVENTORY test-files-removed (Fatimah, `, `TEST-SCRIPTS reviewed (lead review, `,
    `EXTENSION grids-full-ext.json sha256=` (exactly one line), and `PREDICTIONS test h_pred=`.
  - `touch_rows`, `require_touch(root, row_id)` read `configs/label_touch.json`. `check_single_extension` and
    `test_preconditions` enforce the single extension and the test-read preconditions.
  - `install_label_free_guards(out_root)` installs an audit hook for the label-free selection. `_forbidden(path,
    out_root, results_root)` is the path test that the hook applies.
  - Every script takes `--root`, `--cfg-root`, `--out-root` and `--worklog` (`add_path_args`, `paths_from`).
- `select_lf` and the label-free rules: `scripts/select_lf.py` is guarded by the audit hook above and an h5py wrapper
  (h5py raises no `open` audit event). Its criteria are written before any mask opens.

## Not in this package

- `scripts/phase0_separability.py`: the Phase 0 gate (adjacent-parcel separability). It holds the adjacency,
  split-half, distance, bootstrap and verdict code in one file, and imports `fieldseg.io` and `fieldseg.manifest`. The result note is not included in
  this repository.
- The validation and test scripts, `scripts/sweep_val.py`, `select_lf.py`, `select_params.py`, `extend_grids.py`,
  `evaluate_val.py`, `predict_test.py`, `evaluate_test.py`, `check_rehearsal.py`, `make_figures.py`, `stress_screen.py`,
  `evaluate_stress.py`, `chipsets.py`, `make_grids_full.py` and `env_check.py`. They are the entry points. Commands are in
  the root `README.md`.
- `webapp/fieldexport/` (the offline demo export, which imports no Django). See `webapp/README.md`.
- `vectorize.py` is not a module here. Polygonisation is in `webapp/fieldexport/polygons.py`.
