# Week-scale build spec: training-free field delineation, AI4Boundaries France (validation stage)

**Status:** build authority from 2026-12-01 (docs/worklog.md). Where this file and
the long design draft (not included in this repository; "the long design") differ, this file wins. A rule cited as
"LD x.y" is carried over from the long design without change, apart from what is written here.
**Scope approved by Fatimah 2026-12-01:** week-scale; the Phase 0 spec and its verdict
(GO-WITH-CAVEATS, C1); six recomputed NDVI values per pixel; dropping the affected chips as the remedy
for the logged test reads (see the top entry of `docs/worklog.md`).
**This build stops at the validation freeze.** Nothing in it downloads, lists, sizes or opens a
test-split file, or reads `train.csv`, `val.csv` or `test.csv`. Every number it produces is a
validation **selection number**. It is never called a result.

## 1. Claim and naming

Headline arms are **"training-free, validation-tuned"**: no model is trained; free parameters are
selected on the 265 scored French validation chips (Section 2). Only the row **A6-LF** may carry the
word "label-free"; its name and every caption say: *"label-free selection: parameters chosen by an
internal criterion that reads no mask; the NDVI feature was chosen after the validation-label
separability gate, and the grids were fixed by authors who knew label-derived field-size
statistics."* "No ground truth at all" is never written. Forbidden unqualified: "unsupervised",
"label-free", "no ground truth"; "result" for any validation number; "phenology" in a one-liner.

## 2. Data and chip sets

Source: `manifest.select(records, country="FR", split="val")`, which returns 281 chips (no French val
chip is in `EXCLUDED_FILE_IDS`). Loading uses `fieldseg.io` only; **no new loader**.
**LF set** = all 281, sorted by file_id; **no mask is read** to form it; used only by A6-LF.
**Scored set** = LF set minus the 15 empty masks (`io.is_empty`; phase0 `mask_preflight_v2.json`) minus
**FR_16124** (25 extent pixels; `io.load_mask` raises M6), excluded by name in
`SCORED_EXCLUDE = {"FR_16124": "mask fails M6; Phase 0 waiver"}` (`select.py`): 265 chips, sorted by
file_id. Any other guard failure (C1–C6, M1–M6, alignment) on any val chip **halts** (LD 3.2.b).
Nodata, measured: all 281 val chips have 0 NaN and 0 exact zeros in B2/B3/B4/B8 (`image_qc` in both
`results/phase0/download_report_FR_val_*.json`); the Section 3 interpolation keeps the code total.

## 3. Feature (ADR 0009)

`stack = features.ndvi_stack(chip)` returns float64 (6, H, W). It is `io.ndvi(chip)` (NDVI recomputed
from B8 and B4; NaN where `io.valid_pixels` is False). Each pixel's NaN months are filled with
`np.interp(TIME_OFFSETS[bad], TIME_OFFSETS[ok], v[ok])`, which holds the nearest valid value beyond the
ends. A pixel with no valid month raises `UnusableChipError`. On val that halts; on test the chip is
excluded and logged. No temporal smoothing (LD 3.2.e). Shipped NDVI is never used by a method.

`f = features.feature(stack, months)` returns float64 (H, W, D): `stack[months]` moved to the last
axis, divided by `sqrt(D)` (LD 3.3.d), D = len(months). **No z-scoring.** NDVI already has one unit
across dates, so there is no scaling file. The A1 arm therefore has one scalar per pixel. That is the
approved feature's consequence, and it is stated in the limits (Section 8.3).

## 4. Arms

Every arm returns an **int32 (H, W) label raster, labels 1..n, sequential**
(`relabel_sequential(L, offset=1)[0]`; `assert L.min() >= 1`). Every arm partitions the whole chip.
There is no field/non-field step (LD 6.1). Connectivity is 4-neighbour everywhere (LD 4, preamble).
**A6 is the designated method by design. No score chooses it.**

| Arm | What it is | Free parameters | Configurations searched |
|---|---|---|---|
| **A6** | Track A on all six NDVI months, D = 6 | N, m0, τ | 3 × 3 × 37 = **333**, 3 axes |
| **A1** | Track A, identical code, one NDVI month, D = 1 | month, N, m0, τ | 6 × 333 = **1,998**, 4 axes |
| **C6** | CEWS-lite baseline on the same six NDVI months | σ_c, q_hi, σ_g, k | 2 × 3 × 3 × 21 = **378**, 4 axes |
| **A6-LF** | A6's grid, chosen by Espindola F on the LF set, no mask | N, m0, τ | 333 (same grid) |
| **FG** | Regular grid at A6's per-chip segment count | none (derived) | 0 |
| **FS** | SLIC of frozen A6 (N*, m0*), no merge | none (derived) | 0 |

The controlled test is **A6 vs A1**. The two arms share the track, the code, the selection rule and
the scoring, and differ only in the dates. A1's month is selected on val jointly with the other
parameters. phase0-spec B8 forbids taking August from the gate. C6 gets slightly more configurations
than A6 (378 vs 333). A6 got design work that C6 did not (the m0/r correction, the √D scaling); this
is stated beside every A6 − C6 number (LD 5.1.e).

### 4.1 Track A (`track_a.py`), LD 4.1 with these specifics
1. `r = f.max() − f.min()`. If `r == 0`, return `np.ones((H, W), int32)`.
2. `S = slic(f, n_segments=N, compactness=m0 / r, sigma=0, max_num_iter=10, convert2lab=False,
   enforce_connectivity=True, min_size_factor=0.5, max_size_factor=3, start_label=1, channel_axis=-1)`.
   An (H, W, 1) input works (measured).
3. `G = skimage.graph.RAG(S, connectivity=1)`. On every node set `n` (pixel count, float), `s` (D-vector
   feature sum, float64, from `np.bincount`) **and `labels = [u]`**. In scikit-image 0.20.0, RAG does
   not set `labels`, and without it `merge_hierarchical` raises `KeyError: 'labels'` (measured).
4. Edge weight = Ward increment `w(a,b) = n_a·n_b/(n_a+n_b) · ‖s_a/n_a − s_b/n_b‖²`.
5. `merge_hierarchical(S, G, thresh=np.inf, rag_copy=False, in_place_merge=True, merge_func,
   weight_func)`. `merge_func(g, src, dst)` appends `(src, dst, g[src][dst]['weight'])` and then adds
   src's n and s into dst. It runs before `merge_nodes`, so `weight_func(g, src, dst, nbr)` returns
   `{'weight': ward(dst, nbr)}` on the merged sums (0.20.0 source). The log has exactly
   `n_superpixels − 1` entries (assert).
6. **Replay** (LD 4.1 step 7). For threshold τ, k(τ) = the index of the first log entry with weight ≥ τ
   (the log length if none). Union-find the first k(τ) entries (src into dst), map S through the
   roots, relabel sequentially. Never filter by `weight < τ`: the sequence is not monotone. k(τ) does
   not decrease as τ rises, so an implementation may sweep the sorted τ incrementally.
- `n_segments = 6000` yields about 6,900 superpixels (measured: 6,901–6,956).

### 4.2 C6, CEWS-lite (`cews.py`)
This is a re-implementation of Watkins & van Niekerk's CEWS Steps 1–3 on six NDVI dates, with
scikit-image watershed. The label-dependent Step 4 (CART cropland) is omitted. It is always described
as "CEWS-inspired re-implementation", never "CEWS". Input: `stack` (6, H, W).
1. `E_t = canny(stack[t], sigma=σ_c, low_threshold=q_hi − 0.10, high_threshold=q_hi,
   use_quantiles=True)` for t = 0..5. `Q = mean_t E_t` (float64).
2. If `Q.max() == Q.min()`, return ones. Otherwise `Q01 = (Q − Q.min()) / (Q.max() − Q.min())`. This
   equals LD 4.2's z-score-then-rescale, and is written this way so rounding is fixed.
3. `Gs = scipy.ndimage.gaussian_filter(Q01, sigma=σ_g, radius=5)` (11 × 11 window). `s = Gs.std()`.
   If `s == 0`, return ones.
4. `h = k·s`. `markers = label(h_minima(Gs, h, footprint=generate_binary_structure(2, 1)),
   connectivity=1)`. If `markers.max() == 0`, return ones (one segment; LD 4.2 step 6).
5. `L = watershed(Gs, markers, connectivity=1, watershed_line=False)`, then relabel.
- k grid: `k = 2**(i/2)` for i = −14..6 (21 values). Measured on two val chips, from imagery only: the
  marker count reaches 1,218/1,425 at i = −16 and 775/907 at i = −8, with σ_c = 1, q_hi = 0.85,
  σ_g = 1. At i = 8 it is 0 (one segment), and ptp(Gs)/s was 4.1–8.7, so i = 6 (k = 8) is near the
  top. **C6 may not reach the ≥ 1,000 span bound. That is reported, not repaired (Section 6.3).**

### 4.3 Floors (`floors.py`), LD 4.3
- **FG:** `a = max(1, int(np.floor(np.sqrt(H*W / n) + 0.5)))`, where n = frozen A6's segment count on
  that chip. `label = (i // a) * ceil(W / a) + (j // a) + 1`. Edge blocks are truncated.
- **FS:** `relabel_sequential(S)[0]` with A6's frozen N* and m0*. No τ is involved.
- Wording rule (LD 4.3.b): if the paired CI of A6 − FG or A6 − FS (masked or unmasked) contains 0 or
  lies below it, write "A6 did not beat a <regular grid | unmerged SLIC> floor with the same segment
  count".

## 5. Evaluation (ADRs 0010, 0011). Raster space only, no polygon library.

Inputs: `pred` (int, H × W, a full partition), `extent` (bool), `field_id` (int). Reference
`R = where(extent, field_id, 0)`. **Each nonzero R value is one reference parcel, even when it is
multipart** (LD 7.10.a). Areas are pixel counts (EPSG:3035, 1 px = 100 m² exactly).

### 5.1 Scoring area (applied per chip, in this order; LD 7.2)
1. **Chip eligibility:** the chip is in the scored set (Section 2), so it is not empty and not
   excluded. On test, add: not guard-failed and not unusable (exclude-and-log). Eligibility is the
   same for every arm, so arms stay paired. `score_chip` raises `EmptyReferenceError` if `extent` has
   no pixel.
2. **Frame flag:** an object (parcel or segment) is frame-touching if any of its pixels is in row 0,
   row H−1, column 0 or column W−1.
3. **Matching:** contingency of (R ≠ 0, P). Matched iff IoU > 0.5 strictly. In integers:
   `3·|r∩p| > |r| + |p|`. |p| is unclipped (the whole segment, outside extent and frame included).
   Uniqueness (Kirillov Theorem 1) is asserted per chip.
4. **Eligible prediction:** `2·|p ∩ extent| > |p|` (φ > 0.5). A matched p is always eligible.
5. **Classification, frame rule first:** a matched pair with r frame-touching is excluded; otherwise it
   is a TP, whatever p's flag. An unmatched r is excluded if frame-touching, otherwise FN. An unmatched
   p is excluded if frame-touching. Otherwise, masked mode: FP if eligible, **void** if not. Unmasked
   mode: FP.
6. `frame_rule=False` (fixtures only) treats no object as frame-touching.

### 5.2 Headline (one number)
**Micro object F1 at IoU > 0.5, masked:** `F1 = 2·TP / (2·TP + FP_masked + FN)`, summed over chips.
1 is perfect. It is always printed with TP, FP_masked and FN, and with unmasked F1 beside it.
Citations: matching and micro aggregation follow the FTW code at commit `eba8740` (strict > 0.5).
Uniqueness: Kirillov et al. 2019, Theorem 1. Void rule: Kirillov et al. 2019, rule (2), with void =
outside the extent, threshold 0.5. FTW's `get_object_level_metrics` is not called: it fuses adjacent
parcels.

### 5.3 Field-level set (all micro, pooled over chips)
| Metric | Formula | Perfect | Source |
|---|---|---|---|
| Object P, R, F1 (masked; unmasked) | P = TP/(TP+FP), R = TP/(TP+FN), F1 as 5.2 | 1 | FTW `eba8740`; Kirillov 2019 |
| OS | `1 − Σ_r |r∩p*(r)| / Σ_r |r|` | 0 | Persello & Bruzzone 2010 (Y′); segmetric `59501ce` |
| US | `1 − Σ_r |r∩p*(r)| / Σ_r |p*(r)|` (|p*| unclipped) | 0 | same |
| SQ | mean IoU over TP pairs; never shown without TP/FP/FN | 1 | Kirillov 2019 |
| Count ratio | `(TP + FP_masked) / (TP + FN)`, pooled and per-chip median | 1 | descriptive; departs from LD 7.5.4 (see below) |
| Recall per size bin | `TP_b / n_b` | 1 | LD 7.13 |

- Count ratio departs from LD 7.5.4: its numerator also counts a frame-touching p matched to an inner r
  (a TP), so it derives exactly from the tuple. The per-chip median skips chips with TP + FN = 0.
- OS and US sum over scored reference parcels: those not frame-excluded, so TP + FN of them.
  `p*(r) = argmax_p |r∩p|`, ties to the smallest label after `relabel_sequential(P)`. Every table
  prints "OS, US: 0 = perfect; formula 1 − overlap/area".
- **Size bins** by the parcel's full area (all pixels of the ID): XS < 50 px (< 0.5 ha), S 50–199,
  M 200–999, L ≥ 1000. Scored parcels only.
- Sensitivity row: **macro** object F1 (the per-chip mean), skipping chips with a zero denominator, with
  the count of skipped chips printed.

### 5.4 Pixel-level set: boundary P, R, F1 (LD 7.4, 7.6)
- Boundary raster for any label image L: `B[i,j] = L[i,j] ≠ L[i,j+1] or L[i,j] ≠ L[i+1,j]` (right
  and down neighbours only; never past the edge). The same function is applied to R and to P. The
  shipped `boundary` layer and `find_boundaries` are not used.
- `EDT_R = distance_transform_edt(~B_R)`, or `+inf` everywhere if B_R is empty. The same for EDT_P.
- Counted pixels: `B & (i ≥ d) & (i < H−d) & (j ≥ d) & (j < W−d)`.
- Masked precision domain: `distance_transform_edt(~extent) ≤ d`. Predicted boundary pixels outside
  it are void.
- `BP = |{z ∈ B_P,counted[∩ domain] : EDT_R(z) ≤ d}| / |B_P,counted[∩ domain]|` (masked; unmasked).
  `BR = |{z ∈ B_R,counted : EDT_P(z) ≤ d}| / |B_R,counted|`. `BF = 2·BP·BR/(BP+BR)`. 1 is perfect.
- **d = 2 px is primary**, as `≤ 2.0` (a stated departure from Csurka's strict `<`). d = 1 and 3 are
  reported. Sources: Csurka, Larlus & Perronnin, BMVC 2013 (definition); Persello et al., RSE 2019
  (tolerance from resolution); ESA Sentinel-2 L1C Data Quality Report (registration ~1 px). Never
  "boundary F1 as used by Waldner & Diakogiannis".

### 5.5 Per-chip tuple, aggregation, CI (LD 7.12 a–c)
- Store numerators and denominators, never ratios. Keys: `TP, FP_masked, FP_unmasked, FN, n_void,
  n_pred_total, n_ref_frame_excl, n_pred_frame_excl, sum_iou_tp, os_num, os_den, us_den,
  TP_XS, TP_S, TP_M, TP_L, n_XS, n_S, n_M, n_L`, and for d in {1, 2, 3}:
  `bp_num_m_d, bp_den_m_d, bp_num_u_d, bp_den_u_d, br_num_d, br_den_d`. The counts-only fast path
  (sweeps) returns `TP, FP_masked, FP_unmasked, FN, n_pred_total` with identical values.
- **Chip bootstrap:** `chips = sorted(scored file_ids)`, n = 265. `idx = np.random.default_rng(20261201)
  .integers(0, n, size=(10000, n))`, drawn once per split, saved to `results/val/boot_idx.npy`, and
  reused for every arm, metric, bin and contrast. Each replicate re-pools the sums of its rows (with
  multiplicity). `CI = np.percentile(stat, [2.5, 97.5], method="linear")`. The point estimate comes
  from the full sample.
- **Paired Δ:** the same `idx` rows for both arms, and the CI is on the difference. Two separate CIs
  are never compared by eye.
- A ratio with denominator 0 is NaN. NaN replicates are dropped from that statistic, and the count is
  printed beside it. No Wilcoxon test.

### 5.6 The C1 statement: printed verbatim under every field-level table and figure
> **Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle):** with six NDVI
> dates, 59.7% of adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than
> within-parcel noise; with the best single date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin
> (core pixels: small 20–49, medium 50–199, large ≥ 200) reaches a lower CI bound of 60% (54.3%, 59.1%,
> 55.4%), so this table supports no field-level claim in any size bin. Heavy under-segmentation is
> expected. The gate bins are not this table's XS/S/M/L bins.

Source: `results/phase0/separability_v2.json` (`primary`, `by_size_bin`). Under-segmentation shows as
high US and a count ratio below 1. Neither is a defect of the evaluation.

## 6. Selection (ADR 0012)

### 6.1 One scalar
Every val-tuned arm (A6, A1, C6) maximises **pooled masked micro object F1 at IoU > 0.5 over the 265
scored chips**, jointly over its whole grid (LD 5.1.a–b). Ties (LD 5.1.c): the tie set is every g with
`round(F1, 4) == round(F1_max, 4)`. Break ties by (1) the smaller median `n_pred_total` over scored
chips; then (2) for Track A: N descending, τ descending, m0 descending, month ascending (A1); for C6:
k descending, σ_c descending, σ_g descending, q_hi descending. The plateau (within 0.01 of the
maximum) is drawn in the sensitivity figure and never changes the choice. **No winner is declared
between arms** (LD 5.1.f).

### 6.2 A6-LF: Espindola F, maximised (LD 5.2.a, 5.2.c)
For each LF chip and each g of A6's grid, `select.espindola_terms(f6, labels)` gives:
- `V` = mean over the D = 6 dims of `Σ_s n_s·var_s,d / Σ_s n_s` (`np.var`, ddof = 0).
- `I` = mean over dims of Moran's I of the segment means μ_s,d, unweighted by area:
  `I_d = (n_seg / W) · Σ_{(a,b)∈E} 2·z_a·z_b / Σ_s z_s²`, with `z_s = μ_s,d − mean_s μ_s,d`,
  E = the unordered pairs of distinct labels that meet across a 4-neighbour pixel pair, and
  W = 2·|E|. A dim with `Σ z² == 0` gives I_d = 0.
- `n_seg < 2` is a degenerate cell: F = 0, and it is left out of that chip's min and max.

Per chip, over the non-degenerate g: `F_V = (V_max − V)/(V_max − V_min)` and
`F_I = (I_max − I)/(I_max − I_min)`. Each is 0 for every g when max == min. `F = F_V + F_I`. Choose
the g with the largest mean F, dividing by all 281 LF chips. Ties are broken as in 6.1, using
`round(F, 4)` and the median segment count over the LF set. **Edge fallback:** if the chosen τ is the
first or last of the grid, keep N and m0 and choose the interior τ_i with the smallest mean over LF
chips of `sum(variation_of_information(L(τ_{i−1}), L(τ_{i+1}), ignore_labels=()))`. Ties go to the
larger τ. This criterion is written into `grids.json` before any sweep. The Spearman correlation
between mean F(g) and val F1(g) over A6's grid is reported and never used.

### 6.3 Grids, span and edges: report, never extend
| Parameter | Arm | Grid | Mechanism | Data read | Fallback |
|---|---|---|---|---|---|
| N (`n_segments`) | A6, A1 | {1500, 3000, 6000}; 6000 dropped only by the cost rule (Section 7) | val F1, joint | 265 val images + masks | argmax; ties 6.1 |
| m0 (effective compactness) | A6, A1 | {0.05, 0.16, 0.5} | same | same | same |
| τ (Ward threshold) | A6, A1 | `np.logspace(-3, 3, 37)` | same; replayed | same | same |
| month | A1 | {0..5} = Mar..Aug | same | same | ties: month ascending last |
| σ_c | C6 | {1.0, 2.0} | val F1, joint | same | argmax; ties 6.1 |
| q_hi (low = q_hi − 0.10) | C6 | {0.85, 0.90, 0.95} | same | same | same |
| σ_g (radius 5) | C6 | {1.0, 2.0, 3.0} | same | same | same |
| k | C6 | 2^(i/2), i = −14..6 | same | same | same |
| N, m0, τ | A6-LF | A6's grid | Espindola F, max | 281 LF images, **no mask** | VI-stability on τ |
| FG side a, FS (N, m0) | floors | derived | from frozen A6 | none new | n/a |
| IoU 0.5; d = 2 (1, 3); φ > 0.5 | eval | fixed | published (5.2–5.4) | none | never swept |

**Unit conversion.** LD grids were in 24-D z-units. The pooled NDVI pixel s.d. on the two pilot val
chips measured 0.169 and 0.180, so LD m0 {0.3, 1, 3} × 0.17 ≈ {0.05, 0.16, 0.5} and LD τ 10^−1..10^4
× 0.17² ≈ 3·10^−3..3·10²; the τ grid widens this by half a decade at each end. Pilot (m0 = 0.1, imagery
only): τ = 10^−3 gives 1,138–6,240 segments at D = 6 and 902–3,684 at D = 1; τ = 10^3 gives 1 segment
at both. All grid values are **[a priori, set from imagery-only pilot counts]**.
**Span check** (label-free; reads only `n_pred_total`): an arm passes if some g has a median segment
count ≥ 1,000 over the scored chips and some g has a median ≤ 10; written to `results/val/span.json`.
**No extension**: a failing arm is labelled "span-limited" in every table.
**Edges:** month is categorical and never edge-flagged (LD 5.3.c). If the val argmax sits on the first
or last value of any other axis, the arm is labelled "edge-limited (<axis>)"; no extension. If A1 is
edge-limited, every A6 − A1 number carries "control under-searched"; if C6 is, every A6 − C6 number
carries "baseline under-searched". If N was cut by the cost rule, "N cut by cost rule" replaces any
N-edge flag.

### 6.4 Freeze (before any test step exists)
`scripts/select_params.py` writes `configs/frozen.json` (never overwritten; a second freeze is
`frozen_v2.json` with a worklog reason). It holds: `spec_sha256` (this file) and `grids_sha256`; per
arm, the chosen parameters and mechanism (`val-F1` | `espindola` | `vi-stability` | `derived`); the
edge, span and cost flags; `scored_val_chips` and `lf_chips`, each with its sha256 over
`"\n".join(ids)`; `code_files` = {relpath: sha256} for every `src/fieldseg/*.py`, every `scripts/*.py`
and `configs/grids.json` (relative POSIX paths, no `__pycache__`); and `code_sha256` = sha256 over the
sorted relpaths of `path_bytes + b"\0" + file_bytes + b"\0"`. The project lead copies `code_sha256`
and the sha256 of `frozen.json` into the worklog. Later scripts verify every listed file
byte-for-byte, so files added after the freeze (the test scripts) do not break the check.

## 7. Cost, with the arithmetic

**Measured inputs.** (a) Lead designer, 2026-12-01, serial, BLAS 1 thread, FR_11390 and FR_12063,
m0 = 0.1: one full Track A log (SLIC + RAG + Ward merge to one region + a naive 37-τ replay) took
0.218–0.260 s at N = 1500, 0.333–0.338 s at N = 3000, 0.754–0.811 s at N = 6000; D = 1 cost the same as
D = 6. (b) Same session, C6: 162 configs (2 σ_c × 3 q_hi × 3 σ_g × 9 k) took 3.30 s and 3.48 s, about
21.5 ms per config. (c) research note 10: counts-only field metrics 3.1 ms per labelling; pool speedup
saturates at 3.4–4.1× for 4–12 workers (this spec uses **3.4×**); about 170 MB per worker. (d) Estimate,
not measured: Espindola terms 5 ms per labelling (the probe measures it). The 156 ms/chip figure in
research note 10 is Pool(8) throughput at an unrecorded N and is not used.

**Arithmetic.** Track A, 9 logs per month, slowest pilot run per N: `0.260 + 0.338 + 0.811 = 1.409 s`
per m0, `× 3 = 4.23 s`. **A6:** `4.23 + 333 × 3.1 ms + 333 × 5 ms = 4.23 + 1.03 + 1.67 = 6.93 s` per chip.
**A1:** `6 × 4.23 + 1,998 × 3.1 ms = 25.36 + 6.19 = 31.55 s`. **C6:** `378 × (21.5 + 3.1) ms = 9.30 s`.
Scored chip 47.78 s; LF-only chip (15 empties + FR_16124; A6 + Espindola) 5.90 s. Serial sweep
`265 × 47.78 + 16 × 5.90 = 12,756 s`; **on 6 workers `12,756 / 3.4 = 3,752 s ≈ 63 min`**. Frozen
evaluation: 6 arms × 265 chips × (≤ 0.8 s segmentation + ~30 ms full tuple) ≤ 1,320 s serial, about
7 min on 6 workers. Bootstrap and figures under 5 min. **Whole validation run ≈ 75 min, under 90.**

**Cost rule (label-blind; replaces LD 4.6.c).** `sweep_val.py --probe` runs the full segmentation and
Espindola for every arm, serially, on the first 6 LF chips by sorted file_id, **opening no mask**; it
adds 3.1 ms per labelling for metrics, scales to 265 + 16 chips and divides by 3.4. If the projection
exceeds **85 min**, N = 6000 is dropped from A6, A1 and A6-LF (the arithmetic gives about 36 min
without it). It writes `results/val/cost.json`; the sweep refuses to start without it. Memory: about
1 GB at 6 workers. Disk: sweep npz about 116 KB per chip (≈ 33 MB); no label raster is persisted
except for the figure chips.

## 8. Outputs

### 8.1 Tables (`results/val/tables.md` + `tables.json`), all titled "France validation (265 chips): selection numbers, not results"
**T1 Headline:** per arm, masked F1 [95% CI], unmasked F1 [CI], TP, FP_masked, FP_unmasked, FN,
n_void/n_pred_total, n_pred_frame_excl/n_pred_total, share of reference parcels frame-excluded.
**T2 Field-level:** P, R (masked, unmasked), OS, US, SQ, count ratio, macro F1, each with CI.
**T3 Pixel-level:** BP masked, BP unmasked, BR, BF at d = 2, then d = 1 and 3. **T4 Paired Δ, masked
and unmasked:** A6 − A1, A6 − C6, A6 − A6-LF ("what the validation labels bought"), A6 − FG, A6 − FS;
footnote "Parameters were selected on these same chips; the CIs ignore selection and are optimistic."
**T5 Recall per size bin:** per arm and bin, with n_b. **T6 How parameters were set:** the 6.3 table
plus chosen value, configurations searched, free axes, edge/span/cost flags. **T7 Label touch log**
(Section 14). T1, T2, T4 and T5 carry the C1 statement. Every table states: IoU > 0.5 strict;
masked/unmasked; directions (1 perfect; OS and US 0 perfect); n chips and n scored reference parcels;
how each arm's parameters were set.

### 8.2 Figures (`results/figures/val-*.png`)
1. `val-sensitivity.png`: A6 masked F1 vs τ, one line per (N, m0), and vs median segment count; row 2
   the same for A1 at its chosen month; chosen g and plateau marked.
2. `val-a1-months.png`: per month, A1's best val F1 (max over N, m0, τ), beside A6's chosen F1.
3. `val-size-bins.png`: recall per size bin, per arm, with CIs, annotated with n_b.
4. `val-examples.png`: 4 chips by `np.random.default_rng(20261201).choice(sorted scored ids, 4,
   replace=False)`: true colour (B4/B3/B2 of July, clipped to the chip's 2nd–98th percentile), then A6,
   A1, C6 boundaries over the reference boundaries.
5. **`val-stress.png`, the fragmented-field stress figure.** Chip fixed by rule: among scored chips
   with ≥ 20 non-frame reference parcels, the smallest median parcel area (ties: lowest file_id).
   Panels: true colour; reference boundaries; frozen A6, A1 and C6 boundaries over the reference;
   histograms of reference parcel areas and A6 segment areas (log x) with lines at 50, 200 and 1,000 px;
   the count ratio. Caption: "France validation chip chosen by a fixed rule that reads validation
   labels; parameters frozen; selection data, not a result; French parcels, not the smallholder case."

**Caption rules (every figure):** the split and "selection numbers, not results"; how each arm's
parameters were set; IoU > 0.5 strict, masked or unmasked; n chips and n parcels; the direction of every
metric shown; the C1 statement on figures 1, 3, 4 and 5; project rule 3 (README.md) ("large French parcels
validate the pipeline; they do not settle the fragmented case"); viridis-family sequential colours,
diverging only for signed differences, never rainbow.

**Run outputs:** `results/val/cost.json`, `span.json`, `selection.json` (each arm's F1(g), ties,
plateau, edges, Espindola F(g), Spearman), `results/val/sweep/<arm>/<file_id>.npz`,
`results/val/tuples/<arm>.npz`, `results/val/boot_idx.npy`, `configs/frozen.json`.

### 8.3 Limits written with the tables (fixed list)
The C1 statement; masked scoring is optimistic (unmasked beside it); labels are farmer declarations
and 8.8% (8-conn) / 15.4% (4-conn) of IDs are multipart; A1 is one NDVI scalar per pixel, so A6 vs A1
tests dates of NDVI, not one multispectral image against six; val CIs ignore selection; the size-only
and aggregate test reads are disclosed (worklog); FR_16124 is excluded by name; France only, 2019, one
season; C6 votes over NDVI only, not over all bands as CEWS does.

## 9. Test protocol: written here, **not executed and not coded in this build**

Preconditions, all unmet today and all checked by code before any test request: **P1** `docs/worklog.md`
holds a line beginning `GO test-read (Fatimah, `; **P2** it holds a line beginning
`SCRATCH-INVENTORY test-files-removed (Fatimah, ` (LD 3.1.d; the `/tmp` scratch still holds SI_1696);
**P3** `configs/frozen.json` exists and every `code_files` hash recomputes; **P4** `predict_test.py`
and `evaluate_test.py` exist, the lead reviewer has reviewed them against this section, and their sha256 values are
in the worklog; **P5** `download.py` has gained `--kind images|masks` (a deferred change no one owns
in this build).

1. **Predict.** Download the French test **images only**:
   `manifest.select(..., split="test", allow_test=True, reason=..., access_log=<root>/docs/test-split-access.log)`
   returns 296 chips after `EXCLUDED_FILE_IDS`. `predict_test.py --frozen configs/frozen.json` runs
   A6, A1, C6, A6-LF, FG and FS with the frozen code. It writes `np.savez_compressed` label rasters and
   a sha256 manifest to `results/test/predictions/`. It refuses to run if any test mask exists on
   disk, and it never builds a mask path. The manifest's sha256 (h_pred) goes into the worklog.
2. **Score: one logged read.** Download the masks. `evaluate_test.py --predictions-sha256 <h_pred>`
   appends `{read: 1, utc, code_sha256, h_pred, status: "started"}` to `results/test/test_reads.jsonl`
   **before opening any mask**. It then runs every mask guard (failures excluded and logged
   identically for every arm), excludes and counts empty chips, scores only from the hashed
   predictions with the same tuple, bootstrap (`default_rng(20261201)` over sorted scored test ids) and
   tables, and appends `status: "completed"`. Any invocation that opens a mask is the read, crash included. A second read needs Fatimah's go, and
   both outputs are reported.
3. **H1 decision (on test only).** Take the paired chip-bootstrap CI of Δ = F1(A6) − F1(A1), masked
   and unmasked: SUPPORTED if CI_low > 0, NULL if the CI contains 0, REVERSED if CI_high < 0. The declared verdict is the less favourable of masked and unmasked; both are printed. The wording
   follows LD 2.5 (NULL and REVERSED sentences) and LD 2.2.c (no secondary metric qualifies the
   verdict). A6 − C6 quotes the less favourable of masked and unmasked to A6, with the LD 2.3.b
   sentence if C6 wins. Floors follow LD 4.3.b.

## 10. File ownership and interfaces (no overlap; nobody edits `io.py`, `manifest.py`, `download.py`, `__init__.py`, `tests/conftest.py`, `src/fieldseg/README.md`)

Scripts and tests start with `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))`
and run as `python3 -I -B <script> <args>`. Tests run as `… -I -B -m pytest
"<root>/tests/<file>"`. They are synthetic only: no data/raw, no network. New tests may import
conftest helpers. Workers set `OMP_NUM_THREADS = OPENBLAS_NUM_THREADS = MKL_NUM_THREADS = 1` before
importing numpy and use `threadpoolctl.threadpool_limits(1)`; at most 6 processes, fork context.

**SEG** owns `src/fieldseg/features.py`, `track_a.py`, `cews.py` and `floors.py`, and
`tests/test_features.py`, `test_track_a.py`, `test_cews.py` and `test_floors.py`.
```python
# features.py
class UnusableChipError(Exception): ...
def ndvi_stack(chip: io.Chip) -> np.ndarray                    # float64 (6,H,W), Section 3
def feature(stack: np.ndarray, months: Sequence[int]) -> np.ndarray   # float64 (H,W,D) / sqrt(D)
# track_a.py
@dataclass(frozen=True)
class MergeLog: S: np.ndarray; src: np.ndarray; dst: np.ndarray; weight: np.ndarray  # S int32 >=1; others (K,)
def superpixels(f: np.ndarray, n_segments: int, m0: float) -> np.ndarray     # int32, labels >= 1
def merge_log(f: np.ndarray, S: np.ndarray) -> MergeLog
def replay(log: MergeLog, taus: Sequence[float]) -> list[np.ndarray]       # int32 rasters, input order
def segment_track_a(f, n_segments, m0, tau) -> np.ndarray
# cews.py
def c6_surface(stack: np.ndarray, sigma_c: float, q_hi: float, sigma_g: float) -> np.ndarray | None  # Gs; None if Q constant
def c6_from_surface(Gs: np.ndarray | None, k: float) -> np.ndarray
def segment_c6(stack, sigma_c, q_hi, sigma_g, k) -> np.ndarray
# floors.py
def floor_grid(shape: tuple[int, int], n_target: int) -> np.ndarray
def floor_slic(f: np.ndarray, n_segments: int, m0: float) -> np.ndarray
```
**EVAL** owns `src/fieldseg/metrics.py` and `aggregate.py`, and `tests/test_metrics.py` and
`test_aggregate.py`.
```python
# metrics.py
SIZE_BIN_EDGES_PX = (50, 200, 1000); D_TOL = (1, 2, 3); TUPLE_KEYS: tuple[str, ...]  # Section 5.5
class EmptyReferenceError(ValueError): ...
def boundary_raster(L: np.ndarray) -> np.ndarray                                   # bool
def boundary_counts(pred, extent, field_id, d: int) -> dict[str, int]          # bp/br nums+dens, any d >= 0
def score_chip(pred: np.ndarray, extent: np.ndarray, field_id: np.ndarray, *,
               frame_rule: bool = True, counts_only: bool = False) -> dict[str, int | float]
# aggregate.py
METRICS: dict[str, Callable[[dict[str, float]], float]]   # name -> f(summed tuple); NaN on zero denominator
def stack_tuples(rows: list[dict]) -> dict[str, np.ndarray]                    # per-chip arrays, chip order kept
def pooled(table: dict[str, np.ndarray], metric: str) -> float
def boot_indices(n: int, B: int = 10000, seed: int = 20261201) -> np.ndarray
def bootstrap_ci(table, idx, metric) -> tuple[float, float, float, int]        # point, lo, hi, n_nan
def paired_delta_ci(table_a, table_b, idx, metric) -> tuple[float, float, float, int]
def macro(table, metric="F1_masked") -> tuple[float, int]                       # mean, n_skipped
```
`METRICS` names: `F1_masked, F1_unmasked, P_masked, P_unmasked, R, OS, US, SQ, count_ratio,
recall_XS..recall_L, BP_m_d, BP_u_d, BR_d, BF_d` (d = 1, 2, 3; BF uses BP_m).

**DRIVER** owns `src/fieldseg/select.py`, `configs/grids.json`, `scripts/sweep_val.py`,
`select_params.py`, `evaluate_val.py`, `make_figures.py`, `tests/test_select.py`, and every file under
`results/val/` and `results/figures/val-*`, and `configs/frozen.json`.
```python
# select.py
SCORED_EXCLUDE = {"FR_16124": "mask fails M6; Phase 0 waiver"}
def espindola_terms(f: np.ndarray, labels: np.ndarray) -> tuple[float, float, int]   # V, I (nan if n<2), n_seg
def espindola_select(V, I, nseg) -> np.ndarray          # arrays (chips, G) -> mean F per g (Section 6.2)
def vi_fallback(label_sets: list[list[np.ndarray]]) -> int   # [chip][tau] -> interior index
def argmax_with_ties(score, median_count, tiebreak_keys) -> int
def edge_flags(grid: dict, chosen: dict) -> dict[str, bool]
def code_hash(root: Path, relpaths: list[str]) -> tuple[str, dict[str, str]]
```
`grids.json` holds exactly the Section 6.3 grids (τ as the explicit 37-float list), the enumeration
order (Track A: month, N, m0, τ, outermost first; C6: σ_c, q_hi, σ_g, k), the span bounds, the cost
rule, the Espindola and VI definitions by name, the seeds and B. The project lead writes its sha256
into the worklog before `--probe`. `sweep_val.py --grids-sha256 HEX` refuses on a mismatch. It also
refuses if `MemAvailable` is under 4 GB, and it resumes by skipping chips whose npz exists with the
same hash.

## 11. Synthetic tests (expected values worked by hand; the lead reviewer reviews before code)

**EVAL `test_metrics.py`.** Run with `frame_rule=False` unless stated. "Full" means extent all 1.
| # | Input | Must hold |
|---|---|---|
| E1 | 8×8 full; R: cols 0–3 = 2, 4–7 = 5; P identical (labels 1, 2) | TP 2, FP 0, FN 0; F1 1; OS = US = 0; SQ 1; at d = 2, BP = BR = 1 (4 counted px each) |
| E2 | 8×8 full; R all 3; P = four 4×4 quadrants | IoU 0.25 each; TP 0, FN 1, FP_m 4, FP_u 4; OS 0.75, US 0; count ratio 4 |
| E3 | 8×8 full; R cols 0–3 = 2, 4–7 = 4; P all 1 | IoU 0.5 exactly, so no match; TP 0, FN 2, FP 1; OS 0, US 0.5 |
| E4 | 8×8; extent cols 0–3 (R = 2), cols 4–7 not extent; P all 1 | φ = 0.5, so void: FP_m 0, n_void 1, FP_u 1; FN 1; US 0.5; OS 0 |
| E5 | 10×10; extent cols 0–1 (R = 7, 20 px); P all 1 | IoU 0.2; φ 0.2; FN 1, FP_m 0, n_void 1, FP_u 1 |
| E6 (frame on) | 8×8 full; R: rows 2–5 × cols 2–5 = 9, rest = 3; P: rows 0–5 × cols 2–5 = 1, cols 0–1 = 2, cols 6–7 = 3, rows 6–7 × cols 2–5 = 4 | (9, 1) IoU 16/24, so TP 1 (only p touches the frame); R3 and P2–P4 excluded; FN 0, FP 0; n_ref_frame_excl 1, n_pred_frame_excl 3; F1 1. With `frame_rule=False`: TP 1, FN 1, FP_m 3, F1 = 1/3 |
| E7 | 16×16 full; R cols 0–7 = 2, 8–15 = 3; P split at cols 0–8 / 9–15 | d = 1: BP = BR = 1 (14 counted px each); d = 0: BP = BR = 0, BF NaN |
| E8 | E6 with P labels mapped 1→40, 2→7, 3→12, 4→3 | every tuple value identical to E6 |
| E9 | extent all 0 | `score_chip` raises `EmptyReferenceError` |
| E10 | 8×8; extent cols 0–2 and 5–7, both R = 4; P: cols 0–2 = 1, cols 3–7 = 2 | 1 reference parcel; IoU(4,1) 0.5 and IoU(4,2) 0.375, so no match; FN 1, FP_m 2; p* = 1 (tie at 24, smallest label); OS 0.5, US 0 |
| E11 | Size bins: parcels of 49, 50, 199, 200, 999 and 1000 px | bins XS, S, S, M, M, L |
| E12 | E1 with P all 1 | B_P empty: BP NaN; BR 0 (4 counted R px, EDT_P = inf); BF NaN |
| E13 | Direction: split one correct parcel of E1 into two | OS rises; merging E1's two parcels raises US |
| E14 | counts_only on E2, E6 | the 5 keys equal the full tuple's |

**EVAL `test_aggregate.py`.** A1: 5 chips, each (TP, FP_m, FN) = (2, 1, 1): F1 0.6667, CI width 0.
A2: chip A (1, 0, 0), chip B (1, 9, 0): micro F1 = 4/13 = 0.3077; chip B's F1 = 2/11, so macro =
(1 + 2/11)/2 = 13/22 = 0.5909. A3: chip A (1, 1, 0), chip B (0, 0, 0): micro 2/3; macro 2/3 with
n_skipped 1. A4: `boot_indices(3, B=4)` equals `default_rng(20261201).integers(0, 3, size=(4, 3))`.
A5: `paired_delta_ci(t, t, …)` returns (0, 0, 0, 0). A6: when only chip 0 has TP + FP + FN > 0,
n_nan = the number of replicates that never draw index 0.

**SEG.** **F1:** one pixel's NDVI is 0.2 at month 1, invalid at month 2 (B8 = 0), 0.5 at month 3; the
stack at month 2 is `0.2 + 0.3·30/61 = 0.347541` (tol 1e-6); month 0 invalid with month 1 = 0.2 gives
0.2; a pixel invalid at all months raises `UnusableChipError`. **F2:** `feature(stack, range(6))` equals
`moveaxis(stack, 0, −1)/√6`; `feature(stack, (3,))` equals `stack[3][..., None]`. **T1 (Ward log):**
S = `[[1,1,2,2],[1,1,2,2],[3,3,4,4],[3,3,4,4]]`, D = 1, block values 0.0, 0.1, 1.0, 1.3. Log weights
`np.allclose` [0.02, 0.18, 4.84] (float64 gives 0.020000000000000004, 0.18000000000000005,
4.839999999999999, so never put τ on a weight); the pushed {1,2}–3 = 2.40667 and {1,2}–4 = 4.16667
are invalidated when {3,4} merges. Replay counts: τ 0.01 → 4, 0.05 → 3, 1 → 2, 4 → 2, 5 → 1; at τ = 1
the partition is top/bottom. **T2:** on a seeded synthetic 32×32×2 image, `replay` equals a fresh
`merge_hierarchical(thresh=τ)` at 6 τ up to relabelling (`sum(variation_of_information(a, b,
ignore_labels=())) == 0`). **T3:** segment count non-increasing in τ; int32, min 1, sequential.
**T4:** `superpixels(2·f, N, 2·m0) == superpixels(f, N, m0)` exactly (m0/r invariance). **C1:** a
constant stack gives all ones. **C2:** `segment_c6(2·stack) == segment_c6(stack)`. **C3:**
k = 2·ptp(Gs)/Gs.std() gives one segment (h > ptp). **C4:** int32, min 1, sequential, shape kept.
**G1:** `floor_grid((256,256), n)`: n = 256 → a = 16, 256 labels; 100 → a = 26, 100 labels; 1 → 1;
65,536 → 65,536. **G2:** `floor_slic` equals `relabel_sequential(superpixels(...))[0]`.

**DRIVER `test_select.py`.** **S1:** Espindola terms on `[[1,1],[2,2]]`, f = [[0,2],[4,4]] (D = 1):
V = 0.5, I = −1; on the strip [[1,2,3]], f = [0,1,5]: V = 0, I = −3/28 = −0.107143; adding a constant
second dim halves I; one segment gives I = NaN, n_seg = 1. **S2:** `espindola_select`: chip 1 V = [1,2,3],
I = [0.5,0.1,0.3] → F = [1, 1.5, 0.5]; chip 2 V = [2,2,–], I = [0.2,0.4,–] with g2 degenerate →
F = [1, 0, 0]; means [1, 0.75, 0.25] → g = 0. **S3:** F1 0.41234 and 0.41231 tie at 4 decimals; the
smaller median count wins; at equal counts the larger N wins. **S4:** `code_hash` equals a hand-built
sha256 over two tmp files and changes when one byte changes. **S5:** `edge_flags` flags N = 6000 as edge,
τ = grid[5] as interior, and never flags month.

## 12. Build order (five working days, one engineer; SEG and EVAL in parallel)

| Day | Work | Exit |
|---|---|---|
| 1 | SEG features + track_a; EVAL metrics. Fixtures first | F1–F2, T1–T4, E1–E14 pass |
| 2 | SEG cews + floors; EVAL aggregate; DRIVER select.py + grids.json (sha256 to worklog) | all synthetic tests pass; 138 old tests still pass |
| 3 | DRIVER sweep_val.py: `--probe` (cost.json), then the full sweep (`free -g` ≥ 4 GB first, 6 workers) | 265 + 16 chip npz files; probe and wall time logged |
| 4 | select_params.py → span.json, selection.json, frozen.json (hash to worklog); evaluate_val.py; make_figures.py | T1–T7, 5 figures, frozen.json hash recomputes |
| 5 | Lead review of the outputs against this spec; ADR transcription (documentation writer) | review verdict in worklog |

Phase gate inside day 3: on FR_11390, `replay` equals a fresh `merge_hierarchical` at 6 τ (T2 on real
imagery, imagery only).

## 13. Cut or deferred from the long design (reason)

1. **Amean.** Not in approved scope; gate ΔShape CI_low = 0.171 > 0, so C3 is not triggered; H1 needs only A6 vs A1.
2. **24-D reflectance feature, frozen z-scaling (`scaling.json`, `freeze_scaling.py`), PCA, F9.** Replaced by approved NDVI (ADR 0009), which needs no scaling statistics.
3. **Frozen-space gate (LD 12.a).** The NDVI gate is now the gate in the method's own feature.
4. **C6-LF, C6-LF-Esp.** Exactly one label-free row (A6-LF) is kept.
5. **IF-TIME tier: C1, KM/GMM, Track B, multi-country, multipart-split row, web demo.** Week scope; deferred.
6. **Slovenian stress set and OOD row.** Need a new download and another split's masks; replaced by the fixed-rule French val stress chip.
7. **Block bootstrap, val–test exposure Gap, four-way H1 verdict.** Need test geometry; verdict reduced to masked/unmasked.
8. **Holm family, stratified tertile analysis (LD 2.3, 2.5.a), per-parcel cache.** One secondary contrast (A6 − C6) remains.
9. **Span extensions and the label-informed edge extension (LD 5.3.a, 5.3.c).** Replaced by flags, so no grid changes after any number exists.
10. **12 h cost cut.** Replaced by the 85-minute probe rule (Section 7).
11. **S-empty, frame-off and unweighted-OS/US sensitivity rows.** Week budget.
12. **Hero F1, pipeline F2, F5 test forest plot, F10 label-ceiling crops.** Write-up stage; the test is not run.
13. **Read slot 2, `frozen_read2.json`.** One logged read.
14. **Test scripts, `download.py --kind`, P-checks in code.** Written after the freeze, on Fatimah's go.
15. **Report, slides, README, syllabus table (Phase 5).** Outside this build.

## 14. Label touch log (rows; extended, never shortened)

| What | Labels read (split) | Used for | Revisited after a score? |
|---|---|---|---|
| Research-sweep reads (five) and three size-only image reads | test | nothing chosen; remedy = 4 chips excluded (Fatimah 2026-12-01); the rest are disclosed | n/a |
| Grid and bin constants (LD Appendix B) | train, val, test size statistics known to the authors | N grid, bins, span bounds | no |
| Pilot counts and NDVI s.d. on FR_11390, FR_12063 | **none** (imagery only) | τ, m0 and k ranges | no |
| Phase 0 gate | FR val masks | building Track A; choosing NDVI; C1 wording | no |
| Mask guards; FR_16124 exclusion; empty rule | FR val masks | scored set | no |
| Val objective | FR val masks | A6, A1, C6 parameters | no |
| Stress-chip rule | FR val masks | figure 5 only | no |
| A6-LF selection | none | A6-LF parameters | no |
