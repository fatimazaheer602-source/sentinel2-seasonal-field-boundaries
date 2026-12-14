# Demo tutorial: field boundaries from six months of satellite greenness

This tutorial is for whoever presents the demo at the poster session, and for anyone who runs it from the submission ZIP.

---

## 1. What this demo shows

The demo draws field boundaries from six monthly Sentinel-2 greenness (NDVI) images. It uses no labelled training data and no trained model.

- **France (validation tiles):** real, farmer-declared fields. The scores here are selection numbers. These tiles were used to choose the settings, so they are not results.
- **Austria (test tiles):** real, farmer-declared fields. These are test results, scored once after the settings were frozen. This run is not in the submission ZIP.
- **Punjab (6 tiles):** no real fields and no scores. It shows the method on tiles where no reference exists.
- **Large areas:** three 10 km blocks (Punjab Sahiwal, France Beauce, Austria Marchfeld). No real fields and no scores. The straight seams every 2.56 km are tile edges.

---

## 2. Starting the demo

### 2a. On this laptop

The demo is already running at http://127.0.0.1:8765.

1. Open http://127.0.0.1:8765/ in the browser.
2. If the page looks old, press **Ctrl+Shift+R** to hard refresh.
3. To restart the server, find its process id, stop that id, and start it again. Use the port from the address bar (8765 here):

   ```
   ss -ltnp | grep 8765        # shows pid=NNNN for the python process
   kill NNNN                   # stop the python pid by number; do not use pkill
   cd "<root>" && nohup .venv/bin/python -I -B webapp/manage.py runserver 127.0.0.1:8765 > /tmp/demo_runserver.log 2>&1 &
   ```

   Replace `<root>` with the project folder. Quote the path, because it contains a space.

The data is stored in `webapp/db.sqlite3`. You do not need to load it again after a restart.

Open the demo with `127.0.0.1` or `localhost`. The server does not accept the machine's LAN address.

### 2b. On a fresh machine, from the submission ZIP

Do these steps in the folder where you extracted the ZIP. Call that folder `<root>`. Quote the path in every command.

1. Set up the environment:

   ```
   cd "<root>"
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

2. Create the database. This creates `webapp/db.sqlite3`, which is not in the ZIP:

   ```
   .venv/bin/python -I -B webapp/manage.py migrate
   ```

3. Load each run. Run ids are shown in brackets:

   ```
   .venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/val/demo_manifest.json          # France validation [val-5582f6e8ad5e]
   .venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/pk/demo_manifest.json           # Punjab tiles [pk-unscored-5582f6e8ad5e]
   .venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-pk/demo_manifest.json    # Large area, Sahiwal [block-pk-5582f6e8ad5e]
   .venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-fr/demo_manifest.json    # Large area, Beauce [block-fr-5582f6e8ad5e]
   .venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/mosaic-at/demo_manifest.json    # Large area, Marchfeld [block-at-5582f6e8ad5e]
   .venv/bin/python -I -B webapp/manage.py load_demo data/processed/demo/synthetic/demo_manifest.json    # optional: 2 synthetic tiles
   ```

   The load order does not matter. Each command checks the checksum of every file in its manifest. If a checksum does not match, the command refuses the whole run. If you see that error, extract the ZIP again. Do not edit the files. Loading a run again replaces it, so repeating a load is safe.

4. Start the server:

   ```
   .venv/bin/python -I -B webapp/manage.py runserver 127.0.0.1:8000
   ```

5. Open http://127.0.0.1:8000/.

**Austria is not in the ZIP.** The Austria test run is left out on purpose, because its reference outlines come from the test split. On a ZIP-built demo, the Austria card on the start screen and the **Austria** nav link are hidden. Everything else works. Score panels still appear on the France tiles.

---

## 3. Tour, step by step

Each step below uses a screenshot from the `img/` folder, in the order shown.

The top bar shows the region name, **Change region**, and the nav links: **Overview**, **How to read this map** (on map pages only), **France**, **Austria**, **Punjab**, **Large areas**, **Dashboard**, **Full details**, and **About**. On the map pages the right-hand panel is called "Controls and numbers". The map is on the left.

By default the map shows yellow outlines on a recent, sharp aerial photo. The photo is not from 2019. The method only saw 10 m Sentinel-2 images from 2019; step 11 shows how to see those.

### Step 0a. Overview page

![Overview page](img/00a-overview.png)

Click **Overview** in the nav (first link, address `/overview/`). It is the page to read first, with a short menu under the top bar: **The problem**, **What we did**, **No training**, **Results**, and **Where it struggles**. It shows, in plain words, why one photo is not enough (two pictures of the same 1.28 km square: "July alone: neighbours blur together" and "Six months: the border appears"), the three steps of the method, and why nothing is trained. The **Results** section repeats the test numbers (read once). The link **See every number → Full details** goes to the full page.

### Step 0b. Dashboard

![Dashboard](img/00b-dashboard.png)

Click **Dashboard** in the nav. It collects the numbers behind the maps: four tiles (test tiles scored, declared fields checked, fields found in the large areas, regions), a bar chart of F1 for each method on the France test split, the gain of six months over one month for France and Austria, and the size of the fields the method found in each large area. Hover over a bar to see its value. Punjab and the large areas are marked "unscored". Under **Open on the map**, each card has an **Open map** link, and on France and Austria a **Compare one vs six months** link that opens the map already in side-by-side mode.

### Step 1. Start screen

![Start screen](img/01-start-screen.png)

The start screen opens on your first visit to `/`; behind it the map already shows the Austria (Marchfeld) large area, which is what you see when you close it. It also opens when you click **Change region**. Close it with the x in the top right corner, or with Esc.

- The left column has the title, a short introduction, and the box **What the scores say**. That box shows test numbers. The **How to use it** list has three steps: choose a region, click a yellow dot to open one satellite tile, and choose "Side by side" to compare two layers on linked maps.
- The right column has four cards: France, Austria, Punjab, and Large areas.
- The buttons are **Open validation tiles (selection numbers, not results)**, **Open Austria test tiles (results, read once)**, **Open Punjab tiles (unscored)**, and the three large-area buttons: **Open Punjab (Sahiwal)**, **Open France (Beauce)**, and **Open Austria (Marchfeld)**.
- The thumbnail on each card shows the first tile with layers, sorted by id. It was not picked by score.

The run list in the right-hand panel leaves out the synthetic sample and superseded validation runs; they stay in the database and open with an explicit `?run=<id>` address.

### Step 2. France overview

![France overview](img/02-france-overview.png)

Click **Open validation tiles (selection numbers, not results)**. The map shows all of France. Each yellow dot is one 2.56 km image tile that has map layers. Click a yellow dot to open it. Grey dots have no layers and cannot be opened.

The banner under the top bar says: "France validation split. These are selection numbers, not results: parameters were chosen on these same chips."

### Step 3. How-to-read guide

![How to read guide](img/03-how-to-read-guide.png)

This card explains the map in three steps:

1. **Pick a tile.** Click a yellow dot, or use an example button on the right.
2. **Read the outlines.** Yellow outlines are the fields our method found. The background is a recent aerial photo; the method used 2019 satellite images at 10 m. Turn on "Show what the satellite saw" to see them.
3. **Compare.** Use "Side by side" to compare two methods on linked maps, then click any field for its size and details.

Click **Got it** to hide the card for good. The browser remembers this choice. Click **Show again later** to hide it for now. Press Esc to hide it. To open it again, click **How to read this map** in the top nav. The card also links to **Full details**.

### Step 4. Opening a tile, one map and side by side

![Typical tile, one map](img/04a-france-one-map.png)

In the **Tile** section, click **Typical tile (median)**. The map zooms to tile FR_42736. The **Compare** section starts on **One map**: yellow outlines on the recent photo, with the legend "Each outlined shape = one area this method grouped (a field, forest or town)". The other examples are **Lower-scoring tile (25th percentile)** and **Higher-scoring tile (75th percentile)**.

These examples are chosen by score: the tiles are sorted by the method's field F1 score and the entries at 25%, 50%, and 75% of the list are taken. The note under the buttons says these are selection numbers, not results. Click **Back to all tiles** to return to the overview.

![Typical tile, side by side](img/04-france-side-by-side.png)

Click **Side by side** in the **Compare** section. The map splits into two linked maps. Zoom or drag one and the other follows. The left map is titled "Photo only" and the right map "Our method (six months)". Below the toggle are three presets: **Photo vs our fields**, **Our method vs edge baseline (CEWS-inspired)**, and **One month vs six months**. Two dropdowns, **Left map** and **Right map**, choose what each side shows. The page address records the choice (for example `#mode=side&l=A1&r=A6`), so you can copy it to share the same view.

### Step 5. The shared cursor

![Side by side, hover](img/05-side-by-side-hover.png)

Move the pointer over one map. A pink dot marks the same place on the other map, so you can check the same spot on both sides. Zoom and drag stay in step.

### Step 6. Preset: Photo vs our fields

This is the default pair, so the picture is the same as in step 4. Click **Photo vs our fields** to return to it at any time. The left map shows the photo alone ("Recent aerial photo, no fields drawn"); the right map shows our yellow outlines on the same photo. Use it to judge by eye whether an outline follows a real edge.

### Step 7. Preset: One month vs six months

![One month vs six months](img/07-one-month-vs-six.png)

Click **One month vs six months**. The left map is titled "One month only (July)" and the dropdown reads "One month (A1, the single month selected on validation (July))". The right side stays on "Our method (six months)". Compare where the borders fall on each side. One tile shows the idea, not the result: the measured difference over all test tiles is on the poster.

This preset is the core comparison. Only the input changes: one month on the left, six months on the right.

### Step 8. Preset: Our method vs edge baseline (CEWS-inspired)

![Edge baseline vs six months](img/08-edge-baseline-vs-six.png)

Click **Our method vs edge baseline (CEWS-inspired)**. The left map becomes "Edge baseline (CEWS-inspired)", with the dropdown "Edge baseline (C6, CEWS-inspired re-implementation)". The right side is still "Our method (six months)".

The baseline is our CEWS-inspired re-implementation. It is not the original CEWS method.

### Step 9. Clicking a field

![Popup on a declared field](img/06a-popup-real-field.png)

To see declared fields, set the **Left map** dropdown to "Real fields (farmer declarations)". Click any field to open its popup. A declared field shows:

- Its title: "Declared field (farmer declaration)".
- Its size, and whether our method found it: "Found by Six months (A6)?" with "Yes: best overlap" or "No: best overlap" and a number.
- A small grey "Technical" line with the field id and two overlap values.
- "Greenness through the season": a small line chart from March (M) to August (A), with the greenness scale from 0 to 1.

Close the popup with its x.

![Popup on a field found by the method](img/06b-popup-our-field.png)

A field found by the method shows its title "Field found by Six months (A6)", its size, and a check against declared fields ("Checked against declared fields"). A field that touches the tile edge is marked "not scored". The popup also has a "Technical" line and the same greenness chart: the segment as a line over March to August, and a shaded band for the middle half of all segments the same method drew on this tile. A segment whose line leaves the band behaves differently from most of the tile.

### Step 10. Matched or missed, and the map key

![Matched or missed](img/09-matched-or-missed.png)

With the left map on "Real fields (farmer declarations)", tick **Fill each field with a colour**. Then, under **Colour fields by**, choose **Matched or missed**. The other choice is **Each field its own colour**. The slider **Colour strength** sets how solid the fill is. Colours alone only tell neighbouring fields apart.

On a single map, read the **Map key** box in the bottom left corner (step 4). Click its triangle to fold it. In the matched-or-missed view:

- Blue: matched, the field overlaps a declared field by more than half.
- Orange: not matched.
- White outline: not scored, because it touches the tile edge or lies mostly outside declared farmland.
- Dashed black box: one predicted field covering 2 or more declared fields. This is where the method merges neighbouring fields.

Declared fields on the left are blue or orange. Our fields on the right are coloured the same way; dashed black boxes mark merges. This option is not offered in Punjab or the large areas, because they have no declared fields.

### Step 11. "Show what the satellite saw (10 m, 2019)"

![Satellite toggle](img/10-satellite-toggle.png)

The section **What the method looked at** has one checkbox, **Show what the satellite saw (10 m, 2019)**. It is off by default, so the background is the recent aerial photo. Tick it and the Sentinel-2 image of July 2019 is laid under the outlines (the map key says "Image: Sentinel-2, July 2019 (10 m pixels)"). Zoom in far enough and each square is one 10 m pixel. This is all the method saw.

![Greenness controls](img/10-greenness-controls.png)

Once the box is ticked, two radio buttons appear: **Colour photo, July 2019** and **Greenness (NDVI), by month**. Choose **Greenness (NDVI), by month** to show the greenness image. The map key then shows "Greenness (NDVI), June 2019" with a colour bar from "bare or low (-0.2)" to "dense green (1.0)". Step through the months from March to August 2019 in either of two ways:

- Drag the month slider. Its label reads "Greenness month: March" while it is disabled, and then shows the chosen month.
- Click one of the six thumbnails: **Mar**, **Apr**, **May**, **Jun**, **Jul**, **Aug**. The slider follows the thumbnail.

The **Image strength** slider sets how opaque the image is. In side-by-side mode the image appears on both maps.

### Step 12. One map: choosing the layer

![One map, layer shown](img/11-one-layer.png)

Click **One map** in the **Compare** section. A single map fills the area and the **Left map** dropdown is hidden. The remaining dropdown is named **Layer shown**. You can choose Real fields, Six months, One month, Edge baseline, Six-month average, or Image only. The legend in the bottom left names the layer. The presets stay visible; clicking one switches to **Side by side**.

### Step 13. The score panel

![Score panel on France](img/12a-france-score-panel.png)

The section **How this tile scored** appears only in France and Austria. It shows a small table with the method, the F1 score, and how many declared fields were found. Further down the panel is the same explanation for both regions:

"F1 runs from 0 to 1 (1 = every declared field found, nothing extra). A predicted field counts as found when it overlaps a declared field by more than half. Unmasked also counts predicted fields outside declared farmland as errors."

The headline says the kind of number you are looking at. On France, it reads "Selection number, not a result: settings were chosen on these tiles." On Austria, it reads "Test result, scored once."

Before you open a tile, the panel says "Open a tile to see its score."

### Step 13b. Charts in the panel

With a tile open, scroll the right-hand panel. Chart sections update with the tile and the methods being compared:

- **What the methods drew on this tile**: one bar per method (six months, one month, edge baseline). Each bar splits the tile's area by segment size: XS under 0.5 ha, S 0.5 to 2 ha, M 2 to 10 ha, L 10 ha or more; hatched means cut by the tile edge. The sentence under it says how many segments each method drew. These are sizes of what the method drew, not declared fields. In Austria, each label says whether French or Austrian settings were used.
- **This tile among all scored tiles** (France and Austria only): every tile's stored F1 as a grey dot, masked and unmasked, with the open tile marked. Click a grey dot to open that tile. On France the line says "Selection numbers, not results"; on Austria "Test results, scored once". Nothing is shown for Punjab or the large areas, because they have no ground truth.

![This tile among all scored tiles](img/12b-france-tile-among-all.png)

On the large areas, the panel shows a grid of the 16 tiles with the typical segment size of each, and a click on a cell zooms to that tile. The **Compare with other regions** link under **About this region** opens the shared-recipe comparison of the three large areas (segment size shares and typical greenness curves). Sahiwal has far more area in small segments, which is the small-field problem the project is about.

![Austria score panel](img/12-austria-score-panel.png)

The Austria panel above shows a test result. It is not in the ZIP build.

### Step 14. Austria settings switch

![Austria with local settings](img/13-austria-settings-local.png)

This switch appears only in the Austria run. Under the **Layer shown** dropdown in the **Compare** section, the **Settings** label has two choices:

- **Chosen in France (transfer)**. This is the default.
- **Re-chosen in Austria (local)**.

Switching changes the name of the layer, from "Six months (A6, our method, French settings)" to "Six months (A6, our method, Austrian settings)". The fields and the score row change too. The Austria example tiles are AT_6624 (lower), AT_6603 (typical), and AT_4632 (higher). AT_6603 is mostly forest and pasture, so few declared fields appear on that tile. That is expected.

### Step 15. Punjab

![Punjab overview](img/14a-punjab-overview.png)

Click **Punjab** in the nav. The Punjab run has six yellow dots. The **Tile** section has six buttons: **PK_11**, **PK_12**, **PK_21**, **PK_22**, **PK_31**, and **PK_32**. There are no example buttons and no percentiles.

The banner says: "No reference data for these chips: predictions only; no score exists."

The compare presets are **Photo vs our fields** and **Our method vs edge baseline (CEWS-inspired)**. There is no **One month vs six months** preset, no **Matched or missed** option and no score panel.

![Punjab tile](img/14-punjab-tile.png)

The screenshot above opens tile PK_21. The About text in the panel says the Punjab composites were built for this demo by an approximation of the AI4Boundaries recipe. The Punjab tiles have no farmer declarations, so nothing can be checked or scored.

### Step 16. Large areas

![Large area, France Beauce](img/15a-block-france-beauce.png)

Open a large area from the nav link **Large areas**, which goes to the Punjab block, or from the three buttons on the start screen. The three blocks are:

- Punjab (Sahiwal)
- France (Beauce)
- Austria (Marchfeld)

Each block opens all 16 tiles at once, in a 4 by 4 grid. The Tile section says "16 tiles open". There are no tile buttons. Dashed lines mark the 2.56 km tile edges, and the map key says so. At low zoom the outlines thin out so the map stays readable; zoom in to see them all.

Click **Side by side** and then **Our method vs edge baseline (CEWS-inspired)** to compare the two methods across the whole block. Click any field for its popup.

![Large area, side by side](img/15b-block-side-by-side.png)

The Beauce block is the one to use as the visual finale.

![Large area, Punjab Sahiwal](img/15-block-pk.png)

![Large area, Austria Marchfeld](img/15-block-at.png)

The block About text says: "Large area, demo only: 16 adjacent 2.56 km tiles ... No reference fields and no score. Straight seams every 2.56 km are tile edges."

### Step 17. Basemap switcher and offline behaviour

![Basemap switcher](img/16-basemap-switcher-open.png)

The layers icon is in the top right corner of the map. Open it to see the background choices:

- **France aerial photo (IGN, recent)** on France runs, and **Austria aerial photo (basemap.at, recent)** on Austria runs. This is the default where it exists. These are real aerial photographs, much sharper than a satellite basemap, but they are recent surveys, not 2019, and the caption says so.
- **Satellite (Esri, present-day)**. This is the default on Punjab runs.
- **Street map (OpenStreetMap)**.
- **No basemap**.

The caption in the bottom right changes with the choice, for example "Background: IGN aerial photo, recent, not 2019" or "Background: Esri satellite photo, recent, not 2019". The Sentinel-2 images are drawn as sharp squares: each square is one 10 m pixel from 2019.

![Street map basemap](img/16b-basemap-osm.png)

![No basemap](img/16c-basemap-none.png)

The street map needs internet and loads slowly. **No basemap** shows a grey background and the caption "No background". The fields and the tile images still show with **No basemap**.

### Step 18. About page

![About page](img/17-about-page.png)

Click **About** in the nav. The About page uses the run that is currently selected, so open it from the region you want to explain. It has these sections:

- **About this demo**
- **The method in five lines**
- **What each region shows**
- **How the settings were chosen**: a table of the frozen settings for each method
- **Every label read is logged**: how many times reference labels were read, by split and by purpose
- **Attribution and licences**

### Step 18b. Full details page

![Full details page](img/19a-full-details.png)

Click **Full details** in the nav (or the link on the start screen). This page explains the whole project in one place, with a contents list on the left:

1. The problem and why it matters
2. Objectives and hypotheses
3. Data gathering (AI4Boundaries, and our own composites for Punjab and the large areas)
4. Preprocessing and cleaning
5. The clustering pipeline (SLIC superpixels, then Ward merging)
6. The mathematics with real values from one tile
7. Post-processing and what the web app serves
8. Data flow, end to end: a diagram of twelve boxes; click a box to jump to its section
9. "Training": nothing is trained; three settings are chosen on French validation and frozen
10. How quality is measured (field-level and pixel-level metrics)
11. Scores: the validation selection table (marked "not results"), France test, Austria test, and the unscored Punjab and large areas
12. What the numbers mean
13. Limitations and further improvements
14. References

When presenting, sections 8, 11 and 13 answer most questions: how the data moves, what the scores are, and what could be improved.

The page also has static figures: the whole pipeline on one real tile (Figure 1), two neighbouring segments whose greenness differs in March but not in July (Figure 2), the merge-cost curve with the stopping threshold (Figure 3), one month against six months side by side (Figure 4), and charts of the test scores with their confidence intervals. Hover over a chart point (or tab to it) to see its value. The example tile was picked by a fixed rule as the clearest case among 37 tiles; the captions say it is an illustration, not a typical tile.

Three interactive figures sit in Section 5 (all use the same French validation tile and 1.28 km square, image only; none shows a score):

![Figure 1b, month slider](img/19b-figure-1b-month-slider.png)

- **Figure 1b, month slider.** Drag the slider or press **Play** to step from March to August 2019; tick **Show A6 outlines** to lay the final borders over any month. Good for showing that a border faint in one month is clear in another.

![Figure 1c, boundary strength](img/19c-figure-1c-boundary-strength.png)

- **Figure 1c, boundary strength.** Left: how different each pixel is from its neighbours using all six months; right: the same for the month you pick on the slider (Mar to Aug), or **All six** (July is the starting position). The six-month picture can look fainter than one month because an edge present in only one month is diluted by about 2.4 (a root mean square over six months). Say aloud that this shows where edges come from, not what the merge decides.

![Figure 3c, merge threshold](img/19d-figure-3c-merge-threshold.png)

- **Figure 3c, merge threshold.** Slide τ from 0.02 to 16 and watch the segment count and mean field size change live; the tick marks the frozen value (88 segments), "chosen on validation". A small chart beside the picture tracks the position, and after you move the slider a purple marker appears on the merge curve of Figure 3. Use **Back to the frozen value** to return. All sliders work with the arrow keys.

### Step 19. Technical details

![Technical details](img/18-technical-details.png)

At the bottom of the side panel, click the triangle next to **Technical details** to open it. It has a **Method (technical name)** dropdown with 20 methods. Choosing one puts it on the right map.

The table below shows one row per method for the open tile. Under the table, the **Gate caveat C1** box is collapsed. Open it to read it. Its last sentence says: "Heavy under-segmentation is expected."

The **Run** dropdown switches to another loaded run.

Unscored regions show only the method dropdown and the region name here.

---

## 4. A 5-minute presentation route for examiners

Open the demo on the Overview page before the examiners arrive. Show the views in this order, and say one sentence at each stop.

0. **Overview page (step 0a).** Say: "One photo is not enough; a season of images is." Two minutes of reading is enough; the **Dashboard** (step 0b) holds the numbers if asked.

1. **Start screen (step 1), then France overview (step 2).** Say: "Six monthly satellite greenness images, no labels and no trained model; on 269 French test tiles, six months beat the single month selected on validation (July), ΔF1 = 0.1432 (unmasked 0.1030)."

2. **One month vs six months on the typical tile (steps 4 and 7).** Open **Typical tile (median)**, then click **Side by side** and **One month vs six months**. Say: "Only the input changes here: one month on the left, six months on the right. One tile is an illustration; the measured gain is the poster's number."

3. **Declared fields vs six months, matched or missed (step 10).** Set the left map to "Real fields (farmer declarations)" first. Say: "This is where the method fails: when two neighbouring fields have similar greenness curves, it can draw them as one, and the dashed black box in the key marks those cases."

4. **Large area, France Beauce (step 16).** This is the visual finale. Say: "These are sixteen 2.56 km tiles side by side, each predicted separately with the same settings; the straight seams are tile edges, not a result."

5. **Punjab (step 15).** Say: "This is an illustration only: there are no declared fields here, so nothing is scored."

If you have time, show the **Our method vs edge baseline (CEWS-inspired)** preset (step 8), and the satellite toggle (step 11) to show what the method actually saw. Say that on masked France test scoring the edge baseline scores higher than our method, and on unmasked scoring our method scores higher. The poster reports both.

---

## 5. Likely examiner questions

**Why are some fields merged?**
Neighbouring fields with the same crop can have similar greenness curves over the season. A method that uses no labels has no reliable way to tell them apart. We measured this on the validation chips before the test read; see caveat C1 on the poster. The C1 box says: "Heavy under-segmentation is expected."

**Why straight lines in the large areas?**
Those straight lines are tile edges. Each 2.56 km tile was processed separately with the frozen settings, so fields are cut where tiles meet. The dashed lines show the edges.

**Is the background photo from 2019?**
No. The background is a recent aerial photo (IGN in France, basemap.at in Austria, Esri elsewhere), and the caption says "recent, not 2019". The 2019 image is the Sentinel-2 one under **Show what the satellite saw (10 m, 2019)**. The map key then says "Image: Sentinel-2, July 2019 (10 m pixels)".

**Are the France scores results?**
No. The validation tiles were used to choose the settings, so their scores are selection numbers. The test results are the numbers on the poster. Those were read once, after the settings were frozen.

**Why no score in Punjab or the large areas?**
There are no reference fields there. Without declared fields, nothing can be checked, so no score exists.

**Does the simple baseline beat the method?**
On masked France test scoring, the CEWS-inspired edge baseline scores higher. On unmasked scoring, our method scores higher. The poster reports both, and it says that the baseline was under-searched.

---

## 6. Troubleshooting

- **The map is blank, or there is no satellite image.** The machine has no internet access. Open the layers icon and choose **No basemap**. The fields and the tile images still show. Fields and images come from the files, not from the basemap.
- **The page looks old.** Press **Ctrl+Shift+R** to hard refresh.
- **The port is busy.** Find the process with `ss -ltnp | grep <port>`, stop its python pid with `kill`, and start the server again (see step 2a). If you prefer, start it on another free port and open that port.
- **A run is missing.** Run its `load_demo` command from step 2b, then reload the page. The start screen and the nav show only the runs that are loaded. The Austria card is missing on a ZIP build by design.
- **The load fails with a checksum error.** Extract the ZIP again. Do not edit the data files.
- **The page does not open.** Use `127.0.0.1` or `localhost` in the address. The server does not accept the machine's LAN address.
