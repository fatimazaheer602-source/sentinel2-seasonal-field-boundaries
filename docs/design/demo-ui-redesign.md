# Demo UI redesign: build spec

Status: **Proposed** (written 2026-12-07 by the lead reviewer for the poster-session demo; Fatimah has
not accepted it). Implementer: one implementer, about 2 hours. Scope: `webapp/fieldmap/` only
(templates, static, views, tests). `webapp/fieldexport/` is frozen and the export format does not
change.

This spec supersedes the presentation parts of build-spec-full 14.x "Main view / Side panel /
Popups / Unlabelled view". It keeps every integrity element from that section: banners, captions,
the C1 statement, attribution lines and score captions. Only their position and styling change.

---

## 0. Priorities and the cut line

Build in this order. If time runs out, stop at the end of a tier. Every tier leaves a working
demo, and the tests pass at the end of each tier.

| Tier | Items |
|---|---|
| **P0** (must ship) | 1. Esri imagery basemap + OSM fallback + offline background + basemap caption (§6.6). 2. FTW field styling: categorical fills, thin white outlines, fill-strength slider (§6.3, §9.4). 3. Swipe compare: "Real fields" vs "Six months (A6)" (§9.3). 4. Plain-language popups (§8.7). 5. Guide + legend (§8.4, §8.6). 6. Region chooser overlay (§8.2) + region detection in views (§5). 7. Markers at country zoom + auto-zoom (§9.1). 8. New layout and tokens (§6, §7). |
| **P1** | 9. Method presets and side selects, including A1 and C6, and the Austria settings toggle (§9.3, §10). 10. Example-tile buttons: lower, typical, higher (§9.2). 11. "Colour by result" mode (§6.4). 12. Tile score block with the plain F1 line (§8.5). 13. Large-area (block) mode: load all 16 tiles, seam grid (§9.6). |
| **P2** (only if time is left) | 14. Previous/next tile buttons and arrow keys. 15. A strip plot of per-tile A6 F1 in Details, with the selected tile and the median marked. |

**Cut line:** P0 + P1 is the target. P2 is optional. Never ship a tier half-done.

---

## 1. Problem and design intent

Fatimah opened the current demo and could not tell what she was looking at, how to control it, or
what the map would show and where. The specific failures:

- an OSM street basemap that hides the fields;
- 2.56 km chips that show as dots at country zoom;
- jargon ("arm", "masked F1", "os_r/us_r", "chip");
- no guidance on what to click;
- reference parcels drawn as thin outlines.

The target reading is the Fields of The World viewer: satellite imagery, fields filled with
distinct colours and thin white borders, a swipe line between two layers, and a box when you click
a field.

**The one memorable element is the swipe line.** A white vertical line runs across the map with a
round handle. A dark name tag is pinned on each side of it: "Real fields (farmer declarations)" on
the left, "Six months (A6, our method)" on the right. Dragging it is the demo, and everything else
in the interface stays quiet so the swipe stands out.

Things that hold everywhere:

- The map takes most of the screen. Controls sit in one right panel that reads top to bottom in the
  order you use them.
- There are no shadows, no stacked rounded cards and no all-caps labels. Panel sections are
  separated by hairline rules, and headings are sentence case.
- Every number carries what kind of number it is (selection number, or test result read once).
  Unscored runs show no number at all.

---

## 2. Hard rules (the implementer checks each before finishing)

1. **Honesty.**
   - Validation chip scores are labelled as selection numbers wherever they appear.
   - No Austria validation number appears anywhere (the at-test run holds test scores only).
   - Unscored runs (Punjab, blocks) show no score, no score block and no example-by-score buttons.
   - Example-tile buttons always include the median and say how each tile was picked (§9.2).
   - Every masked F1 shown has its unmasked F1 beside it.
2. **Wording locks**, from poster-content §0.4. They apply to UI labels too.
   - A1 is always "the single month selected on validation (July)". For Austria with local
     settings it is "(April)". Never write "best single date". The only exception is the C1 box,
     which says "best single date (August)" verbatim because it refers to the Phase 0 gate.
   - C6 is a "CEWS-inspired re-implementation", never "CEWS".
   - A6-px always carries "(pixel-level Ward, designed after the French test read)".
   - The word "phenology" does not appear in `map.js`, `map.html`, `unlabelled.html` or the new partials. `about.html` is exempt: it already uses the word (line 8), and this redesign does not touch that text.
   - "Indistinguishable" never means equal (do not write either word).
3. **No CDN at runtime.**
   - No `<script src="http…">` and no `<link href="http…">`.
   - Leaflet stays vendored. No new JS library is added, so nothing new is downloaded.
   - Only basemap tiles load from the internet.
4. **Offline still shows the land.**
   - With no network, the map background is a dark field green, and the chip's own true-colour and
     NDVI PNGs still show.
   - No layout breaks, and no console error stops the app. A failed tile load is fine.
5. **Files.** Only `webapp/fieldmap/**` changes. `about.html` gets one paragraph change (§11.6);
   another implementer (web-about) may be editing that file, so edit only that paragraph.
6. **Tests.** `.venv/bin/python -I -B webapp/manage.py test fieldmap` and
   `.venv/bin/python -I -B -m pytest webapp/tests` pass. `views.py` imports only Django and the
   standard library (pytest `test_w12_views_import_only_django_and_stdlib`).
7. **The path contains a space.** Quote every path in every shell command.

---

## 3. Text that must stay verbatim

These texts can be restyled and moved, but **not one character changes**.

| Text | Where it lives now | Where it goes |
|---|---|---|
| Run banner `{{ banner }}`. Values come from the db or `UNLABELLED_BANNER` in views.py: "France validation split. These are selection numbers, not results: parameters were chosen on these same chips." / "Austria test split: results, read once; transfer and local parameters" / "Unscored illustration: no ground truth exists for these tiles. Parameters frozen on France; not a result." / "No reference data for these chips: predictions only; no score exists." / "Synthetic sample: not real data, not a result." | base.html `.banners` | Banner strip across the top of the map (§8.3). Always visible on map pages; never hidden behind a click. |
| Run caption `{{ run.caption }}` (the Punjab 9.9 caption, and whatever caption the block runs carry) | base.html `.banner-caption` | Panel section "About this region" (§8.5), full text, not collapsed. |
| Score caption `{{ score_caption }}`: "chip-level, selection number; F1 1 = perfect, OS and US 0 = perfect" / "chip-level, test split, read once; F1 1 = perfect, OS and US 0 = perfect" / "No score exists for this run." | map.html `#sec-scores` | Panel, under the tile score block (§8.5). It renders on every map page, including runs with no score (tests need it). |
| C1 box: summary "Gate caveat C1" and the whole `<p>` that starts "**Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle):**" | map.html `details.c1` | Inside "Technical details" (§8.5), still a `<details>` with the same summary. |
| Footer attribution paragraphs (AI4Boundaries line; Element 84 line; OSM basemap line) | base.html footer | Footer (§8.8). The Esri line is added; nothing is removed. |
| `UNLABELLED_BANNER`, `_score_caption()` strings, `BANNERS` | views.py / fieldexport | Unchanged. |
| Everything on about.html except the Basemap paragraph | about.html | Unchanged. |

Text that may be reworded: the hint lines "Chips are coloured by…" and "Only chips with no
reference data…", the legend rows, the popup row labels, and the panel headings. Their replacements
are given exactly in §8.

---

## 4. Information architecture and URLs

Routes do not change: `/` is the map, `/unlabelled/` is the unlabelled map, `/about/` is About, and
the API routes stay as they are.

- **`/` with no `?run=`** renders the map page exactly as today, with the default run behind it,
  and **the region chooser overlay open** on top. The overlay is how you start.
- **`/?run=<id>` and `/unlabelled/?run=<id>`** render the map with the overlay closed. The overlay
  markup is still in the page so the header's "Change region" button can open it.
- Overlay entries link to `/?run=<id>` for labelled runs, and to `/unlabelled/?run=<id>` for runs
  with `split == "unlabelled"`, which covers Punjab and the blocks.
- The `/unlabelled/` page and the `/` page share one panel partial and one `map.js`. The only
  difference between them is `cfg.mode`.

---

## 5. Region detection (views.py)

Add one constant table and one function. The rest of the code reads regions only through them.

```python
REGION_KEYS = ("fr", "at", "pk", "blocks")
FRANCE_FREEZE_FILE = "frozen_v3.json"   # the France validation card shows the val run built from this freeze

BLOCK_LABELS = {"pk": "Punjab (Sahiwal)", "fr": "France (Beauce)", "at": "Austria (Marchfeld)"}

def _is_block(run):
    """Large-area block runs (project-lead ruling, 2026-12-07): mosaic-builder loads them with
    run_id "block-<region>-<12hex>", region in pk|fr|at, through its own exporter in mosaic/."""
    return run.run_id.startswith("block-")

def _block_region(run):
    """The <region> part of a block run_id ("block-fr-1a2b3c4d5e6f" -> "fr"), or "" if malformed."""
    parts = run.run_id.split("-")
    return parts[1] if len(parts) >= 3 else ""

def _block_label(run):
    return BLOCK_LABELS.get(_block_region(run), run.run_id)

def _country(run):
    c = run.chips.values_list("country", flat=True).first()
    return c or ""

def _run_url(run):
    name = "unlabelled" if run.split == "unlabelled" else "map"
    return reverse(name) + "?run=" + run.run_id
```

`_regions()` returns a list of four dicts in `REGION_KEYS` order. Each dict has these keys: `key`,
`title`, `sentence`, `outlines` (bool), `kind` (label text), `entries` (a list of `{label, url,
run_id, n_tiles, n_layers, thumb}`), and `available` (bool). The rules:

- **fr.**
  - Validation entry: among runs with `split == "val"`, pick the one whose `frozen_sha256` equals
    the sha256 of `settings.FROZEN_DIR / FRANCE_FREEZE_FILE`. If none matches (or the file is
    missing, as in tests), pick the newest val run by `-created_utc, -id`.
  - Test entry: the newest run with `split == "test"`, if any. It is listed **first**, because it
    is a result.
- **at.** The newest run with `split == "at-test"`.
- **pk.** The newest run with `split == "unlabelled"` that is not `_is_block(run)`.
- **blocks.** Every `_is_block` run, newest per region part of the run_id (`_block_region`),
  ordered pk, fr, at. Each entry is labelled `_block_label(run)`: pk "Punjab (Sahiwal)",
  fr "France (Beauce)", at "Austria (Marchfeld)", anything else the run_id. The label comes from
  the run_id, never from chip country codes.
- **Never listed:** the synthetic run, superseded val runs. They stay reachable through the run
  picker in Technical details.

Per entry:

- `n_tiles = run.chips.count()`
- `n_layers = run.chips.filter(layers__kind="pred").distinct().count()`
- `thumb` is the `chip-layer` URL of `truecolour.png` for the **first chip in file_id order** that
  has a truecolour layer, or `None`. The rule is by file_id, never by score.

A region with no entry gets `available = False` and renders as a disabled entry that reads "Not
loaded yet." (§8.2).

`_region_of(run)` returns `(key, crumb)` for the header crumb:

| Run | Crumb |
|---|---|
| val | "France, validation tiles" |
| test | "France, test tiles" |
| at-test | "Austria, test tiles" |
| unlabelled, not a block | "Punjab, unscored tiles" |
| block | "Large area: " + `_block_label(run)` |
| synthetic | "Synthetic sample" |

**Footer keying (fixes a known gap).** The footer is chosen per run, not per split.
`footer_source`:

- `"s2-earth-search"` when `run.split == "unlabelled"`, else `"ai4b"`.
- The geoBoundaries sentence shows only when the run is not a block, or is a block whose
  `_block_region` is "pk". A France or Austria block must never credit district boundaries it did
  not use. The block run's own caption carries its source credits; this footer rule only stops
  a wrong credit.

**Block captions.** The caption is whatever `run.caption` holds. If a France or Austria block run
were ever loaded with the Punjab caption, that would be wrong. Do not work around it in the UI;
report it to the project lead. The UI adds its own fixed disclosure for blocks (§8.5), which
covers seams and the composite.

**API addition.** `chips_geojson` gains one property per feature:
`"has_ref": any(l.kind == "ref" for l in c.layers.all())`. Nothing else in the API changes.

**Context additions in `_page()` and `about_view()`:**

- `regions` (for the nav and the overlay)
- `region_key`, `crumb`
- `show_start = "run" not in request.GET and mode == "map"`
- `footer_source`, `footer_districts`

**`_page_config()` additions:**

| Key | Value |
|---|---|
| `runKind` | one of "val", "test", "at-test", "unlabelled", "block", "synthetic" |
| `regionKey` | the region key |
| `crumb` | the header crumb |
| `scoreKind` | "selection" for val, "test" for test and at-test, `null` otherwise |
| `scoreCaption` | the `_score_caption` text |

---

## 6. Visual system

### 6.1 Colour tokens (CSS custom properties in `map.css :root`)

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `--ink` | `#16261F` | text, header background | 15.8:1 on white |
| `--ink-2` | `#4A5A52` | secondary text | 7.3:1 on white |
| `--muted` | `#5F6D65` | hints, captions | 5.4:1 on white, 4.7:1 on `--canvas` |
| `--panel` | `#FFFFFF` | right panel | |
| `--canvas` | `#EDF0EA` | page background, start overlay sheet | |
| `--line` | `#D6DCD3` | hairline rules | |
| `--accent` | `#24569E` | buttons, focus ring, selected states (survey blue) | 7.2:1 white on it |
| `--marker` | `#FFD166` | tiles with map layers (saffron) | 8.3:1 on dark crop green |
| `--marker-off` | `#9AA59E` | tiles without map layers | |
| `--map-bg` | `#26332B` | map container background when tiles fail (offline) | |
| `--swipe` | `#FFFFFF` | swipe line and handle | |
| `--tag-bg` | `rgba(22,38,31,.88)` | the two side name tags | |
| `--warn-bg` / `--warn-ink` / `--warn-line` | `#FFF1CF` / `#6B4500` / `#E8C875` | val banner (selection numbers) | 7.6:1 |
| `--test-bg` / `--test-ink` / `--test-line` | `#E6ECF2` / `#1B3550` / `#AFC2D6` | test and at-test banner (results, read once) | 10.6:1 |
| `--info-bg` / `--info-ink` / `--info-line` | `#E3EDF5` / `#19405F` / `#A9C3D9` | unlabelled and block banner | 9.1:1 |
| synthetic banner | `#F3E3F5` / `#55235E` / `#D9B4DE` | unchanged | |

The banner colour is chosen by the existing `split-<split>` class on `.banner`. Add
`.banner.split-test, .banner.split-at-test { … test tokens … }`.

### 6.2 Type

The demo runs on this laptop, so use local families only, with no `@font-face` and no download.
Lato and Bitstream Charter are installed here (`fc-list`).

- **UI and body:** `"Lato", "Ubuntu", system-ui, sans-serif`. Weights 400, 700 and 900. Use
  `font-variant-numeric: tabular-nums` on every number.
- **Atlas voice** (start-screen title, start-screen region names, the panel's region title only):
  `"Charter", "Bitstream Charter", "P052", Georgia, serif`, weight 700. It reads like an atlas
  index, which suits fields and survey sheets. Use it nowhere else.
- **Scale** (ratio 1.25, base 15 px): 12 / 13.5 / 15 / 18.75 / 23.4 / 29.3 / 36.6 px.
  - 12: legend notes, footer
  - 13.5: hints, popups, captions
  - 15: body and controls
  - 18.75: panel section headings, weight 700
  - 23.4: panel region title (Charter)
  - 29.3: start region names (Charter)
  - 36.6: start title (Charter)
- **Line height:** 1.45 for body, 1.2 for headings. Line length is at most 70 characters in the
  start text column.
- **No all-caps labels anywhere.** Remove `text-transform: uppercase` from `.card h2`, `.legend h3`
  and `table.log th`.

### 6.3 Field fill palette (identity only, no meaning)

Eight hues, used in this fixed order:

```
#338CED  #E76624  #00A888  #D28E05  #E24D8B  #9887EF  #EB6263  #00A6C8
```

Validated with the dataviz validator (`--mode dark --surface "#2f3a2a"`, a dark crop-green, the
typical surface under the fills):

- lightness band: PASS
- chroma: PASS
- adjacent CVD ΔE 11.1: PASS
- adjacent normal-vision ΔE 20.1: PASS
- contrast ≥ 3:1: PASS

Under `--pairs all` no eight-hue set passes. Neighbouring fields can sit next to any colour, so
**colour is not the boundary carrier: the white outline is.** That outline is the secondary
encoding on every polygon. No green hue is used, because green disappears on cropland imagery.

- **Colour assignment:** `PALETTE[fnv1a(chipId + ":" + id) % 8]`.
  - For predictions, `id = properties.label`.
  - For reference fields, `id = properties.field_id`.
  - FNV-1a is the 32-bit string hash (§12.3). The result is deterministic, the same on every
    load and in every browser.
- **Outline:** `#FFFFFF`, opacity 0.9. Weight 1 below zoom 15, 1.4 at zoom 15 and above (restyle
  on `zoomend`).
- **Fill opacity:** controlled by the "Field colour strength" slider. Default 0.45, range 0 to
  0.85.
- **The legend must say** (§8.6): "Colours only tell neighbouring fields apart. The same colour on
  both sides of the line does not mean a match."

### 6.4 "Colour by result" mode (labelled runs only, P1)

This is a separate mode that replaces the identity colours on both sides. The two hues sit
outside the identity set, and the pair passes every check all-pairs
(`#3B8FE8,#DE8100`, dark, `#2f3a2a`: CVD ΔE 27.0, normal 31.6, contrast ≥ 3:1).

| What | Fill | Outline |
|---|---|---|
| Predicted field matched to a declared field (status TP) | `#3B8FE8` at the fill strength | white 1 px |
| Predicted field with no match (FP) | `#DE8100` at the fill strength | white 1 px |
| Predicted field mostly outside declared farmland (void) | no fill | white 1 px, dash `2 3` |
| Predicted field touching the tile edge (frame) | no fill | white 1 px, dash `6 4` |
| Predicted field covering 2 or more declared fields (`under_seg`) | as its status | `#000000` 3 px, dash `8 5`, drawn over the white |
| Declared field found by the compared method (`per_arm[arm].status == "TP"`) | `#3B8FE8` | white 1 px |
| Declared field missed (FN) | `#DE8100` | white 1 px |
| Declared field touching the tile edge (frame) or without a status for this arm | no fill | white 1 px, dash `6 4` |

On the reference side, "the compared method" means the method shown on the other side of the
line. If both sides are references or "Image only", it means A6 (or A6^T / A6^L in Austria, by the
settings toggle).

### 6.5 Markers and tile frames

- **Zoom below 11:** a circle marker at each tile's centre (the bbox midpoint).
  - Tile with map layers (`has_layers`): radius 7, fill `--marker`, fill opacity 1, white ring
    2 px. Hover: radius 9.
  - Tile without map layers: radius 4, fill `--marker-off`, white ring 1 px, opacity 0.9.
- **Zoom 11 and above:** the tile footprints.
  - Tile with layers: white 1.5 px, dash `4 4`, opacity 0.8, `fill: false`.
  - Tile without layers: `--marker-off` 1 px, dash `2 4`.
  - The open tile: `--marker` 2.5 px solid, `interactive: false`, so clicks reach the fields
    inside it.
- Markers and footprints live in pane `index` (z-index 640) so they stay clickable above the field
  panes. Footprints have no fill, so the field polygons below still get clicks inside the frame.
- **Tooltip** (sticky), with layers: "Image tile, 2.56 km: {file_id}. Click to open." Without
  layers: "Image tile, 2.56 km: {file_id}. No map layers were exported for this tile." Add
  {note} on a second line if it is non-empty.

### 6.6 Basemaps

- **Default:** Esri World Imagery.
  - URL `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}`
    (note `{y}/{x}` order). `maxZoom: 19`, `maxNativeZoom: 18`.
  - **Attribution:** copy Esri's current required attribution string for World Imagery from the
    Esri basemap or service page and paste it exactly. Do not write it from memory. Record the
    source URL and date in a comment beside the constant.
- **Fallback:** OpenStreetMap (current URL and attribution, unchanged).
- **Third option:** "No basemap" (`L.layerGroup()`). This shows `--map-bg`, the look when you are
  offline.
- **Control:** `L.control.layers` at top right, with base layers "Satellite (Esri, present-day)",
  "Street map (OpenStreetMap)" and "No basemap". No overlays in this control.
- **Caption,** always visible while the Esri layer is active, as a small pill at bottom right
  above the attribution: **"Satellite basemap: present-day imagery, not 2019"**. Hide it when
  another base layer is chosen (`baselayerchange`).
- **Offline:** `#map { background: var(--map-bg) }`. Tile errors are ignored (no console spam
  handler needed). The chip PNG overlays are served by Django, so they still show.

### 6.7 NDVI images

The PNGs are already viridis over NDVI −0.2 to 1.0 (fieldexport, frozen). The legend shows a
viridis bar with end labels "bare or low (−0.2)" and "dense green (1.0)" under the heading
"Greenness (NDVI), {Month} 2019". Use the 9 viridis stops already in map.js.

---

## 7. Layout

### 7.1 Map page (`/` and `/unlabelled/`), 1440 × 900

```
+------------------------------------------------------------------------------------------+
| [mark] Field boundaries from time   Austria, test tiles  [Change region]   How to read  About |  48 px, --ink
+----------------------------------------------------------------------+-------------------+
| BANNER STRIP (split colour, full map width, 1 line, never hidden)     |  PANEL 380 px      |
+----------------------------------------------------------------------+  (scrolls)        |
| [guide card, top-left, 3 steps]        | swipe line                   |  Region title      |
|                                        |                              |  About this region |
|  [Real fields (farmer declarations)] | [Six months (A6, our method)] |  Tile              |
|                                        O  <- handle                   |  Compare           |
|                                        |                              |  Image under fields|
| [legend, bottom-left]                  |          [basemap caption]   |  How this tile     |
|                                        |               [attribution]  |   scored           |
+----------------------------------------------------------------------+  Technical details |
| footer: attribution lines, 12 px, one compact strip                                       |
+------------------------------------------------------------------------------------------+
```

- Grid: `body` rows are header / main / footer. Main has `grid-template-columns: minmax(0,1fr)
  380px`. The banner strip sits **inside the map column**, above the map (`.map-col` is a flex
  column: banner, then a `.map-wrap` that flexes to fill).
- Panel: white, `border-left: 1px solid var(--line)`, padding 20 px 22 px. Sections are separated
  by `border-top: 1px solid var(--line)` with 18 px padding. No card boxes, no shadows.
- At 1180 px and below the panel is 340 px. At 980 px and below: the map is 62vh on top, then the
  panel below; the side tags shrink to 12 px; the guide card goes full width at the top of the map.
- Everything is left-aligned. Numbers in tables are right-aligned.

### 7.2 Start overlay

```
+------------------------------------------------------------------------------------------+
| header (same)                                                                            |
+------------------------------------------------------------------------------------------+
|  ░ map visible behind a scrim rgba(16,26,21,.78)                                         |
|  +-------------------------------------------------------------------------------------+ |
|  | Field boundaries from time            |  [thumb]  France                           | |
|  | (Charter 36.6)                        |           sentence …                       | |
|  | 2-sentence thesis (≤ 70 ch lines)     |           Declared fields to compare: Yes  | |
|  |                                       |           Validation tiles: selection …    | |
|  | What the scores say  (box, §8.2)      |  [thumb]  Austria …                        | |
|  |                                       |  [thumb]  Punjab …                         | |
|  | How to use it: 3 lines                |  [thumb]  Large areas (10 km blocks) …     | |
|  +-------------------------------------------------------------------------------------+ |
+------------------------------------------------------------------------------------------+
```

- The sheet is `--canvas`, max-width 1180 px, centred, radius 6, padding 32 px. It has two
  columns, 5fr and 7fr. At 980 px and below it becomes one column, and the sheet scrolls.
- Each region entry is a row. On the left is a 104 px square thumbnail (`object-fit: cover`,
  `image-rendering: pixelated`, `background: --map-bg`, radius 4). On the right are the name
  (Charter 29.3), the sentence, a fact line and the link(s).
- Entries are separated by hairlines. The whole entry is clickable when it has one link; with two
  links (France test plus validation), the two links are separate buttons.
- An unavailable entry is at 55% opacity, with no link and the text "Not loaded yet."
- Close button (×, `aria-label="Close region chooser"`) at the top right of the sheet. Esc closes
  it. Closing just hides the overlay over the current run.

---

## 8. Components and exact copy

### 8.1 Header (`base.html`)

- Left: the brand mark (keep the CSS mark) and "Field boundaries from time". Drop the `<small>`
  subtitle.
- Then the crumb `{{ crumb }}` (15 px, `--marker` colour on `--ink`; 10.9:1).
- Then the button **"Change region"** (`id="open-start"`). On map pages it opens the overlay. On
  About it is a link to `/`.
- Nav, right-aligned, has three parts:
  - **"How to read this map"** (`id="open-guide"`, map pages only)
  - one link per available region entry, labelled "France", "Austria", "Punjab", "Large areas".
    Built from `regions`. For blocks, link to the first block entry.
  - "About"
- The current page gets `aria-current="page"`.
- **Required hrefs:** the region links carry the exact `_run_url` values, so `/unlabelled/` shows
  `/unlabelled/?run=pk-x` and `/?run=at-x` in the test. Do **not** use any `split-…` class names
  on nav or overlay items (a test asserts that `split-unlabelled` is absent from `/`).
- Remove the header run `<select>` and `.run-tag`. The run picker moves to Technical details
  (§8.5). It keeps `id="run-select"` and the `form.run-pick` GET to the current page.

### 8.2 Start overlay (`templates/fieldmap/_start.html`, included by map.html and unlabelled.html)

```html
<div id="start" class="start" data-open="{% if show_start %}1{% else %}0{% endif %}" role="dialog" aria-modal="true" aria-labelledby="start-title">
```

CSS: `.start[data-open="0"] { display: none }`. JS toggles `data-open`.

**Left column, exact copy:**

- Title (h1 `#start-title`): **Field boundaries from time**
- Paragraph: "One satellite image often cannot show where one field ends and the next begins. A
  season of images can: neighbouring crops green up and are harvested at different times. This
  map shows fields found from six monthly Sentinel-2 images of 2019, with no labelled training
  data and no trained model."
- Box heading (h2, 18.75): **What the scores say**
- Box intro line: "Test tiles, each set scored once, after the settings were frozen."
- Box bullets (from poster Tiles 1–4; type the numbers exactly, do not round):
  - "France: six months found fields better than the single month selected on validation (July):
    field F1 +0.1432 (unmasked +0.1030), 269 test tiles."
  - "Austria, with the French settings: the same gain held, +0.1035 (unmasked +0.0682), 280 test
    tiles."
  - "Overall the method finds few fields: field F1 0.2840 (unmasked 0.1988) on the French test
    tiles; 6,508 of 28,888 scored declared fields were found."
  - "Fields under 0.5 ha were almost never found: recall 0.0197 (France test)."
- Box footnote (12 px, `--muted`): "F1 runs from 0 to 1: 1 means every declared field was found
  and nothing extra was drawn. A predicted field counts as found when it overlaps a declared field
  by more than half. The unmasked score also counts predicted fields outside declared farmland as
  errors. The large, regular French and Austrian fields validate the pipeline; they do not settle
  the small-field case (see Punjab)."
- Heading **How to use it**, then three lines:
  1. "Choose a region on the right."
  2. "Click a yellow dot to open one satellite tile."
  3. "Drag the white line to compare two layers; click any field for details."

**Right column (one entry per region, in order):**

| Region | Name | Sentence | Fact line | Link label(s) |
|---|---|---|---|---|
| fr | France | "Satellite tiles of 2.56 km from farmland across France, where farmers declare their fields. Compare the fields our method found with the declared ones." | "Declared fields to compare: yes. {n_layers} of {n_tiles} tiles have map layers." | Test entry (if loaded): "Open test tiles (results, read once)". Validation entry: "Open validation tiles (selection numbers, not results)" |
| at | Austria | "Satellite tiles of 2.56 km from Austrian farmland, scored once. Switch between the settings chosen in France and settings re-chosen in Austria." | "Declared fields to compare: yes. {n_layers} of {n_tiles} tiles have map layers." | "Open Austria test tiles (results, read once)" |
| pk | Punjab | "{n_tiles} tiles of 2.56 km in Punjab, Pakistan, where many fields are under half a hectare: smaller than the method could resolve in France." | "Declared fields to compare: no. No ground truth exists, so nothing is scored." | "Open Punjab tiles (unscored)" |
| blocks | Large areas (10 km blocks) | "{n} area(s) of 10.24 km, each 16 tiles side by side: {entry labels, joined with commas and a final "and"}. The method ran tile by tile, so fields are cut at straight seams every 2.56 km, and neighbours with similar greenness merge." | "Declared fields to compare: no. Nothing is scored." | one link per block entry: "Open {`_block_label`}" |

- The thumbnail `alt` is "Satellite image of tile {file_id}, July 2019". With no thumb, show an
  empty `--map-bg` square.
- The thumb caption (12 px, under the image) is "Tile {file_id}, first by id". This states the
  pick rule.

### 8.3 Banner strip

```html
<div class="banners"><div class="banner banner-{{ mode }} split-{{ run.split }}" role="note">{{ banner }}</div></div>
```

- This is the same markup as now, moved into the map column on map pages. On About it stays under
  the header.
- One line, 13.5 px, weight 700, padding 7 px 16 px. Wrap if needed; never truncate.
- `.banner-caption` is **no longer** rendered in the strip on map pages; the caption moves to the
  panel. About keeps the base.html default.
- Implementation: base.html renders the banner block via `{% block banners %}…{% endblock %}`.
  map.html and unlabelled.html override it with an empty block and render the strip inside
  `.map-col`.

### 8.4 Guide card (on the map, top left, `id="guide"`)

- The card is white, radius 6, padding 16 px, width 320 px, with a 1 px `--line` border and no
  shadow.
- Heading: **How to read this map**
- Ordered list (numbered: this is a real sequence):
  1. Labelled runs: "**Pick a tile.** Each yellow dot is one satellite image, 2.56 km across. Click
     one, or use an example button on the right." Render the clause ", or use an example button on
     the right" only once the P1 example buttons exist; until then the sentence ends "Click one."
     Unlabelled and block runs: "**Pick a tile.** Each yellow dot is one satellite image, 2.56 km
     across. Click one, or a tile button on the right."
     Block runs only: "**Look at the whole area.** All 16 tiles are already open."
  2. Labelled: "**Drag the white line.** Left of it: the fields farmers declared. Right of it: the
     fields our method found from six months of images."
     Unlabelled and block: "**Drag the white line.** Left of it: the satellite image alone. Right of
     it: the fields our method found from six months of images. No declared fields exist here."
  3. "**Click any field.** A box shows its size, which method drew it and, where declared fields
     exist, whether it matches one."
- Buttons: **"Got it"** (accent, primary) and **"Show again later"** (text button).
  - "Got it" hides the card and sets `localStorage["fieldmap.guide"]="done"`.
  - "Show again later" only hides it for this page load.
- The header's "How to read this map" always re-opens it.
- Show it on load when `localStorage["fieldmap.guide"] !== "done"`. Wrap localStorage access in
  try/catch (private windows).
- This text lives **in the template** (map.html / unlabelled.html through the panel partial), not
  in JS. That way tests can read it, and it shows even if JS fails.

### 8.5 Right panel (`templates/fieldmap/_panel.html`, included by both map templates)

Sections in order. Headings are h2, 18.75 px, 700, sentence case.

**a. Region title.** h1 in Charter 23.4: the region name ("France", "Austria", "Punjab", "Large
area"), then the crumb's kind on the next line, 13.5 px `--ink-2`.

**b. "About this region"** (`id="sec-region"`):

- `{{ run.caption }}` if non-empty, full text, 13.5 px, line-height 1.5, inside a block with a
  left 3 px `--info-line` border.
- Fixed sentence per kind (exact):
  - val: "These tiles were used to choose the method's settings, so any score shown here is a
    selection number, not a result."
  - test / at-test: "These tiles were scored once, after the settings were frozen. Scores shown
    here are test results."
  - unlabelled (Punjab): "No farmer declarations exist for these tiles, so nothing can be checked
    or scored."
  - block: "Each area is 4 × 4 tiles of 2.56 km. The method ran on each tile separately, so
    fields are cut where tiles meet (the dashed lines). Nothing is scored."
  - block whose `_block_region` is fr or at, an added sentence: "The images under these fields are our own
    2019 Sentinel-2 composite, built the same way as the Punjab tiles, not the AI4Boundaries
    composite."
  - synthetic: no added sentence (the banner says it).

**c. "Tile"** (`id="sec-chip"`, keep the id):

- **Nothing open.**
  - Labelled runs: "Click a yellow dot on the map, or open an example:", then the example buttons
    (§9.2).
  - Unlabelled runs: "Click a yellow dot on the map, or open a tile:", then one button per tile
    with layers, labelled by file_id, in file_id order.
  - Blocks: skip this state (all tiles open).
- **Tile open:**
  - Line 1: "Image tile, 2.56 km" (13.5 `--ink-2`)
  - Line 2: the file_id (`.chip-id`, 23.4 px, 700)
  - Line 3: "Declared fields: yes" or "Declared fields: none for this tile" (+ " ({note})" when
    the chip note is non-empty)
  - Button "Back to all tiles" (fits the region, clears the tile layers, keeps the compare
    settings)
- Keep `#chip-head` and `#chip-note`.

**d. "Compare"** (`id="sec-compare"`):

- Segmented control (two radio buttons styled as one pill bar): **"Swipe"** | **"One layer"**.
  Default Swipe.
- P1 preset buttons (one row, wrap allowed). Only presets whose layers exist for the run appear
  (§10):
  - "Real fields vs six months"
  - "One month vs six months"
  - "Edge baseline vs six months"
  - unlabelled/block: "Image vs six months" and "Edge baseline vs six months"
- Two labelled selects:
  - **"Left of the line"** (`id="left-select"`)
  - **"Right of the line"** (`id="right-select"`)
  - In One-layer mode only the right select shows, relabelled **"Layer shown"**.
- Austria only (P1): segmented control **"Settings"**: "Chosen in France (transfer)" |
  "Re-chosen in Austria (local)". `id="settings-T"` / `id="settings-L"`.
- Hint under the selects (13.5 `--muted`): "Colours only tell neighbouring fields apart. The same
  colour on both sides of the line does not mean a match."
- **"Colour fields by"** (labelled runs only, P1): radio "Each field its own colour" (default) |
  "Matched or missed".
- **"Field colour strength"** range slider, 0 to 0.85, default 0.45 (`id="fill-opacity"`).

**e. "Image under the fields"** (`id="sec-layers"`, keep the id):

- Radio group:
  - "Satellite photo, July 2019" (`id="true-toggle"`, default when a tile opens)
  - "Greenness (NDVI)" (`id="ndvi-toggle"`)
  - "None: basemap only"
- The six-month strip: keep `#strip` thumbnails, with labels "Mar Apr May Jun Jul Aug" (not "03").
  Clicking one selects Greenness and that month. Keep `#ndvi-month` (range 0–5) and `#ndvi-label`.
  The label shows "May 2019", not "2019-05-01".
- **"Image strength"** range slider (`id="opacity"`, keep), default 1.0 for the satellite photo and
  0.85 for NDVI (applied when the radio changes).

**f. "How this tile scored"** (`id="sec-scores"`, keep the id).

- Rendered server-side only when `scored_run` is true. Add `scored_run = run.split in ("val",
  "test", "at-test")` to the context.
- For other runs the section is absent from the HTML, **but `{{ score_caption }}` still renders**
  as `<p class="caption">` inside Technical details.
- Before a tile is open, the section shows "Open a tile to see its score."

- Kind line, bold:
  - selection: "Selection number, not a result: settings were chosen on these tiles."
  - test: "Test result, scored once."
- One row per method currently on a side (skip references and Image only), as a 3-column table:
  method short name | F1 | found.
  - The F1 cell reads "0.412 (unmasked 0.331)", 3 decimals, or "n/a".
  - The found cell reads "12 of 30 declared fields". That is TP and TP+FN from the chip scores;
    `n_ref_scored` also equals TP+FN, so use `n_ref_scored`.
- Explanation line (13.5 `--muted`): "F1 runs from 0 to 1 (1 = every declared field found, nothing
  extra). A predicted field counts as found when it overlaps a declared field by more than half.
  Unmasked also counts predicted fields outside declared farmland as errors."
- `<p class="caption">{{ score_caption }}</p>`, kept verbatim.

**g. "Technical details"** (`<details id="sec-tech">`, closed by default, summary "Technical
details"):

- "Method (technical name)": `<select id="arm-select">` listing **every** arm of the run, with the
  label from §10 and the code. Changing it sets the right side to that arm (switching to Swipe if
  needed).
- The full per-tile score table (the current `renderScores` table: all arms, F1 m., F1 u., P, R,
  OS, US, BF₂), with the TP/FP/FN line for the right-side arm. Only when the run is scored.
- `details.c1` with the C1 text, verbatim.
- For runs with no score, `<p class="caption">{{ score_caption }}</p>` sits here.
- The run picker: `form.run-pick` with `select#run-select` listing every run id, plus "Run:
  {run_id}" text.

### 8.6 Legend (`L.Control`, bottom left, `.legend`)

White at 0.95, radius 6, padding 12 px, max-width 280 px, 12 px text, line-height 1.5. Headings
are 13.5 px 700, sentence case. Content depends on state:

- **Overview** (no tile open):
  - yellow dot: "Image tile with map layers (click to open)"
  - grey dot: "Image tile without map layers"
- **Tile open, Swipe mode:**
  - Two rows with a 20 × 12 swatch: "Left of the line: {left label}" and "Right of the line:
    {right label}".
  - Identity mode adds a row of the 8 palette squares (8 × 12 each, 2 px gap) with the text
    "Each colour is one field. Colours only tell neighbouring fields apart; the same colour on
    both sides does not mean a match."
  - A white-outline swatch: "White line: field border".
  - Result mode replaces the palette row with:
    - blue: "Matched: overlaps a declared field by more than half"
    - amber: "Not matched"
    - dashed white: "Not scored: touches the tile edge, or lies mostly outside declared farmland"
    - black dashed: "One predicted field covering 2 or more declared fields"
  - Then the image row:
    - satellite: "Image: Sentinel-2, July 2019"
    - NDVI: the viridis bar (§6.7)
- **One-layer mode:** the same, with a single "Layer: {label}" row.
- **Blocks:** add "Dashed lines: edges of the 2.56 km tiles the method ran on".

### 8.7 Popups (plain language)

Max width 300 px, 13.5 px. The title is h4, 15 px 700. Rows are a two-column table: label in
`--ink-2`, value right-aligned. The NDVI sparkline stays (its aria-label is "Greenness, March to
August 2019"), with the caption "Greenness through the season" above it.

**Predicted field.** Title "Field found by {method short label}". Rows:

1. "Size": `{area_ha} ha` (2 decimals).
2. "Checked against declared fields", by `status`:
   - TP: "Yes, found: overlaps declared field {matched_ref} by {iou} (more than 0.5 needed)"
   - FP: "No declared field overlaps it by more than half"
   - void: "Mostly outside declared farmland; not counted in the main score"
   - frame: "Touches the tile edge; not scored"
   - none: "No declared fields here, so it cannot be checked"
3. If `under_seg`: "Note": "Covers 2 or more declared fields (merged)".
4. Last, a small muted line: "Technical: segment {label}, method {arm}, status {status}".

**Declared field.** Title "Declared field (farmer declaration)". `a = per_arm[compared arm]`.
Rows:

1. "Size": `{area_ha} ha`, size class `{XS|S|M|L}` with the gloss XS "under 0.5 ha", S "0.5–2 ha",
   M "2–10 ha", L "10 ha or more".
2. "Found by {compared method short label}?":
   - TP: "Yes: best overlap {iou_best}"
   - FN: "No: best overlap {iou_best} (more than 0.5 needed)"
   - frame: "Not scored: touches the tile edge"
   - missing: "Not scored for this method"
3. Last, a technical line: "Technical: field {field_id}, os_r {os_r}, us_r {us_r}" (4 decimals).

Format numbers with the existing `fmt()`. `null` prints "n/a".

### 8.8 Footer (`base.html`)

- One compact strip: 12 px, `--canvas` background, padding 6 px 16 px.
- The paragraphs are verbatim as now, chosen by `footer_source` and `footer_districts`:
  - For `s2-earth-search`, the existing unlabelled paragraph. When `footer_districts` is false,
    render it without its last sentence ("District boundaries: …").
  - Add this paragraph on every page: "Satellite basemap: Esri World Imagery, present-day, not
    2019 ({Esri attribution string as copied in §6.6})."
- The OSM paragraph stays.

---

## 9. Interaction rules

### 9.1 Entering a region (page load with a run)

1. Fetch `chips.geojson`. Build markers and footprints (§6.5) for **all** tiles. Unlabelled pages
   keep today's filter: unlabelled tiles with layers only.
2. Fit the map to the bounds of tiles with `has_layers`, padded 0.15. If no tile has layers, fit
   all tiles.
3. Show the guide if it has not been dismissed.
4. On zoom, swap markers (below 11) and footprints (11 and above).
5. Single-tile runs, and the Punjab run with 6 tiles: do not auto-open. Wait for a click or a tile
   button. Exception: keep today's behaviour of opening the only tile when exactly one exists.

### 9.2 Example tiles (labelled and scored runs, P1)

1. Pool: tiles with `has_layers && has_ref` and a non-null `scores[defaultArm].F1_masked`. The
   default arm is A6, or A6^T for Austria; that is the current `cfg.defaultArm`.
2. Sort ascending by that F1 (ties by file_id). With n = the pool size, pick indices
   `Math.floor((n-1)*q)` for q = 0.25, 0.5 and 0.75.
3. Buttons, in this order:
   - "Lower-scoring tile (25th percentile)"
   - "Typical tile (median)"
   - "Higher-scoring tile (75th percentile)"
4. Under the buttons, 12 px `--muted`:
   - val: "Picked by A6 field F1 among the {n} tiles that have map layers and a score. These are
     selection numbers, not results."
   - test: "… These are test numbers, scored once."
5. If n < 3, show only "Typical tile (median)". If n = 0, show no buttons.

### 9.3 Swipe

**Panes.**

| Pane | z-index | Holds | Clipped? |
|---|---|---|---|
| `imagery` | 350 | chip PNG overlays | no; imagery shows on both sides |
| `left` | 450 | the left layer | yes |
| `right` | 455 | the right layer | yes |
| `seams` | 470 | block tile grid | no |
| `index` | 640 | markers and footprints | no |

- Every GeoJSON layer is created with `pane: "left"` or `pane: "right"`. Because the pane is not
  `overlayPane`, Leaflet makes one SVG renderer per pane. Check that the `<svg>` lands inside each
  pane div.

**Clip.** Use the property `leaflet-side-by-side` uses, `clip: rect()`. It applies to the
absolutely positioned pane divs.

```js
function updateClip() {
  if (state.mode !== "swipe") { leftPane.style.clip = rightPane.style.clip = ""; return; }
  var size = map.getSize(), nw = map.containerPointToLayerPoint([0, 0]), se = map.containerPointToLayerPoint(size);
  var x = nw.x + size.x * state.split;               // state.split in [0,1], default 0.5
  leftPane.style.clip  = "rect(" + [nw.y, x, se.y, nw.x].join("px,") + "px)";
  rightPane.style.clip = "rect(" + [nw.y, se.x, se.y, x].join("px,") + "px)";
  divider.style.left = (size.x * state.split) + "px";
  positionTags();
}
map.on("move zoom zoomend resize viewreset", updateClip);
```

**Control.**

- An `<input type="range" id="swipe" min="0" max="1" step="any" value="0.5"
  aria-label="Compare position: left layer versus right layer">`, absolutely positioned across the
  full map width at mid-height, inside the map container with z-index 800.
- CSS: the input and its track get `pointer-events: none`. The thumb
  (`::-webkit-slider-thumb`, `::-moz-range-thumb`) gets `pointer-events: auto`, 36 px, white, a
  2 px `--ink` ring, and a cursor `ew-resize`.
- On `mousedown touchstart pointerdown` on the input: `map.dragging.disable()`. On the `up`
  events on `document`: `map.dragging.enable()`. Also call `L.DomEvent.disableClickPropagation`
  on it.
- On `input`, set `state.split` and run `updateClip()`. Keyboard arrows work natively.
- The divider is a `div.swipe-line`: 3 px white, full height, `pointer-events: none`,
  `box-shadow: 0 0 0 1px rgba(0,0,0,.35)` so it reads on bright fields.

**Side tags.** Two `div.side-tag` elements at top 12 px. The left tag is right-aligned to the
divider (`right: calc(100% - x + 10px)`); the right tag starts at `x + 10px`. Each tag is 13.5 px
700, white on `--tag-bg`, radius 12, padding 5 px 12 px, `max-width: 42%`, `white-space: normal` (wrap to two lines, never truncate). The text
is the side's long label from §10. When the line is within 140 px of an edge, hide the tag on that side.

**One-layer mode.** The left pane is emptied, clips are cleared, and the divider, input and left
tag are hidden. The right tag stays as a single top-left tag.

**Hit-testing.** Clicks on the clipped-away half must not open that side's popup. Acceptance check
A7 tests this. If the browser still delivers clicks to clipped SVG paths, add a guard in each
layer's click handler: ignore the click when `e.containerPoint.x` is on the other side of
`size.x * state.split`. The guard only stops the wrong popup. It does not make the visible side clickable where the hidden side's path lies over it. If A7 still fails, raise the z-index of the pane on the pointer's side on `mousemove` (left pane above right when x < split, else the reverse).

### 9.4 Opening a tile

1. Set `state.sel`, restyle the footprints, fetch the chip detail (as today), then render the Tile
   section.
2. Build the side options from the tile's layers (§10).
3. Keep the user's current left/right choice if both still exist on this tile. Otherwise use the
   run default; if the default left (Real fields) is missing on this tile, the left falls back to
   "Image only".
4. Draw the left and right layers (fetch the GeoJSON once per layer and cache by URL in
   `state.cache`), the imagery (satellite photo by default), and the strip.
5. Fit to the tile bbox with padding 30.
6. Render the legend and the score block.

### 9.5 Changes

- **Side select, preset, settings toggle or arm-select:** redraw only the affected side(s), then
  update the tags, legend and score block.
- **Colour mode or fill strength:** `setStyle` on both sides; no refetch.
- **Zoom across 15:** restyle the outline weight.
- **Image radio, strip or month slider:** swap the image overlay (and set the default strength
  for that image type).

### 9.6 Large-area (block) mode (P1)

When `cfg.runKind === "block"`:

- Load every tile on page load.
- Fetch the pred layers of all 16 tiles for the left and right sides, plus the 16 true-colour PNGs,
  and draw them all.
- Draw the 16 footprints in pane `seams` as white dashed lines (`dashArray "6 6"`, weight 1.2,
  opacity 0.75, non-interactive).
- The Tile section shows "16 tiles open" with no back button.
- NDVI month changes swap all 16 overlays.
- Popups name the tile: "Field found by … on tile {file_id}".

### 9.7 Keyboard and accessibility

- Every control is a native element. Focus ring: `outline: 2px solid var(--accent);
  outline-offset: 2px` on `:focus-visible`.
- Esc closes the overlay, then the guide.
- Under `prefers-reduced-motion: reduce`, call `fitBounds` with `{animate: false}`.
- The map keeps `role="application"` and an `aria-label` (update the text to "Map of satellite
  image tiles and fields").

---

## 10. Method names and the swipe option matrix

**Labels.** The long label goes in selects, tags and the legend. The short label goes in popups
and the score table. The technical code always stays visible inside the long label.

| Code (Austria: + ^T / ^L) | Long label | Short label |
|---|---|---|
| (reference) | Real fields (farmer declarations) | Real fields |
| (none) | Image only | Image only |
| A6 | Six months (A6, our method) | Six months (A6) |
| A1 | One month (A1, the single month selected on validation (July)) | One month (A1) |
| A1^L | One month (A1, the single month selected on validation (April)) | One month (A1) |
| Amean | Six-month average (Amean) | Six-month average (Amean) |
| C6 | Edge baseline (C6, CEWS-inspired re-implementation) | Edge baseline (C6) |
| E1 | Edge baseline on one month (E1) | E1 |
| KM / GMM | Per-pixel k-means (KM) / Per-pixel Gaussian mixture (GMM) | KM / GMM |
| B | Boundary-first watershed (B) | B |
| SKW | scikit-learn Ward (SKW) | SKW |
| FG / FS | Regular grid floor (FG) / Superpixels, not merged (FS) | FG / FS |
| A6-px | A6-px (pixel-level Ward, designed after the French test read) | A6-px |
| C6x | C6x (edge baseline variant, designed after the French test read) | C6x |

**Suffixes** (applied after the base label, inside the parentheses before the closing one):

- `-LF`: ", settings chosen without labels"
- `@base`: ", base settings"
- `^T`: ", French settings"
- `^L`: ", Austrian settings"

Any code not in the table: the label is the code itself. Old-run codes (`A6LF`, `A6_at_base`) are
not translated; they appear only through the run picker.

**Options per run kind.** An option appears in the side selects only when the open tile has that
layer (`layerOf("pred", arm)`, or `layerOf("ref")` for Real fields). Austria shows the main options
for the selected settings only. The remaining arms appear only in `#arm-select` (Technical
details).

| Run kind | Main options in side selects | Default left / right | Presets |
|---|---|---|---|
| val, test | Real fields; A6; A1; C6; Amean; Image only | Real fields / A6 | Real fields vs six months (Real/A6); One month vs six months (A1/A6); Edge baseline vs six months (C6/A6) |
| at-test | Real fields; A6^s; A1^s; C6^s; Amean^s; Image only (s = T or L) | Real fields / A6^T | same three; the settings toggle swaps ^T and ^L on both sides |
| unlabelled (Punjab) | A6; C6; Image only | Image only / A6 | Image vs six months (Image/A6); Edge baseline vs six months (C6/A6) |
| block | A6; C6 if exported; Image only | Image only / A6 | as Punjab, C6 preset only if C6 exists |
| synthetic | Real fields if present; A6; Image only | Real fields / A6 | Real fields vs six months |

The headline comparison is "One month vs six months" (A1 vs A6). It exists for France and Austria
only. Do not invent it for Punjab or the blocks, which have no A1 layer.

---

## 11. File-by-file changes

### 11.1 `views.py`

- Add `REGION_KEYS`, `FRANCE_FREEZE_FILE`, `BLOCK_LABELS`, `_is_block`, `_block_region`, `_block_label`, `_country`, `_run_url`, `_regions`,
  `_region_of` and `_run_kind` (§5).
- For the freeze file sha, reuse `hashlib` (already imported), with try/except `OSError` falling
  back to newest.
- `_page()`: add `regions`, `region_key`, `crumb`, `run_kind`, `scored_run`, `show_start`,
  `footer_source` and `footer_districts` to the context.
- `about_view()`: add `regions`, `crumb` and the footer keys.
- `_page_config()`: add `runKind`, `regionKey`, `crumb`, `scoreKind` and `scoreCaption`.
- `chips_geojson`: add `has_ref`.
- Do not change any existing string constant.
- Imports stay Django + stdlib.

### 11.2 `templates/fieldmap/base.html`

- Header per §8.1. Banner wrapped in `{% block banners %}` (§8.3). Footer per §8.8.
- Add `{% block head %}` usage unchanged.
- Body class becomes `page-{{ mode }} kind-{{ run_kind }}`.

### 11.3 `templates/fieldmap/map.html` and `unlabelled.html`

- Both become thin wrappers. They override `banners` with nothing and render:

  ```
  <main class="workspace">
    <div class="map-col">
      <div class="banners">…banner strip…</div>
      <div class="map-wrap">
        <div id="map" …></div>
        {% include "fieldmap/_guide.html" %}
      </div>
    </div>
    {% include "fieldmap/_panel.html" %}
  </main>
  {% include "fieldmap/_start.html" %}
  ```

  followed by `json_script`, `leaflet.js` and `map.js`.
- The swipe input, divider and tags are created by JS inside `#map`'s container.
- `unlabelled.html` must not render `id="ref-toggle"`. No template renders `ref-toggle` any more;
  the reference is a side option.
- Keep the "No export loaded" empty states.

### 11.4 New partials

- `_start.html` (§8.2)
- `_guide.html` (§8.4): its kind-dependent lines use `run_kind` in the template.
- `_panel.html` (§8.5): sections are conditional on `mode`, `run_kind` and `run.split`.

### 11.5 `static/fieldmap/map.js`

A rewrite in the same style: an IIFE, `"use strict"`, ES5, no build step. Keep `esc`, `fmt`,
`getJSON`, `hex`, `viridis` and `sparkline`. The structure:

```
config + constants   PALETTE, RESULT, ESRI_URL, ESRI_ATTR, OSM_URL, OSM_ATTR, LABELS, SUFFIX
state                { mode:"swipe", split:.5, left, right, settings:"T", colourBy:"identity",
                       fill:.45, sel, detail, cache:{}, layers:{left,right,image[],seams}, month, chips }
helpers              fnv1a(str), armLabel(code,long), sideOptions(detail), defaultSides(), presetList()
map + panes + basemaps + layers control + basemap caption
index layer          buildIndex(fc), updateIndexForZoom()
start overlay        open/close, Esc, #open-start
guide                show/hide, localStorage
swipe                buildSwipe(), updateClip(), positionTags()
tile                 openTile(id), backToAll(), openAllTiles() [blocks]
sides                drawSide(which), styleFor(feature, which), popupFor(feature, which)
imagery              drawImage(), renderStrip()
panel renderers      renderTile(), renderCompare(), renderScores(), renderTechTable(), renderExamples()
legend               renderLegend()
wiring               all event listeners
boot                 loadChips().then(enterRegion)
```

- Keep the comment "Everything shown comes from the API; nothing is recomputed." Sorting tiles by
  their API score for the example buttons is selection, not recomputation; say so in a comment.

### 11.6 `templates/fieldmap/about.html`

Change **only** the "Basemap:" paragraph. Prepend "Satellite basemap: Esri World Imagery
(present-day imagery, not 2019), {Esri attribution string}. Street basemap: " to the existing
sentence, which then continues unchanged. Edit with an exact string replacement on that paragraph
only. Another implementer may be editing other parts of this file.

### 11.7 `static/fieldmap/map.css`

- Rewrite against the tokens (§6.1 and §6.2) and the layout (§7). Keep the class names the
  templates use (`banner`, `banner-caption`, `split-*`, `legend`, `strip`, `chip-id`, `caption`,
  `hint`, `muted`, `prose`, `table-scroll`, `log`, `empty`, `attribution`), and add the new ones.
- Keep the `.prose` and About styles working, with the About page restyled to the same tokens.
- Remove every `text-transform: uppercase`.

### 11.8 `tests.py`

See §12. Leave `vendor/` untouched.

---

## 12. Tests

### 12.1 Existing tests: all must pass unchanged

The spec is written so that no existing assertion needs editing. If one fails, the
implementation is wrong, not the test. These are the assertions to keep alive:

| Test | What it relies on |
|---|---|
| `test_w10_map_page` | banner text; the AI4Boundaries attribution; `fieldmap/vendor/leaflet/leaflet.js`; no "unpkg.com"; `id="arm-select"`; "No score exists for this run."; "Gate caveat C1" |
| `test_unlabelled_page` | no `id="ref-toggle"` |
| `test_unlabelled_page_defaults_and_nav_links` | "split-unlabelled" and "PK-CAP" on `/unlabelled/`; the hrefs `/unlabelled/?run=pk-x` and `/?run=at-x`; "split-" on `/`; **no "split-unlabelled" on `/`** |
| `test_footer_attribution_by_split` | Element 84 in the footer for unlabelled runs, no AI4Boundaries there; AI4Boundaries in the footer for at-test |
| `test_score_caption_by_split`, `test_at_test_and_caption_load_and_show` | caption texts, `run.caption` rendered |
| About tests | the about.html texts |
| `test_no_view_opens_an_image_or_a_mask` | views open only `.geojson`/`.png` under the data dir. The new freeze-file sha read is under `FROZEN_DIR`, not the data dir, so it passes the filter. Read it with `Path.read_bytes()` as `_freeze_of` does. |

### 12.2 New tests (add to `PageTests`, or a new `RedesignTests(DemoCase)`)

1. `test_start_overlay_open_only_without_run`:
   - `/` contains `id="start"` and `data-open="1"`.
   - `/?run=synthetic-0001` contains `data-open="0"`.
   - `/unlabelled/` contains `data-open="0"`.
2. `test_regions_choose_freeze_matched_val_run`:
   - Override `FROZEN_DIR` to a temp dir and write `frozen_v3.json` there with any content. Compute
     its sha256.
   - Create two val runs: `val-old` (created 2020-01-01, `frozen_sha256` = that sha) and `val-new`
     (created 2020-01-02, `frozen_sha256 = "b"*64`).
   - Assert the overlay (the substring from `id="start"` to the end of the overlay) links
     `/?run=val-old` and does not link `/?run=val-new`.
   - Delete the file and fetch again: the overlay links `/?run=val-new`, the newest val run.
3. `test_basemap_caption_and_no_remote_assets`:
   - `/` and `/unlabelled/` contain "Satellite basemap: present-day imagery, not 2019" (in
     the template, e.g. a `<div class="basemap-note">`; JS hides or shows it).
   - `re.search(r'<script[^>]+src="https?://', html)` is None.
   - `re.search(r'<link[^>]+href="https?://', html)` is None.
4. `test_guide_and_plain_language`:
   - `/` contains "How to read this map", "Drag the white line" and "Click any field".
   - `/unlabelled/?run=` (a run updated to split unlabelled) contains "No declared fields exist
     here."
5. `test_scored_runs_show_score_section_unscored_do_not`:
   - With split `val`, `id="sec-scores"` is present.
   - With split `unlabelled` on `/unlabelled/`, `id="sec-scores"` is absent, and "No score
     exists for this run." is present (Technical details).
6. `test_chips_geojson_has_ref`:
   - `SYN_0001.has_ref is True`, `SYN_0002.has_ref is False`.
7. `test_no_phenology_and_wording_locks`:
   - Read `map.js`, `map.html`, `unlabelled.html` and the new partials (not `about.html`) and assert "phenology"
     is absent.
   - Assert `map.js` contains "the single month selected on validation (July)" and
     "CEWS-inspired re-implementation", and does not contain "best single date".
8. `test_block_runs_are_detected`:
   - Create unlabelled runs `block-fr-0123456789ab` and `block-pk-0123456789ab` (no chips needed),
     and `pk-x` (unlabelled, not a block).
   - Assert the overlay's Large areas entry links `/unlabelled/?run=block-fr-0123456789ab` with the
     label "France (Beauce)", and `/unlabelled/?run=block-pk-0123456789ab` with "Punjab (Sahiwal)".
   - Assert the Punjab entry links `/unlabelled/?run=pk-x`, not a block.
   - Assert `/unlabelled/?run=block-fr-0123456789ab` has a footer without "geoBoundaries", and
     `/unlabelled/?run=block-pk-0123456789ab` has one with it.
9. `test_static_assets_served`: unchanged. Add new static files only if you create any; the spec
   needs none.

---

## 13. Acceptance checks

Run the real db on `runserver 127.0.0.1:8765`. Use PID-managed stop only; never `pkill`.
Screenshots go to `/tmp/ui-shots/`, not into the project.

### 13.1 Functional

- **A1.** Both test suites pass. Paste the counts.
- **A2.** `/` opens with the overlay. All four regions appear; "Large areas" reads "Not loaded yet."
  until a block run is loaded. The France entry links `val-5582f6e8ad5e`, not `val-db33b62a143b`.
- **A3.** France: the map fits to the 37 yellow dots, and the grey dots are visible and smaller.
  At zoom ≥ 11 the footprints replace the dots.
- **A4.** Open "Typical tile (median)". Swipe shows Real fields on the left and Six months (A6) on
  the right. The fills use identity colours with white outlines, and the tags show the right labels.
- **A5.** Drag the handle and press the arrow keys: the clip follows, the map does not pan while
  dragging, and the map still pans when dragging elsewhere.
- **A6.** Pan and zoom with Swipe on: the clip stays aligned with the line (no offset after
  panning).
- **A7.** Click a field left of the line: the popup is "Declared field…". Click right of the line:
  "Field found by Six months (A6)". A click never opens the hidden side's popup.
- **A8.** Preset "One month vs six months": the left tag reads "One month (A1, the single month
  selected on validation (July))".
- **A9.** "Matched or missed": the legend changes, blue and amber show, and merged fields have black
  dashed borders.
- **A10.** Austria: the settings toggle swaps A6^T↔A6^L on both sides. Under Austrian settings the
  A1 label says "(April)". The score block says "Test result, scored once." and every F1 shows
  "(unmasked …)".
- **A11.** France val: the score block says "Selection number, not a result…", and the example
  note says "selection numbers".
- **A12.** Punjab: there is no score block, no example buttons and no "Real fields" option. The
  caption is shown in full in "About this region". Default Swipe is Image only / Six months (A6).
  The footer credits Element 84 and geoBoundaries.
- **A13.** Offline: block `server.arcgisonline.com` and `tile.openstreetmap.org` in DevTools
  (request blocking). The map background is dark green, the chip satellite photo and fields still
  show, and there is no JS error except failed tile requests.
- **A14.** "phenology" does not appear in `/` or `/unlabelled/` (About is exempt, §2).
  `grep -rn "best single date" webapp/fieldmap/static webapp/fieldmap/templates` matches only the
  C1 text in `_panel.html`.
- **A15.** At 1024 px and 800 px widths: no horizontal scroll, the panel is readable, and the
  overlay is a single column at 800 px.

### 13.2 Screenshot checklist (1440 × 900 unless stated)

1. `01-start.png`: the overlay with four entries, thumbnails and the "What the scores say" box.
2. `02-france-overview.png`: Esri imagery, yellow dots, amber banner, legend, guide card.
3. `03-france-swipe.png`: a tile open, swipe at about 40%, both tags, one popup open.
4. `04-one-vs-six.png`: the A1 vs A6 preset on the same tile.
5. `05-result-colours.png`: "Matched or missed" mode with its legend.
6. `06-ndvi-may.png`: Greenness for May, with the viridis legend.
7. `07-austria-local.png`: Austria tile, Austrian settings, score block visible.
8. `08-punjab.png`: Punjab tile, Image only vs A6, caption in the panel.
9. `09-block.png`: a block run with 16 tiles and dashed seams (only once loaded).
10. `10-offline.png`: A13's state.
11. `11-narrow-800.png`: the 800 px layout.

Review each screenshot for label collisions, tag overlap at the line, legend overflow and the
contrast of white outlines on bright soil. If the outlines vanish on pale soil, raise the outline
weight to 1.4 at all zooms. Do not add a dark halo.

---

## 14. Open items

1. **Block run format: settled** (project-lead ruling, 2026-12-07). The run_id is
   `block-<region>-<12hex>` with region pk, fr or at. mosaic-builder's exporter in `mosaic/` writes
   the caption and source credits. `_is_block` is `run_id.startswith("block-")`, and the card
   label comes from the region part. The arms and file_id pattern are whatever that exporter
   writes. The UI offers only the layers present (§10), so it does not depend on them. The
   about.html "phenology" wording is out of scope.
   Confirmed by mosaic-builder:
   - Runs: `block-pk-5582f6e8ad5e`, `block-fr-5582f6e8ad5e` and `block-at-5582f6e8ad5e`, split
     `unlabelled`.
   - Tiles: 16 per run, ids `PKM_00`..`PKM_33` (two digits = row, column; row 0 = north).
   - Methods: A6 and C6. Layers per tile: pred, ndvi and truecolour, with no ref.
   - Caption: each run's caption already discloses the seams and "not the AI4Boundaries
     composite". The §8.5 fixed sentence repeats the composite point; keep it.
2. **Esri attribution string.** The implementer copies it from Esri's page (§6.6) and records the
   URL and date in a code comment.
3. **ADR.** The redesign is a presentation decision. If Fatimah wants it on record, the next free
   ADR number is 0015 (`ls docs/decisions/` shows 0014 last). This spec does not write it.
4. **French test layer.** If a `split == "test"` French run is loaded later, the France entry
   lists it first, as a result, read once. No other change is needed.
