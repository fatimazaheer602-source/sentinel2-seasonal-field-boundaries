# Re-check before hashing: extension design (AT, PK, FR coverage) and ADR 0014

**Date:** 2026-12-04. **Checked:** `docs/design/extension-AT-PK-design.md` (revised; cited "D §x"),
`docs/decisions/0014-austria-transfer-and-local-tuning-punjab-unscored-tiles.md` (revised; "ADR"),
against `docs/design/extension-AT-PK-REVIEW.md` (B1-B5, F1-F15, N1-N8), `results/review-full/final-audit/gaps/GAPS.md`,
and the code: `src/fieldseg/{protocol,frozen_run,download,manifest,aggregate,contrasts,report,cews,trackb}.py`,
`webapp/fieldexport/{build,banners}.py`, `webapp/fieldmap/management/commands/load_demo.py`, `webapp/fieldsite/settings.py`.
**Owner rulings taken as given (2026-12-04):** Decisions 1-16 accepted; 15 = 551 image-only tiles; 17 = option (b);
18 = descriptive only; 19 = C6 unchanged with an h_minima footnote.

**Not opened:** any mask, `data/raw/*/masks`, the sealed folder, `results/dryrun/`, `/tmp/drv_*`, the floors-check log,
`/tmp/g5_*.out`, `/tmp/g6_select.log`. Nothing downloaded, swept or edited except this file.

**Measured (read-only):**
- `results/test/read_1/MANIFEST.sha256`: 5,675 lines, 269 of them `ref_rasters/`; the other 5,406 (5,380 object
  tables = 20 arms x 269, 22 tuples, `per_parcel.npz`, `summary.json`, `tables.json`, `tables.md`) all verify today
  (`sha256sum -c`, exit 0).
- `results/test/predictions/MANIFEST.sha256`: 5,641 lines, all verify. `chips.json`: 282 `predicted`, 282 `centres`,
  `arms` = the 20 frozen_v3 arm names.
- `configs/chipsets.json`: lf 269, scored 255, lf_only 14 (13 `empty_lf` + FR_16124), 12 chip-rule exclusions.
- `configs/label_touch.json`: 35 rows, last R35. Appendix A: 12 JSON objects, all parse, same 8 keys as the file.
- `docs/test-split-access.log`: exactly three FR test lines, 11:23:35, 11:25:48, 11:42:52 (2026-12-02).
- Free disk now: 21,036,212,224 B (the design uses 23.56 GB and 24.73 GB).
- sha256 today: `webapp/fieldexport/build.py` b38b1aae42b6463118345948cdf0c121958c694b75e11870849898dc23305160,
  `polygons.py` e7fc9707adcc0844488de67b37927edb13aa9ffc3a393c24aaf4c1d8439a9a91,
  `rasters.py` 5c544e57d915f1d51430ca75e61d6a8aaa1fea48e8df7fc7445f2b34534fa035.
- No `atpk/`, `configs/at/` or `results/at/` exists, and the worklog has no PREREG, GO AT or FR-REF line.

## Verdict: LOCK-AFTER-FIXES

The review's items are all addressed in the text, and the code facts they rest on hold. Section 2.9 is sound in its
timing and custody, but four things must change before PREREG:
- Section 2.9 contradicts three other sections, and it states something false about what `build.py` computes.
- AP6 leaves one ordering hole.
- Section 6 still has a few undefined slots and rules. After PREREG these cannot be fixed, because an `AT-RULING`
  never changes Section 6.

Each required edit below is a sentence-level change. None changes a decision.

---

## 1. Review items: status

| Item | Status | Where / evidence |
|---|---|---|
| B1 | PARTIAL | D §7.1, §7.3.3, AP6. The rule is right: one drop (probe guard), frozen once a score exists. But AP6 refuses a drop line only when a file exists under `results/fr-a6px/`. An AT-val A6-px score (R43, `results/at/a6px/`) made before R42 would not block a drop. "R42 starts only after the probe result is logged" has no fixed worklog line, so no code can check it. Edit R6. |
| B2 | RESOLVED | D §2.3 steps 2, 3 and 5; §2.4; AP7; AT-T3, T4, T4c. AP7 uses only the fields written by `manifest.py:213-226` (argv = `" ".join(sys.argv)`, so a substring match on `atpk/at_download.py` works with relative and absolute paths). The three FR utc stamps match the log. Sealing after the read is still "at Fatimah's word", as the review wrote. |
| B3 | RESOLVED | D §2.3 steps 2-3. `predict_split` writes `"arms": sorted(frozen["arms"])` (frozen_run.py:265), so "arms equals the freeze's arm list" can be checked by code. `write_manifest` skips every file named `MANIFEST.sha256` (frozen_run.py:239), so `freezes.json` and `structure.json` are inside h_pred. |
| B4 | RESOLVED (one gap) | D §5.6, AP3, AP4, AT-T5. Gap: in the French-val L := T rehearsal, no X is named for contrasts 7-9. Edit R9. |
| B5 | RESOLVED (slots incomplete) | D §6.1 (aggregation, qualifiers, quoted computation), §6.3 (R4 before R5, X9 rule, freeze pairing), §6.7. The five calls are closed. Some sentence slots are still undefined. Edits R7 and R8. |
| F1 | RESOLVED | D §0.3, §2.1, §5.5; ADR Decision 1. `sel_to_json` storing the F1 vector is disclosed. |
| F2 | RESOLVED | D §8.2, §11, §13 D17; ADR 12. `data/processed/demo/` holds synthetic, val and val-frozen-v2 only. |
| F3 | RESOLVED | Appendix A R37: `what` and `used_for` match the review verbatim. |
| F4 | RESOLVED | D §2.1 (FR val row), Appendix A R42. |
| F5 | RESOLVED | D §2.3 step 3. The pre-start projection uses the same formula as `download_chips` (download.py:319-333, `MASK_BYTES_ESTIMATE` 250,000 at line 42). The void counters are fields of the report. Optional: also require that `abort_reason` begins "projected free space". |
| F6 | RESOLVED | D §3.2 (`load_guard_exclusions`), AT-T1, AT-T1b. |
| F7 | RESOLVED | D §3.2 (`a6px.py` row), §7.1, §7.2 (C6x grid fixed absolutely). |
| F8 | RESOLVED (D18) | D §6.4, §6.7 D-LT / D-LT-SAME. The equality test and the arm list need fixing. Edit R10. |
| F9 | RESOLVED | B-x-IND and X9-IND print `<K>` and the adjusted p. The percentiles of `<K>` are not pinned. Edit R8. |
| F10 | RESOLVED (wording) | D §2.6, AT-T4d; ADR 4. "They equal the last `PREREG` line" fails once an amend line exists, because amend lines carry no ADR hash. Edit R14. |
| F11 | RESOLVED | D §2.4 "What the hook covers"; ADR 3. |
| F12 | RESOLVED | D §9.2, 9.3, 9.5 (D4), 9.6 (GeoJSON, `proj:*`, draw, seeds 20261301+d), 9.9, §10 (metropolitan clip). |
| F13 | RESOLVED | D §10. 269 + 282 = 551 (both counts verified), 551 x 6.5536 = 3,611.03 km², 1.352%. |
| F14 | RESOLVED | ADR Context (45 px hedge), Decision 1 (`freezes.json`), Negative (AP7). |
| F15 | PARTIAL | D §11 plans the ZIP. Three things it does not settle: `webapp/` contains `db.sqlite3`; "results tables, figures" does not say whether `read_1/object_tables`, `tuples` and `per_parcel.npz` go in; and the R36 panels `results/test/read_1/figures/f6-test-*.png` draw French test reference outlines, which is the same reason `demo/test/` is excluded. Edit R16. |

Notes N1-N8 are adopted or recorded as D §15 says.

## 2. Section 2.9 (one-time French unseal)

**Can it leak labels into a choice?** No. It runs after Stage F. After that, the only open choices are Punjab's,
which are fixed by `tile_rule.json` (hashed before any imagery), and display. No Section 6 rule reads a French
test outline.

**Can it overlap the Austrian read?** Not in practice:
- The marker refuses every atpk entry point.
- `build.py` touches no AT path and calls no `manifest.select`, so AP7 is unaffected. Confirmed: it does not import
  `manifest` or `download`.
- One claim is false: "the AT test masks are already sealed (Section 2.3 step 5)". Sealing waits for Fatimah's word,
  and step 0 does not check it. This is not an integrity hole, but the text is wrong. Edit R4.

**Does it break French `verify_frozen` or `MANIFEST.sha256`?** No.
- `verify_frozen` hashes neither `results/test/` nor the worklog's new lines. It checks only the 35-row prefix of
  `label_touch.json` (frozen_run.py:103-106).
- `FR-REF-UNSEAL` and `GO FR-test-demo-unseal (Fatimah, ` do not start with any prefix that protocol.py or report.py
  parses: `GO test-read (Fatimah, `, `SCRATCH-INVENTORY`, `TEST-SCRIPTS reviewed (lead review, `, `EXTENSION`, `FROZEN `,
  `FROZEN-V<n> `, `PREDICTIONS test`, `DRAFT-AUTHOR-EXPOSURE`.
- `read_1/MANIFEST.sha256` is never rewritten, and the read-1 folder returns to its pre-unseal state.

**Label-derived leftovers.**
- `data/processed/demo/test/` is intended, and is handled by the hook, the ZIP rule and Django
  (`DEMO_DATA_DIR = data/processed/demo`).
- Two gaps:
  - A failed export leaves a partial `demo/test/`, and step 5 does not remove it. Edit R3.
  - `webapp/db.sqlite3` will hold the test run's per-chip scores after `load_demo` (layer rows hold paths, not
    geometry). Edit R16.

**Does `build.py --split test` need only display geometry, and compute no new number?** It needs only display
inputs, but it does compute numbers. The design's claim is false as written:
- From the rasters: `polygonize` (geometry), **and** `xlayer.label_trajectories(stack, R)`. The second gives
  per-reference-field NDVI means, a number defined by the label regions (build.py:221).
- `verify_hash_manifest(read)` hashes all 269 copies. Only the ≤ 44 detailed chips are decoded (build.py:485).
- `chip_numbers()` computes per-chip F1_masked, F1_unmasked, P, R, OS, US and BF_2 from the stored tuple counts
  through `aggregate.METRICS` (build.py:87-95, 481). It writes them for all 269 chips into `demo_manifest.json`,
  footprint-only chips included (build.py:511-512).
- `limited_arms` takes medians of `n_pred_total`.
- On a test chip, `metrics.object_tables` is never called: every layer arm's tables come from `read_1/object_tables`
  (build.py:183-186, 487-490).

So there is no new **score, aggregate, CI or contrast**, and no label access beyond R29/R30. Integrity holds, because
nothing chooses from these numbers. But the sentence in D §2.9 and in R47's `what` ("no new number computed") must
change before Fatimah appends R47 (edit R2).
- The flags in step 4 match `build.py`'s argparse.
- R30 exists, with the quoted text.
- `BANNERS["test"]` equals "France test split: results, read once".
- `webapp/tests/test_export.py::test_w14_*` exercises the `RefRaster` / stored-object-table path on synthetic data.

## 3. Section 6 / 6.7: mechanical?

These items are mechanical:
- primaries;
- aggregation and qualifiers;
- the reading table with R4 first;
- baseline;
- X7, X8, X78, X9 and X-DROP;
- D-LT descriptive only (consistent with D18);
- the Holm caption.

The marker footnote matches Decision 19 and GAPS G1. Remaining gaps, each of which leaves a reader a choice:
- B-x-BEATS and X9-IMP use the slots `<x_m> [<a_m>, <b_m>]`, `<x_u> …` and "adjusted p ≤ `<p>`", which §6.7 does
  not define (edit R7).
- The `<K>` CI percentiles are not pinned. The 97.5% CI and `<K>` are not said to drop NaN replicates. Holm does not
  say what happens to an undefined p (edit R8).
- D-LT equality: "frozen parameter entries compare equal as JSON". Arm entries also hold `val_F1_masked_chosen`,
  `configs_searched_*` and `flags` (checked in frozen_v3), so this never holds as written. The X list omits C6-LF
  (yet calls it "always such a row"), KM-LF and GMM-LF (edit R10).
- A6-px^T is "in the descriptive transfer rows" (D §7.3.4), but no row or sentence exists in §6.4 or §6.7
  (edit R9).
- Decision 19 caption conflict:
  - `report.py:387` (`c6_lf_note`, from BS 6.5) reads "adopted unmodified from Watkins where Watkins states a
    value…".
  - `at_tables.py` "owns titles" but is not told to drop that note.
  - Fix: give the AT C6-LF caption verbatim (edit R11).
  - GAPS lists **C6@base** in the marker step's scope. The footnote names it only through "any other arm"
    (edit R11).
- GMM footnote (D §6.5 item 7):
  - G5 measured that the /sqrt(6) scaling, with reg_covar fixed, moves 0.43-4.25% of pixels, on French validation
    chips. Lowering reg_covar to 1e-8 moves 0.50-5.60%.
  - The fixed text, "relative to the sqrt(6)-scaled features, it changes the assignment of 0.4-4% of pixels", runs
    the two together and states a French measurement under Austrian tables (edit R12).
  - The task description records Decision 19 as the h_minima footnote only. Confirm that Fatimah's ruling also covers the GMM
    footnote. If it does not, mark the footnote as a design choice in §13 D19.

## 4. Internal consistency

- **Numbers.**
  - 551 / 3,611.0 km² / 1.35% are correct.
  - Chip counts 269/255/14 and 282 are verified.
  - Planning counts 291/276 are correct.
  - Holm: m = 6 or 9, with 99.17% and 99.44%.
  - Sweep projection: 128.55 s and 36.0 s per chip give 176.6 min, and x 0.915 gives 161.6 min. Without E1:
    104.6 min.
  - The "about 5 h" pre-read total excludes A6-px. With A6-px it is about 5.5-6.5 h.
- **Disk is stale.**
  - 21.04 GB free now.
  - The val image download passes only under the 15 GB floor.
  - At Stage F the projection is about 21.04 − 2.40 − 0.03 − 0.1 − 0.22 − 2.51 − 0.16 ≈ 15.6 GB. The `at_read`
    pre-start check needs ≥ 16 GB, so it would refuse (safely) unless about 1 GB is freed.
  - The disk table omits the FR test export (≤ 300 MB) and the temporary 269 raster copies (edit R17;
    recommended).
- **Stage order and gates.** Consistent: E1 → … → E5 → E6 → F; H opens with the unseal, alone. Two conflicts:
  - Stage A "sets ADR 0014's status" contradicts D §2.6 (edit R13).
  - D §2.9 says `build.py` "may still change in Stage B", but D §3.2 says existing export functions are "not edited
    in place" (edit R1).
- **Label-touch rows.**
  - R36-R47 follow R35, and the JSON is valid.
  - R47's reuse is clean: never appended, now the unseal.
  - `verify_frozen` checks only the 35-row prefix.
  - Stage A appends R42-R43 before the E1 probe. If the guard fires, two rows then record touches that never
    happen. Recommended: append R42-R43 at E5.
  - R47 `evidence` is two items in one string. `report.label_touch` status takes the whole string as a path, so the
    row would read "planned" forever. Recommended: make it the single path `data/processed/demo/test/demo_manifest.json`.
- **Worklog prefixes.** No collision. Every French consumer uses `startswith` on whole lines (protocol.py:96-100,
  160; report.py:422). Appendix B omits `SCRATCH-INVENTORY` and `DRAFT-AUTHOR-EXPOSURE`, but nothing collides with
  them. Adding them is optional.
- **Stale text.**
  - ADR line 9: "Section 13 lists the open rulings".
  - ADR Decision 4: "Decisions 15, 17 and 18" (19 is missing).
  - D §15 F13 row: "Decision 15 asks him to confirm" and "R47 withdrawn".
  - D §2.1 FR-test row: "No label-derived file is read" and "When: never". This contradicts §2.9.

---

## Required edits before PREREG (each small)

**R1. Pin the export code and fix the "may still change" contradiction (D §2.9 "When").**
- Replace the bullet "The export code (`webapp/fieldexport/build.py`) and the web modules may still change in
  Stage B…" with: "`build.py`, `polygons.py` and `rasters.py` are not edited (Section 3.2). Their sha256 on
  2026-12-04 are e0cc9d68…74073, e7fc9707…a9a91 and 5c544e57…4fa035. Step 0 checks all three, and any mismatch
  stops the unseal. `banners.py` may gain new keys only; its `"test"` string stays byte-identical. The unseal is
  in Stage H so that every other layer is final."
- Add `polygons.py sha256` and `rasters.py sha256` to the `FR-REF-UNSEAL start` line format.

**R2. Correct the export claim (D §2.9 "What the export may compute"; ADR 12 bullet 4; Appendix A R47 `what`).**
- Replace the section with: "It computes no score, aggregate, CI or contrast, and opens no mask. From the stored
  read-1 artefacts it derives display values only:
  - per-chip metric values from the stored tuple counts through `aggregate.METRICS`, for all 269 scored chips;
  - polygon geometry, areas and NDVI means of the predicted segments and of the reference fields;
  - match statuses copied from `object_tables`.
  `metrics.object_tables` is never called on a test chip."
- In R47's `what`, replace "no new number computed" with "no new score or aggregate computed".
- In ADR 12, replace "display geometry only, with no new number" with "display values only, with no new score".

**R3. Pre-checks and clean failure (D §2.9 steps 0 and 5).**
- Add to step 0:
  - in `results/test/read_1/`, `grep -v '  ref_rasters/' MANIFEST.sha256 | sha256sum -c --quiet -` exits 0;
  - in `results/test/predictions/`, `sha256sum -c --quiet MANIFEST.sha256` exits 0 (both pass today);
  - `data/processed/demo/test/` does not exist;
  - `webapp/tests` pass.
- Step 2: "compared as the set of (sha256, file basename) pairs, with the `ref_rasters/` prefix stripped from the
  MANIFEST side". The worklog does not record the name format of `SHA256SUMS`.
- Step 5: "If the export failed, also delete `data/processed/demo/test/`. This is part of the logged procedure
  under the GO line."

**R4. Overlap claim (D §2.9 "When", second bullet).**
- Replace "and the AT test masks are already sealed (Section 2.3 step 5)" with "and the `UNSEALED` marker refuses
  every atpk entry point".
- Add to step 0: "no AT test mask exists under `masks/AT/` (checked by name), or Fatimah has recorded that the masks
  stay until later; and no `GO AT-test-read-2` line is waiting for a completed read 2."

**R5. Carve-outs for the unseal window.**
- D §2.1, FR-test row: replace "No label-derived file is read" / "never" with "Read only by the one-time display
  export of Section 2.9 (R30, R47; Stage H). Nothing else".
- D §2.4 "Integrity checks": "…are never written by atpk or any analysis. The only writes to `results/test/read_1/`
  are those of the Section 2.9 window (the `UNSEALED` marker and the 269 working copies), both removed at its end."
- D §3.2 Forbidden list: "`results/test/` (except the Section 2.9 window)".

**R6. Close the AP6 ordering hole (D §2.5 AP6, §2.6, §7.1, §7.3, AT-T4d, Appendix B; ADR 6).**
- AP6 and §7.3.3: "a drop line is refused once any A6-px **selection or score** file exists under `results/fr-a6px/`
  **or** `results/at/a6px/`. The E1 probe writes only its timing, to `results/at/a6px-probe/timing.json` and the
  worklog line below. Neither counts as a score."
- New fixed line, in §2.6 and Appendix B: `A6-px probe YYYY-MM-DD: mean <s> s per chip (first 6 AT LF chips)`.
- `a6px.py` refuses R42 and R43 without this line, and refuses R43 before `results/fr-a6px/selection.json` exists.
- AT-T4d gains: a drop line after an AT-val A6-px file is refused, and R42 without the probe line is refused.

**R7. Define the BEATS and IMPROVES slots (D §6.7 slot list).**
- Add: "In B-x-BEATS, X7/X8-BEATS and X9-IMP, `<x_m> [<a_m>, <b_m>]` is computation 1's Δ and 95% CI, and
  `<x_u> [<a_u>, <b_u>]` is computation 2's. `<p>` is the largest adjusted p over the four computations."

**R8. Pin the CIs and Holm (D §6.1, §6.3; AT-T5).**
- "Every percentile CI is taken over the non-NaN replicates, as `aggregate._ci` does.
  - The 97.5% CI is `np.percentile(ok, [1.25, 98.75], method="linear")`.
  - `<K>` is `np.percentile(ok, contrasts._holm_percentiles(m), method="linear")`, that is
    [100·0.025/m, 100·(1 − 0.025/m)].
  - Raw p is `aggregate.boot_p`.
  - Holm is `aggregate.holm` over the m raw p of each computation. An undefined p stays NaN; m counts it; its
    outcome follows 'Undefined computation'."
- Add an AT-T5 fixture with one all-NaN contrast.

**R9. A6-px rows that exist without a rule (D §6.4, §7.3.4, §5.6).**
- Either add to §6.4 "A6-px^T − A6^T and A6-px^L − A6-px^T, descriptive, D-LT wording", or delete A6-px^T from
  §7.3.4 and from `X/`. Pick one now.
- In §5.6, add: "Contrasts 7-9 are rehearsed only in the AT-validation T := L mode, with X = `a6px_frozen.json`'s
  local entry. The French-validation L := T mode emits them as `null` with the note 'not applicable'."

**R10. D-LT equality and arm list (D §6.4).**
- Replace "the frozen parameter entries compare equal as JSON" with "the arm's `params` objects compare equal as
  JSON".
- Make X ∈ {A6, A1, Amean, C6, C6-LF, A6-LF, C6-LF-Esp, KM, KM-LF, GMM, GMM-LF, B, E1, SKW}, or delete the sentence
  "C6-LF is always such a row".

**R11. C6-LF caption and marker scope (D §6.5 items 3 and 6).**
- Add: "`at_tables.py` does not print `report.py`'s `c6_lf_note`. The AT C6-LF caption is: 'C6-LF: fixed constants
  set before any score (σ_c 1.0, the scikit-image default; q_hi 0.90 and σ_g 2.0, a priori; k = 1, a priori);
  not validated for this imagery.' It is followed by the marker footnote."
- In item 6's arm list, add C6@base.

**R12. GMM footnote text (D §6.5 item 7; ADR 11 last bullet; §13 D19).**
- Replace with: "GMM uses reg_covar = 1e-6, fixed before any score. Because the features are divided by sqrt(6),
  this variance floor is six times larger relative to the data than on raw NDVI. On French validation chips, that
  choice moved 0.4-4.2% of pixels between GMM clusters (gap audit G5). It was not measured on Austrian chips."
- Confirm that Decision 19 as ruled covers this footnote.

**R13. Stale ruling text (ADR line 9 and Decision 4; D §12 Stage A; D §15 F13 row; D §13 status).**
- ADR line 9: "(Section 13 records the rulings; none is open)".
- ADR Decision 4: "Decisions 15, 17, 18 and 19".
- Stage A: delete "and sets ADR 0014's status" (acceptance only as the worklog line of §2.6).
- F13 row: replace "R47 withdrawn" and "Decision 15 asks him to confirm" with "no label-touch row (ruled
  2026-12-04); the id R47 is reused for the Section 2.9 unseal".
- §13 status: add "Consequences of accepting 1-16:
  - A6-px is approved (m = 9 unless the E1 probe guard fires);
  - all 16 arms; all chips;
  - the 15 GB floor applies to every `at_download.py` call and to `at_read.py`."

**R14. Amendment-lock wording (D §2.6 "Amendments").**
- Replace "and they equal the last `PREREG` line" with "and they equal the hashes on the `PREREG AT-PK design`
  line".

**R15. Hook symmetry (D §2.4 hook list, AT-T3b).**
- Add "any path under `data/processed/demo/at-test/`" (the AT reference outlines from R46) next to
  `data/processed/demo/test/`.

**R16. ZIP contents (D §11 "The single ZIP").**
- Name the inclusions exactly:
  - from `results/`: `tables.json`, `tables.md`, `READINGS*.md` and `results/figures/`.
- Name the exclusions:
  - `read_1/object_tables`, `tuples`, `per_parcel.npz` (French and AT);
  - `results/test/read_1/figures/f6-test-*.png` (R36; these draw test reference outlines);
  - `webapp/db.sqlite3` (rebuilt with `load_demo`).

## Recommended (not blocking; they fail safe or belong to Stage H or I)

**R17. Disk (D §8.2, §13 D4).**
- Record 21,036,212,224 B free on 2026-12-04.
- At that level, the `at_read` pre-start check (≥ 16 GB) is projected to refuse at Stage F. Fatimah frees about
  1-1.5 GB before Stage F.
- Add the FR test export (≤ 300 MB) and the 269 temporary copies to the table.

**R18. Banners (D §3.2 "Web").** `load_demo` refuses any split not in `BANNERS` (load_demo.py:45-46), so the AT and
Punjab runs need new keys in `banners.py`. Say so.

**R19. Optional precision.**
- Label-touch rows:
  - R47 `evidence` as a single path;
  - R42-R43 appended at E5 rather than at Stage A.
- Void read: require that `abort_reason` begins "projected free space".
- Compute: the "about 5 h" excludes A6-px.
- Appendix B: also list `SCRATCH-INVENTORY` and `DRAFT-AUTHOR-EXPOSURE`.

---

## Verification, 2026-12-04

I re-read the revised design and ADR 0014 against R1-R19 and the code they cite.
- The design's "Re-check resolution" table is in Section 15.
- At the time of this check, the design's sha256 was 690df64c…a8531 and the ADR's was 5832b6d3…afe81. Both change
  if any nit below is applied.
- The three pinned export hashes still match the files: `build.py` e0cc9d68…74073, `polygons.py` e7fc9707…a9a91,
  `rasters.py` 5c544e57…4fa035.
- Appendix A still holds 12 valid JSON objects, R36-R47, each with the file's 8 keys.

| Item | Status | Evidence (current text) |
|---|---|---|
| R1 | APPLIED | §2.9 When (three hashes, step 0 check, `banners.py` new keys only); §3.2 Forbidden list; the start line carries three hashes |
| R2 | APPLIED | §2.9 "What the export may compute" (display values listed; no score, aggregate, CI or contrast); R47 `what` says "no new score or aggregate computed"; ADR 12 |
| R3 | APPLIED | §2.9 step 0 (two manifest checks, `demo/test/` absent, webapp tests); step 2 (basename-pair comparison); step 5 (a failed export deletes `demo/test/`) |
| R4 | APPLIED | §2.9 When (the marker replaces the false sealing claim); step 0 (AT test masks by name; no pending read 2) |
| R5 | APPLIED | §2.1 FR-test row; §2.4 Integrity checks; §3.2 Forbidden ("except the Section 2.9 window") |
| R6 | APPLIED | AP6 (score or selection files under both directories; probe timing path); §2.6 `A6-px probe` line; AT-T4d; §7.1; §7.3.3; Stage E5; Appendix B; ADR 6 |
| R7 | APPLIED | §6.7 slot list (`<x_m>`, `<x_u>` from computations 1 and 2; `<p>` = largest adjusted p) |
| R8 | APPLIED | §6.1 "CIs and Holm, pinned" (`ok` replicates, `_holm_percentiles`, `boot_p`, `aggregate.holm`, NaN rule); AT-T5 all-NaN fixture |
| R9 | APPLIED | §6.4 A6-px rows; §7.3.4; §5.6 (contrasts 7-9 only in AT-val T := L; `null` on French validation) |
| R10 | APPLIED | §6.4 (`params` compared as JSON; arm list now includes C6-LF, KM-LF, GMM-LF) |
| R11 | APPLIED | §6.5 item 3 (no `c6_lf_note`; verbatim C6-LF caption); item 6 adds C6@base |
| R12 | APPLIED | §6.5 item 7 (two G5 effects kept separate; French validation chips; not measured on Austria). §13 D19 and ADR 11 now state that the GMM footnote is a project lead wording correction, not part of Fatimah's Decision 19. This matches the task description. |
| R13 | APPLIED | ADR header ("records the rulings; none is open"); ADR Decision 4 lists 15, 17, 18 and 19; Stage A no longer sets status; §15 F13 row; §13 status lists the consequences of accepting 1-16 |
| R14 | APPLIED | §2.6 Amendments ("the hashes on the `PREREG AT-PK design` line") |
| R15 | APPLIED | §2.4 hook list; AT-T3b; ADR 3 |
| R16 | APPLIED | §11 ZIP (inclusions named; `object_tables`, `tuples`, `per_parcel.npz`, F6 panels and `webapp/db.sqlite3` excluded); ADR 12 |
| R17 (spot) | APPLIED, one stale line | §8.2 header and bullets use 21,036,212,224 B and 15.6 GB, and Fatimah frees ≥ 1.5 GB; the FR export and temporary copies are in the table. The table's last row still reads "about 6.0-6.4 GB → about 17 GB free after". It is now about 6.5-6.9 GB → about 14 GB, before Fatimah frees space. Fails safe. |
| R18 (spot) | APPLIED | §3.2 Web (`banners.py` keys; `load_demo.py:45-46`) |
| R19 (spot) | APPLIED | R47 evidence is a single path; R42-R43 appended at E5 (§12, §13 D8); void `abort_reason` (§2.3 step 3); §8.5 gives 5.5-6.5 h with A6-px; Appendix B lists `SCRATCH-INVENTORY` and `DRAFT-AUTHOR-EXPOSURE` |

**Residual nits.** None changes an outcome, a gate or a label rule. They must be fixed before the PREREG line or not
at all.
1. §8.2: the "Total new" row is stale (R17 above).
2. AT-T5 still writes `np.percentile(stat, [1.25, 98.75], …)`, while §6.1 takes the percentile over `ok`. §6.1 is
   the binding rule.
3. The fixed sentence of the A6-px descriptive rows lives in §6.4 and has no row in the §6.7 table. AT-T5b iterates
   over the §6.7 rows only.
4. ADR Decision 4's prefix list omits `A6-px probe ` and the `FR-REF-UNSEAL` lines. Design Appendix B has them.
5. The `GO AT-test-read` line's "pre-registration sha256=<hex>" does not say which file it hashes. It should name the
   design hash of the `PREREG AT-PK design` line. No AP checks it.

**Verdict: LOCK.** Every required edit R1-R16 is applied, and the code facts they cite still hold. The five nits
above are optional.

**PREREG line (design §2.6; Appendix B).**
- **Where:** `docs/worklog.md`, as its own line starting at column 0, like the existing `EXTENSION`, `FROZEN-V3` and
  `GO test-read` lines. French and atpk code match lines with `startswith`, so a bullet would not match.
- **Template:**
  `PREREG AT-PK design sha256=<sha256 of docs/design/extension-AT-PK-design.md> adr0014 sha256=<sha256 of docs/decisions/0014-austria-transfer-and-local-tuning-punjab-unscored-tiles.md>`
- **What is hashed:** the raw bytes of exactly those two files, as they are on disk at the moment the line is
  written. This review file is not included.
- **When:** after Fatimah accepts the design, and before the first Austrian validation mask download (Stage D). Stage
  A's exit gate also requires the rows R36-R41 and R44-R46 and a passing `verify_frozen(frozen_v3)`.
- **After the line:** neither file is edited, the ADR Status line included. Acceptance is recorded only as the line
  `ADR 0014 accepted (Fatimah, YYYY-MM-DD)`.
- **Amendments:** possible only before the first AT validation mask download, as a new file with the line
  `PREREG AT-PK amend-<n> sha256=<hex>`.
