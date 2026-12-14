# 0003. Select every free parameter on French validation by one named objective, call only the mask-free row label-free, and read the test split once, logged

**Supersedes the earlier wording:** 0003. No hyperparameter may be tuned against test ground truth

**Status:** Proposed (rewritten 2026-12-01; not accepted, open to Fatimah's overrule). The Amendment to clause 4 records Fatimah's 2026-12-01 reply as read by the project lead. Clause 3 (only A6-LF may be called label-free) and the scored-chip count 265 in clause 1 are superseded by ADR 0013 (five label-free rows; 255 scored chips by the chip rule).
**Phase:** all
**Deciders:** pending Fatimah. Clause 4's remedy was approved by Fatimah on 2026-12-01 as read from 'approved'.

## Context

The method trains no model, but it has free parameters: SLIC segment count and compactness, the Ward merge threshold, the month for the single-date arm, and the baseline's Canny, smoothing and marker depth. The original clause 2(a) allowed validation tuning, which contradicts the strong claim that no ground truth touches any parameter. The two claims cannot both stand.

Reviewers made five test-split reads before any protocol existed:
- the FR_52612 mask, parsed;
- the FR_10130 mask bytes;
- the FR_39382 imagery;
- an empty/non-empty census of every test mask by file size (44 empty);
- test.csv in full.

Later there were size-only reads of FR_30411, SE_18562 and ES_2180, an ls that stopped before SI_1696, and an earlier parse of the SI_1696 test mask.

Fatimah was asked whether dropping the affected chips settles these reads. Her reply on 2026-12-01 was "week scalr / aooroved, go ahead". The project lead read this as covering the remedy, open to overrule.

The Phase 0 gate used French validation masks. The decision to build trajectory merging, and the choice of NDVI as the feature, both used that result. This is allowed under the weak claim.

## Decision

1. **Claim (the weak claim).** The headline arms are "training-free, validation-tuned". No model is trained. Every free parameter is either fixed before any score existed, or selected on the 265 scored French validation chips (ADR 0002). No test-split score informs any parameter, threshold, arm, month, chip, metric or row. The sentence "nothing is fitted to labels" is never written.

2. **Selection.** Every validation-tuned parameter is selected by one scalar: pooled masked micro object F1 at IoU > 0.5 (ADR 0011), jointly over each arm's full grid, with the tie rule of ADR 0012. Validation numbers are selection numbers and are never called results.

3. **Label-free wording.** Only the row A6-LF may carry the word "label-free". Its parameter selection reads no mask. Its name and captions say: "label-free selection: parameters chosen by an internal criterion that reads no mask; the NDVI feature was chosen after the validation-label separability gate, and the grids were fixed by authors who knew label-derived field-size statistics." The words "unsupervised", "label-free" and "no ground truth" never appear unqualified. "No ground truth at all" is never written.

4. **Test-split access, amended (see Amendment).**
   - Every read of the test split is logged in `docs/worklog.md` with its date and reason.
   - Test files are reached only through `manifest.select(..., split="test", allow_test=True, reason=<at least 20 characters>, access_log=<root>/docs/test-split-access.log)`.

5. **Test protocol** (written now; not coded or executed until Fatimah's go).
   - **Preconditions**, each checked by code before any request:
     - P1: `docs/worklog.md` holds a line beginning `GO test-read (Fatimah, `.
     - P2: it holds a line beginning `SCRATCH-INVENTORY test-files-removed (Fatimah, `.
     - P3: `configs/frozen.json` exists and every `code_files` hash recomputes.
     - P4: `predict_test.py` and `evaluate_test.py` exist, the lead reviewer has reviewed them, and their sha256 values are in the worklog.
     - P5: `download.py` supports `--kind images|masks`.
   - **Step 1, predict.** Download the French test images only. `predict_test.py` runs every frozen arm and writes label rasters plus a sha256 manifest (h_pred, copied to the worklog). It never builds a mask path, and it refuses to run if any test mask exists.
   - **Step 2, score (one logged read).** Download the masks. `evaluate_test.py --predictions-sha256 <h_pred>` appends a `started` line to `results/test/test_reads.jsonl` before opening any mask. It runs every mask guard, excludes and logs failures for every arm alike, scores only the hashed predictions, and appends a `completed` line.
   - Any invocation that opens a test mask is the read, a crash included. A second read needs Fatimah's go, and both outputs are reported.

6. **Label touch log.** The report and the README carry a label touch log: one row per label-derived quantity or label-informed decision, giving what it was, the split, what it was used for, and whether it was revisited after a score. Rows are never removed.

7. **Parameter table.** The report carries a 'how parameters were set' table. Each parameter gets one row: its grid, its single mechanism, the data the mechanism reads, and its fallback.

## Amendment (2026-12-01): clause 4

- **Remedy.** The remedy for the research-sweep test reads is to exclude FR_52612, FR_10130, FR_39382 and SI_1696 permanently, through `EXCLUDED_FILE_IDS`.
- **Disclosed, not remedied.** The aggregate reads (test.csv in full; the 44-empty census by file size) and the size-only reads of FR_30411, SE_18562 and ES_2180 are disclosed verbatim in the report's Limits.
- **Status of the test split.** It is not declared contaminated.
- **Replaced wording.** The original sentence "If that list has more than a couple of entries, the test split is contaminated and gets replaced" is replaced by this rule: one logged scoring read, with any further read requiring Fatimah's go and reporting both outputs.
- **Basis.** This amendment records Fatimah's reply of 2026-12-01 as read by the project lead, and is open to her overrule.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Strong claim: every parameter set label-free | Rejected | No label-free criterion is validated for this imagery. One label-free-selection row (A6-LF) shows what the validation labels bought, without staking the headline on it. |
| Tune on test ground truth and report the best number | Rejected | It makes the training-free claim false. |
| Declare the official test split contaminated and carve a new test set from French validation | Rejected | Fatimah approved the chip-drop remedy. Carving a new set would also shrink the validation pool. |
| Two logged read slots (long design Rule 7.15.c) | Rejected for this scope | One read is simpler to audit. A second read stays possible only with Fatimah's go, and both outputs are reported. |
| Hand-picking parameters by eye | Rejected | Subjective, and no written visual criterion exists. |
| **Weak claim: one validation objective, one label-free-selection row, predict-then-score, one logged read** | **Proposed** | It keeps every sentence of the claim true and auditable. |

## Consequences

**Positive:**
- The claim can be checked line by line: the parameter table, the label touch log, the freeze hash and the read log.
- The A6 - A6-LF gap measures what the validation labels bought.

**Negative / accepted risk:**
- "Unsupervised" cannot be used as a headline.
- Validation numbers are selection-biased.
- The gate's use of validation labels (to choose to build Track A, and to choose NDVI) is a declared label touch.
- The aggregate test reads and the size-only reads stay disclosed rather than remedied.
- A crash during scoring consumes the read.

## Validation

- `configs/frozen.json` and its `code_sha256` are in the worklog before any test file exists. Not yet met: no freeze exists.
- `results/test/test_reads.jsonl` holds exactly one started/completed pair, or a second pair with Fatimah's logged go. Not yet created.
- The parameter table's 'data read' column never says test.
- The label touch log contains the rows listed in Section 14 of `docs/design/build-spec-week.md`.
- Each parameter's mechanism and data are listed in ADR 0012.
