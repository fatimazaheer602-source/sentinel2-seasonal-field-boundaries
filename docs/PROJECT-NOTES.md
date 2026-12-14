> Internal working notes kept for the record; some statements describe the development machine and an earlier stage of the project. For setup use docs/SETUP.md.

# Training-free, validation-tuned agricultural field boundary delineation

This project tests whether farm field boundaries can be drawn from Sentinel-2 satellite imagery without training
any model (a few settings are chosen on labelled validation chips). It works from six monthly composites (March to August 2019) of the
AI4Boundaries dataset. The idea is that two neighbouring fields often look different over a growing
season even when each one is uniform inside, so a time series may locate a border that one image cannot.
Nothing is trained, and everything runs on a CPU.

The method is **training-free and validation-tuned**. Its free parameters are chosen on French validation
chips only. Five rows may carry the words "label-free", because their selection reads no mask:
A6-LF, C6-LF, C6-LF-Esp, KM-LF and GMM-LF (ADR 0013). The test split is not used for any choice.

## Current state (2026-12-03)

- **The single test read is done.** It ran once, on 2026-12-02, on `configs/frozen_v3.json`, as pre-registered.
  The full readings are in [`results/test/read_1/READINGS.md`](../results/test/read_1/READINGS.md). The post-read
  review is `results/review-full/post-read/REVIEW-READ1.md` (review report, not included in this repository)
  (verdict READY-WITH-FIXES). Its open fixes are listed in `docs/worklog.md` (entry 2026-12-03).
- **Qualitative panels, not a result.** Four test chip panels and a combined panel are in
  `results/test/read_1/figures/` (`f6-test-panels.png`, `f6-test-FR_17049.png`, `f6-test-FR_35091.png`,
  `f6-test-FR_46997.png`, `f6-test-FR_24698.png`). They were drawn after the read by `post_read/make_f6_panels.py`.
- **Worked maths** (one validation chip): [`docs/worked-maths/worked-maths.md`](worked-maths/worked-maths.md). Chip FR_69573; 98 cross-checks: 69 against pipeline outputs, 8 against re-implementations, 21 identity checks; 16 tests pass.
- Next: Austria transfer and local tuning (design in progress); a few unscored Punjab example tiles for the web map.

On French test parcels (n = 269 chips, single pre-registered test read), with training-free, validation-tuned parameters, six monthly NDVI dates delineated fields better than the single month selected on validation (July): object F1 difference (A6 − A1) 0.1432, 95% CI [0.1320, 0.1540], masked; 0.1030, 95% CI [0.0941, 0.1114], unmasked. Declared H1 verdict SUPPORTED: the least favourable of four pre-registered computations (tile and block bootstrap, masked and unmasked), all four SUPPORTED.

| Quantity | Masked | Unmasked |
|---|---|---|
| ΔF1, A6 − A1, tile bootstrap (H1) | 0.1432 [0.1320, 0.1540] | 0.1030 [0.0941, 0.1114] |
| ΔF1, A6 − A1, block bootstrap | 0.1432 [0.1313, 0.1540] | 0.1030 [0.0926, 0.1125] |
| A6 object F1 | 0.2840 [0.2676, 0.3002] | 0.1988 [0.1846, 0.2122] |
| A1 object F1 | 0.1408 [0.1312, 0.1506] | 0.0958 [0.0879, 0.1035] |
| ΔF1, A6 − C6 | −0.0210 [−0.0319, −0.0095] | 0.0186 [0.0103, 0.0270] |

The published-method baseline outperformed the designated method (ΔF1 = −0.0210, CI [−0.0319, −0.0095]). Unmasked, A6 − C6 = 0.0186 [0.0103, 0.0270]. A6 also got design work that C6 did not (the m0/r compactness scaling and the sqrt(D) feature divisor). C6 is a CEWS-inspired re-implementation, flagged edge-limited (sigma_c), edge-limited (q_hi) and baseline under-searched.

No model is trained; a small number of scalar parameters per arm are selected on labelled French validation chips.

A1 is one NDVI scalar per pixel, so A6 vs A1 tests dates of NDVI, not one multispectral image against six.

Holm family reading (pre-registered words, less favourable first): not resolved at n = 269; CIs [0.1107, 0.1270] (A6 − Amean, unmasked), [−0.0214, −0.0109] (Amean − A1, unmasked). Beside it, the masked reading: Not resolved; A6 beats the average, the average vs one month is indistinguishable (A6 − Amean 0.1503 [0.1400, 0.1604]; Amean − A1 −0.0071 [−0.0149, 0.0008], masked).

What the validation labels bought, like-for-like (descriptive, no multiplicity correction): A6@base − A6-LF = 0.0158 [0.0096, 0.0215] masked; −0.0019 [−0.0069, 0.0028] unmasked (indistinguishable, which does not mean equal).

The fully label-free comparison (descriptive, no multiplicity correction; label-free selection: parameters chosen by an internal criterion that reads no mask; the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics; A6 also got design work that C6 did not): A6-LF − C6-LF-Esp = 0.0468 [0.0366, 0.0572] masked; 0.0445 [0.0367, 0.0525] unmasked.

A6 beat a regular-grid floor and an unmerged-SLIC floor (descriptive): A6 − FG 0.2591 [0.2439, 0.2741] masked, 0.1813 [0.1683, 0.1936] unmasked; A6 − FS 0.2839 [0.2675, 0.3001] masked, 0.1988 [0.1846, 0.2122] unmasked.

A6 and scikit-learn connectivity-constrained Ward on the same superpixels (SKW) are indistinguishable: 0.0011 [−0.0014, 0.0037] masked, −0.0002 [−0.0020, 0.0016] unmasked. This does not mean they are equal.

A6 test object F1: 0.2840 [0.2676, 0.3002] masked, 0.1988 [0.1846, 0.2122] unmasked; A1: 0.1408 [0.1312, 0.1506] masked, 0.0958 [0.0879, 0.1035] unmasked. Masked scoring is optimistic (unmasked beside it).

Easy fields prove the pipeline. Large, clean French parcels are pipeline validation, not a solution to fragmented fields: A6 recovers almost none of the smallest parcels (XS < 50 px recall 0.0197 [0.0155, 0.0239] vs 0.4970 [0.4766, 0.5169] on M), and under-segments (area-weighted US 0.8051 [0.7745, 0.8368], count ratio 0.5866 [0.5392, 0.6401]).

> **Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle):** with six NDVI
> dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than
> within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin
> (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%,
> 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is
> expected. The gate bins are not this table's XS/S/M/L bins.

269 of 296 French test chips were scored: 14 excluded by the image-only chip rule, 12 with no reference parcels, 1 failed a mask guard. 26 scored test chips lie within 2,560 m of a validation chip, and none overlaps one. France only, 2019, one season.

Validation numbers are selection numbers, not results.

- **Decisions and scope.** ADR 0013 (Proposed, 2026-12-01) sets the label-free rows, the chip rule, the one logged grid extension and the added arms. Build authority: `docs/design/build-spec-full.md`.
- **Open items:** `docs/open-questions.md`. Log: `docs/worklog.md`.

## Setup

The project uses its own virtual environment, separate from the Anaconda base, which is no longer used.
Python 3.10 (the venv was built with `/usr/bin/python3`, Python 3.10.12) and wheels only:

```
cd <repository-root>
/usr/bin/python3 -m venv .venv
.venv/bin/python -m pip install "pip==26.3"         # the lock records pip 26.3
.venv/bin/pip install --only-binary=:all: -r requirements.txt
```

- `requirements.txt` holds the pins the code was written and tested against. Add a dependency only as a pinned
  line there, and only when the build spec calls for it. No torch, no GPU packages, nothing that needs a compiler.
- `requirements.lock` is the full installed set. `verify_frozen` compares the interpreter with it, byte for byte
  and name by name.
- Key pins: numpy 1.24.3, scipy 1.11.1, scikit-image 0.20.0, scikit-learn 1.3.0, xarray 2024.6.0,
  h5netcdf 1.3.0, h5py 3.9.0, shapely 2.1.0, pyproj 3.6.1, rasterio 1.3.10, Django 5.2.8, pytest 8.3.3.

Conventions for every command:

- The project path contains a space. Quote it: `cd <repository-root>`.
- Anything that reads downloaded data runs as `.venv/bin/python -I -B <script>`. `-I` ignores the script's
  directory and `PYTHONPATH`. The scripts add `src/` to the path themselves.
- Workers run with BLAS threads at 1 (`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`).
- Check `free -g` before any heavy job. The sweep refuses to start under 4 GB available. Run one heavy job at a time.
  Stop processes by PID, never with `pkill`.

## Run the tests

Synthetic data only. The tests never touch a real chip.

```
cd <repository-root>
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 .venv/bin/python -I -B -m pytest tests -p no:cacheprovider
.venv/bin/python -I -B -m pytest -p no:cacheprovider webapp/tests -q
.venv/bin/python -I -B webapp/manage.py test fieldmap
```

- Main suite: 383 passed, 0 failed (2026-12-04 audit run), 192.7 s.
- Webapp pytest: 30 passed. Django: 21 OK.

## The arms

Every arm returns a full partition of the chip. Scoring is raster-based, with masked and unmasked numbers
side by side (ADRs 0005, 0010, 0011). No arm is declared a winner. The search spaces are in
`configs/grids-full.json`, which is written by `make_grids_full.py` at the gate, before any sweep. "Tier" is the
build spec's grouping.

| Arm | What it is | Library | Dates | Searched configurations | Tier and role |
|---|---|---|---|---|---|
| **A6** | Track A: SLIC, 4-neighbour RAG, Ward-increment merge, tau replay, on six NDVI dates | scikit-image 0.20.0, numpy | 6 | N, m0, tau: 333 (3 free axes) | 1: the designated method |
| **A1** | Track A, identical code, one NDVI month | scikit-image | 1 | month, N, m0, tau: 1,998 (4 free) | 1: controlled test, A6 vs A1 differs only in dates |
| **Amean** | Track A on the six-date mean NDVI (D = 1) | scikit-image | 6, averaged | N, m0, tau: 333 (3 free) | 1: restored 2026-12-01 and declared (ADR 0013) |
| **C6** | CEWS-inspired re-implementation of Canny edge voting and h-minima watershed. Step 4 omitted. Never called "CEWS". Markers come from scikit-image h_minima (minima of depth >= h, plus every global-minimum plateau), see results/review-full/final-audit/gaps/GAPS.md G1. | scikit-image, scipy | 6 | sigma_c, q_hi, sigma_g, k: 378 (4 free) | 1: published-style baseline |
| **C6-LF** | C6 at fixed constants (1.0, 0.90, 2.0, k = 1) | scikit-image | 6 | 1 cell, no free axes | 1: label-free |
| **A6-LF** | A6's base grid, chosen by Espindola F on the images, with no mask | numpy, scikit-image | 6 | 333 base only | 1: label-free |
| **C6-LF-Esp** | C6's base grid, chosen by Espindola F, with a VI edge fallback on k | numpy, scikit-image | 6 | 378 base only | 1: label-free |
| **FG** | Regular square grid at A6's per-chip segment count | numpy | none | derived | 1: floor |
| **FS** | A6's SLIC (N, m0), unmerged | scikit-image | 6 | derived | 1: floor |
| **A6@base, C6@base, KM@base, GMM@base** | The labelled argmax over the same search space as the label-free row. Like-for-like "what the labels bought" | as the arm | as the arm | none (derived) | descriptive contrast rows; they read validation masks |
| **KM** | Per-pixel KMeans (n_init 10) on six-date trajectories, 4-connected components, then a minimum-mapping-unit merge a | scikit-learn 1.3.0, scikit-image | 6 | k x a: 66 (2 free) | 2 |
| **GMM** | GaussianMixture, full covariance, initialised from KM's best-of-10 assignment, same components and MMU | scikit-learn 1.3.0 | 6 | 66 (2 free) | 2 |
| **KM-LF** | KM with k chosen by mean silhouette on feature-space cluster labels (5,000 fixed pixels), a = 1 | scikit-learn | 6 | 11 base only | 2: label-free |
| **GMM-LF** | GMM with k chosen by summed BIC, a = 1 | scikit-learn | 6 | 11 base only | 2: label-free |
| **SKW** | Connectivity-constrained Ward (AgglomerativeClustering) on frozen A6's superpixel means, count-matched | scikit-learn | 6 | derived | 2: cross-check |
| **B** | Track B: temporal neighbour-dissimilarity surface and h-minima watershed, no SLIC | numpy, scipy, scikit-image | 6 | sigma_g x k: 63 (2 free) | 3 |
| **E1** | C6 machinery on one month (LD's C1, renamed) | scikit-image | 1 | 6 x 378 = 2,268 (5 free) | 3 |
| PIXEL, ONE | Degenerate references, used only in T3 | numpy | none | not arms | reference only |
| SI stress row | French-frozen arms on at most 20 Slovenian train chips | none | evaluation only | none | 4 |

**Where scikit-learn is used.** The KMeans, GaussianMixture and connectivity-constrained Ward arms (KM, GMM,
SKW). `silhouette_score` on feature-space cluster labels picks k for KM-LF. `GaussianMixture.bic` summed over
chips picks k for GMM-LF. `adjusted_rand_score` gives SKW's agreement. A PCA (six components, full SVD) on 269 x 750
fixed pixels feeds the analysis figure `val-pca.png` only; it feeds no arm. `StandardScaler` is deliberately not used:
NDVI shares one unit, and z-scoring would up-weight the flat March date. The clustering calls are wrapped in
`threadpool_limits(1)`.

**Where xarray is used.** `xlayer.chip_dataset` builds a labelled Dataset (time, y, x; EPSG:3035 coordinates) for
figures, the PCA sample, the export's transform and the month labels. Each arm's counts are one int64 DataArray
(chip, parameter axes, count), saved as `results/val-full/sweep/<arm>.nc` with h5netcdf. Pooled F1, medians, the span
check and edge detection are reductions on those arrays, with `skipna=False`, so a missing cell cannot shrink a count.
`assemble_effective` fills the extended grid by integer position, not by float-label alignment. `label_trajectories`
uses `groupby` on the label raster. xarray is **not** used in `io.load_chip` (the one guarded reader), in the sweep
workers' loops, in `metrics.py`, in the bootstrap, in the scikit-learn arms (which take arrays), or in the Django
request path.

## Full validation run

Every step below has run on the validation split, and the record of each run is in `docs/worklog.md`. The
commands read the freeze from the variable `FROZEN`, so one line names the current freeze. It is the
highest-numbered `configs/frozen_v<n>.json` whose sha256 a worklog `FROZEN-V<n>` line records (`frozen_v3.json` after the
F1 refreeze of the pre-read round; set it by hand and check the worklog). Every step reads validation data only. Numbers it prints are selection numbers.

```
cd <repository-root>
PY=".venv/bin/python"
FROZEN="configs/frozen_v3.json"                    # the current freeze (see above); never frozen.json once a later file exists
# FSHA is typed by hand from the worklog FROZEN-V3 line, NOT computed with sha256sum of the file: the script compares the file's
# hash with this value, so a hash taken from the same file could never fail and the check would prove nothing.
FSHA=5582f6e8ad5e45f3e000c6d3df8f62ce87b4c1644e9c93ff7291ba46f5cd0dd4
free -g                                            # need at least 4 GB available before each heavy step

$PY -I -B scripts/env_check.py                     # R20: reads all 281 masks; writes results/val-full/env_check.json; must pass
# STOP (G0): env_check must pass. Write the G0 worklog line (suite count, D16, L1, W13, env_check pass) before the next step.
$PY -I -B scripts/chipsets.py --out configs/chipsets.json      # images only; halts unless the exclusions are exactly the 12
sha256sum configs/chipsets.json
$PY -I -B scripts/make_grids_full.py --out configs/grids-full.json
G=$(sha256sum configs/grids-full.json | cut -d' ' -f1)
# STOP (G2): write the two sha256 values (chipsets.json, grids-full.json) into the worklog. The project lead writes the
# DRAFT-AUTHOR-EXPOSURE line, the finding-8 line and the no-change statement (C6), and records the lead fixture review (C5).
# Do not run the probe until those are in place and C1 to C9 hold.

$PY -I -B scripts/sweep_val.py --probe --grids-sha256 "$G"    # cost probe, opens no mask; writes results/val-full/cost.json
# STOP (G3): record cost.json arms_run in the worklog. Check free -g (at least 4 GB). Then Fatimah's explicit go for the
# 142 to 170 min sweep (C7). Do not run the sweep line before that go.
$PY -I -B scripts/sweep_val.py --grids-sha256 "$G" --workers 6          # first full sweep (R21), about 142 to 170 min
$PY -I -B scripts/select_lf.py --grids-sha256 "$G" --workers 6          # label-free selection (R22); images only
$PY -I -B scripts/select_params.py --grids-sha256 "$G" --pass1          # pass-1 selection
$PY -I -B scripts/extend_grids.py --grids-sha256 "$G"                   # the one logged extension (R23); prints its EXTENSION line
# STOP (G5): copy the printed "EXTENSION grids-full-ext.json sha256=<hex>" line into docs/worklog.md as exactly one line.
# check_single_extension and verify_frozen refuse without it. Then free -g (at least 4 GB), and Fatimah's go with the
# projected minutes from extension.json. Do not run the extension sweep before that.
H=$(sha256sum configs/grids-full-ext.json | cut -d' ' -f1)
$PY -I -B scripts/sweep_val.py --grids-sha256 "$G" --extension --grids-ext-sha256 "$H" --workers 6
```

Then, in order (the gate's command list; check flags with `--help` before use):

```
# R24: stress screen, before the freeze. The download pulls all 10 images of the batch (about 79 MB), not only the qualifying ones.
$PY -I src/fieldseg/download.py --root . --country SI --split train --limit 10 --kind masks
$PY -I -B scripts/stress_screen.py --phase screen --batch 1
$PY -I src/fieldseg/download.py --root . --country SI --split train --limit 10 --kind images
$PY -I -B scripts/stress_screen.py --phase finalize            # writes results/stress/stress_set.json

# STOP (G6, C9): the stress set must exist before the freeze. Without --stress-set, select_params records Tier 4 as "not built",
# which the spec's T-c rule makes irreversible.
# freeze (after the extension; the stress set must be passed)
$PY -I -B scripts/select_params.py --grids-sha256 "$G" --grids-ext-sha256 "$H" --stress-set results/stress/stress_set.json

# R25: validation tables and figures
$PY -I -B scripts/evaluate_val.py --frozen "$FROZEN" --workers 6
$PY -I -B scripts/make_figures.py --frozen "$FROZEN"
$PY -I -B scripts/evaluate_stress.py --frozen "$FROZEN" && $PY -I -B scripts/make_figures.py --frozen "$FROZEN" --stress   # R27

# R26: rehearsal of the test read on validation (no test split is read)
$PY -I -B scripts/predict_test.py --frozen "$FROZEN" --expect-frozen-sha256 "$FSHA" --rehearse-val --workers 6
HP=$(sha256sum results/rehearsal/predictions/MANIFEST.sha256 | cut -d' ' -f1)
$PY -I -B scripts/evaluate_test.py --frozen "$FROZEN" --rehearse-val --predictions-sha256 "$HP"
$PY -I -B scripts/check_rehearsal.py --frozen "$FROZEN"          # check.json must say exact: true

# R28: demo export from the frozen predictions (validation). Section 14.2 gives the French stress chip detailed layers: its id is the
# figure rule's (smallest median area of non-frame parcels, make_figures.stress_chip over the scored chips), read from the R25 per_parcel.npz, not typed by hand.
STRESS=$($PY -I -B -c "import json,sys,numpy as np; sys.path[:0]=['src','scripts']; import make_figures as m; cs=json.load(open('configs/chipsets.json')); print(m.stress_chip(dict(np.load('results/val-full/per_parcel.npz')), cs['scored']['ids'])[1])")
echo "$STRESS"   # one French val chip id, FR_<digits>
$PY -I -B webapp/fieldexport/build.py --frozen "$FROZEN" --predictions results/val-full/predictions --tuples results/val-full/tuples --images-dir data/raw/ai4boundaries/images/FR --masks-dir data/raw/ai4boundaries/masks/FR --stress-chip "$STRESS" --out data/processed/demo/val
$PY -I -B webapp/manage.py migrate
$PY -I -B webapp/manage.py load_demo data/processed/demo/val/demo_manifest.json
```

The test read itself (R29) and its demo export (R30) are not in the list above. They need Fatimah's explicit go, and are logged
in `docs/worklog.md`. Do not copy a `frozen.json` from a scratch folder into `configs/`.

### G8 runbook: the test read (not run; every step waits for the preconditions and for Fatimah's go)

Spec Sections 12.1 to 12.3. Use `FROZEN` and `FSHA` as defined above. `protocol.test_preconditions` resolves the current
freeze itself (the highest-numbered `configs/frozen*.json`, whose sha256 a worklog `FROZEN`/`FROZEN-V<n>` line must record)
and returns an unmet P3 if it cannot. It never falls back to an older freeze. P1 (`GO test-read`), P2, P4 and P5 are
worklog lines and `check.json`, written by the project lead from the reviewer's and Fatimah's words. The two checks marked
STEP A and STEP B are `protocol.check_test_files_main`; they use `os.path.exists` and `chips.json` only and open no test file.

`download.py --kind images` for the test split also checks P1 to P5 (`test_preconditions`), so the `GO test-read` line, the
`SCRATCH-INVENTORY` line and the `TEST-SCRIPTS` line (with P2, P4 and P5) must all exist in `docs/worklog.md` **before step 1**.
It refuses until they do. Replace the `--reason` text below with the real reason: it must be at least 20 characters and the
access log records it.

```
CHK='import sys; sys.path.insert(0, "src"); from fieldseg import protocol; sys.exit(protocol.check_test_files_main(sys.argv[1:]))'
free -g                                            # at least 4 GB; about 28 GB of disk is free, the test read writes more
$PY -I src/fieldseg/download.py --root . --country FR --split test --kind images --allow-test --reason "G8 test read step 1: FR test images for frozen_v3 predictions"   # 12.2 step 1
$PY -I -B scripts/predict_test.py --frozen "$FROZEN" --expect-frozen-sha256 "$FSHA" --workers 6                                 # 12.2 step 2: prints h_pred
# STEP A: read the exclusions after predict_test. A missing image appears as "load guard: ChipIntegrityError: ... [Errno 2] ..."
# (not FileNotFoundError), and as an exclusion, and a chip-rule exclusion as "chip rule: ...". Exit 1 means at least one load-guard exclusion: stop and tell Fatimah.
$PY -I -B -c "$CHK" --chips-json results/test/predictions/chips.json --exclusions-only
# R2: h_pred is the sha256 of the predictions MANIFEST. Recompute it and check it equals the h_pred predict_test printed.
HPRED=$(sha256sum results/test/predictions/MANIFEST.sha256 | cut -d' ' -f1); echo "$HPRED"   # must equal the printed h_pred: stop if not
# worklog line, by hand, BEFORE the mask download (a refusal after it spends the read). Exact format, nothing glued to the hex
# (no trailing dot, comma or quote; evaluate_test needs the first token after the prefix to equal h_pred):
#   PREDICTIONS test h_pred=<HPRED hex>
$PY -I src/fieldseg/download.py --root . --country FR --split test --kind masks --allow-test --reason "G8 test read step 3: FR test masks for the single evaluation read"    # 12.3 step 1: this IS the read
# STEP B (S6): before evaluate_test, every predicted id has its image and its mask on disk, by name. Any loader error other than
# the three guard exceptions crashes after the "started" line. Exit 0 = nothing missing; exit 1 lists what is missing: stop.
$PY -I -B -c "$CHK" --root . --chips-json results/test/predictions/chips.json
$PY -I -B scripts/evaluate_test.py --frozen "$FROZEN" --predictions-sha256 "$HPRED"                                              # 12.3 step 2
```

`HPRED` is set above from the predictions MANIFEST and must equal the `h_pred` that `predict_test.py` printed. After the read, by hand and with no mask reopened: apply the LD 2.3
reading, the 2.3.b sentence, the LD 2.5 NULL/REVERSED sentences and "the verdict depends on the evaluation mask" from
`results/test/read_1/tables.json`, in the pre-registered wording; then draw the F6 test panels from the hashed
`read_1/ref_rasters/` (the 269 reference rasters are now sealed outside the project at `<path-to-sealed-folder>/FR-test-read1-ref_rasters/`) and the test predictions.

### Dry run (scratch; not a result; never cited)

A dry run runs the same steps on a 10-chip subset, into a scratch folder, so that `configs/` and the real worklog are not
touched. Its subset rule: FR_16124, the lowest-id empty-mask LF chip, and the first 8 other LF chips by sorted id. A dry run
reads validation masks, so it needs its own label-touch row (R31 and R34 did). Its outputs are scratch and are not cited.
Use a scratch root for every script:

```
PY=".venv/bin/python"; DR="results/dryrun"
$PY -I -B scripts/chipsets.py --out "$DR/cfg/chipsets.json" --dryrun10
$PY -I -B scripts/make_grids_full.py --out "$DR/cfg/grids-full.json"
G=$(sha256sum "$DR/cfg/grids-full.json" | cut -d' ' -f1)
# every script that calls protocol.add_path_args (all except chipsets.py and make_grids_full.py) also takes
# --cfg-root, --out-root and --worklog (src/fieldseg/protocol.py); point them at $DR
$PY -I -B scripts/sweep_val.py --probe --grids-sha256 "$G" --cfg-root "$DR/cfg" --out-root "$DR/val-full" --worklog "$DR/worklog.md"
```

The rest of the dry-run order is the synthetic end-to-end test order (`tests/driver_helpers.py`): sweep, `select_lf`,
`select_params --pass1`, `extend_grids`, the extension sweep, `select_params` (final), `evaluate_val`,
`predict_test --rehearse-val`, `evaluate_test --rehearse-val`, `check_rehearsal`.

## Repository layout

```
README.md                  this file
requirements.txt           pinned dependencies (venv)
requirements.lock          the full installed set, checked by verify_frozen
data/
  raw/                     downloaded data, untouched (never edit; never write code here)
  interim/                 intermediate arrays
  processed/               demo export (data/processed/demo/)
configs/
  grids.json               the Phase 0 validation grids (sha256 pinned)
  grids-full.json          the full-scope grids (written by make_grids_full.py at the gate)
  label_touch.json         the label-touch register, R01 to R34 (append-only)
  frozen.json              the parameter freeze (sha256 120d7067...)
  frozen_v2.json           the 10.5a evaluation-code freeze, same parameters (sha256 db33b62a...)
  frozen_v3.json           the pre-read 10.5a freeze (protocol fix F1), same parameters; written by the refreeze step
docs/
  decisions/               ADRs, one per design, method or evaluation decision (0013 is new)
  design/                  build-spec-full.md (build authority), build-spec-week.md (superseded), the long design, the Phase 0 spec
  open-questions.md        facts to verify and rulings waiting on Fatimah
  worklog.md               dated session log, including every read of the test split
results/
  phase0/                  Phase 0 JSON, CSV and download reports
  val-full/                the full-scope validation sweep, extension and selection (validation only)
  val/                     the superseded week-scale sweep (moved to sweep_superseded_week)
  dryrun/                  dry-run scratch output; not cited
  stress/                  stress set (10 Slovenian train chips, written before the freeze)
  figures/                 figures for write-ups
scripts/                   gate and driver entry points (see the commands above)
src/fieldseg/              the pipeline package (see src/fieldseg/README.md)
tests/                     synthetic-data tests
webapp/                    Django + Leaflet demo (see webapp/README.md)
notebooks/                 exploration only
```

## Where decisions and research live

- **Decisions:** `docs/decisions/`. ADRs 0001 and 0007 are accepted. ADRs 0008 and 0009 are accepted as read from
  Fatimah's 2026-12-01 approval (open to overrule). ADR 0013 and the rest are Proposed, with 0003, 0010, 0011 and 0012
  superseded in part by ADR 0013. The index is `docs/decisions/README.md`.
- **Research:** internal research notes and their synthesis, not included in this repository.
- **Design:** `docs/design/`. `build-spec-full.md` is the build authority.
- **Open questions:** `docs/open-questions.md`.
- **Log:** `docs/worklog.md`.

## Data, licence and attribution

- **Data.** The imagery and masks are from **AI4Boundaries**, produced by the European Commission's Joint Research
  Centre (JRC). The official URL list is on the JRC open-data FTP server. The research sweep records the dataset as
  CC BY 4.0. The full-scope CALLS list records the AI4Boundaries licence as unverified, so the demo stays local until
  this is checked (`docs/open-questions.md`, Facts to verify). Credit the JRC and the dataset when you use it.
- **Sentinel-2.** The imagery is from the Copernicus programme. The Copernicus acknowledgement wording for public
  figures is still open (`docs/open-questions.md`).
- **Leaflet 1.9.4** is vendored under `webapp/fieldmap/static/` with its licence file. `VENDORED.txt` records the
  sha256 of the downloaded bytes.
- **Code licence.** Not chosen. The project documents do not state one.
- Downloaded data is untrusted input. It is kept in `data/raw/`, is never committed, and is only read by scripts run with `-I`.

## Exploratory analysis, test read 1 (not on the first screen)

Exploratory, not evidence for H1: in each neighbour-contrast tertile A6's recall exceeds A1's, and each 95% CI excludes 0 after Holm (no bootstrap replicate crossed 0, B = 10,000). It cannot change or qualify the H1 verdict.
