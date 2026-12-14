# 0004. Build the evaluation harness first, test one track at one date versus six, compare against a published multi-date baseline with an equal tuning budget and two floors, and declare no winner

**Supersedes the earlier wording:** 0004. Build a deliberately weak single-date baseline end-to-end before the temporal method

**Status:** Proposed (rewritten 2026-12-01; not accepted, open to Fatimah's overrule)
**Phase:** 1-4
**Deciders:** pending Fatimah. Fatimah approved week-scale scope on 2026-12-01.

## Context

The original 0004 compared Phase 1, a deliberately weak single-date edge baseline, with Phase 2, the temporal method. That comparison changes the method and the number of dates together, so it cannot test the temporal hypothesis (research note 03). Deliberately weak baselines are also a known way to inflate results (research note 09). The original order put the method before the harness, but selection needs the harness first (research note 05).

The Phase 0 gate returned GO-WITH-CAVEATS with caveat C1:
- Sep_NDVI6 = 0.597 [0.575, 0.623].
- Sep_1best = 0.411 (August).
- dT CI_low = 0.167 and dShape CI_low = 0.171, so C2 and C3 are not triggered.
- Under-segmentation is expected.

The build authority is `docs/design/build-spec-week.md`. The whole build is about five working days for one engineer, and the full validation sweep must finish in under 90 minutes on 6 processes.

## Decision

1. **Hypothesis H1.** Holding the track, the per-date feature, the selection rule and the scoring fixed, six monthly NDVI dates delineate French fields better than one month.

2. **Arms.** All use six recomputed NDVI values per pixel (ADR 0009):
   - **A6** is the designated method, by design. It is Track A: SLIC with compactness m0/r, a 4-neighbour RAG, Ward-increment merging run to one region, and threshold replay. It runs on all six months (D = 6) and searches 333 configurations over N, m0 and tau.
   - **A1** is the identical code on one month (D = 1). The month is selected on validation jointly with N, m0 and tau: 1,998 configurations.
   - **C6** is "CEWS-inspired re-implementation of Steps 1-3 with scikit-image's watershed; the label-dependent Step 4 omitted". It runs on the same six NDVI months and searches 378 configurations over sigma_c, q_hi, sigma_g and k. It is never called "CEWS".
   - **A6-LF** uses A6's grid, selected by Espindola F on the LF set with no mask.
   - **FG** is a regular grid at A6's per-chip segment count.
   - **FS** is A6's SLIC with no merge.
   - The exact algorithms and grids are in Sections 4 and 6.3 of the build spec.

3. **Equal budget.** C6 searches slightly more configurations than A6 (378 vs 333) over 4 axes, against A6's 3. A6 received design work that C6 did not (the m0/r compactness correction and the sqrt(D) scaling). This asymmetry is printed beside every A6 - C6 number.

4. **Build order** (SEG and EVAL in parallel; fixtures before code):
   - Day 1: features and Track A; metrics.
   - Day 2: C6 and floors; aggregation; selection module; grids.json, with its sha256 in the worklog.
   - Day 3: label-blind cost probe, then the full validation sweep.
   - Day 4: selection, freeze, validation tables and figures.
   - Day 5: lead review and ADR transcription.

5. **Decision rule for H1, on test only (ADR 0003 protocol).**
   - Compute the paired chip-bootstrap 95% CI of dF1 = F1(A6) - F1(A1), masked and unmasked.
   - SUPPORTED if CI_low > 0; NULL if the CI contains 0; REVERSED if CI_high < 0.
   - The declared verdict is the less favourable of masked and unmasked, and both are printed.
   - The NULL and REVERSED sentences of long-design Rule 2.5 are used verbatim. No secondary metric qualifies the verdict (Rule 2.2.c).
   - On validation, A6 - A1 is printed as a selection number only.

6. **Secondary contrasts (descriptive, no Holm family):**
   - A6 - C6, quoting the less favourable of masked and unmasked to A6, with the Rule 2.3.b sentence if C6 wins.
   - A6 - A6-LF ("what the validation labels bought").
   - A6 - FG and A6 - FS, with the Rule 4.3.b sentence if a floor is not beaten.

7. **No winner.** No arm is chosen, dropped or reordered after any score.

8. **Out of this build:** the web demo, multi-country runs, Track B, KM/GMM, the single-date edge baseline C1, and the Amean arm.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Weak single-date Canny baseline first, then the temporal method (original 0004) | Rejected | Confounds method with dates, and a weak baseline inflates the gain. |
| Track B (boundary-first temporal dissimilarity) as a second temporal track | Deferred | Not needed for H1, and beyond week scope. |
| Amean (six-month mean) control arm | Cut | The gate's dShape CI_low is 0.171 > 0, so C3 is not triggered, and H1 needs only A6 vs A1. |
| C6-LF and C6-LF-Esp label-free baseline rows | Cut | Exactly one label-free-selection row is kept. |
| A6 vs A6-mean as the primary test | Rejected | It answers a different question (trajectory shape against averaging). |
| Declare a defended winner | Rejected | It invites post-hoc selection across arms. |
| **Harness first; A6 vs A1 as the single controlled test; C6 with an equal budget; two floors; no winner** | **Proposed** | It isolates the number of dates and gives every number a bottom and a fair opponent. |

## Consequences

**Positive:**
- H1 changes exactly one variable.
- The baseline is a published multi-date method with a comparable, enumerated budget.
- The floors expose degenerate wins.
- The plan fits five days, and the validation run fits about 75 minutes.

**Negative / accepted risk:**
- A1 sees one NDVI scalar per pixel. The contrast therefore measures dates of NDVI, not one multispectral image against six. This is stated in Limits.
- C6 votes over NDVI only, not over all bands as the original CEWS does.
- C6 may not reach 1,000 segments on its grid. It is then flagged "span-limited" and not repaired.
- Without Amean, a positive H1 cannot be attributed to trajectory shape rather than averaging.

## Validation

- Every synthetic test in Section 11 of the build spec passes, along with the 138 pre-existing tests.
- The replay-equals-fresh `merge_hierarchical` check passes on FR_11390 (imagery only) at 6 tau values.
- `results/val/selection.json` holds each arm's F1 at every configuration. Not yet written: the validation sweep has not completed.
- The validation tables T1-T7 exist. Not yet written.
- Parameters are tuned on French validation only (265 scored chips); A6-LF's parameters use the 281 LF images and no mask.
