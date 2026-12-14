# 0014. Add Austria as transfer plus local tuning, scored in one pre-registered test read; show Punjab as unscored map tiles; add a France coverage figure; keep all new code outside the frozen hash

**Status:** Proposed (2026-12-03; revised 2026-12-04).
Recommendations accepted by Fatimah 2026-12-04, subject to the review fixes.
The review is `docs/design/extension-AT-PK-REVIEW.md`; its fixes are applied here and in the design (design Section 15).
Fatimah ruled design Decisions 15, 17, 18 and 19 on 2026-12-04 (recorded below and in design Section 13). No decision is open.
Number proven free by `ls docs/decisions/` on 2026-12-03 (last existing: 0013). It supersedes nothing for France. It extends ADR 0002, which kept France only and listed Austria as a rejected alternative, and ADR 0003 (test-read discipline) to a second country. It answers BS 3.5 and 19.1 ("multi-country row: not done") for Austria only.
**Phase:** extension after the French test read (see docs/worklog.md)
**Deciders:** Fatimah decided the scope on 2026-12-03: Austria as transfer plus local tuning; Punjab as unscored examples; a France coverage figure; A6 changes only on validation; a "beats the baseline" claim only from a fresh pre-registered read; French test never re-scored. The extension's design lead set the specifics, which are open to Fatimah's overrule. The full design is `docs/design/extension-AT-PK-design.md` (Section 13 records the rulings; none is open).

## Context

- **The French study is finished.**
  - `configs/frozen_v3.json` is frozen.
  - The single French test read ran on 2026-12-02. H1 (A6 − A1) is SUPPORTED in all four computations.
  - A6 − C6 was masked −0.0210 [−0.0319, −0.0095] and unmasked +0.0186 [0.0103, 0.0270].
  - The French results describe one country and one season.
- **Austria is the largest AI4Boundaries subset.** It has 2,091 chips: train 1,467, val 305, test 319.
  - Its files have the French format and time axis (research note 01, measured on AT_1433, train).
  - Its fields may be smaller than France's: a median of about 45 px per field was measured on a few AT train tiles (against 62.5 px for France); it is not established for the AT split.
  - No Austrian file is on disk. No Austrian val or test chip has been opened.
  - All five Austrian ids named in the research notes are in train.
  - The research sweep's aggregate reads of `test.csv` and the test-mask census (rows R04, R05) covered Austrian test chips too. This is disclosed, not remedied.
- **The frozen code limits how Austria can be added.**
  - `verify_frozen` refuses on any new file in `src/fieldseg/` or `scripts/` and on any unlisted installed package.
  - It also requires exactly one `EXTENSION grids-full-ext.json sha256=` line in the worklog it reads, and resolves the current freeze from `frozen(_v<n>).json` in the config directory.
  - The French sweep, selection, extension and freeze scripts take `--cfg-root`, `--out-root` and `--worklog`, and read chip sets only from `<cfg>/chipsets.json`.
  - `scripts/chipsets.py`, `predict_test.py` and `evaluate_test.py` are hard-wired to France.
- **Three hazards exist today.**
  - `download.py --split test` passes for any country, because the French P1–P5 are all met.
  - The downloader's fixed 20 GB free-space floor would abort the Austrian test download (about 21.0 GB free on 2026-12-04, 21,036,212,224 B; even the AT val images project below 20 GB, and at the test read the projection is about 15.6 GB).
  - A second `EXTENSION` or `FROZEN` line in `docs/worklog.md` would make French `verify_frozen` refuse.
- **Punjab has no labels.** Its local survey unit, the killa (0.405 ha, about 40 px), is in the XS bin.
  - On the Slovenian stress chips, French-frozen A6 recalled 1.3% of XS parcels with US 0.93. On French test it recalled 2.0%.
  - EPSG:3035 is distorted and rotated in Punjab, and the web export hard-codes EPSG:3035.

## Decision

1. **Split roles.**
   - Austrian validation is used only to select local parameters, with the French procedure unchanged: the same base grids, objective, ties, span check, extension triggers and values, cost rule and cut order. Austria gets its own single logged extension and its own freeze, `configs/at/frozen.json`.
   - Austrian test is read once, after a `GO AT-test-read (Fatimah, ` worklog line. In that read, the transfer predictions (frozen_v3) and the local predictions (AT freeze) are both hashed before any Austrian test mask is downloaded, and bound to the predictions by `freezes.json` inside h_pred (design Section 2.3, review B3). They are scored on the same chips.
   - No frozen_v3 configuration's Austrian-validation score is extracted, printed, compared or used. The AT sweep files and `selection.json` necessarily contain the AT-validation F1 of every frozen_v3 configuration in the AT grid (at least A1^T and Amean^T), and the AT `evaluate_val` tables contain arms whose parameters coincide in both freezes (at least C6-LF). These are selection numbers; nothing indexes them at a frozen_v3 configuration, and the val–test drop has no transfer row.
2. **Code.**
   - The frozen code is reused by import, and the five path-hooked French scripts run unchanged with `--cfg-root configs/at --out-root results/at/val --worklog docs/at-gates.md`.
   - All new code lives in a new top-level `atpk/` package, pinned by `configs/at/atpk_pins.json`, and in new webapp modules. There is no `frozen_v4`.
   - Every `.py` hash in the AT freeze must equal frozen_v3's.
   - `src/`, `scripts/`, the French configs, `tests/`, `requirements*` and every French result directory are not edited. No package is added to `.venv`.
3. **Austrian test protocol.**
   - Preconditions AP1–AP7 (design Section 2.5) are checked by atpk code. AP7 checks `docs/test-split-access.log`: only the three French read-1 lines may exist for France, and the first Austrian test line must be `atpk/at_download.py`'s own select line, followed only by `atpk/at_read.py` lines.
   - Before its started line, `at_read.py` checks by name that no Austrian test mask or `.part` file exists and that the projected free space is at least the floor + 1 GB. No HEAD request, size query or listing of any Austrian test mask is made before that line.
   - `at_read.py` then writes its started line and downloads the Austrian test masks itself. The download is part of the read. A started read is void only if `download_chips` stopped at its projection check before any request; every other started read counts.
   - `download.py --country AT --split test`, `predict_test.py` and `evaluate_test.py` are never run for Austria. This is procedural; a breach is detected by AP7.
   - A started line goes to `results/at/test/test_reads.jsonl` before any mask opens. A second read needs `GO AT-test-read-2 (Fatimah, ` and is allowed only for a proven bug or a crash. After the completed line, every atpk process refuses the Austrian test masks, and at Fatimah's word they are sealed outside the project by the 2026-12-03 procedure; the AT `ref_rasters` follow after the AT demo export.
   - The French test masks (296) and read-1 reference rasters (269) were already sealed outside the project on 2026-12-03, at `<path-to-sealed-folder>/`; `data/raw/ai4boundaries/masks/FR/` holds only the 281 French validation masks. No step of this extension needs a sealed file.
   - An audit hook in every atpk entry point is kept anyway, because the French test download gate is open and a mistaken command could re-download French test masks. It refuses any French mask outside the 269 French validation LF ids, any path under the sealed folder, `results/test/read_1/ref_rasters/`, `data/processed/demo/test/` or `data/processed/demo/at-test/`, and any Austrian test mask before the started line or after the completed line (outside a logged read 2). It covers Python-level `open` in atpk processes and their forked workers only, not subprocess children (the reused French scripts) or C-level opens (h5py, GDAL).
4. **Gate lines.**
   - Machine-read Austrian lines (`EXTENSION`, `FROZEN`) go only into `docs/at-gates.md`.
   - `docs/worklog.md` gets new, non-colliding prefixes (design Appendix B): `PREREG AT-PK design sha256=`, `GO AT-…`, `A6-px dropped (probe guard) `, `AT-TEST-SCRIPTS reviewed (independent review, ` (hashing six guard and read files), `PREDICTIONS AT-test h_pred=`, `AT-test-read void (`, `AT-RULING (Fatimah, `, `A6-px probe `, `GO FR-test-demo-unseal (Fatimah, `, `FR-REF-UNSEAL start (`, `FR-REF-UNSEAL end (` and `FR-REF-UNSEAL aborted (`.
   - Design Decisions 15, 17, 18 and 19 are ruled and written into the design before the `PREREG` line. After `PREREG`, neither the design nor this ADR is edited, the Status line included; a later acceptance is recorded only as a worklog line `ADR 0014 accepted (Fatimah, YYYY-MM-DD)`.
   - The `PREREG` line is written before the first Austrian validation mask is downloaded. **No amendment is possible after that download**: the first mask-download stage records the hashes of the design and of this ADR, and every later atpk stage refuses if they change. A later defect is handled only by the BS 10.5a refreeze rule or by Fatimah's written `AT-RULING`, which never changes the hypotheses or the reading rules.
5. **Hypotheses (pre-registered in design Section 6).**
   - **Primaries.** H-T is Δ(A6 − A1) under frozen_v3. H-L is Δ(A6 − A1) under the Austrian freeze. Each verdict is the least favourable of four computations (masked or unmasked, tile or block bootstrap), judged on a 97.5% CI (Bonferroni over the two primaries).
   - **Holm family S-AT.** Six contrasts: A6 − Amean, Amean − A1 and A6 − C6 under each freeze. Three more are added if A6-px is built. Holm is applied in each computation.
   - The less-favourable mappings for the reading table and the baseline claim are explicit. The quoted computation is the lowest-numbered one whose outcome equals the declared one. R4 applies to a declared NULL or REVERSED primary.
   - "A6 beats the baseline" may be written only if A6 − C6 excludes 0 positively after Holm in all four computations, and the other freeze's baseline sentence is always printed beside it.
   - INDISTINGUISHABLE sentences print the 1 − 0.05/m CI and the adjusted p.
   - "What local tuning bought" (X^L − X^T) is descriptive only, with one fixed sentence (design Decision 18, ruled by Fatimah 2026-12-04).
   - Every post-read statement comes from the complete outcome table of design Section 6.7. None is left to judgement. The Section 6 machinery is rehearsed on validation, with every outcome nulled, before the read.
6. **A6 improvement, if Fatimah approves (design Section 7).**
   - Exactly one pre-declared variant: A6-px, pixel-level Ward with no SLIC, the endpoint of A6's edge-limited N axis. Its matched opponent is C6x.
   - It is selected on French validation (transfer τ) and on Austrian validation (local) by the same objective and single-extension rule, and frozen in `configs/at/a6px_frozen.json`.
   - The only allowed drop is the 30 s per chip probe-time guard, measured at Stage E1 before any A6-px score of any kind exists. The French A6-px selection (R42) starts only after that result is logged. A failing test or crash before the French selection is a defect to fix, not a drop.
   - Once the first A6-px French validation score exists, A6-px is frozen and named in `GO AT-test-read`, whatever happens. A later defect is fixed with parameters byte-identical, or the read waits for Fatimah's written ruling, which cannot drop it.
   - A drop line is refused once any A6-px selection or score file exists under `results/fr-a6px/` or `results/at/a6px/`. The E1 probe writes only a timing file and a worklog line `A6-px probe …`. `a6px.py` refuses the French selection (R42) and the Austrian selection (R43) without that line, and refuses R43 before the French selection file exists. `at_protocol.py` refuses a drop line once any A6-px score file exists. The Holm family size (6 or 9) is therefore fixed by rule.
   - Contrast A6-px − A6 has its own IMPROVES / INDISTINGUISHABLE / WORSE rule and sentences.
   - It is declared test-informed (row R37, which names every French test number read) and is never scored on French test.
7. **Label-touch rows.** Fatimah appends rows R36–R47 (R42–R43 only with point 6; R47 is the one-time French unseal of point 12) to `configs/label_touch.json` by hand, verbatim from the design's Appendix A. No implementer edits the file. Each atpk step calls `protocol.require_touch` with its row id.
8. **Punjab.**
   - Six tiles, two each in Faisalabad, Sahiwal and Okara, chosen by a seeded rule over geoBoundaries district polygons with an image-only February–March green screen. The rule is hashed before any imagery is fetched.
   - Imagery: 2019, March to August. Composites come from Element 84 Earth Search Sentinel-2 L2A COGs (`requests` and `rasterio` only), on the native UTM 43N 10 m grid. They approximate the AI4Boundaries chain, with deviations D1–D4 disclosed. The collection and the offset property are fixed by pilot checks before the other five tiles.
   - Files are written in the AI4Boundaries format that `io.load_chip` accepts unchanged.
   - Segmentation: frozen_v3 A6 and C6 only.
   - Display: a CRS-aware export, under the fixed caption "Unscored illustration, no ground truth …", which states that segments may group several fields or split one and that nothing measures which. No number is shown.
9. **France coverage figure** (design Decision 15, ruled by Fatimah 2026-12-04: 551 image-only tiles, "at most 1.4%", no label-touch row).
   - It plots 551 tiles from image-only lists: 269 validation LF chips and the 282 test chips that passed the image-only chip rule. Each is drawn as a 2.56 km square in EPSG:3035 over a Natural Earth outline clipped to metropolitan France.
   - The caption gives the arithmetic: 551 × 6.5536 km² = 3,611.0 km². Against 26.7 Mha of utilised agricultural area (2020 agricultural census, provisional result for metropolitan France, via vie-publique.fr; the final Agreste figure may differ slightly), that is at most 1.35%, written "at most 1.4%".
   - It reads no mask and no label-derived list, so it is not a label touch.
10. **Order.** Pre-registration, then code, the coverage figure, Austrian validation data, the probe, the sweep, the extension, the freeze, A6-px if approved, the rehearsal and review, the Austrian test read, Punjab, the one-time French unseal and R30 export, the Django export and load, and finally the single course ZIP. The ZIP never holds a sealed label.
11. **C6 marker step and GMM regulariser** (design Decision 19, ruled by Fatimah 2026-12-04).
    - C6 stays exactly as frozen, in France and in Austria. No textbook h-minima variant is added.
    - The independent gap audit (`results/review-full/final-audit/gaps/GAPS.md`, G1) found that scikit-image 0.20 `h_minima` keeps the minima of depth ≥ h and every global-minimum plateau. Gs is exactly 0 more than about 5 px from any edge vote, so each separate zero plateau becomes its own marker whatever k is. A textbook (Soille) h-minima would merge them (median ARI 0.815 for C6, 0.70 for E1). The code matches the specification; this is library behaviour.
    - Every C6, E1, B and C6-LF caption in the Austrian reading (and C6-LF-Esp and C6x) says "markers from scikit-image h_minima (minima of depth >= h, plus every global-minimum plateau)". No text calls k = 1 "Watkins's height rule adopted unmodified".
    - Not part of this ruling: the GMM reg_covar footnote is a wording correction ordered by the project lead after the gap audit (G5), because G5 contradicted the specification's claim that the effect was too small to matter. Two separate measurements, both on French validation chips: dividing the features by sqrt(6) with reg_covar = 1e-6 fixed moved 0.4–4.2% of pixels between GMM clusters; lowering reg_covar from 1e-6 to 1e-8 moved 0.5–5.6%. Neither was measured on Austrian chips. reg_covar was fixed a priori, so integrity holds, and no text describes the effect as small.
    - The AT C6-LF caption is given verbatim in the design (Section 6.5 item 3), replacing `report.py`'s `c6_lf_note`. The marker footnote also covers C6@base.
12. **French test demo export** (design Decision 17, ruled by Fatimah 2026-12-04: option (b), against the design's recommendation of tables only).
    - No French test demo layer existed: R30 never ran, and its input (the read-1 reference rasters) was sealed on 2026-12-03.
    - The 269 rasters are unsealed once, at the start of Stage H after the Austrian read, for the R30 export by `webapp/fieldexport/build.py --split test`, and then re-sealed (design Section 2.9). This needs `GO FR-test-demo-unseal (Fatimah, ` and row R47, appended by Fatimah.
    - The sealed masters are only copied, never moved. Each copy is checked against the sealed `SHA256SUMS` and `results/test/read_1/MANIFEST.sha256` (269 OK each). The working copies are deleted afterwards, and the masters re-verified. Worklog lines `FR-REF-UNSEAL start` and `FR-REF-UNSEAL end` record the window.
    - The export computes display values only, with no new score: no aggregate, CI or contrast, and no mask opened. It derives per-chip metric values from stored tuple counts, polygon geometry and NDVI means, and match statuses copied from stored object tables. The export modules `build.py`, `polygons.py` and `rasters.py` are pinned by sha256 and not edited.
    - It runs outside atpk, so the atpk hook's refusal of `results/test/read_1/ref_rasters/` stays unconditional. It writes no access-log line, so AP7 is unaffected. While the marker file `results/test/read_1/UNSEALED` exists, every atpk entry point refuses to start.
    - The resulting `data/processed/demo/test/` holds display layers derived from test labels. atpk refuses to open it, and also `data/processed/demo/at-test/` (the AT reference outlines). The course ZIP excludes both, as well as the read-1 object tables, tuples, `per_parcel.npz`, the R36 F6 panels and `webapp/db.sqlite3`.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Score transfer on AT val, tune on AT val, test local on AT test | Rejected | The transfer and local numbers would sit on different chips, so they are not paired. A transfer number seen before the AT freeze could steer the choices still open. |
| Score transfer on AT test before the AT freeze, local later (two reads) | Rejected | It exposes the AT test verdict on A6 against C6 before local tuning ends, and spends two reads. |
| Select local parameters on AT train (1,467 chips) | Rejected | About 11.6 GB of downloads on a 96%-full disk, and nothing is trained. |
| New `frozen_v4.json` with Austrian drivers in `scripts/` | Rejected | New hashed-glob files break `verify_frozen(frozen_v3)`, and with it transfer predictions and every French re-run. In `configs/`, `current_freeze` would also mistake it for a French refreeze. |
| Run `download.py`, `predict_test.py` and `evaluate_test.py` for Austria | Rejected | The French gate is already open, so nothing new would protect the Austrian read. `predict_test.py` is hard-coded to France. `evaluate_test.py` reads French validation tuples and the French rehearsal check. |
| Austrian gate lines in `docs/worklog.md` in the French formats | Rejected | A second `EXTENSION` or `FROZEN` line makes French `verify_frozen` refuse. |
| One primary hypothesis only (H-L) | Rejected | Transfer is half of Fatimah's decision, and two Bonferroni-adjusted primaries cost little. |
| Several A6 variants tuned on validation | Rejected | Each extra variant widens a test-informed search. One pre-declared variant on the endpoint of a recorded edge flag is the bounded form. |
| A6 variant with no matched C6 treatment | Rejected | C6's French choice also sat on two extension edges. C6x gives C6 one matched step. |
| Punjab in EPSG:3035, so the existing export works unchanged | Rejected | It means about 20% anisotropy and a strongly rotated grid at 31°N 73°E. Fields on a north–south survey grid become staircases. |
| Punjab tiles chosen by eye, or by ESA WorldCover cropland | Rejected | Eye-picking is not a rule. WorldCover is a supervised classifier's output. |
| Punjab composites as a plain monthly median | Rejected (design Decision 12, accepted 2026-12-04) | Simpler, but noisier than the composites A6 was tuned on. |
| A textbook (Soille) h-minima variant of C6 | Rejected (Fatimah, 2026-12-04, design Decision 19) | C6 stays exactly as frozen; the library behaviour is disclosed in every caption instead. |
| French test layer from derived files only, without reference outlines (Decision 17 a) | Rejected (Fatimah, 2026-12-04) | Fatimah chose a one-time logged unseal (option b). |
| No French test layer, tables only (Decision 17 c) | Rejected (Fatimah, 2026-12-04) | The design recommended it; Fatimah chose option (b). |
| A6^L − A6^T in the Holm family (Decision 18 alternative) | Rejected (Fatimah, 2026-12-04) | Kept descriptive; Holm stays at 6 or 9 contrasts. |
| `pystac-client` or `planetary-computer` for Punjab | Rejected | Any package not in `requirements.lock` makes `verify_frozen` refuse. `requests` and `rasterio` are already pinned. |
| **This ADR** | **Proposed** | Both Austrian results stay blind until one logged read, and the French freeze and files are untouched. Every new choice is fixed before any Austrian score exists. |
| Do nothing | Rejected | Fatimah decided the scope on 2026-12-03. |

## Consequences

**Positive:**
- **A second country under the identical protocol.** The transfer and local results are paired on the same Austrian test chips, so "what local tuning bought" has a CI.
- **The baseline question gets a fresh, pre-registered answer**, with the less-favourable rules and fixed sentences decided in advance. This also settles the French READINGS open issues (a), (b) and (d) for Austria.
- **France is untouched.** `verify_frozen(frozen_v3)` keeps passing, the French test labels stay sealed, and every French number stands.
- **The use case is shown honestly.** Punjab appears with its field-size limit stated and no implied score, and the coverage figure states the sample's extent.

**Negative / accepted risk:**
- **Disclosed prior exposure.** The aggregate test reads (R04, R05) covered Austrian test chips.
- **Test-informed motivation.** The A6-px idea, and the decision to add Austria at all, came after French test read 1 (R37).
- **Austria is easy fields too.** It is another GSAA landscape, so it validates the pipeline. It does not settle the smallholder case.
- **Mislabelled checks in reused scripts.** The reused French scripts check French row ids (R21, R23, R25). Their Austrian touches are recorded by the AT rows, and atpk refuses to call the scripts until those rows exist.
- **Disk.** About 4.99 GB of Austrian downloads with about 21.0 GB free (2026-12-04). The AT download wrapper uses a written 15 GB floor, and Fatimah will free space (at least about 1.5 GB) before the Austrian download, so that the test read's pre-start check (floor + 1 GB) passes.
- **Compute.** About 5 h of mostly unattended compute before the read.
- **Punjab composites are approximate.** They follow the AI4Boundaries chain only approximately, so τ's effective scale there is unvalidated.
- **No code guard on three scripts.** The never-run rule for `download.py --split test` (AT), `predict_test.py` and `evaluate_test.py` is procedural. Frozen code cannot enforce it. A breach is detectable through `docs/test-split-access.log` (AP7) at the next atpk command.
- **A one-time unseal of French test reference rasters** (Decision 17, option b). Label-derived reference outlines then sit in `data/processed/demo/test/`. This is display only, and atpk refuses to open it.
- **C6 keeps library h-minima behaviour** (Decision 19). Its markers include every global-minimum plateau, which a textbook h-minima would merge. This is disclosed, not changed.
- **The audit hook is partial.** It covers Python-level opens in atpk processes only; the reused French scripts run as subprocesses and rely on their chip lists and on AP7.

## Validation

- **Tests.** AT-T1 to AT-T8 (with AT-T1b, AT-T4b–d and AT-T5b) and PK-T1 to PK-T3 (design Section 3.3) pass.
  - AT-T1 checks the shared schema on French inputs. AT-T1b checks the Austrian guard path on synthetic masks.
  - AT-T4c checks the access-log rule, and AT-T4d the A6-px drop order and the amendment lock.
  - AT-T5b produces every row of the outcome table.
  - AT-T8 checks that the French suite and `verify_frozen(frozen_v3)` still pass.
- **Worklog order.** `docs/worklog.md` holds the `PREREG` line before the first Austrian validation mask download, and `GO AT-test-read (Fatimah, ` before any Austrian test file is listed or fetched.
- **Austrian gate lines.** `docs/at-gates.md` holds exactly one `EXTENSION` line and the AT `FROZEN` line.
- **Read log.** `results/at/test/test_reads.jsonl` holds exactly one counted started and completed pair (after at most one void record with its `AT-test-read void` worklog line), or a second pair with Fatimah's logged `GO AT-test-read-2`. `predictions/freezes.json` matches the GO line.
- **Rehearsal.** `results/at/rehearsal/check.json` is exact.
  - The transfer path reproduces `results/rehearsal/tables.json` bitwise on French validation, and the local path reproduces the AT `evaluate_val` tables.
  - The two Section 6 rehearsals (L := T on French validation, T := L on Austrian validation) pass their identity checks.
- **Where parameters were set.**
  - Transfer parameters: on the 255 scored French validation chips (frozen_v3).
  - Austria-local parameters: on the scored Austrian validation chips.
  - Austria-local label-free rows: on Austrian validation images with no mask.
  - A6-px, if built: on French validation (transfer) and Austrian validation (local).
  - A6-px's algorithm was fixed before any A6-px score.
  - No test-split score informs any choice. The one exception is the decision to add Austria and propose A6-px, which is declared in R37.
- **French unseal.** `docs/worklog.md` holds `FR-REF-UNSEAL start` and `FR-REF-UNSEAL end` lines. Between them, the sealed `SHA256SUMS` verifies 269 OK before and after. `results/test/read_1/ref_rasters/` and `results/test/read_1/UNSEALED` no longer exist after the end line.
- **Punjab.** Every Punjab tile passes `io.load_chip` and the chip rule. `results/pk/tiles.json` logs every candidate's screening outcome. No Punjab number exists anywhere.
