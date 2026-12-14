# Worked maths: design (the plan the coder follows)

Date: 2026-12-03. Status: design only. No code exists yet.

Course requirement served (`docs/course-requirements.md`): *"Mathematical expressions are mandatory… Use
actual dataset values and demonstrate how they are incorporated into mathematical expressions… show how
actual observations are assigned to clusters and how cluster centroids and distances are calculated."*

**What this is and is not.** The worked maths shows, on one real validation chip with the frozen parameters
of `configs/frozen_v3.json`, that the formulas written on the poster are the formulas the code computes, by
reproducing the pipeline's own outputs by hand. It **reports no result**. Every number comes from the
validation split. Validation numbers are selection numbers: they illustrate the method and are never
presented as results. `worked-maths.md` must say this in its first paragraph, and must not print any F1 or
other label-derived score for this chip.

---

## 0. Hard rules for the coder (restated from the task description and the project rules in README.md)

- Never open: `/tmp/drv_full`, `/tmp/drv_dry`, `/tmp/drv_dry2`,
  `results/review-week/correctness/floors_check.log`, `results/dryrun/`, `/tmp/g5_*.out`,
  `/tmp/g6_select.log`, `results/test/`, any test image or test mask. Validation data only.
- Do not read label-derived validation results: `results/val-full/sweep/*.nc`, `sweep/<arm>/`,
  `selection*.json`, `tables.*`, `tuples/`, `per_parcel.npz`, `span.json`. They are not needed. The
  files that may be read are listed in Section 2.3.
- Never edit `configs/`, `src/fieldseg/*.py` or `scripts/*.py`. New code goes only in `worked_maths/`
  at the project root, and new docs only in `docs/worked-maths/`. `worked_maths/` is outside
  `select.code_relpaths` (that covers only `src/fieldseg/*.py`, `scripts/*.py` and five config/lock
  files), so the freeze hash does not change.
- Interpreter: `"<root>/.venv/bin/python" -I -B`. The script inserts `<root>/src` into `sys.path`
  itself. Quote every path, because the root contains a space (`applied ml`). Do not pip install
  anything.
- Use one process and no worker pool. Every scikit-learn fit runs under `threadpool_limits(1)`, as in
  `skarms`. Stop processes by PID only.
- Never delete a file. The outputs are written through a temporary file and `os.replace`. If an output
  already exists, `compute.py` refuses unless `--force` is passed.
- Fatimah's rule: before any multi-minute run, show the command and a time estimate, then wait for a go.
  Section 7 gives the estimate.

---

## 1. Correction to the task description: which label-free criterion each arm uses

The task description says "label-free selection by silhouette (A6-LF and others)". That is wrong. The code and
`results/val-full/lf_selection.json` show the following.

| LF arm | criterion | code | aggregate over the 269 LF chips | frozen choice |
|---|---|---|---|---|
| A6-LF | **Espindola** F = normalised intra-segment variance V + normalised Moran's I | `select.espindola_terms`, `select.espindola_select`, `scripts/select_lf.py:espindola_row` | mean of per-chip F, argmax with ties (`select.argmax_with_ties`) | N=3000, m0=0.16, τ=1.0 (grid index 166) |
| KM-LF | **mean silhouette** on 5000 fixed pixels | `skarms.silhouette_fixed`, `select.cluster_labelings`, `select_lf.py:main` (KM-LF block) | mean over chips (chips with NaN at any k dropped; 0 dropped), argmax, first max wins | k=2, a=1 |
| GMM-LF | **BIC** on all 65536 pixels | `skarms.gmm_clusters` → `GaussianMixture.bic`, `select_lf.py:main` (GMM-LF block) | **sum** over chips, argmin, first min wins | k=12, a=1 (grid edge) |
| C6-LF | fixed constants | not a clustering criterion | — | out of scope |

So the worked maths has a silhouette section (KM-LF), a BIC section (GMM-LF), **and** an Espindola
section (A6-LF). Each section must state that one chip only illustrates the per-chip term. The actual
rule aggregates over the 269 LF chips, and the section cites that aggregate from `lf_selection.json`
and re-derives it from the label-free `sweep/LF/` files.

---

## 2. The example: chip, pixels, configurations (fixed by rule, not by eye)

### 2.1 Chip

```
ids = json.load(open(root/"configs/chipsets.json"))["scored"]["ids"]   # 255 ids, sorted
assert ids == sorted(ids) == frozen_v3["scored_val_chips"]["ids"]
fid = ids[int(np.random.default_rng(20261203).integers(len(ids)))]
```

This gives **FR_69573**; `rng.choice(ids)` gives the same chip. `compute.py` evaluates the expression and
asserts the result equals `"FR_69573"`.

The alternative rule, "first validation F6 chip", does not apply: `build-spec-full.md` defines F6 as
**test** panels only (spec line 1000). The `val-examples` figure uses a different seed (20261201) and
is not an F6 list. FR_69573 is in the scored set and the LF set, has stored LF criteria in
`results/val-full/sweep/LF/{A6LF,KMLF,GMMLF}/FR_69573.npz`, and has frozen predictions in
`results/val-full/predictions/<arm>/FR_69573.npz`. Taking a different chip would require a new stated
rule, never an eyeballed swap.

### 2.2 Pixels

`idx = skarms.silhouette_indices()` (= `default_rng(20261201).choice(65536, 5000, replace=False)`).
The worked pixels are `P1, P2, P3 = idx[0], idx[1], idx[2]`, with (row, col) = `divmod(i, 256)`.
P1 is used by every section: SLIC assignment, KM assignment, GMM responsibilities and silhouette. It
is always inside the silhouette sample by construction.

There is one exception, in the SLIC section (b). The pixel must belong to a raw SLIC segment that the
connectivity pass left unchanged. Take the first pixel in `idx` order that satisfies this and record
which position it was at. Section 4b defines "unchanged".

### 2.3 Inputs read (and nothing else)

| what | path / call |
|---|---|
| frozen params | `configs/frozen_v3.json` (`arms.<name>.params`, `scored_val_chips`); read only |
| freeze resolution | `protocol.current_freeze(root/"configs", root/"docs/worklog.md")` must return `frozen_v3.json` with reason `None` |
| grids | `configs/grids-full.json`; `configs/chipsets.json` |
| cost rule | `results/val-full/cost.json` (`n6000_cut`, `arms_run`) |
| image | `io.load_chip(protocol.Paths.make(root).img(fid))` |
| LF criteria | `results/val-full/sweep/LF/{A6LF,KMLF,GMMLF}/<id>.npz` for this chip and all 269 LF ids; check each file's `key` with `select.make_key_fn(root, root/"configs", sha256(grids-full.json), cost["arms_run"], False)` exactly as `select_lf.load_lf` does |
| LF aggregate | `results/val-full/lf_selection.json` |
| frozen labels | `results/val-full/predictions/{A6,A6LF,KM,KMLF,GMM,GMMLF}/FR_69573.npz`, key `labels` |

Section (g) only, behind its flag: `protocol.Paths.make(root).msk(fid)` through `io.load_mask`. See 4g.

### 2.4 Configurations used

| section | arm | params (from frozen_v3) |
|---|---|---|
| a, b, b2, d, f2 | **A6-LF** (label-free, so the chain is wholly unsupervised) | N=3000, m0=0.16, τ=1.0 |
| d-aux | A6 (val-tuned) | N=12000, m0=0.16, τ=0.6812920690579608. Labels cross-checked, plus a k(τ) table row; no hand detail |
| c, f | **KM-LF** | k=2, a=1 |
| e (responsibilities) | **GMM-LF** | k=12, a=1 |
| e (BIC curve) | the GMM-LF search | k ∈ {2, 7, 12} = smallest, middle and largest of `grids-full.json` `grid.cluster.k` |

Feature for every section: `f = select.ChipData(stack).f("six")` = `features.feature(stack, range(6))`,
shape (256, 256, 6), equal to NDVI/√6. KM, GMM and silhouette also run on this scaled f. The
docstrings' "no scaling" means no z-scoring. Every distance, log-density, BIC, V, I and τ is therefore
an f-space number, and the document must say so.

---

## 3. Formula-to-code map

### 3.1 NDVI and features

- `io.ndvi` (`src/fieldseg/io.py:ndvi`): NDVI_t = (B8_t − B4_t)/(B8_t + B4_t), computed in float64 on
  the stored reflectance (×10000). **It is cast to float32** and is NaN where `io.valid_pixels` is
  false: all four bands finite and nonzero, and B4+B8>0.
- `features.ndvi_stack`: casts to float64. NaN months are filled by linear interpolation in time over
  `io.TIME_OFFSETS = (0, 31, 61, 92, 122, 153)` days from 2019-03-01, using `np.interp` semantics (the
  nearest valid value is held beyond the ends). Dates: 1 Mar, 1 Apr, 1 May, 1 Jun, 1 Jul, 1 Aug 2019.
- `features.feature(stack, months)`: x(p) = (NDVI_1..NDVI_D)/√D, with D=6. Consequence:
  ‖x(p) − x(q)‖² = (1/6) Σ_t (NDVI_t(p) − NDVI_t(q))², which is the **mean** squared NDVI difference.

### 3.2 SLIC: `track_a.superpixels` → `skimage.segmentation.slic` (scikit-image 0.20.0)

Arguments the code passes: `n_segments=N`, `compactness=m0/r` with r = `f.max() − f.min()` (the range over
all pixels and all six channels), `sigma=0`, `max_num_iter=10`, `convert2lab=False`,
`enforce_connectivity=True`, `min_size_factor=0.5`, `max_size_factor=3`, `start_label=1`,
`channel_axis=-1`, and no mask.

What skimage does, from `.venv/.../skimage/segmentation/slic_superpixels.py` and the v0.20.0
`_slic.pyx` (the `.pyx` is not in the venv; only the `.so` is, so the coder confirms the behaviour
empirically with the full-raster check in 4b):

1. `image = f.copy()`; `imin, imax = image.min(), image.max()`; `image -= imin`; `image /= (imax − imin)`.
   The image is rescaled to [0, 1], so imax − imin = r.
2. Seeds: `_get_grid_centroids` → `util.regular_grid((1, H, W), N)`. For shape (1, 256, 256) the depth
   step is 1 and the in-plane step is round((65536/N)^{1/2}), starting at floor(step/2).
   - N=3000: step **S=5**, start 2, so 51×51 = **2601 seeds**.
   - N=12000: step **S=2**, start 1, so 128×128 = **16384 seeds**.

   S is `max(steps)` (passed to Cython as float32). It is **not** √(HW/N). The coder recomputes both
   values and asserts them.
3. Seed colours are initialised to **zeros** (`np.zeros((n_centroids, C))`). In iteration 1 the colour
   term ‖I(p)‖² is therefore the same for every candidate centre, so the first assignment is purely
   spatial.
4. `ratio = 1/compactness = r/m0`, and `image = image * ratio`. The internal colour coordinate is
   I(p) = (f(p) − fmin)/r · r/m0 ≈ (f(p) − fmin)/m0, so **r cancels**. This cancellation is the reason
   the code passes m0/r. Back-conversion of an internal colour c: NDVI vector = √6·(fmin + m0·c).
5. `_slic_cython`, for i in range(10):
   - `change=False`; `distance[:] = DBL_MAX`.
   - For each centre k (in index order), let `step_y = step_x = S` from
     `regular_grid((1, H, W), n_centroids)`. The window is
     y ∈ [⌊max(c_y − 2S, 0)⌋, ⌊min(c_y + 2S + 1, H)⌋), and the same for x.
   - For each pixel in the window:
     `dist = ((0 + (c_y − y)²) + (c_x − x)²) · (1/(S·S)) + Σ_c (I_c(p) − c_k,c)²`
     (the channel sum is accumulated in channel order and added last).
   - If `distance[p] > dist`, set label(p)=k+1 and distance(p)=dist. The comparison is **strict**, so
     ties go to the lowest k.
   - `if not change: break`. Because `distance` is reset to DBL_MAX every iteration, `change` is always
     True and all 10 iterations run. The coder must verify this (4b).
   - Centre update: zero the centres; for every pixel in raster order, accumulate (z, y, x, I) into its
     label's centre and count n_k; then divide by n_k. A segment with n_k = 0 gives 0/0, so the coder
     must check what 0.20 does (NaN centre or error) and record the count of empty segments per
     iteration.
6. `_enforce_label_connectivity_cython(labels, min_size=int(0.5·65536/n_centroids),
   max_size=int(3·65536/n_centroids))` relabels connected pieces and absorbs small fragments.

Distance the code minimises, written in f units:

$$D_{\text{code}}(p,k)=\frac{\lVert f(p)-\mu_k\rVert^2}{m_0^2}+\frac{(y_p-y_k)^2+(x_p-x_k)^2}{S^2}$$

It is squared, with no square root and no m on the spatial term. It equals the SLIC paper's
D' = √(d_c² + (d_s/S)² m²) squared and divided by m², with m = m0 and d_c in f units, so the arg-min is
identical. The final labels come from the 10th assignment, which is made **against the centres
computed after the 9th assignment** (call them C⁽⁹⁾). The 10th update (C⁽¹⁰⁾) is computed but not
used for any assignment.

### 3.3 Ward merge: `track_a.merge_log`, `track_a._ward`, `track_a.replay`, `track_a.segment_track_a`

- Region state: n_R = pixel count and s_R = Σ_{p∈R} f(p) (a 6-vector). Initial values come from
  `np.bincount` over the superpixel raster S.
- Edges: `skimage.graph.RAG(S, connectivity=1)` (4-adjacency). Each edge weight is the Ward increment

  $$\Delta(a,b)=\frac{n_a n_b}{n_a+n_b}\left\lVert \frac{s_a}{n_a}-\frac{s_b}{n_b}\right\rVert^2$$

  which equals WCSS(a∪b) − WCSS(a) − WCSS(b) in f units, i.e. (1/6) of the NDVI-space increment.
- `skimage.graph.merge_hierarchical(thresh=np.inf, in_place_merge=True)`:
  - A heap holds `[w, n1, n2, valid]`. Ties are broken by (w, n1, n2).
  - Pop the minimum valid edge. Then src = n1, dst = n2.
  - `merge_func`: log (src, dst, current w); n_dst += n_src; s_dst += s_src.
  - `merge_nodes`: every neighbour of src or dst gets the edge weight `_ward(g, dst, nbr)`,
    recomputed with the updated dst.
  - This runs all the way down to one region. The log holds n_sp − 1 entries, and the weights are
    **not monotone**.
- Merged mean: μ_{a∪b} = (s_a + s_b)/(n_a + n_b) = (n_a μ_a + n_b μ_b)/(n_a + n_b).
- Stopping rule (`replay`): k(τ) = index of the **first** log entry with weight ≥ τ (K if none). The
  segmentation is the union-find of entries 0..k(τ)−1. This is equivalent to skimage stopping when the
  minimum heap weight is ≥ τ. Final segment count = n_sp − k(τ). τ is in f units.

### 3.4 KM: `skarms.kmeans_clusters`, `select.km_map`, `skarms.cluster_components`, `skarms.mmu_merge`

- X = `skarms.pixels(f)`: 65536 × 6 in C order (row-major, pixel i = 256·row + col).
- `KMeans(n_clusters=k, init="k-means++", n_init=10, max_iter=300, tol=1e-4, algorithm="lloyd",
  random_state=20261201)` (`skarms.KM_KW`), run under `threadpool_limits(1)`. The best of 10 runs by
  inertia is kept.
- Lloyd: assignment j*(x) = argmin_j ‖x − c_j‖², then update c_j = (1/n_j) Σ_{x∈C_j} x.
- Convergence in scikit-learn 1.3:
  - strict convergence if the labels are unchanged;
  - otherwise, convergence if Σ_j ‖c_j^new − c_j^old‖² ≤ tol·mean_d Var(X_d).
  - When the convergence was not strict, the E-step is re-run, so `labels_` = argmin against
    `cluster_centers_`, but `cluster_centers_` need not equal the member means.
- Arm output: 4-connected components of the cluster map (`cluster_components`), then the MMU merge with
  a (for a=1 this is a no-op, because every component has area ≥ 1).

### 3.5 GMM: `skarms.gmm_init`, `skarms.gmm_clusters`

- Init from the KM hard labels at the same k:
  - π_j = n_j/n;
  - μ_j = member mean;
  - Σ_j = (1/n_j) Σ (x−μ_j)(x−μ_j)ᵀ + 1e-6·I, passed as `precisions_init` = Σ_j⁻¹.
- `GaussianMixture(n_components=k, covariance_type="full", tol=1e-3, reg_covar=1e-6, max_iter=100,
  n_init=1, init_params="random_from_data", random_state=20261201, weights_init, means_init,
  precisions_init)`. Because all three inits are given, the random init does not set the parameters.
- Log-density, as scikit-learn computes it from the precision Cholesky L_j (with Σ_j⁻¹ = L_j L_jᵀ):
  log N(x | μ_j, Σ_j) = −½(d·ln 2π + ‖(x−μ_j)ᵀL_j‖²) + Σ ln diag(L_j), with d = 6. The last term is
  −½ ln|Σ_j|.
- Responsibility: γ_j(x) = exp(ℓ_j − LSE(ℓ)), where ℓ_j = ln π_j + ln N(x | μ_j, Σ_j) and
  LSE(ℓ) = m + ln Σ_j exp(ℓ_j − m) with m = max_j ℓ_j. LSE(ℓ) = ln p(x).
- BIC (`GaussianMixture.bic`): BIC = −2·n·score(X) + p·ln n, where n·score(X) = Σ_i ln p(x_i) = ln L.
  - For the full covariance type, `_n_parameters` = k·d(d+1)/2 + k·d + (k−1). With d=6,
    **p = 28k − 1**, so p = 55, 195 and 335 at k = 2, 7 and 12.
  - n = 65536 and ln n = 11.0903548889591.

### 3.6 Silhouette: `skarms.silhouette_fixed` → `sklearn.metrics.silhouette_score`

- Sample: `skarms.silhouette_indices()`, 5000 fixed pixel indices. The same indices are used on every
  chip and at every k.
- Labels: the KM cluster map at k (`select.km_map`), **not** the connected components. Metric:
  Euclidean in f-space.
- For sample i in cluster A:
  - a(i) = (1/(|A|−1)) Σ_{j∈A, j≠i} ‖x_i − x_j‖;
  - b(i) = min_{B≠A} (1/|B|) Σ_{j∈B} ‖x_i − x_j‖;
  - s(i) = (b−a)/max(a, b), with s = 0 if |A| = 1.
  - The chip score is the mean of s over the 5000 samples. It is NaN if the sample holds fewer than 2
    labels.

### 3.7 Espindola: `select.espindola_terms`, `select.espindola_select`

For a labelling with segments s, sizes n_s, total n = Σ n_s, per-dimension segment mean μ_{s,d} and
variance var_{s,d}:

- V = (1/D) Σ_d [Σ_s n_s var_{s,d} / n]. In code the sums are taken on data centred by the image mean.
  This is shift invariant.
- Moran's I per dimension, on segment means with z_{s,d} = μ_{s,d} − mean_s μ_{s,d} and 0/1 symmetric
  adjacency E (4-neighbour, unique unordered pairs):
  I_d = (n_seg / (2|E|)) · 2 Σ_{(a,b)∈E} z_{a,d} z_{b,d} / Σ_s z_{s,d}². Here n_seg is the segment
  count, not pixels. Then I = mean_d I_d.
- Per chip c, over the grid configurations g with n_seg ≥ 2:
  F_c(g) = (V_max − V_g)/(V_max − V_min) + (I_max − I_g)/(I_max − I_min). Degenerate cells get F = 0.
- A6-LF: F̄(g) = mean over the 269 LF chips. The choice is `argmax_with_ties` (round to 4 decimals,
  then smaller median n_seg, then the A6 tie keys), and the τ-edge fallback is not triggered for the
  frozen choice (`edge_fallback_applied: false`).

### 3.8 Object IoU (section g only): `metrics.score_chip`, `metrics.object_tables`, `aggregate._f1`

- Reference: R = field_id where extent, else 0.
- IoU(r, p) = |r∩p| / (|r| + |p| − |r∩p|).
- Match iff `3·|r∩p| > |r| + |p|`, which is algebraically IoU > ½: 2i > r + p − i ⟺ 3i > r + p.
- Frame rule: references and predictions touching the chip border are excluded.
- F1 = 2TP/(2TP + FP + FN).

---

## 4. The worked sections: what each must contain

Every section of `worked-maths.md` has the same four parts, in order:

1. The formula in LaTeX `$$…$$`.
2. The same formula with the real numbers substituted.
3. The result.
4. A line of the form **"cross-check: pipeline value = …, hand value = …, |diff| = …, PASS"**.

A numeric equality passes if |hand − pipe| ≤ 1e-9·max(1, |pipe|). This is **relative** above 1, which
is required for the BIC values (≈ −2.2e6) and the summed BIC (≈ −5e8). Label equality must be exact
(`np.array_equal`). Every intermediate goes into `values.json` at full precision.

### (a) Feature vector of P1, P2, P3 and the √D scaling

- For each pixel, give the stored B4 and B8 (×10000) for all 6 months, and NDVI_t = (B8−B4)/(B8+B4).
- The hand NDVI must reproduce `io.ndvi` exactly: `float(np.float32((B8−B4)/(B8+B4)))`, with the
  float64 division first and then float32 rounding. State this rounding in the text.
- Validity: list any invalid months and the reason (zero band or non-finite).
  - If a pixel has a NaN month, show the interpolation:
    NDVI(t_m) = NDVI(t_a) + (t_m − t_a)/(t_b − t_a)·(NDVI(t_b) − NDVI(t_a)), with the real day offsets.
  - Hold the nearest valid value at the ends.
- Feature: x = NDVI/√6, with √6 = 2.449489742783178. Also show ‖x(P1) − x(P2)‖² = (1/6) Σ_t ΔNDVI_t².
- **Cross-check:** hand vectors equal `features.feature(features.ndvi_stack(chip), range(6))[r, c]`
  (tolerance 1e-12). Also state r = ptp(f) and fmin, because section b uses them.

### (b) One SLIC assignment (A6-LF: N=3000, m0=0.16, S=5)

The coder writes `worked_maths/slic_ref.py`, a **numpy reimplementation of `_slic_cython`** that
follows 3.2 operation by operation:

- preprocessing in skimage's order (`-= imin`, `/= (imax−imin)`, `* (1.0/compactness)` with
  compactness = m0/r as a Python float);
- `spatial_weight = 1.0/float(np.float32(S)·np.float32(S))`;
- windows with the truncating casts;
- strict `>` and centre order k = 0..K−1;
- centre sums by `np.bincount` over the raster-order flattening, which matches the Cython accumulation
  order.

It returns the raw labels after every iteration L⁽¹⁾..L⁽¹⁰⁾, the centres C⁽⁰⁾..C⁽¹⁰⁾ (y, x, 6 colours),
and the iteration count actually run.

Required checks:

1. Steps and seeds: S=5 and 2601 seeds (and, for the A6 auxiliary run, S=2 and 16384 seeds).
2. **Full-raster equality:** the reimplementation's L⁽¹⁰⁾ equals
   `slic(f, <the exact track_a arguments>, enforce_connectivity=False)` on all 65536 pixels. Also check
   L⁽⁹⁾ against `max_num_iter=9`. If these fail on a handful of pixels from floating-point ties, the
   coder stops and reports; it does not loosen the check.
3. All 10 iterations ran, i.e. `change` was True every time. Record the number of empty segments per
   iteration.
4. The connectivity pass `skimage.segmentation._slic._enforce_label_connectivity_cython(L⁽¹⁰⁾[None],
   min_size, max_size, start_label=1)[0]` equals `track_a.superpixels(f, 3000, 0.16)` exactly.
5. The final A6-LF segmentation equals `results/val-full/predictions/A6LF/FR_69573.npz` (81 segments
   expected).

**"Unchanged by connectivity"**: the set of pixels with raw label k in L⁽¹⁰⁾ is identical to the set of
pixels of one final superpixel. Take the first pixel in `idx` order (Section 2.2) whose raw segment
passes this test.

Content:

- The candidate centres: every k whose window covers the pixel. Report how many there are.
- For the 3 candidates with smallest D (the winner and 2 runners-up), give:
  - centre position (y_k, x_k);
  - centre colour C⁽⁹⁾ in internal units and back-converted to NDVI via √6·(fmin + m0·c);
  - spatial term ((y−y_k)² + (x−x_k)²)/S²;
  - colour term ‖I(p) − c_k‖² (and the same in f units, ‖f−μ_k‖²/m0²);
  - D, and the arg-min.
- **Cross-check:** the arg-min equals L⁽¹⁰⁾ at the pixel, and the D values equal a direct evaluation of
  the reimplementation at that pixel (≤1e-9 rel). Also state the final superpixel id from
  `track_a.superpixels` that this raw segment became.
- One sentence explaining why iteration 1 is purely spatial (the zero colour init).
- One line restating the same quantities for A6 (S=2, 16384 seeds, m0 equal). No hand numbers for A6.

### (b2) One SLIC centre update (the k-means step inside SLIC)

This section works the update that produced the centre used in (b), so the two sections connect.

For the winning centre k of (b):
C⁽⁹⁾_k = (1/n_k) Σ_{p: L⁽⁹⁾(p)=k} (y_p, x_p, I(p)), where L⁽⁹⁾ is **skimage's own**
`slic(f, <track_a arguments>, max_num_iter=9, enforce_connectivity=False)` output. That is a library
value, not the reimplementation's. Give n_k, the sums Σy, Σx and ΣI, and the mean, and convert the
colour back to NDVI.

**Cross-check:** the hand C⁽⁹⁾_k equals the reimplementation's C⁽⁹⁾_k and the centre used in (b)'s
distance (≤1e-9).

C⁽¹⁰⁾ (the update after the last assignment) is mentioned in one line only: it is computed but never
used for an assignment.

### (c) One k-means assignment and one centre update (KM-LF, k=2)

The coder refits `KMeans(n_clusters=2, **skarms.KM_KW)` on `skarms.pixels(f)` under
`threadpool_limits(1)`, importing the dict rather than copying it, and asserts
`km.labels_.reshape(256,256) == select.km_map(ChipData(stack), 2)` exactly.

Content:

- The two centres c_1, c_2 (6-vectors; also ×√6 as NDVI trajectories).
- For P1: ‖x−c_1‖² and ‖x−c_2‖², and the arg-min.
- Centre update for each cluster j: n_j, Σx, and μ_j = Σx/n_j.
- Inertia Σ_i min_j ‖x_i − c_j‖². Also report `km.n_iter_`.

**Cross-checks:**

1. Assignment: argmin over `cluster_centers_` reproduces `labels_` on all 65536 pixels (exact).
2. Centre update, anchored to the library: compute the hand member means μ_j of `labels_` and
   compare them with
   `KMeans(n_clusters=2, init=km.cluster_centers_, n_init=1, max_iter=1, algorithm="lloyd",
   tol=1e-4).fit(X).cluster_centers_` (≤1e-9). One Lloyd step is an E-step against the given centres,
   and per check 1 that E-step reproduces `labels_`, followed by the member means.
   - Report as information only: whether convergence was strict (max|μ_j − c_j| ≤ 1e-9) or not, and
     the shift Σ_j ‖μ_j − c_j‖².
   - If the one-step anchor itself disagrees, stop and report. Do not loosen the check.
3. Inertia equals `km.inertia_` (≤1e-9 rel).
4. The KM-LF arm raster `skarms.mmu_merge(skarms.cluster_components(C), 1)` equals
   `predictions/KMLF/FR_69573.npz` (585 segments expected).

### (d) One Ward merge and the τ stopping rule (A6-LF, τ = 1.0)

Run `log = track_a.merge_log(f, track_a.superpixels(f, 3000, 0.16))`. Write `worked_maths/ward_ref.py`
to replay the log with union-find while keeping (n, s) per root, as follows:

- **For every** log entry t, recompute Δ(root(src_t), root(dst_t)) from the state before the merge and
  compare it with `log.weight[t]`. All entries must agree within ≤1e-9 rel; report the max relative
  diff and the count of entries.
- Separately, for the two example merges, verify the identity Δ = WCSS(a∪b) − WCSS(a) − WCSS(b),
  computed directly from pixel values.

Choose the example by rule: k = k(1.0) = first t with `log.weight[t] ≥ 1.0`.

- **Merge k−1** (the last merge applied, because its weight is below τ): regions a = src, b = dst,
  with n_a, n_b, means μ_a and μ_b (f units and NDVI units), ‖μ_a−μ_b‖², Δ, the comparison Δ < τ, and
  the merged n and mean (s_a+s_b)/(n_a+n_b).
- **Merge k** (the first entry with weight ≥ τ, where replay stops): the same quantities and Δ ≥ τ.
- State n_sp, k(τ) and n_sp − k(τ) = final segments.
- Mention non-monotonicity with a count: the number of entries t < k with weight[t] > weight[t+1].

**Cross-checks:**

- `track_a.replay(log, [1.0])[0]` equals `predictions/A6LF/FR_69573.npz`, and its segment count equals
  n_sp − k.
- d-aux: `track_a.segment_track_a(f, 12000, 0.16, 0.6812920690579608)` equals `predictions/A6/…`
  (115 segments expected). Record that run's n_sp and k(τ) in one table row.

### (e) GMM: responsibilities of P1 (GMM-LF, k=12) and BIC for k ∈ {2, 7, 12}

For each k in {2, 7, 12}:

- KM fit at k (as in c), `init = skarms.gmm_init(X, km_labels, k)`, then
  `GaussianMixture(n_components=k, **skarms.GMM_KW, **init).fit(X)` under `threadpool_limits(1)` with
  the ConvergenceWarning ignored, as in skarms.
- Assert that `gm.predict(X)` equals `skarms.gmm_clusters(f, k, km_map)[0]` exactly, and that
  `converged_` matches.

**Responsibilities** (k=12): a 12-row table for P1 with columns ln π_j, −½ln|Σ_j|, the Mahalanobis²
‖(x−μ_j)ᵀL_j‖², ln N_j, ℓ_j, and γ_j.

- Show the LSE step: m, Σ exp(ℓ_j − m), and ln p(x).
- For the top component j*, show μ_{j*} and the 6×6 Σ_{j*} in full (4 s.f.). The 6×6 L_{j*} and
  Σ_{j*}⁻¹ go in values.json only.
- **Cross-check:** Σ_j γ_j = 1; γ equals `gm.predict_proba(x)` (≤1e-9 abs); ln p(x) equals
  `gm.score_samples(x)` (≤1e-9 rel); argmax γ equals `gm.predict(x)`.
- The ln|Σ| computed via `np.linalg.slogdet(gm.covariances_[j])` agrees with the Cholesky form
  (≤1e-9 rel).

**BIC table** for k = 2, 7, 12: n = 65536, ln L = Σ_i `score_samples`, p = 28k−1, p·ln n, and
BIC = −2 ln L + p ln n.

- **Cross-check:** the hand BIC equals `gm.bic(X)` and equals the stored
  `sweep/LF/GMMLF/FR_69573.npz` `bic[ks.index(k)]`, with all three ≤1e-9 rel.
- Also list the chip's stored BIC for all 11 k from that file, with no fitting. Its argmin is k=12,
  where the stored curve is still decreasing at the grid edge.
- The actual GMM-LF rule: sum the stored BIC over the 269 LF chips from `sweep/LF/GMMLF/*.npz` and take
  the argmin. Assert the sums equal `lf_selection.json` `summed_bic` (≤1e-9 rel) and that k=12 is
  chosen. Note the `edge-limited (k)` flag in frozen_v3.

### (f) Silhouette (KM-LF, k=2)

Sample: `idx` (5000 pixels); labels `C = km_map(…, 2).ravel()[idx]`; Xs = X[idx].

- For P1 (= idx[0], sample position 0): cluster A and |A|; a(i) as Σ_{j∈A, j≠i} ‖x_i−x_j‖ / (|A|−1);
  B and |B|; b(i) as Σ_{j∈B} ‖x_i−x_j‖ / |B|; then s(i) = (b−a)/max(a, b).
- Show the two sums and the two counts. Do not list 5000 distances.
- Chip mean s̄ = (1/5000) Σ s(i).

**Cross-checks:**

- s(i) equals `sklearn.metrics.silhouette_samples(Xs, C, metric="euclidean")[0]` (≤1e-9).
- s̄ equals `skarms.silhouette_fixed(f, km_map)` and equals the stored `sweep/LF/KMLF/FR_69573.npz`
  `sil[0]` (≤1e-9).

The actual KM-LF rule:

- List this chip's stored sil for k = 2..12 (no refit).
- Average the stored rows over the 269 LF chips, dropping chips with a NaN at any k.
- Assert the means equal `lf_selection.json` `mean_silhouette` (≤1e-9) and that the argmax is k=2
  (first max wins). Note the `edge-limited (k)` flag.

### (f2) Espindola (A6-LF, grid index 166)

Rebuild the grid: `enum = select.enumerate_grid("A6", select.lf_base_axes("A6-LF", grids,
cost["n6000_cut"]))`. Assert `enum[166] == (3000, 0.16, 1.0)` and `len(enum) == 333`.

With L = A6-LF labels (from d):

- **V:** give n, n_seg, and per dimension d the within sum Σ_s n_s var_{s,d}, then V. Show the
  contribution of the two largest segments explicitly.
- **I:** give |E| (unique adjacent segment pairs), and per d the numerator 2Σ_E z_a z_b, the
  denominator Σ z², and I_d. Then I = mean.

**Cross-check:** (V, I, n_seg) equals `select.espindola_terms(f, L)` and equals the stored A6LF npz
`V[166]`, `I[166]`, `nseg[166]` (≤1e-9 rel; n_seg exact).

Then:

- **F_c(166)** on this chip: use the chip's stored 333-row V, I and n_seg. Give V_min, V_max, I_min and
  I_max over the cells with n_seg ≥ 2, then F_c. Cross-check against
  `select.espindola_select(V[None], I[None], nseg[None])[166]`.
- The actual A6-LF rule: compute the mean F̄ over the 269 LF chips with `select.espindola_select` on the
  stacked stored rows. Assert F̄ equals `lf_selection.json` `mean_F` (≤1e-9).
- Replay the tie-break exactly as `select_lf.espindola_row` does: `argmax_with_ties(F̄,
  median(nseg), keys)` with keys built from `select.ARMS["A6"].tie_keys`. Assert the index is 166.
- State F̄(166) = 1.2034 (from the file, 4 s.f.).

### (g) Optional, OFF by default: object IoU and how it enters F1

This section opens one **validation mask**. Spec §10.6 requires a pre-existing row in
`configs/label_touch.json`, and the coder may not edit `configs/`. So:

- `compute.py --with-iou --touch-row <ID>` calls `protocol.require_touch(root, ID)` before anything
  else, and refuses (exit 2) when the row is absent.
- The row is added by Fatimah (or the EVAL owner) with her explicit go. Until then the section is
  rendered as "not computed: needs label-touch row and Fatimah's go".
- In this mode the label-free guards (Section 5) are not installed. The mask is read only through
  `io.load_mask(Paths.make(root).msk(fid))`.

Pair rule:

- If P1 lies inside a reference field that does not touch the frame, take that field.
- Otherwise take the non-frame reference field with the smallest `field_id`.
- The predicted segment is p* = the A6-LF segment with the largest |r∩p| (ties go to the smallest
  label), as in `metrics.object_tables`.

Content:

- |r|, |p|, |r∩p|, and IoU.
- The match test 3|r∩p| > |r|+|p| shown with numbers, and the algebra IoU > ½ ⟺ 3i > r+p.
- Whether the pair counts as TP.
- One sentence on how TP, FP and FN enter F1 = 2TP/(2TP+FP+FN).

**Do not print this chip's TP, FP, FN or F1**, because that is a validation score.

**Cross-check:** IoU and status equal the `metrics.object_tables(L, mask.extent, mask.field_id)` row
for r (≤1e-9; status exact).

---

## 5. Run-time protections inside `compute.py` (in this order)

1. Resolve the root from `__file__` and insert `<root>/src` into `sys.path`. Set
   `OMP/OPENBLAS/MKL_NUM_THREADS=1` before importing numpy, as `select_lf.py` does.
2. Call `protocol.current_freeze(...)`. It must return `configs/frozen_v3.json` and no reason.
3. Call `frozen_run.verify_frozen(root, frozen_v3, out_root=None, check_extension=False)`. This
   refuses on any changed code file, config, lock or runtime version. Use `out_root=None` so that it
   does not hash the label-derived `sweep/*.nc`. It passed on 2026-12-03 (code_sha256 5bf9a9ed3bf3…).
   If it raises at run time, **stop and report**. Do not work around it.
4. Unless `--with-iou` is given, call `protocol.install_label_free_guards(root/"results/val-full",
   root)`. Any opened mask or sweep count file then raises an error. Predictions, `sweep/LF/` and
   `lf_selection.json` remain readable.
5. Choose the chip by the rule in 2.1 and assert FR_69573. Load the chip, run the chip rule
   (`features.unusable_pixel_count == 0`), and build the stack.

---

## 6. Outputs

### 6.1 Files

| file | written by | content |
|---|---|---|
| `worked_maths/compute.py` | coder | CLI. Computes everything and writes the two outputs below. Holds every hand formula in plain numpy, never by calling the pipeline function it is checking. |
| `worked_maths/slic_ref.py` | coder | numpy `_slic_cython` reimplementation (4b) |
| `worked_maths/ward_ref.py` | coder | union-find replay with (n, s) state (4d) |
| `worked_maths/test_compute.py` | coder | pytest (6.3) |
| `docs/worked-maths/values.json` | compute.py | every number at full precision |
| `docs/worked-maths/worked-maths.md` | compute.py | rendered document |

CLI:

```
"<root>/.venv/bin/python" -I -B "<root>/worked_maths/compute.py" \
    --out-json "<root>/docs/worked-maths/values.json" \
    --out-md "<root>/docs/worked-maths/worked-maths.md" [--force] [--with-iou --touch-row ID]
```

### 6.2 `values.json` schema

The top level is an object with these keys:

- **`meta`**: `chip_id`, `chip_rule` (the expression text), `seed` 20261203, `pixels` (index, row,
  col), `frozen_path`, `frozen_sha256`, `code_sha256` (from frozen_v3), `runtime` (versions), `params`
  (per arm used), the `selection_numbers_notice` string, and `generated` (an ISO date; no host name or
  user name).
- **`a`, `b`, `b2`, `c`, `d`, `d_aux`, `e_resp`, `e_bic`, `f`, `f2`, `g`**: each holds `inputs`,
  `intermediates` and `result`, plus `crosschecks`: a list of `{name, hand, pipeline, abs_diff,
  rel_diff, tol, kind: "float"|"exact", pass}`.
  - `g` is `{"computed": false, "reason": …}` unless enabled.
- **`all_pass`**: a bool.

Floats are written with `repr` precision, via `json.dumps` of Python floats (never rounded). NaN is
written as `null` with a sibling flag. Arrays become lists. Label rasters are **not** stored; store
their sha256 and segment count instead.

`compute.py` exits non-zero and writes nothing if any cross-check fails.

### 6.3 `worked-maths.md` layout

1. Title.
2. The notice paragraph: validation chip, selection numbers, illustration only, no result.
3. Data paragraph: AI4Boundaries Sentinel-2 chip FR_69573, 256×256 at 10 m, six dates
   (`io.DATES`, 1 Mar to 1 Aug 2019), NDVI from B4/B8. Take the dataset description (source, citation,
   how the six dates were built) from the project README or `docs/`, **not** from this design.
4. Notation table, including that f = NDVI/√6 and that all distances are in f units.
5. Sections a, b, b2, c, d, e, f, f2 and g in that order, each with the four parts of Section 4.
6. A closing table that lists every cross-check with PASS.

Numbers in the text: **4 significant figures** (for example 0.0006848, 1.203, −2.297×10⁶). Integers
are written exact. LaTeX: display maths in `$$…$$`, inline in `$…$`. Every number in the text is taken
from `values.json` by the renderer. Never type a number by hand.

### 6.4 `test_compute.py`

- It imports `compute.py` from its own directory (pytest prepend import mode), re-runs the full
  computation in memory, and asserts:
  - every cross-check passes;
  - `all_pass` is true;
  - the recomputed values equal `docs/worked-maths/values.json` (ints and hashes exact, floats within
    1e-12 rel). The comparison excludes `meta.generated`, and the markdown does not print that date;
  - the markdown renderer applied to the stored values reproduces `worked-maths.md` byte for byte.
- It also runs small unit checks on synthetic inputs: `slic_ref` against `skimage.segmentation.slic`
  on a random 40×40×6 float image with 2 iterations; `ward_ref` against `track_a.merge_log` on a 30×30
  image; the BIC parameter count p = 28k−1 against `gm._n_parameters()`.
- Run it as
  `"<root>/.venv/bin/python" -I -B -m pytest -p no:cacheprovider "<root>/worked_maths/test_compute.py"`.
  The guards in Section 5 are process-wide and irreversible, so the test calls compute's functions in
  a **subprocess** or installs the guards the same way. It must not leave guards active in a shared
  pytest process that later opens other files.

---

## 7. Cost estimate (for Fatimah's go before the run)

The estimate is for one process at a single thread:

| step | time |
|---|---|
| chip load and NDVI | about 2 s |
| A6-LF SLIC, plus the numpy reimplementation with 10 iterations over 2601 centres in 21×21 windows | about 10–40 s |
| A6-LF merge log (about 2.6k nodes) | about 5–15 s |
| A6 auxiliary run (16384 seeds, about 16k-node merge log) | about 30–120 s |
| KMeans with n_init=10 at k = 2, 7, 12 | about 5–30 s each |
| GMM fits at k = 2, 7, 12 | about 5–60 s each |
| silhouette at 5000² | about 2 s |
| reading 3×269 small npz files | about 5 s |

- **Total: about 3–8 minutes; peak RAM under about 1.5 GB.**
- `test_compute.py` repeats the whole computation: another 3–8 minutes.
- Check `free -g` first, and run nothing else heavy alongside.

---

## 8. Out of scope

- B, C6, E1 and the edge-surface arms (not clustering).
- SKW (scikit-learn Ward on superpixel means): same Ward formula as section d. Mention it in one line
  with no numbers.
- PCA.
- EM iteration traces. The fitted model and its responsibilities are enough; the M-step formulas may
  be stated without numbers.
- Any test-split data.
