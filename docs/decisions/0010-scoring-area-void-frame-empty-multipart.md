# 0010. Score whole-chip partitions with no field/non-field stage, using a majority void rule, a symmetric frame rule, empty-chip exclusion and whole multipart IDs

**Status:** Proposed. The validation chip counts in decision 3 (281 minus 15 minus FR_16124 = 265) are superseded by ADR 0013 (chip rule: 269 LF, 255 scored); the scoring rules stand.
**Phase:** 1-4
**Deciders:** pending Fatimah

## Context

Every arm partitions the whole chip. No arm decides which segments are fields.

The reference labels are farmer declarations (GSAA). Undeclared land (forest, roads, villages, undeclared fields) has extent 0. A prediction lying on it cannot be graded.

Measured facts:
- 15 of 281 French validation masks are empty, and FR_16124 has 25 extent pixels.
- 24.7% of reference IDs touch the chip frame.
- 8.8% of IDs are multipart by 8-connectivity and 15.4% by 4-connectivity (Phase 0 qc).
- Adjacent French parcels often sit 1-2 undeclared pixels apart.

The long design's Sections 6 and 7.2 and Rules 7.9-7.10 set these rules. This ADR carries them over with the week-scale chip sets.

## Decision

1. **No field/non-field stage.** No method step decides which segments are fields. Undeclared land is handled only on the evaluation side.

2. **Reference.** `R = where(extent, field_id, 0)`. Each nonzero `field_id` value is one reference parcel, even when it is spatially disconnected (multipart). The shipped `boundary` and `distance` layers are not used by scoring.

3. **Chip eligibility.** A chip is scored only if it is in the scored set. On validation that is 281 minus 15 empty minus FR_16124, i.e. 265 chips. On test it is 296 after `EXCLUDED_FILE_IDS`, minus empty, guard-failed and unusable chips, each excluded and logged. Eligibility is identical for every arm. An empty extent raises `EmptyReferenceError` in `score_chip`.

4. **Frame flag.** An object (reference parcel or predicted segment) is frame-touching if any of its pixels lies in row 0, row H-1, column 0 or column W-1.

5. **Matching.** Pairs (r, p) from the contingency table of (R != 0, P) are matched iff IoU > 0.5 strictly, computed in integers as `3*|r∩p| > |r| + |p|`. |p| counts the whole segment, including pixels outside the extent and in the frame. Uniqueness (Kirillov Theorem 1) is asserted per chip.

6. **Eligible prediction.** `2*|p ∩ extent| > |p|` (phi > 0.5). A matched p is always eligible.

7. **Classification, frame rule first.**
   - A matched pair whose r is frame-touching is excluded. Otherwise the pair is a TP, whatever p's frame flag.
   - An unmatched r is excluded if frame-touching, otherwise it is an FN.
   - An unmatched p is excluded if frame-touching. Otherwise, in masked mode it is an FP if eligible and void if not; in unmasked mode it is an FP.
   - Per chip, record n_void, n_ref_frame_excl, n_pred_frame_excl and n_pred_total.

8. **Boundary scoring.** Masked boundary precision counts only predicted boundary pixels with `distance_transform_edt(~extent) <= d`. Boundary recall has no masked variant.

9. **Sources.** The void rule is Kirillov et al. 2019, rule (2), with void = undeclared area and threshold 0.5. The frame rule is symmetric on both sides.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Label-free NDVI-amplitude cropland stage (research note 06) | Rejected | Adds a stage, a parameter and its own validation problem. |
| Keep predicted segments that merely intersect the parcel union (research note 08) | Rejected | A segment that is 99% forest would stay eligible. A majority rule replaces it. |
| Score empty chips (all predictions FP) | Rejected | Extent 0 means 'not declared', not 'not a field'. The S-empty sensitivity row is cut at week scale. |
| Split multipart IDs into connected components | Rejected | It manufactures reference objects and inflates over-segmentation. |
| Clip predicted segments to the extent before IoU | Rejected | It hides field-plus-forest merges. |
| No frame rule, or a frame rule on references only | Rejected | Truncated objects would be scored as errors on one side only. |
| **Whole partition; majority void rule; symmetric 1-px frame rule; empty chips excluded; multipart IDs whole; masked and unmasked both printed** | **Proposed** | Published rules, stated before any score, applied identically to every arm. |

## Consequences

**Positive:**
- Precision is not punished for predictions on land nobody declared.
- Recall needs no eligibility rule.
- Every rule is exact in integers.

**Negative / accepted risk:**
- Masked numbers are optimistic, so unmasked numbers are always printed beside them.
- The empty-chip rule and the FR_16124 exclusion are label-derived chip filters, recorded in the label touch log.
- A correct prediction of one part of a multipart parcel can fail IoU > 0.5.
- The extent enters the evaluation only, never the method.

## Validation

Fixtures in `tests/test_metrics.py`, with values derived by hand:
- E4: phi = 0.5 gives void, FP_masked 0, FP_unmasked 1.
- E5: phi = 0.2 gives void.
- E6: a TP where only p touches the frame; the unmatched frame-touching r and p are excluded (n_ref_frame_excl 1, n_pred_frame_excl 3, F1 1; with the frame rule off, F1 = 1/3).
- E9: an empty extent raises.
- E10: a multipart ID is one parcel; IoU exactly 0.5 does not match.

T1 prints, per arm, n_void/n_pred_total, n_pred_frame_excl/n_pred_total and the share of reference parcels excluded by the frame rule. No parameter is set by this ADR, and the IoU and phi thresholds are never swept.
