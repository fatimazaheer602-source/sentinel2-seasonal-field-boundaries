# 0013. Full-scope build: five label-free rows, 255 scored chips by the chip rule, one logged grid extension, and the added arms and statistics

**Status:** Proposed (2026-12-01). Number proven free by `ls docs/decisions/` on 2026-12-01 (last existing: 0012). Supersedes in part ADR 0003 clause 3, ADRs 0010 and 0011 (the scored-chip count 265 and the chip-set definition), and ADR 0012 clause 4.
**Phase:** full-scope build (after Phase 0; see docs/worklog.md)
**Deciders:** Fatimah (the week cap lifted, the chip-rule delegation, one logged grid extension accepted, scikit-learn, xarray, venv and demo added, all 2026-12-01, worklog); the lead designer of `docs/design/build-spec-full.md` for the specifics below, open to Fatimah's overrule.

## Context

- Fatimah lifted the week cap on 2026-12-01 and asked for scikit-learn used for real, xarray where it earns its place, a pip venv and the Django + Leaflet demo. `docs/design/build-spec-full.md` became the build authority.
- The week sweep halted on 12 French validation chips that have pixels with no valid month in all six dates. Fatimah delegated the remedy. The project lead ruled that such chips are excluded on every split (worklog "Fatimah's rulings on the halted sweep").
- Fatimah accepted one logged grid extension. That decision came after a reviewer had read the superseded 255-chip rehearsal's selected parameters and edge flags in `/tmp/drv_full` (label-touch row R15). The extension values are the long design's Rule 5.3.c values, fixed before any score existed.
- Four ADRs now conflict with the build spec. ADR 0003 clause 3 allows only A6-LF to be called label-free. ADRs 0003, 0010 and 0011 fix 265 scored chips. ADR 0012 clause 4 says span and edges are reported, never extended, and rejects silhouette as a label-free criterion.

## Decision

1. **Label-free rows (supersedes ADR 0003 clause 3).** Five rows may carry "label-free": A6-LF, C6-LF, C6-LF-Esp, KM-LF and GMM-LF, each with the build spec's Section 1 caption. Their selection reads no mask and no label-derived file: their criteria are written to `results/val-full/sweep/LF/` before any mask opens, and `select_lf.py` is guarded by an audit hook plus an h5py wrapper (h5py raises no `open` audit event). They select on base grids only and are never extended.
2. **Chip sets (supersedes the 265 of ADRs 0003, 0010 and 0011).** The chip rule excludes a chip from every chip set, on every split, if any pixel has no valid month in all six dates. It reads images only and logs exclusions by name (12 on France validation). The LF set has 269 chips. The scored set has 255 (LF minus 13 empty masks minus FR_16124). Validation tables are titled "France validation (255 chips)".
3. **One logged grid extension (supersedes ADR 0012 clause 4).**
   - It runs once, after the first full sweep and pass-1 selection, to every tuned arm by one fixed rule.
   - Triggers: an edge trigger that reads validation F1, and a span trigger on counts over the label-derived scored set.
   - The values are exact expressions stored in `grids-full.json` before any sweep.
   - It is proven single by the append-only `extension_runs.jsonl`, one worklog `EXTENSION` line, and hash equality checked at selection and at `verify_frozen`.
   - Its cost cap is 120 min, with a fixed cut order that never halts.
   - After it, an edge optimum is only flagged.
   - It is declared label touch R23, with R15's provenance disclosed.
4. **Added arms.** Amean (restored after reading the R12 gate numbers; declared). C6-LF and C6-LF-Esp. KM and GMM: per-pixel KMeans (n_init 10) and a GaussianMixture initialised from KM's best-of-10 assignment, 4-connected components, then a minimum-mapping-unit merge a in {1, 4, 9, 16, 25, 49}, 66 configurations each. KM-LF and GMM-LF. SKW, scikit-learn connectivity-constrained Ward on frozen A6's superpixels. Track B, a dissimilarity surface plus watershed. E1, C6 on one date. X@base derived rows for like-for-like "what the labels bought" contrasts.
5. **Silhouette (answers ADR 0012's rejection).** ADR 0012 rejected silhouette because, on a spatial partition, it penalises correctly separate same-crop fields. KM-LF computes silhouette on feature-space cluster assignments, never on connected components, so that objection does not apply. Two fields of the same crop in one cluster are exactly what a feature-space clustering should report.
6. **Statistics.**
   - Holm family S, fixed: A6 - Amean, Amean - A1 and A6 - C6 in masked object F1. Its caption declares that the Amean row was cut and restored after reading R12.
   - H1 has four computations (tile and block bootstrap, masked and unmasked), and the declared verdict is the least favourable of the four.
   - The block bootstrap links chips within a 2,560 m gap; seed 20261202.
   - Descriptive contrasts carry budget notes generated from `frozen.json`.
   - The stratified analysis is exploratory.
7. **Test protocol.** It is coded and rehearsed on all 269 LF validation chips. The rehearsal compares `report.comparable_keys` bitwise. The test split stays closed until Fatimah's GO.

## Considered alternatives

| Option | Verdict | Why |
|---|---|---|
| Keep ADR 0003's single label-free row | Rejected | Fatimah asked for scikit-learn and fair baselines. The extra label-free rows show what labels bought for each family, at no cost to the headline claim. |
| Patch the 12 nodata chips by interpolation across chips or a cropland mask | Rejected | Needs new method design and could favour an arm. Excluding costs 12 of 281 chips and reads images only. |
| No extension (ADR 0012 clause 4 as written) | Rejected by Fatimah's 2026-12-01 ruling | Under-searched arms would stay under-searched. |
| Repeated extensions until no edge | Rejected | Unbounded label-informed search. |
| GMM n_init = 10 | Rejected for now, open to overrule | About ten times GMM's measured 11.37 s per chip, which projects over 240 min and would cut E1. Initialising from KM's best-of-10 assignment gives equal init effort at about one fit's cost. |
| Silhouette on connected components | Rejected | ADR 0012's objection applies there. |
| **This ADR** | **Proposed** | It keeps every sentence of the weak claim true and auditable, with every label touch declared. |
| Do nothing | Rejected | The build would breach ADRs 0003, 0010, 0011 and 0012. |

## Consequences

**Positive:**
- The ADRs and the build authority agree.
- Every label touch, including the R12-driven Amean restoration and the post-R15 extension decision, is declared in `configs/label_touch.json` and T7.
- The scikit-learn rows answer "what does SLIC + Ward buy" fairly: they get a minimum mapping unit, equal init effort and budget notes.

**Negative / accepted risk:**
- The extension reads validation F1, so the extended arms' selection is more optimistic. Like-for-like X@base rows and budget notes disclose this.
- The decision to allow an extension came after a reviewer read superseded rehearsal outputs. This is disclosed, and cannot be undone.
- 12 validation chips are lost to the chip rule.

## Validation

- Tests: D2-D5 and D15 (extension rules and single use), D17 (label-free isolation), D10 and D10b (rehearsal exactness), K8-K10 (MMU merge and GMM init), X4 (effective-grid assembly), L1 (label-touch rows R01-R30).
- Every tuned parameter is set on the 255 scored French validation chips. Every label-free parameter is set on the 269 LF chips' images with no mask. No test-split score informs any choice (ADR 0003 clauses 1, 2 and 4 stand).

## Addenda (2026-12-01, before the sweep)

### Addendum 1: pre-registered flag disclosure in budget notes

Each contrast prints a budget note from `contrasts.budget_note(frozen, a, b)`. After the configs-and-axes line for each side, the note adds a "Flags:" clause. That clause repeats, prefixed with the arm's name, every flag in either arm's `frozen.json` entry that contains "under-search", "cost rule", "cost-cut", "edge-limited", "span-limited", "bounded axis" or "extension cut". So every edge-limited, span-limited, bounded-axis and extension-cut flag of either side appears on the contrast. It also adds the propagation lines of Section 10.4:

- A1 or Amean edge-limited or cost-cut: "control under-searched", plus "control grid cut by cost rule" when cost-cut.
- C6: "baseline under-searched".
- E1, on C6 - E1: "control under-searched".

For B, KM and GMM against an A6-family arm (among the defined contrasts: A6 - B, A6 - KM, A6 - GMM), the note always prints "<arm>: opponent under-searched", whatever their flags. This is structural: their grids cannot reach A6's segment-count range, and their extensions are the first cut in the fixed cut order. Flags that limit no search, such as "choice unchanged by the extension", are not repeated.

This is disclosure only. `budget_note` is called only from `report.py`, after the freeze, and reads `frozen.json`. It changes no grid value, extension value, trigger, cut order, selection or score.

### Addendum 2: recorded deviation in `cews.c6_surface`

WS 4.2 step 1 says E_t = canny(stack[t], ...) for every t, with Q = mean_t E_t. As implemented, a date whose NDVI is constant over the whole chip (stack[t].max() == stack[t].min()) gets no canny call and contributes E_t = 0, but still counts in the divisor (6 for C6, 1 for E1). The reason: with use_quantiles=True both thresholds are quantiles of the gradient magnitude, and on a constant image floating-point residue from the Gaussian smoothing can make canny mark spurious edges. Measured in the venv (scikit-image 0.20.0, 256 x 256, 48 constant values):

- canny marked no pixel at sigma_c 0.5, 1 or 2, for any q_hi;
- at sigma_c 4.0 it marked up to about 8,800 pixels for q_hi 0.90 (9 of 48 values) and q_hi 0.95 (36 of 48).

Keeping the date in the divisor changes nothing beyond rounding, because step 2 min-max normalises Q. When it can change output: only on a chip with a date that is exactly constant over all 65,536 pixels, and only at sigma_c = 4.0 with q_hi 0.90 or 0.95. That value is in C6's and E1's effective grids whenever the sigma_c extension fires, which is whenever C6 or E1 runs. There, the spec-literal path would add spurious edge votes. For E1 on such a date, the spec-literal path would segment rounding noise where the implementation returns one segment. C6-LF (sigma_c 1) and C6-LF-Esp (base grid, sigma_c 1 or 2) cannot differ on this evidence, and Track B uses no canny. Whether any chip has such a date is not asserted here; the chip rule does not exclude one.

### Addendum 3: `select_lf.py` inputs

Sections 6.10 and 10.2 list `results/val-full/sweep/LF/`, the LF ids of `configs/chipsets.json`, and chip images. As implemented, `select_lf.py` also reads three more inputs.

- `configs/grids-full.json`: its sha256 must equal `--grids-sha256`, and it supplies the base axes.
- `results/val-full/cost.json`, the label-blind probe output, written before any mask was opened. The script uses two fields from it:
  - `arms_run`: which label-free rows run. It is also part of the resume key.
  - `n6000_cut`: whether N = 6000 is in A6-LF's base grid, as for every Track A arm under Section 11.3.
- The bytes of the resume-key files, through `select.make_key_fn`, which hashes them to refuse an LF npz produced by other code or grids: `src/fieldseg/{io, manifest, features, track_a, cews, trackb, skarms, metrics, select}.py`, `scripts/sweep_val.py`, `configs/grids-full.json` and `configs/chipsets.json`. These source files are hashed as bytes, not imported.

These are allowed inputs: none is a mask, a label-derived score or a count. `chipsets.json` is parsed whole, but only `lf.ids` is used. Its `scored`, `lf_only` and `empty` lists (label-derived through `mask_preflight_v2.json`) are not used by `select_lf.py`. The file's bytes do enter the key hash, but that can only make the script refuse, never change a choice. The audit hook does not block `chipsets.json` or `cost.json`. The "lists not used" rule is enforced by the code and by the AST import tests (`tests/test_select.py`, `tests/test_imports.py`), not by the guard.
