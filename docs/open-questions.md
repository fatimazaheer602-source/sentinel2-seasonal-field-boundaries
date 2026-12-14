# Open questions

Read this before asking anything. Two kinds: **facts to verify** (anyone can close them by
going and looking) and **Fatimah's calls** (only Fatimah can close them). When one closes, move
the answer into the relevant ADR or into `README.md` and strike the line here with the date.

> **Research sweep finished 2026-12-01.** The research notes and their synthesis are not
> included in this repository; the evidence they hold is summarised below.

## Decided and open (2026-12-03)

### Decided

- [x] ~~**Test-mask location.** All 296 French test masks were still in `data/raw/ai4boundaries/masks/FR`, so any command that opened one would count as a second test read (the risk in the post-read worklog entry, 2026-12-03).~~ Decided 2026-12-03 by Fatimah: "move them out", then "seal". The test masks and the 269 test reference rasters are now sealed outside the project. See the worklog bullet dated 2026-12-03.
- [x] ~~**R2.9 reading** (`results/test/read_1/READINGS.md`, open issue (a)): which reading to use for the averaging contrasts under the less-favourable rule.~~ Decided 2026-12-03 by Fatimah: the cautious unmasked reading, "not resolved at n = 269", with the masked reading printed beside it.

### Open

- [ ] **Austria: transfer and local tuning. Design accepted 2026-12-04, subject to review.** Fatimah chose, on 2026-12-03: (a) apply the France-frozen settings unchanged to Austria; (b) select settings on Austrian validation chips, then score once on Austrian test chips. On 2026-12-04 Fatimah accepted all 16 recommendations of `docs/design/extension-AT-PK-design.md` (ADR 0014, still Proposed in its file), subject to the independent review (`extension-AT-PK-REVIEW.md`, READY-WITH-FIXES; all 5 blockers and 15 fixes applied). Decisions 15, 17b, 18 and 19 are ruled. Still open: PREREG pending, label-touch rows pending (Fatimah pastes them), GO pending. Both must be pre-registered before any Austrian score is read.
- [ ] **Punjab, Pakistan: tile choice and imagery source pending.** A few tiles as unscored examples on the web map. No labels exist, so there are no scores; they are illustrations, not results.
- [ ] **France coverage figure pending.** Decision 15 (2026-12-04): the figure plots 551 image-only tiles (269 validation plus 282 test passing the image-only chip rule), about 3,611 km2, at most 1.4% of France's 26.7 million ha of farmland (Agricultural census 2020, vie-publique.fr). It is a sample, not a full map. This supersedes the earlier count of 538 tiles and 3,530 km2.
- [ ] **French test demo export (unseal once, Decision 17b) pending.** Fatimah chose option (b) on 2026-12-04: the sealed French test reference rasters are unsealed once, for a logged, display-only French test demo export, then re-sealed. Not yet done.

## Open after the full-scope build (2026-12-01)

Source: the worklog entry "Full-scope build: all arms, venv, demo; reviewed, dry-run, not yet swept"
(2026-12-01). Gate verdict: **YES-WITH-CONDITIONS**. The probe and the sweep must not start until
conditions C1 to C9 hold. Nothing below is decided by this document. Items that the 2026-12-01 rulings
closed (week cap, environment, scikit-learn, xarray, demo) are struck further down, with the date.

> **Status 2026-12-02.** Gate conditions C1 to C9 are closed (struck below). The probe ran (projected
> 163.1 minutes). The first validation sweep ran once in 149.2 minutes, exit 0. The extension sweep ran once
> in 59 minutes, after Fatimah's go. The current freeze is `configs/frozen_v3.json` (sha256 `5582f6e8...`),
> written under Section 10.5a. Its settings are byte-identical to `configs/frozen.json` (sha256 `120d7067...`) and
> `configs/frozen_v2.json` (sha256 `db33b62a...`). Those two are kept and are not current. The tables are identical
> to v2. The rehearsal on v3 is exact. The demo was re-exported from v3 (228,284,382 bytes, under the 300 MB
> decimal cap) and shows validation chips only. The fix-round review (`results/review-full/fix-round/REVIEW.md`)
> found F1, the test download's freeze path. F1 is fixed by route A. The test read is not yet open; see "Fatimah's go" below.

## Work order (Fatimah, 2026-12-02)

1. ML pipeline, through the test read. **Done 2026-12-02** (read 1 on `configs/frozen_v3.json`, run once;
   readings in `results/test/read_1/READINGS.md`; review `results/review-full/post-read/REVIEW-READ1.md`,
   verdict READY-WITH-FIXES). Open fixes F1 to F8 and the mask-file risk are listed in the worklog entry
   dated 2026-12-03. Still open in this step:
   - Problem-statement placeholders and the Section 6 claim approval (Fatimah).
   - The old demo run in the database.
   - The optional R30 test-chip demo export.
2. Worked mathematical expressions, on real data values.
3. Django web app and visualizations.
4. The poster and the submission ZIP. There is no ZIP size limit. The course requirements are in
   `docs/course-requirements.md`.

### Gate conditions (blocking unless marked)

- [x] ~~**C1 (blocking).** `scripts/env_check.py` (R20) has not run on the real tree. It must pass, and then
      the G0 worklog line (suite count, D16, L1, W13, env_check pass) is written.~~ Closed 2026-12-02:
      `scripts/env_check.py` passed on the real tree. `results/val-full/env_check.json` sha256
      `a3ed2942e3b45f91e7a921c6e748bc72727502a1034cc66de6d85b056814d14d`.
- [x] ~~**C2 (blocking).** `configs/chipsets.json` and `configs/grids-full.json` do not exist. Write both, and
      record each sha256 in the worklog before the probe. The expected `grids-full.json` sha256 is
      `aeed36d71fc924ea53ab3de8bb59bb8bcaa7e7ce5728c23400b679344ed9feee` (it matches both dry-run copies).~~
      Closed 2026-12-02: both files are written and their hashes are in the worklog.
      `configs/chipsets.json` sha256 `fcda3478ccc47c60f44aed3ddfd63b3bd204a664c722dd5558b990285433bc9c`
      (269 label-free, 255 scored, 12 chip-rule exclusions). `configs/grids-full.json` sha256
      `aeed36d71fc924ea53ab3de8bb59bb8bcaa7e7ce5728c23400b679344ed9feee`. `select_params.py` and
      `select_lf.py` both read `configs/chipsets.json` (checked by the project lead on 2026-12-01), so the
      old note that they compute 265 and 281 no longer applies.
- [x] ~~**C3 (blocking).** ADR 0013 is written in `docs/decisions/` as Proposed. Its acceptance is Fatimah's call (below).~~
      Closed 2026-12-02: ADR 0013 is on disk, Proposed, with three addenda. Its acceptance is still Fatimah's call (below).
- [x] ~~**C4 (blocking).** No worklog line beginning `DRAFT-AUTHOR-EXPOSURE` exists yet. Until one does, T7 prints
      "unknown". The finding-8 line, naming who read which dry-run outputs, is also missing. Both are the
      project lead's to write.~~ Closed 2026-12-02: the `DRAFT-AUTHOR-EXPOSURE`, `DRY-RUN-EXPOSURE` and
      `NO-CHANGE-AFTER-DRY-RUN` lines are in the worklog (entry "Sweep gate: G0 and G2 closed").
- [x] ~~**C5 (blocking).** No record of a lead review of the Section 16 fixtures. T-b makes that review an entry
      condition for each tier. The correctness and integrity reviews checked code and numbers; they are not that
      fixture review. Either record the review or run it.~~ Closed 2026-12-02: the lead fixture review passed all
      five tiers after two test fixes. Record: `results/review-full/fixtures/REVIEW.md`.
- [x] ~~**C6 (blocking).** The project lead writes, in the worklog, that no grid, tier, extension value or cut order
      changes because of the dry run (the R31, R33 and R34 exposure). The fix engineer declined to write it.~~
      Closed 2026-12-02: the `DRAFT-AUTHOR-EXPOSURE`, `DRY-RUN-EXPOSURE` and `NO-CHANGE-AFTER-DRY-RUN` lines
      are in the worklog (entry "Sweep gate: G0 and G2 closed").
- [x] ~~**C7 (blocking).** Run the probe and record its `arms_run` in the worklog, with at least 4 GB available
      (`free -g`). Then Fatimah's explicit go for the multi-hour run, with the time estimate shown to her.~~ Closed
      2026-12-02: the probe ran (projected 163.1 minutes). Fatimah gave her go on 2026-12-02. The sweep ran once
      in 149.2 minutes, exit 0.
- [x] ~~**C8 (before the freeze, not before the sweep).** Mutations M02 (`strata.tertile_bin` right=True changed to
      False) and M07 (`neighbour_contrast` mean over ID pixels instead of extent pixels) still survive the suite.
      Pin both with tests before the freeze.~~ Closed 2026-12-02: M02 and M07 are killed by two new tests in
      `tests/test_strata.py`.
- [x] ~~**C9 (G5 and G6 ordering).** At G5: the `EXTENSION` worklog line, `free -g` of at least 4 GB, and Fatimah's
      go showing the projected minutes from `extension.json`, all before the extension sweep. The SI stress
      screening must finish before the freeze, and the freeze must be given `--stress-set results/stress/stress_set.json`.
      Without that flag, `select_params` records Tier 4 as "not built", which T-c makes irreversible.~~ Closed
      2026-12-02 for the stress set: `results/stress/stress_set.json` is written (10 SI train chips), before the
      freeze. The G5 checks for the extension sweep were met on 2026-12-02: the `EXTENSION grids-full-ext.json`
      line and Fatimah's go are in `docs/worklog.md`. The extension sweep ran in 59 minutes.

### Fatimah's go

- [ ] **Go for the single test read (gate G8). Waiting list, in order (2026-12-02):**
  1. **P1, `GO test-read (Fatimah, ...`.** Fatimah's explicit go, in her words. The project lead writes the line. Not given yet.
  2. **P2, `SCRATCH-INVENTORY test-files-removed (Fatimah, ...`.** Fatimah removes the test-split scratch copies. SI_1696 is still in the `/tmp` scratch. The project lead writes the line from her words. Not done.
  3. **P4, `TEST-SCRIPTS reviewed (lead review, ...`.** The lead review of `predict_test.py` and `evaluate_test.py` gave PASS-WITH-NOTES. The project lead writes the line with the sha256 of both files as they are on disk. Not written yet.
  - Met on v3: P3 (`verify_frozen`) and P5 (`check.json` exact).
  - Done: F1 by route A (fix in `protocol.py`), the refreeze to `configs/frozen_v3.json`, and the re-runs of `evaluate_val`, the rehearsal and `check_rehearsal`.
  - Before the read: the runbook commands in `README.md` and `webapp/README.md` (`webapp/README.md` line 38) still pass `--frozen configs/frozen.json`. They must name `configs/frozen_v3.json` and its sha256. Also fix the `predict_test.py` docstring. Check by name, before `evaluate_test`, that every predicted id has its image and mask (S6).
  - After the read: S4 hand-applied LD 2.3 and 2.5 readings (project lead); S5 F6 panels from the `read_1` artefacts (engineer).
  - Done: the demo size cap is 300 MB decimal (Fatimah, 2026-12-02). The demo was re-exported (228,284,382 bytes).
  - Open, not blocking: S8 arm names in the demo manifest (engineer).
- [ ] **Accept ADR 0013 (Proposed).** Fatimah decides whether to accept it. See the CALLS list below.

### CALLS OPEN TO OVERRULE (full-scope build; the project lead's readings, Fatimah can overrule any of them)

- [ ] The single extension has two triggers: the label-informed edge and the counts-based span. It remains one
      logged extension (R23), and the decision to allow it came after R15 (declared).
- [ ] The pre-sweep cost rule and the extension cap cut later tiers before any core value. The extension cap never
      halts: its fixed cut order ends with A6's extension alone (A1/Amean then carry "control under-searched"). The
      alternative, a halt, would be a label-informed redesign after pass-1 F1.
- [ ] GMM is initialised from KM's best-of-10 assignment instead of n_init=10 (Section 21 item 1). n_init=10 would cost
      about +132 min (estimate) and would likely make the cost rule drop E1.
- [ ] KM and GMM get a minimum-mapping-unit axis a in {1,4,9,16,25,49} (66 configs, 2 axes), with a extended to {100}.
      KM-LF and GMM-LF stay at a=1.
- [ ] Like-for-like X@base rows: for KM and GMM, X@base is the labelled argmax over k at a=1, matching the label-free
      rows' search space.
- [ ] imagecodecs is pinned to 2023.3.16, because 2023.1.23 has no wheel. Reproduction installs from `requirements.lock`,
      and `verify_frozen` compares the installed set with the lock.
- [ ] Multi-country is not done (6.99 GB). Capped alternative: 471 chips, about 3.83 GB.
- [ ] B-vote is dropped. C6-LF is kept at zero cost.
- [ ] SKW is count-matched to A6 and unweighted by pixels. Its equality with the project's Ward merge is proven only at
      equal superpixel sizes.
- [ ] The single-date edge arm is renamed E1.
- [ ] The stratified analysis also runs on validation, as an exploratory analysis.
- [ ] Demo: 40 seeded chips plus the examples, the stress chip and the LF-only chips; OSM basemap; 10 m simplification.
      Pre-registered size rule: arms with a median segment count over 2,000 get layers on the 4 example chips only, then
      20 seeded chips. The demo stays local, because the AI4Boundaries licence is unverified (see Facts to verify below).
- [ ] One test read. A second needs Fatimah's GO-2 and is only for a proven bug or a crash. Test chips in the demo come
      only from read-1 artefacts (R30).
- [ ] Whether the first draft's author read any R13-R15 output is not recorded. This revision's author read none. The
      project lead records the answer, or "unknown", before G2.
- [ ] If `metrics.py` is fixed after the freeze, there is no re-selection. `frozen_v2` records that selection used the
      pre-fix metric, and T6 prints it.
- [ ] **ADR 0013 acceptance.** It is written as Proposed (2026-12-01). Fatimah decides whether to accept it.

### Unresolved after the gate

- [ ] **Worst-case extension figure, two sources.** GATE, from serial probe timings: 553.8 min before cuts, 118.7 min
      after cut steps 1 to 5. DRIVER and the integrity review, from dry-run timings: 675.7 min before cuts, 101.1 min
      after the cut order. The real `extend_grids.py` reads timings measured under 6-worker contention. The final cut
      set is decided at G5 from the real sweep's timings, and may cut past step 5. It never halts.
- [ ] **Finding 9 of the fix round.** The ADR 0013 wording for the pre-registered flag disclosure is with the designer.
- [ ] **`download.py` cannot fetch by id.** The SI image batch pulls all of a batch's images (about 79 MB for 10), not only
      the qualifying chips that Section 3.4 names. Disclose this when the screen runs.
- [ ] **Refreeze guard.** It is tested on a synthetic tree. The refreeze has since run on the real tree (v2, then v3).
- [ ] **Demo stress chip.** The export path `--stress-chip` with an SI chip is unverified. No server was rendered by the judge.

### Facts to verify

- [ ] **AI4Boundaries licence.** The research sweep records CC BY 4.0 (see "Dataset facts" below). The full-scope CALLS
      list records the licence as unverified, so the demo stays local. Check the licence on the dataset's own page and
      record the result in ADR 0002 or the README. Until then, the two statements conflict.

## Open after the week-scale build (2026-12-01)

Source: the readiness verdict in the worklog entry of 2026-12-01 (week-scale build). The verdict is
**NO** for the test read. Nothing below is decided by this document. Its status lines are as they stood
at the week-scale build, except where a line says it was superseded on 2026-12-01.

### Fatimah's rulings needed first

- [x] ~~**Remedy for the 12 nodata validation chips (primary blocker).** FR_54479, FR_55553,
      FR_56404, FR_57485, FR_57516, FR_57774, FR_58045, FR_58319, FR_58916, FR_58917, FR_59452 and
      FR_59729 have pixels that are invalid in every band and every date (fill value -9999; up to
      5,986 pixels in one chip). Build spec Sections 2 and 3 say no such pixel exists and that
      validation halts on one. The options were (a) exclude these chips on validation with the test-side
      exclude-and-log rule, or (b) keep them and change how Section 3 handles nodata.~~ Closed 2026-12-01: Fatimah
      delegated the remedy to the project lead, which ruled chip-rule exclusion on every split (ADR 0013 clause 2;
      worklog "Fatimah's rulings on the halted sweep"). Exposure: validation scores under that exclusion were computed
      before the ruling, and the worklog discloses this.
- [x] ~~**Open after that ruling:** how `scripts/phase0_separability.py` treated the -9999 pixels. The C1 numbers may
      depend on the answer.~~
      Answered 2026-12-01 (project lead's check): the loader's valid-pixel rule (all four bands finite and non-zero,
      and B4 + B8 > 0) already treated -9999 pixels as invalid when the gate ran, so they entered no trajectory. The
      12 affected chips hold about 0.2% of the gate's parcel pairs. The gate numbers and the C1 caveat therefore stand
      unchanged.
- [ ] **Go for the single test read.** Not given. It needs a worklog line beginning
      `GO test-read (Fatimah, ` (ADR 0003, precondition P1). Preconditions P2-P5 are also unmet. P2 needs the
      `/tmp` scratch inventory of the SI_1696 test file. P3 needs `configs/frozen.json`. P4 and P5 need the
      test scripts and `download.py --kind`. The test scripts and the `--kind` option were built on 2026-12-01
      (full-scope build), but they have not been run on the test split, and the preconditions are not all met.

### CALLS OPEN TO OVERRULE (week-scale build list)

These were the project lead's readings or build choices at the week-scale build. Fatimah can overrule any of them.

- [ ] FR_16124 (25 extent pixels; `io.load_mask` raises M6) is excluded from the scored validation set by
      name, giving 265 scored chips. Fatimah's waiver covered Phase 0. The alternative is to score it with an
      M6-relaxed loader, which would mean editing `io.py`. (Superseded in count by ADR 0013 clause 2: 255 scored chips.
      The FR_16124 exclusion itself stands.)
- [ ] Raw NDVI divided by sqrt(D), with no z-scoring. The long-design grids were converted at a measured
      NDVI s.d. of about 0.17 on two pilot chips: m0 {0.05, 0.16, 0.5}, tau logspace(-3, 3, 37). The
      alternative is to z-score NDVI with pooled LF-set statistics and carry the long-design grids verbatim.
- [ ] The NDVI feature itself and the chip-drop remedy are recorded as the project lead's reading of
      Fatimah's "approved" (ADRs 0008 and 0009 say so).
- [x] ~~Amean is cut. Without it, a positive H1 cannot be attributed to trajectory shape rather than
      averaging.~~ Superseded 2026-12-01 by the full-scope build: Amean is restored and declared (ADR 0013
      clause 4; the Holm family caption).
- [ ] C6 runs Canny on the six NDVI dates only, not on all bands per date as the original CEWS does. It is
      described as "CEWS-inspired re-implementation".
- [ ] The C6 k grid was moved down to i = -14..6 after imagery-only pilot counts, giving 378 configurations
      against A6's 333.
- [x] ~~The stress figure uses one French validation chip chosen by a fixed rule that reads validation labels,
      in place of the long design's Slovenian train stress set and out-of-distribution row.~~ Superseded
      2026-12-01 by the full-scope build: the Slovenian train stress screen (Tier 4; `scripts/stress_screen.py`,
      `scripts/evaluate_stress.py`) is built. The stress row needs `results/stress/stress_set.json` before the freeze.
- [ ] Span-check and edge-rule outcomes are reported as "span-limited" and "edge-limited" flags and never
      extended. C6 may well be span-limited, because its marker count reaches about 900 at the long design's
      bottom k. (Superseded by ADR 0013 clause 3: one logged grid extension, R23.)
- [x] ~~The H1 verdict on test is the less favourable of two computations (masked and unmasked, chip
      bootstrap), not the long design's four. The block bootstrap is cut.~~ Superseded 2026-12-01 by ADR 0013
      clause 6 (Proposed): four computations (tile and block bootstrap, masked and unmasked); the declared verdict
      is the least favourable of the four; the block bootstrap links chips within a 2,560 m gap.
- [ ] There is one logged test read. A second read needs Fatimah's go, and both outputs are reported. The long
      design allowed two slots.
- [x] ~~The label-blind 85-minute probe cut drops N = 6000 from A6, A1 and A6-LF, in place of the long design's
      12-hour rule that cut N to {3000}.~~ Superseded 2026-12-01 by the full-scope build: the 240-min cost rule is
      used. The probe projects 169.5 min, the cost rule removes nothing, and N = 6000 stays in the core (GATE).
- [ ] The count ratio is defined as (TP + FP_masked)/(TP + FN), pooled and as the per-chip median. This
      departs from the long design's 7.5.4 numerator, which excluded frame-touching predictions even when they
      were TPs.
- [ ] Espindola's 24-D averaging becomes a 6-dim NDVI averaging for A6-LF. C6-LF and C6-LF-Esp were cut, so
      A6-LF had no label-free opponent row. Superseded 2026-12-01: C6-LF and C6-LF-Esp are added (ADR 0013 clause 4).
- [ ] The spec runs to about 548 lines, against the requested "about 500". Trimming further would have dropped
      interface or fixture detail.

### NOT DONE (week-scale build list)

- [ ] `configs/frozen.json` is not written. The build stopped before the freeze.
- [ ] `results/val/` has no `span.json`, `selection.json`, `lf_selection.json`, `boot_idx.npy` or
      `tuples/<arm>.npz`. (The full-scope build writes to `results/val-full/`; none of those files exist yet.)
- [ ] `results/val/tables.md` and `tables.json` (T1-T7) are not written. (The full-scope build's tables are not yet produced.)
- [ ] None of the five figures (`val-sensitivity`, `val-a1-months`, `val-size-bins`, `val-examples`,
      `val-stress`) is made. (The full-scope figure code exists; the figures are not produced yet.)
- [ ] The full sweep over the spec's 265 scored and 281 LF chips has not run. A reduced run covered 255 and 269
      chips, under an unapproved monkeypatched exclusion of the 12 nodata chips. It bypassed the halt rule
      in Section 3, which was not honoured.
- [ ] The spec's Section 2 nodata claim ("all 281 val chips have 0 NaN and 0 exact zeros") is true but
      incomplete. It has not been corrected, pending the ruling above.
- [ ] Worklog entries that the spec requires are missing or late: the grids hash, which Section 10 requires
      before `--probe` (recorded late in the 2026-12-01 entry), the code_sha256 and frozen sha, and the
      day-5 review verdict (Section 12).
- [x] ~~The spec's Section 14 label-touch table has 8 rows; the code's `LABEL_TOUCH` has 9. Neither covers the
      fix engineer's three-mask smoke run or the reviewers' mask reads. Extend both.~~ Superseded 2026-12-01:
      `configs/label_touch.json` holds R01 to R34, including the reviewers' mask reads (R32, R34). The
      `L1` test checks them.
- [ ] Re-sweep under the final code. The resume keys of the existing sweep match none of the current
      `KEY_FILES` (0 of 1,034 files), so the existing counts cannot be verified against the code that
      selects from them. A full re-sweep takes about 52 minutes on 6 workers. It needs Fatimah's go as a
      multi-minute job. `select_params.load_counts` should also check the key. (The old sweep was moved to
      `results/val/sweep_superseded_week` on 2026-12-01; the first full-scope sweep is still to run, condition C7.)
- [x] ~~Spec amendment after the ruling: Sections 2, 3 and 14. This changes `spec_sha256`, and `verify_frozen`
      refuses on any spec change, so the freeze must come after the amendment.~~ Superseded 2026-12-01:
      `docs/design/build-spec-full.md` is the build authority (worklog 2026-12-01); the week spec is no longer the
      authority.
- [x] ~~Chip-set definition in code after the ruling (`select.py` `SCORED_EXCLUDE`, `scored_ids`, `lf_ids`, or
      `features.py`). `select_params.py` and `select_lf.py` still compute 265 and 281. Partly done 2026-12-01:
      `scripts/chipsets.py` computes the image-only chip sets (269 LF, 255 scored, 14 LF-only). Whether the
      selection scripts now read `configs/chipsets.json` has not been re-checked; `configs/chipsets.json` itself is
      not yet written (C2).~~
      Done 2026-12-01: `configs/chipsets.json` is written (sha256 `fcda3478ccc47c60f44aed3ddfd63b3bd204a664c722dd5558b990285433bc9c`).
      LF 269, scored 255, LF-only 14. The full-set check passed (12 chip-rule exclusions). As of 2026-12-01,
      `make_grids_full.py` had not been run. `configs/grids-full.json` is now written (C2).
- [ ] Lead review of the real frozen outputs (spec Section 12, day 5), with its verdict in the worklog.
- [ ] `PIXEL` and `ONE` degenerate-reference scoring over the full chip set has not been timed.
- [x] ~~Deferred by spec Section 13, item 14 (not missing): `predict_test.py`, `evaluate_test.py`,
      `download.py --kind images|masks`, and the P-checks in code.~~ Built 2026-12-01 in the full-scope build
      (`scripts/predict_test.py`, `scripts/evaluate_test.py`, `download.py --kind`). Not run on the test split.

## Rulings the design doc is blocked on (Fatimah's calls)

- [ ] **Strong or weak label-free claim.** Strong: no ground truth touches any parameter.
      Weak: no labelled training, and no test ground truth touches any parameter (validation
      tuning allowed, as ADR 0003 clause 2(a) says). They cannot both stand. ADR 0003 writes the
      weak claim. The 2026-12-01 approvals did not close this.
- [x] ~~**Is the official test split contaminated** by the five reads logged in `worklog.md`,
      and is the proposed remedy (drop three chips, fix the empty-tile policy in advance,
      restrict CSV columns) acceptable?~~ Closed 2026-12-01 by Fatimah's reply ("week scalr /
      aooroved, go ahead"), read by the project lead as approving the chip-drop remedy. FR_52612,
      FR_10130, FR_39382 and SI_1696 are excluded in code (ADR 0003 Amendment; ADR 0008). Open to overrule.
- [x] ~~**Go-ahead for the separability check** — download French validation chips and measure
      whether adjacent ground-truth parcels have different six-month trajectories. This is
      the go/no-go gate for the whole method.~~ Closed: the gate ran on the 281 French validation chips
      (verdict GO-WITH-CAVEATS, caveat C1). The Phase 0 spec was approved after the fact on 2026-12-01
      (worklog top entry; ADR 0008).
- [x] ~~**Deadline** (also listed below) — it decides how many of the 13+ proposed method arms
      survive.~~ Closed 2026-12-01: Fatimah chose week-scale ("week scalr"). ADR 0008 and
      `docs/design/build-spec-week.md` Section 13 list the arms that survive. Later on 2026-12-01 the week cap was
      lifted (worklog, "Week cap removed"), and the full-scope build replaces that arm list.

## Dataset facts — closed by the research sweep

- [x] **Months:** six monthly composites, March-August 2019. (One benchmark table says 12;
      the downloaded chip has six. Re-check on first real download.)
- [x] **Bands:** B2, B3, B4, B8 + NDVI, float32, 10 m, 256 x 256 px, EPSG:3035. Bands are
      reflectance x 10000; the shipped NDVI is not the NDVI of the shipped bands.
- [x] **Mask layers:** extent, boundary and field-ID bands in one small raster. These are
      labels: evaluation only. Band order is verified in one file and called inferred in
      another — repeat the check on first download.
- [x] **Vector ground truth:** a 1.8 GB GeoPackage with no crop code. Not needed; the
      field-ID band carries instance ground truth.
- [x] **Country subsets:** Austria is largest (2,091 chips), France second (2,078). ADR 0002's
      "largest and cleanest" is not supported as written.
- [x] **Specified metric set:** there is none, and no evaluation code. ADR 0005 must name an
      external set.
- [x] **Size and licence:** CC BY 4.0. Fetch chip by chip; France val + test is 580 chips,
      about 4.3 GiB. Never download the zips. (Conflicts with the "unverified" licence note in the
      full-scope CALLS list; see Facts to verify above.)
- [x] **Official split:** yes — train 5,319 / val 1,140 / test 1,139, random.
- [ ] **Sentinel-1 component** — not established by the sweep.
- [ ] **Copernicus acknowledgement wording** for figures in a public repo — terms page did
      not load.

## Proposals waiting on a decision

- [x] ~~**Frame the method against the CSE-845 syllabus.**~~ Decided 2026-12-01 by ADR 0007:
      yes, and made rigorous rather than decorative. Original note kept for the detail: The course covers PCA, K-means and
      hierarchical clustering, and the project slot is a "Lab/Capstone Project in
      Unsupervised Learning". The planned method maps onto that almost exactly: SLIC is
      spatially constrained k-means; RAG merging is agglomerative hierarchical clustering
      with an adjacency constraint; PCA can compress the temporal stack before clustering.
      Saying this out loud in the write-up turns a computer-vision pipeline into a direct
      demonstration of the syllabus.
- [x] ~~**A plain K-means / GMM baseline on the temporal stack**, with no spatial constraint,
      as a second weak baseline alongside the single-date edge baseline. Cheap, and it makes
      the "spatial constraint is what matters" point measurable rather than asserted.~~ Closed 2026-12-01 by the
      scikit-learn ruling: the KM and GMM arms, with KM-LF and GMM-LF, are in the build (ADR 0013 clause 4;
      `docs/design/build-spec-full.md`).
- [x] ~~Whether the Django demo gets a real endpoint (run-on-tile, or per-parcel metric
      lookup) or only serves a static GeoJSON (noted as a risk in ADR 0001).~~ Closed 2026-12-01 by the demo
      ruling: the demo is precomputed. The offline export writes files, Django loads a hashed manifest, and no image
      processing happens in a request (`docs/design/build-spec-full.md` Section 14; `webapp/README.md`).

## Fatimah's calls

- [x] ~~**Thesis scope and supervisor constraints**~~ — answered 2026-12-01: *"Forget thesis
      part for now, its not important to you"*. The thesis is not a driver of any decision
      here. See the Amendment in ADR 0007: two audiences, course project + portfolio.

- [x] ~~**Who is the audience and what is the setting**~~ — answered 2026-12-01: all three
      equally — CSE-845 course project, job portfolio piece, and a first step toward a
      thesis on field boundaries. Written up as **ADR 0007**, including the priority order
      when the three conflict.
- [ ] **Whose submission is this** — who presents it? That changes who the write-up is pitched at and who runs the demo.
- [x] ~~**Deadline**, and roughly how many working days are available. ADR 0004's phase
      budget (40% on evaluation) only makes sense against a real deadline.~~ Closed 2026-12-01: week-scale
      scope, about five working days for one engineer (ADR 0008; build spec Section 12). The week cap itself was
      lifted later on 2026-12-01 (worklog, "Week cap removed"), so no deadline now binds the build.
- [ ] **Disk and machine limits** for `data/raw/` — how much can be downloaded. (Disk was about 94% full, with about
      28 GB free, when the full-scope build began.)
- [ ] **Deliverables:** report, slides, live demo, code repo — which of these are actually
      required, and in what format.
- [ ] Should this become a **git repo**? A decision log benefits from history. Not done
      unasked.
