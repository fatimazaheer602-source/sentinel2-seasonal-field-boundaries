# Worked maths: the clustering formulas with real values from chip FR_69573

**Notice.** The worked steps below use one chip of the validation split (FR_69573); the selection aggregates in sections (e), (f) and (f2) use the 269 label-free validation chips. Validation numbers are selection numbers: they illustrate the method and are never presented as results. This document reports no F1 or any other label-derived score. The chip is FR_69573, from the validation split of the AI4Boundaries dataset. It was chosen by a fixed rule, not by eye: `ids[int(np.random.default_rng(20261203).integers(len(ids)))]` over the 255 scored validation chip ids, seed 20261203. The parameters are the frozen ones of `configs/frozen_v3.json`; nothing here was tuned. The purpose is to show that the formulas written on the poster are the formulas the code computes: each by-hand number is reproduced from the raw values and then compared with the pipeline's own output.

## Data

The data are the France validation chips of AI4Boundaries, an open dataset of Sentinel-2 imagery with field-parcel references (Earth System Science Data 15, 317, 2023; https://essd.copernicus.org/articles/15/317/2023/; licence CC BY 4.0; contains modified Copernicus Sentinel data 2019). Each chip is 256 by 256 pixels at 10 m (EPSG:3035) with six monthly steps dated 2019-03-01, 2019-04-01, 2019-05-01, 2019-06-01, 2019-07-01, 2019-08-01 (day offsets 0, 31, 61, 92, 122, 153). The dataset authors built the monthly composites from Sentinel-2 L2A with a cloud mask, Hampel filtering, linear interpolation, Savitzky-Golay smoothing and a monthly median, which is why the stored reflectances (times 10000) carry fractions. Bands B2, B3, B4 and B8 are stored; the pipeline recomputes NDVI from B4 and B8 and does not use the shipped NDVI layer. No label of any kind is read in this document.

## Notation

| symbol | meaning |
|---|---|
| $p$ | a pixel, index $i = 256\,\text{row} + \text{col}$ |
| $\text{NDVI}_t(p)$ | $(B8_t-B4_t)/(B8_t+B4_t)$, $t=1..6$ (1 March to 1 August 2019) |
| $f(p),\ x_i$ | feature vector $\text{NDVI}(p)/\sqrt{6}\in\mathbb{R}^6$. Write $x_i=f(p_i)$: $x$ is the same vector, used where a clustering step takes it as input. All distances, inertias, log-densities, $\tau$ and $V$ below are in these $f$ units. $\lVert f(p)-f(q)\rVert^2$ is the mean squared NDVI difference. |
| $r$ | $\max f-\min f$ over all pixels and the six channels |
| $S$ | SLIC grid step; $m_0$ the compactness; $N$ the requested number of superpixels |
| $n_R,\ s_R$ | pixel count and feature sum of a region $R$; mean $\mu_R=s_R/n_R$ |
| $\Delta(a,b)$ | Ward increment of merging regions $a$ and $b$ |
| $\tau$ | Ward stopping threshold (f units) |

Arms used: A6-LF (N=3000, m0=0.16, tau=1), A6 (N=12000, m0=0.16, tau=0.681292), KM-LF (k=2, a=1), GMM-LF (k=12, a=1). The label-free rows are used for the hand work because their whole chain is unsupervised. The label-free criteria differ by arm: A6-LF selects by the Espindola criterion (section f2), KM-LF by mean silhouette (section f), GMM-LF by BIC (section e). One chip only illustrates the per-chip term; the actual rule aggregates over the 269 label-free chips, and each section cites that aggregate from `lf_selection.json` and re-derives it from the stored label-free criteria.

## (a) The feature vector of a pixel

The worked pixels are the first three entries of the fixed silhouette sample (`default_rng(20261201).choice(65536, 5000, replace=False)`): $P_1$ = pixel 59471 (row 232, column 79), $P_2$ = pixel 19656 (row 76, column 200), $P_3$ = pixel 48019 (row 187, column 147).

$$\text{NDVI}_t=\frac{B8_t-B4_t}{B8_t+B4_t},\qquad x=\frac{1}{\sqrt{6}}\left(\text{NDVI}_1,\dots,\text{NDVI}_6\right)$$

The division is done in float64 and the result is then rounded to float32, as `io.ndvi` does; the table shows the rounded NDVI.

**$P_1$**

| t | date | B4 | B8 | NDVI | status |
|---|---|---|---|---|---|
| 1 | 2019-03-01 | 621.75 | 1961.5 | $0.51863$ | valid |
| 2 | 2019-04-01 | 688.75 | 2218 | $0.526103$ | valid |
| 3 | 2019-05-01 | 746 | 2598 | $0.553828$ | valid |
| 4 | 2019-06-01 | 732.5 | 2380.5 | $0.529393$ | valid |
| 5 | 2019-07-01 | 761.25 | 2380 | $0.51532$ | valid |
| 6 | 2019-08-01 | 690 | 2129 | $0.510465$ | valid |

For month 1: $$\text{NDVI}_1=\frac{1961.5-621.75}{1961.5+621.75}=0.51863$$

$$x(P_1)=\frac{1}{\sqrt{6}}\left(0.51863,\ 0.526103,\ 0.553828,\ 0.529393,\ 0.51532,\ 0.510465\right)=\left(0.21173,\ 0.214781,\ 0.226099,\ 0.216124,\ 0.210379,\ 0.208396\right)$$

**$P_2$**

| t | date | B4 | B8 | NDVI | status |
|---|---|---|---|---|---|
| 1 | 2019-03-01 | 231.5 | 1902.5 | $0.783037$ | valid |
| 2 | 2019-04-01 | 285 | 2027 | $0.75346$ | valid |
| 3 | 2019-05-01 | 405.5 | 2618 | $0.731768$ | valid |
| 4 | 2019-06-01 | 342 | 2533 | $0.762087$ | valid |
| 5 | 2019-07-01 | 337.25 | 2489.5 | $0.761387$ | valid |
| 6 | 2019-08-01 | 283.25 | 2251.5 | $0.776507$ | valid |

For month 1: $$\text{NDVI}_1=\frac{1902.5-231.5}{1902.5+231.5}=0.783037$$

$$x(P_2)=\frac{1}{\sqrt{6}}\left(0.783037,\ 0.75346,\ 0.731768,\ 0.762087,\ 0.761387,\ 0.776507\right)=\left(0.319673,\ 0.307599,\ 0.298743,\ 0.311121,\ 0.310835,\ 0.317007\right)$$

**$P_3$**

| t | date | B4 | B8 | NDVI | status |
|---|---|---|---|---|---|
| 1 | 2019-03-01 | 238 | 2300 | $0.812451$ | valid |
| 2 | 2019-04-01 | 317.5 | 2436 | $0.769384$ | valid |
| 3 | 2019-05-01 | 300.5 | 2759 | $0.803563$ | valid |
| 4 | 2019-06-01 | 346.75 | 2804.5 | $0.779929$ | valid |
| 5 | 2019-07-01 | 307.75 | 2838 | $0.804339$ | valid |
| 6 | 2019-08-01 | 253.5 | 2494.5 | $0.815502$ | valid |

For month 1: $$\text{NDVI}_1=\frac{2300-238}{2300+238}=0.812451$$

$$x(P_3)=\frac{1}{\sqrt{6}}\left(0.812451,\ 0.769384,\ 0.803563,\ 0.779929,\ 0.804339,\ 0.815502\right)=\left(0.331682,\ 0.3141,\ 0.328053,\ 0.318405,\ 0.32837,\ 0.332927\right)$$

None of the three pixels has an invalid month, so no interpolation is needed for them. The interpolation rule (linear in time over the day offsets, nearest valid value held at the ends) is checked on synthetic input in the test file.

Because of the factor $1/\sqrt{6}$, the squared distance between two pixels is the mean squared NDVI difference:

$$\lVert x(P_1)-x(P_2)\rVert^2=\frac{1}{6}\sum_{t=1}^{6}\left(\text{NDVI}_t(P_1)-\text{NDVI}_t(P_2)\right)^2=\frac{1}{6}\left(0.069911 + 0.0516913 + 0.0316627 + 0.0541465 + 0.0605487 + 0.0707782\right)=0.0564564$$

Over the whole chip $f_{\min}=0.0408561$, $f_{\max}=0.376503$, so $r=0.335647$. This $r$ is used in section (b).

**cross-check:** a: feature vector of pixel 59471 (row 232, col 79) vs features.feature: over 6 values (the first 6 are stored in values.json), max |diff| = 0.0e+00 (max relative-above-1 diff 0.0e+00), PASS

**cross-check:** a: feature vector of pixel 19656 (row 76, col 200) vs features.feature: over 6 values (the first 6 are stored in values.json), max |diff| = 0.0e+00 (max relative-above-1 diff 0.0e+00), PASS

**cross-check:** a: feature vector of pixel 48019 (row 187, col 147) vs features.feature: over 6 values (the first 6 are stored in values.json), max |diff| = 0.0e+00 (max relative-above-1 diff 0.0e+00), PASS

**identity check:** a: ||x(P1)-x(P2)||^2 == (1/6) sum dNDVI^2 (identity: both sides from the hand vectors): left side = $0.0564564$, right side = $0.0564564$, |diff| = 6.9e-18, PASS

**identity check:** a: r == np.ptp(f) (identity: the same quantity computed twice): left side = $0.335647$, right side = $0.335647$, |diff| = 0.0e+00, PASS

## (b) One SLIC assignment (k-means in position and spectral space), A6-LF

SLIC is k-means on the 8-vector (row, column, six spectral values) with a restricted search window. Seeds sit on a grid with step $S=\mathrm{round}\sqrt{HW/N}$ (computed 4.6739, rounded to $S=5$, first seed at offset 2), giving 2601 seeds for $N=3000$. The code passes compactness $m_0/r=0.476692$ with $r=0.335647$. skimage rescales the image to $[0,1]$ and multiplies by $r/m_0$, so the internal colour is $I(p)=(f(p)-f_{\min})/m_0$; the range $r$ cancels, which is why the code passes $m_0/r$. Iteration 1 is purely spatial because the seed colours start at zero, so $\lVert I(p)-0\rVert^2$ is the same for every candidate centre. The distance minimised (squared, no square root) is

$$D(p,k)=\frac{(y_p-y_k)^2+(x_p-x_k)^2}{S^2}+\lVert I(p)-c_k\rVert^2=\frac{\lVert f(p)-\mu_k\rVert^2}{m_0^2}+\frac{(y_p-y_k)^2+(x_p-x_k)^2}{S^2}$$

Each centre $k$ competes only for pixels in a window of $\pm 2S$ around it. Ten iterations are run; the final labels come from the tenth assignment, made against the centres $C^{(9)}$ computed after the ninth. The by-hand numbers use a numpy reimplementation of the skimage loop (`worked_maths/slic_ref.py`) that reproduces skimage's labels on all 65536 pixels after every iteration 1 to 10.

**The pixel.** It must belong to a raw SLIC segment that the connectivity pass left unchanged. The first such pixel in the silhouette-sample order is the sample entry number 0 (counting from 0): pixel 59471, row 232, column 79. Its feature vector is $f=\left(0.21173,\ 0.214781,\ 0.226099,\ 0.216124,\ 0.210379,\ 0.208396\right)$ and its internal colour $I=\left(1.06796,\ 1.08703,\ 1.15777,\ 1.09542,\ 1.05952,\ 1.04713\right)$.

16 centres have this pixel in their window. The winner and the two runners-up:

| centre label | (y_k, x_k) | spatial term | colour term, I-c squared norm | same in f units, f-mu squared norm / m0^2 | D |
|---|---|---|---|---|---|
| 2362 | (232.462, 77.3462) | $0.117929$ | $0.0376634$ | $0.0376634$ | $0.155592$ |
| 2363 | (232.697, 82.3636) | $0.471993$ | $0.0796215$ | $0.0796215$ | $0.551614$ |
| 2413 | (236.632, 77) | $1.01806$ | $0.466256$ | $0.466256$ | $1.48432$ |

Winner, centre 2362: centre colour $c_k=\left(1.18237,\ 1.18095,\ 1.14018,\ 1.13859,\ 1.14211,\ 1.12934\right)$ (internal units), i.e. $\mu_k=f_{\min}+m_0 c_k$ and NDVI trajectory $\sqrt{6}\,\mu_k=\left(0.563468,\ 0.562913,\ 0.546934,\ 0.54631,\ 0.54769,\ 0.542686\right)$.

$$D={\frac{(-0.461538)^2+(1.65385)^2}{5^2}}+\lVert I-c_k\rVert^2=0.117929+0.0376634=0.155592$$

The arg-min is centre 2362, which is the raw label of this pixel. The raw segment became superpixel 2358 after the connectivity pass. Raw segments: 2601; superpixels after the pass: 2584; empty segments per iteration: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0].

For A6 (the validation-tuned arm, N=12000, same $m_0$) the same quantities are $S=2$ and 16384 seeds; no hand numbers are shown for it.

**cross-check:** b: step S for N=3000: pipeline value = $5$, hand value = $5$, |diff| = 0.0e+00, PASS

**cross-check:** b: seed count for N=3000: pipeline value = $2601$, hand value = $2601$, |diff| = 0.0e+00, PASS

**cross-check:** b: first seed offset for N=3000: pipeline value = $2$, hand value = $2$, |diff| = 0.0e+00, PASS

**cross-check:** b: step S for N=12000: pipeline value = $2$, hand value = $2$, |diff| = 0.0e+00, PASS

**cross-check:** b: seed count for N=12000: pipeline value = $16384$, hand value = $16384$, |diff| = 0.0e+00, PASS

**cross-check:** b: first seed offset for N=12000: pipeline value = $1$, hand value = $1$, |diff| = 0.0e+00, PASS

**cross-check:** b: reimplementation L(10) == skimage slic(max_num_iter=10, no connectivity), all 65536 pixels: exact equality of all [256, 256] entries (sha256 505b65d0bef9), PASS

**cross-check:** b: reimplementation L(9) == skimage slic(max_num_iter=9, no connectivity): exact equality of all [256, 256] entries (sha256 44d287272dbf), PASS

**cross-check:** b: reimplementation equals skimage after each of iterations 1..10 (count of equal iterations): pipeline value = 10, hand value = 10, exact equality, PASS

**cross-check:** b: connectivity pass on L(10) == track_a.superpixels(f, 3000, 0.16): exact equality of all [256, 256] entries (sha256 9e69d4b840f6), PASS

**reimplementation check:** b: hand internal image I = (f - fmin)/m0 == slic_ref.internal_image (reimplementation check): over 393216 values (the first 8 are stored in values.json), max |diff| = 4.4e-16 (max relative-above-1 diff 2.2e-16), PASS

**reimplementation check:** b: arg-min of D over the candidate centres == L(10) of the reimplementation at the pixel (reimplementation check): reimplementation value = 2362, hand value = 2362, exact equality, PASS

**reimplementation check:** b: D of the winner == the reimplementation's stored minimum distance at the pixel (reimplementation check): reimplementation value = $0.155592$, hand value = $0.155592$, |diff| = 2.8e-17, PASS

**reimplementation check:** b: D of centre 2362 == direct evaluation of the reimplementation (reimplementation check): reimplementation value = $0.155592$, hand value = $0.155592$, |diff| = 2.8e-17, PASS

**identity check:** b: colour term of centre 2362: ||I - c||^2 == ||f - mu||^2 / m0^2 (identity check): left side = $0.0376634$, right side = $0.0376634$, |diff| = 2.1e-17, PASS

**reimplementation check:** b: D of centre 2363 == direct evaluation of the reimplementation (reimplementation check): reimplementation value = $0.551614$, hand value = $0.551614$, |diff| = 0.0e+00, PASS

**identity check:** b: colour term of centre 2363: ||I - c||^2 == ||f - mu||^2 / m0^2 (identity check): left side = $0.0796215$, right side = $0.0796215$, |diff| = 0.0e+00, PASS

**reimplementation check:** b: D of centre 2413 == direct evaluation of the reimplementation (reimplementation check): reimplementation value = $1.48432$, hand value = $1.48432$, |diff| = 0.0e+00, PASS

**identity check:** b: colour term of centre 2413: ||I - c||^2 == ||f - mu||^2 / m0^2 (identity check): left side = $0.466256$, right side = $0.466256$, |diff| = 2.8e-16, PASS

**identity check:** b: final superpixel id of the raw segment == id read back from track_a.superpixels (identity check): left side = 2358, right side = 2358, exact equality, PASS

## (b2) One SLIC centre update (the k-means step)

The centre used in (b) is the mean of the pixels that skimage's ninth assignment gave to centre 2362:

$$C^{(9)}_k=\frac{1}{n_k}\sum_{p:\,L^{(9)}(p)=k}\left(y_p,\,x_p,\,I(p)\right)$$

$$n_k=26,\quad \sum y=6044,\quad \sum x=2011,\quad \sum I=\left(30.7415,\ 30.7047,\ 29.6447,\ 29.6032,\ 29.6948,\ 29.3629\right)$$

$$C^{(9)}_k=\left(232.462,\ 77.3462,\ \left(1.18237,\ 1.18095,\ 1.14018,\ 1.13859,\ 1.14211,\ 1.12934\right)\right)$$

In NDVI units the centre colour is $\sqrt{6}(f_{\min}+m_0c)=\left(0.563468,\ 0.562913,\ 0.546934,\ 0.54631,\ 0.54769,\ 0.542686\right)$. The update $C^{(10)}$ after the last assignment is computed by the library but never used for an assignment.

**reimplementation check:** b2: hand centre (y, x) == reimplementation C(9) (reimplementation check): over 2 values (the first 2 are stored in values.json), max |diff| = 0.0e+00 (max relative-above-1 diff 0.0e+00), PASS

**reimplementation check:** b2: hand centre colour == reimplementation C(9) (reimplementation check): over 6 values (the first 6 are stored in values.json), max |diff| = 4.4e-16 (max relative-above-1 diff 3.9e-16), PASS

**identity check:** b2: hand centre == the centre used in the distance of (b) (identity check): over 8 values (the first 8 are stored in values.json), max |diff| = 4.4e-16 (max relative-above-1 diff 3.9e-16), PASS

## (c) One k-means assignment and one centre update (KM-LF, k=2)

scikit-learn `KMeans` (k-means++ start, 10 restarts, Lloyd iterations, `tol=1e-4`, seed 20261201; scikit-learn scales `tol` by the mean per-feature variance of the data, here 2.6e-03, to an absolute threshold of 2.6e-07 on the squared centre shift) is fitted on the 65536 six-dimensional pixel vectors $x_i$ (no scaling beyond the $1/\sqrt{6}$ already in $f$). Lloyd's two steps:

$$j^*(x)=\arg\min_j\lVert x-c_j\rVert^2,\qquad c_j\leftarrow\frac{1}{n_j}\sum_{x\in C_j}x$$

$$c_1=\left(0.309009,\ 0.299536,\ 0.287841,\ 0.300586,\ 0.301783,\ 0.30472\right)\quad\text{(NDVI trajectory }\sqrt{6}\,c_1=\left(0.756914,\ 0.733711,\ 0.705064,\ 0.736281,\ 0.739213,\ 0.746409\right)\text{)}$$

$$c_2=\left(0.217096,\ 0.207278,\ 0.200677,\ 0.200863,\ 0.193583,\ 0.197065\right)\quad\text{(NDVI trajectory }\sqrt{6}\,c_2=\left(0.531775,\ 0.507726,\ 0.491557,\ 0.492013,\ 0.474181,\ 0.482708\right)\text{)}$$

**Assignment of pixel 59471** ($x=\left(0.21173,\ 0.214781,\ 0.226099,\ 0.216124,\ 0.210379,\ 0.208396\right)$):

$$\lVert x-c_1\rVert^2=\sum_{t=1}^{6}(x_t-c_{1,t})^2=(0.2117296519-0.309008661)^2 + (0.2147806584-0.2995361018)^2 + (0.2260992373-0.2878410008)^2 + (0.2161237456-0.3005856395)^2 + (0.2103786563-0.3017825543)^2 + (0.2083963525-0.3047202596)^2=0.00946321 + 0.00718349 + 0.00381205 + 0.00713381 + 0.00835467 + 0.0092783=0.0452255$$

$$\lVert x-c_2\rVert^2=\sum_{t=1}^{6}(x_t-c_{2,t})^2=(0.2117296519-0.2170962571)^2 + (0.2147806584-0.2072783874)^2 + (0.2260992373-0.2006773207)^2 + (0.2161237456-0.2008633239)^2 + (0.2103786563-0.1935834116)^2 + (0.2083963525-0.1970648382)^2=2.88005\times 10^{-5} + 5.62841\times 10^{-5} + 0.000646274 + 0.00023288 + 0.00028208 + 0.000128403=0.00137472$$

The smaller distance is to centre 2, so the pixel is assigned to cluster 2.

**Centre update** from the final assignment:

$$n_1=52528,\quad \sum x=\left(16230.6,\ 15733,\ 15118.6,\ 15788.1,\ 15850.9,\ 16005.4\right),\quad \mu_1=\frac{\sum x}{n_1}=\left(0.30899,\ 0.299516,\ 0.28782,\ 0.300566,\ 0.301762,\ 0.304702\right)$$

$$n_2=13008,\quad \sum x=\left(2823.05,\ 2695.38,\ 2609.66,\ 2611.78,\ 2516.95,\ 2562.11\right),\quad \mu_2=\frac{\sum x}{n_2}=\left(0.217024,\ 0.20721,\ 0.20062,\ 0.200782,\ 0.193492,\ 0.196964\right)$$

The fitted centres are not exactly the member means: the last iteration stopped on the tolerance rule, so the stored centres differ slightly from the member means (shift $\sum_j\lVert\mu_j-c_j\rVert^2=4.04593\times 10^{-8}$; `n_iter` = 13).

$$\text{inertia}=\sum_{i=1}^{65536}\min_j\lVert x_i-c_j\rVert^2=418.619$$

The KM-LF arm raster is the 4-connected components of the cluster map (minimum mapping unit a=1 changes nothing): 585 segments.

**cross-check:** c: refit labels_ == select.km_map(ChipData, k): exact equality of all [256, 256] entries (sha256 e4446ad4ea01), PASS

**cross-check:** c: arg-min of ||x - c_j||^2 over cluster_centers_ reproduces labels_ on all 65536 pixels: exact equality of all [65536] entries (sha256 f4f5ebca7e5f), PASS

**cross-check:** c: member means mu_j == one Lloyd step of KMeans from cluster_centers_ (library anchor): over 12 values (the first 2 are stored in values.json), max |diff| = 4.7e-15 (max relative-above-1 diff 4.7e-15), PASS

**cross-check:** c: inertia = sum_i min_j ||x_i - c_j||^2 == km.inertia_: pipeline value = $418.619$, hand value = $418.619$, |diff| = 6.1e-12, PASS

**cross-check:** c: skarms.mmu_merge(cluster_components(C), 1) == predictions/KMLF: exact equality of all [256, 256] entries (sha256 a476660064e2), PASS

## (d) One Ward merge and the $\tau$ stopping rule (A6-LF)

The 2584 superpixels of (b) form a region adjacency graph (4-adjacency). Every edge carries the Ward increment

$$\Delta(a,b)=\frac{n_an_b}{n_a+n_b}\left\lVert\mu_a-\mu_b\right\rVert^2=\mathrm{WCSS}(a\cup b)-\mathrm{WCSS}(a)-\mathrm{WCSS}(b)$$

and the pair with the smallest increment is merged until one region is left; the merged mean is $\mu_{a\cup b}=(s_a+s_b)/(n_a+n_b)$. The log of all merges is replayed up to the first entry whose weight is at least $\tau$. With $\tau=1$: the log has 2583 entries, the first entry with weight $\ge\tau$ is entry $k(\tau)=2503$ (counting from 0), so the final segment count is $n_{sp}-k(\tau)=2584-2503=81$. The weights are not monotone: 349 of the first 2503 entries are larger than their successor. For all 2583 entries the increment recomputed from the (n, s) state of the two regions equals the logged weight, largest relative difference 0.0e+00.

**Last merge applied (weight below $\tau$)**, log entry 2502: regions $a$ (node 2394) and $b$ (node 2572).

$$n_a=1038,\ n_b=18,\quad \mu_a=\left(0.323879,\ 0.312815,\ 0.302278,\ 0.305432,\ 0.311792,\ 0.316338\right),\quad \mu_b=\left(0.208958,\ 0.219045,\ 0.208817,\ 0.216552,\ 0.214802,\ 0.225364\right)$$

$$\lVert\mu_a-\mu_b\rVert^2=0.0563174,\qquad \Delta=\frac{1038\cdot 18}{1038+18}\cdot 0.0563174=0.996434$$

$$\Delta=0.996434\ <\ \tau=1\ \Rightarrow\ \text{merge applied}$$

Merged region: $n=1056$, $\mu_{a\cup b}=\left(0.32192,\ 0.311216,\ 0.300685,\ 0.303917,\ 0.310139,\ 0.314787\right)$; NDVI trajectories $\sqrt{6}\mu_a=\left(0.793338,\ 0.766237,\ 0.740426,\ 0.748152,\ 0.763731,\ 0.774866\right)$, $\sqrt{6}\mu_b=\left(0.511842,\ 0.536547,\ 0.511496,\ 0.530441,\ 0.526154,\ 0.552027\right)$. Direct check from pixel values:

$$\mathrm{WCSS}(a\cup b)-\mathrm{WCSS}(a)-\mathrm{WCSS}(b)=4.46399137-3.32593705-0.141620629=0.996434$$

**First merge not applied (weight at least $\tau$, replay stops)**, log entry 2503: regions $a$ (node 2) and $b$ (node 356).

$$n_a=2046,\ n_b=48,\quad \mu_a=\left(0.297667,\ 0.278093,\ 0.253132,\ 0.258133,\ 0.259874,\ 0.266949\right),\quad \mu_b=\left(0.216672,\ 0.202463,\ 0.21721,\ 0.310098,\ 0.312325,\ 0.317862\right)$$

$$\lVert\mu_a-\mu_b\rVert^2=0.0216143,\qquad \Delta=\frac{2046\cdot 48}{2046+48}\cdot 0.0216143=1.0137$$

$$\Delta=1.0137\ \ge\ \tau=1\ \Rightarrow\ \text{stop}$$

Region that would result (not applied): $n=2094$, $\mu_{a\cup b}=\left(0.295811,\ 0.276359,\ 0.252308,\ 0.259324,\ 0.261076,\ 0.268116\right)$; NDVI trajectories $\sqrt{6}\mu_a=\left(0.729133,\ 0.681186,\ 0.620044,\ 0.632294,\ 0.636558,\ 0.653888\right)$, $\sqrt{6}\mu_b=\left(0.530735,\ 0.495931,\ 0.532053,\ 0.759581,\ 0.765038,\ 0.7786\right)$. Direct check from pixel values:

$$\mathrm{WCSS}(a\cup b)-\mathrm{WCSS}(a)-\mathrm{WCSS}(b)=11.0387487-9.79840003-0.226644261=1.0137$$

Auxiliary arm A6 (validation-tuned), no hand detail:

| arm | N | m0 | tau | n_sp | k(tau) | final segments |
|---|---|---|---|---|---|---|
| A6-LF | 3000 | 0.16 | 1 | 2584 | 2503 | 81 |
| A6 | 12000 | 0.16 | 0.681292 | 16327 | 16212 | 115 |

SKW (scikit-learn Ward on superpixel means) has the same Ward form, but each superpixel counts as one point: $n$ is the number of superpixels in a cluster and $\mu$ is the unweighted mean of their means, not pixel-weighted as in A6 (`skarms.skw_labels` passes one row per superpixel to `AgglomerativeClustering`, and scikit-learn's `ward_tree` starts every leaf with a count of 1). It is not shown separately.

**cross-check:** d: track_a.superpixels(f, N, m0) used for the log == the connectivity output of (b): exact equality of all [256, 256] entries (sha256 81ad988f475e), PASS

**cross-check:** d: Ward increment recomputed from (n, s) state for every one of the 2583 log entries == log.weight: over 2583 values (the first 8 are stored in values.json), max |diff| = 0.0e+00 (max relative-above-1 diff 0.0e+00), PASS

**cross-check:** d: union-find roots of the replay equal the logged (src, dst) nodes: exact equality of all [2, 2583] entries (sha256 e9a66fc7ba76), PASS

**cross-check:** d: track_a.replay(log, [tau]) == predictions/A6LF: exact equality of all [256, 256] entries (sha256 9797f25f3120), PASS

**cross-check:** d: segment count of the replay == n_sp - k(tau): pipeline value = 81, hand value = 81, exact equality, PASS

**identity check:** d: n_a of merge 2502 == pixel count of the region (identity check: both from the hand replay): left side = $1038$, right side = $1038$, |diff| = 0.0e+00, PASS

**identity check:** d: n_b of merge 2502 == pixel count of the region (identity check: both from the hand replay): left side = $18$, right side = $18$, |diff| = 0.0e+00, PASS

**cross-check:** d: Delta of merge 2502 == log.weight[2502]: pipeline value = $0.996434$, hand value = $0.996434$, |diff| = 0.0e+00, PASS

**identity check:** d: Delta of merge 2502 == WCSS(a u b) - WCSS(a) - WCSS(b), from pixel values (identity check): left side = $0.996434$, right side = $0.996434$, |diff| = 3.3e-16, PASS

**identity check:** d: n_a of merge 2503 == pixel count of the region (identity check: both from the hand replay): left side = $2046$, right side = $2046$, |diff| = 0.0e+00, PASS

**identity check:** d: n_b of merge 2503 == pixel count of the region (identity check: both from the hand replay): left side = $48$, right side = $48$, |diff| = 0.0e+00, PASS

**cross-check:** d: Delta of merge 2503 == log.weight[2503]: pipeline value = $1.0137$, hand value = $1.0137$, |diff| = 0.0e+00, PASS

**identity check:** d: Delta of merge 2503 == WCSS(a u b) - WCSS(a) - WCSS(b), from pixel values (identity check): left side = $1.0137$, right side = $1.0137$, |diff| = 2.2e-16, PASS

**cross-check:** d-aux: track_a.segment_track_a(f, 12000, 0.16, tau_A6) == predictions/A6: exact equality of all [256, 256] entries (sha256 4f1a68ffdd80), PASS

**cross-check:** d-aux: replay at tau_A6 == predictions/A6: exact equality of all [256, 256] entries (sha256 4f1a68ffdd80), PASS

**cross-check:** d-aux: segments == n_sp - k(tau): pipeline value = 115, hand value = 115, exact equality, PASS

## (e) Gaussian mixture by EM: responsibilities of a pixel and the BIC (GMM-LF, k=12)

A mixture of $k$ full-covariance Gaussians is initialised from the k-means partition (weights $n_j/n$, member means, member covariances plus $10^{-6}I$) and fitted by EM. The E-step gives the responsibility of component $j$ for $x$:

$$\ell_j=\ln\pi_j+\ln\mathcal{N}(x\mid\mu_j,\Sigma_j),\quad \ln\mathcal{N}=-\tfrac12\left(d\ln2\pi+\lVert(x-\mu_j)^\top L_j\rVert^2\right)+\sum\ln\mathrm{diag}(L_j)$$

$$\gamma_j(x)=\exp\left(\ell_j-\mathrm{LSE}(\ell)\right),\quad \mathrm{LSE}(\ell)=m+\ln\sum_j e^{\ell_j-m},\ m=\max_j\ell_j,\quad \ln p(x)=\mathrm{LSE}(\ell)$$

where $\Sigma_j^{-1}=L_jL_j^\top$ and $\sum\ln\mathrm{diag}(L_j)=-\tfrac12\ln|\Sigma_j|$, $d=6$.

Pixel 59471, $x=\left(0.21173,\ 0.214781,\ 0.226099,\ 0.216124,\ 0.210379,\ 0.208396\right)$ (fitted model; EM ran 31 iterations and converged):

| j | ln pi_j | -1/2 ln\|Sigma_j\| | Mahalanobis^2 | ln N_j | l_j | gamma_j |
|---|---|---|---|---|---|---|
| 1 | $-2.23362$ | $26.4914$ | $21.1715$ | $10.3921$ | $8.15847$ | $0.000284441$ |
| 2 | $-3.79859$ | $22.08$ | $1.0684$ | $16.0322$ | $12.2336$ | $0.016741$ |
| 3 | $-1.63064$ | $29.8033$ | $150.275$ | $-50.8477$ | $-52.4784$ | $1.31748\times 10^{-30}$ |
| 4 | $-3.07449$ | $25.2711$ | $46.3394$ | $-3.41221$ | $-6.4867$ | $1.24072\times 10^{-10}$ |
| 5 | $-4.47075$ | $28.8013$ | $35.1693$ | $5.70305$ | $1.2323$ | $2.79251\times 10^{-7}$ |
| 6 | $-1.65488$ | $27.8575$ | $55.7219$ | $-5.5171$ | $-7.17199$ | $6.25256\times 10^{-11}$ |
| 7 | $-3.02417$ | $25.263$ | $3.53794$ | $17.9804$ | $14.9562$ | $0.254803$ |
| 8 | $-2.66557$ | $25.9397$ | $4.06708$ | $18.3925$ | $15.727$ | $0.55074$ |
| 9 | $-3.49157$ | $22.8633$ | $7.70321$ | $13.4981$ | $10.0065$ | $0.00180546$ |
| 10 | $-2.20207$ | $30.2269$ | $163.514$ | $-57.0436$ | $-59.2457$ | $1.51612\times 10^{-33}$ |
| 11 | $-2.50855$ | $26.8186$ | $8.42476$ | $17.0926$ | $14.5841$ | $0.175626$ |
| 12 | $-2.46139$ | $26.6013$ | $90.9779$ | $-24.4012$ | $-26.8626$ | $1.75597\times 10^{-19}$ |

$$m=15.727,\quad \sum_j e^{\ell_j-m}=1.81574,\quad \ln p(x)=15.727+\ln(1.81574)=16.3235$$

The largest responsibility is component 8, $\gamma_{8}=0.55074$. Its parameters:

$$\mu_{8}=\left(0.195732,\ 0.188713,\ 0.183852,\ 0.178874,\ 0.170075,\ 0.171161\right),\qquad \Sigma_{8}=\begin{bmatrix}0.00144751 & 0.00142058 & 0.00107045 & 0.00126984 & 0.0013111 & 0.00138011 \\ 0.00142058 & 0.00158879 & 0.00107261 & 0.00131669 & 0.00132703 & 0.00139648 \\ 0.00107045 & 0.00107261 & 0.00117877 & 0.00119323 & 0.00118456 & 0.00116757 \\ 0.00126984 & 0.00131669 & 0.00119323 & 0.00137658 & 0.0013616 & 0.00136837 \\ 0.0013111 & 0.00132703 & 0.00118456 & 0.0013616 & 0.00141895 & 0.001415 \\ 0.00138011 & 0.00139648 & 0.00116757 & 0.00136837 & 0.001415 & 0.00149296\end{bmatrix}$$

**cross-check:** e: k=2: refit KMeans labels == select.km_map: exact equality of all [256, 256] entries (sha256 e4446ad4ea01), PASS

**cross-check:** e: k=2: gm.predict(X) == skarms.gmm_clusters labels: exact equality of all [256, 256] entries (sha256 d5212a715dd1), PASS

**cross-check:** e: k=2: converged_ == skarms.gmm_clusters converged flag: pipeline value = True, hand value = True, exact equality, PASS

**cross-check:** e: k=7: refit KMeans labels == select.km_map: exact equality of all [256, 256] entries (sha256 c445370d0b01), PASS

**cross-check:** e: k=7: gm.predict(X) == skarms.gmm_clusters labels: exact equality of all [256, 256] entries (sha256 96599e4abc12), PASS

**cross-check:** e: k=7: converged_ == skarms.gmm_clusters converged flag: pipeline value = True, hand value = True, exact equality, PASS

**cross-check:** e: k=12: refit KMeans labels == select.km_map: exact equality of all [256, 256] entries (sha256 b5ffa9d5c08a), PASS

**cross-check:** e: k=12: gm.predict(X) == skarms.gmm_clusters labels: exact equality of all [256, 256] entries (sha256 a65c3b1179cf), PASS

**cross-check:** e: k=12: converged_ == skarms.gmm_clusters converged flag: pipeline value = True, hand value = True, exact equality, PASS

**identity check:** e: sum_j gamma_j == 1 (identity check: true by construction): left side = $1$, right side = $1$, |diff| = 4.4e-16, PASS

**cross-check:** e: gamma == gm.predict_proba(x): over 12 values (the first 12 are stored in values.json), max |diff| = 1.8e-15 (max relative-above-1 diff 1.8e-15), PASS

**cross-check:** e: ln p(x) == gm.score_samples(x): pipeline value = $16.3235$, hand value = $16.3235$, |diff| = 0.0e+00, PASS

**cross-check:** e: arg-max gamma == gm.predict(x) (0-based component index): pipeline value = 7, hand value = 7, exact equality, PASS

**identity check:** e: -1/2 ln|Sigma_j| from slogdet == sum ln diag(L_j) (identity check): over 12 values (the first 12 are stored in values.json), max |diff| = 7.1e-15 (max relative-above-1 diff 2.7e-16), PASS

**identity check:** e: Sigma_j^-1 == L_j L_j^T for every component (identity check): over 432 values (the first 8 are stored in values.json), max |diff| = 5.4e-10 (max relative-above-1 diff 6.7e-13), PASS

**identity check:** e: Mahalanobis^2 via ||(x-mu)^T L||^2 == (x-mu)^T Sigma^-1 (x-mu) (identity check): over 12 values (the first 12 are stored in values.json), max |diff| = 4.0e-13 (max relative-above-1 diff 2.4e-15), PASS

**BIC.** The M-step formulas ($\pi_j=\frac{1}{n}\sum_i\gamma_{ij}$, $\mu_j=\sum_i\gamma_{ij}x_i/\sum_i\gamma_{ij}$, $\Sigma_j$ the responsibility-weighted scatter plus $10^{-6}I$) are not shown with numbers. The model-selection score is

$$\mathrm{BIC}=-2\ln\hat L+p\ln n,\qquad p=k\frac{d(d+1)}{2}+kd+(k-1)=28k-1,\qquad \ln\hat L=\sum_{i=1}^{n}\ln p(x_i)$$

with $n=65536$ and $\ln n=11.090355$ (all 65536 pixels).

| k | ln L | p = 28k-1 | p ln n | -2 ln L | BIC |
|---|---|---|---|---|---|
| 2 | $1093260.021$ | 55 | $609.97$ | $-2186520.04$ | $-2185910.07$ |
| 7 | $1145294.059$ | 195 | $2162.62$ | $-2290588.12$ | $-2288425.50$ |
| 12 | $1150500.716$ | 335 | $3715.27$ | $-2301001.43$ | $-2297286.16$ |

$$k=2:\ \mathrm{BIC}=-2(1093260.021)+55\cdot11.090355=-2185910.07$$

$$k=7:\ \mathrm{BIC}=-2(1145294.059)+195\cdot11.090355=-2288425.50$$

$$k=12:\ \mathrm{BIC}=-2(1150500.716)+335\cdot11.090355=-2297286.16$$

Stored BIC of this chip for every k of the search (no refitting): k=2: $-2185910.07$, k=3: $-2253097.19$, k=4: $-2269288.98$, k=5: $-2281141.12$, k=6: $-2286469.76$, k=7: $-2288425.50$, k=8: $-2293746.17$, k=9: $-2295223.63$, k=10: $-2296111.69$, k=11: $-2296968.25$, k=12: $-2297286.16$. Its minimum is at the largest k and the curve is still decreasing at the grid edge.

**The actual GMM-LF rule** sums the BIC over the 269 label-free chips and takes the arg-min (first minimum wins). Summed BIC: k=2: $-448244702.93$, k=3: $-465142582.28$, k=4: $-474100162.66$, k=5: $-480445148.15$, k=6: $-484694654.34$, k=7: $-487968910.29$, k=8: $-490533229.82$, k=9: $-492568770.89$, k=10: $-494334044.85$, k=11: $-495823320.69$, k=12: $-497241808.48$. The minimum is at k=12. This is the edge of the grid (edge flag: high; frozen flags: ['edge-limited (k)']), so the choice is edge-limited. Chips whose fit did not converge, per k: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0].

**cross-check:** e: k=2: parameter count 28k-1 == gm._n_parameters(): pipeline value = 55, hand value = 55, exact equality, PASS

**cross-check:** e: k=2: hand BIC == gm.bic(X): pipeline value = $-2.18591\times 10^{6}$, hand value = $-2.18591\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: k=2: hand BIC == stored sweep/LF/GMMLF BIC: pipeline value = $-2.18591\times 10^{6}$, hand value = $-2.18591\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: k=2: gm.bic(X) == skarms.gmm_clusters BIC: pipeline value = $-2.18591\times 10^{6}$, hand value = $-2.18591\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: k=7: parameter count 28k-1 == gm._n_parameters(): pipeline value = 195, hand value = 195, exact equality, PASS

**cross-check:** e: k=7: hand BIC == gm.bic(X): pipeline value = $-2.28843\times 10^{6}$, hand value = $-2.28843\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: k=7: hand BIC == stored sweep/LF/GMMLF BIC: pipeline value = $-2.28843\times 10^{6}$, hand value = $-2.28843\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: k=7: gm.bic(X) == skarms.gmm_clusters BIC: pipeline value = $-2.28843\times 10^{6}$, hand value = $-2.28843\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: k=12: parameter count 28k-1 == gm._n_parameters(): pipeline value = 335, hand value = 335, exact equality, PASS

**cross-check:** e: k=12: hand BIC == gm.bic(X): pipeline value = $-2.29729\times 10^{6}$, hand value = $-2.29729\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: k=12: hand BIC == stored sweep/LF/GMMLF BIC: pipeline value = $-2.29729\times 10^{6}$, hand value = $-2.29729\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: k=12: gm.bic(X) == skarms.gmm_clusters BIC: pipeline value = $-2.29729\times 10^{6}$, hand value = $-2.29729\times 10^{6}$, |diff| = 0.0e+00, PASS

**cross-check:** e: summed BIC over the 269 LF chips == lf_selection.json summed_bic: over 11 values (the first 11 are stored in values.json), max |diff| = 0.0e+00 (max relative-above-1 diff 0.0e+00), PASS

**cross-check:** e: arg-min of the summed BIC is k = 12 and equals the frozen choice: pipeline value = 12, hand value = 12, exact equality, PASS

**identity check:** e: argmin of this chip's stored BIC curve is k = 12 (constant check): left side = 12, right side = 12, exact equality, PASS

## (f) Silhouette (KM-LF, k=2)

Sample: the fixed 5000 pixels of section (a); labels: the k-means cluster map at k=2; Euclidean distance in $f$ space. For a sample point $i$ in cluster $A$:

$$a(i)=\frac{1}{|A|-1}\sum_{j\in A,\,j\ne i}\lVert x_i-x_j\rVert,\quad b(i)=\min_{B\ne A}\frac{1}{|B|}\sum_{j\in B}\lVert x_i-x_j\rVert,\quad s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}$$

Pixel 59471 (sample position 0) is in cluster 2, which holds 994 of the 5000 sample points; the sum of its distances to them is 100.66331.

$$a=100.66331/(994-1)=0.10137292$$

$$\text{cluster 1}: |B|=4006,\ \textstyle\sum\lVert x_i-x_j\rVert=869.88385,\ \text{mean}=0.21714524$$

$$b=0.21714524,\qquad s=\frac{0.21714524-0.10137292}{\max(0.10137292,0.21714524)}=0.533156$$

The chip score is the mean of $s(i)$ over the 5000 samples: $\bar s=0.599283$.

**The actual KM-LF rule.** This chip's stored mean silhouette for each k: k=2: $0.599283$, k=3: $0.475647$, k=4: $0.405683$, k=5: $0.422501$, k=6: $0.354652$, k=7: $0.333895$, k=8: $0.343657$, k=9: $0.330558$, k=10: $0.295952$, k=11: $0.299327$, k=12: $0.289552$. Averaged over the 269 label-free chips (chips with a NaN at any k dropped: 0): k=2: $0.509753$, k=3: $0.449582$, k=4: $0.40782$, k=5: $0.376756$, k=6: $0.356663$, k=7: $0.337199$, k=8: $0.323453$, k=9: $0.310285$, k=10: $0.297524$, k=11: $0.289899$, k=12: $0.282423$. The arg-max (first maximum wins) is k=2, the lowest k of the grid (edge: low; frozen flags: ['edge-limited (k)']), so this choice is edge-limited.

**cross-check:** f: s(P1) == sklearn.metrics.silhouette_samples: pipeline value = $0.533156$, hand value = $0.533156$, |diff| = 5.6e-16, PASS

**cross-check:** f: chip mean silhouette (hand, all 5000 samples) == skarms.silhouette_fixed: pipeline value = $0.599283$, hand value = $0.599283$, |diff| = 3.3e-16, PASS

**cross-check:** f: chip mean silhouette == stored sweep/LF/KMLF sil[0]: pipeline value = $0.599283$, hand value = $0.599283$, |diff| = 3.3e-16, PASS

**cross-check:** f: mean silhouette over the LF chips == lf_selection.json mean_silhouette: over 11 values (the first 11 are stored in values.json), max |diff| = 0.0e+00 (max relative-above-1 diff 0.0e+00), PASS

**cross-check:** f: arg-max (first max wins) is k = 2 and equals the frozen choice: pipeline value = 2, hand value = 2, exact equality, PASS

## (f2) Espindola criterion (A6-LF)

The label-free choice of $(N,m_0,\tau)$ for A6-LF minimises under-segmentation and over-segmentation together. For a labelling with segments $s$ (sizes $n_s$, total $n$), per-dimension segment means $\mu_{s,d}$ and variances:

$$V=\frac{1}{D}\sum_{d=1}^{D}\frac{\sum_s n_s\,\mathrm{var}_{s,d}}{n},\qquad I_d=\frac{n_{seg}}{2|E|}\cdot\frac{2\sum_{(a,b)\in E}z_{a,d}z_{b,d}}{\sum_s z_{s,d}^2},\ z_{s,d}=\mu_{s,d}-\overline{\mu_{\cdot,d}},\quad I=\frac1D\sum_d I_d$$

$E$ is the set of unique 4-neighbour segment pairs; $n_{seg}$ is the segment count. Grid index 166 of 333 is $(N,m_0,\tau)=(3000,0.16,1)$. With the A6-LF labelling of section (d): $n=65536$, $n_{seg}=81$.

Per-dimension within-segment sum $\sum_s n_s\mathrm{var}_{s,d}$ ($d=1..6$): $\left(52.5961,\ 50.1047,\ 36.1344,\ 39.3751,\ 46.2136,\ 44.8436\right)$.

The largest segments contribute, e.g. segment 43 with $n_s=8212$ pixels: $n_s\mathrm{var}_{s,d}=\left(4.96142,\ 4.69412,\ 3.03956,\ 2.50771,\ 2.9546,\ 2.71819\right)$.

The largest segments contribute, e.g. segment 67 with $n_s=5947$ pixels: $n_s\mathrm{var}_{s,d}=\left(2.09502,\ 1.89021,\ 1.81708,\ 1.43665,\ 1.6967,\ 1.56583\right)$.

$$V=\frac{1}{6}\sum_d\frac{\sum_s n_s \mathrm{var}_{s,d}}{65536}=0.000684783$$

$|E|=171$. Numerators $2\sum_E z_az_b$: $\left(0.0650347,\ 0.0733158,\ 0.118268,\ 0.0758963,\ 0.0771741,\ 0.092802\right)$; denominators $\sum_s z^2$: $\left(0.240554,\ 0.229916,\ 0.211962,\ 0.298075,\ 0.341655,\ 0.344339\right)$.

$$I_d=\frac{81}{2\cdot171}\cdot\frac{\text{num}_d}{\text{den}_d}=\left(0.0640312,\ 0.0755246,\ 0.13215,\ 0.0603051,\ 0.0534986,\ 0.0638308\right),\qquad I=0.0748901$$

**Per-chip score.** Over the grid cells with $n_{seg}\ge2$ of this chip (a cell with $n_{seg}<2$ is degenerate: it scores $F=0$ and is left out of the min and max, so the mean $\bar F$ below includes those zeros):

$$F_c(g)=\frac{V_{\max}-V_g}{V_{\max}-V_{\min}}+\frac{I_{\max}-I_g}{I_{\max}-I_{\min}}=\frac{0.00197237-0.000684783}{0.00197237-0.000230236}+\frac{0.798053-0.0748901}{0.798053-(-1)}=0.739086+0.402192=1.14128$$

**The actual A6-LF rule** averages $F_c(g)$ over the 269 label-free chips and takes the arg-max, with ties (scores equal to 4 decimals) broken by the smaller median segment count and then the arm's tie keys. At grid index 166: $\bar F=1.20336$, median segment count 130; the tie set has 1 member(s); the arg-max with tie-break is index 166. The frozen $\tau=1$ is index 18 of 37 on the $\tau$ axis, an interior point, so the edge fallback is not applied.

**identity check:** f2: len(enum) == 333 (constant check): left side = 333, right side = 333, exact equality, PASS

**identity check:** f2: enum[166] == (3000, 0.16, 1.0) (constant check): exact equality of all [3] entries (sha256 050a15f39135), PASS

**identity check:** f2: frozen grid index == 166 (constant check): left side = 166, right side = 166, exact equality, PASS

**cross-check:** f2: V hand == select.espindola_terms: pipeline value = $0.000684783$, hand value = $0.000684783$, |diff| = 4.3e-19, PASS

**cross-check:** f2: I hand == select.espindola_terms: pipeline value = $0.0748901$, hand value = $0.0748901$, |diff| = 5.6e-16, PASS

**cross-check:** f2: n_seg hand == select.espindola_terms: pipeline value = 81, hand value = 81, exact equality, PASS

**cross-check:** f2: V hand == stored A6LF V[166]: pipeline value = $0.000684783$, hand value = $0.000684783$, |diff| = 4.3e-19, PASS

**cross-check:** f2: I hand == stored A6LF I[166]: pipeline value = $0.0748901$, hand value = $0.0748901$, |diff| = 5.6e-16, PASS

**cross-check:** f2: n_seg hand == stored A6LF nseg[166]: pipeline value = 81, hand value = 81, exact equality, PASS

**cross-check:** f2: F_c(166) hand == select.espindola_select(V[None], I[None], nseg[None])[166]: pipeline value = $1.14128$, hand value = $1.14128$, |diff| = 0.0e+00, PASS

**cross-check:** f2: mean F over the 269 LF chips == lf_selection.json mean_F: over 333 values (the first 8 are stored in values.json), max |diff| = 0.0e+00 (max relative-above-1 diff 0.0e+00), PASS

**cross-check:** f2: argmax_with_ties (select_lf.espindola_row replay) == 166: pipeline value = 166, hand value = 166, exact equality, PASS

**cross-check:** f2: tau = 1.0 is index 18 of 37 (interior: True); edge fallback predicted == lf_selection.json edge_fallback_applied: pipeline value = False, hand value = False, exact equality, PASS

## (g) Object IoU and how it enters F1 (optional)

not computed: needs label-touch row and Fatimah's go.

The section opens one validation mask, which the project rules allow only after a pre-existing row in `configs/label_touch.json` and an explicit go. The match rule, for reference, is IoU $>\frac12$, which is the same as $3|r\cap p|>|r|+|p|$ (since $2i>r+p-i\iff 3i>r+p$); F1 $=2TP/(2TP+FP+FN)$.

## All cross-checks

| # | section | check | role | kind | max abs diff | result |
|---|---|---|---|---|---|---|
| 1 | a | feature vector of pixel 59471 (row 232, col 79) vs features.feature | pipeline anchor | float | 0.0e+00 | PASS |
| 2 | a | feature vector of pixel 19656 (row 76, col 200) vs features.feature | pipeline anchor | float | 0.0e+00 | PASS |
| 3 | a | feature vector of pixel 48019 (row 187, col 147) vs features.feature | pipeline anchor | float | 0.0e+00 | PASS |
| 4 | a | \|\|x(P1)-x(P2)\|\|^2 == (1/6) sum dNDVI^2 (identity: both sides from the hand vectors) | identity | float | 6.9e-18 | PASS |
| 5 | a | r == np.ptp(f) (identity: the same quantity computed twice) | identity | float | 0.0e+00 | PASS |
| 6 | b | step S for N=3000 | pipeline anchor | float | 0.0e+00 | PASS |
| 7 | b | seed count for N=3000 | pipeline anchor | float | 0.0e+00 | PASS |
| 8 | b | first seed offset for N=3000 | pipeline anchor | float | 0.0e+00 | PASS |
| 9 | b | step S for N=12000 | pipeline anchor | float | 0.0e+00 | PASS |
| 10 | b | seed count for N=12000 | pipeline anchor | float | 0.0e+00 | PASS |
| 11 | b | first seed offset for N=12000 | pipeline anchor | float | 0.0e+00 | PASS |
| 12 | b | reimplementation L(10) == skimage slic(max_num_iter=10, no connectivity), all 65536 pixels | pipeline anchor | exact | 0.0e+00 | PASS |
| 13 | b | reimplementation L(9) == skimage slic(max_num_iter=9, no connectivity) | pipeline anchor | exact | 0.0e+00 | PASS |
| 14 | b | reimplementation equals skimage after each of iterations 1..10 (count of equal iterations) | pipeline anchor | exact | 0.0e+00 | PASS |
| 15 | b | connectivity pass on L(10) == track_a.superpixels(f, 3000, 0.16) | pipeline anchor | exact | 0.0e+00 | PASS |
| 16 | b | hand internal image I = (f - fmin)/m0 == slic_ref.internal_image (reimplementation check) | reimplementation | float | 4.4e-16 | PASS |
| 17 | b | arg-min of D over the candidate centres == L(10) of the reimplementation at the pixel (reimplementation check) | reimplementation | exact | 0.0e+00 | PASS |
| 18 | b | D of the winner == the reimplementation's stored minimum distance at the pixel (reimplementation check) | reimplementation | float | 2.8e-17 | PASS |
| 19 | b | D of centre 2362 == direct evaluation of the reimplementation (reimplementation check) | reimplementation | float | 2.8e-17 | PASS |
| 20 | b | colour term of centre 2362: \|\|I - c\|\|^2 == \|\|f - mu\|\|^2 / m0^2 (identity check) | identity | float | 2.1e-17 | PASS |
| 21 | b | D of centre 2363 == direct evaluation of the reimplementation (reimplementation check) | reimplementation | float | 0.0e+00 | PASS |
| 22 | b | colour term of centre 2363: \|\|I - c\|\|^2 == \|\|f - mu\|\|^2 / m0^2 (identity check) | identity | float | 0.0e+00 | PASS |
| 23 | b | D of centre 2413 == direct evaluation of the reimplementation (reimplementation check) | reimplementation | float | 0.0e+00 | PASS |
| 24 | b | colour term of centre 2413: \|\|I - c\|\|^2 == \|\|f - mu\|\|^2 / m0^2 (identity check) | identity | float | 2.8e-16 | PASS |
| 25 | b | final superpixel id of the raw segment == id read back from track_a.superpixels (identity check) | identity | exact | 0.0e+00 | PASS |
| 26 | b2 | hand centre (y, x) == reimplementation C(9) (reimplementation check) | reimplementation | float | 0.0e+00 | PASS |
| 27 | b2 | hand centre colour == reimplementation C(9) (reimplementation check) | reimplementation | float | 4.4e-16 | PASS |
| 28 | b2 | hand centre == the centre used in the distance of (b) (identity check) | identity | float | 4.4e-16 | PASS |
| 29 | c | refit labels_ == select.km_map(ChipData, k) | pipeline anchor | exact | 0.0e+00 | PASS |
| 30 | c | arg-min of \|\|x - c_j\|\|^2 over cluster_centers_ reproduces labels_ on all 65536 pixels | pipeline anchor | exact | 0.0e+00 | PASS |
| 31 | c | member means mu_j == one Lloyd step of KMeans from cluster_centers_ (library anchor) | pipeline anchor | float | 4.7e-15 | PASS |
| 32 | c | inertia = sum_i min_j \|\|x_i - c_j\|\|^2 == km.inertia_ | pipeline anchor | float | 6.1e-12 | PASS |
| 33 | c | skarms.mmu_merge(cluster_components(C), 1) == predictions/KMLF | pipeline anchor | exact | 0.0e+00 | PASS |
| 34 | d | track_a.superpixels(f, N, m0) used for the log == the connectivity output of (b) | pipeline anchor | exact | 0.0e+00 | PASS |
| 35 | d | Ward increment recomputed from (n, s) state for every one of the 2583 log entries == log.weight | pipeline anchor | float | 0.0e+00 | PASS |
| 36 | d | union-find roots of the replay equal the logged (src, dst) nodes | pipeline anchor | exact | 0.0e+00 | PASS |
| 37 | d | track_a.replay(log, [tau]) == predictions/A6LF | pipeline anchor | exact | 0.0e+00 | PASS |
| 38 | d | segment count of the replay == n_sp - k(tau) | pipeline anchor | exact | 0.0e+00 | PASS |
| 39 | d | n_a of merge 2502 == pixel count of the region (identity check: both from the hand replay) | identity | float | 0.0e+00 | PASS |
| 40 | d | n_b of merge 2502 == pixel count of the region (identity check: both from the hand replay) | identity | float | 0.0e+00 | PASS |
| 41 | d | Delta of merge 2502 == log.weight[2502] | pipeline anchor | float | 0.0e+00 | PASS |
| 42 | d | Delta of merge 2502 == WCSS(a u b) - WCSS(a) - WCSS(b), from pixel values (identity check) | identity | float | 3.3e-16 | PASS |
| 43 | d | n_a of merge 2503 == pixel count of the region (identity check: both from the hand replay) | identity | float | 0.0e+00 | PASS |
| 44 | d | n_b of merge 2503 == pixel count of the region (identity check: both from the hand replay) | identity | float | 0.0e+00 | PASS |
| 45 | d | Delta of merge 2503 == log.weight[2503] | pipeline anchor | float | 0.0e+00 | PASS |
| 46 | d | Delta of merge 2503 == WCSS(a u b) - WCSS(a) - WCSS(b), from pixel values (identity check) | identity | float | 2.2e-16 | PASS |
| 47 | d | track_a.segment_track_a(f, 12000, 0.16, tau_A6) == predictions/A6 | pipeline anchor | exact | 0.0e+00 | PASS |
| 48 | d | replay at tau_A6 == predictions/A6 | pipeline anchor | exact | 0.0e+00 | PASS |
| 49 | d | segments == n_sp - k(tau) | pipeline anchor | exact | 0.0e+00 | PASS |
| 50 | e_resp | k=2: refit KMeans labels == select.km_map | pipeline anchor | exact | 0.0e+00 | PASS |
| 51 | e_resp | k=2: gm.predict(X) == skarms.gmm_clusters labels | pipeline anchor | exact | 0.0e+00 | PASS |
| 52 | e_resp | k=2: converged_ == skarms.gmm_clusters converged flag | pipeline anchor | exact | 0.0e+00 | PASS |
| 53 | e_resp | k=7: refit KMeans labels == select.km_map | pipeline anchor | exact | 0.0e+00 | PASS |
| 54 | e_resp | k=7: gm.predict(X) == skarms.gmm_clusters labels | pipeline anchor | exact | 0.0e+00 | PASS |
| 55 | e_resp | k=7: converged_ == skarms.gmm_clusters converged flag | pipeline anchor | exact | 0.0e+00 | PASS |
| 56 | e_resp | k=12: refit KMeans labels == select.km_map | pipeline anchor | exact | 0.0e+00 | PASS |
| 57 | e_resp | k=12: gm.predict(X) == skarms.gmm_clusters labels | pipeline anchor | exact | 0.0e+00 | PASS |
| 58 | e_resp | k=12: converged_ == skarms.gmm_clusters converged flag | pipeline anchor | exact | 0.0e+00 | PASS |
| 59 | e_resp | sum_j gamma_j == 1 (identity check: true by construction) | identity | float | 4.4e-16 | PASS |
| 60 | e_resp | gamma == gm.predict_proba(x) | pipeline anchor | float | 1.8e-15 | PASS |
| 61 | e_resp | ln p(x) == gm.score_samples(x) | pipeline anchor | float | 0.0e+00 | PASS |
| 62 | e_resp | arg-max gamma == gm.predict(x) (0-based component index) | pipeline anchor | exact | 0.0e+00 | PASS |
| 63 | e_resp | -1/2 ln\|Sigma_j\| from slogdet == sum ln diag(L_j) (identity check) | identity | float | 7.1e-15 | PASS |
| 64 | e_resp | Sigma_j^-1 == L_j L_j^T for every component (identity check) | identity | float | 5.4e-10 | PASS |
| 65 | e_resp | Mahalanobis^2 via \|\|(x-mu)^T L\|\|^2 == (x-mu)^T Sigma^-1 (x-mu) (identity check) | identity | float | 4.0e-13 | PASS |
| 66 | e_bic | k=2: parameter count 28k-1 == gm._n_parameters() | pipeline anchor | exact | 0.0e+00 | PASS |
| 67 | e_bic | k=2: hand BIC == gm.bic(X) | pipeline anchor | float | 0.0e+00 | PASS |
| 68 | e_bic | k=2: hand BIC == stored sweep/LF/GMMLF BIC | pipeline anchor | float | 0.0e+00 | PASS |
| 69 | e_bic | k=2: gm.bic(X) == skarms.gmm_clusters BIC | pipeline anchor | float | 0.0e+00 | PASS |
| 70 | e_bic | k=7: parameter count 28k-1 == gm._n_parameters() | pipeline anchor | exact | 0.0e+00 | PASS |
| 71 | e_bic | k=7: hand BIC == gm.bic(X) | pipeline anchor | float | 0.0e+00 | PASS |
| 72 | e_bic | k=7: hand BIC == stored sweep/LF/GMMLF BIC | pipeline anchor | float | 0.0e+00 | PASS |
| 73 | e_bic | k=7: gm.bic(X) == skarms.gmm_clusters BIC | pipeline anchor | float | 0.0e+00 | PASS |
| 74 | e_bic | k=12: parameter count 28k-1 == gm._n_parameters() | pipeline anchor | exact | 0.0e+00 | PASS |
| 75 | e_bic | k=12: hand BIC == gm.bic(X) | pipeline anchor | float | 0.0e+00 | PASS |
| 76 | e_bic | k=12: hand BIC == stored sweep/LF/GMMLF BIC | pipeline anchor | float | 0.0e+00 | PASS |
| 77 | e_bic | k=12: gm.bic(X) == skarms.gmm_clusters BIC | pipeline anchor | float | 0.0e+00 | PASS |
| 78 | e_bic | summed BIC over the 269 LF chips == lf_selection.json summed_bic | pipeline anchor | float | 0.0e+00 | PASS |
| 79 | e_bic | arg-min of the summed BIC is k = 12 and equals the frozen choice | pipeline anchor | exact | 0.0e+00 | PASS |
| 80 | e_bic | argmin of this chip's stored BIC curve is k = 12 (constant check) | identity | exact | 0.0e+00 | PASS |
| 81 | f | s(P1) == sklearn.metrics.silhouette_samples | pipeline anchor | float | 5.6e-16 | PASS |
| 82 | f | chip mean silhouette (hand, all 5000 samples) == skarms.silhouette_fixed | pipeline anchor | float | 3.3e-16 | PASS |
| 83 | f | chip mean silhouette == stored sweep/LF/KMLF sil[0] | pipeline anchor | float | 3.3e-16 | PASS |
| 84 | f | mean silhouette over the LF chips == lf_selection.json mean_silhouette | pipeline anchor | float | 0.0e+00 | PASS |
| 85 | f | arg-max (first max wins) is k = 2 and equals the frozen choice | pipeline anchor | exact | 0.0e+00 | PASS |
| 86 | f2 | len(enum) == 333 (constant check) | identity | exact | 0.0e+00 | PASS |
| 87 | f2 | enum[166] == (3000, 0.16, 1.0) (constant check) | identity | exact | 0.0e+00 | PASS |
| 88 | f2 | frozen grid index == 166 (constant check) | identity | exact | 0.0e+00 | PASS |
| 89 | f2 | V hand == select.espindola_terms | pipeline anchor | float | 4.3e-19 | PASS |
| 90 | f2 | I hand == select.espindola_terms | pipeline anchor | float | 5.6e-16 | PASS |
| 91 | f2 | n_seg hand == select.espindola_terms | pipeline anchor | exact | 0.0e+00 | PASS |
| 92 | f2 | V hand == stored A6LF V[166] | pipeline anchor | float | 4.3e-19 | PASS |
| 93 | f2 | I hand == stored A6LF I[166] | pipeline anchor | float | 5.6e-16 | PASS |
| 94 | f2 | n_seg hand == stored A6LF nseg[166] | pipeline anchor | exact | 0.0e+00 | PASS |
| 95 | f2 | F_c(166) hand == select.espindola_select(V[None], I[None], nseg[None])[166] | pipeline anchor | float | 0.0e+00 | PASS |
| 96 | f2 | mean F over the 269 LF chips == lf_selection.json mean_F | pipeline anchor | float | 0.0e+00 | PASS |
| 97 | f2 | argmax_with_ties (select_lf.espindola_row replay) == 166 | pipeline anchor | exact | 0.0e+00 | PASS |
| 98 | f2 | tau = 1.0 is index 18 of 37 (interior: True); edge fallback predicted == lf_selection.json edge_fallback_applied | pipeline anchor | exact | 0.0e+00 | PASS |

98 checks, all pass: True. Of these, 69 compare the hand value with real pipeline, library or stored-data output (pipeline anchors), 8 compare it with the numpy reimplementation of skimage's SLIC (`slic_ref.py`, itself anchored to skimage by the exact label checks in section b), and 21 are identity or constant checks (algebraic identities, one quantity computed twice, or a fixed constant) that carry no pipeline evidence.
