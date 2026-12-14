# Adversarial review: extension design (Austria, Punjab, France coverage) and ADR 0014

**Date:** 2026-12-04. **Under review:** `docs/design/extension-AT-PK-design.md` ("the design", cited
as D:line) and `docs/decisions/0014-austria-transfer-and-local-tuning-punjab-unscored-tiles.md`
("ADR"). **Checked against:** the project instructions file at the root, `docs/design/build-spec-full.md` (BS), ADRs 0003 and
0010-0013, `configs/frozen_v3.json`, `configs/label_touch.json`, every `src/fieldseg/*.py` and
`scripts/*.py` named below (read, not taken from the design), `docs/worklog.md` up to "Seal,
decisions and new direction, 2026-12-03", `results/test/read_1/READINGS.md`, `results/stress/`,
`docs/course-requirements.md`, research note 01.

**Not opened:** any mask, `data/raw/*/masks`, the sealed folder, `results/dryrun/`, `/tmp/drv_*`,
the floors-check log, `/tmp/g5_*.out`, `/tmp/g6_select.log`. Nothing was downloaded, swept or
edited. Two measurements were made: `df`/`free`, and one timing of scikit-learn pixel-level Ward on
a **synthetic** 256 x 256 x 6 array (no project data; N2).

## Verdict: READY-WITH-FIXES

The approach is sound: one Austrian read scoring both freezes on the same chips, new code outside
the hashed globs, Austrian gate lines in their own ledger, and fixed sentences written before any
Austrian score. The code facts the design relies on are almost all true (Section V). What is not
yet right is in the rules. Some guarantees are claimed as enforced by code but are only procedural.
The test-informed variant has an exit that opens after a score exists. And Section 6 still leaves
judgement calls of exactly the kind that produced French open issues (a), (b) and (d).

**How to read the labels.**
- **BLOCKER:** the design and the ADR must be amended before the `PREREG` line is hashed. Nothing
  is built before then.
- **FIX:** must land before the stage named in the item. A FIX that changes Section 6 text also
  lands before `PREREG`.
- **NOTE:** a fact or a risk to record. No change is required.

| # | Title | Kind |
|---|---|---|
| B1 | A6-px can be dropped after its French validation score exists | BLOCKER |
| B2 | "Before any AT test mask" is not enforced: open French gate, no pre-started check, no post-read guard | BLOCKER |
| B3 | Nothing binds the hashed predictions to the freezes named in the GO line | BLOCKER |
| B4 | The rehearsal cannot exercise any of the new statistics; the review line misses the guard code | BLOCKER |
| B5 | Section 6 still leaves five post-read judgement calls | BLOCKER |
| F1 | "No transfer score is ever computed on AT validation" is false | FIX |
| F2 | "French test demo layers were built" is false | FIX |
| F3 | R37 understates which French test numbers were read | FIX |
| F4 | "A6-px development" on French validation contradicts Section 7.1 | FIX |
| F5 | A read that starts and then aborts before any mask byte has no rule | FIX |
| F6 | AT-T1 tests the French path, not the Austrian one; the schema has no load-guard field | FIX |
| F7 | a6px.py must write nothing under `results/at/val/`; C6x values must be fixed absolutely | FIX |
| F8 | "What local tuning bought" is the headline question but has no sentence and no rule | FIX |
| F9 | The INDISTINGUISHABLE sentence prints a CI that can exclude 0 | FIX |
| F10 | Amendments are allowed after the Austrian validation masks are read | FIX |
| F11 | The audit hook's reach is overstated | FIX |
| F12 | Punjab: caption, compositing deviations, file formats, tile geometry, seeds | FIX |
| F13 | Coverage figure: mixed sets, an unneeded label touch, an unsourced "random sample" | FIX |
| F14 | ADR 0014 wording that follows from F1, B3 and the Austrian field-size figure | FIX |
| F15 | Course: the single ZIP is not planned | FIX |
| N1-N8 | Notes | NOTE |

---

## V. Verified true (the design's code claims that hold)

**V1. `verify_frozen(frozen_v3)` survives `atpk/` and `configs/at/`.**
- `select.code_relpaths` globs only `src/fieldseg/*.py`, `scripts/*.py` and six named config and
  requirements files (select.py:214-225).
- `verify_frozen` refuses on a file in those globs that the freeze does not list
  (frozen_run.py:88-89). A top-level `atpk/` and a `configs/at/` subdirectory are outside both.
- frozen_v3 lists 40 code files, of which 34 are `.py` (checked by loading the JSON).

**V2. The AT freeze cannot be mistaken for a French refreeze.**
- `current_freeze` matches `^frozen(?:_v(\d+))?\.json$` on files in the cfg directory only
  (protocol.py:26, 172-178).
- The `configs/at/` directory and `a6px_frozen.json` do not match. A `configs/frozen_v4.json`
  would match and would become France's current freeze, so the design is right to forbid it
  (D:303-305).

**V3. The ledger prefixes do not collide.**
- `worklog_lines` and `recorded_freeze_hashes` test `startswith` on whole lines
  (protocol.py:96-100, 159-163).
- A line beginning `- AT ledger:` can match neither `EXT_PREFIX` nor `FROZEN `. `GO AT-…` cannot
  match `GO_PREFIX` (protocol.py:18-19), and `AT-TEST-SCRIPTS …` cannot match
  `protocol.REVIEW_PREFIX` (protocol.py:21).

**V4. The five reused scripts do run against `--cfg-root configs/at`.**
- `add_path_args` / `paths_from` (protocol.py:85-93) feed every path.
- `sweep_val.py` reads `P.cfg/grids-full.json` and `P.cfg/chipsets.json` (411-420) and writes
  under `P.out`.
- `select_params.py` writes `P.cfg/frozen.json` (149). With no `--stress-set` it records the
  stress row as not built (286-287).
- `extend_grids.py` writes `P.cfg/grids-full-ext.json` (88-89).
- `evaluate_val.py` defaults to `P.cfg/frozen.json` (71). Its loaders use `P.img`/`P.msk`
  (evaluate_val.py:29-40), which take the country from `fid[:2]` (protocol.py:72-76). It has no
  French waiver: the only one, `SCORED_EXCLUDE`, lives in `select.py:18` and is used only by
  `scripts/chipsets.py:53` and `select.scored_ids`.
- The French row ids are hard-coded as the design says: R21 (sweep_val.py:457,
  select_params.py:120), R23 (sweep_val.py:445, extend_grids.py:104), R25 (evaluate_val.py:72).
- `cost.n_scored` and `cost.n_lf_only` are read by the probe projection (sweep_val.py:323, 328) and
  the extension cap (extend_grids.py:131-133). `build_grids_full` hard-codes 255 and 14
  (select.py:405-406), so `at_grids.py` must change exactly those two numbers, as designed.

**V5. The French test gate is open for every country.**
- `download.py --split test` calls `test_preconditions(root, "test")` with no country
  (download.py:371-378).
- P1, P2 and P4 test only that worklog lines exist (protocol.py:203-221). They do (worklog
  lines 71, 73, 75). P3 and P5 hold on frozen_v3 (worklog line 66; `results/rehearsal/check.json`
  has `exact: true` and frozen_v3's sha256).

**V6. The 20 GB floor still bites at today's disk.**
- The floor is `MIN_FREE_BYTES_DEFAULT = 20 * 10**9` (download.py:41), with no CLI override
  (download.py:397). The projection uses `EXPECTED_IMAGE_BYTES` and 250 kB per mask
  (download.py:319-333).
- Today: 24,731,115,520 B free (`df`). After AT val (2.40 GB images, 0.08 GB projected masks)
  and about 0.3 GB of sweep and val outputs, about 21.9 GB is free.
- 319 test images (2.515 GB) then project to about 19.4 GB, below 20 GB. The design's conclusion
  (D:795-800) holds.

**V7. The other France-specific claims hold.**
- `scripts/chipsets.py` hard-codes the 12 exclusions and asserts 269/255/14
  (chipsets.py:26-27, 91-92).
- `predict_test.py` hard-codes `country="FR"` and `results/test` (predict_test.py:69-77).
- `evaluate_test.py` is French-only (D:114).
- The URL list holds AT train 1,467, val 305, test 319 (split column counted).

**V8. Every quoted French number matches its source.**
- READINGS lines 28, 115-117, 288, 390 and 395-396.
- `results/stress/tables.md` lines 7 and 10.
- frozen_v3's A6, A1 and C6 entries.

---

## BLOCKERS

### B1. A6-px can be dropped after its French validation score exists
**Evidence.**
- The allowed drops are the 30 s probe guard, "a failed A6-px test" and "a crash in
  `atpk/a6px.py`". Each only has to be recorded "before the AT val selection of step 2 runs"
  (D:746-752, D:584-588; ADR Decision 6).
- Step 1, the French validation selection (R42), comes first and produces A6-px French-val F1
  (D:737-741).
- So after seeing that number, beside A6's and C6's French-val numbers, which are already known
  (frozen_v3 `val_F1_masked_chosen`), someone can declare a crash or a failed test and drop the
  variant. That shrinks m from 9 to 6 and loosens Holm for every A6 contrast (D:583-590).
- The probe guard is also timed after R42, on AT chips. Wall time is not a fixed property: load
  on the machine changes it.
- Measured on a synthetic array: `ward_tree` with 4-connectivity on 65,536 pixels took 2.2 s and
  219 MB peak RSS. The 30 s guard is therefore inert. The only live exits are the two
  discretionary ones.
- A6-px is the declared test-informed variant (R37), so an exit that opens after a score exists
  is the wrong place for discretion.

**Required rule (replace D:723-724 and D:746-752; mirror in AP6, D:264-266, and ADR Decision 6).**
> "A6-px may be dropped only for the probe guard: the mean serial time of `atpk/a6px.py` on the
> first 6 AT LF chips (`OMP_NUM_THREADS=1`, no other heavy job, `free -g` ≥ 4 GB), measured at
> Stage E1 together with the main probe and before any A6-px score of any kind exists, is over
> 30 s. A failing A6-px test or a crash is a defect to fix before R42 starts. Once the first
> A6-px French validation score exists, A6-px is frozen and named in `GO AT-test-read`, whatever
> happens. Any code fix after that point is a 10.5a-style evaluation fix with parameters
> byte-identical, or the read waits for Fatimah's written ruling."

### B2. "Before any AT test mask is downloaded" is not enforced: open French gate, no pre-started check, no post-read guard
**Evidence.**
1. **The French gate admits Austria.** `download.py --country AT --split test --kind masks`
   passes today (V5). The design calls the rule "procedural" (D:269-272; ADR Negative). Yet every
   test-split `select` leaves a line, with argv and reason, in `docs/test-split-access.log`
   (manifest.py:213-226). Code can therefore *detect* a breach, even if it cannot prevent one.
2. **`at_read.py` has no "no mask yet" check.** Only `at_predict.py` checks by name that no AT
   test mask exists (D:167-168). `at_read.py`'s refusals (D:182-185) omit it.
   - If masks arrive between prediction and read (a stray CLI call, a resumed `.part`),
     `download_chips` counts them as "already present" (download.py:216-223).
   - The read would then start on masks that may already have been opened.
3. **Nothing guards after the read.** The audit hook blocks AT test masks only *before* the
   started line (D:224-226). After `completed`, any atpk process may open them, and the masks
   stay in `data/raw/ai4boundaries/masks/AT/`.
   - France needed a custody step on 2026-12-03 for exactly this reason (worklog line 95).
4. **Size queries leak labels.** The size of an empty mask (2,311 B, research note 01:92) is label
   information, and R04 was exactly such a census. The design does not forbid HEAD or size
   requests on AT test mask URLs before the started line.

**Required rules (add to Sections 2.3, 2.4 and 2.5; mirror in ADR Decision 3).**
> "AP7. `at_download.py`, `at_predict.py` and `at_read.py` refuse unless the lines of
> `docs/test-split-access.log` with country `AT` and split `test` are exactly the ones atpk is
> allowed to write. The log's fields are utc, country, split, n, limit, argv and reason
> (manifest.py:214-222), so the rule uses only those:
> - no such line is older than the `GO AT-test-read` line, because the test-image download itself
>   needs AP1;
> - after GO, there is at most one line whose argv names `atpk/at_download.py`, at most one naming
>   `atpk/at_predict.py` (only if it re-selects), and at most one naming `atpk/at_read.py` per
>   permitted read;
> - each line's reason begins `atpk:`.
> Any other AT test line is a refusal and is reported to Fatimah."

> "Before writing its started line, `at_read.py` checks by name (`os.path.exists`, nothing opened
> or listed) that no AT test mask and no `.part` file exists for any predicted id, and refuses
> otherwise. No HEAD request, size query or listing of any AT test mask URL or directory is made
> before the started line."

> "After the completed line, the audit hook refuses every AT test mask, except in `at_read.py
> --read 2` under a `GO AT-test-read-2` line. The AT test masks are then sealed outside the
> project with the 2026-12-03 French procedure (copy, verify the checksums, remove), at Fatimah's
> word. `results/at/test/read_1/ref_rasters/` is sealed the same way once R46 has run."

### B3. Nothing binds the hashed predictions to the freezes named in the GO line
**Evidence.**
- `h_pred` covers the prediction files (D:174-177; `frozen_run.write_manifest`,
  frozen_run.py:235-242).
- `predict_split`'s `chips.json` records the arm names but no freeze hash (frozen_run.py:263-266).
- The started record stores `frozen_T_sha256` / `frozen_L_sha256` taken from disk at read time
  (D:186-187), not the freezes that made the predictions.
- So the central guarantee, that both freezes were hashed before any AT test mask, holds for the
  *files on disk*. It is not shown to hold for *the predictions scored*. Predictions made from an
  earlier draft of `configs/at/frozen.json` would pass.

**Required rule (add to D:170-177 and D:181-183).**
> "`at_predict.py` writes `predictions/freezes.json` = {"T": <sha256 of the freeze file it
> loaded>, "L": …, "X": … | null, "atpk_pins": …} before `MANIFEST.sha256`, so it is covered by
> h_pred. `at_read.py` refuses unless those hashes equal the files on disk and the hashes in the
> `GO AT-test-read` line. Each freeze directory's (`T/`, `L/`, `X/`) chips.json `arms` must equal
> the arm list of the freeze it names. `predict_split` writes one chips.json per output directory
> (frozen_run.py:263-266). X cannot go through `segment_frozen`, which raises on an unknown arm
> (frozen_run.py:181), so `a6px.py` writes the equivalent chips.json for `X/`."

### B4. The rehearsal cannot exercise any of the new statistics; the review line misses the guard code
**Evidence.**
- The decision machinery of Section 6 is new code. `aggregate._ci` hard-codes the 2.5 and 97.5
  percentiles (aggregate.py:85). `contrasts.h1_four` builds its outcomes on those 95% bounds
  (contrasts.py:144-163). `holm_rows` hard-codes the three-contrast family and tile-only Holm
  (contrasts.py:13-15, 183-199).
- So the 97.5% primaries, Holm over 6 or 9 in four computations, the baseline rule and the ranked
  reading table will all live in `at_tables.py`.
- AP4's bitwise comparison with `evaluate_val` (D:493-499) covers only keys that `evaluate_val`
  also computes (`report.comparable_keys`). It never touches that new code. The cross-freeze
  identity check (D:500-501) covers deltas only.
- These are exactly the parts that needed judgement in France: READINGS open issues (a), (b), (d).
- Separately, AP3's review line hashes only `at_predict.py`, `at_read.py` and `at_tables.py`
  (D:257-258). The guarantee that nothing opens before the started line actually lives in
  `common.py` (hook, prefixes), `at_protocol.py` (AP1-AP7) and `at_download.py`.

**Required rules (add to Section 5.6 and AP3/AP4).**
> "(a) `at_read.py --rehearse-val` emits the full Section 6 structure (primaries at 97.5%, S-AT
> with Holm per computation, reading rows, baseline outcomes, the fixed sentences with their slots
> filled), with every declared outcome replaced by `null` and the heading 'validation: selection
> numbers; no verdict'. It runs in two ways only: on French validation with L := T (frozen_v3 in
> both slots), and on AT validation with T := L (the AT freeze in both slots). Neither computes a
> frozen_v3 score on any AT chip (F1). The independent reviewer reads both outputs.
> (b) Under L := T on French validation, contrasts 4-6 equal contrasts 1-3 bitwise, and H-L equals
> H-T bitwise.
> (c) AT-T5 gains a fixture whose 95% CI excludes 0 and whose 97.5% CI does not. The primary must
> be NULL there. This catches any reuse of `h1_four` for the verdict.
> (d) The `AT-TEST-SCRIPTS reviewed` line carries the sha256 of `common.py`, `at_protocol.py`,
> `at_download.py`, `at_predict.py`, `at_read.py` and `at_tables.py`, and each script checks the
> line for all six."

### B5. Section 6 still leaves five post-read judgement calls
Each item below is a place where, as written, two readers could legitimately declare different
outcomes from the same `tables.json`.

1. **The quoted computation.**
   - The text says "x and the CI are those of the computation that set the verdict … Ties for the
     quoted Δ: computation 1" (D:548, 554-555).
   - If computation 1 did not set the verdict (say masked-tile is SUPPORTED and unmasked-block
     sets NULL), "computation 1" quotes a computation that disagrees with the verdict.
   - The INDISTINGUISHABLE and LOSES sentences ("least favourable computation: <c>",
     "<computation>", D:637-641) have no tie rule at all.
   - **Rule:** "The quoted computation is the lowest-numbered computation whose outcome equals the
     declared one. This applies to H-T, H-L, the reading table and the baseline outcome."
2. **"The masked verdicts (1, 3)".**
   - This phrase (D:549-550) is undefined when 1 and 3 differ. The "depends on" rules
     (D:617-619, 629-630) say "or" when both conditions can hold.
   - **Rule:** "masked verdict = the least favourable of computations 1 and 3; unmasked = the least
     favourable of 2 and 4; tile = 1 and 2; block = 3 and 4. Every 'depends on …' sentence whose
     condition holds is printed; both may be."
3. **Contrast 9 (A6-px^L − A6^L) and "A6-px improved A6".**
   - These have no rule and no sentence (D:578-580, 648-652). That is the one claim A6-px exists
     to test.
   - **Rule:** use the same pattern as the baseline. **IMPROVES** iff contrast 9 excludes 0
     after Holm with Δ > 0 in all four computations; **WORSE** iff it does so with Δ < 0 in any
     one; otherwise **INDISTINGUISHABLE**.
   - Fixed sentences: "On Austrian test chips, A6-px (pixel-level Ward, designed after the French
     test read) delineated fields better than A6 with parameters selected on Austrian validation,
     in all four computations after Holm correction over <m> contrasts (masked ΔF1 = <x> [<a>,
     <b>]; unmasked <y> [<c>, <d>])." / "… A6-px and A6 were not distinguishable after Holm
     correction (…). This does not mean they are equal." / "… A6 delineated fields better than
     A6-px (…)."
4. **Freeze-shopping on the baseline claim.**
   - "A6 beats the baseline" may be written if the outcome "for L (or for T, said as such)" is
     BEATS (D:648-649). A poster could then quote T's BEATS and leave out L's LOSES.
   - **Rule:** "Whenever a baseline sentence is printed for one freeze, the other freeze's declared
     baseline sentence is printed beside it, in the same font and panel."
5. **A REVERSED primary ranks above a NULL one in the reading table.**
   - R4 needs the primary "declared NULL" (D:610). With a REVERSED primary and both secondaries not
     excluding 0, the pattern falls to R5, which ranks *above* R4 (D:614). A worse primary would
     then yield a more favourable reading.
   - "The freeze's primary" is also not said to be the declared verdict rather than the
     per-computation one.
   - **Rule:** "R4 applies when the freeze's **declared** primary verdict is NULL or REVERSED and
     both A6 − Amean and Amean − A1 do not exclude 0; with REVERSED, the REVERSED primary sentence
     is printed with it."

---

## FIXES

### F1. "No transfer score is ever computed on AT validation" is false (lands before PREREG)
**Evidence.**
- `select_params.py` stores the full F1 vector over every configuration in `selection.json`
  (`sel_to_json`, select_params.py:72-77). The French `results/val-full/selection.json` has an
  `F1` list per arm.
- The AT base grids are the French base grids (D:451-453). So the AT `selection.json` will
  contain the AT-val F1 of frozen_v3's A1 (month 4, N 3000, m0 0.16, τ 0.4642) and Amean (N 3000,
  m0 0.16, τ 0.2154). It will also contain A6^T's if the AT extension adds N 12000.
- C6-LF is fixed constants in both freezes (select_params.py:247), and A6-LF and others may
  coincide. `evaluate_val` on AT val (R44) therefore literally scores those transfer
  configurations.
- The claims at D:34, D:139-142, D:483 and ADR Decision 1 are false as worded.

**Replacement wording (D:34 and ADR Decision 1).**
> "No frozen_v3 configuration's AT-validation score is extracted, printed, compared or used. The
> AT sweep files and `selection.json` necessarily contain the AT-validation F1 of every frozen_v3
> configuration that lies in the AT grid (at least A1^T and Amean^T), and the AT `evaluate_val`
> tables contain the arms whose parameters coincide in both freezes (at least C6-LF). These are
> selection numbers. No script, table or person indexes them at a frozen_v3 configuration, and the
> val-test drop has no T row."

### F2. "French test demo layers were built" is false (lands before PREREG)
**Evidence.**
- D:805-807 says the French test images cannot be freed because "the French test demo layers were
  built from them".
- `data/processed/demo/` holds only `synthetic`, `val` and `val-frozen-v2`. The webapp database
  lists the runs `synthetic-0001`, `val-db33b62a143b` and `val-5582f6e8ad5e` only. R30 (the test
  demo export) was never run.
- The read-1 reference rasters it needs are now sealed (worklog line 95). So the demo has **no**
  French test layer, and one cannot be built without unsealing.

**Replacement wording (D:805-807).**
> "No French test demo layer exists: R30 was planned but never run, and its input (read-1
> `ref_rasters`) is now sealed. Building one is Fatimah's decision (unseal for a display-only R30
> export, or show French test results as tables only). The French test images are kept because
> any such rebuild would need them."

Add this as Decision 17 in Section 13.

### F3. R37 understates which French test numbers were read (lands before PREREG; Fatimah appends the row)
**Evidence.**
- R37 (D:1200) says the decision was taken after reading "A6 − C6 masked −0.0210, unmasked
  +0.0186", and that "no grid, parameter, rule or hypothesis … was set from any other test
  number".
- The design itself quotes A6's French test US 0.805, XS recall 0.0197 and count ratio 0.587
  (D:73, D:1000-1001). A6-px (no SLIC, pixel-level merges) answers exactly that
  under-segmentation.
- The assurance cannot be verified and should not be given.

**Replacement R37 `what`.**
> "decision to add Austria and to propose one A6 variant (A6-px with matched C6x), taken after
> reading the full French read-1 READINGS, including A6 − C6 (masked −0.0210, unmasked +0.0186),
> A6's under-segmentation (US 0.805, count ratio 0.587) and its XS recall (0.0197)"

Change `used_for` to "scope of the extension; the A6-px proposal and its direction".

### F4. "A6-px development" on French validation contradicts Section 7.1 (lands before PREREG)
D:129 lists "A6-px development if Decision 7 allows it" as a use of French validation. Section 7.1
fixes the algorithm before any score (D:706).

**Replace** with: "A6-px τ selection only (R42). The algorithm of Section 7.1 does not change
after any A6-px score."

### F5. A read that starts and then aborts before any mask byte has no rule (lands before PREREG)
**Evidence.**
- `at_read.py` writes its started line and then calls `download_chips(kind="masks",
  min_free_bytes=15e9)` (D:186-190).
- `download_chips` can abort on the projection before fetching anything (download.py:327-333),
  or partway through on the per-file check (download.py:231-237). A network failure is also
  possible.
- BS 12.3.3 counts an invocation that "downloads or opens" a mask as the read. A started record
  with nothing downloaded fits neither "read" nor "not a read", and `--read 2` is reserved for "a
  proven bug or a crash" (D:203-204).

**Rule.**
> "Before its started line, `at_read.py` runs `download_chips`' own projection (free bytes −
> n_missing × 250,000) against the floor, and refuses (exit 2, no started line) below floor +
> 1 GB. A started read is void only if `download_chips` stopped at its projection check before
> making any request. Its report must show `aborted: true`, `n_downloaded == 0`, `n_failed == 0`,
> an empty `failures` list, `n_already_present == 0`, and every file counted in
> `n_skipped_aborted` (download.py:327-333). A void read is logged as `status: "void"` with the
> reason, and a re-run is read 1 again after a worklog line `AT-test-read void (<reason>)`. Every
> other started read counts, including a network failure or a per-file abort, because
> `download_chips` deletes a `.part` that fails verification (download.py:246-249) and counts only
> verified files (download.py:252-253). Absence on disk therefore does not prove that no byte
> arrived. A re-run of a counted read is read 2 under `GO AT-test-read-2`."

### F6. AT-T1 tests the French path, not the Austrian one; the schema has no load-guard field (lands before Stage B)
**Evidence.**
- AT-T1 runs `at_chipsets.py` on French inputs "applying `SCORED_EXCLUDE`" with
  `mask_preflight_v2.json` (D:376-378).
- The Austrian path takes empties and guard failures from `io.load_mask` guards instead (D:352).
  So AT-T1 never exercises the Austrian half.
- The French schema has `chip_rule_exclusions`, `empty_lf` and `guard_failed`, but no field for
  **image load-guard** exclusions (chipsets.py:55-56). Yet D:425-426 makes those exclusions, not
  halts.

**Fix.**
- Add AT-T1b on synthetic masks: an empty mask, an M6 failure and a misaligned mask must land in
  `empty_lf`, `guard_failed` and `guard_failed` respectively.
- Add a key `load_guard_exclusions: {id: reason}` to the AT schema. `select.load_chipsets` is a
  plain `json.loads` (select.py:365-367), so the reused scripts ignore it.

### F7. a6px.py must write nothing under `results/at/val/`; C6x values must be fixed absolutely (lands before Stage B)
**Evidence.**
- `verify_frozen` with `out_root` pins every `sweep/*.nc` and the `sweep/LF` tree
  (frozen_run.py:37-43, 107-116).
- An A6-px or C6x file written into `results/at/val/sweep/` after the AT freeze would break AP2.
- C6x is defined as "one further step" beyond the French edges (D:730-732). If C6^L does not sit
  on those edges, "further" is ambiguous.

**Rule.**
> "`atpk/a6px.py` writes only under `results/fr-a6px/` and `results/at/a6px/`. C6x's grid is C6^L's
> effective grid with σ_c ∪ {0.25} and q_hi ∪ {0.75} (low threshold q_hi − 0.10), whatever C6^L
> chose. Its budget note states the configuration counts of A6-px and C6x."

### F8. "What local tuning bought" is the headline question but has no sentence and no rule (lands before PREREG)
**Evidence.**
- Poster panel 2, "Does it travel?" (D:1073-1074), shows X^L − X^T for A6 and C6. These are
  descriptive 95% CIs with no correction and no fixed sentence (D:658-662). That invites
  "local tuning improved A6" from an uncorrected CI.
- When L chose the same parameters as T for an arm, the row is identically 0. The design handles
  this only for C6-LF (D:660-662).

**Rule.**
> "Each X^L − X^T row carries 'descriptive, no multiplicity correction' and the only allowed
> sentence: 'Local re-selection on Austrian validation changed F1(<X>) by <x> [<a>, <b>] (95%
> paired CI, descriptive)'. No sentence says local tuning 'improved' or 'helped'. When X^L's
> parameters equal X^T's, the row prints 'same parameters selected; identical predictions' and no
> CI."

Alternatively, Fatimah may promote A6^L − A6^T into S-AT, making m 7 or 10. Either choice must be
made before `PREREG`.

### F9. The INDISTINGUISHABLE sentence prints a CI that can exclude 0 (lands before PREREG)
**Evidence.**
- The sentence prints "ΔF1 = <x> [<a>, <b>]" next to "adjusted p" (D:637-639). It does not say
  which CI. The BEATS and LOSES sentences say 95%.
- When the raw p is under 0.05 but the Holm-adjusted p is not, the 95% CI excludes 0 beside "not
  distinguishable". In France, readers stumbled on exactly this kind of juxtaposition.

**Rule.** "The INDISTINGUISHABLE sentence prints the 1 − 0.05/m percentile CI, labelled
'<100(1 − 0.05/m)>% CI', and the adjusted p."

### F10. Amendments are allowed after the Austrian validation masks are read (lands before PREREG)
**Evidence.**
- `PREREG` comes before the first AT val mask download, but an amendment file stays allowed until
  "the AT sweep starts" (D:277-280; ADR Decision 4).
- Between those points, R38 reveals the empty count and the guard failures, which are
  label-derived.

**Rule.** "No amendment after the first AT validation mask download. Before it, an amendment is a
new file with its own `PREREG` line and lists every label-derived fact seen since the previous
`PREREG`."

### F11. The audit hook's reach is overstated (lands before Stage B)
**Evidence.**
- `sys.addaudithook` sees Python-level `open` only (protocol.py:313-326). `h5py` and GDAL
  (rasterio) open files in C, so the guard wraps `h5py.File` separately (protocol.py:327-342).
- The hook is not inherited by `subprocess` children. The five reused French scripts run as
  subprocesses of `at_run.py` (D:354), and anyone can also run them directly.
- Masks are read with `tifffile` (io.py:203), so Python `open` does see them.

**Wording for D:215.**
> "The hook covers Python-level `open` in atpk processes and their forked workers only. It does
> not cover `subprocess` children (the reused French scripts) or C-level opens (h5py, GDAL). No
> atpk code opens a mask with rasterio. The reused scripts are protected by their own chip lists
> and by AP7."

### F12. Punjab: caption, compositing deviations, file formats, tile geometry, seeds (lands before Stage G)
1. **The caption asserts an unmeasured outcome.** "segments usually group several fields"
   (D:1011) is a prediction. D:943-946 says that A6 may *over*-segment on composites with a
   different noise level.
   - **Replace the last sentence:** "The killa (0.405 ha, about 40 pixels) is below the parcel size
     the method resolved in France (2% of parcels under 0.5 ha recalled, France test) and in the
     Slovenian stress chips (1%). The merge threshold's scale on these composites is not
     validated. Segments may group several fields or split one; nothing here measures which."
2. **A deviation is missing.** AI4Boundaries resampled to EPSG:3035 with an unknown kernel
   (research note 01:83). The design keeps the native grid with no resampling (D:892). That is a real
   difference in smoothness, and it is not listed. **Add D4:** "no reprojection or resampling; the
   AI4Boundaries composites were resampled with an unknown kernel, so these composites can be
   sharper."
3. **Offset handling.** The design keys the offset rule on baseline ≥ 04.00 or "a reprocessed
   collection with an offset property" (D:883-884), and names neither. Nothing in the repository
   verifies the Earth Search facts, so make them pilot checks (D:869-870):
   - find out which property, if any, records whether the +1000 offset was already removed (a
     name like `earthsearch:boa_offset_applied` is the one to look for), and name it in the rule;
   - find out which collection actually holds 2019 items for the chosen MGRS tiles (for example
     `sentinel-2-l2a` or a reprocessed collection-1 variant), and fix that one collection in
     `tile_rule.json` before the other five tiles are fetched;
   - log `s2:processing_baseline` and the offset property per item.
4. **File formats.** No shapefile reader is pinned: the lock has `shapely`, `pyproj` and
   `rasterio`, but no fiona, geopandas or pyshp (requirements.txt).
   - Name **GeoJSON** for geoBoundaries ADM2 and for the Natural Earth outline.
   - Clip France to the metropolitan extent: Natural Earth's France polygon includes overseas
     départements.
5. **Tile geometry source.** The tile rule needs MGRS tile footprints and upper-left corners
   (D:958-961), and does not say where they come from. **Specify:** "from the STAC items'
   `proj:epsg` and `proj:transform` of each candidate tile (image metadata only)".
6. **The draw is underdetermined.** Specify the sampling CRS (EPSG:4326 bounding box) and the draw
   order, e.g. `rng.uniform(size=2)` per point giving (lon, lat). Then PK-T3 pins a real sequence.
7. **Seeds overlap.** The Punjab seeds 20261203-20261205 (D:956) collide with the reduced-chip
   seeds 20261203/20261204 (D:817). This is harmless, but rename (for example 20261301 + d) so no
   seed has two meanings.

### F13. Coverage figure: mixed sets, an unneeded label touch, an unsourced "random sample" (lands before Stage C)
**Evidence.**
- The figure mixes the image-only validation LF set (269, which includes 13 empty-mask chips and
  FR_16124, none of them scored) with the label-filtered scored test set (269). R47 is a test
  label touch for a figure (D:1029-1035, D:1210).
- The caption calls the tiles "the AI4Boundaries sampling design's random sample" (D:1047). The
  sources support a random *split* (research note 01:89-90), not a random *sample of cells*.

**Fix.**
- Use the image-only set on both sides: the 269 validation LF chips plus the 282 test chips in
  `results/test/predictions/chips.json` `predicted` (centres from images).
- That is 551 tiles: 551 × 6.5536 = 3,611.0 km², 1.35% of 267,000 km², "at most 1.4%".
- No exclusion list is read, so R47 is dropped.
- **Caption:** "Where the French numbers come from: 551 Sentinel-2 tiles of 2.56 × 2.56 km (269
  validation and 282 test tiles that passed the image-only chip rule), at most 1.4% of France's
  farmland. They are the AI4Boundaries sample, whose split into validation and test is random;
  results describe these tiles."

### F14. ADR 0014 wording that follows from F1, B3 and the Austrian field-size figure (lands before PREREG)
- Decision 1's "No frozen_v3 score is computed on Austrian validation": use F1's wording.
- Decision 1's "both hashed before any Austrian test mask is downloaded": add "and bound to the
  predictions by `freezes.json` inside h_pred (design B3 rule)".
- Context's "Its fields are smaller than France's: median about 45 px per field against 62.5 px":
  the 45 px comes from measured AT tiles, of which only AT_1433 is a confirmed train member
  (research note 01:119, 137).
  - **Write:** "measured on a few AT train tiles (median about 45 px per field); not established
    for the AT split".
  - The same hedge applies at D:417-418.
- Negative, "No code guard on three scripts": add "a breach is detectable through
  `docs/test-split-access.log` (AP7)".

### F15. Course: the single ZIP is not planned (lands before Stage I)
- `docs/course-requirements.md` requires "Dataset and code … in a single file" and has no size
  limit. Section 11 (D:1056-1086) never says what the ZIP holds for Austria (about 5 GB) or
  Punjab.
- **Add:** "The ZIP holds the code, the AT and FR chip id lists with the download script, the
  Punjab tile rule and its six composites, and, if Fatimah wants the data inside, the downloaded AT
  chips. Sealed test labels are never included."

---

## NOTES

**N1. Austrian block bootstrap density.**
- France's scored test chips formed 250 clusters, the largest of 6 (READINGS line 30).
- Austria has 319 test chips on about one seventh of France's territory, so links at
  gap ≤ 2,560 m (aggregate.py:125-156) will be far more common.
- Because the verdict is the least favourable of the four computations, a degenerate block
  bootstrap can only *downgrade* a verdict, never create one. So this is a power risk, not an
  integrity risk.
- Record the cluster count and largest cluster on the *predicted* set (image-only) in
  `at_predict.py`'s `chips.json`, so the structure is known before the read.

**N2. A6-px feasibility, measured on synthetic data only.**
- scikit-learn 1.3.0 `ward_tree` returns `distances = sqrt(2 · inertia)`
  (`sklearn/cluster/_agglomerative.py:401` in `.venv`), so Δ = d²/2 as the design expects.
- On a synthetic 256 × 256 × 6 block mosaic: 2.2 s, 219 MB peak RSS, one component.
- 17% of consecutive merge increments decrease, so the "first entry with Δ ≥ τ" replay
  (BS 6.1 step 6) is necessary.
- At 6 workers that is about 1.3 GB, inside the BS 11.3 memory rule. Real chips may differ.

**N3. The compute arithmetic is right.**
- (276 × 128.55 + 15 × 36.0) / 3.4 / 60 = 176.6 min, × 0.915 = 161.5 min (D:828).
- Pre-read total about 5 h.
- Memory today: 14 GB available, swap unused.

**N4. The French gate also exposes the sealed French labels.**
- The same open gate (V5) would re-download all 296 French test masks with one CLI call. Frozen
  code cannot close it.
- AP7's access-log check, extended to country `FR`, would at least make such a call visible at
  every Austrian stage. Allow-list the three existing FR test lines (the read-1 selections of
  2026-12-02) by their utc stamps, and refuse on any other FR test line. Recommended.

**N5. Prior exposure, as disclosed.**
- The research notes hold Austria-wide aggregates computed over all splits including test: 80
  empty tiles (research note 01:92) and a median of 156 parcels per cell (research note 01:128). Both
  derive from the R04/R05 reads.
- The design rightly plans with French rates instead (D:445-448). Keep it that way. Neither
  number may enter any Austrian threshold, caption or projection.

**N6. Holm now runs in all four computations.**
- In France, Holm was tile-only, per mask (contrasts.py:183-199). Holm on block replicates
  (D:592) is new and stricter.
- State it as a departure from France in the S-AT caption, so the French and Austrian Holm
  results are not read as the same procedure.

**N7. The safeguards around the reused scripts stay procedural.**
- `at_run.py`'s row and GO checks (D:317-318, 354) protect nothing if the reused scripts are run
  directly.
- The French row-id checks inside those scripts (V4) pass for Austria regardless.
- Acceptable, and disclosed. The project lead runs them only through `at_run.py`.

**N8. Reading the numbers back.**
- Sizes on disk today: French `object_tables` 1,675,218,724 B, `results/rehearsal` 175.7 MB,
  test predictions 62.0 MB. The design's AT estimates (D:787-793) are consistent.
- The disk margin above the 15 GB floor at the AT mask download is about 3-4 GB. It depends on
  other projects on this laptop, which is why F5's pre-started check matters.
