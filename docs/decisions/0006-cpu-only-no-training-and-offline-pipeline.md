# 0006. CPU-only with no trained model, and Django serves precomputed GeoJSON to Leaflet

**Status:** Proposed
**Phase:** all
**Deciders:** pending Fatimah

## Context

ADR 0001 records the stack Fatimah named. It leaves open how that stack is actually used,
and three things need settling before any code exists.

- **Does anything get trained?** The project's claim is that no labels go in. The research
  note goes further and argues "runs on a laptop, no training" is itself part of the pitch —
  a method needing no GPU and no training set is the point, not a limitation.
- **Which libraries?** The classical-CV route (`scikit-image` SLIC / watershed / RAG
  merging) and the clustering route (`scikit-learn` PCA / k-means / agglomerative) are not
  the same stack, and the planned method touches both.
- **Where does Django sit?** Either it runs the pipeline inside the HTTP request, or the
  pipeline runs offline and Django only serves its output.

## Decision

1. **No model is trained, and no GPU is used.** Anywhere. The ground-truth masks and parcel
   vectors are read by the evaluation code only (see ADR 0003).
2. **Libraries:** `rasterio`/`xarray` for raster IO, `numpy`/`scipy`, `scikit-image` (SLIC,
   watershed, RAG merging), `scikit-learn` (PCA, k-means, agglomerative clustering),
   `geopandas`/`shapely` for vectorizing and IoU matching, `matplotlib` for figures.
3. **The pipeline runs offline.** It writes GeoJSON into `data/processed/`. Django serves
   that, and does no image processing in the request path.
4. **Leaflet** for the map, matching the Web GIS course labs.
5. Pipeline code stays in `src/fieldseg/`, strictly separate from `data/`.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Train a deep segmentation model (U-Net / UTAE, PASTIS-style) | Rejected | Needs labels and a GPU, and contradicts the label-free thesis. Belongs in related work, not the method. |
| Static files only — Leaflet reading GeoJSON off disk, no backend | Rejected | Simpler and would work, but Fatimah specified Django (ADR 0001), and a backend leaves room for a real endpoint. |
| Django runs the segmentation on request | Rejected | A full-tile temporal segmentation takes far longer than an HTTP request should, and it would make the demo fragile in front of an audience. |
| **Offline CPU-only pipeline, Django serving precomputed GeoJSON to Leaflet** | **Proposed** | Honours the stated stack, keeps the demo fast and reliable, and the no-training constraint becomes a selling point. |

## Consequences

**Positive:** runs on an ordinary laptop with no GPU; the demo cannot fail from a slow
computation; reuses the Web GIS labs directly.

**Negative / accepted risk:** if Django only ever returns one static file, it will read as
scaffolding. Mitigation: give it at least one genuine endpoint — tile selection, or a
per-parcel metric lookup. Open in `../open-questions.md`.

## Validation

The Phase 5 demo loads predicted polygons for an *unlabelled* scene over a basemap in a
browser, served by Django, on a machine with no GPU, with the segmentation already done.

## Amendment (2026-12-01)

**Status of this amendment:** Proposed. The original body above is unchanged.

### Context

Clause 2 of the original ADR names rasterio/xarray for raster IO and geopandas/shapely for vectorising and IoU matching. None of rasterio, geopandas, shapely, netCDF4 or django is installed, and nothing may be installed without Fatimah's OK. The Phase 0 data layer reads chips with h5py and masks with tifffile, and works. The week-scale build (ADR 0008) does not include the web demo.

Research also proposed SAM and supervised products (WorldCover, CORINE) as inputs or reference rows. These would undercut the training-free claim.

### Decision

1. **Clause 1 stands.** No model is trained and no GPU is used. In addition, no pretrained segmentation model (SAM or any other) and no supervised land-cover product (WorldCover, CORINE or any other) is a method input or a reported row. "Why not SAM?" is answered in prose only.

2. **Clause 2 is replaced for the scored path.** The scored path uses only installed packages at their installed versions: h5py 3.9.0, tifffile 2023.4.12, imagecodecs 2023.1.23 (LZW masks), numpy 1.24.3, scipy 1.11.1, scikit-image 0.20.0, networkx 3.6.1 (needed by skimage.graph.RAG), threadpoolctl 2.2.0 and matplotlib.
   - rasterio, xarray, geopandas and shapely are not used on the scored path.
   - Every scored number is computed in raster space from label images (ADR 0005).
   - scikit-learn and PCA are not used in the week-scale build.

3. **Clauses 3 and 4 are deferred.** Offline GeoJSON served by Django to Leaflet is deferred. The demo is outside the week-scale build. When it is built, polygonisation and an EPSG:3035 to WGS84 transform exist only in the demo export path, need Fatimah's install OK, and never reach a scored number.

4. **Clause 5 stands.** Pipeline code lives in `src/fieldseg/`, which never hard-codes a path under `data/`.

5. **Concurrency on the laptop.** At most 6 worker processes (fork). BLAS is limited to 1 thread inside workers (OMP_NUM_THREADS = OPENBLAS_NUM_THREADS = MKL_NUM_THREADS = 1, and threadpoolctl). `free -g` is checked before a heavy run, and no heavy run starts with under 4 GB available.

### Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Install rasterio/geopandas/shapely for vector IoU | Rejected | Needs Fatimah's OK, and raster evaluation is exact on the equal-area grid. |
| SAM or a supervised land-cover mask as an input or reference row | Rejected | Contradicts the training-free claim. |
| Build the Django demo inside the week | Rejected | Django is not installed, and it is outside week scope. |
| **Installed packages only, raster space, demo deferred** | **Proposed** | Zero new dependencies on the scored path. |

### Consequences

**Positive:**
- The scored path runs on the existing interpreter with no install.
- The pinned versions make results reproducible.

**Negative / accepted risk:**
- The project shows no web demo until the demo is scheduled and the installs are approved.
- Behaviour that depends on scikit-image 0.20.0 must be re-checked under any upgrade. One example: RAG does not set the node attribute `labels`, and `merge_hierarchical` needs it.

### Validation

- The scored-path modules import only the listed packages. This is checked by review on day 5. Not yet done.
- The 138 existing tests and all new synthetic tests pass on `python3 -I -B`. Last run: 232 passed (2026-12-01).
- No file under `src/fieldseg/` imports rasterio, geopandas, shapely, xarray or django.
