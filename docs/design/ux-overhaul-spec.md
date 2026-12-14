# UX overhaul: map compare, Overview tab, Dashboard tab — build spec

**Status: Proposed.** Written in response to reviewer feedback from a demo (blurry tiles, swipe not understood,
"no training" not understood, method page too dense, no dashboard). The plan A/B/C was approved by Fatimah; this
spec fills in the detail. Three self-contained parts, built in order **A, then B, then C**. Each part owns a
disjoint set of files. `base.html` nav edits belong to **Part B only**.

## 0. Rules every part follows

- Project root has a space: quote every path. Python: `.venv/bin/python -I -B`.
- Back up every existing file to `/tmp/<name>.bak_ux` before its first edit (e.g. `/tmp/map.js.bak_ux`).
- Never edit: `src/fieldseg/*`, `scripts/*`, top-level `tests/`, `configs/*`, `frozen*.json`, `label_touch.json`,
  `webapp/fieldexport/`, `atpk/`, `mosaic/`, `docs/decisions/*`, `docs/poster/*`, `docs/worked-maths/*`.
- Never open: `results/at/val/`, `results/at/rehearsal/`, `results/dryrun/`, `results/test/read_1/ref_rasters/`,
  `/tmp/drv_*`, `/tmp/g5_*`, `/tmp/g6_select.log`, `results/review-week/correctness/floors_check.log`, any `sealed/`.
- **Integrity.** Test numbers come only from `results/test/read_1/tables.md` (France) and
  `results/at/test/read_2/tables.md` (Austria) — in practice through `viz/method/results.json`, which already
  carries those numbers with their source hashes. No validation number is ever shown as a result. No Austria
  validation number is shown anywhere (this includes the "L" settings H1 row: Overview and Dashboard show the
  transfer "T" row only). Punjab and the 10 km blocks are labelled **unscored** wherever they appear. Size charts
  read only prediction properties (`regions.json`, `runs/*.json`), never labels. No score is shown for any τ level.
- No person names, and no dates except the 2019 imagery, in anything rendered.
- Offline only: no CDN, no web fonts, no new JS libraries. Leaflet from `static/fieldmap/vendor/leaflet`;
  charts with `vizkit.js` (`VK.svg`, `VK.text`, `VK.linear`, `VK.fmt`, `VK.thousands`, `VK.tip`) or hand SVG.
- Inside `{% verbatim %}` blocks use literal `/static/...` paths. Bump `?v=` on every edited or new CSS/JS link
  (use `?v=ux1`).
- One heavy process at a time; never `pkill`. Restart the demo server: `ss -ltnp | grep :8765` → kill that PID →
  `cd webapp && nohup ../.venv/bin/python -I -B manage.py runserver 127.0.0.1:8765 --noreload > /tmp/fieldmap-server.log 2>&1 &`.
- Tests that must still pass after each part: `cd webapp && ../.venv/bin/python -I -B manage.py test fieldmap`
  (baseline 67 OK, plus the new ones), `.venv/bin/python -I -B -m pytest webapp/tests -q` (92),
  `.venv/bin/python -I -B -m pytest vizdata/tests -q` (29).
- Browser checks at **1366 × 768** and at **~800 px** wide.

### Plain-language glossary (use these words in UI text)

| Term in code | Say in the UI |
|---|---|
| A6 | "Our method (six months)" |
| A1 | "One month only (July)" |
| C6 | "Edge baseline (CEWS-inspired)" |
| B | "Boundary-first watershed" |
| segment | "field the method found" |
| NDVI | "greenness (NDVI)" |
| masked / unmasked | "inside declared farmland" / "whole tile" |

---

## Part A — Map UX: sharp outlines by default, side-by-side compare

### A.1 Files owned

Edit: `webapp/fieldmap/static/fieldmap/map.js`, `webapp/fieldmap/static/fieldmap/map.css`,
`webapp/fieldmap/templates/fieldmap/_panel.html`, `webapp/fieldmap/templates/fieldmap/map.html`,
`webapp/fieldmap/templates/fieldmap/_guide.html` (text only), and `webapp/fieldmap/tests.py` (append tests in a new
`class MapUxTests`). `map.css` is shared by every page through `base.html`: **Part A adds only selectors prefixed
`.cmp-`, `.sat-`, `.map-legend`**, and does not change existing rules except those for `.swipe-line`/`#swipe`.
Part A does **not** touch `base.html`, `views.py` or `urls.py`. If `views.py` needs a new config key, put it in
`map.html` as a `data-` attribute instead.

### A.2 Default view (one map)

On page load with a run:

1. **Basemap:** the national aerial photo if the run has one (IGN for France, basemap.at for Austria), otherwise
   Esri World Imagery. This is the existing `natLayer` / `esri` logic; just make the national layer the default.
2. **Sentinel-2 overlay: OFF.** The image radio group in `#sec-layers` starts at `none`.
3. **Our fields:** A6 (or `A6^T` for Austria) drawn as **outlines only**: stroke `#FFE600` (bright yellow),
   weight 2 (2.5 at zoom ≥ 15), fill opacity 0. A thin dark halo improves contrast on bright fields: draw a second
   polyline beneath with stroke `#000`, weight +2, opacity 0.35 (or use CSS `filter: drop-shadow` on the pane).
4. **Mode:** "One map" (new default, was "Swipe").
5. A legend chip, bottom-left inside the map:
   `<div class="map-legend"><i class="lg-line"></i> Each outlined shape = one field the method found</div>`
6. The existing `#basemap-note` is rewritten to the active basemap, always ending with "recent photo, not 2019".
   Texts:
   - IGN: "Background: IGN aerial photo, recent, not 2019"
   - basemap.at: "Background: basemap.at aerial photo, recent, not 2019"
   - Esri: "Background: Esri satellite photo, recent, not 2019"
   - OSM / none: "Background: street map" / "No background"

### A.3 The "what the satellite saw" toggle

Replace the three-radio block at the top of `#sec-layers` with:

```html
<section class="p-sec" id="sec-layers">
  <h2>What the method looked at</h2>
  <label class="sat-toggle"><input type="checkbox" id="sat-toggle"> Show what the satellite saw (10 m, 2019)</label>
  <p class="hint">The background photo is recent and sharp. The method only saw 10 m Sentinel-2 pixels from 2019:
     each square is 10 m × 10 m. Turn this on to see them.</p>
  <div class="sat-opts" id="sat-opts" hidden>
    <label class="check"><input type="radio" name="img" id="true-toggle" value="true"> Colour photo, July 2019</label>
    <label class="check"><input type="radio" name="img" id="ndvi-toggle" value="ndvi"> Greenness (NDVI), by month</label>
    <div class="slider-row">…existing #ndvi-month and #ndvi-label…</div>
    <div id="strip" class="strip"></div>
    <label class="field">Image strength …existing #opacity…</label>
  </div>
</section>
```

Keep the ids `true-toggle`, `ndvi-toggle`, `ndvi-month`, `ndvi-label`, `strip`, `opacity` so existing code keeps
working. The `img-none` radio goes away; its role is taken by the checkbox (unchecked ⇒ state.img = "none").
Checking the box sets state.img to `"true"` (July colour) by default and unhides `#sat-opts`. Move `#sec-layers` in
`_panel.html` to directly after `#sec-chip` (before Compare) so it is visible without scrolling at 1366 × 768.

Checkbox is disabled (with `title="Open a tile first"`) until a tile is open, same as the current radios.

### A.4 Compare: modes

Replace the Compare section header/radio group with three modes:

```html
<div class="seg" role="radiogroup" aria-label="View">
  <label><input type="radio" name="cmode" id="mode-one" value="one" checked><span>One map</span></label>
  <label><input type="radio" name="cmode" id="mode-side" value="side"><span>Side by side</span></label>
</div>
```

Swipe is **removed from the main control**. Keep it only as an advanced option inside `#sec-tech`
(`<label class="check"><input type="radio" name="cmode" id="mode-swipe" value="swipe"> Swipe (advanced)</label>`).
If keeping swipe makes the code fragile, delete swipe entirely, including `.swipe-line` CSS; either is acceptable.

Presets (`#presets`, buttons) are shown in both modes. Clicking one in "One map" switches to "Side by side".

| Preset label | Left | Right | Fill |
|---|---|---|---|
| Photo vs our fields | `none` (photo only, no fields) | A6 | outlines |
| Our method vs edge baseline (CEWS-inspired) | C6 | A6 | outlines |
| One month vs six months | A1 | A6 | outlines |

(Austria: append `^` + settings to every arm code, as now. Hide a preset whose arms do not exist in the run, as the
current `presetList()` does.) Existing preset "declared fields" options stay available in the left/right selects
for labelled runs, but are not presets.

### A.5 Side-by-side DOM

`map.html`, inside `.map-wrap`, keep `#map` and add a second map container and titles:

```html
<div class="map-wrap" id="map-wrap">          <!-- gets class "cmp-on" in side mode -->
  <div class="cmp-pane cmp-left">
    <div class="cmp-title" id="cmp-title-left">Photo only</div>
    <div id="map2" aria-label="Left map for comparison"></div>
    <div class="cmp-legend" id="cmp-legend-left"></div>
  </div>
  <div class="cmp-pane cmp-right">
    <div class="cmp-title" id="cmp-title-right">Our method (six months)</div>
    <div id="map" …existing…></div>
    <div class="cmp-legend" id="cmp-legend-right">Each outlined shape = one field the method found</div>
  </div>
  …existing basemap-note and guide…
</div>
```

- In "One map", `.cmp-left` is `display:none`, `#map` fills the wrap (exactly as today), `.cmp-title` hidden.
- In "Side by side", `.map-wrap.cmp-on` is a 2-column CSS grid (`grid-template-columns: 1fr 1fr; gap: 4px`).
  At width ≤ 900 px stack vertically (`grid-template-rows: 1fr 1fr`), each pane at least 300 px tall.
- `.cmp-title`: absolutely positioned top-centre of each pane, 16–18 px bold, white text on `rgba(0,0,0,.65)`,
  `pointer-events:none`, z-index above tiles but below popups.
- `.cmp-legend`: bottom-left of each pane, 13 px, same chip style as `.map-legend`. Legend text per side:
  - an arm: "Each outlined shape = one field the method found"
  - `ref`: "Each outlined shape = one field declared by a farmer"
  - `none`: "Recent aerial photo, no fields drawn"
- Title text per side = the glossary label: "Photo only", "Our method (six months)", "One month only (July)",
  "Edge baseline (CEWS-inspired)", "Declared fields (farmer declarations)".

`map2` is created **lazily** the first time side mode opens (`L.map("map2", {zoomControl:false, attributionControl:false})`),
with its own instance of the **same** basemap as `map` (create a new `L.tileLayer` with the same URL — a layer
cannot be on two maps). After every grid change call `invalidateSize({pan:false})` on both maps.

### A.6 State model

Extend the existing `state` object; do not rename existing keys.

```js
state.mode      // "one" | "side" | "swipe"   (default "one"; was "swipe")
state.left      // code shown on map2 in side mode, "none" | "ref" | arm   (default "none")
state.right     // code shown on map  (default defaultCompareArm())
state.fillMode  // "outline" | "filled"   (default "outline")
state.img       // "none" | "true" | "ndvi"   (default "none")
state.base      // key of active basemap; changing it on map changes it on map2
```

Persist `mode`, `left`, `right`, `fillMode` in the URL hash (`#mode=side&l=C6&r=A6`) so links from the Dashboard
(Part C) can open a given comparison. Unknown values fall back to defaults.

Layers per side: map shows `state.right`; map2 shows `state.left`. Each side builds its own `L.geoJSON` from the
already-fetched chip detail (do not fetch twice). Satellite overlay, when on, is drawn on **both** maps.

### A.7 Sync and shared cursor

No plugin. In `map.js`:

```js
var syncing = false;
function sync(src, dst) { src.on("move", function () { if (syncing || !dst) return; syncing = true;
  dst.setView(src.getCenter(), src.getZoom(), { animate: false }); syncing = false; }); }
```

Wire both directions once `map2` exists. Shared cursor: on `mousemove` over either map, put a
`L.circleMarker(latlng, {radius: 7, color:"#fff", weight:2, fillColor:"#E6007E", fillOpacity:1, interactive:false})`
on the **other** map; hide it on `mouseout`. When hovering a field polygon, also raise its outline weight to 4 on
that map (restore on `mouseout`). Popups open only on the map that was clicked.

### A.8 Fill toggle

In the Compare section, replace the "Field colour strength" slider label with:

```html
<label class="check"><input type="checkbox" id="fill-toggle"> Fill each field with a colour</label>
<label class="field" id="fill-strength" hidden>Colour strength <input type="range" id="fill-opacity" …existing…></label>
```

Outline-only by default. When filled, use the existing identity / matched-or-missed colouring. The hint
"Colours only tell neighbouring fields apart…" is shown only when the fill is on.

### A.9 Everything else stays

Popups, the "What the methods drew" panel, scores panel, region chooser (`_start.html`), run select, basemap layer
control, block grid, Austria T/L settings radio, guide overlay: unchanged in behaviour. Where existing code tests
`state.mode === "swipe"`, add the `"side"` case explicitly; `drawnArms()` should include `state.left` in side mode.

Update `_guide.html` text (one short paragraph): "Yellow outlines are the fields our method found. The background is a
recent aerial photo; the method used 2019 satellite images at 10 m — turn on 'Show what the satellite saw' to see
them. Use 'Side by side' to compare two methods with linked maps."

### A.10 Tests (append to `webapp/fieldmap/tests.py`, class `MapUxTests`)

- GET `/?run=<test run>` contains `id="sat-toggle"`, the text "Show what the satellite saw (10 m, 2019)",
  `id="mode-side"`, `id="map2"`, and `mode-one` is `checked`.
- The response does not contain `id="img-none"`.
- `map.js` static file contains the three preset labels (read the file from disk in the test).
- `map.html` script/link tags carry `?v=`.

### A.11 Acceptance checks (browser)

1. Open a France test run at 1366 × 768, open any tile: sharp aerial photo, yellow outlines, no blurry squares,
   legend "Each outlined shape = one field the method found" visible, basemap note says "recent, not 2019".
2. Tick "Show what the satellite saw (10 m, 2019)": 10 m pixels appear over the tile; untick: gone.
3. Click "Our method vs edge baseline (CEWS-inspired)": two maps side by side, titles "Edge baseline
   (CEWS-inspired)" left and "Our method (six months)" right, both legible without zooming the page.
4. Pan and zoom the left map: the right follows exactly, and vice versa, no jitter or feedback loop.
5. Hover a field on one side: a pink dot appears at the same spot on the other side.
6. "One month vs six months" and "Photo vs our fields" work the same way. Austria (T and L) works.
7. At ~800 px wide: the two maps stack vertically, each ≥ 300 px tall, titles readable, panel still usable.
8. Popups, panel charts, run select, Change region, basemap switch (switch on one map changes both) still work.
9. Reload with `#mode=side&l=A1&r=A6`: opens in side mode with those arms.
10. No console errors; Network tab shows no CDN requests.

---

## Part B — Overview tab (`/overview/`)

### B.1 Files owned

Create: `webapp/fieldmap/templates/fieldmap/overview.html`, `webapp/fieldmap/static/fieldmap/overview.css`,
`webapp/fieldmap/static/fieldmap/overview.js`.
Edit: `webapp/fieldmap/views.py` (add `overview_view` only), `webapp/fieldmap/urls.py` (add the overview route
**and** the dashboard route stub is NOT added here — Part C adds its own), `webapp/fieldmap/templates/fieldmap/base.html`
(nav — **Part B owns all nav edits, including the Dashboard link**), `webapp/fieldmap/tests.py` (new class
`OverviewTests`).

Because Part B owns the nav, it adds the Dashboard link pointing to `/dashboard/` as a literal-safe url: use
`{% url 'dashboard' as dash_url %}{% if dash_url %}<a href="{{ dash_url }}" …>Dashboard</a>{% endif %}` so the
nav does not break before Part C exists.

### B.2 Route and view

```python
path("overview/", views.overview_view, name="overview"),
```

```python
def overview_view(request):
    """Short overview: concept, what we did, no-training, results, limits. Static text; numbers from results.json."""
    run = _selected_run(request)
    ctx = _chrome(run)
    ctx.update({"run": run, "mode": "overview", "banner": ""})
    return render(request, "fieldmap/overview.html", ctx)
```

### B.3 Nav (base.html)

New order: **Overview** (first) · region links (France, Austria, Punjab, Large areas) · **Dashboard** ·
**Full details** (was "How it works", still `{% url 'method' %}`) · About.

Every condition `mode != 'about' and mode != 'method'` must also exclude `'overview'` and `'dashboard'`
(cleanest: in the template, `{% if mode == 'about' or mode == 'method' or mode == 'overview' or mode == 'dashboard' %}`
→ treat as a non-map page). `aria-current="page"` on the active tab. Nav must not wrap to more than two lines at
800 px; if it does, reduce gap/padding in `overview.css`, not in `map.css`.

### B.4 Page layout

`overview.html` extends `base.html`, `{% block banners %}{% endblock %}`, loads `overview.css?v=ux1`,
`vizkit.js`, `overview.js?v=ux1` (defer). Five `<section class="ov">` blocks, each roughly one screen tall at
1366 × 768 (`min-height: calc(100vh - header)` is NOT required; just keep each section compact). A sticky mini-TOC
at the top: "The problem · What we did · No training · Results · Where it struggles". Two-column grid per section
(text left ≤ 46 ch, picture right); single column at ≤ 900 px. Body text 17 px, bullets max ~15 words each.

Put the static image markup inside `{% verbatim %}` only if it contains `{` characters; otherwise use `{% static %}`.
If verbatim is used, paths are literal `/static/fieldmap/viz/method/...`.

### B.5 Exact content

Every number below has a `<!-- src: … -->` comment that must be copied into the template next to it.

**Section 1 — The problem**

Heading: "One photo is not enough"

- "From space, two neighbouring fields often look the same on any single day."
- "Over a season they change differently: one is sown, greens up, is harvested; the other on another schedule."
- "So we look at the whole season, not one photo."

Figure: `viz/method/pheno_inset.png` (left) beside the season chart. Simplest acceptable form: show
`viz/method/strip_ndvi_m4.png` (July only) and `viz/method/strip_outlines.png` side by side with captions
"July alone: neighbours blur together" / "Six months: the border appears". Caption under figure:
"Same 1.28 km square, France, 2019. Example image for illustration, not a score."
(The pictured tile is a validation tile; it is shown only as an illustration, never with a score.)

**Section 2 — What we did**

Heading: "What we did"

- "Six free satellite images of the same place, one per month, March to August 2019 (Sentinel-2, 10 m pixels)."
- "For every pixel we compute greenness (NDVI): how much living plant is there."
- "Each pixel now has six numbers, its 'season story'."
- "Three steps turn those stories into fields:"

Three cards in a row (stack at ≤ 900 px), each image 180–220 px:

| # | Image | Title | One line |
|---|---|---|---|
| 1 | `viz/method/strip_ndvi_m2.png` | "Six months of greenness" | "Six snapshots, one per month." |
| 2 | `viz/method/strip_superpixels.png` | "Group look-alike pixels" | "Neighbouring pixels with the same season story are grouped into tiny patches (SLIC)." |
| 3 | `viz/method/strip_segments.png` | "Merge similar neighbours" | "Patches that are still alike are merged, step by step, until the next merge would join two different fields (Ward)." |

Result strip below: `viz/method/strip_outlines.png`, caption "Result: each outline is one field the method found."

**Section 3 — No training**

Heading: "No training, no model"

Two-row diagram, built in HTML/CSS (flex rows of boxes with → arrows), not an image:

- Row "Usual machine learning": `[Thousands of labelled examples]` → `[Train a model]` → `[Model predicts fields]`
- Row "Our method": `[Satellite images]` → `[Group pixels that look alike]` → `[Merge similar neighbours]` → `[Fields]`
  Under row 2, a green tag: "No examples. No model. Nothing learned."

Bullets:
- "Like sorting a pile of holiday photos into groups by colour, without anyone telling you what the groups are."
- "The grouping uses simple rules (k-means-style SLIC and Ward merging). They run fresh on every image."
- "Labels were used only twice: to choose three settings on a separate validation set, and to score the result
  once on the test set."

**Section 4 — Results**

Heading: "Results (France and Austria, test split, read once)"

Bullets (each number with its src comment):
- "Six months beat one month: F1 0.284 vs 0.141 inside declared farmland."
  `<!-- src: results/test/read_1/tables.md T1, A6 0.2840, A1 0.1408 masked -->`
- "The gain holds: +0.143 F1 [0.132, 0.154] over 269 French test tiles."
  `<!-- src: results.json fr.h1.tile_masked = tables.md H1 0.1432 [0.1320, 0.1540], n=269 -->`
- "Same settings, new country: Austria gains +0.104 F1 [0.091, 0.116] over 280 tiles."
  `<!-- src: results/at/test/read_2/tables.md P-T-S 0.1035 [0.0905, 0.1163], n=280 -->`
- "The edge baseline (CEWS-inspired) is level with us: slightly ahead inside farmland (0.305 vs 0.284), behind on
  the whole tile (0.180 vs 0.199)." `<!-- src: tables.md T1 C6 0.3050/0.1802, A6 0.2840/0.1988 -->`

Chart (rendered by `overview.js` from `/static/fieldmap/viz/method/results.json`, `fr.arms`): horizontal bars,
arms in this order A6, C6, B, A1; two bars per arm: "inside declared farmland" (`masked`) and "whole tile"
(`unmasked`), each with a 95 % CI whisker from `[point, lo, hi]`. Arm labels from the glossary. X axis 0 to 0.35,
title "F1 score (0 = nothing right, 1 = perfect)". Chart title "France test split, read once (269 tiles)".
Footnote: "F1 counts a field as found when it overlaps a declared field by more than half. Bars: 95 % confidence
interval." The JS must read numbers from JSON (no hard-coded values), and render a text fallback table in a
`<noscript>`-free `<details>` "Show the numbers".

Before/after figure: `viz/method/a1_full.png` vs `viz/method/a6_full.png` side by side, titles
"One month only (July): 95 fields" / "Six months (our method): 88 fields", caption "Same tile, outlines only.
Illustration, not a score." (counts from the existing method page captions).

Link: "See every number → Full details" (to `/method/#s11`).

**Section 5 — Where it struggles**

Heading: "Where it struggles"

- "Small farms. In Sahiwal (Punjab) 23.7 % of the mapped area is in fields under 2 ha; in Beauce (France) only 6.3 %."
  `<!-- src: regions.json block-pk area_share XS+S = 0.0247+0.2123; block-fr 0.0063+0.0567 (prediction properties) -->`
- "Fields of a few pixels are close to the 10 m limit of the images."
- "Punjab has no farmer declarations, so its results are **not scored**: we can show them, not grade them."
- "Even in France it often joins two fields into one (under-segmentation)."

Figure: two links/buttons "Open Sahiwal on the map" (`{{ block-pk entry url }}` via `nav_regions`, or the
literal `/?run=block-pk-5582f6e8ad5e`) and "Open Beauce on the map" (`/?run=block-fr-5582f6e8ad5e`). Caption
"Unscored: no ground truth for these areas." Optional: a two-bar mini chart from `regions.json` (share of area
under 2 ha, block-fr vs block-at vs block-pk), labelled "From the method's own fields; no labels used".

### B.6 Must NOT show

Any validation score (e.g. the 0.2664 validation numbers on the method page), any Austria "L" row, any τ-level
score, the gate caveat C1 percentages as results, any person name, any date other than 2019 imagery.

### B.7 Tests (`OverviewTests`)

- GET `/overview/` → 200, contains "No training, no model", "0.1432" or "0.143", "Punjab", "not scored".
- Nav: first `<a>` inside `<nav>` points to `/overview/`; text "Full details" present; text "How it works" absent.
- `/overview/` does not contain "validation F1", "0.2664", "^L", "0.0846".
- Every `<img src>` on the page resolves (static file exists on disk).
- `/method/` and `/` still 200.

### B.8 Acceptance checks (browser)

1. Nav at 1366 × 768: Overview · France · Austria · Punjab · Large areas · Dashboard · Full details · About, on one line.
2. Each section fits roughly one screen; no paragraph longer than three lines; every image loads.
3. Bar chart shows four arms × two bars with whiskers; hovering a bar shows value and CI; numbers match tables.md.
4. At ~800 px: single column, images ≤ viewport width, nav ≤ two lines, chart readable (labels not clipped).
5. Nothing on the page reads "validation" next to a number; Punjab labelled unscored.

---

## Part C — Dashboard tab (`/dashboard/`)

### C.1 Files owned

Create: `webapp/fieldmap/templates/fieldmap/dashboard.html`, `webapp/fieldmap/static/fieldmap/dashboard.css`,
`webapp/fieldmap/static/fieldmap/dashboard.js`.
Edit: `webapp/fieldmap/views.py` (add `dashboard_view` only, below `overview_view`), `webapp/fieldmap/urls.py`
(add one route), `webapp/fieldmap/tests.py` (new class `DashboardTests`). **Does not edit `base.html`**
(the nav link was added by Part B and appears automatically once the `dashboard` url name exists).

```python
path("dashboard/", views.dashboard_view, name="dashboard"),
```

`dashboard_view` mirrors `overview_view` with `mode="dashboard"` and template `fieldmap/dashboard.html`. It may add
to the context a list of run links built from `_chrome(run)["nav_regions"]` (no DB reads of labels).

### C.2 Data sources (read-only, fetched by `dashboard.js`)

| Source | Used for |
|---|---|
| `/static/fieldmap/viz/method/results.json` → `fr.n_tiles`, `fr.n_parcels`, `fr.arms`, `fr.h1`, `at.n_tiles`, `at.h1.T` | test score chart, H1 chart, tile counts |
| `/static/fieldmap/viz/regions.json` → rows `block-fr`, `block-at`, `block-pk`, `pk`, `at-test` (`area_share`, `count`, `n_segments`, `n_tiles`, `awm_ha`) | field-size chart, "fields found" totals |
| `/api/runs/` (existing) | thumbnails/links to the map |

**Must NOT use:** the `fr-val` row of `regions.json` for any card or chart (it is the validation split),
`at.h1.L`, any `runs/val-*.json` number, any score field from chips, anything under `results/` directly.

### C.3 Layout

Grid of cards, 12-column CSS grid at 1366, 1 column at ≤ 900 px.

Row 1 — four number cards (big number, one-line label):

| Card | Value | Source |
|---|---|---|
| "Test tiles scored" | 269 + 280 = **549** ("France 269 · Austria 280") | results.json `fr.n_tiles`, `at.n_tiles` |
| "Declared fields checked (France)" | **28,888** | results.json `fr.n_parcels` |
| "Fields found in the large areas" | sum of `n_segments` over block-fr, block-at, block-pk (2,282 + 3,032 + 4,933 = 10,247) | regions.json |
| "Regions" | **3** ("France · Austria · Punjab (unscored)") | static |

All four computed in JS from JSON except "Regions".

Row 2 — two charts, side by side:

- **Test scores** (left, 7 cols): same bar chart as Overview (A6, C6, B, A1; masked + unmasked; 95 % CI whiskers).
  Title "F1 on the France test split (read once, 269 tiles)". Badge in the card corner: "test split, read once".
  Reuse the Overview chart function: copy it into `dashboard.js` (Part C must not import from Part B's file, so
  the parts stay independent; a small duplication is accepted).
- **Six months vs one month (H1)** (right, 5 cols): a dot-and-whisker chart, two rows:
  "France (269 tiles)" `fr.h1.tile_masked` 0.1432 [0.1320, 0.1540]; "Austria, French settings (280 tiles)"
  `at.h1.T.tile_masked` 0.1035 [0.0905, 0.1163]. Vertical line at 0 labelled "no gain". X axis 0 to 0.2,
  title "Gain in F1 from six months over one month". Badge "test split, read once". The Austria row uses the
  97.5 % CI as stored; footnote: "France: 95 % interval. Austria: 97.5 % interval (stricter, set in advance)." `<!-- src: read_1/tables.md T4 "Delta F1 [95% CI]"; read_2/tables.md P-T-S "97.5% CI" -->`
  *(If `results.json` stores a different interval than tables.md for either row, tables.md wins; fix the label,
  not the data.)*

Row 3 — **Field sizes by region** (full width): 100 % stacked horizontal bars, one per row:
"Beauce, France (16 tiles)", "Marchfeld, Austria (16 tiles)", "Sahiwal, Punjab (16 tiles)", "Punjab, 6 tiles";
segments XS (< 0.5 ha), S (0.5–2 ha), M (2–10 ha), L (≥ 10 ha), "touches tile edge" (hatched, reuse `vz-hatch`
pattern idea). Labels from `regions.json` `label`. Title "How big are the fields the method found?"
Subtitle "Share of mapped area. From the method's own fields only; no labels used. None of these areas is scored."
Annotate "under 2 ha: 23.7 %" on Sahiwal and "6.3 %" on Beauce (computed XS+S in JS, one decimal).

Row 4 — **Open on the map** thumbnails: one card per region run (France test, Austria test, Punjab, Beauce,
Marchfeld, Sahiwal). Thumbnail: reuse an existing PNG where one fits (`viz/method/a6_full.png` for France; for the
others a coloured placeholder tile with the region name is acceptable — do not generate new images). Each card has
two links: "Open map" → `/?run=<run_id>` and "Compare one vs six months" →
`/?run=<run_id>#mode=side&l=A1&r=A6` (Austria: `A1^T`/`A6^T`; Punjab/blocks: only arms that exist in the run —
check via `/api/runs/` or link only "Open map"). Under Punjab/blocks cards: "unscored".

### C.4 Must NOT show

Validation numbers (any), Austria "L" numbers, scores per τ, per-tile scores, KM/GMM/LF/floor arms (keep the
dashboard to the four arms above), person names, dates other than 2019.

### C.5 Tests (`DashboardTests`)

- GET `/dashboard/` → 200, contains "test split, read once", "unscored", "Field sizes" or "How big are the fields".
- Response contains no "validation F1", "0.2664", "0.0846", "fr-val".
- `dashboard.js` file on disk does not contain the strings `"fr-val"` used as a data key except in an exclusion
  list, nor `"L"` H1 access (grep for `h1.L` / `h1["L"]` → absent).
- With Part B present, the nav shows a "Dashboard" link with `aria-current="page"` on `/dashboard/`.

### C.6 Acceptance checks (browser)

1. 1366 × 768: four cards visible above the fold; numbers 549, 28,888, 10,247, 3.
2. Score chart and H1 chart side by side, both badged "test split, read once"; values match tables.md on hover.
3. Field-size chart: Sahiwal shows a visibly larger small-field share; annotations 23.7 % and 6.3 %.
4. Clicking "Compare one vs six months" on the France card opens the map in side-by-side mode with A1 left, A6
   right (requires Part A; before Part A it opens the plain map, which is acceptable).
5. ~800 px: single column, no horizontal scroll, charts rescale (use `viewBox` + `width:100%`).
6. No console errors; no CDN requests.

---

## File ownership summary

| File | A | B | C |
|---|---|---|---|
| `static/fieldmap/map.js` | edit | | |
| `static/fieldmap/map.css` | edit (`.cmp-`, `.sat-`, `.map-legend` only) | | |
| `templates/fieldmap/_panel.html` | edit | | |
| `templates/fieldmap/map.html` | edit | | |
| `templates/fieldmap/_guide.html` | edit | | |
| `templates/fieldmap/base.html` | | edit (nav only) | |
| `templates/fieldmap/overview.html`, `static/fieldmap/overview.css`, `overview.js` | | create | |
| `templates/fieldmap/dashboard.html`, `static/fieldmap/dashboard.css`, `dashboard.js` | | | create |
| `views.py` | | add `overview_view` | add `dashboard_view` |
| `urls.py` | | add `overview/` | add `dashboard/` |
| `tests.py` | class `MapUxTests` | class `OverviewTests` | class `DashboardTests` |

`views.py`, `urls.py` and `tests.py` are shared but each part only appends its own function/route/class; build
order A → B → C means no concurrent edits. Read-only for all parts: `vizkit.js`, `viz/**/*.json`, `viz/method/*.png`.
