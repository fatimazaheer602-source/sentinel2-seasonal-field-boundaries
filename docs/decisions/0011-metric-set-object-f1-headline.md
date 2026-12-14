# 0011. Headline masked micro object F1 at IoU > 0.5; report a fixed field-level and pixel-level set with chip-bootstrap CIs; print the C1 caveat on every field-level table

**Status:** Proposed. The chip count in decision 7's table title (265) is superseded by ADR 0013 (255); the metric set stands.
**Phase:** 1-4
**Deciders:** pending Fatimah

## Context

ADR 0005 fixes the policy: named protocols, both families, raster space. This ADR fixes the exact metric set, aggregation and uncertainty, so that the same input always gives the same number. The headline must have one unambiguous direction and must be the same scalar that validation selection maximises. A sign error in an OS/US-based objective would pick the worst setting.

The Phase 0 gate verdict carries caveat C1. No gate size bin reaches CI_low(Sep_bin) >= 0.60: small 0.543, medium 0.591, large 0.554.

## Decision

1. **Headline.** Micro object F1 at IoU > 0.5, masked: `F1 = 2*TP / (2*TP + FP_masked + FN)`, with counts summed over scored chips. 1 is perfect. It is always printed with TP, FP_masked and FN, and with unmasked F1 beside it.

2. **Field-level set** (micro, pooled):
   - Object precision P = TP/(TP+FP) and recall R = TP/(TP+FN), masked and unmasked.
   - OS = 1 - Σ_r |r∩p*(r)| / Σ_r |r| and US = 1 - Σ_r |r∩p*(r)| / Σ_r |p*(r)|. Both are taken over scored (non-frame-excluded) reference parcels, with p*(r) = argmax_p |r∩p| (ties to the smallest label after `relabel_sequential`) and |p*| unclipped. 0 is perfect.
   - SQ = mean IoU over TP pairs, never shown without TP/FP/FN.
   - Count ratio = (TP + FP_masked)/(TP + FN), pooled and as the per-chip median (skipping chips with TP + FN = 0). This departs from the long design's 7.5.4 numerator so that it derives exactly from the tuple.
   - Recall per size bin = TP_b / n_b, with bins by the parcel's full area: XS < 50 px (< 0.5 ha), S 50-199, M 200-999, L >= 1000.
   - Sensitivity row: macro object F1 (the per-chip mean), skipping zero-denominator chips and printing how many.

3. **Pixel-level set.**
   - Boundary raster for any label image L: `B[i,j] = L[i,j] != L[i,j+1] or L[i,j] != L[i+1,j]`, applied identically to R and P.
   - `EDT_R = distance_transform_edt(~B_R)` (+inf everywhere if B_R is empty), and the same for EDT_P.
   - Counted pixels exclude the outer ring of width d.
   - BP = |{z in B_P,counted : EDT_R(z) <= d}| / |B_P,counted|, masked (only within `edt(~extent) <= d`) and unmasked.
   - BR = |{z in B_R,counted : EDT_P(z) <= d}| / |B_R,counted|.
   - BF = 2*BP*BR/(BP + BR).
   - d = 2 px is primary, as `<= 2.0`, a stated departure from Csurka's strict `<`. d = 1 and 3 are also reported. 1 is perfect.

4. **Per-chip tuple** (numerators and denominators only):
   - TP, FP_masked, FP_unmasked, FN, n_void, n_pred_total, n_ref_frame_excl, n_pred_frame_excl;
   - sum_iou_tp, os_num, os_den, us_den;
   - TP_XS..TP_L, n_XS..n_L;
   - for d in {1, 2, 3}: bp_num_m_d, bp_den_m_d, bp_num_u_d, bp_den_u_d, br_num_d, br_den_d.
   Sweeps use a counts-only path returning TP, FP_masked, FP_unmasked and FN with identical values.

5. **Uncertainty.**
   - Chips are `sorted(scored file_ids)`, and `idx = np.random.default_rng(20261201).integers(0, n, size=(10000, n))` is drawn once per split, saved (`results/val/boot_idx.npy`) and reused for every arm, metric, bin and contrast.
   - Each replicate re-pools its rows' sums. CI = `np.percentile(stat, [2.5, 97.5], method="linear")`. The point estimate comes from the full sample.
   - Method differences use a paired bootstrap: the same rows for both arms, with the CI on the difference.
   - A zero denominator gives NaN. NaN replicates are dropped from that statistic and counted. No Wilcoxon test.

6. **C1 statement**, printed verbatim under every field-level table and figure:

   "Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5-62.3%) differ by more than within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6-43.7%). No gate size bin (core pixels: small 20-49, medium 50-199, large >= 200) reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins."

7. **Every table states:** IoU > 0.5 strict; masked or unmasked; the directions ("OS, US: 0 = perfect; formula 1 - overlap/area"); n chips and n scored reference parcels; how each arm's parameters were set. Validation tables are titled "France validation (265 chips): selection numbers, not results".

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Boundary F1 at 2 px as the headline | Rejected | Blind to merges and splits that keep the boundaries. |
| OS/US-based headline or selection objective | Rejected | 0-optimal and easy to sign-flip. Two numbers, not one. |
| PQ as a separate family | Rejected | Equals SQ x F1 with one class. |
| D index | Rejected | It squashes opposite failures onto similar values. |
| Pixel-level bootstrap or per-chip Wilcoxon | Rejected | Pixels and chips are not independent units. The chip is the resampling unit. |
| Macro F1 as the headline | Rejected | Dominated by chips with few parcels. It is kept as a sensitivity row. |
| **Masked micro object F1 at IoU > 0.5 headline, fixed field and pixel sets, paired chip bootstrap, C1 on every field-level table** | **Proposed** | One direction, one formula. It is the same scalar as the selection objective. |

## Consequences

**Positive:**
- Each number has an exact formula, a direction, a citation and a CI.
- Arms are compared only through paired differences.

**Negative / accepted risk:**
- The strict IoU > 0.5 matching undercounts near-misses.
- Validation CIs ignore selection and are optimistic, which is stated in a footnote.
- Under C1, no field-level claim is made in any size bin. The field-level tables are measurements only.

## Validation

- `tests/test_metrics.py` E1-E14 and `tests/test_aggregate.py` A1-A6 pass with the values in Section 11 of the build spec. Examples: E2 gives OS 0.75; E3 gives US 0.5 with no match at IoU exactly 0.5; E7 gives BP = BR = 1 at d = 1 and 0 at d = 0; A2 gives micro F1 4/13 = 0.3077 and macro 13/22 = 0.5909. Last run: 232 tests passed (2026-12-01).
- The metric parameters (IoU 0.5, d = 2, phi > 0.5, bin edges, B = 10,000, seed 20261201) are fixed a priori and never swept.
