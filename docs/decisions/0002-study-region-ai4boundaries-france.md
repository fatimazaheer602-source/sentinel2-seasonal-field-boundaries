# 0002. Score the AI4Boundaries France official validation split now and its test split once later; take the stress chip from French validation by a fixed rule

**Supersedes the earlier wording:** 0002. Use the AI4Boundaries France subset, and hold one fragmented tile aside as an unscored stress test

**Status:** Proposed (rewritten 2026-12-01; not accepted, open to Fatimah's overrule)
**Phase:** 0-4
**Deciders:** pending Fatimah

## Context

The France region was already used under the Phase 0 spec that Fatimah approved on 2026-12-01.

The original premise was wrong. France is not the largest AI4Boundaries subset (Austria has 2,091 chips, France 2,078), and the paper's parcel-area table is off by a factor of 10 (research note 01, -10). France is therefore an a-priori choice, not a measured 'largest and cleanest' one.

What is in place:
- The official split is random. For France it is train 1,497, val 281, test 299 and NA 1 (URL manifest, validated by `manifest.load_manifest`).
- All 281 French validation chips and masks are downloaded and verified (about 2.1 GiB).
- The disk is 93% full.
- The Phase 0 separability gate ran on these chips and returned GO-WITH-CAVEATS with caveat C1. Sep_NDVI6 = 0.597 [0.575, 0.623] and Sep_1best = 0.411.
- 15 of the 281 validation masks are empty. FR_16124 has 25 extent pixels and fails mask guard M6. Its Phase 0 waiver was approved with the Phase 0 spec.

Test data and access:
- Reviewers read test-split data before any protocol existed: five reads, then three size-only image reads and one directory listing. The worklog records all of them.
- Fatimah approved dropping the affected chips as the remedy: FR_52612, FR_10130, FR_39382 and SI_1696 are in `EXCLUDED_FILE_IDS`.
- The test split is closed until Fatimah's explicit go (ADR 0003).

The fragmented smallholder case is the motivating hard case. The measured French tiles are less fragmented: a median of 62.5 px per field on the tiles measured in research note 01.

## Decision

1. **Dataset.** AI4Boundaries Sentinel-2, France only, on the official split as listed in the URL manifest. The manifest is read with stdlib `csv`, using only the columns `file_id`, `split`, `sentinel2_images_file_url` and `sentinel2_masks_file_url`. `train` is not downloaded, because nothing is trained. `train.csv`, `val.csv` and `test.csv` are never opened.

2. **Validation chips.** Every chip returned by `manifest.select(records, country="FR", split="val")`: 281, sorted by file_id.
   - **LF set:** all 281. No mask is read to form it. It is used only by the label-free-selection row A6-LF (ADR 0012).
   - **Scored set:** the LF set minus the 15 empty masks (`extent.max() == 0`), minus FR_16124. FR_16124 is excluded by name: `SCORED_EXCLUDE = {"FR_16124": "mask fails M6; Phase 0 waiver"}` in `src/fieldseg/select.py`. That leaves 265 chips, sorted by file_id.
   - Any other chip-guard, mask-guard or alignment failure on any validation chip halts the run.

3. **Test chips.** `manifest.select(..., country="FR", split="test", allow_test=True, reason=..., access_log=<root>/docs/test-split-access.log)` returns 299 minus 3 excluded = 296 chips.
   - Empty chips, guard failures and unusable chips are measured at the single read. They are excluded and logged identically for every arm.
   - No test file is downloaded except under the protocol of ADR 0003: preconditions P1-P5, images first, masks second.

4. **Permanent exclusions.** `EXCLUDED_FILE_IDS = {FR_52612, FR_10130, FR_39382, SI_1696}` is permanent. Entries are never removed.

5. **Stress figure.** One French validation chip, chosen by a fixed rule: among scored chips with at least 20 non-frame-touching reference parcels, the one with the smallest median reference-parcel area (ties go to the lowest file_id). It is rendered with frozen parameters as `results/figures/val-stress.png`. Its caption reads: "France validation chip chosen by a fixed rule that reads validation labels; parameters frozen; selection data, not a result; French parcels, not the smallholder case." It is not a separate score row. The chip choice is a validation-label touch and is logged.

6. **Labelling.** Every French number and figure is labelled as pipeline validation on easy fields (project rule 3, README.md). Validation numbers are selection numbers and are never called results.

**Open issue (2026-12-01):** the validation rule in item 2 ("any other chip-guard failure halts") is contradicted by the sweep. Twelve validation chips have pixels with no valid month (nodata in every band and date), and the sweep halted on them. The remedy is awaiting Fatimah's ruling. See the worklog entry of 2026-12-01 (week-scale build).

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Austria (the largest subset) | Rejected | No Austrian data is on disk. The approved gate and every measurement so far are French, and size alone was never a reason. |
| Blocked spatial split built from the sampling GeoPackage (research note 02) | Rejected | It discards a published split, and building it needs a GeoPackage that carries label-derived columns over test cells. |
| Slovenian train stress set (at most 20 chips) with an out-of-distribution score row (long design Rule 8.1) | Deferred | It needs new downloads of another split's masks and images, on a 93%-full disk, beyond week scope. |
| One held-aside fragmented tile, never scored (original 0002) | Replaced | The French stress chip chosen by a fixed rule serves the qualitative purpose with no download. |
| Declare the official test split contaminated and carve a test set out of French validation | Rejected | Fatimah approved the chip-drop remedy on 2026-12-01. |
| **France, official split, validation scored now, test read once later, French-val stress chip** | **Proposed** | Same chips as the approved gate, no new download in this build, and the published split is kept. |

## Consequences

**Positive:**
- The gate, the selection and the stress figure use the same 281 downloaded chips, with no new download or disk use.
- The official split stays intact, so a later test number is comparable with other uses of the split.

**Negative / accepted risk:**
- The headline numbers come from the easy end: large French parcels.
- The stress chip is French, not a smallholder scene, so the fragmented case is shown only weakly and is not scored.
- Excluding FR_16124 by name is a mask-based filter on the scored set. It is recorded in the label touch log. It does not affect the LF set.
- The test.csv read, the empty-mask census of the test split, and the size-only reads of FR_30411, SE_18562 and ES_2180 are disclosed in Limits, not remedied.

## Validation

- `configs/frozen.json` lists `scored_val_chips` (265) and `lf_chips` (281), each with the sha256 of `"\n".join(ids)`. Not yet written: no freeze exists.
- `results/phase0/mask_preflight_v2.json` shows 15 empty masks and only the FR_16124 waiver.
- `docs/test-split-access.log` does not exist before Fatimah's go.
- The worklog lists every test read.
- No parameter in the 'how parameters were set' table names the test split, `train`, or any per-split CSV.
