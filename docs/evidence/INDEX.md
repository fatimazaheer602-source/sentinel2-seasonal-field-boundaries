# Evidence index: where each claim lives

For an examiner. Each row points to a file and to a line of `docs/worklog.md` ("WL n"). Hashes are shown as the first 8 hex characters followed by …; the full value is on the cited worklog line.

## 1. Pre-registration

| Claim | Where | Hash |
|---|---|---|
| AT-PK design locked 2026-12-04; no edits after | `docs/design/extension-AT-PK-design.md`; WL 11, WL 13 (`PREREG AT-PK design`) | f62ca216… |
| ADR 0014 accepted by Fatimah 2026-12-04 (the ADR file still says Proposed) | WL 13, WL 15 | ddbf9895… |
| French build spec (pre-registered reading wording) | `docs/design/build-spec-full.md`; WL 2026-12-07 clarification entry | fcf2f6e7… |

## 2. Test reads

**France, read 1** (2026-12-02 11:43:30Z to 11:48:19Z UTC; WL 145, WL 151)
- Authorised by `GO test-read` (WL 145), run on `configs/frozen_v3.json`.
- 296 masks downloaded; 269 scored; 12 empty; 1 guard failure (FR_39672); 14 chip-rule exclusions at prediction.
- Results: `results/test/read_1/READINGS.md` (sha256 981b983f… after the wording edit for this public copy; WL 165), `tables.json` (sha256 50eb4a53…).
- Declared H1 verdict: SUPPORTED (WL 151). Label-touch row R29.

**Austria, read 1: started, crashed, no output** (WL 58)
- Crashed before any mask was fetched. Cause: `--workers 6` was passed to a downloader whose maximum is 4.
- Counted as started under design 2.3; no `results/at/test/read_1/` exists.

**Austria, read 2: the completed read** (2026-12-06 20:14:38Z to 20:19:03Z UTC; WL 60)
- Authorised by `GO AT-test-read-2 (Fatimah, 2026-12-07): "go"` (WL 59). Read 1 went `GO AT-test-read (Fatimah, 2026-12-06): "go at-test-read"` (WL 51).
- Predictions `h_pred=ffe6f2780f9be6e857707cd16dec1e23613a9199bd9c15c5321624accccd81f1` (WL 56, 59).
- 287 masks downloaded; 280 scored; 7 empty; 32 excluded by the image-only chip rule; 0 guard failures. No third read (WL 60).
- `results/at/test/read_2/READINGS-AT.md` (sha256 fa9ec35c…), `MANIFEST.sha256` (sha256 a1aee49d…, WL 60), `tables.md` (fdfe9625…), `summary.json` (381a1c70…).

## 3. Frozen configurations

| File | sha256 | Worklog |
|---|---|---|
| `configs/frozen_v3.json` (France transfer and read 1) | 5582f6e8… | WL 51, WL 145 |
| `configs/at/frozen.json` (Austria local) | 8f8935e1… | WL 37, WL 51 |
| `configs/at/a6px_frozen.json` (A6-px) | c3f458a8… | WL 41, WL 51 |
| `configs/at/atpk_pins.json` (pins, re-pinned at E6) | b246ce1b… | WL 46, WL 51 |
| `configs/at/grids-full-ext.json` (extension grids) | 3816a696… | WL 33 |

- `docs/at-gates.md` holds two lines: `EXTENSION grids-full-ext.json sha256=3816a696…` and `FROZEN frozen.json sha256=8f8935e1…` with `code_sha256=f014eedaa…` (WL 38).
- Verification: `verify_frozen(frozen_v3)` passed after read 2 (WL 60). `at_pins.py verify` passed after the E5 and E6 re-pins (WL 41, WL 46).

## 4. Label-touch ledger

- `configs/label_touch.json`: 47 rows. IDs R01 to R46 and R48. R47 was never appended.
- Rule: only Fatimah appends. The worklog records Fatimah appending R36 to R41 and R44 to R46 (WL 17), R48 (WL 32), and R42 to R43 (WL 40).
- Ledger sha256 after R42 and R43: b45f479c… (WL 40).

## 5. Sealed labels (outside the project)

| Sealed folder (under `<path-to-sealed-folder>/`) | Contents | SHA256SUMS hash | Worklog |
|---|---|---|---|
| `ai4boundaries-FR-test-masks/` | 296 French test masks | recorded only by the design 2.9 unseal step, by design | WL 165, WL 2026-12-07 clarification |
| `FR-test-read1-ref_rasters/` | 269 French read-1 reference rasters | same as above | WL 165 |
| `ai4boundaries-AT-test-masks/` | 287 Austrian test masks | 8f12803c… | WL 64 |
| `AT-test-read2-ref_rasters/` | 280 Austrian read-2 reference rasters | ce47d42a… | WL 68 |

- Sealing read raw bytes for checksums only; nothing decoded a label (WL 64, WL 165).
- ZIP contents: verified by its own deny-check and SHA256SUMS.txt; see the ZIP build entry in the worklog.

## 6. Independent reviews and audits

- Frozen-code correctness audit, 2026-12-04: `results/review-full/final-audit/` and `gaps/GAPS.md` (WL 9).
- French validation sweep audit: `results/review-full/sweep-audit/AUDIT.md` (WL 85).
- Austrian sweep audit: `results/review-full/at-sweep-audit/AUDIT.md` (sha256 b3c5f4d3…). Determinism PASS; `determinism.log` sha256 7b0e6d00… (WL 32).
- Stage B review: `results/review-full/stageB/REVIEW.md` (WL 19). E6 review: `results/review-full/e6-review/REVIEW.md`, verdict READY (WL 48).
- `AT-TEST-SCRIPTS reviewed … READY` line with script hashes (WL 50). French test-scripts review: PASS-WITH-NOTES (WL 141).

## 7. Punjab (unscored)

- `configs/pk/tile_rule.json`: sha256 7fe116de… when written (WL 63). The pilot wrote its item-metadata checks into the rule's `pilot` block, so the rule was re-hashed to 5dccd49a… before `full` (WL 71). `full` did not change it (WL 75; the 2026-12-07 clarification entry).
- Pilot stop rule written before the pilot figures were read (WL 66). GO PK-tiles line (WL 72).
- Pilot: 31,127,460 bytes, 48.58 min (WL 70). Full run: 233,553,615 bytes, 47.05 min (WL 75).
- `results/pk/tiles.json` sha256 c30e6471… (WL 75). Six tiles, PK_11 to PK_32.
- Predictions h_pred 2c879fb8… (`results/pk/predictions/MANIFEST.sha256`). No mask, no score (WL 75).

## 8. Demo exports

| Export | Run id | `demo_manifest.json` sha256 | Worklog |
|---|---|---|---|
| Austria test (`data/processed/demo/at-test/`) | `at-test-5582f6e8ad5e-8f8935e1746d` (287 chips, 43 arm layers) | 259a6871… | WL 68 |
| Punjab (`data/processed/demo/pk/`) | `pk-unscored-5582f6e8ad5e` (6 chips, 54 layers) | 433c8ea7… | WL 75 |

## 9. Known deviations and disclosures

- **Read-1 crash** (WL 58): project lead error (`--workers 6`). Not fixed; a code change would void the AP3 review.
- **`build_at.py` changed** to read the completed read, not `read_1/` (WL 65, WL 67). Final sha256 84618e8a….
- **R46 text** says "read-1 artefacts"; the completed read is read 2. The row was not edited (WL 66).
- **France F6 test panels** were drawn after read 1 by `post_read/make_f6_panels.py` from the stored reference rasters (test labels), not by `evaluate_test.py` as the design required. The captions say so (WL 153, WL 164).
- **Reviewer exposure:** while checking a rehearsal output, the E6 reviewer's console printed sentence ids that encode validation outcomes. Nothing was reported. The project lead has not seen them (WL 53).
- **Punjab GDAL I/O settings** for the full run; pixel values unchanged (WL 70).
- **Coverage web layer dropped**; the Stage C PNG is kept (WL 66).
- **N1 disclosure:** Holm significance and the printed Bonferroni intervals can disagree. Disclosed, no change; a footnote if it fires on the real read (WL 45).
- **Dates:** the worklog uses local Pakistan time (UTC+5). `test_reads.jsonl` uses UTC (WL 66).

Written from the worklog on 2026-12-07; no number here is new.
