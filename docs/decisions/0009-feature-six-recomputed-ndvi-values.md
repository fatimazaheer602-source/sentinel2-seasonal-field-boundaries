# 0009. Use six recomputed NDVI values per pixel, divided by sqrt(D), as the feature of every arm

**Status:** Accepted (2026-12-01) as the project lead's reading of Fatimah's "approved" (worklog top entry); open to overrule
**Phase:** 1-4
**Deciders:** Fatimah (by "approved"), on the project lead's recommendation

## Context

The long design (Rule 3.3) fixed a 24-D feature before the gate: four reflectance bands x six months, z-scored with statistics frozen on French validation imagery, with NDVI excluded. It argued that a 1-D NDVI single-date arm would be handicapped by having one scalar.

The Phase 0 gate, on French validation with reference parcels as an oracle, measured:
- Sep_NDVI6 = 0.597 and REFL24 = 0.543;
- best single NDVI date 0.411; best single REFL4 date 0.423;
- AUC NDVI6 0.883 against REFL24 0.877.

Choosing NDVI from this result is a validation-label touch. It is allowed under the weak claim and logged.

Other facts:
- On all 281 French validation chips, B2/B3/B4/B8 contain 0 NaN and 0 exact zeros (image_qc in both download reports). This is the measured claim; it did not test for the -9999 nodata fill, which the sweep later found in 12 chips (see the worklog entry of 2026-12-01, week-scale build).
- The shipped NDVI differs from the recomputed one in a thin tail (research note 01).
- On the two pilot validation chips (FR_11390, FR_12063), the pooled NDVI pixel standard deviation measured 0.169 and 0.180.

## Decision

1. **Stack.** `features.ndvi_stack(chip)` returns `io.ndvi(chip)` as float64 (6, H, W). This is (B8 - B4)/(B8 + B4), recomputed from the composites, with NaN where `io.valid_pixels` is False.
   - Each pixel's NaN months are filled by `np.interp` over `TIME_OFFSETS` (0, 31, 61, 92, 122, 153 days), holding the nearest valid value beyond the ends.
   - A pixel with no valid month raises `UnusableChipError`. On validation this halts the run; on test the chip is excluded and logged.
   - No other temporal smoothing is applied.

2. **Feature.** `features.feature(stack, months)` returns `stack[months]`, moved to the last axis and divided by sqrt(D), where D = len(months). Squared Euclidean distance is then the mean per-date squared NDVI difference, so one threshold grid serves D = 6 and D = 1.

3. **No z-scoring and no frozen scaling statistics.** NDVI has one unit across dates. The long-design grids were converted from z-units with sigma about 0.17: m0 {0.05, 0.16, 0.5}; tau `np.logspace(-3, 3, 37)`.

4. **Per arm.**
   - A6 and A6-LF use months 0-5 (D = 6).
   - A1 uses one month (D = 1), selected on validation.
   - C6 uses the raw six-month NDVI stack. Its Canny quantile thresholds are scale-free.
   - FS uses A6's feature.

5. **Excluded.** The shipped NDVI is never a method input (it is used only by loader guard C4). Reflectance bands, PCA and any learned transform are not in the method.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| 24-D reflectance (4 bands x 6 months), z-scored on validation imagery (long design 3.3) | Replaced | The approved feature is NDVI. The gate measured NDVI6 above REFL24 on the oracle check. |
| 24-D reflectance plus NDVI | Rejected | Counts the red/NIR contrast twice or three times. |
| z-scored NDVI with pooled frozen statistics | Rejected | NDVI already shares one unit across dates. This would add a freeze step and a file for a global affine change that the converted grids absorb. |
| PCA before SLIC | Rejected | Adds three unruled choices and makes the D = 6 and D = 1 transforms differ. |
| Shipped NDVI | Rejected | It is not the NDVI of the shipped bands, and it carries NaNs. |
| **Six recomputed NDVI values, divided by sqrt(D), no scaling statistics** | **Accepted (as read)** | Approved. It is also the feature the gate measured. |

## Consequences

**Positive:**
- One feature for the gate, the method, the control and the baseline.
- No scaling file.
- The grids are measured, not guessed: on the pilot chips at m0 = 0.1, tau = 1e-3 gives 1,138-6,240 segments at D = 6 and 902-3,684 at D = 1, and tau = 1e3 gives 1 segment.

**Negative / accepted risk:**
- A1 has one scalar per pixel. A6 vs A1 therefore tests dates of NDVI, not one multispectral image against six, and the long design's 'crippled 1-D control' objection stands as a stated limit.
- C6 votes over NDVI only.
- The feature choice used validation labels (the gate). This is logged in the label touch log.
- The m0 and tau grids rest on two pilot chips.

## Validation

- `tests/test_features.py`: the interpolated value at month 2 equals 0.2 + 0.3*30/61 = 0.347541 (tolerance 1e-6), the end hold works, the all-invalid pixel raises, and the feature equals moveaxis(stack)/sqrt(D).
- The span check (`results/val/span.json`) reports whether each Track A grid reaches median segment counts of >= 1,000 and <= 10 over the 265 scored chips. Not yet written: no completed sweep.
- The feature is fixed a priori and set on no score; the choice of NDVI used the Phase 0 gate on French validation masks.
