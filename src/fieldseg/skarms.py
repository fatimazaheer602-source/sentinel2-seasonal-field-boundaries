"""scikit-learn arms (build-spec-full Sections 6.8, 6.9, 7): KM, GMM, their label-free criteria, SKW, PCA.

No scaler anywhere (Section 7.6): NDVI has one unit on all six dates. Every fit runs under
``threadpool_limits(1)``, because KMeans and GaussianMixture are deterministic only at a fixed thread
count. Cluster maps hold ids 0..k-1; component and label rasters hold int32 labels 1..n.
"""

from __future__ import annotations

import heapq
import warnings
from functools import lru_cache
from typing import Sequence

import numpy as np
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import silhouette_score
from sklearn.mixture import GaussianMixture
from skimage.measure import label as _cc_label
from skimage.segmentation import relabel_sequential
from threadpoolctl import threadpool_limits

from .track_a import superpixel_adjacency

SEED = 20261201
KM_KW: dict = dict(init="k-means++", n_init=10, max_iter=300, tol=1e-4, algorithm="lloyd", random_state=SEED)
GMM_KW: dict = dict(covariance_type="full", tol=1e-3, reg_covar=1e-6, max_iter=100, n_init=1,
                    init_params="random_from_data", random_state=SEED)  # + n_components and the three *_init
AGG_KW: dict = dict(metric="euclidean", linkage="ward", compute_full_tree="auto")  # + n_clusters, connectivity
PCA_KW: dict = dict(n_components=6, svd_solver="full", whiten=False)
SIL_N = 5000
SIL_SEED = SEED
PCA_PER_CHIP = 750
PCA_SEED = SEED
MMU_BASE = (1, 4, 9, 16, 25, 49)
_GMM_COV_JITTER = 1e-6


def _seq(L: np.ndarray) -> np.ndarray:
    out = relabel_sequential(np.asarray(L), offset=1)[0].astype(np.int32)
    assert out.min() >= 1
    return out


def pixels(f: np.ndarray) -> np.ndarray:
    """(H*W, D) float64, C order: one row per pixel, the six-date trajectory (no scaling)."""
    f = np.asarray(f, dtype=np.float64)
    return np.ascontiguousarray(f.reshape(-1, f.shape[-1]))


# ------------------------------------------------------------------------------------------ KM, GMM
def kmeans_clusters(f: np.ndarray, k: int) -> np.ndarray:
    """KMeans cluster map, int (H, W) with ids 0..k-1."""
    f = np.asarray(f, dtype=np.float64)
    X = pixels(f)
    with threadpool_limits(limits=1):
        km = KMeans(n_clusters=int(k), **KM_KW).fit(X)
    return km.labels_.reshape(f.shape[:2])


def gmm_init(X: np.ndarray, km_labels: np.ndarray, k: int) -> dict:
    """weights_init, means_init, precisions_init from KM's hard assignment (Section 6.8)."""
    X = np.asarray(X, dtype=np.float64)
    lab = np.asarray(km_labels).ravel()
    k = int(k)
    n_j = np.bincount(lab, minlength=k)
    assert n_j.shape[0] == k and (n_j > 0).all(), f"empty KM cluster at k={k}: {n_j.tolist()}"
    d = X.shape[1]
    means = np.empty((k, d))
    prec = np.empty((k, d, d))
    for j in range(k):
        Xj = X[lab == j]
        means[j] = Xj.mean(axis=0)
        c = Xj - means[j]
        cov = c.T @ c / n_j[j] + _GMM_COV_JITTER * np.eye(d)
        prec[j] = np.linalg.inv(cov)
    return {"weights_init": n_j / X.shape[0], "means_init": means, "precisions_init": prec}


def gmm_clusters(f: np.ndarray, k: int, km_labels: np.ndarray) -> tuple[np.ndarray, float, bool]:
    """(cluster ids (H, W), bic over all pixels, converged_). Initialised from KM's labels at the same k."""
    f = np.asarray(f, dtype=np.float64)
    X = pixels(f)
    init = gmm_init(X, km_labels, k)
    with threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)  # converged_ is recorded and reported
        gm = GaussianMixture(n_components=int(k), **GMM_KW, **init).fit(X)
        ids = gm.predict(X).reshape(f.shape[:2])
        bic = float(gm.bic(X))
    return ids, bic, bool(gm.converged_)


def cluster_components(C: np.ndarray) -> np.ndarray:
    """4-connected components of a cluster map (no background), int32 labels 1..n, sequential."""
    C = np.asarray(C)
    return _seq(_cc_label(C.astype(np.int64) + 1, connectivity=1, background=0))


# ------------------------------------------------------------------------------ minimum mapping unit
class _Mmu:
    """Smallest-first merge of components into their most-shared neighbour; one pass serves every a."""

    def __init__(self, L0: np.ndarray):
        self.L0 = _seq(L0)
        L0 = self.L0
        n = int(L0.max())
        self.n = n
        self.area = np.bincount(L0.ravel(), minlength=n + 1).astype(np.int64)
        a = np.concatenate([L0[:, :-1].ravel(), L0[:-1, :].ravel()]).astype(np.int64)
        b = np.concatenate([L0[:, 1:].ravel(), L0[1:, :].ravel()]).astype(np.int64)
        d = a != b
        lo, hi = np.minimum(a[d], b[d]), np.maximum(a[d], b[d])
        keys, cnt = np.unique(lo * (n + 1) + hi, return_counts=True)
        self.nbr: list[dict[int, int]] = [dict() for _ in range(n + 1)]
        for key, c in zip(keys.tolist(), cnt.tolist()):
            u, v = divmod(key, n + 1)
            self.nbr[u][v] = c
            self.nbr[v][u] = c
        self.alive = np.ones(n + 1, dtype=bool)
        self.alive[0] = False
        self.n_live = n
        self.parent = np.arange(n + 1, dtype=np.int64)
        self.heap = [(int(self.area[l]), l) for l in range(1, n + 1)]
        heapq.heapify(self.heap)

    def run_to(self, a: int) -> None:
        heap, area, nbr, alive = self.heap, self.area, self.nbr, self.alive
        while heap and self.n_live > 1:
            ar, l = heap[0]
            if not alive[l] or area[l] != ar:
                heapq.heappop(heap)  # stale
                continue
            if ar >= a:
                return
            heapq.heappop(heap)
            nl = nbr[l]
            if not nl:
                return
            m = min(nl, key=lambda q: (-nl[q], q))  # most shared pairs; ties to the lowest label
            for nb, c in nl.items():
                if nb == m:
                    continue
                nbr[m][nb] = nbr[m].get(nb, 0) + c
                nbr[nb][m] = nbr[nb].get(m, 0) + c
                del nbr[nb][l]
            del nbr[m][l]
            nbr[l] = {}
            area[m] += area[l]
            alive[l] = False
            self.n_live -= 1
            self.parent[l] = m
            heapq.heappush(heap, (int(area[m]), m))

    def snapshot(self) -> np.ndarray:
        roots = self.parent.copy()
        while True:
            nxt = roots[roots]
            if np.array_equal(nxt, roots):
                break
            roots = nxt
        return _seq(roots[self.L0])


def mmu_merge(L0: np.ndarray, a: int) -> np.ndarray:
    """Minimum mapping unit ``a`` (pixels): smallest-first merge until every segment has area >= a."""
    st = _Mmu(L0)
    st.run_to(int(a))
    return st.snapshot()


def mmu_series(L0: np.ndarray, a_values: Sequence[int]) -> list[np.ndarray]:
    """One nested pass; equals ``[mmu_merge(L0, a) for a in sorted(a_values)]`` (ascending a)."""
    st = _Mmu(L0)
    out = []
    for a in sorted(int(v) for v in a_values):
        st.run_to(a)
        out.append(st.snapshot())
    return out


# --------------------------------------------------------------------------------- label-free criteria
@lru_cache(maxsize=8)
def _sil_idx(n_pixels: int) -> np.ndarray:
    idx = np.random.default_rng(SIL_SEED).choice(int(n_pixels), min(SIL_N, int(n_pixels)), replace=False)
    idx.setflags(write=False)
    return idx


def silhouette_indices(n_pixels: int = 65536) -> np.ndarray:
    """The fixed silhouette sample: ``default_rng(20261201).choice(65536, 5000, replace=False)``.

    For a smaller image (tests) the sample is ``min(5000, n_pixels)`` indices from the same generator.
    """
    return _sil_idx(int(n_pixels))


def silhouette_fixed(f: np.ndarray, C: np.ndarray) -> float:
    """Mean silhouette of the cluster assignment C in feature space on the fixed sample; NaN if < 2 clusters."""
    X = pixels(f)
    idx = silhouette_indices(X.shape[0])
    lab = np.asarray(C).ravel()[idx]
    n_lab = np.unique(lab).size
    if n_lab < 2 or n_lab > len(idx) - 1:
        return float("nan")
    with threadpool_limits(limits=1):
        return float(silhouette_score(X[idx], lab, metric="euclidean"))


# ----------------------------------------------------------------------------------------------- SKW
def skw_labels(f: np.ndarray, S: np.ndarray, n_clusters: int) -> np.ndarray:
    """scikit-learn connectivity-constrained Ward on superpixel means, ``n_clusters`` segments (Section 6.9)."""
    f = np.asarray(f, dtype=np.float64)
    S = _seq(S)
    n_sp = int(S.max())
    n_clusters = int(n_clusters)
    if n_clusters >= n_sp:
        return S
    if n_clusters <= 1:
        return np.ones(S.shape, dtype=np.int32)
    flat = S.ravel()
    cnt = np.bincount(flat, minlength=n_sp + 1)[1:].astype(np.float64)
    Xsp = np.stack([np.bincount(flat, weights=f[..., d].ravel(), minlength=n_sp + 1)[1:] / cnt
                    for d in range(f.shape[-1])], axis=1)
    A = superpixel_adjacency(S)
    with threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("ignore")  # only a disconnected graph warns; the RAG is connected
        lab = AgglomerativeClustering(n_clusters=n_clusters, connectivity=A, **AGG_KW).fit(Xsp).labels_
    return _seq(lab[S - 1] + 1)


# ----------------------------------------------------------------------------------------------- PCA
@lru_cache(maxsize=2)
def _pca_idx(n_pixels: int) -> np.ndarray:
    idx = np.random.default_rng(PCA_SEED).choice(int(n_pixels), PCA_PER_CHIP, replace=False)
    idx.setflags(write=False)
    return idx


def pca_sample_indices() -> np.ndarray:
    """The fixed 750 pixel indices per chip: ``default_rng(20261201).choice(65536, 750, replace=False)``."""
    return _pca_idx(65536)


def pca_ndvi(X: np.ndarray) -> dict:
    """PCA of raw six-date NDVI rows. Components are sign-fixed: the largest-|loading| entry is positive."""
    X = np.asarray(X, dtype=np.float64)
    with threadpool_limits(limits=1):
        p = PCA(**PCA_KW).fit(X)
    comp = p.components_.copy()
    for i in range(comp.shape[0]):
        if comp[i, int(np.argmax(np.abs(comp[i])))] < 0:
            comp[i] = -comp[i]
    return {"explained_variance_ratio": p.explained_variance_ratio_.copy(), "components": comp,
            "mean": p.mean_.copy()}
