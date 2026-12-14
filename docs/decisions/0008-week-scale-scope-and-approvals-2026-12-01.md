# 0008. Build the week-scale tier, under Fatimah's approvals of 2026-12-01, from docs/design/build-spec-week.md

**Status:** Accepted (2026-12-01) — under Fatimah's approval of the week-scale build ('week scale, approved, go ahead'); open to overrule
**Phase:** 1-4
**Deciders:** Fatimah (decisions 1-2); the project lead's reading of Fatimah's reply (decisions 3-4)

## Context

After Phase 0, Fatimah was asked four things:
1. Deadline: week-scale or month-scale.
2. Approve the Phase 0 spec after the fact, including the FR_16124 waiver.
3. NDVI or 24-band features.
4. Whether dropping the affected chips settles the logged test reads.

Her reply, verbatim: "week scalr / aooroved, go ahead". The worklog entry is "2026-12-01, Fatimah's approvals; week-scale build started", recorded at 2026-12-01T09:23:44Z.

The long design (a draft not included in this repository; sha256 3dc31d675db117837159871f97c260ea897aa2d2ba28424fb70bee637f959cac at approval) declared its must-have tier month-scale (Rule 4.6.b). Its own estimate was about a month of one person's work.

The Phase 0 spec has sha256 c83b1fd2c6bebe05cd3e3318a1e9b29d0adc7e9ee09b2cc910598065d3289aca. The gate ran before the spec was approved. That order is a recorded deviation.

## Decision

1. **Scope.** Week-scale: about five working days for one engineer. The full validation sweep must finish in under 90 minutes on 6 processes. The month-scale must-have tier of the long design is cut. `docs/design/build-spec-week.md` is the single build authority, and where it differs from the long design, it wins. Its Section 13 lists everything cut or deferred.

2. **Phase 0.** The Phase 0 spec is approved after the fact, including the FR_16124 waiver. The gate verdict stands: GO-WITH-CAVEATS, caveat C1 only. Sep_NDVI6 = 0.597 [0.575, 0.623], Sep_1best = 0.411 (2019-08-01), dT = +0.186 [0.167, 0.197], dShape = +0.185 [0.171, 0.201], robust = true. Every field-level table and figure carries the C1 statement verbatim (ADR 0011).

3. **Feature.** Six recomputed NDVI values per pixel (ADR 0009). This is the project lead's recommendation, taken as covered by "approved".

4. **Test reads.** Dropping the affected chips is the remedy. FR_52612, FR_10130, FR_39382 and SI_1696 are excluded in code. The size-only and CSV reads are disclosed in Limits (ADR 0003 Amendment). Taken as covered by "approved".

5. **Not approved, and not in this build:** downloading, listing, sizing or opening any test-split file; reading train.csv, val.csv or test.csv. The build stops at validation selection and a parameter freeze (`configs/frozen.json`). The single test read is a separate step that needs a worklog line beginning `GO test-read (Fatimah, `.

6. **Claim.** Training-free, validation-tuned, with no test-split score informing any choice (ADR 0003). The word "label-free" is limited to the A6-LF row.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Month-scale must-have tier of the long design | Rejected by Fatimah | She chose week-scale. |
| Cut items only in the long design's Rule 4.6.b order (F9, F10, Slovenian stress set, label-free rows) | Superseded | Week scale needs a deeper cut. The build spec's Section 13 gives each cut a reason. |
| Treat 'approved' as covering only the question asked outright | Rejected as the working reading | The reply answered all four questions at once. Decisions 3-4 stay open to overrule. |
| **Week-scale build from build-spec-week.md, stopping at the validation freeze** | **Accepted (decisions 1-2); project lead's reading (3-4)** | Matches Fatimah's reply. |

## Consequences

**Positive:**
- A finishable build with one controlled test, one fair baseline, one label-free-selection row, floors, and a full evaluation.
- The test split stays closed until an explicit go.

**Negative / accepted risk:**
- Many long-design safeguards and arms are cut or deferred: Amean, the block bootstrap, the Holm family, the stratified analysis, the Slovenian out-of-distribution row, edge extensions and IF-TIME arms.
- If Fatimah overrules decision 3 or 4, ADR 0009 or the ADR 0003 Amendment must be revisited before any freeze.

## Validation

- The worklog records the sha256 of `docs/design/build-spec-week.md` (180fd430…), the sha256 of `configs/grids.json` before the first sweep (a524db13…), and the `code_sha256` of `configs/frozen.json` at the freeze. The freeze does not yet exist.
- `docs/test-split-access.log` does not exist when the build ends.
- The validation run's wall time is logged against the 90-minute budget. Logged in the 2026-12-01 worklog entry: about 52 minutes of sweep runs, against a projection of about 63 minutes.
