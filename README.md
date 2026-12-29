# Seasonal Field Boundaries from Sentinel-2

**Can you find the edges of farm fields from satellite images without training a model on labelled examples?**
This project tests that idea. It takes six monthly Sentinel-2 images (March to August 2019), turns each pixel into
a short "greenness over the season" curve, and groups neighbouring pixels that behave alike. No neural network is
trained and no GPU is needed. A few settings are chosen on labelled validation chips, and then frozen before the
test chips are scored.

![Poster preview](docs/poster-v3/poster-preview.png)

## Summary

On French test chips, using six monthly greenness (NDVI) images found field boundaries clearly better than using
the single best month (July). On Austrian chips, with the settings left exactly as tuned on France, the gain
was smaller but still clear (+0.1035 vs +0.1432). The method is not a finished field mapper: it often merges neighbouring fields into one and rarely
recovers very small fields. The results below are the honest numbers, including where it loses to a simple
baseline.

## Demo video

[![Demo video: the web map in side-by-side view](docs/demo-video/demo-thumbnail.jpg)](https://drive.google.com/file/d/1F09icmjlxlsNsQgNLhbsEbrZ75z2cEbA/view?usp=sharing)

A four-minute walkthrough of the web map: France, Austria, Punjab and the large areas, the dashboard and the full details page. [https://drive.google.com/file/d/1F09icmjlxlsNsQgNLhbsEbrZ75z2cEbA/view?usp=sharing](https://drive.google.com/file/d/1F09icmjlxlsNsQgNLhbsEbrZ75z2cEbA/view?usp=sharing)

## Why it matters

Field boundaries are the basis of crop monitoring, yield estimates, insurance and subsidy checks. Hand-drawn
boundaries and the labelled data needed to train a model exist for only a few regions. A method that needs no
labels could be tried anywhere satellite images exist.

The core observation is simple. In a single photograph, two neighbouring fields can look the same, so their
border is invisible. Over a growing season they usually do not: one is sown earlier, one is harvested sooner.
Their greenness curves differ, and the difference marks the border.

![Why one image is not enough: France overview in the demo](docs/tutorial/img/02-france-overview.png)

## Method in five steps

1. **Six monthly images.** For every pixel, compute NDVI (a greenness index) for March to August 2019.
2. **One feature per pixel.** The six NDVI values form the pixel's seasonal curve (divided by the square root of six so that distances stay comparable).
3. **Superpixels.** SLIC groups nearby, similar pixels into many small regions called superpixels.
4. **Neighbour-only Ward merging.** Touching superpixels are merged cheapest first, using Ward's criterion (the smallest increase in within-group spread). Only regions that share a border may merge.
5. **Stop at a threshold.** Merging stops at a single threshold (tau) fixed on French validation chips. The remaining regions are the delineated fields, exported as polygons and shown on a web map.

The settings chosen on labelled validation chips are only three numbers: the superpixel count N, the compactness m0 and tau.

## Headline test results

All numbers are on **test** chips, each test split read once after the settings were frozen. The score is object F1:
a predicted field counts as correct if it overlaps a real field with IoU above 0.5. "Masked" ignores
predictions that fall on land the reference does not cover (this is flattering). "Unmasked" counts them as errors.
Square brackets are 95% confidence intervals unless stated. Full tables are in
[`results/test/read_1/tables.md`](results/test/read_1/tables.md) (France) and
[`results/at/test/read_2/tables.md`](results/at/test/read_2/tables.md) (Austria).

| Question | Result |
|---|---|
| How good is the method on French test chips? (A6, object F1, masked, 269 chips) | 0.2840 [0.2676, 0.3002] |
| Do six months beat the single month July? (France, F1 difference A6 minus A1, n = 269; hypothesis H1) | Masked +0.1432 [0.1320, 0.1540]; unmasked +0.1030 [0.0941, 0.1114]. Both SUPPORTED |
| Does that carry over to Austria with the French settings unchanged? (masked, n = 280) | +0.1035 [0.0905, 0.1163], 97.5% interval |

![A French tile, one month against six](docs/tutorial/img/07-one-month-vs-six.png)

### Honest limits

- **A simple edge-based baseline scored higher on the masked score.** C6, our edge-voting and watershed
  re-implementation inspired by a published method (CEWS-inspired), scored 0.3050 masked against 0.2840 for A6.
  On the unmasked score A6 is ahead (0.1988 against 0.1802). C6 is flagged in the tables as under-searched.
- **A boundary-first variant did best unmasked.** Method B (boundary strength first, no superpixels) scored 0.2059 unmasked against 0.1988 for A6.
- **Small fields are rarely recovered.** Parcels smaller than about 0.5 ha (under 50 pixels) are almost never
  matched (recall 0.0197). The method also under-segments: it tends to merge neighbours into one region.
- **Punjab and the large-area blocks are unscored.** There are no reference fields for them, so they are shown
  as demonstrations only, with no accuracy claim.
- **Scope.** One season (2019), France and Austria only. Validation-split numbers were used to choose settings and
  are not reported as results.

## Try it

The Django and Leaflet web map shows the delineated fields on France (validation tiles), Punjab (unscored) and three
large areas (Sahiwal, Beauce, Marchfeld), with an overview page, a reading guide, a dashboard and full details. The
Austria test-tile run is not shipped in the dataset ZIP (its reference outlines come from the test split), so the
Austria card is hidden in the app as shipped; the Austria results are in the tables and the Full details page. See [`docs/SETUP.md`](docs/SETUP.md) to run it.
A step-by-step tour with screenshots is in [`docs/tutorial/demo-tutorial.md`](docs/tutorial/demo-tutorial.md).

![Side-by-side view in the web map](docs/tutorial/img/04-france-side-by-side.png)

## The dataset

| | |
|---|---|
| File | `sentinel2-seasonal-field-boundaries-dataset.zip` |
| Download size | 5.24 GB (5,244,167,029 bytes); 5.43 GB after unpacking |
| Free disk space needed | about 11 GB while the script runs (ZIP and unpacked files) |
| Link | <https://drive.google.com/open?id=1s4hbbZT5V7Su5gSs0iL2nH10tx2_NDbU> |
| sha256 | `3c5e98107a432c3e59f1bebcbf6749ce979ddf08444f1c1e4d82e80d7cfb5f52` |

What it holds:

- Sentinel-2 image chips (six monthly images each) and reference masks of the validation split: 281 French chips
  with masks, and 305 Austrian image chips with 272 masks.
- Ten Slovenian training-split chips with masks, used only for one qualitative figure.
- The prepared display files of the web map.
- Image composites of the three large areas and the six Punjab tiles.
- Small reference files (district and country outlines, the published split list) and `data/SHA256SUMS.txt`.

No test-split images, reference masks or reference data are included. Each test split was read once, after the
settings were frozen, and is closed. Two small files give only the geographic extents of test chips, to show that
the large areas do not overlap them.

## Quick start

```
python3 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.lock
```

Then download the dataset (see [The dataset](#the-dataset)). On Linux:

```
sh download_data.sh
```

On Windows:

```
download_data.bat
```

Then follow [`docs/SETUP.md`](docs/SETUP.md): it covers getting the data, running the web app, the tests and
rebuilding the poster. On Windows use `.venv\Scripts\python` in place of `.venv/bin/python`.

## Repository layout

| Folder | What it holds |
|---|---|
| `src/fieldseg/` | The pipeline package: data layer, methods, scoring, selection and freeze |
| `scripts/` | Entry points for the French validation run, test read and figures |
| `atpk/` | Austria transfer and local-tuning code, and the unscored Punjab tiles |
| `mosaic/` | Large-area (10 km block) builds for the web map |
| `vizdata/` | Precomputed figure data for the web map and dashboard |
| `webapp/` | Django project and Leaflet front end (`fieldexport/` writes the files it serves) |
| `worked_maths/` | A worked example of the maths with real values, and its checks |
| `post_read/` | Qualitative panels drawn after the test read |
| `scripts_zip/` | Builds the submission ZIP from an allowlist |
| `configs/` | Frozen parameters, chip lists, search grids, and the label-touch register |
| `results/` | Tables, figures and hashed read-outs of each test read |
| `tests/` | Test suite for the pipeline (synthetic data only) |
| `docs/` | Poster, tutorial, decisions, design notes, research, [`PROJECT-NOTES.md`](docs/PROJECT-NOTES.md) (detailed internal notes) |
| `data/` | Data folders (only the small reference files under `data/` are tracked in git; the rest comes from the dataset ZIP through `download_data.py`, see [`docs/SETUP.md`](docs/SETUP.md)) |
| `notebooks/` | Exploration only |

## Where to start reading

1. The demo video: [watch on Google Drive](https://drive.google.com/file/d/1F09icmjlxlsNsQgNLhbsEbrZ75z2cEbA/view?usp=sharing)
2. The poster: [`docs/poster-v3/poster.pdf`](docs/poster-v3/poster.pdf)
3. The demo tutorial: [`docs/tutorial/demo-tutorial.md`](docs/tutorial/demo-tutorial.md)
4. The decisions and why: [`docs/decisions/`](docs/decisions/)
5. The worked maths: [`docs/worked-maths/worked-maths.md`](docs/worked-maths/worked-maths.md)

## Data and credit

Imagery and reference parcels are from **AI4Boundaries** (European Commission Joint Research Centre), licensed
CC BY 4.0. Contains modified Copernicus Sentinel data 2019. The Punjab tiles are built from Sentinel-2 by an
approximation of the AI4Boundaries recipe and have no reference.

## Author

Fatimah Zaheer, Applied Machine Learning, NUST (submitted to Dr. Hammad Gilani).
