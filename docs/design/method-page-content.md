<!--
method-page-content.md: final text and tables for the in-app page "How it works" (route /method/).
The builder turns this file into HTML without changing wording or numbers.
- The src comments (HTML comments starting with 'src:') are for checking only and are NOT rendered.
- Formulas: KaTeX ($...$ inline, $$...$$ display), served from webapp/fieldmap/static/ (no CDN).
- Tables: render as plain HTML tables; a "[lo, hi]" after a number is its confidence interval.
- Rounding: scores keep the 4 decimals of their source tables; worked-example values keep the
  6 significant figures of docs/worked-maths/worked-maths.md; settings are rounded to 6 significant
  figures where the source stores more.
- Austria validation scores are never quoted on this page, in any form.
-->

# How it works

This page explains the whole project in one place: the problem, the data, how the data are cleaned,
the clustering method and its mathematics, how results are post-processed and scored, how data flow
into this map, the scores, and what could be improved. Every number on this page comes from the
project's own output files.

---

## 1. The problem and why it matters

**What a field boundary is.** A field boundary is the line where one farmer's parcel ends and the
next begins. Maps of field boundaries are the starting point for crop-type maps, yield estimates
and farm statistics, because those are all computed field by field.

**Why one image is not enough.** A satellite image is a grid of pixels. In a single image, two
neighbouring fields often look the same: in July, two green crops can have the same colour, and the
border between them disappears. But the two fields rarely behave the same way over a whole season.
One crop may green up in April and be harvested in June, while its neighbour greens up in May and
stays green until August. This seasonal rhythm of crop growth is called *phenology*. A border that is
invisible on one date can be obvious in the way the two fields change over time.

**What we wanted to achieve.** We wanted to draw field boundaries from a *time series* of satellite
images, using clustering instead of a trained network, and to test one clear question: **with
everything else held fixed, do six monthly images delineate fields better than one?**

**Why without labelled training data.** Most field-boundary methods are deep networks trained on
thousands of hand-drawn or farmer-declared parcels. Such label sets are expensive and do not exist
for most of the world [1, 2]. Smallholder regions such as Punjab, Pakistan, where fields are small and
there is no open parcel register, are exactly where a map would help most and where training labels
are missing. A method that needs no trained model can, in principle, be run anywhere imagery exists.

**What "no labels" means here, exactly.** No model is trained. The method clusters pixels by their
own values and never reads a label while drawing segments. Labels are used in two places only: to
choose three numeric settings on a validation set (Section 9), and to score the result once on a
separate test set (Section 11). We call this *training-free, validation-tuned*.

---

## 2. Objectives and hypotheses

1. **Build** a training-free clustering pipeline: SLIC superpixels (a spatially constrained form of
   k-means), merged by Ward hierarchical clustering between neighbouring superpixels, on six monthly
   NDVI values per pixel.
2. **Test one pre-registered hypothesis, H1.** With the method, the selection rule and the scoring
   all held fixed, six NDVI dates delineate fields better than the single month selected on
   validation (July). The test statistic is
   $\Delta F_1 = F_1(\text{A6}) - F_1(\text{A1})$ on the test split. H1 is *supported* only if the
   lower end of the 95% confidence interval is above 0 in all four ways of computing it (masked and
   unmasked scoring, tile and block bootstrap; Section 10).
3. **Compare** with other clustering methods (per-pixel k-means and Gaussian mixtures,
   scikit-learn's Ward), with a published-method-inspired edge baseline, and with two simple floors.
4. **Measure what the labels bought**, by re-choosing the settings with criteria that read no label.
5. **Show every formula with real values** from one real image tile.
6. **Test transfer** to Austria with the French settings, and **illustrate** the method on unlabelled
   Punjab tiles, unscored.

The H1 rule (four computations, least favourable one decides) was fixed before the test data were
read. The Austrian hypotheses were also fixed before the Austrian test read (Section 11d).

---

## 3. Data gathering

### 3.1 AI4Boundaries: the scored data

**AI4Boundaries** [3] is an open dataset made for field-boundary research. It pairs Sentinel-2
satellite images with farmer-declared parcel outlines from seven European countries (Austria, Spain,
France, Luxembourg, the Netherlands, Sweden, Slovenia)<!-- src: src/fieldseg/manifest.py:28 (COUNTRIES) -->.
Its official split has 5,319 training, 1,140 validation and 1,139 test image tiles<!-- src: src/fieldseg/manifest.py:38 (EXPECTED_SPLIT_COUNTS) -->.
Licence: CC BY 4.0 as recorded by the dataset paper; it contains modified Copernicus Sentinel data (2019)<!-- src: docs/worked-maths/worked-maths.md:7 -->.

- **Sentinel-2** is a pair of European Earth-observation satellites. Their visible and near-infrared
  bands have 10 m pixels.
- **One tile ("chip")** is 256 × 256 pixels at 10 m, so 2.56 km × 2.56 km, in the European equal-area
  projection EPSG:3035<!-- src: docs/worked-maths/worked-maths.md:7 -->.
- **Six monthly images per tile**, dated 1 March, 1 April, 1 May, 1 June, 1 July and 1 August 2019
  (day offsets 0, 31, 61, 92, 122, 153)<!-- src: src/fieldseg/io.py:22-30 (DATES, TIME_OFFSETS) -->.
- **Bands used:** B4 (red) and B8 (near-infrared) for the method. B2 (blue) and B3 (green) are stored
  and used only for the true-colour picture on the map. Values are surface reflectance × 10,000<!-- src: src/fieldseg/io.py:21 (BANDS); docs/worked-maths/worked-maths.md:7 -->.
- **How the dataset authors built each monthly image:** from all 2019 Sentinel-2 scenes, they removed
  cloudy pixels with a cloud mask, removed outliers with a Hampel filter, interpolated gaps, smoothed
  each pixel's series with a Savitzky–Golay filter and took a monthly median<!-- src: docs/worked-maths/worked-maths.md:7 -->.
  This is why the stored values carry fractions.
- **Reference parcels** are the fields farmers declared for EU subsidies (the "GSAA" parcel
  register). They come as a raster with an extent mask (which pixels are declared farmland) and a
  field id per pixel. They are used only for choosing settings and for scoring, never as an input to
  the method.

### 3.2 Which tiles were used

| Set | France | Austria |
|---|---|---|
| Validation tiles in the split | 281<!-- src: src/fieldseg/manifest.py:39 (FR val 281); docs/design/build-spec-full.md:164 --> | 305<!-- src: docs/design/extension-AT-PK-design.md:31 --> |
| Validation tiles after the image-only tile rule (used by the label-free variants) | 269<!-- src: docs/design/build-spec-full.md:185; configs/frozen_v3.json lf_chips.n --> | used only to re-choose settings; counts not shown |
| Validation tiles used to choose settings (non-empty, scorable) | 255<!-- src: docs/design/build-spec-full.md:187-188; configs/frozen_v3.json scored_val_chips.n --> | as above |
| Test tiles in the split, after 3 permanently excluded tiles (France: 299 − 3) | 296<!-- src: docs/design/build-spec-full.md:235 (299 rows minus 3 excluded); src/fieldseg/manifest.py:39 --> | 319<!-- src: docs/design/extension-AT-PK-design.md:33 --> |
| Test tiles excluded, same for every method | 12 with no declared parcels, 1 failed a reference-mask check, 14 by the tile rule<!-- src: results/test/read_1/tables.md:418-420 --> | 7 with no declared parcels, 32 by the tile rule<!-- src: results/at/test/read_2/summary.json n_empty, chip_rule_and_load_exclusions (32 keys) --> |
| Test tiles scored | 269<!-- src: results/test/read_1/tables.md:5 --> | 280<!-- src: results/at/test/read_2/summary.json n_scored --> |
| Scored reference parcels (test) | 28,888 (a further 9,114 touching the tile edge are not scored)<!-- src: results/test/read_1/tables.md:5 --> | not tabulated in the Austrian read |

- **The tile rule** (image-only, applied identically on every split): a tile is excluded if any
  pixel has no valid observation in all six months (Section 4).
- **Four tiles are excluded from everything** (FR_52612, FR_10130, FR_39382 and SI_1696): their
  files were opened during early exploration, before the evaluation protocol was fixed, so they
  cannot be clean test data<!-- src: src/fieldseg/manifest.py:30-34 -->.
- **No tile is used for training**, because nothing is trained. Ten Slovenian tiles from the
  *training* split serve only as a stress test of very small fields (scored, never used to choose any setting), with
  the French settings<!-- src: docs/design/build-spec-full.md:197-202; configs/frozen_v3.json stress_chips.n -->.
- **How much of France this is:** 551 tiles (269 validation, 282 test) cover at most 1.4% of France's
  farmland<!-- src: results/figures/ext/fr-coverage-caption.txt (via docs/poster/poster-content.md:272-278) -->.
  The results describe these tiles.

### 3.3 Punjab tiles and the large-area blocks: our own composites (demo only)

AI4Boundaries has no Pakistani tiles, and no parcel register exists there. For the demo we built
six-month images ourselves, following the AI4Boundaries recipe as closely as we could:

1. **Search.** Sentinel-2 Level-2A scenes (surface reflectance) from 1 January to 31 October 2019
   were found through the public Element 84 Earth Search STAC catalogue (a standard web index of
   satellite scenes)<!-- src: docs/design/extension-AT-PK-design.md:1284-1285, 1344 -->.
2. **Window reads.** Only the needed 2.56 km window of each scene was read from the cloud-optimised
   GeoTIFF files (COG), not the whole scene.
3. **Cloud mask.** A pixel is kept only if the scene classification layer marks it as clear (classes
   2, 4, 5, 6, 7). A scene with under 1% clear pixels in the window is skipped<!-- src: atpk/pk_stac.py:31-32 (CLEAR_SCL, MIN_CLEAR_ITEM) -->.
4. **Hampel outlier filter** on red and near-infrared: within ±20 days, an observation more than 3σ
   (red) or 2σ (near-infrared) from the local median is removed, with σ = 1.4826 × the median
   absolute deviation<!-- src: atpk/pk_composite.py:30-35 (HAMPEL_HALF_WINDOW, K_RED, K_NIR, MAD_SCALE) -->.
5. **Daily interpolation, 5-day bins, smoothing.** Each pixel's series is interpolated to daily
   values, averaged into 5-day bins, and smoothed with a Savitzky–Golay filter (window 15 bins,
   polynomial order 2)<!-- src: atpk/pk_composite.py:30-32 (BIN_DAYS, SG_WINDOW, SG_ORDER) -->.
6. **Monthly medians** of the bins whose centre falls in each month from March to August<!-- src: docs/design/extension-AT-PK-design.md:1364 -->.
7. The tiles stay on the native Sentinel-2 grid (UTM zone 43N in Punjab) with no resampling<!-- src: docs/design/extension-AT-PK-design.md:1327 -->.

- **Punjab tiles:** 6 tiles, two in each of three central Punjab districts (Faisalabad, Sahiwal,
  Okara), placed by a fixed random rule, not by eye<!-- src: docs/design/extension-AT-PK-design.md:1387, 1414 -->.
- **Large-area blocks:** three blocks of 4 × 4 adjacent tiles (16 tiles, 10.24 km across): Sahiwal
  (Punjab), Beauce (France) and Marchfeld (Austria), built with the same recipe<!-- src: results/mosaic/PK/block.json region_name, chips (16); results/mosaic/FR/block.json; results/mosaic/AT/block.json -->.
- These composites differ from the AI4Boundaries ones (single-pass smoothing, shorter padding, no
  resampling), so they may be sharper or noisier than the data the settings were tuned on. **None of
  these tiles is scored: there is no ground truth.**

---

## 4. Preprocessing and cleaning

**1. Validity of each pixel and month.** A pixel-month is valid when all four bands are finite and
non-zero and $B4 + B8 > 0$<!-- src: src/fieldseg/io.py:125-132 (valid_pixels) -->.

**2. NDVI, recomputed.** NDVI (Normalised Difference Vegetation Index) measures greenness. Healthy
vegetation reflects much near-infrared and absorbs red light, so NDVI is high (towards 1) over green
crops and low (near 0 or below) over bare soil, water and towns. We recompute it from the bands and
never use the NDVI layer shipped with the dataset:

$$\mathrm{NDVI}_t(p) = \frac{B8_t(p) - B4_t(p)}{B8_t(p) + B4_t(p)}, \qquad t = 1,\dots,6$$
<!-- src: src/fieldseg/io.py:135-142 (ndvi) -->

**3. Filling a missing month.** If a pixel has a missing month but at least one valid month, the gap
is filled by linear interpolation in time; beyond the first or last valid month the nearest valid
value is held<!-- src: src/fieldseg/features.py:1-5, 21-46 (ndvi_stack) -->. No other smoothing is applied.

**4. The tile rule.** If any pixel has no valid month at all, the whole tile is excluded. The rule
reads only the image, and it is applied identically to validation, test and stress tiles<!-- src: docs/design/build-spec-full.md:170-174; src/fieldseg/features.py:57-63 (unusable_pixel_count) -->.
It removed 12 of the 281 French validation tiles<!-- src: docs/design/build-spec-full.md:175-178 -->,
14 French test tiles<!-- src: results/test/read_1/tables.md:420 --> and 32 Austrian test tiles<!-- src: results/at/test/read_2/summary.json chip_rule_and_load_exclusions (32 keys) -->.

**5. Scaling.** The six NDVI values of a pixel form its feature vector, divided by $\sqrt{6}$:

$$f(p) = \frac{1}{\sqrt{D}}\left(\mathrm{NDVI}_1(p), \dots, \mathrm{NDVI}_D(p)\right), \qquad D = 6$$
<!-- src: src/fieldseg/features.py:49-58 (feature) -->

With this divisor, a squared distance between two pixels equals the *mean* squared NDVI difference
over the months, so distances and the merge threshold keep the same units whatever the number of
dates. **No standardisation (z-scoring) is done anywhere:** NDVI already has one unit on all dates,
and rescaling each date to unit variance would inflate March, the date that varies least<!-- src: docs/design/build-spec-full.md:249-251 -->.
SLIC also rescales its input internally; that rescaling is undone by the way the compactness is
passed (Section 5.2).

**6. The one logged grid extension.** Settings are searched on a fixed grid (Section 9). The
protocol allowed the grid to be widened once, by a rule written in advance: if a chosen value sat on
the edge of its axis, exactly one pre-set value was added on that side, and the search was rerun
once. This happened for A6 (the number of superpixels N gained the value 12,000) and for some
comparators. There was no second extension<!-- src: docs/design/build-spec-full.md:1046-1059, 1080-1100; configs/frozen_v3.json arms.A6.extension -->.

---

## 5. The clustering pipeline

### 5.1 The feature vector

Each pixel $p$ is described by $f(p) \in \mathbb{R}^6$: its six monthly NDVI values divided by
$\sqrt{6}$ (Section 4). Each pixel's position (row, column) is also used, but only inside SLIC.

### 5.2 Step 1: SLIC superpixels (k-means in space and greenness)

A *superpixel* is a small, compact group of neighbouring pixels with similar values. SLIC (Simple
Linear Iterative Clustering) [4] makes them. It is k-means clustering on each pixel's position and
feature vector, with one restriction: a pixel may join only a centre within a window of $\pm 2S$
pixels around it.

- **Seeds.** About $N$ seeds are placed on a regular grid with step $S = \operatorname{round}\sqrt{HW/N}$, where
  $H = W = 256$<!-- src: docs/worked-maths/worked-maths.md:97 -->.
- **Assignment.** Each pixel joins the centre $k$ that minimises (squared, no square root)

$$D(p,k) = \frac{\lVert f(p) - \mu_k \rVert^2}{m_0^2} + \frac{(y_p - y_k)^2 + (x_p - x_k)^2}{S^2}$$
<!-- src: docs/worked-maths/worked-maths.md:99 -->

  where $\mu_k$ is the centre's mean feature, $(y_k, x_k)$ its position, and $m_0$ the
  **compactness**: a small $m_0$ lets greenness differences dominate, a large $m_0$ makes square,
  grid-like superpixels.
- **Update.** Each centre moves to the mean position and mean feature of its pixels (the k-means
  step). Ten iterations are run.
- **Implementation detail.** scikit-image's `slic` function rescales the input by its range
  $r = \max f - \min f$. The code passes compactness $m_0 / r$, so the range cancels and the distance
  above holds exactly<!-- src: src/fieldseg/track_a.py:28-37 (superpixels); docs/worked-maths/worked-maths.md:97 -->.
- **Connectivity pass.** SLIC's own last step reattaches disconnected fragments smaller than half
  the nominal superpixel size to a neighbour<!-- src: src/fieldseg/track_a.py:34-36 (enforce_connectivity=True, min_size_factor=0.5) -->.
  A6 has no other minimum-size or clean-up step.

### 5.3 Step 2: Ward merging of neighbouring superpixels

The superpixels become the nodes of a graph; two nodes are joined if the superpixels touch (share a
pixel edge, 4-neighbour adjacency). Each node stores its pixel count $n$ and its feature sum $s$, so
its mean is $\mu = s/n$<!-- src: src/fieldseg/track_a.py:46-66 (merge_log) -->.

**The Ward merge cost** [5] of two neighbouring regions $a$ and $b$ is the increase in the
within-cluster sum of squares (WCSS) caused by merging them:

$$\Delta(a,b) = \frac{n_a\, n_b}{n_a + n_b}\,\lVert \mu_a - \mu_b \rVert^2 = \mathrm{WCSS}(a \cup b) - \mathrm{WCSS}(a) - \mathrm{WCSS}(b)$$
<!-- src: src/fieldseg/track_a.py:40-43 (_ward); docs/worked-maths/worked-maths.md:223 -->

The cheapest neighbouring pair is merged, the costs of its edges are recomputed from the merged
counts and sums, and this repeats until one region is left. Every merge and its cost are written to
a *merge log*. Only neighbours can merge, so every resulting segment is spatially connected.

**The stopping threshold $\tau$.** To get the final segments, the log is replayed from the start up
to (not including) the **first** merge whose cost is at least $\tau$. The costs in the log do not
always increase (a merge can make a later merge cheaper), so the code never simply drops "all merges
above $\tau$"; it stops at the first one<!-- src: src/fieldseg/track_a.py:85-110 (replay) -->.
A larger $\tau$ means more merging and fewer, larger segments.

The output is a label map: every pixel of the tile gets a segment number. Every method partitions the
whole tile; none decides which segments are fields and which are woods or towns<!-- src: docs/design/build-spec-full.md:306-308 -->.

### 5.4 The methods compared ("arms")

Each method is called an *arm*. All arms run on the same tiles and are scored the same way.

| Arm | What it is | Settings it has |
|---|---|---|
| **A6** (our method) | SLIC + neighbour-only Ward on the six NDVI dates | $N$, $m_0$, $\tau$ |
| **A1** | the same code on one date: the single month selected on validation (July) | month, $N$, $m_0$, $\tau$ |
| **Amean** | the same code on the six-month mean NDVI (one value per pixel) | $N$, $m_0$, $\tau$ |
| **C6** | CEWS-inspired re-implementation [6]: edge detection on each date, votes averaged, then watershed. The original method's label-dependent cropland step is omitted. It is a re-implementation inspired by CEWS, not CEWS itself | $\sigma_c$, $q_{hi}$, $\sigma_g$, $k$ |
| **B** | boundary-first: a map of how different each pixel is from its neighbours over the six dates, then watershed; no SLIC | $\sigma_g$, $k$ |
| **E1** | C6's machinery on one date | month, $\sigma_c$, $q_{hi}$, $\sigma_g$, $k$ |
| **KM**, **GMM** | per-pixel k-means or Gaussian mixture on the six NDVI values, no spatial term; then connected pieces; then pieces smaller than $a$ pixels merged into a neighbour | $k$, $a$ |
| **SKW** | scikit-learn's connectivity-constrained Ward (`AgglomerativeClustering`) on A6's own superpixels, stopped at A6's segment count | none |
| **FG**, **FS** | floors: a regular grid of squares with A6's segment count; A6's superpixels with no merging | none |
| **A6-LF** | A6, with settings chosen by the Espindola score [7], which reads no label | $N$, $m_0$, $\tau$ |
| **C6-LF-Esp**, **C6-LF** | C6 with settings by the Espindola score; C6 with fixed constants | as C6 / none |
| **KM-LF**, **GMM-LF** | KM with $k$ by the silhouette score; GMM with $k$ by BIC (both read no label) | $k$ |
| A6@base, C6@base, KM@base, GMM@base | the label-chosen setting searched over exactly the label-free variant's grid, for a like-for-like "what labels bought" comparison | none |
<!-- src: docs/design/build-spec-full.md:313-332 (6.0 master table), 357-369 (C6), 413-420 (E1), 422-435 (B); src/fieldseg/skarms.py:166-170 (mmu_merge), 212-213 (skw_labels) -->

A6 is the designated method by design; no score chose it<!-- src: docs/design/build-spec-full.md:81-82 -->.

**Box: In plain words** <!-- src: Table 2 = results/test/read_1/tables.md; ref [6]; H1 = Section 11c -->

In plain words: what we compared our method against

The main comparison: our own method, one photo versus six. The claim of this project is that the growing season reveals borders that a single image hides. So the most important baseline is A1: exactly the same algorithm and the same scoring, given only the single best month (July) instead of six months. If six months win, the season is what helped, not some other change. This was the hypothesis written down before the test (H1), and six months won clearly (Section 11c).

A published method: CEWS. CEWS comes from a 2019 study of field borders in Sentinel-2 images [6]. Its idea is "find the edges first, then fill in the fields":

- Find edges on every date. On each monthly image it looks for lines where the greenness changes sharply (Canny edge detection).

- Let the dates vote. A line that is an edge in many months is more likely to be a real field border than one seen once.

- Fill in the fields. A "watershed" treats the vote map like a landscape, with borders as ridges, and floods it from the low ground, so every basin becomes one field.

- Keep only cropland. A decision tree trained on labelled examples throws away regions that are not fields.

Our version, C6, rebuilds steps 1 to 3 on the same six NDVI months. We left out step 4 because it needs labelled training data, which this project does not use. That is why it is called CEWS-inspired: it is our re-implementation of the published idea, not the original authors' code.

Two opposite ways to find fields. CEWS works edges first: draw the borders, then fill in the fields. Our method works regions first: group pixels that look alike over the season, then merge the groups until neighbours are too different. Arm B is a second edges-first method, built on how different each pixel is from its neighbours (the picture in Figure 1c).

The rest, one line each. Amean: six months squashed into one average, to test whether the shape of the season matters. KM and GMM: group pixels by greenness alone, ignoring where they are. SKW: scikit-learn's own Ward clustering, to check our implementation. FG and FS: deliberately bad "floors" (a grid of squares; superpixels never merged) that any real method must beat.

How it came out (France test, Table 2). Six months beat one month by a wide margin. Against the published-method-inspired baseline the result is close: C6 scores a little higher on the masked field score, our method a little higher on the unmasked one, and arm B is highest on the unmasked one. So the fair summary is that our clustering approach is competitive with a published edge-based approach, not better than every alternative. Table 2 flags both searches as limited (the best setting of A6 and of C6 sat at the edge of the range tried, and C6 is marked under-searched), so neither score is necessarily the best that method can do.

Each comparator changes one thing: A1 the number of dates, Amean the time shape (averaging), C6 and B
the family of method, KM and GMM the spatial step, SKW the implementation of Ward, FG and FS what the
merge contributes.

In Austria only, one further variant was scored: **A6-px (pixel-level Ward, designed after the
French test read)**: Ward merging directly on pixels, with no SLIC step, which is the limit of A6's
own $N$ axis<!-- src: docs/design/extension-AT-PK-design.md:1104-1124 -->.

### 5.5 Why this is clustering, and in what sense it is "unsupervised"

- **SLIC is k-means:** it assigns each observation (pixel) to its nearest centre and moves each
  centre to the mean of its members.
- **The merge is hierarchical (agglomerative) clustering with Ward linkage**, restricted to
  neighbours.
- **The segmentation step reads no label.** It groups pixels only by their own NDVI values and
  positions; nothing is learned from examples and no model is stored.
- **The settings are chosen with labels**, for A6 three numbers ($N$, $m_0$, $\tau$). So the honest
  description of A6 is *training-free, validation-tuned*. Only the "-LF" rows (A6-LF, C6-LF,
  C6-LF-Esp, KM-LF, GMM-LF) are label-free in their selection as well: their parameters were chosen
  by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the NDVI
  feature was chosen after the validation-label separability check, and the grids were fixed by
  authors who knew label-derived field-size statistics<!-- src: docs/design/build-spec-full.md:63-70 -->.

---

## 6. The mathematics with real values

**About these numbers.** The worked example uses one real tile, FR_69573 of the French *validation*
split, picked by a seeded random rule, not by eye. It uses the label-free settings of A6-LF
($N = 3000$, $m_0 = 0.16$, $\tau = 1$), because that whole chain reads no label. No score is shown:
these values only illustrate the formulas. All 98 checks pass: 69 compare the hand-computed value with the pipeline's own output, 8 with an
independent re-implementation of SLIC, and the rest are identity checks<!-- src: docs/worked-maths/worked-maths.md:3, 22, 598 -->.

### 6.1 NDVI and the feature vector of one pixel

Pixel $P_1$ (row 232, column 79) on 1 March 2019 has $B4 = 621.75$ and $B8 = 1961.5$<!-- src: docs/worked-maths/worked-maths.md:26, 36; docs/worked-maths/values.json a.intermediates.pixels -->:

$$\mathrm{NDVI}_1 = \frac{1961.5 - 621.75}{1961.5 + 621.75} = 0.51863$$
<!-- src: docs/worked-maths/worked-maths.md:43 -->

Its six NDVI values (March to August) are 0.51863, 0.526103, 0.553828, 0.529393, 0.51532 and
0.510465<!-- src: docs/worked-maths/worked-maths.md:36-41 -->. Dividing by $\sqrt{6}$:

$$f(P_1) = (0.21173,\ 0.214781,\ 0.226099,\ 0.216124,\ 0.210379,\ 0.208396)$$
<!-- src: docs/worked-maths/worked-maths.md:45 -->

The squared distance to a second pixel $P_2$ (row 76, column 200) is the mean squared NDVI difference:
$\lVert f(P_1) - f(P_2) \rVert^2 = 0.0564564$<!-- src: docs/worked-maths/worked-maths.md:26, 81; docs/worked-maths/values.json a.intermediates.dist12 -->.

### 6.2 One SLIC assignment

With $N = 3000$: $S = \operatorname{round}\sqrt{65536/3000} = \operatorname{round}(4.6739) = 5$, giving
2,601 seeds<!-- src: docs/worked-maths/worked-maths.md:97; docs/worked-maths/values.json b.intermediates.n_seeds -->.
Sixteen centres have $P_1$ inside their $\pm 2S$ window<!-- src: docs/worked-maths/worked-maths.md:105 -->.
The nearest is centre 2362 at $(y_k, x_k) = (232.462, 77.3462)$:

$$D = \frac{(232 - 232.462)^2 + (79 - 77.3462)^2}{5^2} + \frac{\lVert f(P_1) - \mu_k \rVert^2}{m_0^2} = \frac{(-0.461538)^2 + 1.65385^2}{25} + 0.0376634 = 0.117929 + 0.0376634 = 0.155592$$
<!-- src: docs/worked-maths/worked-maths.md:109, 115; docs/worked-maths/values.json b.result.winner_D -->

The runner-up, centre 2363, gives $D = 0.551614$, so $P_1$ joins centre 2362<!-- src: docs/worked-maths/worked-maths.md:110 -->.
That centre is itself a k-means mean: it holds $n_k = 26$ pixels with $\sum y = 6044$ and
$\sum x = 2011$, so its position is $(6044/26,\ 2011/26) = (232.462,\ 77.3462)$<!-- src: docs/worked-maths/worked-maths.md:167-169 -->.
After ten iterations the 2,601 raw segments become 2,584 superpixels<!-- src: docs/worked-maths/worked-maths.md:117 -->.

### 6.3 Two Ward merges and the stopping decision

The full merge log of this tile has 2,583 entries<!-- src: docs/worked-maths/worked-maths.md:225 -->. With $\tau = 1$:

**Merge 2502 (applied).** Regions of $n_a = 1038$ and $n_b = 18$ pixels, with
$\lVert \mu_a - \mu_b \rVert^2 = 0.0563174$:

$$\Delta = \frac{1038 \cdot 18}{1038 + 18} \cdot 0.0563174 = 0.996434 < \tau = 1 \;\Rightarrow\; \text{merged}$$
<!-- src: docs/worked-maths/worked-maths.md:229-233; docs/worked-maths/values.json d.intermediates.merge_prev.delta -->

Check from the pixels themselves: $4.46399137 - 3.32593705 - 0.141620629 = 0.996434$<!-- src: docs/worked-maths/worked-maths.md:237; docs/worked-maths/values.json d.intermediates.merge_prev.wcss_ab, wcss_a, wcss_b -->.

**Merge 2503 (the replay stops).** Regions of $n_a = 2046$ and $n_b = 48$ pixels, with
$\lVert \mu_a - \mu_b \rVert^2 = 0.0216143$:

$$\Delta = \frac{2046 \cdot 48}{2046 + 48} \cdot 0.0216143 = 1.0137 \ge \tau = 1 \;\Rightarrow\; \text{stop}$$
<!-- src: docs/worked-maths/worked-maths.md:241-245; docs/worked-maths/values.json d.intermediates.merge_stop.delta -->

Check: $11.0387487 - 9.79840003 - 0.226644261 = 1.0137$<!-- src: docs/worked-maths/worked-maths.md:249 -->.
The tile ends with $2584 - 2503 = 81$ segments<!-- src: docs/worked-maths/worked-maths.md:225 -->.

Two lessons. First, the stopping pair differs *less* in greenness (0.0216143 against 0.0563174)<!-- src: docs/worked-maths/values.json d.intermediates.merge_stop.dist2, merge_prev.dist2 --> but
costs more, because Ward's cost grows with region size: large regions resist being merged. Second,
the log is not monotone: 349 of the first 2,503 entries are larger than the entry after them, which
is why the replay stops at the first cost $\ge \tau$<!-- src: docs/worked-maths/worked-maths.md:225 -->.
The mean NDVI curves of merge 2503 cross between 1 May and 1 June: region $b$ rises from 0.532053 to
0.759581 while region $a$ stays near 0.63<!-- src: docs/worked-maths/values.json d.intermediates.merge_stop.ndvi_a, ndvi_b; docs/worked-maths/worked-maths.md:247 -->.
That is exactly a border one date could miss and six dates reveal.

**The frozen A6 on the same tile** ($N = 12000$, $m_0 = 0.16$, $\tau = 0.681292$): $S = 2$, 16,384
seeds, 16,327 superpixels, 115 final segments<!-- src: docs/worked-maths/worked-maths.md:119, 256 -->.

### 6.4 The metric formulas, with France test values

**Matching rule.** A predicted segment $p$ matches a reference parcel $r$ if their intersection over
union (IoU) is above one half, as in the Fields of The World benchmark code [1]. In whole pixel counts:

$$\mathrm{IoU}(r,p) = \frac{|r \cap p|}{|r \cup p|} > \tfrac12 \iff 3\,|r \cap p| > |r| + |p|$$
<!-- src: docs/design/build-spec-full.md:760-762, 773 (matching follows the FTW code); docs/worked-maths/worked-maths.md:493 -->

**Object F1**, pooled over all scored test tiles, for A6 on the French test split (TP = 6,508,
FP = 10,437 masked, FN = 22,380)<!-- src: results/test/read_1/tables.md:11 -->:

$$F_1 = \frac{2\,TP}{2\,TP + FP + FN} = \frac{2 \cdot 6508}{2 \cdot 6508 + 10437 + 22380} = \frac{13016}{45833} = 0.2840$$
<!-- src: results/test/read_1/tables.md:11 (TP 6508, FP_masked 10437, FN 22380, F1 masked 0.2840) -->

Unmasked (FP = 30,073): $13016 / 65469 = 0.1988$<!-- src: results/test/read_1/tables.md:11 (FP_unmasked 30073, F1 unmasked 0.1988) -->.
Precision $P = TP/(TP+FP) = 0.3841$ masked (0.1779 unmasked); recall $R = TP/(TP+FN) = 0.2253$<!-- src: results/test/read_1/tables.md:40 -->.

**Boundary F1** at a tolerance of $d = 2$ pixels (20 m), for A6 on the French test split:

$$BF = \frac{2\,BP\,BR}{BP + BR} = \frac{2 \cdot 0.7994 \cdot 0.8469}{0.7994 + 0.8469} = 0.8225$$
<!-- src: results/test/read_1/tables.md:71 (A6, d = 2: BP masked 0.7994, BR 0.8469, BF 0.8225) -->

---

## 7. Post-processing and what the web app serves

**From label map to scores.** Each arm's output is a label map (an integer per pixel). Scores are
always computed on these full-resolution label maps, never on the simplified map shapes<!-- src: docs/design/build-spec-full.md:1497-1498 -->.

**Masked and unmasked scoring.** The declared parcels do not cover the whole tile: woods, towns and
undeclared land have no reference. A predicted segment is *eligible* if more than half its pixels
lie inside the declared extent.
- **Masked:** an unmatched segment that lies mostly outside the declared extent is *void*: it is not
  counted as an error. This is optimistic, because it forgives segments in undeclared land.
- **Unmasked:** every unmatched segment counts as a false positive. This is pessimistic, because some
  of those segments may be real but undeclared fields.

Both are always reported side by side<!-- src: docs/design/build-spec-full.md:763-767 -->.

**The frame rule.** Objects touching the tile's outer edge are cut by the tile. A declared parcel
touching the edge is not scored, and an unmatched segment touching the edge is not counted as an
error; a segment touching the edge that matches an inner parcel still counts as a match<!-- src: docs/design/build-spec-full.md:758-759, 764-767 -->.

**Export for the map** (done once, offline, by the export package `webapp/fieldexport/`)<!-- src: docs/design/build-spec-full.md:1506-1545 -->:
1. **Vector layers.** Each label map is turned into polygons (one per segment, 4-connected), with
   holes kept.
2. **Simplification for display only:** a topology-preserving simplification with a tolerance of
   10 m (one pixel) removes single-pixel stair steps without opening gaps between neighbours.
3. **Reprojection** to longitude/latitude and output as GeoJSON files: one per tile and method, plus
   one for the declared parcels on labelled tiles.
4. **Raster layers.** The six NDVI months and a July true-colour picture are warped to the web map
   projection and written as PNG images (NDVI coloured on the fixed range −0.2 to 1.0).
5. **Properties** stored with each shape: area, whether it touches the frame, its match status
   (matched, false positive, void, frame), the IoU of its best match, whether it covers two or more
   declared parcels (an under-segmentation flag), and its six-month mean NDVI.
6. **Tile-level numbers** (F1, precision, recall, over- and under-segmentation, boundary F1) are
   taken from the scoring output, not recomputed.

**What the web app does.** A Django command (`load_demo`) checks the checksum of every exported file
and indexes runs, tiles, layers and tile-level scores in a small SQLite database. The Leaflet map then
fetches the precomputed GeoJSON and PNG files. **Nothing is computed per request:** no image is
processed and no score is calculated when you click; changing a number means re-exporting<!-- src: docs/design/build-spec-full.md:1494-1496, 1651-1684 -->.
The map library is served from the app's own static files.

---

## 8. Data flow, end to end

| # | Box label | Input | Output | Where (file, folder or module) |
|---|---|---|---|---|
| 1 | Gather satellite tiles | AI4Boundaries file list; STAC catalogue (Punjab, blocks) | six-month image tiles (.nc) | `src/fieldseg/download.py`, `manifest.py` → `data/raw/ai4boundaries/`; `atpk/pk_stac.py`, `atpk/pk_composite.py`, `mosaic/build_block.py` → `data/interim/` |
| 2 | Clean and check | image tile | valid-pixel mask; tile kept or excluded | `src/fieldseg/io.py` (`load_chip`, `valid_pixels`), `features.unusable_pixel_count` |
| 3 | Compute NDVI features | bands B4, B8 | six NDVI values per pixel, ÷√6 | `src/fieldseg/features.py` (`ndvi_stack`, `feature`) |
| 4 | SLIC superpixels | feature image; $N$, $m_0$ | superpixel label map | `src/fieldseg/track_a.py` (`superpixels`) |
| 5 | Ward merge clustering | superpixels + features; $\tau$ | merge log; replay at $\tau$ | `track_a.merge_log`, `track_a.replay` |
| 6 | Write label rasters | segments of every arm | one integer label map per arm and tile, with a checksum manifest | `src/fieldseg/frozen_run.py` (`segment_frozen`, `predict_split`) → `predictions/` folders |
| 7 | Score against parcels | label maps; reference parcels | TP, FP, FN and pixel counts per tile | `src/fieldseg/metrics.py`, `aggregate.py` |
| 8 | Choose settings, freeze | French validation counts | frozen settings file | `scripts/select_params.py` (with `src/fieldseg/select.py`) → `configs/frozen_v3.json` |
| 9 | Single test read | test images; frozen settings; test parcels | result tables with CIs | `scripts/predict_test.py`, `scripts/evaluate_test.py` → `results/test/read_1/`; `atpk/at_read.py`, `atpk/at_tables.py` → `results/at/test/read_2/` |
| 10 | Export map layers | label maps, images, scores | GeoJSON, PNG, manifest | `webapp/fieldexport/` → `data/processed/demo/` |
| 11 | Load into database | export manifest | runs, tiles, layers, scores | `load_demo` → `webapp/db.sqlite3` |
| 12 | Show on Leaflet map | database index + files | this interactive map | `webapp/fieldmap/` (views, `static/fieldmap/map.js`) |
<!-- src: docs/design/build-spec-full.md:1506-1512, 1631-1684, 1713-1870 (file ownership); configs/frozen_v3.json code_files (scripts/select_params.py, predict_test.py, evaluate_test.py); src/fieldseg/frozen_run.py:133, 245; docs/tutorial/facts.md:150-170 -->

One-line captions for the boxes:
1. Six monthly Sentinel-2 images per 2.56 km tile, from AI4Boundaries or built by our own recipe.
2. Pixels with bad values are flagged; a tile with any pixel never valid is dropped.
3. Greenness (NDVI) is recomputed for each month; gaps are filled in time.
4. Pixels are grouped into small compact superpixels (k-means in space and greenness).
5. Neighbouring superpixels are merged by Ward cost; the log is replayed up to τ.
6. Every arm's segments are saved as numbered label maps, with checksums.
7. Segments are matched to declared parcels at IoU > 0.5; boundaries within 20 m.
8. Three settings are chosen on French validation, then frozen.
9. Each test split is predicted from images only and scored once, after the freeze.
10. Shapes and images are written to files for the map.
11. The app indexes the files and checks their checksums.
12. The browser draws the precomputed layers; nothing is computed per click.

---

## 9. "Training": what was actually done

**Nothing is trained.** There are no weights, no network and no stored model. The closest thing to
training is choosing a few numeric settings per arm. For A6 these are three: the requested number of
superpixels $N$, the compactness $m_0$ and the merge threshold $\tau$ (A1 also chooses its month).

**The selection procedure:**
1. **Grid.** Every combination of $N \in \{1500, 3000, 6000\}$, $m_0 \in \{0.05, 0.16, 0.5\}$ and 37
   values of $\tau$ evenly spaced on a log scale from $10^{-3}$ to $10^{3}$: $3 \times 3 \times 37 = 333$
   configurations for A6<!-- src: docs/design/build-spec-full.md:315, 1068-1070 -->.
2. **Criterion.** For each configuration, pooled masked object F1 over the 255 scorable French
   validation tiles. The configuration with the highest value wins; near-ties go to the one with
   fewer segments<!-- src: docs/design/build-spec-full.md:1011-1014 -->.
3. **One extension.** A6's first choice had $N = 6000$, the top of its axis, so by the pre-written
   rule $N = 12000$ was added once, giving 444 configurations<!-- src: configs/frozen_v3.json extension_runs[0].triggers.A6, arms.A6.configs_searched_effective -->.
   The final choice $N = 12000$ is again on the edge; that is flagged "edge-limited (N)" and was not
   extended again<!-- src: configs/frozen_v3.json arms.A6.flags; docs/design/build-spec-full.md:1148-1151 -->.
4. **Freeze.** All chosen settings, together with checksums of the code, grids and tile lists, were
   written to one frozen file before any test tile was read<!-- src: docs/design/build-spec-full.md:1158-1189 -->.
5. **Single test read.** The test tiles were predicted from images only with the frozen settings,
   then scored exactly once. No test score informed any choice<!-- src: results/test/read_1/tables.md:3 -->.
6. **Inference.** Confidence intervals by paired bootstrap over tiles and over clusters of nearby
   tiles; Holm correction for the family of secondary comparisons (Section 10).

The label-free variants were chosen on the 269 validation tiles by criteria that read no label:
A6-LF and C6-LF-Esp by the Espindola score (low variance inside segments plus low similarity between
neighbouring segments), KM-LF by the mean silhouette, GMM-LF by the summed BIC<!-- src: docs/design/build-spec-full.md:185, 320-327; configs/frozen_v3.json arms.*.mechanism -->.

**Table 1. Settings chosen on French validation** (frozen; values rounded to 6 significant figures)

| Arm | How chosen | Settings | Configurations searched (before / after extension) | Flags |
|---|---|---|---|---|
| A6 | validation F1 | $N = 12000$, $m_0 = 0.16$, $\tau = 0.681292$ | 333 / 444 | edge-limited (N) |
| A1 | validation F1 | month = July, $N = 3000$, $m_0 = 0.16$, $\tau = 0.464159$ | 1,998 / 1,998 | none |
| Amean | validation F1 | $N = 3000$, $m_0 = 0.16$, $\tau = 0.215443$ | 333 / 333 | none |
| C6 | validation F1 | $\sigma_c = 0.5$, $q_{hi} = 0.80$, $\sigma_g = 1.0$, $k = 0.707107$ | 378 / 1,008 | edge-limited ($\sigma_c$, $q_{hi}$); baseline under-searched |
| B | validation F1 | $\sigma_g = 1.0$, $k = 0.707107$ | 63 / 84 | none |
| E1 | validation F1 | month = July, $\sigma_c = 1.0$, $q_{hi} = 0.85$, $\sigma_g = 2.0$, $k = 0.176777$ | 2,268 / 2,268 | extension cut by cost rule; edge-limited ($\sigma_c$, $q_{hi}$); span-limited; control under-searched |
| KM | validation F1 | $k = 12$, $a = 49$ | 66 / 91 | span-limited |
| GMM | validation F1 | $k = 12$, $a = 49$ | 66 / 91 | span-limited |
| A6-LF | Espindola score (no label) | $N = 3000$, $m_0 = 0.16$, $\tau = 1$ | 333 / 333 | none |
| C6-LF-Esp | Espindola score (no label) | $\sigma_c = 2.0$, $q_{hi} = 0.85$, $\sigma_g = 1.0$, $k = 0.707107$ | 378 / 378 | none |
| C6-LF | fixed constants (no selection) | $\sigma_c = 1.0$, $q_{hi} = 0.90$, $\sigma_g = 2.0$, $k = 1$ | 0 | none |
| KM-LF | silhouette (no label) | $k = 2$, $a = 1$ | 11 / 11 | edge-limited (k) |
| GMM-LF | BIC (no label) | $k = 12$, $a = 1$ | 11 / 11 | edge-limited (k) |
| FG, FS, SKW | derived from frozen A6 | A6's $N$, $m_0$ and segment count | 0 | none |
<!-- src: configs/frozen_v3.json arms.<arm>.params, mechanism, configs_searched_base, configs_searched_effective, flags; A1/E1 month index 4 = 2019-07-01 per src/fieldseg/io.py:22-29 -->

"Edge-limited" means the chosen value sits at the end of the searched range, so a wider search might
have chosen differently. "Under-searched" means the comparator's search was limited in that way, and
a comparison with it may understate it. A6 also received design work that C6 did not (the $m_0/r$
compactness scaling and the $\sqrt{D}$ feature divisor)<!-- src: results/test/read_1/tables.md:206 (budget note) -->.

---

## 10. How quality is measured

All metrics follow the dataset's raster format and the definitions fixed before scoring<!-- src: docs/design/build-spec-full.md:747-838 -->.

### 10.1 Field-level (object) metrics

- **Match:** IoU > 0.5, strictly (Section 6.4). At this threshold each parcel can match at most one
  segment.
- **TP** (true positive): a matched pair. **FN** (false negative): a scored parcel with no match.
  **FP** (false positive): an unmatched segment (masked: only if eligible; unmasked: always).
- **Object precision, recall, F1** are pooled over all tiles ("micro"): $P = TP/(TP+FP)$,
  $R = TP/(TP+FN)$, $F_1 = 2TP/(2TP+FP+FN)$. 1 is perfect. **Masked object F1 is the headline.**
- **Over-segmentation (OS)** and **under-segmentation (US)**, 0 = perfect. For each scored parcel
  $r$, let $p^*(r)$ be the segment with the largest overlap. Then
  $\mathrm{OS} = 1 - \sum_r |r \cap p^*(r)| / \sum_r |r|$ (a parcel split into pieces) and
  $\mathrm{US} = 1 - \sum_r |r \cap p^*(r)| / \sum_r |p^*(r)|$ (a segment spilling over several
  parcels). Unweighted versions average the per-parcel values instead.
- **SQ** (segmentation quality): the mean IoU of the matched pairs.
- **Count ratio** $= (TP + FP_{\text{masked}})/(TP + FN)$: predicted segments per scored parcel; 1 = right
  count, below 1 = too few segments (under-segmentation).
- **Recall by parcel size**, with bins by area: XS under 50 pixels (under 0.5 ha), S 50–199,
  M 200–999, L 1,000 pixels or more (1 pixel = 100 m²)<!-- src: docs/design/build-spec-full.md:781-794 -->.

### 10.2 Pixel-level (boundary) metrics

A pixel is a boundary pixel if its label differs from its right or lower neighbour. With a tolerance
$d$ (in pixels):
- **Boundary precision BP:** the share of predicted boundary pixels lying within $d$ of a reference
  boundary (boundary pixels within $d$ of the tile edge are not counted on either side; masked: only predicted boundary pixels within $d$ of the declared extent count).
- **Boundary recall BR:** the share of reference boundary pixels lying within $d$ of a predicted
  boundary.
- $BF = 2\,BP\,BR/(BP + BR)$, computed from masked BP [8].
- **$d = 2$ pixels (20 m) is primary**, chosen from the image resolution [9]; $d = 1$ and $d = 3$
  are also reported<!-- src: docs/design/build-spec-full.md:798-811 -->.
- Boundary F1 alone can flatter a method: a degenerate output with every pixel its own segment scores
  high recall. So BF is always read beside object F1, and that degenerate output (PIXEL) is shown as
  a reference row.

### 10.3 Confidence intervals and tests

- **Paired tile bootstrap.** The scored test tiles are resampled with replacement $B = 10{,}000$
  times; each replicate re-pools the counts and recomputes the metric. The 95% interval is the 2.5th
  and 97.5th percentile. A difference between two arms uses the *same* resampled tiles for both, so
  the interval is on the difference itself<!-- src: docs/design/build-spec-full.md:819-825 -->.
- **Block bootstrap.** Nearby tiles may be similar, which would make intervals too narrow. Tiles
  whose footprints lie within 2,560 m of each other are linked into clusters, and whole clusters are
  resampled<!-- src: docs/design/build-spec-full.md:863-870 -->. France test: 250 clusters, the largest
  of 6 tiles<!-- src: results/test/read_1/tables.md:196 -->; Austria test: 213 clusters, the largest of
  6<!-- src: results/at/test/read_2/tables.json n_clusters, largest_cluster -->.
- **p-value** of a difference: $p = \min\!\left(1,\ 2\min\left(\Pr^*[\Delta^* \le 0],\ \Pr^*[\Delta^* \ge 0]\right)\right)$
  over the bootstrap replicates<!-- src: docs/design/build-spec-full.md:899 -->. Where no replicate
  crossed 0, the tables say so instead of printing a p-value of 0.
- **Holm correction** [10] for a family of $m$ comparisons: sort the p-values, multiply the $i$-th
  smallest by $(m - i + 1)$, and keep the sequence non-decreasing<!-- src: docs/design/build-spec-full.md:900-901 -->.
  France: $m = 3$; Austria: $m = 9$<!-- src: results/at/test/read_2/tables.json m -->.
- **Verdicts.** For H1, each of the four computations (masked/unmasked × tile/block) gives SUPPORTED
  if the interval's lower end is above 0, NULL if it contains 0, REVERSED if it lies below 0; the
  declared verdict is the least favourable of the four<!-- src: docs/design/build-spec-full.md:877-886 -->.
  "Indistinguishable" never means "equal".

---

## 11. Scores

### 11a. Selection scores on French validation: used to choose settings, not results

These numbers were used to choose each arm's settings, on the same tiles. They are optimistic by
construction, because each is the maximum over the searched grid. **They are not results** and must
not be compared with the test scores below.

| Arm | Masked object F1 of the chosen setting (validation, 255 tiles) | Configurations searched |
|---|---|---|
| A6 | 0.2722 | 444 |
| A1 | 0.1387 | 1,998 |
| Amean | 0.1327 | 333 |
| C6 | 0.2870 | 1,008 |
| B | 0.2664 | 84 |
| E1 | 0.1357 | 2,268 |
| KM | 0.2217 | 91 |
| GMM | 0.2448 | 91 |
<!-- src: configs/frozen_v3.json arms.<arm>.val_F1_masked_chosen (rounded to 4 decimals: A6 0.27224, A1 0.13871, Amean 0.13266, C6 0.28701, B 0.26638, E1 0.13566, KM 0.22169, GMM 0.24476) and configs_searched_effective -->

Only arms whose settings were chosen by validation F1 are listed. The label-free rows were chosen by
criteria that read no label, so a validation F1 played no part in their choice and none is shown.

### 11b. France test split, read once (269 tiles)

**Gate caveat C1** (shown with every field-level table; "Phase 0" is the separability check run on
French validation before any method was built):

> Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI
> dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than
> within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size
> bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%,
> 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy
> under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.
<!-- src: results/test/read_1/tables.md:32 (verbatim) -->

**Table 2. Object F1 and counts, France test** (95% tile-bootstrap CIs; 1 = perfect)

| Arm | F1 masked | F1 unmasked | TP | FP masked | FP unmasked | FN |
|---|---|---|---|---|---|---|
| A6 [edge-limited (N)] | 0.2840 [0.2676, 0.3002] | 0.1988 [0.1846, 0.2122] | 6,508 | 10,437 | 30,073 | 22,380 |
| A1 | 0.1408 [0.1312, 0.1506] | 0.0958 [0.0879, 0.1035] | 3,201 | 13,382 | 34,710 | 25,687 |
| Amean | 0.1337 [0.1243, 0.1432] | 0.0797 [0.0725, 0.0871] | 2,930 | 12,012 | 41,735 | 25,958 |
| C6 [edge-limited ($\sigma_c$, $q_{hi}$); baseline under-searched] | 0.3050 [0.2866, 0.3223] | 0.1802 [0.1642, 0.1957] | 7,803 | 14,484 | 49,902 | 21,085 |
| B | 0.2833 [0.2663, 0.3004] | 0.2059 [0.1905, 0.2208] | 6,546 | 10,772 | 28,161 | 22,342 |
| E1 [extension cut; edge-limited; span-limited; control under-searched] | 0.1312 [0.1212, 0.1417] | 0.0948 [0.0871, 0.1026] | 2,750 | 10,283 | 26,400 | 26,138 |
| SKW | 0.2829 [0.2669, 0.2984] | 0.1990 [0.1853, 0.2120] | 6,506 | 10,609 | 29,986 | 22,382 |
| KM [span-limited] | 0.2406 [0.2242, 0.2564] | 0.1410 [0.1265, 0.1553] | 6,550 | 19,007 | 57,470 | 22,338 |
| GMM [span-limited] | 0.2574 [0.2424, 0.2723] | 0.1575 [0.1430, 0.1717] | 6,905 | 17,860 | 51,888 | 21,983 |
| A6-LF (label-free) | 0.2660 [0.2492, 0.2832] | 0.1996 [0.1856, 0.2128] | 5,476 | 6,807 | 20,512 | 23,412 |
| C6-LF-Esp (label-free) | 0.2192 [0.2051, 0.2331] | 0.1550 [0.1439, 0.1659] | 4,535 | 7,961 | 25,078 | 24,353 |
| C6-LF (fixed constants) | 0.1276 [0.1141, 0.1425] | 0.1074 [0.0964, 0.1190] | 2,249 | 4,119 | 10,756 | 26,639 |
| KM-LF (label-free) [edge-limited (k)] | 0.0297 [0.0256, 0.0341] | 0.0143 [0.0120, 0.0168] | 1,010 | 38,195 | 111,693 | 27,878 |
| GMM-LF (label-free) [edge-limited (k)] | 0.0189 [0.0167, 0.0211] | 0.0064 [0.0054, 0.0074] | 6,677 | 672,306 | 2,055,919 | 22,211 |
| FG (grid floor) | 0.0249 [0.0224, 0.0275] | 0.0175 [0.0156, 0.0195] | 608 | 19,281 | 39,793 | 28,280 |
| FS (unmerged superpixels) | 0.0001 [0.0001, 0.0001] | 0.0000 [0.0000, 0.0001] | 99 | 1,749,144 | 4,232,363 | 28,789 |
| A6@base | 0.2818 [0.2660, 0.2971] | 0.1977 [0.1839, 0.2107] | 6,421 | 10,268 | 29,663 | 22,467 |
| C6@base | 0.2748 [0.2590, 0.2898] | 0.1577 [0.1437, 0.1714] | 7,408 | 17,610 | 57,645 | 21,480 |
| KM@base | 0.0359 [0.0314, 0.0404] | 0.0136 [0.0116, 0.0158] | 2,164 | 89,480 | 286,935 | 26,724 |
| GMM@base | 0.0307 [0.0270, 0.0345] | 0.0109 [0.0092, 0.0128] | 3,742 | 211,368 | 655,492 | 25,146 |
<!-- src: results/test/read_1/tables.md:11-30 (T1) -->

Rows marked "label-free" chose their settings by a criterion that reads no reference parcel (see
Section 5.5 for exactly what that does and does not mean). The "@base" rows are the like-for-like
partners of the label-free rows (Section 5.4).

**Table 3. Further field-level metrics, France test** (95% CIs; P, R, SQ: 1 = perfect; OS, US: 0 = perfect; count ratio: 1 = right count)

| Arm | P masked | P unmasked | R | SQ | OS | US | Count ratio |
|---|---|---|---|---|---|---|---|
| A6 | 0.3841 [0.3611, 0.4052] | 0.1779 [0.1604, 0.1952] | 0.2253 [0.2084, 0.2429] | 0.6836 [0.6787, 0.6883] | 0.2744 [0.2627, 0.2872] | 0.8051 [0.7745, 0.8368] | 0.5866 [0.5392, 0.6401] |
| A1 | 0.1930 [0.1777, 0.2077] | 0.0844 [0.0749, 0.0940] | 0.1108 [0.1016, 0.1208] | 0.6470 [0.6422, 0.6518] | 0.3205 [0.3096, 0.3323] | 0.8845 [0.8706, 0.8975] | 0.5740 [0.5210, 0.6356] |
| Amean | 0.1961 [0.1755, 0.2169] | 0.0656 [0.0573, 0.0746] | 0.1014 [0.0935, 0.1100] | 0.6446 [0.6400, 0.6492] | 0.3004 [0.2895, 0.3123] | 0.8909 [0.8794, 0.9012] | 0.5172 [0.4611, 0.5847] |
| C6 | 0.3501 [0.3200, 0.3799] | 0.1352 [0.1194, 0.1515] | 0.2701 [0.2506, 0.2891] | 0.6946 [0.6891, 0.7000] | 0.2191 [0.2059, 0.2332] | 0.8314 [0.7986, 0.8645] | 0.7715 [0.6973, 0.8590] |
| B | 0.3780 [0.3527, 0.4017] | 0.1886 [0.1688, 0.2083] | 0.2266 [0.2093, 0.2441] | 0.6875 [0.6820, 0.6931] | 0.2137 [0.2003, 0.2280] | 0.8349 [0.8066, 0.8612] | 0.5995 [0.5492, 0.6546] |
| SKW | 0.3801 [0.3576, 0.4007] | 0.1783 [0.1608, 0.1954] | 0.2252 [0.2086, 0.2426] | 0.6849 [0.6800, 0.6895] | 0.2755 [0.2639, 0.2885] | 0.8096 [0.7766, 0.8444] | 0.5925 [0.5446, 0.6464] |
| KM | 0.2563 [0.2309, 0.2808] | 0.1023 [0.0887, 0.1167] | 0.2267 [0.2107, 0.2424] | 0.6659 [0.6604, 0.6713] | 0.2774 [0.2631, 0.2930] | 0.7960 [0.7778, 0.8142] | 0.8847 [0.7986, 0.9861] |
| GMM | 0.2788 [0.2564, 0.3001] | 0.1174 [0.1030, 0.1324] | 0.2390 [0.2224, 0.2557] | 0.6666 [0.6617, 0.6717] | 0.2793 [0.2673, 0.2924] | 0.7896 [0.7590, 0.8176] | 0.8573 [0.7826, 0.9425] |
| A6-LF | 0.4458 [0.4218, 0.4678] | 0.2107 [0.1906, 0.2301] | 0.1896 [0.1747, 0.2056] | 0.6970 [0.6914, 0.7025] | 0.2329 [0.2222, 0.2448] | 0.8704 [0.8372, 0.9032] | 0.4252 [0.3917, 0.4626] |
| FG | 0.0306 [0.0276, 0.0335] | 0.0150 [0.0131, 0.0170] | 0.0210 [0.0186, 0.0237] | 0.5624 [0.5583, 0.5666] | 0.5298 [0.5156, 0.5444] | 0.7366 [0.7208, 0.7521] | 0.6885 [0.6275, 0.7577] |
| FS | 0.0001 [0.0000, 0.0001] | 0.0000 [0.0000, 0.0000] | 0.0034 [0.0027, 0.0042] | 0.6507 [0.6273, 0.6741] | 0.9746 [0.9724, 0.9767] | 0.0752 [0.0667, 0.0853] | 60.5526 [54.3318, 68.0645] |
<!-- src: results/test/read_1/tables.md:40-50, 53-54 (T2) -->

Unweighted OS / US for A6: 0.2028 [0.1950, 0.2106] / 0.6691 [0.6499, 0.6891]<!-- src: results/test/read_1/tables.md:40 (OS_unweighted, US_unweighted) -->.
Every other arm's row, including the unweighted columns, is in the project's result tables.

**Table 4. Pixel-level boundary metrics, France test, $d = 2$ px (20 m)** (95% CIs; 1 = perfect)

| Arm | BP masked | BP unmasked | BR | BF |
|---|---|---|---|---|
| A6 | 0.7994 [0.7696, 0.8262] | 0.4431 [0.4075, 0.4785] | 0.8469 [0.8391, 0.8545] | 0.8225 [0.8055, 0.8371] |
| A1 | 0.7539 [0.7256, 0.7797] | 0.4335 [0.3999, 0.4665] | 0.8050 [0.7977, 0.8120] | 0.7786 [0.7624, 0.7926] |
| Amean | 0.7429 [0.7102, 0.7724] | 0.3882 [0.3557, 0.4205] | 0.7640 [0.7559, 0.7723] | 0.7533 [0.7359, 0.7687] |
| C6 | 0.8407 [0.8111, 0.8669] | 0.4694 [0.4325, 0.5055] | 0.7460 [0.7324, 0.7584] | 0.7905 [0.7746, 0.8044] |
| B | 0.8438 [0.8163, 0.8682] | 0.5049 [0.4676, 0.5410] | 0.7040 [0.6913, 0.7155] | 0.7676 [0.7527, 0.7807] |
| SKW | 0.7986 [0.7690, 0.8253] | 0.4435 [0.4077, 0.4788] | 0.8478 [0.8402, 0.8552] | 0.8225 [0.8055, 0.8372] |
| KM | 0.7648 [0.7336, 0.7932] | 0.4037 [0.3687, 0.4387] | 0.7940 [0.7888, 0.7989] | 0.7792 [0.7621, 0.7943] |
| GMM | 0.7837 [0.7562, 0.8084] | 0.4297 [0.3942, 0.4646] | 0.7979 [0.7909, 0.8047] | 0.7907 [0.7754, 0.8043] |
| A6-LF | 0.8173 [0.7882, 0.8432] | 0.4627 [0.4262, 0.4985] | 0.7942 [0.7841, 0.8040] | 0.8056 [0.7894, 0.8197] |
| C6-LF (fixed constants) | 0.8600 [0.8347, 0.8819] | 0.4991 [0.4623, 0.5350] | 0.4917 [0.4763, 0.5071] | 0.6257 [0.6110, 0.6398] |
| C6-LF-Esp (label-free) | 0.8525 [0.8277, 0.8745] | 0.5061 [0.4688, 0.5420] | 0.6164 [0.6015, 0.6307] | 0.7155 [0.7020, 0.7279] |
| KM-LF (label-free) | 0.7654 [0.7233, 0.8038] | 0.4071 [0.3702, 0.4455] | 0.5380 [0.5183, 0.5572] | 0.6319 [0.6121, 0.6503] |
| GMM-LF (label-free; over-segments, see note) | 0.7222 [0.6900, 0.7518] | 0.3530 [0.3210, 0.3857] | 0.9728 [0.9701, 0.9753] | 0.8290 [0.8073, 0.8483] |
| E1 | 0.8170 [0.7881, 0.8425] | 0.4938 [0.4577, 0.5288] | 0.5148 [0.5036, 0.5259] | 0.6316 [0.6191, 0.6430] |
| A6@base | 0.8024 [0.7730, 0.8288] | 0.4479 [0.4121, 0.4831] | 0.8377 [0.8290, 0.8459] | 0.8197 [0.8029, 0.8342] |
| C6@base | 0.8290 [0.8021, 0.8534] | 0.4695 [0.4338, 0.5045] | 0.7484 [0.7350, 0.7609] | 0.7866 [0.7720, 0.7997] |
| KM@base | 0.7546 [0.7130, 0.7925] | 0.3841 [0.3482, 0.4217] | 0.7375 [0.7214, 0.7520] | 0.7459 [0.7240, 0.7655] |
| GMM@base | 0.7529 [0.7201, 0.7830] | 0.3760 [0.3412, 0.4121] | 0.8636 [0.8519, 0.8743] | 0.8044 [0.7843, 0.8223] |
| FG | 0.5872 [0.5641, 0.6092] | 0.3240 [0.2979, 0.3498] | 0.4756 [0.4674, 0.4834] | 0.5256 [0.5130, 0.5373] |
| FS | 0.5770 [0.5540, 0.5995] | 0.3025 [0.2773, 0.3275] | 1.0000 [1.0000, 1.0000] | 0.7318 [0.7130, 0.7496] |
| PIXEL (every pixel its own segment; degenerate reference, not an arm) | 0.5757 [0.5528, 0.5982] | 0.3017 [0.2767, 0.3267] | 1.0000 [1.0000, 1.0000] | 0.7307 [0.7120, 0.7486] |
<!-- src: results/test/read_1/tables.md:71-74, 76, 78-81, 84-85, 91 (T3, d = 2) -->

A degenerate output scores BF 0.7307, so boundary F1 is read beside object F1, never alone<!-- src: results/test/read_1/tables.md:91 -->.

Table 4 lists every arm of the France test read. GMM-LF has the highest boundary F1 of all (0.8290), but only because it cuts the image into a very large number of tiny segments (see its false positives in Table 2): that gives it almost perfect recall (0.9728) while its object F1 is 0.0189. This is why boundary F1 is always read beside object F1.<!-- src: results/test/read_1/tables.md:67-93 (T3, d = 2) -->


**Table 5. Boundary F1 at other tolerances, France test** (95% CIs)

| Arm | BF, $d = 1$ px (10 m) | BF, $d = 3$ px (30 m) |
|---|---|---|
| A6 | 0.6920 [0.6745, 0.7073] | 0.8838 [0.8683, 0.8971] |
| A1 | 0.6270 [0.6116, 0.6406] | 0.8580 [0.8424, 0.8715] |
| Amean | 0.5938 [0.5776, 0.6084] | 0.8400 [0.8231, 0.8547] |
| C6 | 0.6653 [0.6494, 0.6798] | 0.8533 [0.8386, 0.8662] |
<!-- src: results/test/read_1/tables.md:100-103 (d = 1), 129-132 (d = 3) -->

**Table 6. Recall by parcel size, France test** (95% CIs; n = number of scored parcels in the bin)

| Arm | XS, under 50 px = under 0.5 ha (n = 10,072) | S, 50–199 px (n = 11,715) | M, 200–999 px (n = 6,539) | L, 1,000 px or more = 10 ha or more (n = 562) |
|---|---|---|---|---|
| A6 | 0.0197 [0.0155, 0.0239] | 0.2376 [0.2224, 0.2526] | 0.4970 [0.4766, 0.5169] | 0.4911 [0.4372, 0.5427] |
| A1 | 0.0163 [0.0134, 0.0193] | 0.1134 [0.1045, 0.1224] | 0.2377 [0.2227, 0.2523] | 0.2758 [0.2302, 0.3228] |
| Amean | 0.0155 [0.0120, 0.0192] | 0.1014 [0.0941, 0.1092] | 0.2181 [0.2043, 0.2325] | 0.2847 [0.2382, 0.3333] |
| C6 | 0.0433 [0.0354, 0.0510] | 0.3309 [0.3135, 0.3479] | 0.4901 [0.4679, 0.5127] | 0.5089 [0.4552, 0.5606] |
| B | 0.0164 [0.0125, 0.0203] | 0.2592 [0.2428, 0.2751] | 0.4664 [0.4447, 0.4877] | 0.5231 [0.4709, 0.5719] |
| SKW | 0.0202 [0.0159, 0.0246] | 0.2364 [0.2220, 0.2507] | 0.4990 [0.4783, 0.5196] | 0.4804 [0.4261, 0.5325] |
| KM | 0.0148 [0.0113, 0.0187] | 0.2872 [0.2729, 0.3012] | 0.4235 [0.4055, 0.4409] | 0.4751 [0.4226, 0.5272] |
| GMM | 0.0154 [0.0122, 0.0189] | 0.2965 [0.2801, 0.3119] | 0.4548 [0.4349, 0.4751] | 0.5391 [0.4812, 0.5949] |
| A6-LF | 0.0154 [0.0120, 0.0189] | 0.1883 [0.1743, 0.2019] | 0.4326 [0.4125, 0.4530] | 0.5089 [0.4519, 0.5633] |
<!-- src: results/test/read_1/tables.md:158 (n_b), 160-163, 165, 169-170, 173-174 (T5), 181 (bin edges in px; 1 px = 100 m², build-spec-full.md:751, 793) -->

### 11c. Hypothesis tests, France test

**Table 7. H1: six dates (A6) minus one month (A1), object F1, n = 269 tiles** (95% CIs)

| Computation | $\Delta F_1$ [95% CI] | Outcome |
|---|---|---|
| Masked, tile bootstrap | 0.1432 [0.1320, 0.1540] | SUPPORTED |
| Unmasked, tile bootstrap | 0.1030 [0.0941, 0.1114] | SUPPORTED |
| Masked, block bootstrap | 0.1432 [0.1313, 0.1540] | SUPPORTED |
| Unmasked, block bootstrap | 0.1030 [0.0926, 0.1125] | SUPPORTED |
| **Declared verdict (least favourable of the four)** | | **SUPPORTED** |
<!-- src: results/test/read_1/tables.md:191-196 -->

Search budgets: A6 444 configurations over 3 free settings; A1 1,998 over 4<!-- src: results/test/read_1/tables.md:196 -->.

**Table 8. Secondary family (Holm over 3 contrasts), France test, object F1**

| Contrast | Masked $\Delta F_1$ [95% CI] | Masked Holm-adjusted p | Unmasked $\Delta F_1$ [95% CI] | Unmasked Holm-adjusted p |
|---|---|---|---|---|
| A6 − Amean | 0.1503 [0.1400, 0.1604] | no bootstrap replicate crossed 0 (B = 10,000) | 0.1191 [0.1107, 0.1270] | no bootstrap replicate crossed 0 |
| Amean − A1 | −0.0071 [−0.0149, 0.0008] | 0.0788 | −0.0162 [−0.0214, −0.0109] | no bootstrap replicate crossed 0 |
| A6 − C6 | −0.0210 [−0.0319, −0.0095] | 0.0012 | 0.0186 [0.0103, 0.0270] | 0.0002 |
<!-- src: results/test/read_1/tables.md:204-206 ("< 0.0001" in the source = no replicate crossed 0 at B = 10,000) -->

Readings: on masked F1, "the published-method baseline outperformed the designated method"
(A6 − C6 = −0.0210); on unmasked F1, A6 is higher<!-- src: results/test/read_1/READINGS.md:120-127 (via docs/poster/poster-content.md:485-488) -->.
Whether A6's gain comes from the shape of the season or from averaging several dates is "not
resolved at n = 269": A6 beats Amean clearly, but Amean does not beat A1<!-- src: results/test/read_1/READINGS.md:144-146 (via docs/poster/poster-content.md:491) -->.

**Table 9. Descriptive contrasts, France test** (95% paired CIs; descriptive, no multiplicity correction)

| Contrast | What it asks | Masked $\Delta F_1$ | Unmasked $\Delta F_1$ |
|---|---|---|---|
| A6@base − A6-LF | what labels bought (same grid both sides) | 0.0158 [0.0096, 0.0215] | −0.0019 [−0.0069, 0.0028] |
| A6 − A6-LF | the same, including the extension | 0.0180 [0.0121, 0.0233] | −0.0008 [−0.0056, 0.0037] |
| A6 − FG | beat a grid with the same count? | 0.2591 [0.2439, 0.2741] | 0.1813 [0.1683, 0.1936] |
| A6 − FS | what the Ward merge adds | 0.2839 [0.2675, 0.3001] | 0.1988 [0.1846, 0.2122] |
| A6 − KM | spatial step vs per-pixel k-means | 0.0434 [0.0340, 0.0536] | 0.0578 [0.0511, 0.0647] |
| A6 − GMM | spatial step vs per-pixel mixture | 0.0266 [0.0175, 0.0358] | 0.0413 [0.0342, 0.0482] |
| A6 − SKW | our Ward vs scikit-learn's | 0.0011 [−0.0014, 0.0037] | −0.0002 [−0.0020, 0.0016] |
| A6 − B | region-first vs boundary-first | 0.0006 [−0.0077, 0.0089] | −0.0071 [−0.0140, −0.0001] |
| B − C6 | two boundary-first methods | −0.0216 [−0.0304, −0.0124] | 0.0256 [0.0178, 0.0336] |
| C6 − E1 | six dates vs one, edge family | 0.1738 [0.1599, 0.1867] | 0.0855 [0.0735, 0.0972] |
| C6@base − C6-LF-Esp | what labels bought for C6 | 0.0557 [0.0444, 0.0665] | 0.0027 [−0.0056, 0.0108] |
| A6-LF − C6-LF-Esp | fully label-free comparison | 0.0468 [0.0366, 0.0572] | 0.0445 [0.0367, 0.0525] |
| KM@base − KM-LF | what labels bought for KM | 0.0062 [0.0037, 0.0089] | −0.0007 [−0.0019, 0.0005] |
| GMM@base − GMM-LF | what labels bought for GMM | 0.0118 [0.0097, 0.0141] | 0.0045 [0.0036, 0.0055] |
<!-- src: results/test/read_1/tables.md:214-216, 218, 220-224, 226, 228-231 -->

**Exploratory: where the six-date gain is largest.** Scored parcels were split into thirds by how
different their July NDVI is from their most similar neighbour. The recall gain of A6 over A1 was
0.1487 [0.1327, 0.1651] in the lowest-contrast third and 0.0925 [0.0804, 0.1051] in the
highest-contrast third (2,465 parcels with no scored neighbour are in no third)<!-- src: results/test/read_1/tables.md:243, 245, 247 -->.
This is exploratory and qualifies nothing above.

### 11d. Austria test split, read once (280 tiles)

Two sets of settings were scored on the same Austrian test tiles in one read:
- **T (transfer):** the settings frozen on French validation, unchanged.
- **L (local):** settings re-chosen on Austrian validation by the same rules as in France (A1's month
  became April)<!-- src: results/at/test/read_2/tables.md:4 -->. **Those Austrian selection scores are
  not reported.**

The Austrian read reports object-level F1 only; it has no pixel-level boundary metrics. The two
primary hypotheses use 97.5% intervals (a Bonferroni correction over the two); the nine secondary
contrasts use 99.44% intervals and Holm over 9<!-- src: docs/design/extension-AT-PK-design.md:893-896; results/at/test/read_2/tables.md:5 -->.

**Table 10. Primary hypotheses, Austria test: A6 minus A1, object F1, n = 280 tiles**

| Settings | Computation | $\Delta F_1$ | 97.5% CI | 95% CI | Outcome |
|---|---|---|---|---|---|
| T | masked, tile | 0.1035 | [0.0905, 0.1163] | [0.0921, 0.1149] | SUPPORTED |
| T | unmasked, tile | 0.0682 | [0.0577, 0.0787] | [0.0590, 0.0773] | SUPPORTED |
| T | masked, block | 0.1035 | [0.0879, 0.1184] | [0.0902, 0.1166] | SUPPORTED |
| T | unmasked, block | 0.0682 | [0.0551, 0.0811] | [0.0566, 0.0794] | SUPPORTED |
| L | masked, tile | 0.0846 | [0.0733, 0.0955] | [0.0749, 0.0939] | SUPPORTED |
| L | unmasked, tile | 0.0592 | [0.0507, 0.0676] | [0.0518, 0.0665] | SUPPORTED |
| L | masked, block | 0.0846 | [0.0719, 0.0965] | [0.0737, 0.0949] | SUPPORTED |
| L | unmasked, block | 0.0592 | [0.0487, 0.0689] | [0.0501, 0.0678] | SUPPORTED |
<!-- src: results/at/test/read_2/tables.md:21-28 -->

Declared verdicts: transfer SUPPORTED; local SUPPORTED<!-- src: results/at/test/read_2/tables.md:87-88 -->.

The secondary family also includes **A6-px (pixel-level Ward, designed after the French test
read)**, scored with local settings against C6, against C6x (C6 with a matched extra search step)
and against A6<!-- src: results/at/test/read_2/tables.md:11, 13, 15 -->.

**Table 11. Secondary family (Holm over 9), Austria test, object F1, tile bootstrap** (99.44% CIs)

| Contrast | Masked $\Delta F_1$ [99.44% CI] | Holm p | Unmasked $\Delta F_1$ [99.44% CI] | Holm p | Declared outcome (all four computations) |
|---|---|---|---|---|---|
| A6 − Amean (T) | 0.1147 [0.0976, 0.1320] | none crossed 0 | 0.0855 [0.0709, 0.1005] | none crossed 0 | part of a reading: not resolved |
| Amean − A1 (T) | −0.0112 [−0.0208, −0.0016] | 0.0080 | −0.0172 [−0.0238, −0.0110] | none crossed 0 | part of a reading: not resolved |
| A6 − C6 (T) | 0.0060 [−0.0072, 0.0192] | 0.6048 | 0.0206 [0.0112, 0.0302] | none crossed 0 | INDISTINGUISHABLE (unmasked: A6 better) |
| A6 − Amean (L) | 0.1117 [0.0948, 0.1283] | none crossed 0 | 0.0778 [0.0643, 0.0921] | none crossed 0 | part of a reading: not resolved |
| Amean − A1 (L) | −0.0271 [−0.0367, −0.0172] | none crossed 0 | −0.0186 [−0.0250, −0.0123] | none crossed 0 | part of a reading: not resolved |
| A6 − C6 (L) | 0.0048 [−0.0088, 0.0184] | 0.6520 | 0.0111 [0.0019, 0.0204] | 0.0004 | INDISTINGUISHABLE (unmasked: A6 better) |
| A6-px − C6 (L) | 0.0139 [0.0002, 0.0277] | 0.0200 | 0.0244 [0.0145, 0.0346] | none crossed 0 | INDISTINGUISHABLE (tile: A6-px better; block: indistinguishable) |
| A6-px − C6x (L) | 0.0022 [−0.0129, 0.0157] | 0.6672 | 0.0226 [0.0127, 0.0322] | none crossed 0 | INDISTINGUISHABLE (unmasked: A6-px better) |
| A6-px − A6 (L) | 0.0091 [0.0031, 0.0152] | none crossed 0 | 0.0134 [0.0093, 0.0176] | none crossed 0 | IMPROVES |
<!-- src: results/at/test/read_2/tables.md:39-40, 43-44, 47-48, 51-52, 55-56, 59-60, 63-64, 67-68, 71-72 (S-AT, tile rows; "0.0000" in the source = no replicate crossed 0 at B = 10,000); outcomes :87-95; readings :9-10 -->

With block bootstrap, the
masked A6-px − C6 interval was [−0.0022, 0.0289] (Holm p 0.0780), so the declared outcome is the less
favourable one<!-- src: results/at/test/read_2/tables.md:65 -->.

**Table 12. Descriptive rows, Austria test** (95% paired CIs; descriptive, no multiplicity correction)

| Contrast | Masked $\Delta F_1$ | Unmasked $\Delta F_1$ |
|---|---|---|
| A6 (L) − A6 (T): effect of re-choosing settings on Austrian validation | −0.0012 [−0.0063, 0.0038] | −0.0095 [−0.0130, −0.0060] |
| A6@base − A6-LF (T) | 0.0164 [0.0118, 0.0207] | 0.0007 [−0.0029, 0.0043] |
| A6 − FG (T) | 0.1746 [0.1568, 0.1917] | 0.1179 [0.1035, 0.1318] |
| A6 − FS (T) | 0.1891 [0.1706, 0.2073] | 0.1277 [0.1126, 0.1424] |
| A6 − KM (T) | 0.0411 [0.0332, 0.0491] | 0.0494 [0.0429, 0.0560] |
| A6 − GMM (T) | 0.0177 [0.0098, 0.0256] | 0.0303 [0.0241, 0.0367] |
| A6 − SKW (T) | −0.0008 [−0.0030, 0.0014] | −0.0009 [−0.0024, 0.0006] |
| A6 − B (T) | 0.0107 [0.0018, 0.0192] | 0.0054 [−0.0012, 0.0117] |
| C6 − E1 (T) | 0.1117 [0.0996, 0.1234] | 0.0543 [0.0460, 0.0628] |
| A6-px (T) − A6 (T) | 0.0079 [0.0035, 0.0122] | 0.0039 [0.0008, 0.0070] |
<!-- src: results/at/test/read_2/tables.md:99-100 (D-LT A6), 133, 139-142, 147, 149-150, 122-123 (D-PX-T) -->

**Absolute level.** A6 with French settings scored masked object F1 0.1893 on the Austrian test tiles,
against 0.2840 on the French test tiles. These are different tiles, so this is not a paired contrast
and has no interval; an unmasked absolute value is not tabulated in the Austrian read<!-- src: results/at/test/read_2/tables.json extra_rows D-TRANSFER -->.

No Austrian separability check was run; gate caveat C1 is a French measurement, shown for context.
Austrian parcels are farmer declarations in an EU landscape: like the French ones, they validate the
pipeline; they do not settle the fragmented or smallholder case<!-- src: results/at/test/read_2/tables.md:30-31 -->.

### 11e. Punjab tiles and the large-area blocks: unscored

| Region | Tiles | Imagery | Ground truth | Score |
|---|---|---|---|---|
| Punjab, Pakistan (Faisalabad, Sahiwal, Okara) | 6 single tiles | our six-month composite, 2019 | none | **unscored, no ground truth** |
| Sahiwal, Punjab (large area) | 16 (4 × 4, 10.24 km) | our six-month composite, 2019 | none | **unscored, no ground truth** |
| Beauce, France (large area) | 16 (4 × 4, 10.24 km) | our six-month composite, 2019 | none | **unscored, no ground truth, demo only** |
| Marchfeld, Austria (large area) | 16 (4 × 4, 10.24 km) | our six-month composite, 2019 | none | **unscored, no ground truth, demo only** |
<!-- src: docs/design/extension-AT-PK-design.md:1387, 1414; results/mosaic/{PK,FR,AT}/block.json region_name, chips (16 each); docs/tutorial/facts.md:23, 127 -->

All use the settings frozen on French validation; nothing was tuned on them. Each 2.56 km tile is
segmented on its own, so straight seams appear every 2.56 km in the large areas. The local survey
unit in Punjab, the killa (0.405 ha, about 40 pixels), is below the parcel size the method resolved
in France<!-- src: docs/design/extension-AT-PK-design.md:1439-1440, 1451-1457 -->.

---

## 12. What the numbers mean

**Six dates beat one, clearly.** On 269 French test tiles, A6 improved masked object F1 over A1 by
0.1432 [0.1320, 0.1540] (unmasked 0.1030 [0.0941, 0.1114]), and all four computations agree<!-- src: results/test/read_1/tables.md:191-194 -->.
With French settings the gain held on 280 Austrian tiles: +0.1035 masked, 97.5% CI [0.0905, 0.1163]
(unmasked +0.0682)<!-- src: results/at/test/read_2/tables.md:21-22 -->. The same holds inside the
edge-detection family (C6 − E1 = 0.1738 masked in France)<!-- src: results/test/read_1/tables.md:231 -->.

**But the absolute level is low.** A6's masked object F1 is 0.2840 (unmasked 0.1988): only 6,508 of
28,888 scored French parcels were matched<!-- src: results/test/read_1/tables.md:5, 11 -->. The
method finds roughly half of the larger parcels (recall 0.4970 for 200–999 px, 0.4911 for 1,000 px
or more) and almost none of the smallest (0.0197 under 0.5 ha)<!-- src: results/test/read_1/tables.md:160 -->.

**The main failure is under-segmentation.** A6's US is 0.8051 and its count ratio 0.5866: it draws
too few segments, and its segments spill over several parcels<!-- src: results/test/read_1/tables.md:40 -->.
This was expected before any test: the separability check found that only about 60% of adjacent
parcel pairs differ by more than their internal noise even with six dates (41% with the single most
separable date, August)<!-- src: results/test/read_1/tables.md:32 -->. Neighbours that look the same all season cannot
be separated by greenness alone.

**Is it the season, or just averaging?** A6 beats the six-month average Amean by 0.1503, but Amean
does not beat A1 (−0.0071 masked, interval includes 0)<!-- src: results/test/read_1/tables.md:204-205 -->.
So the gain is not explained by noise averaging alone, but the test design leaves the question
formally "not resolved".

**The merge does the work.** Unmerged superpixels (FS) score almost nothing (A6 − FS = 0.2839), and
scikit-learn's Ward, given the same superpixels, is indistinguishable from ours (0.0011
[−0.0014, 0.0037]); indistinguishable does not mean equal<!-- src: results/test/read_1/tables.md:221, 228 -->.

**The edge baseline is a strong competitor.** In France, C6 scored higher on masked F1 (A6 − C6 =
−0.0210 [−0.0319, −0.0095]) while A6 scored higher unmasked (0.0186 [0.0103, 0.0270])<!-- src: results/test/read_1/tables.md:206 -->.
In Austria the masked difference was indistinguishable for both settings<!-- src: results/at/test/read_2/tables.md:47, 59 -->.
Which one "wins" depends on how undeclared land is scored.

**Labels bought little for A6.** Searched over the same grid, label-chosen settings beat the
label-free Espindola choice by 0.0158 masked and not at all unmasked (−0.0019 [−0.0069, 0.0028])<!-- src: results/test/read_1/tables.md:214 -->.
The silhouette and BIC rules for k-means and Gaussian mixtures chose the ends of their grids (k = 2
and k = 12) and scored poorly<!-- src: docs/worked-maths/worked-maths.md:377, 425; results/test/read_1/tables.md:22-23 -->.

**Easy fields prove the pipeline; they do not settle the problem.** French and Austrian parcels are
large, regular and well declared. Good numbers there validate the pipeline. The fragmented,
smallholder case is the real target, and every sign points the other way: XS recall 0.0197 in
France<!-- src: results/test/read_1/tables.md:160 -->, and on the most fragmented Slovenian stress
tiles French-frozen A6 recalled 1.3% of parcels under 0.5 ha (0.0127 [0.0054, 0.0215])<!-- src: docs/design/extension-AT-PK-design.md:1442-1444 -->.
The Punjab maps show where the method would be needed; they do not show that it works there.

---

## 13. Limitations and further improvements

### 13.1 Limitations

- **Easy fields only.** Large European parcels validate the pipeline, not the smallholder case. One
  season (2019), 10 m pixels.
- **Masked scoring is optimistic** (the unmasked value is always shown beside it).
- **Labels are farmer declarations**, not surveyed boundaries; 8.8% (8-connected) / 15.4%
  (4-connected) of parcel ids consist of several separate pieces<!-- src: results/test/read_1/tables.md:456 -->.
- **A1 is one NDVI value per pixel**, so A6 versus A1 tests dates of NDVI, not one full
  multispectral image against six<!-- src: results/test/read_1/tables.md:457 -->.
- **Settings sit on grid edges** (A6's $N$; C6's $\sigma_c$ and $q_{hi}$), so a wider search might
  change them.
- **Test tiles near validation tiles.** 26 of 269 French and 128 of 280 Austrian test tiles lie
  within 2,560 m of a validation tile; none overlaps one<!-- src: results/test/read_1/tables.md:413-414; results/at/test/read_2/tables.json extra_rows D-EXPOSURE -->.
- **Our own composites** (Punjab, large areas) only approximate the AI4Boundaries recipe, and the
  merge threshold's scale on them is not validated.
- **Tile seams.** Each 2.56 km tile is segmented separately, so fields are cut at tile edges in the
  large areas.

### 13.2 Further improvements (proposals, not done or tested)

Each item below is a **proposal**. None was run, and none is supported by a number on this page.

1. **Seamless large-area inference.** Segment a contiguous area as one image (or with overlapping
   tiles and a stitching rule) instead of per tile, so fields are no longer cut every 2.56 km.
2. **More dates.** Use a denser time series (more frequent composites, or a full year) instead
   of six monthly composites, so that short events such as harvest dates separate neighbours better.
3. **More bands.** Add short-wave infrared and red-edge bands, which respond to crop water and
   chlorophyll differently from NDVI, so that fields with the same greenness can still differ.
4. **Edge-aware features.** Combine A6's region merging with an edge signal (such as C6's edge votes)
   in the merge cost, since the two methods fail differently.
5. **Adaptive threshold.** Let $\tau$ depend on the region, the tile's texture or the expected field
   size, instead of one value for all tiles; under-segmentation suggests a fixed $\tau$ is too
   generous where fields are small.
6. **Finer imagery for small fields** [2]: metre-scale imagery would put many pixels across a
   single killa.
7. **A scored smallholder test.** Collect or borrow a small set of digitised Punjab field boundaries
   so the smallholder case can be scored, not only illustrated.
8. **Comparison with a learned model**, such as the published baselines of the Fields of The World
   benchmark [1], on the same tiles, to show how far a training-free method is from a trained one.
9. **Wider transfer tests.** Run the frozen settings on the other AI4Boundaries countries (Spain,
   Luxembourg, the Netherlands, Sweden, Slovenia) to see how far the French settings travel.

---

## 14. References

1. Kerner, H., Chaudhari, S., Ghosh, A., et al. (2025). Fields of The World: A machine learning
   benchmark dataset for global agricultural field boundary segmentation. *Proceedings of the AAAI
   Conference on Artificial Intelligence*, 39(27), 28151–28159. arXiv:2409.16252.<!-- src: docs/poster/references-verified.md item 11; short form as docs/poster/poster-content.md:828-830 -->
2. Wang, S., Waldner, F., Lobell, D. B. (2022). Unlocking large-scale crop field delineation in
   smallholder farming systems with transfer learning and weak supervision. *Remote Sensing*, 14(22),
   5738. doi:10.3390/rs14225738<!-- src: docs/poster/references-verified.md item 12 -->
3. d'Andrimont, R., Claverie, M., Kempeneers, P., et al. (2023). AI4Boundaries: an open AI-ready
   dataset to map field boundaries with Sentinel-2 and aerial photography. *Earth System Science
   Data*, 15, 317–329. doi:10.5194/essd-15-317-2023<!-- src: docs/poster/references-verified.md item 1 -->
4. Achanta, R., Shaji, A., Smith, K., et al. (2012). SLIC superpixels compared to state-of-the-art
   superpixel methods. *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 34(11),
   2274–2282. doi:10.1109/TPAMI.2012.120<!-- src: docs/poster/references-verified.md item 2 -->
5. Ward, J. H. (1963). Hierarchical grouping to optimize an objective function. *Journal of the
   American Statistical Association*, 58(301), 236–244.<!-- src: docs/poster/references-verified.md item 5 -->
6. Watkins, B., van Niekerk, A. (2019). Automating field boundary delineation with multi-temporal
   Sentinel-2 imagery. *Computers and Electronics in Agriculture*, 167, 105078.
   doi:10.1016/j.compag.2019.105078<!-- src: docs/poster/references-verified.md item 7 -->
7. Espindola, G. M., Câmara, G., Reis, I. A., et al. (2006). Parameter selection for region-growing
   image segmentation algorithms using spatial autocorrelation. *International Journal of Remote
   Sensing*, 27(14), 3035–3040. doi:10.1080/01431160600617194<!-- src: docs/poster/references-verified.md item 6 -->
8. Csurka, G., Larlus, D., Perronnin, F. (2013). What is a good evaluation measure for semantic
   segmentation? *Proceedings of the British Machine Vision Conference (BMVC 2013)*.<!-- src: docs/poster/references-verified.md item 9 -->
9. Persello, C., Tolpekin, V. A., Bergado, J. R., de By, R. A. (2019). Delineation of agricultural
   fields in smallholder farms from satellite images using fully convolutional networks and
   combinatorial grouping. *Remote Sensing of Environment*, 231, 111253.
   doi:10.1016/j.rse.2019.111253<!-- src: docs/poster/references-verified.md item 10 -->
10. Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal
    of Statistics*, 6(2), 65–70.<!-- src: docs/poster/references-verified.md item 13 -->

Data: AI4Boundaries (CC BY 4.0); contains modified Copernicus Sentinel-2 data (2019). Punjab and
large-area composites: contains modified Copernicus Sentinel-2 data (2019), accessed through Element
84 Earth Search (AWS Registry of Open Data)<!-- src: docs/worked-maths/worked-maths.md:7; docs/design/extension-AT-PK-design.md:1303-1304 -->.

---

## Figures (added to /method/; drawn from files under webapp/fieldmap/static/fieldmap/viz/method/)

Each figure has a title, a "How to read this" line and a "What it shows" line, as rendered. The numbers in the charts are
copied from the files named in the src comments; none is recomputed. Tile FR_49917 is a French validation tile used for its
image only; no reference parcel, mask or label is read for any figure.

Tile sentence carried by Figures 1 to 4: "Tile FR_49917 (French validation tile, image only, 2019). The tile and the pair of segments were picked by a fixed rule that reads no label (the clearest case among 37 tiles): an illustration, not a typical case."<!-- src: vizdata/method_figs.py (pair rule), viz/method/method.json pair_rule -->

**Figure 1. The pipeline on one tile.** How to read: "Every panel shows the same 1.28 km square of one tile at the same scale. The top row is the input: six greenness images, one per month. The bottom row follows the method: tiny superpixels, then merging of neighbours until the next merge would cost at least τ, then the final outlines." What it shows: "Two neighbouring segments, a and b, look alike in July (bottom row, true colour) but differ in March and April (top row). The six-month method draws a border between them. Whether that border is a real field edge is not checked here: no label was read to make this figure. Tile FR_49917 has no declared parcels, so its borders cannot be checked against labels."<!-- src: method.json counts (A6 88, superpixels 16322), merge.tau 0.6812920690579608 -->

**Figure 2. Two neighbours, one month alike, a season apart.** In July the two neighbours are almost equally green (0.854 and 0.865); in March 0.84 against 0.52<!-- src: method.json pair.a.mean, pair.b.mean (July index 4, March index 0) -->. The 60% figure is the C1 caveat number already in Section 12<!-- src: Section 12 / Table 'gate caveat C1' -->. Tile FR_49917 has no declared parcels, so its borders cannot be checked against labels.

**Figure 3. The Ward merge curve and the stop.** Last merge made 0.6715, next 0.6899; 88 segments; a merge is cheaper than the one before it 1,852 times over the whole log<!-- src: method.json merge.cost_last_done, cost_first_not_done, segments_at_stop, n_decreases -->. Figure 3b (Section 6.3): K = 2,583 merges, stop at 2,503, 81 segments<!-- src: docs/worked-maths/values.json d.intermediates (K, k_tau); method.json merge_worked -->.

**Figure 1b. Step through the six months, with or without the outlines** (interactive; Section 5 after Figure 1) How to read: "Move the slider, or press Play, to go from March to August 2019. Every picture is the greenness (NDVI) of the same 1.28 km square. Tick "Show A6 outlines" to draw the final borders of the six-month method on top of whichever month is on screen." What it shows: "The fields change colour at different times of the season, so a border that is faint in one month can stand out in another. The outlines (88 segments on the whole tile, 38 of them at least partly in this square) come from all six months together, not from the month on screen. This is the same tile and square as Figure 1. French validation tile FR_49917, image only, picked by a fixed rule that reads no label: an illustration, not a typical case. No label was read to make this figure."<!-- src: interactive.json month.overlay_segments_on_tile 88, month.overlay_segments_on_crop 38 (segments touching the crop); method.json crop -->

**Figure 1c. Where edges come from: how different each pixel is from its neighbours** (interactive; Section 5) How to read: "Each pixel is coloured by the largest difference between it and any of its four neighbours, in NDVI units: dark means alike, bright means very different. The left picture uses all six months together (for six months, the root of the average squared monthly difference); the right picture uses the one month, or all six, chosen with the slider. Both use one colour scale, clipped at 0.227, the 99th percentile of the six-month picture over the whole tile." What it shows: "Where edges between fields can come from. Over the square, the typical pixel (median) differs from its neighbours by 0.040 with six months, and by between 0.017 (June) and 0.051 (April) with one month. The strongest tenth (90th percentile) is 0.117 with six months and between 0.105 (June) and 0.155 (March) with one month. A single month can look stronger than the six-month picture because the six-month value is a root mean square over the months: an edge that shows in only one month is diluted by exactly √6 (about 2.4) when only that month differs, while an edge that shows in several months stays strong. So the six-month picture shows the edges of every month at once, each somewhat fainter, whereas one month shows its own edges brightly but misses edges that appear only in other months. This is not what the merge decides: Ward's cost uses the average colour and the size of whole regions (Section 6.3), not these pixel-to-pixel differences, so a bright line here is not always a border in the result. French validation tile FR_49917, image only, picked by a fixed rule that reads no label: an illustration, not a typical case. No label was read to make this figure."<!-- src: interactive.json boundary.clip 0.22714; boundary.maps[].median, p90 (six 0.04001/0.11659; Jun median 0.0166, p90 0.10523; Apr median 0.05094; Mar p90 0.15542); July live value 0.0215 prints as 0.021; the sqrt(6) dilution follows from the feature scaling in src/fieldseg/features.py (six months divided by sqrt 6) -->

**Figure 3c. Move the merge threshold τ** (interactive; Section 5, right after Figure 3) How to read: "The picture is the 1.28 km square in July true colour with white borders between segments. Slide left for a smaller τ (the merge stops earlier, so more and smaller segments) and right for a larger τ (more merging, fewer and larger segments). The slider starts at the frozen value τ = 0.6813, marked by the tick. The small chart beside the picture plots every slider position (τ against segments on the tile, both on log scales) and highlights the current one. Once you move the slider, a purple marker on the merge curve of Figure 3 above shows the same τ and segment count." What it shows: "From τ = 0.02, with 1,271 segments on the tile (0.5 ha each on average), to τ = 16, with 6 segments (109 ha each). The superpixel stage (Figure 1, step 1) is not a slider frame. At the frozen τ the tile has 88 segments of 7.4 ha on average, 38 of them at least partly in this square. Mean size is the tile area (655 ha) divided by the number of segments. Only τ, counts and sizes are shown: no quality score is given at any τ. The frozen τ was chosen on validation. French validation tile FR_49917, image only, picked by a fixed rule that reads no label: an illustration, not a typical case. No label was read to make this figure."<!-- src: interactive.json threshold.levels[0] (tau 0.02, tile_segments 1271, mean_ha 0.51563), levels[13] (tau 16, 6, 109.22667), levels[7] frozen (tau 0.6812920690579608, 88, 7.44727, crop_segments 38 = segments touching the crop); threshold.tile_px 256x256 x pixel_ha 0.01 = 655.36 ha -->

**Figure 4. One month against six months on the same tile.** A1 95 segments, A6 88, C6 210<!-- src: method.json counts; equal to Layer.n_features of val/FR_49917/pred_A1|A6|C6.geojson -->. No score is shown. Tile FR_49917 has no declared parcels, so its borders cannot be checked against labels.

**Figure 5. Object F1 per method, France test** (badge: France test split, read once). Values are those of Table 2 (A6 0.2840 / 0.1988, A1 0.1408 / 0.0958, C6 0.3050 / 0.1802, masked / unmasked)<!-- src: results/test/read_1/tables.json T1.arms[arm].F1_masked / F1_unmasked -->. Text: "No method's F1 exceeds 0.31" (largest point value 0.3050)<!-- src: same -->.

**Figure 6. The gain of six months over one month** (badge: test splits, each read once). France 95% CI: +0.1432 masked, +0.1030 unmasked; Austria 97.5% CI: +0.1035 / +0.0682 (French settings), +0.0846 / +0.0592 (Austrian settings)<!-- src: results/test/read_1/tables.json h1_four; results/at/test/read_2/tables.json stats["H-T"], stats["H-L"] components 1-4, ci975 -->.

**Figure 7. Recall by parcel size, France test** (badge: France test split, read once). Values are those of Table 6<!-- src: tables.json T5.arms[arm].recall_XS..L, T5.n_b -->.

**Figure 8. From tiles in the split to tiles scored.** France test 299, 296, 269; France validation 281, 269, 255; Austria test 319, 280. No Austrian validation count is shown<!-- src: Section 3.2 table; tables.json test_exclusions; results/at/test/read_2/summary.json n_scored, n_empty, chip_rule_and_load_exclusions -->.
