# Demo visualisations: build spec

Status: Proposed. This spec covers new charts and image figures for "How it works" (`/method/`), for the map
dashboard (`/` and `/unlabelled/`, the right-hand panel and the field popups), and a polish of `/about/`. It is
written for a builder (code) and a reviewer (checks). Where it conflicts with `demo-ui-redesign.md`, the hard
rules of that file (section 2) still win; this spec adds to them and does not relax any of them.

Facts marked **[measured]** were checked by running the frozen pipeline (image only) or by reading the demo
database and the prediction GeoJSON while this spec was written. The builder recomputes them and a test checks
each one; if a recomputed value differs, the test fails and the builder reports it. The builder must not
quietly change the text.

---

## 0. Integrity rules for every chart (blocking)

These come before anything else. A chart that breaks one of them is not shipped.

1. **No new label read.** No figure, number or chart is computed from reference parcels, masks or labels of
   any split. That includes the exported reference layers (`ref.geojson`) and **the label-derived properties
   inside prediction GeoJSON**. Every `pred_*.geojson` in a labelled run has these properties, all computed
   from reference parcels: `status`, `matched_ref`, `iou`, `best_for_refs` and `under_seg`. The vizdata code
   reads prediction features only through one whitelist function, `vizdata.common.pred_props(feature)`. It
   returns exactly `chip_id, arm, label, area_px, area_ha, touches_frame, ndvi_mean`, and nothing else is
   ever read. A test proves this (section D.3, V1–V3).
2. **Image-derived data only, computed afresh.** These are allowed: Sentinel-2 composites, NDVI, SLIC
   superpixels, the Ward merge log, and A1/A6/C6 label rasters. Each is produced by existing `src/fieldseg`
   functions, used read-only with the frozen settings of `configs/frozen_v3.json`. No setting other than a
   frozen one is ever shown as the method.
3. **Scores are shown, never recomputed.** Score numbers come from only two places:
   - the stored per-tile scores already in the demo database, `ChipScore`, which `/api/<run>/chips.geojson`
     already returns to the browser;
   - the test tables already written, `results/test/read_1/tables.json` and
     `results/at/test/read_2/tables.json`.

   Builders copy whitelisted keys from them. No chart draws a mean, median or other pooled statistic of
   per-tile F1. A mean of tile F1 values is not the pooled F1 on the method page, and showing one would
   create a new, unlabelled number.
4. **Every masked F1 shown has its unmasked F1 beside it** (demo-ui-redesign 2.1). This applies to the
   results charts and to the tile distribution chart.
5. **Labels on scores.**
   - French validation scores, per tile or pooled, always carry "Selection number, not a result".
   - Test numbers carry "Test split, read once".
   - **No Austrian validation number appears in any form.** `results/at/test/read_2/tables.json` contains
     one, inside `extra_rows` (id `D-VALTEST`, value 0.2077). The results builder never reads `extra_rows`,
     `sentences` or `descriptive`, and test V5 puts a trap value there.
   - Punjab and the large-area blocks are unscored. Their charts are image-only and say "No ground truth".
6. **Content.**
   - No person names. No 2020s calendar dates in any rendered text, JSON or SVG, and no `generated` or
     timestamp key in any viz file. The 2019 imagery months are fine.
   - No "GO", no "ruling", no approval ids.
   - Keep the wording locks:
     - A1 is "the single month selected on validation (July)", or "(April)" for Austria local settings.
     - C6 is a "CEWS-inspired re-implementation".
     - A6-px always carries "(pixel-level Ward, designed after the French test read)".
     - Never write "best single date" (the C1 box quote is the one exception).
   - The word "phenology" stays out of `map.js`, `map.html`, `unlabelled.html` and every `_*.html` partial.
     The existing test `test_no_phenology_and_wording_locks` enforces this; dashboard text says "greenness
     through the season". `/method/` may use the word.
7. **Segments are not fields.** Captions say "segment", or "field found by …" where the existing popup
   wording does. No caption claims a segment is a real field or that a border is real; no label was read to
   draw these charts. Segment size is "the size of what the method drew", never "field size".

---

## 1. Where things go (files)

| Path | New/edit | What |
|---|---|---|
| `vizdata/__init__.py`, `vizdata/common.py` | new | paths, `pred_props` whitelist, rounding, size classes, read-only sqlite helper, PNG writer |
| `vizdata/method_figs.py` | new | CLI: Part A image panels and curve JSON (reads 37 + 1 raw validation images, image only) |
| `vizdata/results_figs.py` | new | CLI: Part A results JSON from the two `tables.json` files (whitelisted keys) |
| `vizdata/dashboard.py` | new | CLI: Part B per-run JSON and `regions.json` from the demo DB and the prediction GeoJSON |
| `vizdata/tests/test_*.py` | new | pytest, section D.3 |
| `webapp/fieldmap/static/fieldmap/viz/method/` | new output | PNG panels + `method.json` + `results.json` |
| `webapp/fieldmap/static/fieldmap/viz/runs/<run_id>.json` | new output | one per run, Part B |
| `webapp/fieldmap/static/fieldmap/viz/regions.json` | new output | Part B region comparison |
| `webapp/fieldmap/static/fieldmap/vizkit.js` | new | hand-written SVG helpers (scales, axes, tooltip), ES5, no library |
| `webapp/fieldmap/static/fieldmap/method-viz.js` | new | draws the Part A charts |
| `webapp/fieldmap/static/fieldmap/viz.css` | new | chart styles (loaded by method, map, about) |
| `webapp/fieldmap/static/fieldmap/map.js` | edit | popup sparkline, panel charts (Part B) |
| `webapp/fieldmap/templates/fieldmap/method.html` | edit | `<figure>` blocks (Part A) |
| `webapp/fieldmap/templates/fieldmap/_panel.html` | edit | chart containers (Part B) |
| `webapp/fieldmap/templates/fieldmap/about.html`, `views.py` | edit | Part C; `vizUrl` in the page config |
| `webapp/fieldmap/tests.py` | edit | section D.3 |
| `docs/design/method-page-content.md` | edit | add the figure captions with `src:` comments |

**Why static files and not a view.** Viz JSON and PNGs are served by Django's static handler. No view opens
them, so `test_no_view_opens_an_image_or_a_mask` stays unchanged and true. That test asserts that views open
only `.geojson`/`.png` files from the data directory.

The view does exactly one new thing. It puts `vizUrl` into the page config if
`django.contrib.staticfiles.finders.find("fieldmap/viz/runs/<run_id>.json")` finds the file, and `null`
otherwise. `finders.find` checks that the file exists; it does not open it. The JS therefore never requests a
missing file, which would put a 404 in the console.

**Output size budget: under 6 MB in total, against a hard limit of 60 MB.**
- Part A PNGs: about 13 files of 384² or 512² pixels, about 2.5 MB.
- `method.json`: under 80 KB. `results.json`: under 20 KB.
- Run JSONs: about 0.5 MB together. `regions.json`: under 10 KB.

**Runtime.**
- `method_figs.py`: about 2–3 minutes, single process. A6 + A1 take about 3 s per tile **[measured]**, over
  37 tiles for the pair rule plus the pipeline tile.
- `results_figs.py`: under 1 second.
- `dashboard.py`: 1–3 minutes, single process. It reads about 70 MB of prediction GeoJSON, one file at a time.
- Peak memory is under 1.5 GB. Check `free -g` first. Run nothing in parallel with another heavy job.

How to run, from the project root:

```
.venv/bin/python -I -B -m vizdata.method_figs  --root "$PWD" --out "webapp/fieldmap/static/fieldmap/viz/method"
.venv/bin/python -I -B -m vizdata.results_figs --root "$PWD" --out "webapp/fieldmap/static/fieldmap/viz/method"
.venv/bin/python -I -B -m vizdata.dashboard    --root "$PWD" --db "webapp/db.sqlite3" --out "webapp/fieldmap/static/fieldmap/viz"
```

`-m` needs the root on `sys.path`, but `-I` drops the current directory from it. Each module therefore adds
`--root` and `<root>/src` to `sys.path` itself, the same pattern the existing scripts use. Paths are always
arguments. Only the files named in this spec are read under `data/raw/`. The sqlite file is opened with
`sqlite3.connect("file:...?mode=ro", uri=True)`.

matplotlib 3.8.4 and scikit-image 0.20.0 are already in `.venv` **[measured]**. No new dependency is needed.
PNGs are written with matplotlib's `imsave` or by direct array composition; no figure chrome goes into the
PNGs. All axes, titles and legends are HTML/SVG, so they stay sharp and are easy to check.

---

## 2. Visual system for charts

Charts follow the dataviz method: form first, then colour, validated. The site has **light mode only**, so
no dark theme is drawn. Chart surface `#FFFFFF`; page canvas `--canvas #EDF0EA`.

| Role | Value | Notes |
|---|---|---|
| A6 (our method) | `#257de0` (blue, slot 1) | |
| A1 (single month, July) | `#f47230` (orange, slot 2) | |
| C6 (CEWS-inspired re-implementation) | `#00b894` (aqua, slot 3) | The three arm hues validated as a set **[measured]**: worst adjacent CVD ΔE 12.6, normal-vision ΔE 28.1. Orange and aqua are under 3:1 on white, so the relief rule applies: always direct-label them and keep a table view. |
| Every other arm | `#8A958E` (de-emphasis grey) | emphasis form |
| Segment pair in the season figure | segment "a" `#6a4ce2` (violet), segment "b" `#f2a600` (yellow) | Validated as a pair **[measured]**: CVD ΔE 39.5, normal ΔE 43.9. Yellow is 2.05:1 on white, so both lines are direct-labelled and the chart has a table view. Kept distinct from the arm hues so a segment is never read as an arm. |
| Ordinal size classes (XS, S, M, L) | `#84b9f3`, `#338ced`, `#1b64be`, `#0e3d7e` | Blue ramp, validated `--ordinal` **[measured]**: monotone and single hue; the light end is 2.06:1. |
| "Cut by the tile edge" class | `#D6DCD3` fill with 45° hatch `#9AA59E` | not part of the ramp: unknown true size |
| Text | `--ink #16261F`, `--ink-2 #4A5A52`, `--muted #5F6D65` | never the series colour |
| Grid / axis | `#E7E7E7` hairline / `#C2C2C2` | |
| Zero line (contrasts) | `#16261F`, 1.5 px | |
| NDVI images | viridis, −0.2 to 1.0 | the same 9 stops as `map.js` `VIRIDIS`, and the same colour bar as the map legend |

**Type and marks.**
- System sans (Lato/Ubuntu as in `map.css`) at 12–13 px in charts. Tabular numbers on axes and tables.
- Lines 2 px. Markers ≥ 8 px. CI whiskers 2 px with 6 px end caps. 2 px white ring on overlapping dots.

**Hover layer.** Every SVG chart has one.
- A per-mark tooltip, a single `<div class="viz-tip" role="tooltip">` positioned near the pointer. Hit
  targets are invisible circles or rects at least 16 px.
- Each mark has `tabindex="0"` and an `aria-label` with the same text, so the chart works with a keyboard.
- Line charts use a crosshair on the nearest month.
- Every chart also has a table view, either a `<details><summary>Numbers</summary><table>`, or, for the
  results charts, a link to the existing table that already holds the numbers.

**Figure anatomy.** Every figure on `/method/` uses this structure:

```html
<figure class="viz" id="fig-…" data-badge="…">        <!-- badge only for scores: test / selection / unscored -->
  <figcaption><strong>Figure N. Title</strong></figcaption>
  <div class="viz-body">…PNG panels or <svg> drawn by method-viz.js…</div>
  <p class="viz-read"><strong>How to read this.</strong> …</p>
  <p class="viz-shows"><strong>What it shows.</strong> …</p>
  <noscript><p class="viz-fallback">This chart is drawn by a script served from this site. The numbers are in Table K.</p></noscript>
</figure>
```

- The badge styles reuse the existing `figure.tbl-test` / `.tbl-sel` / `.tbl-unscored` badges, with the same
  colours and words.
- Panel sizes are fixed in CSS. At widths of 1,024 px or less, image strips wrap to 3 columns and SVGs scale
  through `viewBox` with `width:100%`.

---

## Part A: figures for `/method/` ("How it works")

### A.0 Which tile, and why it is not FR_69573

The task description preferred FR_69573, the worked-maths tile. It does not work for figures A1, A2 and A4:

- Its NDVI barely changes over the season. The tile mean is 0.71, 0.69, 0.66, 0.69, 0.69, 0.69 for
  March to August **[measured]**, so six monthly panels look the same.
- Its clearest pair of neighbouring A6 segments differs by at most 0.107 over the season, against a
  within-segment spread of about 0.099 **[measured]**. A chart built on that pair would show noise, not
  the point of the method.
- It has no exported map layers, so a reader cannot open it on the map.

**Pipeline tile: FR_49917**, a French validation tile, image only. It is chosen by a fixed rule that reads
no label:

- **Pool:** the 37 French validation tiles that have an exported A6 layer in the France validation run. That
  is the run built from `frozen_v3.json`, currently `val-5582f6e8ad5e`; take the `Layer` rows with
  `kind = "pred"` and `arm = "A6"`. Using this pool means the reader can open the tile on the map.
- **Segments:** on each tile, compute the A6 and A1 label rasters with the frozen settings
  (`track_a.segment_track_a` on `features.feature(ndvi_stack, …)`, A6 on all six months, A1 on month index 4,
  which is July).
- **Candidate pairs** (a, b) of A6 segments must meet all of these:
  1. They share at least 20 4-neighbour pixel pairs across their border.
  2. Both have at least 200 px.
  3. Their mean July NDVI differs by less than 0.03.
  4. The most common A1 label inside a equals the most common A1 label inside b, so A1 draws them as one.
- **Score:** `max_m |μa,m − μb,m| / max(mean_m σa,m , mean_m σb,m)`, where μ and σ are the per-month mean and
  standard deviation of NDVI over the segment's pixels.
- **Pick** the highest score. Ties are broken by file_id, then (a, b).

**Result [measured]:** FR_49917, A6 segments 18 and 50, score 9.17. The runner-up is FR_51498, at 9.05.

| | Segment "a" (label 18) | Segment "b" (label 50) |
|---|---|---|
| Pixels (ha) | 1,633 (16.33 ha) | 1,998 (19.98 ha); touches the tile's east edge |
| Mean NDVI, Mar … Aug | 0.838, 0.819, 0.815, 0.838, **0.854**, 0.824 | 0.521, 0.681, 0.825, 0.883, **0.865**, 0.831 |
| SD within segment | 0.061, 0.046, 0.031, 0.012, 0.013, 0.011 | 0.045, 0.068, 0.050, 0.014, 0.016, 0.015 |
| Under A1 (July only) | all 1,633 px in A1 segment 54 | 1,885 of 1,998 px in A1 segment 54 |

On the whole tile, A6 draws 88 segments, A1 95 and C6 210. These equal the `n_features` of the exported
layers `val/FR_49917/pred_A6|A1|C6.geojson` **[measured]**, so the rerun reproduces the export.

Every Part A caption on this tile carries this sentence:

> "Tile FR_49917 (French validation tile, image only, 2019). The tile and the pair of segments were picked by a fixed rule that reads no label (the clearest case among 37 tiles): an illustration, not a typical case."

The figures name the segments "a" and "b"; raster ids are kept only in the JSON.

**FR_69573 keeps its role in section 6.** Figure A3b (P2) draws the merge curve for the worked example on that
tile, with the label-free settings that the worked maths uses.

`method.json`, written by `method_figs.py`, has this schema:

```json
{
  "schema": 1,
  "tile": "FR_49917", "pool_size": 37, "frozen_sha256": "5582f6e8…",
  "pair_rule": {"min_px": 200, "min_border": 20, "max_july_gap": 0.03, "score": 9.17, "runner_up": ["FR_51498", 9.05]},
  "crop": {"row0": 24, "col0": 128, "size": 128, "scale": 3},
  "counts": {"A6": 88, "A1": 95, "C6": 210, "superpixels": 16322},
  "pair": {"a": {"label": 18, "px": 1633, "mean": [6], "sd": [6]}, "b": {"label": 50, "px": 1998, "mean": [6], "sd": [6]},
           "a1_shared_label": 54, "a1_share": {"a": 1.0, "b": 0.943}},
  "context": [{"label": 8, "px": 2884, "mean": [6]}, {"label": 13, "px": 1936, "mean": [6]}],
  "merge": {"tau": 0.6812920690579608, "n_sp": 16322, "k_stop": 16234, "segments_at_stop": 88,
            "cost_last_done": 0.6715, "cost_first_not_done": 0.6899, "n_decreases": 1852,
            "envelope": [[segments, min_cost, max_cost], …], "exact_tail": [[segments, cost], …]},
  "merge_worked": {"tile": "FR_69573", "arm": "A6-LF", "N": 3000, "tau": 1.0, "K": 2583, "k_tau": 2503, "segments": 81, "...": "same fields"}
}
```

All floats are rounded to 4 decimals, except `tau`, which keeps the exact value from the freeze.

### A1. Figure 1: the pipeline on one tile (P0)

**Where:** `/method/` section 5, directly under the `<h2>` and before 5.1. It shows the whole pipeline before
the details.

**Same crop and scale in every panel.**
- The crop is 128 × 128 px (1.28 km), centred on the shared border of segments a and b and clamped to the
  tile: rows 24–151, columns 128–255. This follows from the rule "centroid of the border pixels, clamped".
  The builder computes it and does not hard-code it; the values here are for checking.
- Every panel is rendered from the native 256 × 256 arrays at 3× with nearest-neighbour upscaling, giving
  384 × 384 px PNGs. Never reuse the demo PNGs: they are reprojected (273 × 274) and misalign with
  native-grid label rasters.
- Each panel shows a 500 m scale bar in HTML (50 px native = 150 px), bottom-left.

**Layout.** At 1,440 px the strip fills the 960 px text column; panels display at 150 px (row 1) and
220 px (row 2).

- Row 1: "Six monthly greenness images (NDVI), 1 March – 1 August 2019". Six panels
  `strip_ndvi_m0…m5.png`, with month labels under them. One shared colour bar uses the same gradient as the
  map legend, with the ends "bare or low (−0.2)" and "dense green (1.0)".
- Row 2 has five panels:
  1. `strip_locator.png`: the whole tile in true colour, downscaled to 192 px, with the crop drawn as a
     2 px yellow `#FFD166` rectangle. Label "Whole tile, 2.56 km (the other panels show the box)". This is
     the one panel at a different scale, and the label says so.
  2. `strip_truecolour.png`: "True colour, 1 July 2019", from B4/B3/B2. Stretch each channel to its
     2nd–98th percentile over the **whole tile** and clip.
  3. `strip_superpixels.png`: "Step 1: SLIC superpixels". 1 px white boundaries over the July NDVI shown in
     grey. A 24 × 24 px native zoom inset at 8× (192 px) sits in the top-right corner with a 1 px ink border
     and its own scale bar (50 m = 5 px native = 40 px). Caption line: "At the frozen setting N = 12,000 the
     superpixels are tiny (16,322 on this tile, about 4 pixels each), so almost all grouping is done by the
     merge in step 2. The inset zooms in on the boundary."
  4. `strip_segments.png`: "Step 2: Ward merge, stopped at τ = 0.6813". Each A6 segment is filled with an
     identity colour, `PALETTE[fnv1a("FR_49917:" + label) % 8]`, using the same palette and hash as
     `map.js`. White 1 px borders.
  5. `strip_outlines.png`: "Result: 88 segments (A6)". White 1 px outlines on the true colour. Segments a
     and b are outlined 2 px in violet and yellow, with a 1 px white halo, and labelled "a" and "b" in HTML
     over the panel. This links to Figure 2.

**How to read this.** "Every panel shows the same 1.28 km square of one tile at the same scale. The top row
is the input: six greenness images, one per month. The bottom row follows the method: tiny superpixels, then
merging of neighbours until the next merge would cost at least τ, then the final outlines."

**What it shows.** "Two neighbouring segments, a and b, look alike in July (bottom row, true colour) but
differ in March and April (top row). The six-month method draws a border between them. Whether that border
is a real field edge is not checked here: no label was read to make this figure." Then the tile sentence
from A.0.

### A2. Figure 2: two neighbours, one month alike, a season apart (P0)

**Where:** section 1, after the paragraph "Why one image is not enough". Add a link "(Figure 2)" in that
paragraph.

**Form.** A line chart (change over time), with two highlighted series and two grey context series
(emphasis form), plus a small map inset to its right.

- **x:** month, an ordinal axis of 6 points labelled Mar, Apr, May, Jun, Jul, Aug with "2019" under the
  axis. Title "Month (2019 composite)".
- **y:** "Mean NDVI of the segment (unitless)", domain 0.3–1.0, ticks every 0.1. The axis does not start at
  0; NDVI has no meaningful zero for this comparison, and the axis is labelled.
- **Series:**
  - Segment a: violet, 2 px line, 8 px dots, ±1 SD band at 15% opacity.
  - Segment b: yellow, same marks, with a `#B37A00` 1 px outline on the dots so they read on white.
  - Two context neighbours of a or b (labels 8 and 13, the two largest other neighbours): thin 1.5 px grey
    `#9AA59E` lines, no band. Direct label "other neighbours".
- **July:** a vertical band `#F0F2EC` labelled "A1 sees only this month". The gap of 0.011 is printed at the
  July point: "0.854 vs 0.865".
- **Direct labels** at the right end: "a (16.3 ha)" and "b (20.0 ha)". Legend row above the plot: a, b,
  other neighbours.
- **Hover:** a crosshair on a month shows a tooltip with the month, a mean ± SD, b mean ± SD, and the gap.
- **Inset:** `pheno_inset.png`, 220 px wide. The Figure 1 crop in true colour, with a and b outlined in
  their colours, and the A1 segment 54 outlined as a 2 px dashed white-over-black line. Label: "Dashed: the
  one segment A1 (July only) draws over both."
- **Table view:** `<details>` "Numbers" with 6 rows × (a mean, a SD, b mean, b SD).

**How to read this.** "Each line is the average greenness of one segment drawn by the six-month method, month
by month. The shaded band is the spread of pixels inside the segment (±1 standard deviation)."

**What it shows.** "In July the two neighbours are almost equally green (0.854 and 0.865; close, not
identical), and the one-month method, which sees only July, draws one segment over both. In March they are
far apart (0.84 against 0.52), so the six-month method separates them. This is the best case among 37 tiles:
before the method was built, a check on French validation parcels found that only about 60% of neighbouring
parcel pairs differ by more than their internal noise even with six dates (Section 12)." Then the tile
sentence. The 60% figure is the C1 caveat number already on the page.

### A3. Figure 3: the Ward merge curve and the stop (P0)

**Where:** section 5.3, after the paragraph "The stopping threshold τ".

**Form.** A scatter or envelope of merge cost against the number of segments left, on log–log axes.

- **x:** "Segments left after the merge (log scale)". Runs from 16,322 on the left to 1 on the right, so
  the chart reads in merge order. Ticks at 10,000, 1,000, 100, 10 and 1.
- **y:** "Ward merge cost Δ (log scale, mean squared NDVI difference × pixels)". Costs span about 2e-6 to
  about 340 on this tile, so the domain is 1e-6 to 1e3 with ticks at each decade.
- **Marks:**
  - From 16,322 down to 400 segments: a min–max envelope in 600 log-spaced bins, drawn as grey `#C9D0C6`
    vertical 1 px bars.
  - From 400 to 1 segment: every merge as a 3 px grey `#8A958E` dot (`exact_tail`).
  - τ: a dashed horizontal line `#16261F`, labelled "τ = 0.6813 (frozen)".
  - The stop: an 8 px ink dot with a white ring at (88, 0.6899), labelled "first merge costing ≥ τ: not
    done → 88 segments". A short vertical dotted line drops to the x axis at 88.
- **Hover:** each tail dot shows "after this merge: n segments; cost c", and each envelope bin shows its
  range.

**How to read this.** "Each mark is one merge of two neighbouring regions, in the order the method makes
them. Moving right, fewer segments remain. The height is how much the merge adds to the within-segment
spread."

**What it shows.** "Most merges are almost free (far below τ): they join superpixels inside the same patch of
land. The replay stops at the first merge whose cost reaches τ, leaving 88 segments on this tile (the last
merge made cost 0.6715, the next would cost 0.6899). The costs do not rise smoothly (on this tile a merge is
cheaper than the one before it 1,852 times), which is why the method stops at the first crossing instead of
dropping every merge above τ." Add a note: "This curve uses the frozen A6 settings (N = 12,000, τ = 0.6813).
The worked example in Section 6.3 uses the label-free settings (N = 3,000, τ = 1.0) on another tile, so its
counts differ."

**A3b (P2).** The same chart for FR_69573 with A6-LF settings, placed in section 6.3 under the worked merges.
Its numbers must equal `docs/worked-maths/values.json` section `d`: K = 2,583 merges, stop index 2,503,
81 segments. Test V8 checks this, so the figure doubles as a check of the builder.

### A4. Figure 4: one month against six months on the same tile (P0)

**Where:** section 5.4, after the paragraph "A6 is the designated method by design…".

**Form.** Three image panels in one row, all at the same scale: the full tile, 256 px at 2×, giving
512 × 512 PNGs displayed at 300 px. Each panel shows white 1 px segment outlines over the same July true
colour.

1. `a1_full.png`: "A1: the single month selected on validation (July), 95 segments".
2. `a6_full.png`: "A6: six months (our method), 88 segments".
3. `c6_full.png`: "C6: CEWS-inspired re-implementation, six months, 210 segments".

On every panel, the Figure 1 crop is a dashed yellow box. On A1, the segment 54 outline is dashed white over
black. On A6, a and b are outlined in their figure colours.

Each panel title carries a coloured 10 px square in its arm colour (blue, orange, aqua). The colour belongs to
the title, not the outlines, which stay white so the image stays readable.

**How to read this.** "The same tile and the same image under all three. Only the outlines change: they are
what each method drew. A1 is the same code as A6, given one month instead of six."

**What it shows.** "A1 draws about as many segments as A6 (95 against 88) but puts them in different places:
inside the yellow box it draws one segment over a and b, where A6 draws a border. C6, an edge-based method,
cuts this tile into more, smaller pieces. No scores are shown and no label was read: whether each extra
border is a real field edge is what the test scores in Section 11 measure over 269 tiles."

### A5. Results charts from numbers already on the page (P0)

Data comes from `results.json`, built by `results_figs.py`. It copies **only** these paths. Lists are
`[point, lo, hi, n_nan]`; only the first three are used.

**France, from `results/test/read_1/tables.json`** (pin its sha256 in `results.json` as `src_sha256.fr`):
- `T1.arms[arm].F1_masked`, `T1.arms[arm].F1_unmasked`, `T1.arms[arm].TP`, for all 20 arms.
  `T1.meta.n_chips` (269) and `T1.meta.n_scored_reference_parcels` (28,888).
- `T5.arms[arm].recall_{XS,S,M,L}` for A6, A1, C6, Amean and B, and `T5.n_b`.
- `h1_four.{tile_masked, tile_unmasked, block_masked, block_unmasked}.{point, lo, hi, outcome}`, and
  `h1_four.verdict`.
- `test_exclusions`: counts by reason only, never the ids.

**Austria, from `results/at/test/read_2/tables.json`** (pin `src_sha256.at`):
- `stats["H-T"]` and `stats["H-L"]`, components "1".."4": `point`, `ci975`, `ci95`.
- `items["H-T"].declared` and `items["H-L"].declared`. `n` (280).
- Component order, checked against Table 10 on the page: 1 = masked tile, 2 = unmasked tile,
  3 = masked block, 4 = unmasked block.
- **Never** read `extra_rows`, `sentences`, `descriptive` or anything under `items` other than the two
  declared outcomes.

**Austria counts:** 319 tiles in the split, 7 with no declared parcels, 32 removed by the tile rule, 280
scored. They come from `results/at/test/read_2/summary.json` keys `n_scored`, `n_empty` and
`chip_rule_and_load_exclusions` (count of keys only).

**Arm display names.** `results.json` carries `labels`, the short human names of `map.js` `LABELS`:
- "A6 (our method)".
- "A1 (the single month selected on validation (July))".
- "C6 (CEWS-inspired re-implementation)".
- Flags such as "[edge-limited (N)]" from `T1.meta.labels` go into the tooltip, unchanged.

#### A5a. Figure 5: object F1 per arm, France test (P0)

**Where:** section 11b, directly after Table 2. Badge "France test split, read once".

**Form.** Dot-and-whisker, two small multiples side by side with a shared x domain: left "Masked object F1",
right "Unmasked object F1". The two measures are never on one axis.

- **Rows:** 20 arms in 4 groups, with grey group headings:
  - Main: A6, A1, Amean, C6, B, E1, SKW, KM, GMM.
  - Settings chosen without labels: A6-LF, C6-LF-Esp, C6-LF, KM-LF, GMM-LF.
  - Floors: FG, FS.
  - Same grid as the label-free variant: A6@base, C6@base, KM@base, GMM@base.
- **Marks:** A6 blue, A1 orange, C6 aqua, all others grey. Dot 8 px; whisker = 95% tile-bootstrap CI.
- **x:** "Object F1 (0 to 1; 1 = perfect)". Domain 0–0.35, ticks every 0.05, with the note "axis cut at
  0.35; no arm exceeds 0.31".
- **Direct labels:** the A6, A1 and C6 values are printed right of their dots, to 4 dp.
- **Hover:** arm name, F1 [lo, hi], TP, flags.
- **Table view:** "The numbers, with counts, are in Table 2" (an anchor link).

**How to read this.** "Each dot is one method's field-level F1 over all 269 French test tiles; the line
through it is its 95% confidence interval. Masked scoring ignores predicted fields outside declared farmland;
unmasked counts them as errors."

**What it shows.** "Six months (A6, 0.2840) roughly double one month (A1, 0.1408), on both scorings. The
edge baseline C6 is higher on masked F1 (0.3050) but lower unmasked (0.1802 against 0.1988). Every method
has an F1 of 0.31 or more: the absolute level is low (Section 12)."

#### A5b. Figure 6: the H1 contrast, France and Austria (P0)

**Where:** section 12, after the first paragraph ("Six dates beat one, clearly."). Badge "Test splits, each
read once".

**Form.** A forest plot in two panels with **different CI levels, each labelled**:
- Left: "France test, 269 tiles, 95% CI".
- Right: "Austria test, 280 tiles, 97.5% CI (two primary hypotheses)".

**Rows.**
- France: masked tile bootstrap, masked block bootstrap, unmasked tile, unmasked block.
- Austria: the same four for T (French settings), then the same four for L (re-chosen in Austria), under the
  sub-headings "French settings (T)" and "Austrian settings (L)".

The masked and unmasked rows are adjacent, so every masked contrast has its unmasked partner beside it.

- **Marks:** A6-blue dots, 2 px whiskers. A bold zero line, labelled "0 = no difference".
- **x:** "ΔF1 = F1(A6) − F1(A1), object level". Domain −0.02 to 0.16.
- **Right gutter:** the outcome word from the source ("SUPPORTED"), in ink text with a ✓ icon. Never a status
  colour alone.
- **Hover:** point and [lo, hi].
- **Table view:** links to Tables 7 and 10.

**How to read this.** "Each dot is the gain of six months over one month. If the whole line sits right of
zero, the gain is unlikely to be chance. H1 counts as supported only if all four ways of computing it agree."

**What it shows.** "In France and in Austria, with either set of settings, all twelve intervals sit right of
zero. The gain is +0.1432 masked in France, and +0.1035 (French settings) and +0.0846 (Austrian settings) in
Austria."

#### A5c. Figure 7: recall by parcel size, France test (P0)

**Where:** section 11b, after Table 6. Badge "France test split, read once".

**Form.** Dot-and-whisker by ordered category, with thin connecting lines.
- **x:** the four size bins, each labelled with its range and n:
  - "XS under 0.5 ha (n = 10,072)".
  - "S 0.5–2 ha (11,715)".
  - "M 2–10 ha (6,539)".
  - "L 10 ha or more (562)".
- **y:** "Recall: share of declared parcels found (0 to 1)". Domain 0–0.6.
- **Series:** A6, A1 and C6 in their colours, dodged ±10 px, with 95% CIs. Amean and B are available behind
  a "show more methods" toggle, in grey, and are off by default.
- **Direct labels** at the L end. Hover: arm, bin, recall [lo, hi].

**How to read this.** "For each parcel size, the share of declared parcels that a method matched (overlap
more than half). Higher is better."

**What it shows.** "A6 and C6 find about half of the parcels over 2 ha, A1 about a quarter. All three find
almost none under 0.5 ha (A6 0.0197). This is why the Punjab maps, where a typical survey unit is 0.4 ha, show what the method draws but
not that it works there."

#### A5d. Figure 8: from tiles in the split to tiles scored (P1)

**Where:** section 3.2, after the table. No score badge: these are counts.

**Form.** Horizontal bars, one group per set, with stage bars on an ordinal blue ramp. Each bar is labelled
with its count, and the reason text for each drop sits between bars.
- **France test:** 299 in the split → 296 (−3 opened during early exploration) → 269 scored (−12 no
  declared parcels, −1 failed a reference-mask check, −14 removed by the image-only tile rule).
- **France validation:** 281 → 269 (−12 tile rule) → 255 used to choose settings (−14 with no declared
  parcels or not scorable).
- **Austria test:** 319 → 280 (−7 no declared parcels, −32 tile rule).
- No Austrian validation bar: the page shows no Austrian validation counts beyond the split size, and this
  chart adds none.

**How to read this.** "Each bar is a number of 2.56 km tiles. Moving down, tiles are removed by rules fixed
before any score was read; the same rules apply to every method."

**What it shows.** "About one test tile in ten is removed in France and one in eight in Austria. The largest single
cause is the image-only rule (a pixel with no valid month)."

---

## Part B: insight charts on the map dashboard

Principle: **the map stays the hero.** The charts live in the right panel (380 px wide) and in the field
popup. None is drawn over the map, and each sits inside a section that is already there or in one new
collapsible section. Every chart:
- is compact (≤ 340 × 140 px);
- has a one-line title, axis labels with units, a one-sentence "how to read" caption, and a takeaway line
  generated from the data shown;
- says the score kind where scores appear;
- degrades to a muted one-line note when its data is missing.

### B.0 Data: `viz/runs/<run_id>.json` and `viz/regions.json`

`dashboard.py` reads the demo DB read-only, using `ExportRun`, `Chip` and `Layer` rows with
`kind = "pred"`, and each listed `pred_*.geojson`. Features are read **only** through
`vizdata.common.pred_props`. It never touches `ref.geojson`, `ChipScore`, the masks or `data/raw`.

**Size classes** are segment area in pixels. The edges are the same as the parcel bins in Table 6, so the
two can be compared, but the captions say these are segments:
- XS: under 50 px (under 0.5 ha).
- S: 50–199 px (0.5–2 ha).
- M: 200–999 px (2–10 ha).
- L: 1,000 px or more (10 ha or more).
- edge: `touches_frame = true`. These segments are cut by the tile edge, so their true size is unknown.

Edge segments carry 28–44% of the area in every region **[measured]**, so they always get their own class.

```json
{
  "schema": 1, "run_id": "val-5582f6e8ad5e", "manifest_sha256": "44de29b7…", "kind": "val",
  "classes": ["XS", "S", "M", "L", "edge"], "class_px": [50, 200, 1000],
  "tiles": {
    "FR_49917": {
      "A6": {"n": 88, "n_edge": 0, "area_share": [0.0, 0.0, 0.0, 0.0, 0.0],
             "count": [0, 0, 0, 0, 0], "awm_ha": 0.0,
             "ndvi_band": [[q25 × 6], [q50 × 6], [q75 × 6]], "ndvi_tile": [6]},
      "A1": {"…": "…"}, "C6": {"…": "…"}
    }
  },
  "block": {"A6": {"…": "same fields, pooled over the 16 tiles"}, "C6": {"…": "…"}}
}
```

The zeros above are placeholders for the schema; the builder fills real values.

- `area_share`: the fraction of the tile's pixels in segments of each class. The five values sum to 1 ±1e-6.
- `awm_ha`: the area-weighted median area of the **non-edge** segments, in ha. It reads as "half of the
  tile's (inner) area lies in segments of at least this size".
- `ndvi_band`: area-weighted 25th, 50th and 75th percentiles across the segments of that arm, per month, of
  the segment `ndvi_mean`. Weights are `area_px`.
- `ndvi_tile`: the area-weighted mean of the segment means. This equals the tile's mean NDVI.
- `block` is present for block runs only.
- One entry is written for every arm with a `pred` layer, so `^T`/`^L` arms in Austria get their own entries.
- 4 decimals.

`regions.json` has one row per region, for A6. Austria uses A6^T (French settings), so every row has the same
settings.

```json
{"schema": 1, "classes": [...], "groups": [
  {"title": "Our 2019 composites, same recipe", "rows": [
    {"key": "block-fr", "label": "Beauce, France (16 tiles)", "run_id": "block-fr-…", "area_share": [5], "awm_ha": 8.52, "n_tiles": 16, "n_segments": 2282,
     "season": {"median": [6], "q25": [6], "q75": [6]}},
    {"key": "block-at", "label": "Marchfeld, Austria (16 tiles)", "...": "..."},
    {"key": "block-pk", "label": "Sahiwal, Punjab (16 tiles)", "...": "..."},
    {"key": "pk", "label": "Punjab, 6 single tiles", "...": "..."}]},
  {"title": "AI4Boundaries composites", "rows": [
    {"key": "fr-val", "label": "France, 37 validation tiles with map layers", "...": "..."},
    {"key": "at-test", "label": "Austria, 42 test tiles with map layers", "...": "..."}]}]}
```

`season` holds the median and IQR across tiles of `ndvi_tile`.

**Values the builder will reproduce [measured].** A6; area shares are XS / S / M / L / edge.

| Region | XS | S | M | L | edge | awm_ha (inner) |
|---|---|---|---|---|---|---|
| Beauce block | 0.006 | 0.057 | 0.318 | 0.251 | 0.368 | 8.52 |
| Marchfeld block | 0.008 | 0.072 | 0.396 | 0.131 | 0.394 | 5.30 |
| Sahiwal block | 0.025 | 0.212 | 0.385 | 0.094 | 0.284 | 3.04 |
| Punjab 6 tiles | 0.025 | 0.244 | 0.395 | 0.046 | 0.290 | 2.60 |
| France validation, 37 tiles | 0.009 | 0.077 | 0.277 | 0.199 | 0.439 | 6.40 |
| Austria test, 42 tiles (A6^T) | 0.012 | 0.098 | 0.322 | 0.147 | 0.421 | 5.13 |

Median season curves, March to August [measured]:
- Sahiwal block: 0.63, 0.36, 0.24, 0.24, 0.28, 0.46.
- Beauce: 0.41, 0.56, 0.63, 0.61, 0.38, 0.29.
- Marchfeld: 0.33, 0.43, 0.52, 0.54, 0.44, 0.43.

**Staleness.** `views._page_config` adds `"vizUrl"` (the static URL, or `null`) and `"manifestSha"`
(`run.manifest_sha256`). `map.js` fetches `vizUrl` once per page. If `json.run_id !== cfg.runId` or
`json.manifest_sha256 !== cfg.manifestSha`, it shows "Charts were built for an older export of this region;
not shown." in place of every Part B chart and draws nothing.

### B1. Popup: greenness through the season, against this tile (P0)

**What exists:** `predPopup` already draws a sparkline from the feature's own `ndvi_mean`.

**Change, for prediction popups only** (the declared-field popup is left as it is):
- Size 240 × 78 px. y axis 0–1 with ticks 0, 0.5 and 1, labelled "NDVI". Month initials on x.
- A grey band `#E4E8E1` shows `ndvi_band` q25–q75 for the same arm on the same tile, with a grey dashed
  median line. The segment itself is a 2 px ink line with 4 px dots.
- Each month gets an invisible 14 px hit circle with an SVG `<title>`, for example "May: this field 0.62;
  middle half of this tile 0.55–0.71". This is pure markup inside the popup string, so no extra listener is
  needed.
- Caption under the chart: "Greenness through the season: this field (line) and the middle half of this
  tile's fields drawn by the same method (band)."
- **Degrade:** without viz data (no `vizUrl`, a stale file, or no entry for the tile or arm), draw today's
  sparkline unchanged, with no band.

### B2. Panel: "What the methods drew on this tile" (P0)

**Where:** a new `<section class="p-sec" id="sec-drawn">` between `#sec-layers` and `#sec-scores`. Shown
when a tile is open. For block runs it shows the whole block, from the `block` entry, and the title reads
"…on this area".

**Form.** One 100% segmented bar per method row (part-to-whole beside its figures: a thin segmented bar plus
text). Bars are 14 px tall with a 2 px white gap between segments; the five classes use the ordinal ramp,
with edge hatched.

**Rows.** At most 4, in this order, without duplicates:
1. the arm on the right side;
2. the arm on the left side, if it is an arm (never "Real fields": declared fields have no row, because their
   sizes are label data);
3. then A6, A1 and C6 as present, with Austria using the current settings suffix, until there are 4 rows.

The row label is the short `armLabel(code, false)`, followed by the text "88 segments · half the area in
segments ≥ 9.1 ha".

- Legend under the bars, a single line: XS < 0.5 ha · S 0.5–2 · M 2–10 · L ≥ 10 ha · hatched: cut by the
  tile edge.
- Hover on a bar part: "A6: 31% of the tile's area in segments of 2–10 ha (12 segments)".
- Caption: "Share of the tile's area in segments of each size. Sizes are what each method drew, not
  declared fields."
- Generated takeaway, only when A6 and A1 are both present: "Here A6 drew {n6} segments and A1 {n1}; half of
  the inner area is in segments of at least {awm6} ha (A6) and {awm1} ha (A1)." It is a plain sentence of
  the shown numbers, with no adjective chosen by the data.
- Table view: a `<details>` "Numbers" table with rows = methods and columns = classes, in %.
- **Degrade:** without viz data, the section shows "Size charts are not built for this export." For an arm
  with no entry, the row is omitted.

### B3. Panel: "This tile among all scored tiles" (P1; scored runs only, never Punjab or blocks)

**Where:** inside the existing `#sec-scores`, under the score table, when a tile is open.

**Data:** `state.chips.features[*].properties.scores[arm]`, already loaded. **No new file and no new
request.** The arm is the right-side arm if it has stored scores, else `cfg.defaultArm`.

**Form.** Two strip plots stacked: "Masked F1" and "Unmasked F1" (rule 0.4). Each is 300 × 36 px on a shared
x axis 0–1 with ticks 0, 0.25, 0.5, 0.75 and 1, titled "Tile F1 (1 = perfect)".
- One grey `#9AA59E` 5 px dot per scored tile, with deterministic vertical jitter
  `(fnv1a(file_id) % 1000) / 1000 × 20 px`.
- This tile: a 9 px ink dot with a 2 px white ring, and its value printed beside it.
- Hover on any dot: its file_id and value. Click on a dot opens that tile (`openTile`); this is selection,
  not recomputation.
- Line above the plot, verbatim per kind:
  - val: "Selection numbers, not results: settings were chosen on these tiles. {n} tiles."
  - at-test: "Test results, scored once. {n} tiles."
- **No mean, median, percentile or rank text** (rule 0.3).
- Caption: "Each dot is one tile's F1 for {arm label}. The dark dot is the tile you opened."
- **Degrade:** a tile with no score shows "This tile has no score for this method." An arm with no scores
  hides the chart.

### B4. Panel: "Segment sizes and the season, by region" (P1)

**Where:** inside `#sec-region`, as `<details class="p-more"><summary>Compare with other regions</summary>`,
closed by default. Shown on every run.

**Chart 1: segmented bars (A6).** One row per `regions.json` row, under group headings. The row of the
current region is emphasised:
- val → fr-val;
- at-test → at-test;
- unlabelled → pk;
- block runs → their block.

The emphasised row has a bold label and full opacity; other rows are at 55% opacity.
- Row text: "half the inner area in segments ≥ {awm} ha".
- Caption: "Share of the area in A6 segments of each size (French-frozen settings everywhere). The first
  group uses one compositing recipe, so it is the fair comparison."
- Takeaway, fixed text checked by test W7 against `regions.json`: "On the three areas built the same way,
  A6's segments are smallest in Sahiwal: about a quarter of its area is in segments under 2 ha, against
  about 6% in Beauce. This is the size of what the method drew; with no ground truth here, nothing says
  whether a Sahiwal segment holds one field or several."

**Chart 2: greenness through the season.** Lines over 6 months; y "Median tile NDVI" 0–0.9.
- Only the first group's three blocks are drawn (3 lines).
- Emphasis: the current region in ink, 2 px with an IQR band; the others in grey 1.5 px. Each line is
  direct-labelled at its right end.
- For runs outside the blocks, all three lines are grey with no emphasis.
- Caption: "Median over the 16 tiles of each area of the tile's mean greenness, March to August 2019 (our
  composites)."
- Takeaway, true for the data: "Sahiwal is greenest in March and browns through May and June before greening
  again by August; Beauce peaks in May and browns by August. The method sees these different calendars only
  through the six monthly images."

No score appears anywhere in B4. The France validation and Austria test rows are image-only (segment sizes).

### B5. Block runs: tile grid (P2)

For block runs, under B2, add a 4 × 4 grid (each cell 56 px) laid out like the tiles on the map: north at
the top, columns by `bbox` west to east.
- Each cell is coloured by that tile's A6 `awm_ha` on the sequential blue ramp, with a legend of 4 steps
  (quantised at 2, 5 and 10 ha).
- Hover: tile id and "half the inner area in segments ≥ x ha". Click fits the map to that tile.
- Caption: "Typical A6 segment size per 2.56 km tile in this area. No ground truth."

### B6. Placement and clutter check (1440 × 900 and 1024 × 768)

The panel order becomes:
1. title
2. About this region (with B4 closed)
3. Tile
4. Compare
5. Image under the fields
6. **What the methods drew** (B2)
7. How this tile scored (with B3)
8. Technical details

At 1,024 px the panel stacks below the map (existing CSS), and the charts use `width:100%` with a fixed
`viewBox`. No chart is placed over the map, and the legend and the swipe tags are unchanged.

---

## Part C: About page polish (P0)

Facts from a screenshot of `/about/` at 1440 px, taken for this spec:

- A France-validation run banner is shown at the top of an About page, where it is not relevant.
- Headings are sans 18.75 px, against serif 28 px on `/method/`.
- Several settings-table problems:
  - τ is printed to 6 significant figures (`0.464159`, `0.681292`).
  - N has no thousands separator (`12000`).
  - Derived and fixed arms show `0` configurations.
  - Mechanism codes are raw (`espindola`, `bic`, `val-F1`).
  - Rows are alphabetical, not grouped.
  - There is no "what it is" column.
- Split codes are raw (`none`, `train+val+test`).
- Numeric headers are left-aligned (`method.js` `alignHeaders` is not loaded).

Changes (`about.html`, `views.py`; the view keeps reading only the fields it reads now):

1. **Banner.** Set `{% block banners %}{% endblock %}`, as on `/method/`. Under the h1, add one muted line:
   "Settings below are those of the frozen configuration this run was built from (`configs/{{ frozen_name }}`)." If the freeze is not found, say "This run's settings file was not found among the frozen
   configurations." There is no run id and no date.
2. **Typography.**
   - Wrap the page in `<div class="m-wrap m-single"><main class="m-main">`. New CSS in `method.css`:
     `.m-single { grid-template-columns: minmax(0, 1fr); max-width: 1000px; }`.
   - h1 in `.m-head` (serif 40 px). Each h2 group in `<section class="sec">` (serif 28 px), with the same
     paragraph measure (70ch) and table style (`figure.tbl`, `table.data`).
   - Load `method.js` too, for `alignHeaders`. KaTeX is not needed: `renderMath` returns early when it is
     absent; check that it does not throw.
3. **Settings table** (`_param_rows`):
   - Number formatting: `_fmt4(v) = f"{v:.4g}"` for floats, for τ, k and the sigmas. Examples: 0.6813,
     0.4642, 0.2154, 1, 0.7071, 0.1768. Integers use a thousands separator: 3,000; 12,000.
   - Configurations searched: "—" when both counts are 0, or when the mechanism is `derived` or `fixed` and
     the counts are 0.
   - For FS and SKW, N and m0 show as "= A6 (12,000 / 0.16)", because they follow A6 and are not chosen.
     FG's empty cells show "—".
   - Mechanism labels: `val-F1` → "Highest validation F1 (selection)", `espindola` → "Espindola score (no
     labels)", `silhouette` → "Silhouette (no labels)", `bic` → "BIC (no labels)", `derived` → "Follows A6
     or the label-free grid (not searched)", `fixed` → "Fixed constants (no search)". Unknown → "—".
   - A new second column, "What it is": one short phrase per arm, taken from the /method/ 5.4 table, with
     the arm name linked to `/method/#s5-4`. Examples: A6 "SLIC + neighbour-only Ward on six NDVI dates (our
     method)"; A1 "the same on the single month selected on validation (July)"; C6 "CEWS-inspired
     re-implementation: edge votes, then watershed"; FG "regular grid floor, A6's segment count".
   - Row order is grouped like Figure 5, with group header rows: main, label-free, floors, same-grid.
   - Put a one-line key above the table: N, m0, τ, k, a, σ.
4. **Label reads by split:**
   - `val` → "Validation".
   - `test` → "Test (one read per country)".
   - `train` → "Training (Slovenian stress tiles only)".
   - `train+val+test` → "All splits (field-size statistics known before the grids were fixed)".
   - `none` → "None (image-only step, logged for completeness)".
   - Unknown → "Other".

   The mapping lives in `views.py` (`SPLIT_LABELS`); the template shows the label. Counts are unchanged.
5. Keep every existing sentence that a test locks (`test_about_page`, `test_about_describes_all_regions`, the
   label-touch tests). The "What each region shows" text is unchanged except for one fix: drop "Banner: …"
   from the Austria paragraph, because the page no longer shows banners.

---

## Part D: build order, acceptance checks, tests

### D.1 Build order (one implementer at a time; check `free -g` before each heavy step)

1. `vizdata/common.py` (whitelist, classes, rounding, PNG helpers) and tests V1–V3, V9.
2. `results_figs.py` and tests V4–V6, then `results.json`.
3. `method_figs.py`: the pair rule, panels, merge curve and A3b data. Tests V7, V8 and V10, then the PNGs and
   `method.json`. About 3 minutes.
4. `dashboard.py` and test V11, then the run JSONs and `regions.json`. About 2 minutes.
5. `vizkit.js`, `viz.css`, `method-viz.js`, and the `method.html` figures: Figures 1, 2, 3, 4, 5, 6 and 7
   (P0), then 8 (P1). Keep `method-page-content.md` in step: add each caption with a `src:` comment.
6. `views.py` (`vizUrl`, `manifestSha`, `SPLIT_LABELS`, `_fmt4`) and Part C on `about.html`.
7. `map.js` and `_panel.html`: B1 and B2 (P0), then B3 and B4 (P1), then B5 (P2).
8. The tests in `webapp/fieldmap/tests.py` (W1–W10), then the full test runs and the screenshot pass (D.2).

### D.2 Acceptance checks (each chart)

Screenshots come from the builder's own server on 127.0.0.1:8766, started `--noreload` and stopped by PID.
Use the playwright headless shell already in `~/.cache/ms-playwright`, with no network beyond localhost.
Basemap tiles are allowed to fail.

For every Part A figure and every Part B chart, check:
- [ ] It renders at 1440 × 900 and at 1024 × 768, with no overlapping labels and no horizontal overflow of
      the text column or panel.
- [ ] It has a title; axis titles with units; a "How to read this" and a "What it shows" line (or a
      generated takeaway for Part B); a legend when there are 2 or more series; and direct labels for the
      highlighted series.
- [ ] Its integrity label is right:
  - test badge on Figures 5, 6 and 7;
  - B3 says "Selection numbers, not results" on the val run and "Test results, scored once" on the
    at-test run;
  - "No ground truth" wherever Punjab or a block appears;
  - no Austrian validation number anywhere.
- [ ] Every masked F1 is paired with its unmasked value (Figures 5 and 6, B3).
- [ ] Hover shows values, and keyboard focus (Tab) reaches the marks and shows the same text.
- [ ] Offline: no request leaves localhost apart from basemap tiles, and no `<script src="http…">` or
      `<link href="http…">`.
- [ ] Console: zero errors and zero warnings from our scripts on:
  - `/method/`;
  - `/about/`;
  - `/?run=<val run>` with FR_49917 open and a field popup open;
  - `/?run=<at-test run>` with a tile open, settings T and then L;
  - `/unlabelled/?run=<pk run>` with a tile open;
  - each block run;
  - a run with no viz JSON (rename it temporarily in a test copy only, never in place). Its notes must
    show, with no 404 in the console.
- [ ] The numbers drawn equal the numbers in the tables on the same page (spot-check 5 per chart, plus test
      V6).
- [ ] No 2020s date and no person name in rendered pages, JSON or SVG.

Screenshot set, saved under `/tmp/viz_shots/`, never in the project:
- `/method/#s1` (Figure 2), `#s5` (Figure 1), `#s5-3` (Figure 3), `#s5-4` (Figure 4), `#s11b` (Figures 5
  and 7), `#s12` (Figure 6), `#s3-2` (Figure 8);
- the val map with FR_49917 open, the B2 panel and a popup;
- the at-test map with B3;
- the pk run with B4 open;
- the block-pk run with B2/B5;
- `/about/` at the top and at the settings table;

each at both sizes.

### D.3 Tests

**`vizdata/tests/` (pytest; run `.venv/bin/python -I -B -m pytest vizdata/tests`).** Tests that need the raw
image are skipped if it is missing.

- **V1 `test_pred_props_whitelist`:** a feature with `status`, `matched_ref`, `iou`, `best_for_refs`,
  `under_seg`, `field_id` and `per_arm` returns only the 7 allowed keys.
- **V2 `test_no_label_keys_in_any_output`:** walk every JSON under `static/fieldmap/viz/` recursively.
  None of the keys `status`, `matched_ref`, `iou`, `best_for_refs`, `under_seg`, `field_id`, `per_arm`,
  `os_r`, `us_r` or `size_bin` appears.
- **V3 `test_dashboard_never_opens_reference_or_masks`:** run `dashboard.build` on a tiny synthetic DB and
  data directory (the fixture `fieldexport.synthetic.make_sample`) with `builtins.open` spied. No opened
  path ends in `ref.geojson`, contains `/masks/` or `data/raw`, and `ChipScore` is never queried (spy on
  the sqlite `execute` SQL text: no `fieldmap_chipscore`).
- **V4 `test_results_copy_only_whitelisted_paths`:** feed `results_figs.extract` a copy of both
  `tables.json` files with trap values added (`extra_rows` 0.987654, `descriptive` 0.876543, and an
  `items["X"]` sentinel). The sentinels are absent from the output, and 0.2077 does not appear anywhere in
  `results.json`.
- **V5 `test_every_masked_has_unmasked`:** each F1 row in `results.json` has both `masked` and `unmasked`,
  and each H1 row has its partner.
- **V6 `test_results_match_method_page`:** every number in `results.json`, formatted to 4 dp, occurs in the
  rendered text of `method.html`, and equals the source `tables.json`, with its sha256 pinned.
- **V7 `test_pipeline_tile_reproduces_export`:** FR_49917 with the frozen settings gives A6 88, A1 95 and
  C6 210 segments, equal to the demo DB `Layer.n_features` (read-only sqlite). Also checks the pair (18, 50)
  numbers in A.0 within 1e-3, and the A1 shared label covering ≥ 0.94 of b.
- **V8 `test_worked_merge_matches_values_json`:** FR_69573 with A6-LF settings gives K = 2,583,
  k_tau = 2,503 and 81 segments, as in `docs/worked-maths/values.json` `d`.
- **V9 `test_no_dates_names_timestamps`:** all viz JSON plus the generated SVG strings from a node-free
  render check contain no `20(2\d)-\d\d-\d\d`, no personal name and no `generated` key.
- **V10 `test_png_sizes_and_budget`:** strip panels are 384 × 384, full-tile panels 512 × 512, and the total
  under `static/fieldmap/viz/` is under 6 MB (hard fail at 60 MB).
- **V11 `test_size_classes`:** synthetic features check the class edges at 49/50, 199/200 and 999/1000 px.
  `area_share` sums to 1, edge segments go only to the edge class, and `awm_ha` matches a hand-computed
  example.
- **V12 `test_pair_rule_on_synthetic`:** a 3-segment toy with a known best pair; ties are broken by id.
  The full 37-tile rule runs only behind `-m slow`, which asserts (FR_49917, 18, 50).

**`webapp/fieldmap/tests.py` (in the existing `RedesignTests`):**
- **W1:** `/method/` has `<figure>` ids `fig-pipeline`, `fig-season`, `fig-merge`, `fig-a1a6`, `fig-f1`,
  `fig-h1`, `fig-recall` and `fig-funnel`. Each has a `figcaption`, a `.viz-read` and a `.viz-shows`.
  `fig-f1`, `fig-h1` and `fig-recall` carry a test badge.
- **W2:** every static file referenced by `method.html` and the panel (PNGs, `vizkit.js`, `method-viz.js`,
  `viz.css`, `results.json`, `method.json`) is found by `finders.find`. No `http` script or link.
- **W3:** `_page_config` gives `vizUrl = None` for a run with no built file (the synthetic run) and a static
  URL when a file is placed in a temporary `STATICFILES_DIRS` (override settings). It also gives
  `manifestSha`.
- **W4:** `test_no_view_opens_an_image_or_a_mask` still passes unchanged. Add `/method/` to its URL list.
- **W5:** `map.js`, `vizkit.js` and `_panel.html` do not contain "phenology", and the B3 strings
  "Selection numbers, not results" and "Test results, scored once" are present in `map.js`.
- **W6:** About:
  - no `.banner` element;
  - "0.6813" and "12,000" present;
  - "0.681292" absent;
  - "—" in the FG row;
  - "None (image-only step" and "All splits" present;
  - "espindola" not shown as a raw cell (check "Espindola score (no labels)");
  - existing About tests unchanged and passing.
- **W7:** the B4 fixed takeaway's numbers ("about a quarter", "about 6%") are consistent with `regions.json`:
  Sahiwal XS+S between 0.20 and 0.30, Beauce XS+S between 0.04 and 0.08. The test is skipped if the file is
  not built.
- **W8:** the existing `test_no_rendered_route_shows_a_name_or_a_process_date` covers `/method/` and
  `/about/` with the new figures; no change needed. Keep it passing.

**Full runs** that must pass:
```
.venv/bin/python -I -B webapp/manage.py test fieldmap
.venv/bin/python -I -B -m pytest webapp/tests vizdata/tests
```

---

## E. Risks and open points

1. **The tile switch** from FR_69573 to FR_49917 for Figures 1, 2 and 4 needs approval. The reason is
   measured, in A.0; FR_69573 stays as the worked-maths tile, with Figure A3b.
2. **A selected example can be read as typical.** Figures 1, 2 and 4 show the best of 37 tiles. Each caption
   says so and cites the 60% separability caveat. A reviewer should check the wording does not overclaim.
3. **Label leakage through prediction GeoJSON.** In labelled runs, prediction features carry match status
   and IoU, which come from labels. If any vizdata code reads them, a chart silently becomes label-derived.
   Tests V1–V3 and the whitelist are the guard.
4. **Staleness.** Viz JSON is keyed by run id and manifest sha. A re-export without rebuilding hides the Part B
   charts, with a note; it never shows wrong numbers.
5. **Unmasked-beside-masked** costs panel space in B3 (two strips). Dropping the unmasked strip would break
   rule 0.4.
6. **Region comparison.** Only the three blocks share one compositing recipe. The France validation and
   Austria test rows are AI4Boundaries composites and are shown as context in a separate group. Segment size
   is not field size, and B4's caption says so.
