<!--
CHANGELOG
rev 1 (2026-12-07), after the first render overflowed A0 at the floor sizes (column 3 by 74 mm,
column 4 by 201 mm; columns 1-2 fit). Ruling from the project lead: keep Fig. 4, cut text in
columns 3-4. Changes, all in columns 3-4; no kept number or verbatim sentence was altered:
- Section 8: verbatim readings cut to P-T-S, P-L-S, B-T-IND (each with its unmasked value);
  B-L-IND, X9-IMP, RD-T-5/RD-L-5 and the X7/X8 pointer replaced by one line pointing to Fig. 5
  and READINGS-AT.md; the read-1 crash note and the D-TRANSFER "Level" line dropped; the
  B-T-NOTE/B-L-NOTE text moved to one Notes item on search budgets.
- Section 7: H1 and the edge-baseline negative result kept verbatim; the other paragraphs turned
  into bullets; clustering comparisons and "what labels bought" cut to 60 words or fewer each;
  Holm-family caption moved to Notes (11 pt); the "no bootstrap replicate crossed 0" and Holm
  p = 0.0788 phrases dropped from the Season bullet.
- Table 1: TP, FP masked and FN columns dropped (A6's counts stay in Section 6.8 and Tile 3).
  Tables 2 and 3: Amean row dropped (Table 1 keeps Amean).
- Sections 9, 10, 11 condensed into short bullets. The Section 10 bullet on re-tuning dropped
  (the D-LT numbers stay in Section 8).
- Fig. 7 width 75% -> 60% of column (minimum 100 mm); Fig. 5 height 200 -> 180 mm.
- Fig. 5 and Fig. 7 captions (not verbatim sources) shortened; same facts.
rev 2 (2026-12-07): reference placeholders replaced from docs/poster/references-verified.md
(Section 8 of this spec); open item O4 updated.
rev 3 (2026-12-07): entry 7 = the CEWS paper only (CEA 167, 105078, with title); CEA 158 paper
dropped; O4 closed.
-->

<!--
STATUS: final content and layout spec for the CSE-845 poster, written 2026-12-07.
TITLE IS PROVISIONAL: Fatimah has not confirmed it. Do not print without her word.
Renderer: an implementer turns this file into one A0 portrait HTML/CSS page and prints it to PDF.
The renderer makes NO content decision. Every sentence, number, caption and table cell below is final.
If something cannot be rendered as specified, stop and report; do not rewrite.

SOURCE COMMENTS: every number carries an HTML comment `src:` naming its file and line or JSON key.
Where several numbers in one sentence or one table row come from the same line, one comment follows
the group. These comments are for checking; they are NOT printed.

ROUNDING: no number is rounded differently from its source. Scores keep the 4 decimals of
tables.md; worked-maths values keep the 6 significant figures of worked-maths.md. The only
rounded figures ("2%", "1%", "0.405 ha", "about 40 pixels", "at most 1.4%") sit inside fixed
captions that are copied verbatim.

NEVER-USE LIST (integrity rule; the renderer must not open or quote these): /tmp/drv_full,
/tmp/drv_dry, /tmp/drv_dry2, results/review-week/correctness/floors_check.log, results/dryrun/,
/tmp/g5_*.out, /tmp/g6_select.log, anything under ../sealed/, results/test/read_1/ref_rasters/,
results/at/test/read_2/ref_rasters/, data/raw/ai4boundaries/masks/, results/at/val/,
results/at/rehearsal/, every results/figures/full/val-*.png and everything under
results/figures/full/frozen-v1/ and frozen-v2/, the "Validation to test drop" table of
results/test/read_1/tables.md, the D-VALTEST line of results/at/test/read_2/tables.md, and any
"selection number" in docs/worklog.md. Validation numbers are selection numbers, never results.
docs/explainer/ pages are synthetic and are never used as data figures.
-->

# Poster content and layout spec (A0 portrait, four columns)

Course: CSE-845 Applied Machine Learning, NUST SINES. Sample style: `docs/course/sample-poster-2026-12-02.jpeg`
(navy header band, abstract box, four key-number tiles, numbered sections with alternating teal and
purple header bars, dense four-column text, navy footer).

---

## 0. Rules for the renderer

### 0.1 Page and grid
- Page: A0 portrait, 841 × 1189 mm, white background, outer margin 15 mm.
- Vertical order, full width: header band (target 105 mm) → abstract box (target 45 mm) →
  key-number strip (target 55 mm) → main area → footer band (20 mm). Gaps between bands: 6 mm.
- Main area: four columns of equal width, gutter 12 mm (column width about 193 mm).
- Columns 1 and 2 are independent top-to-bottom flows.
- Columns 3 and 4 start with one spanning block (the Section 7 header bar and Fig. 4, centred,
  300 mm wide). Below it, columns 3 and 4 are independent flows.
- Block order inside each flow is fixed by Section 1 of this spec. To balance column heights, a
  block may move to the top or bottom of the neighbouring column only if section order is kept
  (for example, the last block of column 3 may become the first block of column 4). Nothing else
  moves.

### 0.2 Type and colour
- Font: one sans-serif family throughout (for example Source Sans 3 or Inter, embedded in the PDF).
- Sizes at A0: title 72 pt bold caps; subtitle 30 pt; names line 30 pt bold (gold, as in the
  sample); programme/supervisor/department lines 24 pt; section header bars 26 pt bold white; body
  15 pt; display equations 15 pt; table text 12 pt; figure captions 12.5 pt; boxed verbatim
  captions, footnotes and references 11 pt; key-number tile big number 54 pt bold, tile text 13 pt.
- Colours: navy #1B2A4A (header, footer, workflow boxes, masked markers); teal #1F7A7A and purple
  #5B3F8C (section bars alternate: odd sections teal, even sections purple); light grey #F2F4F7
  for the abstract box, tile backgrounds and the C1 and Notes boxes; table header rows navy with
  white text.
- Equations: render LaTeX with KaTeX (`$...$` inline, `$$...$$` display), as written below.

### 0.3 Overflow procedure (deterministic; never cut text)
1. If any column overflows, reduce every font size by the same factor in 0.5 pt steps on body
   (all other sizes scale proportionally), down to a floor of body 13 pt.
2. If it still overflows, shrink figures in this order, each to its stated minimum width: Fig. 1
   (min 110 mm), Fig. 7 (min 100 mm), Fig. 6 (min 150 mm), Fig. 4 (min 260 mm), Fig. 2 (min
   170 mm).
3. If it still overflows, stop and report the overflow in mm per column. Do not delete or
   shorten any text.

### 0.4 Wording locks (do not "fix" these)
- A1 is always "the single month selected on validation (July)" (Austria local: April). Never
  "the best single date". The C1 box says "best single date (August)": that refers to the Phase 0
  gate, not to A1, and is printed verbatim.
- Never print "< 0.0001" or "p = 0.0000". Where a p-value is 0 in the source, print "no bootstrap
  replicate crossed 0 (B = 10,000)".
- "Indistinguishable" / "not distinguishable" never means equal.
- C6 is a "CEWS-inspired re-implementation", never "CEWS".
- A6-px always carries "(pixel-level Ward, designed after the French test read)" at its first
  mention in a section.
- The word "phenology" does not appear anywhere on the poster.
- Every masked score is printed with its unmasked value beside it.
- Marker symbols: † = marker footnote (C6 and every arm built on its marker step: C6x, B);
  § = GMM footnote; ‡ = label-free caption; C1 = the boxed gate caveat. Each marker refers to the
  Notes box (column 4), except C1, which refers to the C1 box.

---

## 1. Layout map

```
+--------------------------------------------------------------------------------------+
| HEADER (navy): [logo L]  TITLE / subtitle / names / programme / supervisor / dept  [logo R] |
+--------------------------------------------------------------------------------------+
| ABSTRACT (full width, grey box)                                                       |
+--------------------------------------------------------------------------------------+
| TILE 1 | TILE 2 | TILE 3 | TILE 4                      (key-number strip)            |
+---------------------+---------------------+------------------------------------------+
| COL 1               | COL 2               | 7 RESULTS: FRANCE TEST (bar spans 3-4)   |
| 1 Introduction      | 5 Implementation    | Fig. 4 F6 panels (300 mm, spans 3-4)     |
| 2 Objectives        |   Table C topics    +--------------------+---------------------+
| 3 Dataset           | 6 Mathematics with  | COL 3              | COL 4               |
|   Table D           |   real values       | 7 text             | 9 Discussion        |
|   Fig. 1 coverage   |   6.1 NDVI          |   Table 1 (field)  |   Fig. 7 stress     |
| 4 Methodology       |   6.2 SLIC=k-means  |   Table 2 (pixel)  | 10 Conclusions and  |
|   Fig. 2 workflow   |   6.3 Ward + Fig. 3 |   Table 3 (bins)   |   applications      |
|   Table M arms      |   6.4 k-means       |   C1 box           |   Fig. 6 Punjab     |
|   selection text    |   6.5 GMM/EM, BIC   | 8 Austria          | 11 Limitations,     |
|                     |   6.6 silhouette    |   Fig. 5 forest    |   future work       |
|                     |   6.7 Espindola     |   AT caption block | Notes box (†, §, ‡) |
|                     |   6.8 evaluation    |                    | References          |
+---------------------+---------------------+--------------------+---------------------+
| FOOTER (navy): date · event · CSE-845 Applied Machine Learning · NUST SINES · class   |
+--------------------------------------------------------------------------------------+
```

---

## 2. Header band (navy, full width)

- Left: logos/nust-igis-logo.png (NUST, IGIS SCEE)
- Right: logos/nust-igis-logo.png (same)
- Title (bold caps, white):
  **Spatiotemporal Superpixel Clustering for Agricultural Field Boundary Delineation from
  Multi-Temporal Satellite Imagery** *(provisional; see top comment)*
- Subtitle (white, one line):
  SLIC superpixels (spatially constrained k-means) merged by neighbour-only Ward clustering of six
  monthly NDVI values; no model trained; each test split scored once
- Names line (gold): Submitted by: Fatimah Zaheer · Reg. no. 537812
- Line: Subject: Applied Machine Learning
- Line (bold): Submitted to: Dr. Hammad Gilani
- Line: National University of Sciences and Technology (NUST)

---

## 3. Abstract (full-width grey box; 128 words)

**ABSTRACT.** Field boundaries underpin crop-type mapping and yield estimation [1], yet labelled
boundary data are missing for most of the world [11]. We ask whether a season of satellite images
separates neighbouring fields better than one image, with no model trained. Each 2.56 km
Sentinel-2 chip (AI4Boundaries, 2019) gives every pixel a six-value NDVI curve; SLIC
(spatially constrained k-means) forms superpixels, and neighbour-only Ward clustering merges them
until the Ward cost reaches a threshold τ. Three settings were tuned on French validation chips,
and each test split was scored once. On 269 French test chips, six dates beat the single month
selected on validation (July): ΔF1 = 0.1432, 95% CI [0.1320, 0.1540] (unmasked 0.1030 [0.0941,
0.1114])<!-- src: results/test/read_1/READINGS.md:48-50 (R1.3); tables.md:191-192 -->. With
French settings, the gain held on 280 Austrian test chips<!-- src: results/at/test/read_2/tables.md:3 (P-T-S); summary.json n_scored -->.
A CEWS-inspired edge baseline scored higher on masked French F1, and parcels under 0.5 ha were
almost never recovered.

---

## 4. Key-number strip (four tiles, equal width, grey background, navy big number)

Under the strip, right-aligned, 11 pt: "Tiles 1–4 are field-level (object) numbers; gate caveat C1
applies (C1 box, column 3)."

**Tile 1**
- Big number: **+0.1432**<!-- src: results/test/read_1/tables.md:191 (T4 tile_masked); tables.json h1_four.tile_masked.point -->
- Line 1 (bold): Six dates vs one month, France test
- Line 2: ΔF1 = F1(A6) − F1(A1), A1 = the single month selected on validation (July); object F1
  at IoU > 0.5, masked; 95% CI [0.1320, 0.1540]; unmasked +0.1030 [0.0941, 0.1114]; n = 269
  chips. H1 verdict: SUPPORTED.<!-- src: results/test/read_1/tables.md:191-196 -->

**Tile 2**
- Big number: **+0.1035**<!-- src: results/at/test/read_2/tables.md:21 (freeze T, masked, tile) -->
- Line 1 (bold): Same contrast in Austria, French settings
- Line 2: Austrian test, parameters frozen on French validation; masked, 97.5% CI [0.0905,
  0.1163] (Bonferroni over two primaries); unmasked +0.0682 [0.0577, 0.0787]; n = 280 chips.
  Verdict: SUPPORTED.<!-- src: results/at/test/read_2/tables.md:21-22; summary.json n_scored -->

**Tile 3**
- Big number: **0.2840**<!-- src: results/test/read_1/tables.md:11 (T1 A6 F1 masked) -->
- Line 1 (bold): Object F1 of A6, France test
- Line 2: Masked, 95% CI [0.2676, 0.3002]; unmasked 0.1988 [0.1846, 0.2122]. A segment counts only
  if it overlaps a reference parcel with IoU > 0.5: 6,508 of 28,888 scored parcels matched
  (TP = 6,508, FN = 22,380).<!-- src: results/test/read_1/tables.md:11 (TP 6508, FN 22380); tables.md:5 (n scored reference parcels = 28888) -->

**Tile 4**
- Big number: **0.0197**<!-- src: results/test/read_1/tables.md:160 (T5 A6 XS) -->
- Line 1 (bold): Recall of parcels under 0.5 ha, France test
- Line 2: A6, XS bin (< 50 px); 95% CI [0.0155, 0.0239]; n = 10,072 parcels. Almost none of the
  smallest parcels are recovered: easy, large French parcels validate the pipeline only.<!-- src: results/test/read_1/tables.md:158,160,181 -->

---

## 5. Sections

### COLUMN 1

#### Section 1 — Introduction and problem (teal bar; 140 words)

Field boundaries are the unit of crop-type mapping and yield estimation [1]. Boundary label sets
are expensive to collect and do not exist for most of the world [11, 12], and supervised networks
need them. This project asks a narrower question that clustering can answer.

**The idea.** One image often cannot show the border between two fields, but neighbouring fields
often change differently over a season. So we cluster each pixel's six-month NDVI curve in space
and time, with no trained model, and test one thing: do six dates beat one, with everything else
held fixed?

**The honest limit.** Scoring needs reference parcels, so the test runs on large, clean European
parcels. These prove the pipeline; they do not settle the small-field problem, which we show
separately (Tile 4, Figs. 6 and 7).

#### Section 2 — Research objectives (purple bar; 92 words, bullets)

- Build a training-free clustering pipeline: SLIC superpixels (spatially constrained k-means) merged
  by neighbour-only Ward linkage on six monthly NDVI values.
- Test one pre-registered hypothesis, H1: with method, selection rule and scoring fixed, six dates
  delineate fields better than the single month selected on validation.
- Compare with per-pixel k-means and Gaussian mixtures, a CEWS-inspired edge baseline,
  scikit-learn's Ward, and two floors.
- Measure what labels buy: re-select settings by label-free criteria (Espindola score, silhouette,
  BIC).
- Show every formula with real values from one chip.
- Test transfer to Austria; illustrate unlabelled Punjab tiles.

#### Section 3 — Authentic dataset and its source (teal bar; 112 words + Table D + Fig. 1)

**AI4Boundaries** [1] (d'Andrimont et al., ESSD 2023; licence CC BY 4.0; contains modified
Copernicus Sentinel data 2019)<!-- src: research note 01:70-71; docs/worked-maths/worked-maths.md:7 -->
is an open dataset of Sentinel-2 monthly composites with farmer-declared parcel references
(GSAA) in seven European regions<!-- src: research note 01:8 ("all 7 regions") -->; official split 5,319 train / 1,140 validation / 1,139 test
(7,598 chips)<!-- src: research note 01:41 -->. Each chip is 256 × 256
pixels at 10 m (2.56 × 2.56 km, EPSG:3035) with six monthly steps, 1 March to 1 August 2019,
bands B2, B3, B4, B8 (reflectance × 10,000)<!-- src: docs/worked-maths/worked-maths.md:7 -->. The
dataset authors built the composites with a cloud mask, Hampel filtering, interpolation,
Savitzky–Golay smoothing and a monthly median. We recompute NDVI from B4 and B8; reference masks
are never an input. No chip is used for training; the Slovenian stress chips (Fig. 7) come from
the train split.<!-- src: docs/design/build-spec-full.md:197-199 (stress set = SI train, never used for selection) -->

**Table D. Chips used** (12 pt; header row navy)

| | France | Austria |
|---|---|---|
| Validation chips (selection only) | 269 label-free; 255 scored<!-- src: docs/worklog.md:165 (G2 chip sets; configs/chipsets.json: LF 269, scored 255) --> | 305 in split<!-- src: docs/design/extension-AT-PK-design.md:31 (Section 0, item 1) --> |
| Test chips in split | 296<!-- src: docs/worklog.md:144 (TEST READ 1 (G8): "296 chips") --> | 319<!-- src: docs/design/extension-AT-PK-design.md:33 (Section 0, item 2) --> |
| Test chips scored | 269<!-- src: results/test/read_1/tables.md:5 --> | 280<!-- src: results/at/test/read_2/summary.json n_scored --> |
| Excluded from test, same for every arm | 12 empty, 1 failed a mask guard, 14 by the image-only chip rule<!-- src: results/test/read_1/tables.md:418-420 (Test exclusions) --> | 7 empty, 32 by the image-only chip rule<!-- src: results/at/test/read_2/summary.json n_empty, chip_rule_and_load_exclusions (32 keys) --> |
| Scored reference parcels (test) | 28,888 (9,114 frame-touching excluded)<!-- src: results/test/read_1/tables.md:5 --> | not tabulated in the Austrian read |

**Fig. 1** — `results/figures/ext/fr-coverage.png`, unmodified, 70% of column width, centred.
Caption (12.5 pt, verbatim from `results/figures/ext/fr-coverage-caption.txt`, prefixed "Fig. 1."):

> Fig. 1. Where the French numbers come from: 551 Sentinel-2 tiles of 2.56 × 2.56 km (269
> validation and 282 test tiles that passed the image-only chip rule), at most 1.4% of France's
> farmland. They are the AI4Boundaries sample, whose split into validation and test is random;
> results describe these tiles. Arithmetic: 551 × 6.5536 km² = 3,611.0 km²; France's utilised
> agricultural area is about 26.7 Mha (267,000 km², 2020 agricultural census, provisional), so the
> tiles cover at most 1.35%, written "at most 1.4%" ("at most" because the tiles also contain
> forest, towns and water).<!-- src: results/figures/ext/fr-coverage-caption.txt (whole file) -->

#### Section 4 — Methodology and workflow (purple bar; 92 words + Fig. 2 + Table M + 72 words)

**Fig. 2** — new schematic N1 (spec in Section 7.2), full column width. Caption (12.5 pt):
"Fig. 2. Workflow of the designated method A6 and how every arm is selected and scored. Schematic;
no data."

Every arm splits the whole chip into segments; none decides which segments are fields. **A6**, the
designated method, runs SLIC on the six-value NDVI feature, builds a graph of neighbouring
superpixels, logs every Ward merge from many regions down to one, and replays the log up to the
first merge whose cost reaches τ. **A1** runs the same code on the single month selected on
validation (July); **Amean** on the six-month mean. Each comparator isolates one change.

**Table M. Arms** (12 pt)

| Arm | What it is | Free settings |
|---|---|---|
| A6 | SLIC + neighbour-only Ward on 6 NDVI dates | N, m₀, τ |
| A1 | same code, one date | month, N, m₀, τ |
| Amean | same code, six-date mean NDVI | N, m₀, τ |
| C6† | CEWS-inspired re-implementation [7]: per-date edge votes + watershed (label-dependent step omitted) | σ_c, q_hi, σ_g, k |
| KM, GMM§ | per-pixel k-means / Gaussian mixture (EM), no spatial term, then connected components | k, minimum mapping unit a |
| SKW | scikit-learn AgglomerativeClustering (Ward, connectivity) on A6's superpixel means, count-matched to A6 | none |
| B† | boundary-first: temporal dissimilarity surface + watershed, no SLIC | σ_g, k |
| FG, FS | floors: regular grid with A6's segment count; A6's superpixels unmerged | none |
| A6-LF‡, KM-LF‡, GMM-LF‡§ | settings by a rule that reads no mask: Espindola score, silhouette, BIC | as parent |
| A6-px | pixel-level Ward (no SLIC), designed after the French test read; scored on Austrian test only | τ |
<!-- src: docs/design/build-spec-full.md:310-330 (6.0 master table); docs/design/extension-AT-PK-design.md:1104-1123 (7.1 A6-px) -->

**Selection and integrity.** Settings were chosen by object F1 on the 255 scored French validation
chips, with one logged grid extension, then frozen<!-- src: docs/worklog.md:165; docs/design/build-spec-full.md:1039, :1158 (10.4, 10.5) -->.
Validation scores are selection numbers and are never presented as results. Each test split was
scored once, after a written go. Hypotheses and decision rules were fixed before each read; the
Austrian result sentences were generated by the read script, and the French ones use
pre-registered wording where it exists. Every read of a label is logged.<!-- src: results/test/read_1/READINGS.md open issue (c); results/at/test/read_2/READINGS-AT.md:1-6 -->

### COLUMN 2

#### Section 5 — ML implementation (teal bar; 86 words + Table C)

Own Python implementation on CPU only; no GPU and nothing trained. Libraries: numpy 1.24.3, scipy
1.11.1, scikit-image 0.20.0 (`slic`, region adjacency graph, `merge_hierarchical`), scikit-learn
1.3.0 (`KMeans`, `GaussianMixture`, `AgglomerativeClustering`, `silhouette_samples`), xarray
2024.6.0<!-- src: docs/worked-maths/values.json meta.runtime -->. Our own code supplies the Ward-increment
weight function on the graph, the merge log and its replay over τ, the label-free selection rules
and the whole evaluation harness. 383 unit tests pass<!-- src: docs/worklog.md:8 (correctness audit 2026-12-04: "main suite 383 passed") -->,
and 98 hand-computed checks reproduce the pipeline's own outputs (Section 6)<!-- src: docs/worked-maths/worked-maths.md:598 -->.

**Table C. Course clustering topics in this project** (12 pt)

| Course topic | Where it is used |
|---|---|
| k-means (Lloyd) | SLIC = k-means on (row, column, 6 NDVI values) in a local window; KM arm |
| Hierarchical clustering, Ward linkage | A6 merge on the superpixel graph; SKW (scikit-learn Ward); A6-px |
| Silhouette | label-free choice of k for KM-LF |
| Gaussian mixture, EM, maximum likelihood, BIC | GMM arm; BIC chooses k for GMM-LF |
| Feature scaling | one NDVI unit on all dates; 1/√6 divisor; SLIC's internal min-max rescale; no z-scoring, which would inflate the low-variance March date |
| Statistical evaluation | paired bootstrap CIs; Holm correction |
<!-- src: research note 07:160-175; docs/design/build-spec-full.md:241-251 (feature, no z-scoring) -->

#### Section 6 — Mathematical expressions with real values (purple bar)

Notice line (11 pt, italic, directly under the bar): "Worked on chip FR_69573 of the French
validation split, chosen by a seeded rule, with frozen parameters. These values illustrate the
formulas; no score is shown, and validation numbers are never results. Each hand value equals the
pipeline's own output (98 of 98 checks pass)."<!-- src: docs/worked-maths/worked-maths.md:3, 598 -->

**6.1 NDVI and the feature vector.** For pixel P₁ (row 232, column 79), 1 March 2019:

$$\mathrm{NDVI}_t=\frac{B8_t-B4_t}{B8_t+B4_t},\qquad \mathrm{NDVI}_1=\frac{1961.5-621.75}{1961.5+621.75}=0.51863$$
<!-- src: docs/worked-maths/worked-maths.md:36,43 -->

$$x=\tfrac{1}{\sqrt6}(\mathrm{NDVI}_1,\dots,\mathrm{NDVI}_6),\qquad x(P_1)=(0.21173,\ 0.214781,\ 0.226099,\ 0.216124,\ 0.210379,\ 0.208396)$$
<!-- src: docs/worked-maths/worked-maths.md:45 -->

The 1/√6 makes a squared distance the mean squared NDVI difference: ‖x(P₁) − x(P₂)‖² = 0.0564564.<!-- src: docs/worked-maths/worked-maths.md:81 -->

**6.2 SLIC superpixels = k-means in space and NDVI** [2, 3]. Each pixel joins the nearest centre
within ±2S, by

$$D(p,k)=\frac{\lVert f(p)-\mu_k\rVert^2}{m_0^2}+\frac{(y_p-y_k)^2+(x_p-x_k)^2}{S^2},\qquad S=\mathrm{round}\sqrt{HW/N}$$
<!-- src: docs/worked-maths/worked-maths.md:99 -->

With N = 3000, m₀ = 0.16: S = round(4.6739) = 5, 2,601 seeds<!-- src: worked-maths.md:97 -->. For
P₁, the best of 16 candidate centres is centre 2362:

$$D=\frac{(-0.461538)^2+1.65385^2}{5^2}+0.0376634=0.117929+0.0376634=0.155592$$
<!-- src: docs/worked-maths/worked-maths.md:105-115 -->

(runner-up, centre 2363: D = 0.551614)<!-- src: worked-maths.md:110 -->. Update step (k-means mean):
C_k = (1/n_k) Σ (y, x, I); n_k = 26, Σy = 6044, Σx = 2011 → (y, x) = (232.462, 77.3462)<!-- src: worked-maths.md:167-169 -->.
After 10 iterations: 2,601 raw segments → 2,584 superpixels.<!-- src: worked-maths.md:117 -->

**6.3 Ward merge = hierarchical clustering on the superpixel graph** [4, 5]. Every pair of
neighbouring regions a, b carries the Ward increment

$$\Delta(a,b)=\frac{n_an_b}{n_a+n_b}\lVert\mu_a-\mu_b\rVert^2=\mathrm{WCSS}(a\cup b)-\mathrm{WCSS}(a)-\mathrm{WCSS}(b)$$
<!-- src: docs/worked-maths/worked-maths.md:223 -->

The cheapest pair merges first; the log is replayed up to the first merge with Δ ≥ τ (τ = 1):

$$\text{merge 2502: }\ \Delta=\frac{1038\cdot18}{1056}\cdot0.0563174=0.996434<\tau\ \Rightarrow\ \text{merged}$$
<!-- src: docs/worked-maths/worked-maths.md:229-233; values.json d.intermediates.merge_prev -->

$$\text{merge 2503: }\ \Delta=\frac{2046\cdot48}{2094}\cdot0.0216143=1.0137\ \ge\tau\ \Rightarrow\ \text{stop}$$
<!-- src: docs/worked-maths/worked-maths.md:241-245; values.json d.intermediates.merge_stop -->

Check from pixels: 4.46399137 − 3.32593705 − 0.141620629 = 0.996434. Segments: 2,584 − 2,503 =
81. (Frozen A6: N = 12,000, τ = 0.681292 → 16,327 superpixels → 115 segments.)<!-- src: docs/worked-maths/worked-maths.md:225,237,253-256 -->

**Fig. 3** — new figure N3 (spec in Section 7.2), full column width. Caption (12.5 pt):
"Fig. 3. The two merges above, as mean NDVI curves (√6·μ) of the regions. Left: applied (Δ < τ).
Right: the first merge with Δ ≥ τ, where the replay stops; the two curves cross between 1 May and
1 June. Δ grows with region size: the stopping pair differs less (‖μa − μb‖² = 0.0216143 against
0.0563174) but is larger. Chip FR_69573, validation split; illustration, no score."<!-- src: docs/worked-maths/values.json d.intermediates.merge_prev.dist2, merge_stop.dist2, ndvi_a, ndvi_b -->

**6.4 k-means on pixels (KM-LF, k = 2)** [4].

$$j^*(x)=\arg\min_j\lVert x-c_j\rVert^2,\qquad c_j\leftarrow\frac{1}{n_j}\sum_{x\in C_j}x$$

P₁: ‖x − c₁‖² = 0.0452255, ‖x − c₂‖² = 0.00137472 → cluster 2.<!-- src: worked-maths.md:191-195 -->
Centre update: n₂ = 13,008, Σx = (2823.05, 2695.38, 2609.66, 2611.78, 2516.95, 2562.11) → μ₂ =
(0.217024, 0.20721, 0.20062, 0.200782, 0.193492, 0.196964). Inertia Σᵢ minⱼ ‖xᵢ − cⱼ‖² = 418.619.<!-- src: worked-maths.md:201,205 -->

**6.5 Gaussian mixture by EM, and BIC (GMM-LF, k = 12)** [4]. E-step responsibility:

$$\gamma_j(x)=\frac{\pi_j\,\mathcal N(x\mid\mu_j,\Sigma_j)}{\sum_l\pi_l\,\mathcal N(x\mid\mu_l,\Sigma_l)}$$

P₁ (EM converged in 31 iterations): γ₈ = 0.55074, γ₇ = 0.254803, γ₁₁ = 0.175626, γ₂ = 0.016741;
ln p(x) = 15.727 + ln 1.81574 = 16.3235.<!-- src: worked-maths.md:302-319 -->

$$\mathrm{BIC}=-2\ln\hat L+p\ln n,\quad p=28k-1,\quad n=65536,\ \ln n=11.090355$$
<!-- src: worked-maths.md:359-361 -->

k = 2: −2(1093260.021) + 55·11.090355 = −2185910.07; k = 12: −2(1150500.716) + 335·11.090355 =
−2297286.16.<!-- src: worked-maths.md:369,373 --> Summed over the 269 label-free chips, BIC is
lowest at k = 12, the edge of the grid (flagged edge-limited).<!-- src: worked-maths.md:377 -->

**6.6 Silhouette (KM-LF).**

$$s(i)=\frac{b(i)-a(i)}{\max\{a(i),b(i)\}}$$

P₁: a = 100.66331/993 = 0.10137292, b = 0.21714524 → s = 0.533156; chip mean s̄ = 0.599283.
Averaged over the 269 label-free chips, the mean silhouette is highest at k = 2 (0.509753), the
lowest k of the grid (flagged edge-limited).<!-- src: worked-maths.md:417-425 -->

**6.7 Espindola score (A6-LF)** [6]: maximise F = F(V) + F(I), with V the area-weighted
within-segment variance and I Moran's I between neighbours, each min-max normalised over the
grid. FR_69573 at (N, m₀, τ) = (3000, 0.16, 1): V = 0.000684783, I = 0.0748901, F = 0.739086 +
0.402192 = 1.14128.<!-- src: worked-maths.md:451-459 -->

**6.8 Evaluation, with France test values.** Match rule [8, 11]: IoU(r, p) > 0.5 ⇔ 3|r ∩ p| >
|r| + |p| (integers). Object F1, pooled over chips:

$$F_1=\frac{2TP}{2TP+FP+FN}=\frac{2\cdot6508}{2\cdot6508+10437+22380}=\frac{13016}{45833}=0.2840$$
<!-- src: results/test/read_1/tables.md:11 (TP 6508, FP_masked 10437, FN 22380, F1 masked 0.2840); arithmetic reproduces the table to 4 decimals -->

Unmasked (FP = 30,073): 13016/65469 = 0.1988. P = 0.3841 masked (unmasked 0.1779), R = 0.2253.<!-- src: results/test/read_1/tables.md:11 (FP_unmasked 30073, F1 unmasked 0.1988); tables.md:40 (P_masked 0.3841, P_unmasked 0.1779, R 0.2253) -->

Boundary F1 [9, 10]: BP = share of predicted boundary pixels within d = 2 px (20 m) of a
reference boundary; BR the reverse:

$$BF=\frac{2\,BP\,BR}{BP+BR}=\frac{2\cdot0.7994\cdot0.8469}{0.7994+0.8469}=0.8225$$
<!-- src: results/test/read_1/tables.md:71 (A6, d = 2 px: BP masked 0.7994, BR 0.8469, BF 0.8225) -->

Paired bootstrap: resample the 269 chips with replacement, B = 10,000 times, with the same draws
for both arms; re-pool the counts; Δ* = F1*(A6) − F1*(A1); the 95% CI is the 2.5th and 97.5th
percentiles of Δ*. The block bootstrap resamples 250 clusters of nearby chips (largest 6 chips).<!-- src: docs/design/build-spec-full.md:813-821, 863-870; results/test/read_1/tables.md:196 (clusters 250, largest 6) -->
p = min(1, 2·min(share Δ* ≤ 0, share Δ* ≥ 0)); Holm [13] multiplies the i-th smallest of m
p-values by (m − i + 1), keeping the sequence non-decreasing (France m = 3; Austria m = 9).<!-- src: long design draft (not included):190-193; results/at/test/read_2/tables.md:5 ("Holm correction over 9 contrasts") -->
H1 verdict = least favourable of four computations (masked/unmasked × tile/block). France test: Δ =
0.1432, 95% CI [0.1320, 0.1540]; with B = 10,000, the smallest p that is not 0 is 0.0002, and here
no bootstrap replicate crossed 0.<!-- src: results/test/read_1/tables.md:191; p resolution = 2/10000 from the p formula -->

### COLUMNS 3–4: spanning block

#### Section 7 — Results: France test, single read (teal bar spanning columns 3 and 4)

**Fig. 4** — `results/test/read_1/figures/f6-test-panels.png` (EXISTING; see open item O2 before
printing), 300 mm wide, centred across columns 3–4. Crop with CSS (`object-fit` / clip box) to the
4 × 6 panel grid with its titles, about pixel box x 240–1825, y 145–1215 of the 2028 × 1444 image;
adjust so that all 24 panels and their titles are inside and nothing else. The baked-in caption
is cropped away; the caption below restates it verbatim. Caption (12.5 pt):

> Fig. 4. QUALITATIVE, not a result. Test read 1, F6 panels: 4 chips drawn by seed 20261201 (not
> chosen by eye). Drawn after read 1 by post_read/make_f6_panels.py from the read's stored
> reference rasters (test labels); no mask file was opened. Frozen methods only
> (configs/frozen_v3.json); A1 is the single month selected on validation (July). White: reference
> parcel boundaries; red: predicted boundaries; grey hatched: outside the declared reference
> extent. A predicted segment lying mostly there is 'void': not counted under masked scoring,
> counted as a false positive under unmasked scoring. Reference parcels touching the frame are
> drawn but not scored. Background: July true colour. Large French parcels validate the pipeline;
> they do not settle the fragmented case. Columns: reference, A6, A1, C6†, KM, B†. Gate caveat C1
> applies (C1 box).<!-- src: post_read/make_f6_panels.py:31-39 (CAPTION + NOTE, verbatim); ARMS at line 30 -->

### COLUMN 3

#### Section 7 (continued) — text (about 245 words, bullets)

**H1: SUPPORTED.** On French parcels, with training-free, validation-tuned parameters, six NDVI
dates delineated better than the single month selected on validation (July): ΔF1 = 0.1432, 95% CI
[0.1320, 0.1540] (masked, tile bootstrap, n = 269 chips); unmasked 0.1030 [0.0941, 0.1114]. All
four computations are SUPPORTED.<!-- src: results/test/read_1/READINGS.md:48-50 (R1.3); tables.md:191-196 -->
Search budget, printed beside H1 (verbatim, 11 pt): "A6: 444 configs over 3 free axes (N, m0, tau); A1:
1998 configs over 4 free axes (month, N, m0, tau) Flags: A6: edge-limited (N)."<!-- src: results/test/read_1/tables.json h1_four.budget_note; READINGS.md R1.7 -->

- **Against the edge baseline (a negative result).** On masked F1, "the published-method baseline
  outperformed the designated method (ΔF1 = −0.0210, CI [−0.0319, −0.0095])" (Holm p = 0.0012).
  Unmasked: A6 higher, 0.0186 [0.0103, 0.0270] (Holm p = 0.0002). C6† is a CEWS-inspired
  re-implementation, flagged baseline under-searched; A6 also got design work that C6 did not.<!-- src: results/test/read_1/READINGS.md:120-127 (R2.4, R2.5); tables.md:206 -->
- **Season or averaging?** (Holm family S, see Notes) A6 − Amean 0.1503 [0.1400, 0.1604] masked,
  0.1191 [0.1107, 0.1270] unmasked.<!-- src: results/test/read_1/tables.md:204 --> Amean − A1 −0.0071 [−0.0149, 0.0008] masked,
  −0.0162 [−0.0214, −0.0109] unmasked.<!-- src: results/test/read_1/tables.md:205 --> Reading: "not resolved at n = 269".<!-- src: results/test/read_1/READINGS.md:144-146 (R2.9) -->
- **Clustering comparisons** (descriptive; masked / unmasked): A6 − KM 0.0434 [0.0340, 0.0536] /
  0.0578 [0.0511, 0.0647]; A6 − GMM§ 0.0266 [0.0175, 0.0358] / 0.0413 [0.0342, 0.0482]<!-- src: results/test/read_1/tables.md:222-223 -->;
  A6 − SKW 0.0011 [−0.0014, 0.0037] / −0.0002 [−0.0020, 0.0016], indistinguishable<!-- src: results/test/read_1/tables.md:228 -->;
  A6 − FS (superpixels unmerged) 0.2839 [0.2675, 0.3001] / 0.1988 [0.1846, 0.2122]<!-- src: results/test/read_1/tables.md:221 -->.
  KM, GMM: span-limited, opponent under-searched.<!-- src: results/test/read_1/READINGS.md:227-229 (R3.9) -->
- **What labels bought** (descriptive; masked / unmasked): A6@base − A6-LF‡ (same grid) 0.0158
  [0.0096, 0.0215] / −0.0019 [−0.0069, 0.0028].<!-- src: results/test/read_1/tables.md:214 --> With k chosen by silhouette or BIC:
  F1 of KM-LF‡ 0.0297 [0.0256, 0.0341] / 0.0143 [0.0120, 0.0168]; GMM-LF‡§ 0.0189 [0.0167, 0.0211]
  / 0.0064 [0.0054, 0.0074].<!-- src: results/test/read_1/tables.md:22-23 -->

**Table 1. Field level (object), France test, n = 269 chips** (12 pt; CIs on a second line per
cell, 10.5 pt; 95% tile-bootstrap CIs). TP/FP/FN counts for A6 are in Section 6.8 and Tile 3.

| Arm | F1 masked | F1 unmasked | US (0 = perfect) | Count ratio (1 = right) |
|---|---|---|---|---|
| A6 [edge-limited (N)] | 0.2840 [0.2676, 0.3002] | 0.1988 [0.1846, 0.2122] | 0.8051 [0.7745, 0.8368] | 0.5866 [0.5392, 0.6401] |
| A1 | 0.1408 [0.1312, 0.1506] | 0.0958 [0.0879, 0.1035] | 0.8845 [0.8706, 0.8975] | 0.5740 [0.5210, 0.6356] |
| Amean | 0.1337 [0.1243, 0.1432] | 0.0797 [0.0725, 0.0871] | 0.8909 [0.8794, 0.9012] | 0.5172 [0.4611, 0.5847] |
| C6† [edge-limited (σ_c, q_hi); baseline under-searched] | 0.3050 [0.2866, 0.3223] | 0.1802 [0.1642, 0.1957] | 0.8314 [0.7986, 0.8645] | 0.7715 [0.6973, 0.8590] |
<!-- src: F1: results/test/read_1/tables.md:11-14 (T1); US and count ratio: tables.md:40-43 (T2) -->

Under Table 1 (11 pt): "US = 1 − overlap/area of the predicted segment. Under-segmentation shows as
high US and a count ratio below 1. Neither is a defect of the evaluation. Gate caveat C1 applies
(C1 box)."<!-- src: docs/design/build-spec-full.md:837-838; results/test/read_1/tables.md:61 (OS, US formula line) -->

**Table 2. Pixel level (boundary, d = 2 px = 20 m), France test** (12 pt; 95% CIs on a second line).
Amean row omitted for space (tables.md:73).

| Arm | BP masked | BP unmasked | BR | BF |
|---|---|---|---|---|
| A6 | 0.7994 [0.7696, 0.8262] | 0.4431 [0.4075, 0.4785] | 0.8469 [0.8391, 0.8545] | 0.8225 [0.8055, 0.8371] |
| A1 | 0.7539 [0.7256, 0.7797] | 0.4335 [0.3999, 0.4665] | 0.8050 [0.7977, 0.8120] | 0.7786 [0.7624, 0.7926] |
| C6† | 0.8407 [0.8111, 0.8669] | 0.4694 [0.4325, 0.5055] | 0.7460 [0.7324, 0.7584] | 0.7905 [0.7746, 0.8044] |
| PIXEL (every pixel its own segment; degenerate reference, not an arm) | 0.5757 [0.5528, 0.5982] | 0.3017 [0.2767, 0.3267] | 1.0000 [1.0000, 1.0000] | 0.7307 [0.7120, 0.7486] |
<!-- src: results/test/read_1/tables.md:71, :72, :74 (A6, A1, C6), :91 (PIXEL) -->

Under Table 2 (11 pt): "BF is computed from masked BP. A degenerate output scores BF 0.7307, so
boundary F1 is read beside object F1, never alone."<!-- src: results/test/read_1/tables.md:91 -->

**Table 3. Recall by parcel size, France test** (12 pt; 95% CIs on a second line). Amean row omitted
for space (tables.md:162).

| Arm | XS < 50 px (< 0.5 ha), n = 10,072 | S 50–199 px, n = 11,715 | M 200–999 px, n = 6,539 | L ≥ 1,000 px, n = 562 |
|---|---|---|---|---|
| A6 | 0.0197 [0.0155, 0.0239] | 0.2376 [0.2224, 0.2526] | 0.4970 [0.4766, 0.5169] | 0.4911 [0.4372, 0.5427] |
| A1 | 0.0163 [0.0134, 0.0193] | 0.1134 [0.1045, 0.1224] | 0.2377 [0.2227, 0.2523] | 0.2758 [0.2302, 0.3228] |
| C6† | 0.0433 [0.0354, 0.0510] | 0.3309 [0.3135, 0.3479] | 0.4901 [0.4679, 0.5127] | 0.5089 [0.4552, 0.5606] |
<!-- src: results/test/read_1/tables.md:158 (n_b), :160, :161, :163 (rows), :181 (bin edges); 1 px = 100 m², so 50 px = 0.5 ha (build-spec-full.md:751, 793) -->

**C1 box** (grey box, 11 pt, directly under Table 3; verbatim, title in bold):

> **Gate caveat C1** (Phase 0, France validation, reference parcels used as an oracle): with six
> NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than
> within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size
> bin (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60%
> (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy
> under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.<!-- src: results/test/read_1/tables.md:32 (verbatim) -->

#### Section 8 — Does it travel? Austria test, single read (purple bar; about 215 words + Fig. 5)

280 Austrian test chips, scored once. **T** = parameters frozen on French validation (transfer);
**L** = re-selected on Austrian validation by the French rules (local).<!-- src: results/at/test/read_2/READINGS-AT.md:5; results/at/test/read_2/tables.md:3-4 -->
Generated readings, verbatim:

- [P-T-S] "On Austrian test chips, with parameters frozen on French validation, six NDVI dates
  delineated fields better than the single month selected on French validation (July): ΔF1 =
  0.1035, 97.5% CI [0.0905, 0.1163] (masked, tile bootstrap, n = 280 chips)."<!-- src: results/at/test/read_2/tables.md:3 -->
  Unmasked: 0.0682, 97.5% CI [0.0577, 0.0787].<!-- src: results/at/test/read_2/tables.md:22 -->
- [P-L-S] "On Austrian test chips, with parameters selected on Austrian validation by the French
  selection rules, six NDVI dates delineated fields better than the single month selected on
  Austrian validation (April): ΔF1 = 0.0846, 97.5% CI [0.0733, 0.0955] (masked, tile bootstrap,
  n = 280 chips)."<!-- src: results/at/test/read_2/tables.md:4 --> Unmasked: 0.0592, 97.5% CI [0.0507, 0.0676].<!-- src: results/at/test/read_2/tables.md:26 -->
- [B-T-IND] "On Austrian test chips, with parameters frozen on French validation, A6 and the
  CEWS-inspired baseline C6 were not distinguishable after Holm correction over 9 contrasts
  (masked, tile bootstrap: ΔF1 = 0.0060, 99.44% CI [-0.0072, 0.0192]; adjusted p = 0.6048). This
  does not mean they are equal. This outcome depends on the evaluation mask (masked:
  INDISTINGUISHABLE; unmasked: BEATS)."<!-- src: results/at/test/read_2/tables.md:5 --> Unmasked: 0.0206, 99.44% CI [0.0112, 0.0302].<!-- src: results/at/test/read_2/tables.md:48 -->
  C6†; search budgets: see Notes.
- Fig. 5 shows every pre-registered Austrian contrast with its declared outcome, including our own
  A6-px (pixel-level Ward, designed after the French test read; row S9, declared IMPROVES). All 13
  generated readings: results/at/test/read_2/READINGS-AT.md (verbatim, in the ZIP).<!-- src: results/at/test/read_2/tables.md:3-15 (13 items); docs/design/extension-AT-PK-design.md:1556 (READINGS*.md in the ZIP) -->
- Descriptive (95%): re-selecting on Austrian labels changed F1(A6) by −0.0012 [−0.0063, 0.0038]
  masked, −0.0095 [−0.0130, −0.0060] unmasked.<!-- src: results/at/test/read_2/tables.md:99-100 (D-LT) -->

**Fig. 5** — new figure N2 (spec in Section 7.2), full column width. Caption (12.5 pt):
"Fig. 5. Every pre-registered contrast of both test reads (first arm minus second; object F1,
IoU > 0.5). Filled: masked; hollow: unmasked. Each interval is drawn at its own verdict rule's
level: France 95%; Austria H rows 97.5% (Bonferroni over two), S rows 99.44% (Holm over 9). Right:
declared outcome. A1 = the single month selected on validation (July; Austria-L: April). † Notes.
Gate caveat C1 applies (C1 box)."

**AT caption block** (grey box, 11 pt, verbatim, directly under Fig. 5):

> No Austrian separability gate was run. C1 is a French validation measurement, printed for
> context, not as an Austrian fact.<!-- src: results/at/test/read_2/tables.md:30 (end of line) -->
> Austrian parcels are farmer declarations (GSAA) in an EU landscape. Like the French ones, they
> validate the pipeline; they do not settle the fragmented or smallholder case.<!-- src: results/at/test/read_2/tables.md:31 -->
> Holm is applied separately in each of the four computations, masked and unmasked, tile and
> block bootstrap. In the French read, Holm was applied to tile-bootstrap computations only, per
> mask; the Austrian procedure is stricter and the two are not the same procedure.<!-- src: results/at/test/read_2/tables.md:80 -->

### COLUMN 4

#### Section 9 — Discussion and interpretation (teal bar; about 95 words + Fig. 7)

- **Six dates help on easy fields.** H1 held in France and both Austrian freezes. Season shape or
  averaging? Not resolved: Amean did not beat A1.
- **The Ward merge does the work.** Unmerged superpixels scored far lower; scikit-learn's Ward was
  indistinguishable from ours in France.
- **Labels bought little for A6.** Silhouette and BIC picked grid edges (k = 2, k = 12) and scored
  poorly.<!-- src: results/test/read_1/tables.md:214, :22-23; docs/worked-maths/worked-maths.md:377, 425 -->
- **The mask matters.** In France, masked scoring favours C6, unmasked favours A6.
- **Small fields fail.** US 0.8051, count ratio 0.5866; parcels under 0.5 ha almost never recovered
  (Table 3, Fig. 7).<!-- src: results/test/read_1/tables.md:40 (US, count ratio), :160 -->

**Fig. 7** — `results/figures/full/stress-si.png` (EXISTING; frozen-v3 run, see docs/worklog.md
"v3 evaluate_stress and make_figures --stress"), unmodified, 60% of column width, centred.
Caption (12.5 pt):
"Fig. 7. QUALITATIVE, not a result: one out-of-distribution Slovenian train chip (SI_795, smallest
median parcel area by a pinned rule; never used for selection), French-frozen. Frozen A6 (red) over
reference boundaries (white): most parcels are far smaller than A6's segments. Gate caveat C1
applies (C1 box)."<!-- src: baked title and footer text of results/figures/full/stress-si.png; docs/worklog.md:124; docs/design/build-spec-full.md:197-224, 955-971 -->

#### Section 10 — Conclusions and practical applications (purple bar; about 85 words + Fig. 6)

- Training-free clustering (SLIC k-means plus neighbour-only Ward) delineated large European
  parcels better from six monthly NDVI images than from the single month selected on validation,
  in France and, with French settings, in Austria.
- A CEWS-inspired edge baseline is a strong competitor: better masked in France, not
  distinguishable masked in Austria.
- Candidate uses, untested here: an editable first draft of field segments, or crop-area
  statistics where fields are large. Not a parcel-level product for subsidy checks.
- Fig. 6 shows where it would be needed, unscored.

**Fig. 6** — Punjab panel. CONDITIONAL: no Punjab artefact exists yet (`results/pk/logs/g_pilot.log`
is empty). Render this block only if the Punjab stage has produced its tile outputs and the
project lead names the file. Panel spec (one tile, chosen by the fixed tile rule of
`configs/pk/tile_rule.json`, not by eye): three images side by side, full column width — July true
colour; the six-date NDVI strip (six small NDVI images, March to August); frozen A6 segment
boundaries over July true colour — plus a scale bar showing one killa (0.405 ha, about 6 × 7
pixels) beside a 100 m bar. No number other than those in the fixed caption. Caption (11 pt,
verbatim, prefixed "Fig. 6."):

> Fig. 6. "Unscored illustration, no ground truth. Punjab, Pakistan, 2019: six monthly Sentinel-2
> composites built for this demo by an approximation of the AI4Boundaries recipe. Segments from A6
> (and the baseline C6) with parameters frozen on French validation; nothing was tuned here and
> no score exists. The local survey unit, the killa (0.405 ha, about 40 pixels), is below the
> parcel size the method resolved in France (2% of parcels under 0.5 ha recalled, France test) and
> in the Slovenian stress chips (1%). The merge threshold's scale on these composites is not
> validated. Segments may group several fields or split one; nothing here measures which."<!-- src: docs/design/extension-AT-PK-design.md:1451-1457 (Section 9.9, verbatim); killa size: :1439-1440 -->

**If the Punjab artefact does not exist at print time:** omit Fig. 6 and its caption, and replace
the last bullet of Section 10 with: "Next: the same frozen settings on unlabelled Punjab tiles
(2019, six monthly composites), shown unscored, because no ground truth exists there."

#### Section 11 — Limitations and future work (teal bar; about 85 words)

- Easy fields only: they validate the pipeline, not the smallholder case. One season (2019), 10 m
  pixels.
- Masked scoring is optimistic (unmasked beside it). Labels are farmer declarations; 8.8% (8-conn)
  / 15.4% (4-conn) of IDs are multipart.<!-- src: results/test/read_1/tables.md:455-456 (Limits, verbatim) -->
- A1 is one NDVI scalar per pixel, so A6 vs A1 tests dates of NDVI, not one multispectral image
  against six.<!-- src: results/test/read_1/tables.md:457 (Limits, verbatim) -->
- Test chips within 2,560 m of a validation chip: 26 of 269 (France), 128 of 280 (Austria); none
  overlap.<!-- src: results/test/read_1/tables.md:412-414 (Exposure); results/at/test/read_2/tables.md:197 (D-EXPOSURE) -->
- Future: finer imagery for small fields [12]; a scored smallholder test.

#### Notes box (grey box, 11 pt, verbatim; title "Notes")

- **†** Markers from scikit-image h_minima (minima of depth >= h, plus every global-minimum
  plateau). This is the library's behaviour; a textbook (Soille) h-minima would merge separate
  zero plateaus. C6 is used exactly as frozen.<!-- src: results/at/test/read_2/tables.md:81 (verbatim) -->
- **§** GMM uses reg_covar = 1e-6, fixed before any score. Because the features are divided by
  sqrt(6), this variance floor is six times larger relative to the data than on raw NDVI. Measured
  on French validation chips (gap audit G5), two separate effects: that scaling choice, with
  reg_covar fixed, moved 0.4–4.2% of pixels between GMM clusters; lowering reg_covar from 1e-6 to
  1e-8 moved 0.5–5.6% of pixels. Neither was measured on Austrian chips.<!-- src: results/at/test/read_2/tables.md:129 (verbatim) -->
- **‡** Label-free rows (C6-LF, A6-LF, C6-LF-Esp, KM-LF, GMM-LF): label-free selection: parameters
  chosen by an internal criterion that reads no mask (C6-LF: fixed constants, no selection); the
  NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by
  authors who knew label-derived field-size statistics.<!-- src: results/test/read_1/tables.md:34 (verbatim) -->
- **Holm family S (France):** "Holm family S: A6 - Amean, Amean - A1, A6 - C6, masked object F1. The
  Amean row, and with it A6 - Amean and Amean - A1, was cut (week spec) and restored (this spec)
  after reading the validation-label separability gate (R12). 'Indistinguishable' never means
  'equal'. Any reading uses the contrast less favourable to A6."<!-- src: results/test/read_1/tables.json holm.caption -->
- **Austrian search budgets (A6 vs C6):** "A6 also got design work that C6 did not (the m0/r
  compactness scaling and the sqrt(D) feature divisor)." A6: 444 (T) / 333 (L) configs over 3 free
  axes; C6: 1008 configs over 4. Flags: C6 edge-limited (sigma_c, q_hi), baseline under-searched;
  A6 (T) edge-limited (N). "C6 is a re-implementation inspired by CEWS, not CEWS itself."<!-- src: results/at/test/read_2/tables.md:6 (B-T-NOTE), :8 (B-L-NOTE) -->
- A6 is "training-free, validation-tuned": no model is trained, and three settings were chosen on
  labelled French validation chips. Only the ‡ rows are label-free.<!-- src: results/test/read_1/READINGS.md:14 -->

#### References (no bar; bold heading "REFERENCES", 11 pt, numbered)

See Section 8 of this spec for the exact list.

---

## 6. Footer band (navy, full width, white 20 pt, centred)

Applied Machine Learning · NUST

---

## 7. Figures

### 7.1 Reused figures (existing PNGs; never edited on disk)

| Fig. | File | Placement | Notes |
|---|---|---|---|
| 1 | `results/figures/ext/fr-coverage.png` | col 1, §3, 70% width | unmodified; image-only lists, not a label touch (design §10) |
| 4 | `results/test/read_1/figures/f6-test-panels.png` | span cols 3–4, §7, 300 mm | CSS crop to the panel grid; draws French test reference outlines; see O2 |
| 7 | `results/figures/full/stress-si.png` | col 4, §9, 75% width | frozen-v3 output; Slovenian train chips, out-of-distribution, qualitative |
| 6 | (none yet) Punjab panel | col 4, §10 | conditional; produced by the Punjab stage, not by the poster coder |

### 7.2 New figures (three; each from an existing file; no scoring, no label read)

Write each to `docs/poster/figures/` as SVG (vector) plus a 300 dpi PNG. matplotlib with the
poster palette; sans-serif font matching the poster; no title inside the figure (the caption
carries it). Read the JSON files with `.venv/bin/python -I`.

**N1 — Fig. 2, workflow schematic** (`docs/poster/figures/fig2-workflow.svg`). No data. Draw as SVG
(or HTML/CSS boxes), 193 × 150 mm. A vertical chain of seven navy boxes with white 13 pt text,
joined by teal arrows:
1. "Sentinel-2 monthly composites, 1 Mar – 1 Aug 2019 (AI4Boundaries chip, 256 × 256 px, 10 m)"
2. "NDVI_t = (B8 − B4)/(B8 + B4), t = 1…6 → x(p) ∈ ℝ⁶, divided by √6"
3. "SLIC superpixels: k-means on (row, column, x) in a ±2S window (N, m₀)"
4. "Region adjacency graph; edge weight = Ward increment Δ(a, b)"
5. "Merge the cheapest pair until one region is left; log every merge"
6. "Replay the log to the first merge with Δ ≥ τ → field segments"
7. "Score once on test: object F1 (IoU > 0.5), boundary F1 (d = 2 px), paired bootstrap CIs"

Two dashed side boxes (grey fill, navy 12 pt text):
- Right of boxes 3–6: "Selection of (N, m₀, τ): object F1 on 255 French validation chips → freeze.
  Label-free variant: Espindola score (A6-LF)."
- Left of box 2: "Comparators: A1 (one month), Amean (six-month mean), KM / GMM (per pixel), C6
  (edge votes + watershed), SKW, floors FG / FS."

**N2 — Fig. 5, forest plot of all pre-registered test contrasts** (`docs/poster/figures/fig5-forest.svg`),
193 mm wide, about 180 mm tall (rev 1: was 200 mm). One row per (contrast, bootstrap); two markers per row: masked =
filled navy circle, unmasked = hollow teal circle, offset ±0.18 row vertically; horizontal
whiskers = the CI named below; vertical dashed line at 0; x-axis label "ΔF1 (first arm minus
second), object F1 at IoU > 0.5"; x-range = [min of all CI lows − 0.01, max of all CI highs + 0.01].
Row labels on the left (12 pt), declared outcome on the right (11 pt). Two panels separated by a
bold heading row. The row set is fixed by rule (every pre-registered contrast, no selection):

Panel A heading: "France test (n = 269) — 95% CIs". Source `results/test/read_1/tables.json`:

| Row label | masked | unmasked | Right-column text |
|---|---|---|---|
| H1: A6 − A1, tile | `h1_four.tile_masked.{point,lo,hi}` | `h1_four.tile_unmasked.{point,lo,hi}` | "SUPPORTED" |
| H1: A6 − A1, block | `h1_four.block_masked` | `h1_four.block_unmasked` | "SUPPORTED" |
| A6 − Amean, tile | `holm.rows[0].masked.{point,lo,hi}` | `holm.rows[0].unmasked.{point,lo,hi}` | "excludes 0 after Holm, both" |
| Amean − A1, tile | `holm.rows[1].masked` | `holm.rows[1].unmasked` | "masked: indistinguishable; unmasked: A1 higher" |
| A6 − C6†, tile | `holm.rows[2].masked` | `holm.rows[2].unmasked` | "masked: C6 higher; unmasked: A6 higher" |

Under panel A rows, an 11 pt line: "Reading for A6, Amean, A1: not resolved at n = 269."

Panel B heading: "Austria test (n = 280) — H rows 97.5% CIs, S rows 99.44% CIs". Source
`results/at/test/read_2/tables.json`, key `stats[ID][c]` with c = "1" masked tile, "2" unmasked
tile, "3" masked block, "4" unmasked block (verified against tables.md:21-28 and :39-74). Each ID
gives two rows: "tile" (markers from c = "1" and "2") and "block" (c = "3" and "4"). CI field:
`ci975` for H-T and H-L; `ciK` for S1–S9. Point: `point`.

| ID | Row label (append ", tile" / ", block") | Right-column text (from `items[...].declared`) |
|---|---|---|
| H-T | H-T: A6 − A1 (T) | items["H-T"].declared → "SUPPORTED" |
| H-L | H-L: A6 − A1 (L, April) | items["H-L"].declared → "SUPPORTED" |
| S1 | A6 − Amean (T) | "reading RD-T: not resolved" |
| S2 | Amean − A1 (T) | "reading RD-T: not resolved" |
| S3 | A6 − C6† (T) | items["B-T"].declared → "INDISTINGUISHABLE (masked); unmasked BEATS" |
| S4 | A6 − Amean (L) | "reading RD-L: not resolved" |
| S5 | Amean − A1 (L) | "reading RD-L: not resolved" |
| S6 | A6 − C6† (L) | items["B-L"].declared → "INDISTINGUISHABLE (masked); unmasked BEATS" |
| S7 | A6-px − C6† (L) | items["X7"].declared → "INDISTINGUISHABLE (tile: BEATS; block: INDISTINGUISHABLE)" |
| S8 | A6-px − C6x† (L) | items["X8"].declared → "INDISTINGUISHABLE (masked); unmasked BEATS" |
| S9 | A6-px − A6 (L) | items["X9"].declared → "IMPROVES" |
<!-- src: row labels from results/at/test/read_2/tables.md:39-74 (S-AT table, column "contrast"); outcomes from tables.md:85-95 (per-computation outcomes) -->

The plot shows no p-values. If any value printed in the figure would be a p-value of 0, it is
written "no bootstrap replicate crossed 0 (B = 10,000)" instead.

**N3 — Fig. 3, the two worked Ward merges as NDVI curves** (`docs/poster/figures/fig3-ward-merges.svg`),
193 × 85 mm, two side-by-side panels sharing the y-axis. Source `docs/worked-maths/values.json`:
- Left panel title (12 pt): "Merge 2502 applied: Δ = 0.996434 < τ = 1". Lines:
  `d.intermediates.merge_prev.ndvi_a` (navy, label "region a, n = 1038") and
  `d.intermediates.merge_prev.ndvi_b` (teal, label "region b, n = 18").
- Right panel title: "Merge 2503 stops the replay: Δ = 1.0137 ≥ τ". Lines:
  `d.intermediates.merge_stop.ndvi_a` (navy, "region a, n = 2046") and
  `d.intermediates.merge_stop.ndvi_b` (teal, "region b, n = 48").
- x: the six dates from `a.inputs.dates`, tick labels "Mar Apr May Jun Jul Aug" (1st of each month,
  2019); y: "mean NDVI of region", range 0.40–0.85; markers at each date; no shaded areas.
- Titles' numbers come from `merge_prev.delta` / `merge_stop.delta` and `n_a`, `n_b` printed at the
  precision of worked-maths.md (0.996434, 1.0137).<!-- src: docs/worked-maths/worked-maths.md:229-245 -->

### 7.3 Figures deliberately not used
- `results/figures/full/val-*.png` and anything under `frozen-v1/`, `frozen-v2/`: validation
  (selection) figures.
- `results/figures/phase0-*.png`: Phase 0 gate figures read validation labels as an oracle; the C1
  box already states their result.
- `docs/explainer/*`: synthetic visuals.

---

## 8. References (11 pt, numbered as cited)

Short form: authors (first three, then "et al." where there are more than four), year, title, venue,
volume(issue), pages or article number, DOI. Details come from `docs/poster/references-verified.md` (checked against publisher,
Crossref or arXiv pages, 2026-12-07) or, where noted, from the repository's research notes.

1. d'Andrimont, R., Claverie, M., Kempeneers, P., et al. (2023). AI4Boundaries: an open AI-ready
   dataset to map field boundaries with Sentinel-2 and aerial photography. *Earth System Science
   Data*, 15, 317–329. doi:10.5194/essd-15-317-2023. Dataset licence CC BY 4.0.<!-- src: docs/poster/references-verified.md item 1; licence: research note 01:70-71 -->
2. Achanta, R., Shaji, A., Smith, K., et al. (2012). SLIC superpixels compared to state-of-the-art
   superpixel methods. *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 34(11),
   2274–2282. doi:10.1109/TPAMI.2012.120<!-- src: docs/poster/references-verified.md item 2; research note 08:86 -->
3. scikit-image 0.20.0 documentation: `skimage.segmentation.slic`, `skimage.graph`.
   https://scikit-image.org/docs/stable/api/skimage.segmentation.html<!-- src: research note 08:67 -->
4. scikit-learn 1.3.0 documentation: Clustering (k-means, Gaussian mixtures, Ward agglomerative
   clustering, silhouette). https://scikit-learn.org/stable/modules/clustering.html<!-- src: research note 07:62 -->
5. Ward, J. H. (1963). Hierarchical grouping to optimize an objective function. *Journal of the
   American Statistical Association*, 58(301), 236–244.<!-- src: docs/poster/references-verified.md item 5 -->
6. Espindola, G. M., Câmara, G., Reis, I. A., et al. (2006). Parameter selection for region-growing
   image segmentation algorithms using spatial autocorrelation. *International Journal of Remote
   Sensing*, 27(14), 3035–3040. doi:10.1080/01431160600617194<!-- src: docs/poster/references-verified.md item 6 -->
7. Watkins, B., van Niekerk, A. (2019). Automating field boundary delineation with multi-temporal
   Sentinel-2 imagery. *Computers and Electronics in Agriculture*, 167, 105078.
   doi:10.1016/j.compag.2019.105078<!-- src: docs/poster/references-verified.md item 7 (rev 3) -->
8. Kirillov, A., et al. (2019). Panoptic Segmentation. arXiv:1801.00868.<!-- src: research note 05:210; docs/design/build-spec-full.md:773 -->
9. Csurka, G., Larlus, D., Perronnin, F. (2013). What is a good evaluation measure for semantic
   segmentation? *Proceedings of the British Machine Vision Conference (BMVC 2013)*.<!-- src: docs/poster/references-verified.md item 9 -->
10. Persello, C., Tolpekin, V. A., Bergado, J. R., de By, R. A. (2019). Delineation of agricultural
    fields in smallholder farms from satellite images using fully convolutional networks and
    combinatorial grouping. *Remote Sensing of Environment*, 231, 111253.
    doi:10.1016/j.rse.2019.111253<!-- src: docs/poster/references-verified.md item 10 -->
11. Kerner, H., Chaudhari, S., Ghosh, A., et al. (2025). Fields of The World: A machine learning
    benchmark dataset for global agricultural field boundary segmentation. *Proceedings of the AAAI
    Conference on Artificial Intelligence*, 39(27), 28151–28159. arXiv:2409.16252.<!-- src: docs/poster/references-verified.md item 11 -->
12. Wang, S., Waldner, F., Lobell, D. B. (2022). Unlocking large-scale crop field delineation in
    smallholder farming systems with transfer learning and weak supervision. *Remote Sensing*,
    14(22), 5738. doi:10.3390/rs14225738<!-- src: docs/poster/references-verified.md item 12 -->
13. Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal
    of Statistics*, 6(2), 65–70.<!-- src: docs/poster/references-verified.md item 13 -->

Citations in the text use these numbers: [1] dataset; [2, 3] SLIC; [4] scikit-learn (k-means,
GMM, Ward, silhouette); [5] Ward; [6] Espindola; [7] CEWS (Table M); [8, 11] match rule; [9, 10]
boundary F1; [11, 12] label scarcity and finer imagery; [13] Holm.

---

## 9. Word budget (body text, excluding verbatim boxes, tables and equations)

| Block | Words (as written, rev 1) | Notes |
|---|---|---|
| Abstract | 147 | full width |
| Tiles (4) | 207 in total | 13 pt |
| §1 Introduction | 133 | |
| §2 Objectives | 96 | bullets |
| §3 Dataset | 128 | + Table D + Fig. 1 caption (verbatim, 93) |
| §4 Methodology | 77 + 64 | + Fig. 2 caption 18 + Table M |
| §5 Implementation | 74 | + Table C |
| §6 Mathematics | about 720 of text lines (display equations excluded) | + Fig. 3 caption 70 |
| §7 Results France | 271 (was about 370) | + Fig. 4 caption (verbatim, 140) + Tables 1–3 (now 5, 5 and 4 columns; 4, 4 and 3 rows) + table notes 60 + C1 box (verbatim, 90) |
| §8 Austria | 252 (was about 470) | + Fig. 5 caption 62 (was 90) + AT caption block (verbatim, 90) |
| §9 Discussion | 100 (was 153) | + Fig. 7 caption 45 (was 60) |
| §10 Conclusions | 88 (was 134) | + Fig. 6 caption (verbatim, 95), conditional |
| §11 Limitations | 93 (was 134) | |
| Notes box | 304 (was about 230; + Holm family S caption, + Austrian budgets), 11 pt | |
| References | 13 entries | |
| **Columns 3–4 body text** | **804 (was about 1,260)** | |

---

## 10. Course-requirement checklist (each item → where the poster meets it)

| Requirement (docs/course-requirements.md) | Where |
|---|---|
| Clustering, topics after the midterm | §4 Table M; §5 Table C; §6.2 SLIC = k-means; §6.3 Ward (hierarchical); §6.4 k-means; §6.5 GMM/EM + BIC; §6.6 silhouette |
| Real-world problem, applied nature | §1; §10 candidate uses; Fig. 6 Punjab |
| Authentic, verifiable dataset; source and characteristics stated | §3 text, Table D, Fig. 1; reference [1] |
| No dummy, synthetic or AI-generated data | §3 (AI4Boundaries Sentinel-2); explainer visuals excluded (7.3) |
| Mathematical formulas with actual numerical calculations on the data | §6.1–6.7 (chip FR_69573 values); §6.8 (test counts → F1, BF) |
| Explain how observations are assigned to clusters, centroids and distances | §6.2 (SLIC distance and centre update); §6.4 (k-means distances, centre update, inertia); §6.5 (responsibilities) |
| Working code implementation | §5 (libraries, own code, 383 tests, 98 hand checks) |
| Own contribution or improvement | §5 (own Ward weight, replay, label-free selection, evaluation); §8 A6-px |
| Meaningful results and visualizations | Tiles; §7 Tables 1–3, Fig. 4; §8 Fig. 5; Figs. 3, 7 |
| Practical interpretation of results | §9 Discussion; §10 |
| Poster items: title; introduction and problem; objectives; dataset and source; methodology and workflow; mathematical expressions; ML implementation; results and visualizations; discussion; conclusion and practical applications; references | header; §1; §2; §3; §4 + Fig. 2; §6; §5; §7–§8; §9; §10; References |
| Project rule 3: easy fields labelled as pipeline validation; fragmented case shown qualitatively | Tile 4; §1; Fig. 4 caption; AT caption block; §11; Fig. 7 (stress, qualitative); Fig. 6 |
| Project rule 4: pixel-level and field-level metrics | Table 1 (field) + Table 2 (pixel) for France; Austria: object level only (see O6) |
| Dataset and code in one ZIP | not a poster item (design §11) |

---

## 11. Open items for Fatimah (the renderer prints the placeholders as they are until these close)

- **O1. Title** is provisional.
- **O2. Fig. 4 (F6 test panels).** It draws French test reference outlines, and the submission ZIP
  excludes it for that reason (design §11, R36). Confirm it may appear on the poster. If not:
  drop Fig. 4; columns 3–4 then start directly with the §7 bar spanning both columns, and the
  §7 text no longer refers to Fig. 4 (no other text changes).
- **O3. Punjab panel (Fig. 6)** depends on the Punjab stage; no artefact exists today. Fallback text
  is fixed in §10.
- **O4. Citations.** Closed by `docs/poster/references-verified.md` (rev 3): entry 7 is the CEWS
  paper (CEA 167, 105078) with its title. Entries 2 and 9 were marked "not re-checked online" in
  the verified file.
- **O5. C1 repetition.** The build spec prints C1 verbatim under every field-level table and figure.
  The poster prints it once (C1 box) and points to it under Table 1, Fig. 4, Fig. 5, Fig. 7 and the
  tiles. Confirm, or the renderer repeats the full text under each (about 90 words each).
- **O6. Austrian pixel-level metrics.** The Austrian read reported object-level F1 contrasts only;
  `results/at/test/read_2/tables.json` has no boundary metric. Computing them would be new scoring,
  so the poster states object level only for Austria.
- **O7. Wording of R2.4.** The pre-registered sentence calls C6 "the published-method baseline";
  READINGS open issue (d) awaits Fatimah on this caveat. The poster prints the sentence in quotes and
  follows it with the CEWS-inspired, under-searched caveat.
- **O8. Header and footer facts:** names, registration numbers, programme, supervisor, department,
  logos, date, event, class.
