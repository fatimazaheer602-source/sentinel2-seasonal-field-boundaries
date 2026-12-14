# 0012. Select each arm's parameters jointly by one validation scalar, select the A6-LF row by Espindola F with no mask, flag rather than extend grids, and freeze code and grids by hash before any test step

**Status:** Proposed. Clause 4 (span and edges reported, never extended), the rejection of silhouette as stated for spatial partitions, and the 265/281 chip counts are superseded by ADR 0013 (one logged extension; silhouette on feature-space cluster labels for KM-LF; 255/269 chips).
**Phase:** 2-4
**Deciders:** pending Fatimah

## Context

Each free parameter needs one grid, one mechanism, the data that mechanism reads, and a fallback (ADR 0003, clause 7). With a Ward weight, the merge threshold's scale moves with region size, so parameters must be chosen jointly (long design Rule 5.1.b).

The long design extended grids by a span check and by a label-informed edge rule. Both can change a grid after numbers exist and can stall a week-scale run. Pilot measurements on two validation chips (imagery only) show that C6's marker count reaches only 775-907 at the long design's bottom k (i = -8) and 1,218-1,425 at i = -16, so the >= 1,000 span bound may fail.

The sweep budget is under 90 minutes on 6 processes. The Track A merge log is computed once per (month, N, m0), and every tau is replayed from it.

## Decision

1. **Objective.** A6, A1 and C6 each maximise pooled masked micro object F1 at IoU > 0.5 over the 265 scored French validation chips, jointly over their full grids.
   - The tie set is every configuration with `round(F1, 4) == round(F1_max, 4)`.
   - Ties are broken first by the smaller median n_pred_total over scored chips.
   - Then, for Track A: N descending, tau descending, m0 descending, month ascending (A1 only). For C6: k descending, sigma_c descending, sigma_g descending, q_hi descending.
   - The plateau (within 0.01 F1 of the maximum) is drawn in `val-sensitivity.png` and never changes the choice.
   - No winner is declared between arms.

2. **Grids** (fixed a priori and written in `configs/grids.json`):
   - Track A: N {1500, 3000, 6000}; m0 {0.05, 0.16, 0.5}; tau = `np.logspace(-3, 3, 37)`, stored as an explicit list. A1 adds month {0..5}. That gives A6 333 configurations over 3 axes and A1 1,998 over 4 axes.
   - C6: sigma_c {1.0, 2.0}; q_hi {0.85, 0.90, 0.95} (low = q_hi - 0.10); sigma_g {1.0, 2.0, 3.0} (radius 5); k = 2^(i/2) for i = -14..6. That gives 378 configurations over 4 axes.
   - The values were converted from the long design's z-unit grids at a measured NDVI s.d. of about 0.17, and checked against imagery-only pilot segment counts.

3. **A6-LF: Espindola F, maximised, reading no mask.** For each of the 281 LF chips and each of A6's 333 configurations:
   - V = the mean over the 6 dims of the area-weighted within-segment variance (ddof 0).
   - I = the mean over dims of Moran's I of the unweighted segment means: `I_d = (n_seg/W) * Σ_{(a,b) in E} 2*z_a*z_b / Σ_s z_s^2`. E is the set of unordered label pairs meeting across a 4-neighbour pixel pair, W = 2|E|, and a dim with zero spread gives I_d = 0.
   - A cell with fewer than 2 segments is degenerate: F = 0, and it is left out of the min and max.
   - Per chip: F = (V_max - V)/(V_max - V_min) + (I_max - I)/(I_max - I_min), with each term 0 when max == min.
   - The configuration with the largest mean F over all 281 chips is chosen. Ties are broken as in decision 1, with round(F, 4) and the LF median segment count.
   - If the chosen tau is the first or last grid value, N and m0 are kept, and the interior tau with the smallest mean over LF chips of `sum(variation_of_information(L(tau_{i-1}), L(tau_{i+1}), ignore_labels=()))` is chosen (ties to the larger tau).
   - The Spearman correlation between F and validation F1 over A6's grid is reported and never used.

4. **Span and edges are reported, never extended.**
   - **Span:** an arm passes if some configuration has a median segment count >= 1,000 over the scored chips and some has <= 10 (`results/val/span.json`). A failing arm is labelled "span-limited".
   - **Edges:** if the validation argmax sits on the first or last value of any axis other than month (categorical, never flagged), the arm is labelled "edge-limited (<axis>)". An edge-limited A1 adds "control under-searched" to every A6 - A1 number. An edge-limited C6 adds "baseline under-searched" to every A6 - C6 number.

5. **Cost rule (label-blind).**
   - `scripts/sweep_val.py --probe` runs every arm's segmentation and Espindola serially on the first 6 LF chips by sorted file_id, opening no mask.
   - It adds 3.1 ms per labelling for metrics, scales to 265 + 16 chips, and divides by 3.4.
   - If the projection exceeds 85 minutes, N = 6000 is dropped from A6, A1 and A6-LF, and "N cut by cost rule" replaces any N-edge flag.
   - The result is written to `results/val/cost.json`.

6. **Grids hashed before any sweep.** The project lead records the sha256 of `configs/grids.json` in the worklog before `--probe`. `sweep_val.py --grids-sha256 HEX` refuses to run on a mismatch, and also refuses if MemAvailable is under 4 GB.

7. **Freeze.** `scripts/select_params.py` writes `configs/frozen.json`. It is never overwritten; a re-freeze goes to `frozen_v2.json` with a worklog reason. It contains:
   - spec_sha256 and grids_sha256;
   - per arm, the parameters and mechanism (val-F1 | espindola | vi-stability | derived);
   - the edge, span and cost flags;
   - scored_val_chips and lf_chips, each with the sha256 of `"\n".join(ids)`;
   - code_files = {relpath: sha256} for every `src/fieldseg/*.py`, every `scripts/*.py` and `configs/grids.json`, using relative POSIX paths and no `__pycache__`;
   - code_sha256 = sha256 over the sorted relpaths of `path_bytes + b"\0" + file_bytes + b"\0"`.
   The project lead copies code_sha256 and the sha256 of frozen.json into the worklog. Later scripts verify every listed file byte for byte. This all happens before any test step exists.

8. **Floors.** Floors are derived from frozen A6:
   - FG side a = max(1, floor(sqrt(H*W/n) + 0.5)), with n = A6's per-chip segment count.
   - FS = A6's SLIC (N*, m0*) with no merge.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Sequential per-parameter tuning | Rejected | The Ward threshold's scale depends on N, so the choices interact. |
| OS/US-based selection or Waldner's Pareto rule | Rejected | Ambiguous direction, and a sign error picks the worst setting. |
| Label-free span extensions plus a label-informed edge extension (long design 5.3.a/c) | Rejected for week scale | Grids could change after numbers exist, and escalation could stall the week. Flags carry the information instead. |
| Silhouette as the label-free criterion | Rejected | On a spatial partition it penalises correctly separate same-crop fields. |
| Fixing A1's month to August from the gate | Rejected | phase0-spec B8 forbids any gate number becoming a parameter. |
| Fixed published constants for every parameter | Rejected | No published values exist for this imagery for most parameters. |
| **One joint validation scalar; Espindola for A6-LF; flags, not extensions; hashed grids; freeze before test** | **Proposed** | Auditable, label-blind wherever possible, and inside the 90-minute budget. |

## Consequences

**Positive:**
- Each parameter has exactly one mechanism and one data source.
- No grid changes after any number exists.
- The freeze is provable by hash.
- The sweep fits about 63 minutes, or about 36 minutes with N = 6000 cut.

**Negative / accepted risk:**
- An edge-limited or span-limited arm stays under-searched, and is labelled so.
- C6's grid may not reach 1,000 segments.
- Espindola is extrapolated from an urban VHR study, and its averaging over dims is this project's extension.
- The m0 and tau grids rest on two pilot chips.

## Validation

- `tests/test_select.py` S1-S5 pass. S1: V = 0.5 and I = -1 on [[1,1],[2,2]]; I = -3/28 on a 1x3 strip. S2: mean F = [1, 0.75, 0.25], so g = 0. S3: tie handling. S4: hash recipe. S5: edge flags, month never flagged.
- `results/val/selection.json` holds F1(g) for every configuration of every arm, and F(g) for A6-LF. Not yet written: no completed selection.
- `configs/frozen.json` exists and its hashes recompute. Not yet written.
- Data each parameter was set on: N, m0, tau, month, sigma_c, q_hi, sigma_g and k on the 265 scored French validation chips (images and masks); A6-LF's N, m0 and tau on the 281 LF validation images with no mask; the floors derived from frozen A6; the metric constants fixed a priori.
