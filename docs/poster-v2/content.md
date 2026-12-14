# Poster v2: content and layout (designer spec)

Builder: render exactly this text. Every number carries a `<!-- src -->` comment; do not add
numbers that are not here. Validation-split images are illustrations, never results. No Austria
validation numbers anywhere. Placeholders `[[...]]` must stay visible (yellow highlight).

## 0. Format and grid

- Portrait A0, 841 × 1189 mm, vector PDF (Chrome print, as in docs/poster/scripts/build_poster.js; KaTeX from docs/poster/katex/).
- Margins 25 mm. 3 equal columns, gutter 20 mm. Body 30 pt, captions 24 pt, section headings 40 pt
  white on coloured bar, title 110 pt, key numbers 120 pt. (Legible as A4: body ≈ 7 pt × 4.1 scale → ≥ 24 pt at A0 holds.)
- Palette: navy #1F2A55 (header, footer, bar 1), purple #5B3B8C, teal #1E7F7A, olive #7A7A2A; accent
  gold #E0A526 for key cells; light grey #F2F3F6 boxes. Bars cycle navy → purple → teal → olive.
- Lots of white space: ≥ 12 mm between sections, no section boxed except the comparison box,
  the maths box (light grey) and the limits box.

Vertical bands, top to bottom:
1. Header band (navy, ~150 mm)
2. Abstract (full width, ~70 mm)
3. Key-number strip (4 tiles, ~110 mm)
4. Three columns (~790 mm)
5. Footer band (navy, ~40 mm)

## 1. Header band (navy, white text) — sample-poster conventions

- Left: `[[logos]]` (university). Right: `[[logos]]` (department / course).
- Title: **Field Boundaries from the Growing Season**
- Subtitle: Training-free clustering of six monthly Sentinel-2 NDVI images: SLIC superpixels + Ward merging
- Names (gold): `[[student names + registration numbers]]`
- `[[programme]]` · CSE-845 Applied Machine Learning
- Supervisor: `[[supervisor]]`
- `[[department / institute]]`
- Small right-aligned line: `[[event / date]]`

## 2. Abstract (full width, light grey, 30 pt, ~95 words)

One satellite image often cannot show where one field ends and the next begins; two neighbouring
fields that grow differently over a season can. We cluster each pixel's six-month NDVI curve
(Sentinel-2, 2019, AI4Boundaries [1]) with SLIC superpixels and neighbour-only Ward merging. No
model is trained; labels only chose three settings on validation and scored each test split once.
On 269 French test tiles, six dates beat the best single month (July) by ΔF1 = +0.1432; with the
same settings the gain held on 280 Austrian tiles. Small fields remain the open problem.
<!-- src: results/test/read_1/tables.md:5 (269), T4 tile_masked 0.1432; results/at/test/read_2/tables.md:3 (P-T-S, n = 280, July) -->

## 3. Key-number strip (4 tiles, white, big number navy, one-line label 26 pt)

| Big number | Label |
|---|---|
| **+0.1432** | Six dates vs one month, France test (object F1, masked; 95% CI 0.1320–0.1540) <!-- src: results/test/read_1/tables.md T4 tile_masked --> |
| **+0.1035** | Same test in Austria, French settings unchanged (97.5% CI 0.0905–0.1163) <!-- src: results/at/test/read_2/tables.md "Primary hypotheses" row T masked tile --> |
| **0 labels** | used by the method; no model trained. Labels only chose 3 settings (N, m₀, τ) on French validation <!-- src: docs/poster/poster-content.md §2 subtitle "no model trained"; tables.md T4 budget note "3 free axes (N, m0, tau)" --> |
| **549** | test tiles, each split read once (269 France + 280 Austria) <!-- src: results/test/read_1/tables.md:5; results/at/test/read_2/tables.md:3 --> |

## 4. Column 1

### ① Introduction and problem (navy bar, ~90 words)

Field boundaries are the unit of crop mapping and yield statistics [1]. Supervised networks need
boundary labels, which do not exist for most of the world [2, 3].

Key idea: in a single image, two adjacent fields may look identical. Over a season, wheat greens
early and is harvested in July, maize peaks later. Their NDVI curves differ, so clustering curves
instead of colours can separate them.

**Fig. A** (full column width) — `webapp/fieldmap/static/fieldmap/viz/method/pheno_inset.png`.
Caption: "Fig. A. Mean NDVI curves of two neighbouring areas over March–August: alike in one
month, different over the season. Validation tile, illustration only."
<!-- src: webapp/fieldmap/static/fieldmap/viz/method/method.json tile FR_49917, months Mar–Aug -->

### ② Research objectives (purple bar, bullets)

- Delineate fields by clustering only: SLIC (k-means in space + NDVI) then Ward hierarchical merging.
- Test H1: with everything else fixed, six dates beat the best single date.
- Check transfer: French settings applied unchanged to Austria.
- Compare with an edge-based baseline (CEWS-inspired [4]) and show where small farms break the method.

### ③ Dataset and source (teal bar, ~70 words + Table 1)

**AI4Boundaries** [1] (open, CC BY 4.0): Sentinel-2 monthly composites, 2019, with farmer-declared
parcel boundaries. Each tile is 256 × 256 pixels at 10 m (2.56 × 2.56 km), six months March–August.
We compute NDVI = (B8 − B4)/(B8 + B4) per month → six values per pixel. Parcel boundaries are never
an input.
<!-- src: docs/poster/poster-content.md §3 (lines 247-256); docs/worked-maths/worked-maths.md:7 -->

**Table 1. Tiles used**

| | France | Austria |
|---|---|---|
| Validation (choose 3 settings) | 255 (selection only) | — |
| Test (scored once) | **269** | **280** |
<!-- src: docs/poster/poster-content.md Table D (255: docs/worklog.md:165; 269: results/test/read_1/tables.md:5; 280: results/at/test/read_2/summary.json n_scored). Austria validation count deliberately omitted. -->

**Fig. B** (full width, one row of 6 small images) — `viz/method/strip_ndvi_m0.png` … `strip_ndvi_m5.png`
(path prefix `webapp/fieldmap/static/fieldmap/viz/method/`), labelled Mar Apr May Jun Jul Aug,
with a NDVI colour bar. Caption: "Fig. B. One 2.56 km tile seen six times: the input of the
method. Validation tile, illustration."

## 5. Column 2

### ④ Usual ML vs this project (olive bar; two-column comparison box, grey)

| The usual shortcut (supervised) | This project (clustering) |
|---|---|
| Labelled examples | Image: six NDVI values per pixel |
| ↓ Train a network | ↓ Group look-alike pixels (SLIC) |
| ↓ Predict boundaries | ↓ Merge neighbours (Ward) |
| Needs thousands of labelled fields | ↓ Fields — nothing trained |

Line under the box (26 pt): "Labels here only chose 3 settings (N, m₀, τ) on French validation and scored the test once."

### ⑤ Methodology and workflow (navy bar; numbered flow, 5 boxes on a horizontal-then-down arrow)

1. **Six monthly images** → NDVI per pixel
2. **Feature** x = (NDVI₁…NDVI₆)/√6
3. **SLIC superpixels**: k-means on (row, col, x), N seeds
4. **Ward merging** of neighbouring superpixels, cheapest first
5. **Stop at τ** → field polygons (GeoJSON → web map)

Under the flow, one strip of 4 images (full width): `strip_truecolour.png` → `strip_superpixels.png`
→ `strip_segments.png` → `strip_outlines.png` (same prefix as Fig. B). Labels: "July colour",
"SLIC", "Ward merged", "Outlines". Caption: "Fig. C. The pipeline on one validation tile (illustration; 16,322 superpixels → 88 segments, from method.json; a different tile and seed count from section 6)." <!-- src: webapp/fieldmap/static/fieldmap/viz/method/method.json counts.superpixels = 16322, counts.A6 = 88 -->
<!-- src: webapp/fieldmap/static/fieldmap/viz/method/method.json counts.superpixels 16322, counts.A6 88 -->

Implementation line (24 pt): "Python; scikit-image `slic` and graph, scikit-learn clustering [5, 6]; CPU only, nothing trained."

### ⑥ The maths, with real numbers (purple bar; grey box, KaTeX)

Tile FR_69573 (validation; illustration), N = 3000, m₀ = 0.16, τ = 1.
<!-- src: docs/poster/poster-content.md:362, 378; docs/worked-maths/worked-maths.md:97 -->

**SLIC assignment** (k-means distance, colour + space) [7]:

$$D(p,k)=\frac{\lVert f(p)-\mu_k\rVert^2}{m_0^2}+\frac{(y_p-y_k)^2+(x_p-x_k)^2}{S^2},\quad S=\mathrm{round}\sqrt{HW/N}=5$$

Pixel P₁ → centre 2362: D = ((−0.461538)² + 1.65385²)/5² + 0.0376634 = **0.155592**
(runner-up centre 2363: 0.551614) → P₁ joins 2362.
<!-- src: docs/worked-maths/worked-maths.md:99, 105-115, 110 (via docs/poster/poster-content.md:356-370) -->
Builder: render as $$D=\frac{(-0.461538)^2+1.65385^2}{5^2}+0.0376634=0.155592$$

**Ward merge cost** [8]:

$$\Delta(a,b)=\frac{n_a n_b}{n_a+n_b}\,\lVert\mu_a-\mu_b\rVert^2$$

$$\text{merge 2502: }\Delta=\frac{1038\cdot18}{1038+18}\cdot0.0563174=0.996434<\tau\Rightarrow\text{merged}$$

$$\text{merge 2503: }\Delta=\frac{2046\cdot48}{2046+48}\cdot0.0216143=1.0137\ge\tau\Rightarrow\text{stop}$$
<!-- src: docs/worked-maths/worked-maths.md:223, 229-233, 241-245; docs/poster/poster-content.md:380-383 -->

Result: 2,584 superpixels − 2,503 merges = **81 segments**.
<!-- src: docs/worked-maths/worked-maths.md:253-256 (poster-content.md:386-387) -->

Optional small figure (60% width): `docs/poster/fig/fig3-ward-merges.svg`, caption "Fig. D. The
two merges as NDVI curves: left merged, right where merging stops."

## 6. Column 3

### ⑦ Results (teal bar)

**Fig. E** (horizontal bar chart, new; draw as inline SVG). Object F1 (IoU > 0.5), France test,
269 tiles, masked bar dark + unmasked bar light, A6 bars in navy/gold highlight:

| Method | Masked | Unmasked |
|---|---|---|
| One month (A1, July) | 0.1408 | 0.0958 |
| **Six months (A6, ours)** | **0.2840** | **0.1988** |
| Boundary-first (B) | 0.2833 | 0.2059 |
| Edge baseline (C6, CEWS-inspired) | 0.3050 | 0.1802 |
<!-- src: results/test/read_1/tables.md T1 rows A1, A6, B, C6 -->

Caption: "Fig. E. France test, scored once. A6 95% CI 0.2676–0.3002. Large, clean European
parcels: this validates the pipeline; it does not settle small farms."
<!-- src: results/test/read_1/tables.md T1 A6 CI -->

**Table 2. H1: six dates minus one month (ΔF1)**

| Test set | Masked | Unmasked | Verdict |
|---|---|---|---|
| France (269) | **0.1432** [0.1320, 0.1540] | 0.1030 | SUPPORTED |
| Austria (280), French settings | **0.1035** [0.0905, 0.1163]* | 0.0682 | SUPPORTED |
"* 97.5% CI." Key cells (masked ΔF1) gold.
<!-- src: results/test/read_1/tables.md T4 (tile_masked, tile_unmasked, verdict); results/at/test/read_2/tables.md primary table rows T masked/unmasked tile -->

**Fig. F** (full column width) — `docs/tutorial/img/04-france-side-by-side.png`. Caption: "Fig. F.
Web demo (Django + Leaflet): our fields vs reference parcels on a French test tile."

### ⑧ Discussion (olive bar, bullets)

- **Time is the signal.** Same code, same settings search: six months doubled one month's F1 score (0.1408 → 0.2840). <!-- src: tables.md T1 -->
- **It transfers.** French settings, untouched, still gave +0.1035 in Austria. <!-- src: at tables.md P-T-S -->
- **Not the best everywhere.** The edge baseline scores higher when scored on the masked fields (0.3050); ours is higher unmasked (0.1988 vs 0.1802). <!-- src: tables.md T1 C6, A6 -->
- **Small fields fail.** In Sahiwal (Punjab), 23.7% of the mapped area lies in segments under 2 ha, vs 6.3% in Beauce (France): the size of field the method tends to merge away (not scored). <!-- src: webapp/fieldmap/static/fieldmap/viz/regions.json block-pk area_share XS+S = 0.0247+0.2123; block-fr 0.0063+0.0567; webapp/fieldmap/templates/fieldmap/overview.html:107 -->

**Fig. G** (two images side by side, 50% each) — `docs/tutorial/img/15-block-at.png` (left,
"Marchfeld, Austria") and `docs/tutorial/img/15-block-pk.png` (right, "Sahiwal, Punjab").
Caption: "Fig. G. Same frozen method on 10.24 km areas. Unscored: no reference parcels."

### ⑨ Conclusion and applications (navy bar, bullets)

- A season of images separates fields that one image cannot; plain clustering, no training data.
- Uses: a fast, editable first draft of field maps where labels are missing; crop-area statistics where fields are large.
- Not yet a parcel-level product for smallholder farms.

### ⑩ Limits and next steps (purple bar, grey box, bullets)

- Scored only on large European parcels; Punjab is unscored.
- Labels chose 3 settings; the method itself never sees them.
- Next: finer imagery and a label-free stopping rule for small fields.

### References (compact, 20 pt, numbered as v1)

Copy items 1, 2, 3, 4, 5, 7, 11, 12 verbatim from `docs/poster/poster-content.md` §References
(lines ~800-835), keeping their numbers [1]–[5], [7], [11], [12]; or renumber consecutively and
update the in-text citations to match. <!-- src: docs/poster/references-verified.md -->

## 7. Footer band (navy)

Left: "Data: AI4Boundaries [1], contains modified Copernicus Sentinel data 2019, CC BY 4.0."
Right: `[[department / institute]]` · `[[event / date]]`.

## 8. Course-requirement checklist (do not print)

Title §1 · Introduction/problem §4① · Objectives ② · Dataset + source ③ · Methodology/workflow ⑤ ·
Maths with real values ⑥ · ML implementation ④⑤ (SLIC = k-means, Ward hierarchical; scikit-image/scikit-learn) ·
Results + visualizations ⑦ · Discussion ⑧ · Conclusion + applications ⑨ · References.

## 9. Builder deviations (as rendered)

- Body 27 pt (not 30), tables 24 pt, captions 24 pt, references 20 pt; margins 20 mm, gutter 16 mm: 30 pt body did not fit three columns.
- Fig. D (Ward-merge curves) and Fig. F (web-demo screenshot) dropped for space; Fig. G kept (now the only screenshot pair), so figure letters A, B, C, E, G remain.
- Fig. A drawn as two panels: pheno_inset.png (outlined areas) + new inline-SVG NDVI curves from method.json (pair.a.mean, pair.b.mean, FR_49917).
- References stay numbered [1]-[5], [7], [11], [12] as cited. Equations broken over two lines to fit the column.
- Rebuild: docs/poster-v2/scripts/build.sh; fit check: scripts/measure.sh.


## 10. Fix log (round 2)

- References renumbered 1-8 in order of first citation: [1] AI4Boundaries, [2] Kerner (FTW), [3] Wang, [4] Watkins (CEWS), [5] scikit-image, [6] scikit-learn, [7] Achanta (SLIC), [8] Ward. References moved to the bottom of column 3 (21 pt; about 5 pt at A4, a known legibility limit at A4 viewing, fine at A0 print).
- 16,322 and 88 sourced: method.json counts (superpixels 16322, A6 88).
- Austria single month: the Austria row of Table 2 (0.1035 [0.0905, 0.1163], 0.0682) is the parameters-frozen-on-French-validation reading (results/at/test/read_2/tables.md:3, P-T-S), whose single month is the French-chosen July. April belongs only to the Austria-local re-selection row (0.0846), which is not on the poster, so no Austria validation number appears. Table 2 now says "French-chosen July".
- Fig. G: screenshots cropped to the map area, red "UNSCORED: no reference parcels" banner added.
- Fig. E: x-axis 0-0.35 "Object F1" added; B and C6 in teal (other methods), A1 navy, A6 gold.
- Key tile 3 now "0 labels" (used by the method).
- Fig. B month labels enlarged to 28 pt. Body text reduced 27 to 25 pt (captions 22 pt) to fit; Table 2 sits at the top of column 3 as "7 Results (continued)". A reading-order line sits above the columns.


## 11. Plain-language layer (round 3)

Request: "define the numbers, maths, and the graphs more in easier language, so even layman and
professor both can understand". Rule for the builder: keep every formula and number exactly as it
is; add the lines below next to them. No new numbers: every number below already appears above,
with its src. Style: plain-language lines in italic or a smaller "In words:" lead-in, same colour as
body, body ≥ 25 pt, captions ≥ 22 pt (do not go below the round-2 sizes).

### 11.1 Cuts (make room first)

- CUT the reading-order line above the columns ("Read the sections in order 1 → 10 ..."). The
  circled section numbers already give the order.
- CUT the line under the §④ comparison box ("Labels here only chose 3 settings ...") — it repeats
  key tile 3 and the abstract. The integrity statement stays in the abstract, tile 3 and §⑩.
- CUT in §⑤ the implementation line's tail "CPU only, nothing trained." (said in tile 3 and §④);
  keep "Python; scikit-image slic and graph, scikit-learn clustering [5, 6]."
- CUT in §⑤ Fig. C caption ", from method.json" (the numbers keep their src comment).
- §⑩ bullet 2 ("Labels chose 3 settings; the method itself never sees them.") CUT — same fact as
  tile 3. Keep bullets 1 and 3.
- Shorten §② bullet 1 to "Find fields by clustering only: SLIC then Ward merging (both explained in ⑥)."
- If still over the limit: shorten §① first paragraph to "Field maps underpin crop statistics [1];
  trained networks need boundary labels that most of the world lacks [2, 3]."

### 11.2 Key-number strip: add one plain line under each label (22 pt, italic)

| Tile | Add underneath |
|---|---|
| +0.1432 | "Six months doubled the F1 score of one month (0.1408 → 0.2840): far more fields found as one piece, with fewer invented." <!-- src: results/test/read_1/tables.md T1 A1, A6 masked --> |
| +0.1035 | "Moved to another country with no re-tuning, the gain stayed." |
| 0 labels | "No one drew fields for it to learn from; it groups pixels that behave alike." |
| 549 | "Test tiles of 2.56 × 2.56 km, each marked only once, so the score could not be tuned to them." <!-- src: §③ tile size; tables.md:5, at tables.md:3 --> |

Strip footnote (one line under the four tiles, 22 pt): "**F1** is a score from 0 to 1: how many
real fields the method found as one piece, balanced against how many it invented. A field counts
as found when the outline overlaps the real one by more than half (IoU > 0.5). **CI** = the range
the true value plausibly lies in (95%)." <!-- src: results/test/read_1/tables.md:5 "IoU > 0.5 strict" -->

### 11.3 Key terms box (new; column 1, directly after §③ Table 1 / Fig. B, light-grey box, 22 pt, heading "Key terms")

- **NDVI**: a greenness score per pixel, from −1 to 1; growing crops score high, bare soil low.
- **Superpixel**: a small patch of neighbouring pixels that look alike over the season (SLIC makes them).
- **Ward merging**: joins the two neighbouring patches whose union stays most uniform, again and again.
- **Threshold τ**: the "stop" level: when the cheapest merge would cost more than τ, merging stops.
- **Validation vs test**: validation tiles were used to choose settings; test tiles were kept closed and scored once.
- **F1**: 0 to 1; fields found as one piece, balanced against fields invented.
- **Masked / unmasked**: masked scores only inside the farmland that farmers declared; unmasked scores the whole tile, so anything outlined on roads, woods or towns counts against us.
- **CEWS-inspired baseline**: a comparison method that finds fields from edges (sharp changes between pixels) instead of grouping pixels [4].

### 11.4 Maths section ⑥: "in words" before each formula, meaning after each number

Insert directly under the tile line (one line, 22 pt) — **Symbols**: "f(p) = the pixel's six NDVI
values (scaled by 1/√6); μ = a region's average curve; n = number of pixels in a region; S = spacing
of the starting centres in pixels; m₀ = how much the season curve counts against distance; τ = stop
level; Δ = cost of a merge."

Before the SLIC formula: "*In words:* each pixel joins the closest centre, where 'close' mixes
how alike the season curves are and how far apart they are on the ground."

After "Runner-up centre 2363: 0.551614, so P₁ joins 2362." add: "*Meaning:* 0.155592 is the
smallest score, so the pixel joins centre 2362; the runner-up's score is more than three times larger."
<!-- src: 0.551614 / 0.155592 = 3.55, numbers from worked-maths.md:110-115 -->

Before the Ward formula: "*In words:* merging two regions costs how much more mixed the joined
region becomes; big regions and very different curves cost more."

After merge 2502: "*Meaning:* joining these two regions raises the mix inside them by 0.996, just
under the limit 1, so they merge."

After merge 2503: "*Meaning:* the next cheapest join costs 1.0137, over the limit, so merging stops."

Result line becomes: "Result: 2,584 superpixels − 2,503 merges = **81 segments**: the method's
81 fields on this tile."

### 11.5 Charts and tables: "How to read" + "What it shows"

**Fig. A** caption, append: "How to read: each line is one area's greenness through the season;
where the lines part, the fields differ."

**Fig. B** caption, append: "Read the colour bar: higher NDVI = greener crop; low = bare soil or harvested." (builder: match the wording to the colour bar actually rendered)

**Fig. C** caption, prefix: "Left to right: the July photo, small look-alike patches, patches
merged into fields, final outlines."

**Fig. E** — add above the chart (22 pt):
"How to read: each bar is a method's F1 (longer = more fields found correctly). Dark bar = scored
inside declared farmland only (masked); light bar = scored over the whole tile (unmasked)."
Caption becomes: "Fig. E. What it shows: six months (gold) double one month (0.1408 → 0.2840)
Inside declared farmland ours roughly equals boundary-first (0.2840 vs 0.2833) and is below the edge baseline (0.3050); over the whole tile ours (0.1988) beats the edge baseline (0.1802) but is just below boundary-first (0.2059). France test, scored once. A6 95% CI 0.2676–0.3002. Large,
clean European parcels: this validates the pipeline; it does not settle small farms."
<!-- src: results/test/read_1/tables.md T1 A1, A6, B, C6; CI from T1 -->

**Table 2** — add one line above it: "How to read: each number is F1 with six months minus F1 with
one month; above 0 means six months did better. Brackets = the range of plausible values."
Add one line under the table (with "* 97.5% CI."): "**SUPPORTED** = the whole range is above
zero, so the gain is real, not luck. Masked = inside declared farmland; unmasked = whole tile."

**Fig. G** caption, append: "How to read: on the left, outlines follow the large fields; on the
right, many small farms are merged into one outline."

### 11.6 Discussion ⑧ plain-word edits (no number changes)

- Bullet 3: "**Not the best everywhere.** Inside declared farmland the edge baseline scores higher
  (0.3050); over the whole tile ours is higher (0.1988 vs 0.1802), because it outlines less
  non-farm land."
  <!-- src: tables.md T1 C6, A6; causal clause backed by T1 FP_unmasked A6 30073 vs C6 49902 (not printed). The "because" clause: unmasked counts outlines outside farmland as errors (tables.md:9 FP_masked vs FP_unmasked columns); builder: drop the "because" clause if Fatimah prefers no causal claim. -->
- Bullet 4: replace "segments under 2 ha" with "segments under 2 ha (smaller than about three
  football pitches)". Keep "Unscored."


## 12. Builder deviations (round 3, as rendered)

- Plain-language layer from section 11 applied. Line heights tightened (body 1.2), KaTeX scale 0.9em, plain-language lines 22 pt italic; body stays 25 pt, captions 22 pt.
- Key terms: "F1" entry dropped (defined in the strip footnote under the key tiles). Fig. E in-chart title removed (title moved into caption); chart rows compacted.
- §6 tile line merged with the Symbols line; "Merge 2502/2503" labels moved inside the formulas. Discussion bullets 1 and 2 merged. Fig. G images cropped to 60 mm height. Reference titles shortened ("et al."), same sources.
- Table 2: Austria row label shortened to "Austria (280)"; "French settings, French-chosen July" moved to the footnote.
