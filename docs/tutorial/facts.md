# Field-boundary web demo: facts for the tutorial writer

Captured 2026-12-07 from a live server on 127.0.0.1:8766 (own instance, since stopped), Chromium 1600x1000, localStorage cleared first.
Screenshots: `docs/tutorial/img/NN-name.png`. Everything below was observed or read from the templates and `map.js`.

## 0. Layout of every map page

- Dark top bar. Left to right: logo link "Field boundaries from time"; region name in yellow (e.g. "France, validation tiles"); button **Change region**; on the right the nav: **How to read this map** (a button), **France**, **Austria**, **Punjab**, **Large areas**, **About** (links; the current one is highlighted).
- Under the bar, a coloured banner with the run's fixed sentence (see section 3).
- Map on the left. Right-hand side panel ("Controls and numbers"), scrolls on its own. Panel sections, top to bottom: region title, **About this region**, **Tile**, **Compare**, **Image under the fields**, **How this tile scored** (scored regions only), **Technical details** (collapsed).
- Map furniture: top right a layers icon (basemap switcher) and **+** / **-** zoom buttons; bottom left a **Map key** box (click the triangle to fold it); bottom right the caption "Satellite basemap: present-day imagery, not 2019"; page footer holds data credits.
- Hover tooltip on a dot: "Image tile, 2.56 km: FR_42736. Click to open." (grey dots: "No map layers were exported for this tile.")

## 1. Screenshot-by-screenshot

### 01 start screen (01-start-screen.png)
- Shown automatically on a first visit to `/` (and again after **Change region**). A white sheet over the map, close button x top right (also Esc).
- Left column: title "Field boundaries from time", intro paragraph, box **What the scores say** (heading; says "Test tiles, each set scored once, after the settings were frozen." then four bullets: France +0.1432 (unmasked +0.1030) 269 test tiles; Austria +0.1035 (unmasked +0.0682) 280 test tiles; overall F1 0.2840 (unmasked 0.1988), 6,508 of 28,888 declared fields found; fields under 0.5 ha recall 0.0197), then the F1 explanation. Then **How to use it**: 1 Choose a region on the right. 2 Click a yellow dot to open one satellite tile. 3 Drag the white line to compare two layers; click any field for details.
- Right column, four cards each with a thumbnail and a blue button:
  - **France**: "37 of 281 tiles have map layers." Button: **Open validation tiles (selection numbers, not results)**
  - **Austria**: "42 of 287 tiles have map layers." Button: **Open Austria test tiles (results, read once)**
  - **Punjab**: "6 tiles of 2.56 km ... " "Declared fields to compare: no. No ground truth exists, so nothing is scored." Button: **Open Punjab tiles (unscored)**
  - **Large areas (10 km blocks)**: "3 areas of 10.24 km, each 16 tiles side by side: Punjab (Sahiwal), France (Beauce) and Austria (Marchfeld)." Three buttons: **Open Punjab (Sahiwal)**, **Open France (Beauce)**, **Open Austria (Marchfeld)**.
- Thumbnail captions read "Tile FR_14174, the first tile with map layers, by id (not chosen by score)" (AT_1505, PK_11, PKM_00 for the others).
- The start sheet only auto-opens on the first visit; later it opens via **Change region**.

### 02 France overview (02-france-overview.png)
- Click **Open validation tiles ...**. URL `/?run=val-5582f6e8ad5e`. Whole of France with 281 dots: big yellow dots (37) = tiles with map layers, small grey dots = no layers (not clickable). Map key: "Image tile with map layers (click to open)" / "Image tile without map layers".
- Panel "Tile" section: "Click a yellow dot on the map, or open an example:" and three buttons **Lower-scoring tile (25th percentile)**, **Typical tile (median)**, **Higher-scoring tile (75th percentile)**, then "Picked by Six months (A6, our method) field F1 among the 22 tiles that have map layers and a score. These are selection numbers, not results."
- The guide card (03) is also shown on first visit.

### 03 how-to-read guide (03-how-to-read-guide.png)
- Card top-left of the map titled **How to read this map**, three numbered steps: "1. Pick a tile. Each yellow dot is one satellite image, 2.56 km across. Click one, or use an example button on the right." "2. Drag the white line. Left of it: the fields farmers declared. Right of it: the fields our method found from six months of images." "3. Click any field. A box shows its size, which method drew it and, where declared fields exist, whether it matches one."
- Buttons **Got it** (never shows again, remembered in the browser) and **Show again later** (hides it for now). Esc hides it. Reopen any time with the nav button **How to read this map**. Opening a tile hides it.
- Wording differs per region: Punjab: "Click one, or a tile button on the right." and step 2 "Left of it: the satellite image alone ... No declared fields exist here."; Large areas: "Look at the whole area. All 16 tiles are already open."

### 04 France typical tile, swipe (04-france-typical-swipe.png)
- Click **Typical tile (median)**. Map zooms to tile **FR_42736**. A yellow frame outlines the tile. Panel Tile section: "Image tile, 2.56 km", big id **FR_42736**, "Declared fields: yes", "Typical tile: picked by Six months (A6, our method) field F1 (selection number).", button **Back to all tiles**.
- Compare section now shows **Swipe** (selected) / **One layer**, three preset buttons (appear only once a tile is open): **Real fields vs six months**, **One month vs six months**, **Edge baseline vs six months**. Dropdowns **Left of the line** = "Real fields (farmer declarations)", **Right of the line** = "Six months (A6, our method)". Dark labels on the map top (above the line) name the two sides.
- White vertical line with a round handle in the middle. Left of it: farmer-declared fields; right of it: our fields, each field its own colour. Under the fields the satellite photo (July 2019) is shown automatically. Hint text: "Colours only tell neighbouring fields apart. The same colour on both sides of the line does not mean a match."
- Map key now lists "L Left of the line: ...", "R Right of the line: ...", "White line: field border", "Image: Sentinel-2, July 2019".

### 05 swipe dragged (05-swipe-dragged.png)
- Press on the round handle and drag left or right; the line follows (tested: dragged from x=610 to x=420, line ended at 34% of the map width). The left layer is revealed on the left of the line, the right layer on the right.
- Keyboard: the handle is a focusable slider (Tab to it; accessible name "Compare position: left layer versus right layer"). Verified: **Right arrow** +1% of width (left arrow -1%), **Page Up** +10% (Page Down -10%), **Home** = far left, **End** = far right.

### 06 field popups (06a-popup-real-field.png, 06b-popup-our-field.png)
- Click any field. A white popup with a small x.
- Left side (declared field) e.g.: title "Declared field (farmer declaration)"; rows "Size 12.73 ha (L, 10 ha or more)", "Found by Six months (A6)? Yes: best overlap 0.629"; small grey "Technical: field 3, os_r 0.0526, us_r 0.3481"; "Greenness through the season" with a tiny line chart (axis letters M A M J J A = March to August, y from 0 to 1).
- Right side (our field) e.g.: title "Field found by Six months (A6)"; "Size 96.73 ha"; "Checked against declared fields: Touches the tile edge; not scored"; "Technical: segment 78, method A6, status frame"; same greenness chart.
- Popup stays open when you press presets or change layers (close it with its x). The swipe line does not stop clicks on either side.

### 07 One month vs six months (07-one-month-vs-six.png)
- Click preset **One month vs six months**. Left dropdown becomes "One month (A1, the single month selected on validation (July))", right stays "Six months (A6, our method)". Left shows many small fragments, right fewer larger ones.

### 08 Edge baseline vs six months (08-edge-baseline-vs-six.png)
- Preset **Edge baseline vs six months**. Left = "Edge baseline (C6, CEWS-inspired re-implementation)", right = "Six months (A6, our method)".

### 09 Matched or missed (09-matched-or-missed.png)
- Preset **Real fields vs six months**, then under "Colour fields by" choose **Matched or missed** (other option **Each field its own colour**; the slider **Field colour strength** sets fill transparency).
- Map key then reads: blue "Matched: overlaps a declared field by more than half"; orange "Not matched"; white-outline box "Not scored: touches the tile edge, or lies mostly outside declared farmland"; dashed black box "One predicted field covering 2 or more declared fields"; "White line: field border".
- Visible effect on the screenshot: declared fields (left) blue or orange; our fields (right) mostly drawn as outlines with a few orange fills (not-matched), because their colour tells match status. The option is not offered in Punjab or Large areas (no declared fields).

### 10 greenness controls (10-greenness-controls.png)
- Section **Image under the fields**: three radio buttons **Satellite photo, July 2019**, **Greenness (NDVI)**, **None: basemap only** (on opening a tile the satellite photo is selected automatically). Under them a month slider (label "Greenness month: March" while disabled, then e.g. "June 2019"); a strip of six thumbnails **Mar Apr May Jun Jul Aug** (click one to show that month; the slider follows); slider **Image strength**.
- Choosing Greenness (NDVI): image turns into a yellow-green-blue-purple scale; the Map key adds "Greenness (NDVI), June 2019" with a colour bar "bare or low (-0.2)" to "dense green (1.0)". Drag the month slider or click a month thumbnail to step through March to August 2019.
- Observed oddity: **Image strength** moved from 1 to 0.85 by itself when switching to Greenness (probably a per-layer default).

### 11 One layer (11-one-layer.png)
- Compare mode **One layer**: the white line disappears; the left dropdown is hidden; the remaining dropdown is renamed **Layer shown** (same options as before: Real fields, Six months, One month, Edge baseline, Six-month average, Image only). Only one tag top-left (e.g. "Six months (A6, our method)"). Presets still shown. Switch back with **Swipe**.

### 12 score panel (12-austria-score-panel.png; also 12a-france-score-panel.png)
- Section **How this tile scored** (scored regions only; below Image under the fields): headline, then a small table "Method / F1 / Found", then the F1 explanation, then the caption.
- Austria typical tile AT_6603 (French settings): "Test result, scored once." / "Six months (A6, French settings)  0.069 (unmasked 0.022)  1 of 11 declared fields".
- France typical tile FR_42736: "Selection number, not a result: settings were chosen on these tiles." / "Six months (A6)  0.308 (unmasked 0.183)  10 of 27 declared fields". France 75th-percentile tile FR_30284: 0.362 (unmasked 0.267), 23 of 73.
- Fixed explanation under the table (both regions): "F1 runs from 0 to 1 (1 = every declared field found, nothing extra). A predicted field counts as found when it overlaps a declared field by more than half. Unmasked also counts predicted fields outside declared farmland as errors."
- Before a tile is opened the panel says "Open a tile to see its score."

### 13 Austria settings toggle (13a-austria-settings-french.png, 13-austria-settings-local.png)
- Austria only (`?run=at-test-5582f6e8ad5e-8f8935e1746d`), in the Compare section, under the dropdowns: label **Settings** with two radio buttons **Chosen in France (transfer)** (default) and **Re-chosen in Austria (local)**.
- Switching changes the right side's name from "Six months (A6, our method, French settings)" to "... Austrian settings", redraws our fields, and the score row from "Six months (A6, French settings) 0.069 (unmasked 0.022)" to "Six months (A6, Austrian settings) 0.063 (unmasked 0.018)" on AT_6603.
- Austria example tiles: Lower AT_6624, Typical AT_6603, Higher AT_4632. Note: AT_6603 is mostly forest/pasture so the declared side shows few fields; that is expected.

### 14 Punjab (14a-punjab-overview.png, 14-punjab-tile.png)
- URL `/unlabelled/?run=pk-unscored-5582f6e8ad5e`. Banner: "No reference data for these chips: predictions only; no score exists." Six yellow dots; Tile section has six buttons **PK_11, PK_12, PK_21, PK_22, PK_31, PK_32** (no examples/percentiles). Open one (screenshot uses PK_21).
- Compare presets: **Image vs six months**, **Edge baseline vs six months**. Left dropdown defaults to "Image only", right "Six months (A6, our method)". There is no "Matched or missed" option, no score panel.
- "About this region" shows the fixed Punjab caption (verbatim in section 3).

### 15 Large areas (15-block-france-beauce.png, 15-block-pk.png, 15-block-at.png; 15a = same with guide card showing)
- Reached from the nav link **Large areas** (goes to the Punjab block) or the three buttons in the start sheet (**Change region**). URLs `/unlabelled/?run=block-fr-5582f6e8ad5e` (France, Beauce), `block-pk-...` (Punjab, Sahiwal), `block-at-...` (Austria, Marchfeld).
- All 16 tiles open at once (4 x 4); Tile section says "16 tiles open"; no tile buttons. Dashed lines are the 2.56 km tile edges; the Map key adds "Dashed lines: edges of the 2.56 km tiles the method ran on". The white line starts near the block centre: drag it left/right across the block (left: "Image only", right: "Six months (A6, our method)"). Click any field for the popup.
- Title in panel "Large area", subtitle "Large area: France (Beauce)" etc.

### 16 basemap switcher (16-basemap-switcher-open.png, 16b-basemap-osm.png, 16c-basemap-none.png)
- Layers icon top right of the map: hover (or click) opens a small list of three radio buttons: **Satellite (Esri, present-day)** (default), **Street map (OpenStreetMap)**, **No basemap**. The list closes when the pointer leaves. Bottom-right caption and attribution change with the choice (the "Satellite basemap: present-day imagery, not 2019" caption is for Esri). OSM needs internet and loads tiles slowly; "No basemap" leaves the grey background.
- Observation: 16a-basemap-switcher-open.png is an earlier duplicate; use 16-basemap-switcher-open.png.

### 17 About page (17-about-page.png)
- Nav **About**, URL `/about/?run=val-5582f6e8ad5e`. A long page (about 9,400 px tall at 1600 wide). Sections: **About this demo**; **The method in five lines**; **What each region shows** (France / Austria (transfer and local) / Punjab (unscored illustration)); **T6: how parameters were set** (a JSON dump of the frozen settings file); **T7: label-touch log** (table of R-numbered label reads); **Attribution and licences**.
- The About page uses the currently selected run, so open it from the region you want.

### 18 technical details (18-technical-details.png)
- Bottom of the side panel: collapsed **Technical details** (click the triangle). Inside: dropdown **Method (technical name)** with 20 methods (e.g. "Six months (A6, our method)", "Edge baseline (C6, CEWS-inspired re-implementation)", "Per-pixel k-means (KM)", "scikit-learn Ward (SKW)"; some marked "(no map layer)"); choosing one puts it on the right side of the swipe. A wide table (columns method, F1 m., F1 u., P, R, OS, US, BF2; the last column is cut off and needs sideways scrolling) with one row per method for the open tile, plus a line like "A6: TP 23, FP 31 masked / 76 unmasked, FN 50, 147 segments, 73 scored fields." (France 75th-percentile tile FR_30284). Nested **Gate caveat C1** (collapsed; a paragraph: 59.7% of adjacent parcel pairs separable with six dates vs 41.1% with the best single date; "Heavy under-segmentation is expected."). Then a **Run** dropdown (switches to another loaded run) and "Run: val-5582f6e8ad5e".
- Unscored regions show only the method dropdown and the region caption here.

## 2. Regions, URLs, run ids

| Region (nav) | URL | run id | Real fields | Scores | Tiles |
|---|---|---|---|---|---|
| France | `/?run=val-5582f6e8ad5e` | val-5582f6e8ad5e (split val, 281 tiles; 37 with layers, 22 with layers and a score) | yes | yes, selection numbers | yellow dots + 3 examples |
| Austria | `/?run=at-test-5582f6e8ad5e-8f8935e1746d` | same (split at-test, 287 tiles; 42 with layers) | yes | yes, test results read once | yellow dots + 3 examples |
| Punjab | `/unlabelled/?run=pk-unscored-5582f6e8ad5e` | same (6 tiles) | no | none | buttons PK_11 ... PK_32 |
| Large areas | `/unlabelled/?run=block-pk-5582f6e8ad5e` (Sahiwal), `block-fr-5582f6e8ad5e` (Beauce), `block-at-5582f6e8ad5e` (Marchfeld) | same (16 tiles each) | no | none | all open |
| Extra runs in the dev DB only | `val-db33b62a143b` (older validation export, data folder val-frozen-v2), `synthetic-0001` (2 synthetic tiles) | | | | reachable only through Technical details > Run |
| About | `/about/?run=<run id>` | | | | |

Default page `/` opens `val-5582f6e8ad5e` (the validation run). Region links in the nav appear only for regions that are loaded.

## 3. Banners and captions, verbatim

- France banner (peach): "France validation split. These are selection numbers, not results: parameters were chosen on these same chips."
- France About-region text: "These tiles were used to choose the method's settings, so any score shown here is a selection number, not a result."
- France score caption: "chip-level, selection number; F1 1 = perfect, OS and US 0 = perfect". Score headline: "Selection number, not a result: settings were chosen on these tiles."
- Austria banner (blue): "Austria test split: results, read once; transfer and local parameters". About-region text: "These tiles were scored once, after the settings were frozen. Scores shown here are test results." Score caption: "chip-level, test split, read once; F1 1 = perfect, OS and US 0 = perfect". Score headline: "Test result, scored once." Example note: "Picked by Six months (A6, our method, French settings) field F1 among the 42 tiles that have map layers and a score. These are test numbers, scored once."
- Punjab and Large-area banner: "No reference data for these chips: predictions only; no score exists." (Runs' own banner in the API: "Unscored illustration: no ground truth exists for these tiles. Parameters frozen on France; not a result.")
- Punjab About text: "Unscored illustration, no ground truth. Punjab, Pakistan, 2019: six monthly Sentinel-2 composites built for this demo by an approximation of the AI4Boundaries recipe. Segments from A6 (and the baseline C6) with parameters frozen on French validation; nothing was tuned here and no score exists. The local survey unit, the killa (0.405 ha, about 40 pixels), is below the parcel size the method resolved in France (2% of parcels under 0.5 ha recalled, France test) and in the Slovenian stress chips (1%). The merge threshold's scale on these composites is not validated. Segments may group several fields or split one; nothing here measures which." Followed by "No farmer declarations exist for these tiles, so nothing can be checked or scored."
- Large-area About text (Beauce): "Large area, demo only: 16 adjacent 2.56 km tiles in France (Beauce), each predicted on its own with the settings frozen on French validation. No reference fields and no score. Straight seams every 2.56 km are tile edges. Imagery: our own six-month NDVI composite of 2019 Sentinel-2 (same recipe as the Punjab tiles), not the AI4Boundaries composite." plus "Each area is 4 x 4 tiles of 2.56 km. The method ran on each tile separately, so fields are cut where tiles meet (the dashed lines). Nothing is scored." (Sahiwal and Marchfeld: same wording with the place name; France and Austria blocks add "The images under these fields are our own 2019 Sentinel-2 composite, built the same way as the Punjab tiles, not the AI4Boundaries composite.").

## 4. How example tiles are picked (exact wording)

- Buttons: "Lower-scoring tile (25th percentile)", "Typical tile (median)", "Higher-scoring tile (75th percentile)".
- Note under them: "Picked by Six months (A6, our method) field F1 among the 22 tiles that have map layers and a score. These are selection numbers, not results." (Austria: "... Six months (A6, our method, French settings) field F1 among the 42 tiles ... These are test numbers, scored once.")
- After opening: "Typical tile: picked by Six months (A6, our method) field F1 (selection number)."
- Rule (from `map.js`): sort the tiles that have layers, a reference and an A6 score by A6 masked F1 (ties by id), take the entries at 25%, 50%, 75% of the list. France: FR_62588 / FR_42736 / FR_30284. Austria: AT_6624 / AT_6603 / AT_4632. Thumbnails on the start sheet are the first tile with layers by id, not by score.
- Hovering an example button shows its tile id as a tooltip.

## 5. Things that are confusing or broken (reported, not fixed)

1. **Austria is not in the submission ZIP.** `scripts_zip/build_submission_zip.py` denies `data/processed/demo/at-test/`. A ZIP-built demo therefore has no Austria run: the nav link and start card are hidden (code lists only loaded regions). Screenshots 12 and 13 cannot be reproduced from the ZIP; the score panel can be shown on France (12a).
2. The France validation scores are selection numbers; the start sheet's "What the scores say" quotes test numbers (France 269 tiles, Austria 280 tiles). Presenter should not mix the two.
3. A popup stays open when presets or layers change, so it may obscure screenshots; close it with its x.
4. Technical details table is wider than the panel; the BF2 column needs horizontal scroll.
5. Image strength slider silently changes (1.0 to 0.85) when Greenness is chosen.
6. With "Matched or missed" our side is mostly outlines with few fills; the meaning (colour tells match status) is only in the Map key.
7. The basemap switcher expands on hover; a click on the icon can fail in automated tests because the list opens under the pointer.
8. Dev DB holds two validation runs (`val-5582f6e8ad5e`, `val-db33b62a143b`) and a synthetic run; a ZIP-built DB following the instructions below holds only `val-5582f6e8ad5e`, `synthetic-0001`, `pk-unscored-5582f6e8ad5e` and the three blocks.
9. Console on first load showed 4 errors (logged in the browser test logs, from an earlier page load; not investigated; the README mentions a favicon 404).
10. OpenStreetMap and Esri basemaps need internet; offline, the map is grey but the fields and images still show.

## 6. Operator commands (verified to exist)

Paths: ZIP extracted to a folder `<root>` (the path may contain spaces: quote it). Do all in `<root>`.

```
cd "<root>"
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt            # requirements.txt exists at the root
.venv/bin/python -I -B webapp/manage.py migrate                  # creates webapp/db.sqlite3 (not in the ZIP)
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/val/demo_manifest.json            # run val-5582f6e8ad5e
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/pk/demo_manifest.json             # pk-unscored-5582f6e8ad5e
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-pk/demo_manifest.json      # block-pk-5582f6e8ad5e
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-fr/demo_manifest.json      # block-fr-5582f6e8ad5e
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-at/demo_manifest.json      # block-at-5582f6e8ad5e
.venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/synthetic/demo_manifest.json      # optional: 2 synthetic tiles
.venv/bin/python -I -B webapp/manage.py runserver 127.0.0.1:8000
```
Then open http://127.0.0.1:8000/.

- Confirmed present: `webapp/manage.py` (adds its own folder to sys.path because `-I` removes it), `webapp/fieldmap/management/commands/load_demo.py` (one argument: the manifest path; prints help OK), all of `data/processed/demo/{val,pk,synthetic,mosaic-pk,mosaic-fr,mosaic-at}/demo_manifest.json` (the first five are in the ZIP allow-list in `build_submission_zip.py`; `at-test`, `test` are denied), `requirements.txt`. Migrations fieldmap 0001 and 0002 exist.
- `load_demo` checks the sha256 of every file in the manifest and refuses the whole run on a mismatch; it replaces a run with the same run id, so re-running is safe. It refuses a manifest outside `data/processed/demo` (override: env var `FIELDMAP_DATA_DIR`). Load order does not matter.
- The README_SUBMISSION text in the ZIP lists only the `mosaic-*` loads; `webapp/README.md` adds `migrate`, the synthetic sample and `runserver`. `webapp/README.md` shows the synthetic rebuild step (`webapp/fieldexport/synthetic.py`) which is not needed (synthetic export is in the ZIP).
- Python 3 with a working `venv`; no GPU or torch needed. `ALLOWED_HOSTS` is only `127.0.0.1`, `localhost`: open the demo by those names, not by the machine's LAN IP.
- **Restart when already running:** find the server's process id, stop it by id (do not use pkill), start again:
  ```
  ss -ltnp | grep 8000            # shows pid=NNNN (the python process)
  kill NNNN                       # the server started with --noreload has a parent shell and one python child; kill the python pid
  cd "<root>" && nohup .venv/bin/python -I -B webapp/manage.py runserver 127.0.0.1:8000 > /tmp/demo_runserver.log 2>&1 &
  ```
  Or in the foreground terminal press Ctrl+C and run the same `runserver` line. The data is in `webapp/db.sqlite3`; no reload or re-load is needed after a restart. Run `load_demo` again only if a run is missing.
- Not run by me: `migrate` and `load_demo` against `webapp/db.sqlite3` (only `showmigrations --plan`, read-only, was run and shows `fieldmap.0001_initial` and `0002_runcaption` applied).
- The development demo on this laptop runs on 127.0.0.1:8765 (PID 810090 shell / 810092 python); the author's own demo server was not touched.
