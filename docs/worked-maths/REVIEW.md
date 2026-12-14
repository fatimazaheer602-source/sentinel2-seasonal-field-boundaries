# Independent review of the worked maths

Date: 2026-12-03. Scope: `docs/worked-maths/worked-maths.md`, `docs/worked-maths/values.json`,
`worked_maths/compute.py`, `worked_maths/test_compute.py` (with `slic_ref.py` and `ward_ref.py`, which the hand
work relies on). Compared against `src/fieldseg/` (`io`, `features`, `track_a`, `skarms`, `select`),
`scripts/select_lf.py`, `configs/frozen_v3.json` and the library sources in `.venv` (scikit-image 0.20.0,
scikit-learn 1.3.0). This review changes nothing. It is a review of how the method is illustrated, and it reports
no result.

## Verdict: NOT-READY

There is one blocker, and it needs only a one-clause fix. Once B1 is fixed the verdict becomes READY-WITH-FIXES.

- **Blocker:** one sentence states a wrong formula (B1 below).
- **Everything else holds.** The other formulas are the ones the code computes. Every stated result equals the
  full-precision value, correctly rounded. The cross-checks are anchored to real pipeline and library output. The
  chip is a validation chip picked by the stated rule. No test data is touched.
- **High-priority fix:** many printed equations do not reproduce in the last digit when you substitute the printed
  operands (F1 below). The BIC lines cannot show the penalty term at all.

## Test run (once)

`.venv/bin/python -I -B -m pytest -p no:cacheprovider worked_maths/test_compute.py`: **13 passed in 15.25 s**
(wall time 15.4 s, exit 0).

What the suite covers:
- It re-runs `compute.py` in a subprocess.
- It checks that all 99 cross-checks pass.
- It checks that the recomputed `values.json` and markdown equal the stored files.
- It runs unit checks of `slic_ref`, `ward_ref`, the BIC parameter count, NDVI gap filling, and `g_pair` (the
  last on synthetic masks).

What it cannot catch: wording, rounding of printed operands, or a false sentence about an arm it does not compute.
So it does not catch B1, F1 or F2.

## Blocker

**B1. SKW is not "the same Ward formula" (`worked-maths.md`, end of section d).**
- **The claim:** the document says *"SKW (scikit-learn Ward on superpixel means) uses the same Ward formula"*. The
  notation table defines $n_R$ as a pixel count, and section (d) uses pixel-weighted $\Delta$.
- **What `skarms.skw_labels` actually does:** it builds one row per superpixel (the unweighted mean `Xsp`) and fits
  `AgglomerativeClustering(linkage="ward", connectivity=A)` on those rows, with no weights.
- **What scikit-learn then does:** `ward_tree` sets `moments_1[:n_samples] = 1`
  (`sklearn/cluster/_agglomerative.py:339`). So in SKW, $n_a$ and $n_b$ count *superpixels*, not pixels, and
  $\mu$ is the unweighted mean of superpixel means.
- **Consequence:** the increments differ from A6's $\frac{n_an_b}{n_a+n_b}\lVert\mu_a-\mu_b\rVert^2$ with pixel
  counts, and so can the merge order.
- **Origin:** the claim comes from `DESIGN.md:665`.
- **Fix:** add one clause, e.g. "the same Ward form, but each superpixel counts as one point: $n$ is the number of
  superpixels in a cluster and $\mu$ the unweighted mean of their means, not pixel-weighted as in A6."

## Fixes (not blockers)

**F1. Printed equations do not recompute from their printed operands (high priority).**

All results equal the full-precision values in `values.json`. I recomputed every section from those values (see
below). But a reader who checks the page with the 4-significant-figure operands printed there gets a different
last digit. The table gives examples; it is not a complete list, and the precision fix covers them all.

| place | printed operands give | document says |
|---|---|---|
| (e) $\ln p(x)=15.73+\ln(1.816)$ | 16.327, so 16.33 | 16.32 (exact 16.3235) |
| (e) BIC, k=2: $-2(1.093\times10^6)+55\cdot11.09$ | $-2.185\times10^6$ | $-2.186\times10^6$ (exact −2,185,910.07) |
| (e) BIC, k=12: $-2(1.151\times10^6)+335\cdot11.09$ | $-2.298\times10^6$ | $-2.297\times10^6$ (exact −2,297,286.16) |
| (e) k=2: $-2\ln L$ from the printed $\ln L$ | $-2.186\times10^6$ | table column says $-2.187\times10^6$ |
| (e) $\ell_8=-2.666+18.39$ | 15.72 | 15.73 |
| (d) $\Delta=\frac{1038\cdot18}{1056}\cdot0.05632$ | 0.9965 | 0.9964 |
| (d) merge 2503, "direct check from pixel values": $11.04-9.798-0.2266$ | 1.015 | $\Delta=1.014$ |
| (f2) $F_v=(0.001972-0.0006848)/(0.001972-0.0002302)$ | 0.7390 | 0.7391 |
| (f2) $I_6$ | 0.06384 | 0.06383 |
| (f2) $I_1$, $I_2$, $I_4$, $I_5$ | 0.06401, 0.07553, 0.0603, 0.05349 | 0.06403, 0.07552, 0.06031, 0.0535 |
| (f) $s=(0.2171-0.1014)/0.2171$ | 0.5329 | 0.5332 (exact 0.533156) |
| (c) $\mu_1$ from the printed sums, dims 5 and 6 | 0.3017, 0.3048 | 0.3018, 0.3047 |

Most of these are last-digit effects. The BIC lines have a real cost, though. At 4 significant figures, $\ln L$ is
resolved to about 1000, while the penalty $p\ln n$ is only 610 to 3715. So the printed lines cannot show the
penalty doing anything, and that is the point of BIC. The same problem applies to the stored per-chip BIC curve and
the summed-BIC list: k=11 and k=12 both print as $-2.297\times10^6$, so the claim "minimum at the largest k" cannot
be checked from the page.

No decision flips under the rounding: $\Delta$ vs $\tau$, the argmax of $\gamma$, the argmin of BIC, and the sign
of $s$ all stay the same.

Fix: in `render.py`, print operands that feed a displayed equation with about 6 significant figures, and print
$\ln L$, $-2\ln L$ and BIC as full integers with 2 decimals. Silhouette $a$ and $b$ need 5 to 6 significant figures.

How I read "recomputes": a stated result counts as recomputing if it equals the full-precision computation
(all do, so there is no blocker on numbers). Substituting the printed operands is a presentation issue, filed here.

**F2. The notice's first sentence is false.**
- **The problem:** the notice opens *"Every number below comes from one chip of the validation split"*. Sections
  (e), (f) and (f2) print aggregates over the 269 label-free chips (summed BIC, mean silhouette, mean $F$, median
  segment count). These are all validation chips, but they are not one chip.
- **Suggested wording:** "Every number below comes from the validation split: one chip (FR_69573) for the worked
  steps, and the 269 label-free validation chips for the selection aggregates."
- **Constraint:** keep "selection numbers" in paragraph 2, because `test_chip_rule_and_notice` checks for it there.

**F3. Several cross-checks call their comparator the "pipeline value" when it is a hand value, a constant or the
reimplementation.**

There is no circularity where it matters (see check 3 below). But the 99-check total mixes real anchors with
identities. Rename these, or count them separately:
- **(a)** $\lVert x_1-x_2\rVert^2$ vs $\frac16\sum\Delta\text{NDVI}^2$: both sides come from the hand vectors.
- **(a)** $r$ vs `np.ptp(C.f)`: the same quantity computed twice.
- **(b)** "hand internal image I == skimage's preprocessing": it is compared to `slic_ref.internal_image`, not to
  skimage. It is supported only indirectly, because the reimplementation's labels equal skimage's.
- **(b)** "ten iterations ran (a label change at every iteration)": `slic_ref` has no early stop, so this compares
  a loop counter with the constant 10 and tests nothing. That iteration 10 changed labels already shows in the
  different L(9) and L(10) hashes.
- **(b)** colour term $\lVert I-c\rVert^2$ vs $\lVert f-\mu\rVert^2/m_0^2$, three times: an algebraic identity,
  hand vs hand.
- **(b)** the three "D == direct evaluation of the reimplementation" checks and "D of the winner == stored minimum
  distance": hand vs `slic_ref`, not skimage. This is unavoidable, because skimage does not expose its distance
  array. Their names say "reimplementation", which is honest, but the rendered line still says "pipeline value".
- **(e)** $\sum_j\gamma_j=1$: true by construction ($\gamma=\exp(\ell-\mathrm{LSE})$), with the constant 1 shown as
  the pipeline value.
- **(f2)** "tau-edge fallback is not applied": this reads the flag from `lf_selection.json`. It would be a real
  check if it showed that $\tau=1$ is grid index 18 of 37, not an end of the axis, which is the condition in
  `select_lf.py`.

**F4. Smaller wording points.**
- **Notation:** the table defines $f(p)$, and section (a) and later use $x$ for the same vector. Say $x_i=f(p_i)$
  once.
- **(c) `tol=1e-4`:** scikit-learn scales it to `1e-4 * mean(var(X, axis=0))` (`_kmeans.py:_tolerance`). One
  clause avoids implying an absolute threshold.
- **(d) "Merged region (if applied)":** this label also appears under the merge that *was* applied (entry 2502).
  Say "Merged region" there.
- **(f2) aggregation:** the mean $\bar F$ over chips includes $F=0$ for a chip's degenerate cells ($n_{seg}<2$),
  per `select.espindola_select`. The text describes $F_c$ only over the cells with $n_{seg}\ge2$. Add the zero rule
  in one clause.
- **(c) course example:** the assignment distances $\lVert x-c_1\rVert^2=0.04523$ and
  $\lVert x-c_2\rVert^2=0.001375$ are printed as single numbers. The course's own example asks to show how
  distances are calculated, so expanding one of them into its six squared differences would fit it more closely.
  (Section (a) already does this for $\lVert x(P_1)-x(P_2)\rVert^2$.)

## The six checks

### 1. Formulas against the code

These match what the code computes, with constants, scaling, squaring and log base checked:

- **Feature:** NDVI $=(B8-B4)/(B8+B4)$ in float64, then cast to float32; then $/\sqrt6$. This matches `io.ndvi`
  and `features.feature`. The gap rule (linear in day offset, ends held) matches `features.ndvi_stack`. That
  matters only in the synthetic test, since the three pixels have no gaps.
- **SLIC (skimage 0.20 `slic_superpixels.py`):**
  - The image is rescaled jointly over all channels to [0,1] (lines 278-285), then multiplied by
    `1/compactness`, with compactness $=m_0/r$ (lines 381-384). So $I=(f-f_{\min})/m_0$. ✓
  - Seed colours start at zero (line 376). ✓
  - The spatial normaliser is `step = max(steps)` (line 381). The grid comes from `regular_grid((1,H,W),N)`:
    $S=\mathrm{round}\sqrt{HW/N}$, start $=\lfloor\sqrt{HW/N}/2\rfloor$. This gives 5, 2 and 2601 seeds for N=3000,
    and 2, 1 and 16384 for N=12000. Cross-checked against `regular_grid`. ✓
  - $D$ is squared with no root, $D=d_s^2/S^2+\lVert I-c\rVert^2=d_s^2/S^2+\lVert f-\mu\rVert^2/m_0^2$, and the
    window is $\pm2S$. ✓
  - Assignment 10 uses $C^{(9)}$. ✓
  - The Cython source is not shipped (only the `.so`). The evidence is that the numpy reimplementation equals
    skimage's labels on all 65536 pixels after every iteration 1 to 10, plus the unit test on a random image.
- **Ward (A6):** $\Delta=\frac{n_an_b}{n_a+n_b}\lVert\mu_a-\mu_b\rVert^2$ with pixel counts and $f$-unit sums,
  exactly `track_a._ward`. It is the WCSS increase (checked from pixels for both example merges). The replay stops
  at the first weight $\ge\tau$ and gives $n_{sp}-k(\tau)$ segments, exactly `track_a.replay`. ✓
- **KMeans:** squared Euclidean distances, Lloyd, k-means++, `n_init=10`, seed 20261201 (`skarms.KM_KW`).
  `inertia_` is the sum of squared distances to the final centres. The final centres are not the means of the final
  members, because the run stopped on the tolerance rule, and the document says so correctly. ✓
- **GMM:**
  - Full covariance; `reg_covar=1e-6` in the M-step.
  - Initialised from the KM partition with population covariance plus $10^{-6}I$. The user-given `*_init` values
    override `init_params` (`_gaussian_mixture.py:718-723`).
  - The E-step uses $\ln\mathcal N=-\frac12(d\ln2\pi+\lVert(x-\mu)^\top L\rVert^2)+\sum\ln\mathrm{diag}L$ with
    $\Sigma^{-1}=LL^\top$ and natural logs. ✓
- **BIC:** $-2\ln\hat L+p\ln n$ with natural log and $n=65536$. For full covariance with $d=6$,
  $p=k\cdot21+6k+(k-1)=28k-1$, which equals `gm._n_parameters()`. scikit-learn computes
  $-2\cdot\text{score}\cdot n+p\ln n$ (`_gaussian_mixture.py:831`). The GMM-LF rule is the argmin of the sum over
  the 269 LF chips, first minimum winning (`select_lf.py`). ✓
- **Silhouette:**
  - Euclidean distance (not squared) in $f$ space.
  - $a=\frac{1}{|A|-1}\sum$, $b=\min$ of the mean over the other clusters.
  - It runs on the fixed sample `default_rng(20261201).choice(65536, 5000, replace=False)`, passed whole to
    `silhouette_score` (no `sample_size`).
  - The KM-LF rule takes the mean over the LF chips with no NaN at any k, then the argmax with the first maximum
    winning. ✓
- **Espindola:**
  - $V=\frac1D\sum_d\sum_s n_s\mathrm{var}_{s,d}/n$ with population variance.
  - $I_d=\frac{n_{seg}}{2|E|}\cdot\frac{2\sum_E z_az_b}{\sum z^2}$ over unique 4-neighbour pairs.
  - $F_c$ is min-max normalised over the chip's cells with $n_{seg}\ge2$.
  - Ties are values equal to 4 decimals, broken by the smaller median segment count and then the arm's tie keys.
  - All of this matches `select.espindola_terms`, `espindola_select`, `argmax_with_ties` and
    `select_lf.espindola_row`. ✓
  - Grid index $166=1\cdot111+1\cdot37+18$, which is (3000, 0.16, 1.0). $\tau=1.0$ is interior (index 18 of 37),
    so the edge fallback correctly does not apply. ✓
- **Wrong:** one claim, the SKW sentence (B1).

### 2. Numbers recompute

Using the stored inputs in `values.json`, I recomputed independently, outside `compute.py`:
- **(a):** NDVI from B4 and B8 for all three pixels, the $x$ vectors, the six squared differences and their mean
  0.0564564, and $f_{\min}$, $f_{\max}$, $r=0.3356466$.
- **(b):** compactness 0.47669 and $I(P_1)$. For all three candidate centres: the spatial term, the colour term in
  both unit systems, and $D$ (0.155592, 0.551614, 1.484317).
- **(b2):** the centre $C^{(9)}$ from $n_k=26$ and the sums.
- **(c):** both centre distances (0.0452255, 0.0013747), the member means, the shift $4.046\times10^{-8}$ and the
  inertia.
- **(d):** both merges' $\lVert\mu_a-\mu_b\rVert^2$, $\Delta$ (0.996434, 1.013704), the WCSS identity, the merged
  means and $81=2584-2503$.
- **(e):** all 12 rows of $\ln\mathcal N$, $\ell$ and $\gamma$; $m$, $\sum e^{\ell-m}=1.81574$,
  $\ln p=16.32346$; $\ln|\Sigma_8|$ and the Mahalanobis distance from the stored $\Sigma_8$ (which is symmetric and
  positive definite); $p=28k-1$; and the BIC for k=2, 7, 12 (−2,185,910.07, −2,288,425.50, −2,297,286.16).
- **(f):** $a=0.1013729$, $b=0.2171452$, $s=0.533156$.
- **(f2):** $V=6.84783\times10^{-4}$, the six $I_d$, $I=0.0748901$ and $F_c=0.739086+0.402192=1.141279$.

All agree with the stated results to their printed precision. The one gap is the printed-operand issue in F1.

### 3. The cross-checks are real

These checks compare against independent pipeline or library output:
- the frozen predictions on disk (`predictions/A6LF`, `predictions/A6`, `predictions/KMLF`);
- `track_a.superpixels`, the `merge_log` weights (all 2583) and the union-find roots;
- `select.km_map`, `skarms.gmm_clusters` (labels, BIC, convergence), `skarms.silhouette_fixed` and
  `select.espindola_terms`;
- the stored sweep criteria in `sweep/LF/{GMMLF,KMLF,A6LF}`, key-checked against the final code hash;
- `lf_selection.json` (summed BIC, mean silhouette, mean $F$);
- skimage `slic` labels after each iteration, and `regular_grid`;
- scikit-learn `inertia_`, a one-step Lloyd refit, `predict_proba`, `score_samples`, `bic`, `_n_parameters`
  and `silhouette_samples`;
- `features.feature`.

The hand formulas in `compute.py` are plain numpy and do not call the function they are checked against. The
exceptions are the identity and readback checks listed in F3. None of them carries a claim that is not also
anchored elsewhere.

### 4. The chip and the data

- **The chip:** `ids[int(default_rng(20261203).integers(255))]` over `chipsets.json["scored"]["ids"]` (sorted, and
  equal to `frozen_v3.json["scored_val_chips"]`) gives FR_69573. I re-ran this.
- **It is validation:** FR_69573 is in the scored set and the LF set, and the split CSV lists it as `val`. None of
  the four banned chips is in either set.
- **When the rule was fixed:** file times cannot show it. The rule appears at `DESIGN.md:69`, but `DESIGN.md`
  already lists FR_69573's expected outputs (81 and 585 segments), so someone had already looked at this chip. Two
  points weigh in its favour:
  - The seed follows the project's date-seed convention (20261201, 20261202, ...).
  - The document reports no label-derived number, so the choice of chip cannot bias any result. This does not
    block.
- **What `compute.py` reads:** the chip image, `results/val-full/` (frozen predictions, sweep/LF, `lf_selection.json`,
  `cost.json`) and `configs/`.
  - It installs `protocol.install_label_free_guards` before reading data.
  - Section (g), the only path that reads a mask, is off by default and needs a pre-existing `label_touch.json`
    row. It was not run.
  - The test file uses synthetic masks only.
- **What this review opened:** no test file, no mask, and none of the excluded paths.

### 5. Wording

- The notice says validation numbers are selection numbers, illustrate the method, and are never presented as
  results, and that no F1 or label-derived score is reported. That is correct.
- No result claim appears. "F1" occurs only in the notice and the formula in (g), and the test enforces that no
  F1 value is printed.
- The edge-limited flags for KM-LF and GMM-LF are reported honestly.
- One problem: the notice's "one chip" sentence is false (F2).

### 6. Course maths requirement (`docs/course-requirements.md`)

- **Met:** the requirement asks for actual dataset values, formulas with real numbers, step-by-step working, and
  for K-Means, how observations are assigned and how centroids and distances are calculated.
  - Real Sentinel-2 B4/B8 values become NDVI and then the feature vector.
  - Two clustering steps are shown in full: a k-means assignment and a centroid update (sums / counts), both for
    SLIC (as k-means in spectral-spatial space) and for scikit-learn KMeans.
  - Also shown: Ward merges with the WCSS identity, GMM responsibilities, and BIC, silhouette and Espindola with
    real values.
  - It stays centred on clustering.
- **Needed for presentation:** F1, so the printed arithmetic checks on paper, and the F4 suggestion to expand one
  k-means distance.
- **Not shown with numbers:** the GMM M-step. The document says so openly, which is acceptable.

## Closure, 2026-12-04

The worked-maths part of the correctness audit is closed. B1 and F1-F4 were confirmed fixed (16 tests pass). A residue remains: 16 of 82 printed table and vector entries are off by 0.5 to 3.1 units in the 6th significant figure. No decision depends on them. See `results/review-full/final-audit/gaps/GAPS.md` (G4).

Verdict after closure: READY (residue noted).
