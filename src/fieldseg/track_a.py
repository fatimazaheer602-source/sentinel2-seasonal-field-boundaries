"""Track A: SLIC superpixels, Ward-merged region adjacency graph, merge-log replay (spec Section 4.1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np
import scipy.sparse as sp
from skimage.graph import RAG, merge_hierarchical
from skimage.segmentation import relabel_sequential, slic


@dataclass(frozen=True)
class MergeLog:
    S: np.ndarray  # int32 (H, W), superpixel labels >= 1
    src: np.ndarray  # int32 (K,)
    dst: np.ndarray  # int32 (K,)
    weight: np.ndarray  # float64 (K,), Ward increment at the time of each merge (not monotone)


def _seq(L: np.ndarray) -> np.ndarray:
    out = relabel_sequential(L, offset=1)[0].astype(np.int32)
    assert out.min() >= 1
    return out


def superpixels(f: np.ndarray, n_segments: int, m0: float) -> np.ndarray:
    """SLIC on f (H, W, D) with compactness m0 / r, r = ptp(f). int32, labels >= 1."""
    f = np.asarray(f, dtype=np.float64)
    r = float(f.max() - f.min())
    if r == 0.0:
        return np.ones(f.shape[:2], dtype=np.int32)
    S = slic(f, n_segments=int(n_segments), compactness=m0 / r, sigma=0, max_num_iter=10,
             convert2lab=False, enforce_connectivity=True, min_size_factor=0.5, max_size_factor=3,
             start_label=1, channel_axis=-1)
    return S.astype(np.int32)


def _ward(g, a, b) -> float:
    na, nb = g.nodes[a]["n"], g.nodes[b]["n"]
    diff = g.nodes[a]["s"] / na - g.nodes[b]["s"] / nb
    return float(na * nb / (na + nb) * np.dot(diff, diff))


def merge_log(f: np.ndarray, S: np.ndarray) -> MergeLog:
    """Full Ward merge of the superpixel RAG down to one region, recording every merge."""
    f = np.asarray(f, dtype=np.float64)
    S = np.asarray(S)
    d = f.shape[-1]
    size = int(S.max()) + 1
    flat = S.ravel()
    n = np.bincount(flat, minlength=size).astype(np.float64)
    sums = np.stack([np.bincount(flat, weights=f[..., k].ravel(), minlength=size) for k in range(d)], axis=1)

    G = RAG(S, connectivity=1)
    for u in G.nodes:
        G.nodes[u]["n"] = float(n[u])
        G.nodes[u]["s"] = sums[u].astype(np.float64).copy()
        G.nodes[u]["labels"] = [u]
    for a, b in G.edges:
        G[a][b]["weight"] = _ward(G, a, b)

    n_nodes = G.number_of_nodes()
    src, dst, wt = [], [], []

    def merge_func(g, s, t):
        src.append(s)
        dst.append(t)
        wt.append(float(g[s][t]["weight"]))
        g.nodes[t]["n"] += g.nodes[s]["n"]
        g.nodes[t]["s"] = g.nodes[t]["s"] + g.nodes[s]["s"]

    def weight_func(g, s, t, nbr):
        return {"weight": _ward(g, t, nbr)}

    if n_nodes > 1:
        merge_hierarchical(S, G, thresh=np.inf, rag_copy=False, in_place_merge=True,
                           merge_func=merge_func, weight_func=weight_func)
    assert len(src) == n_nodes - 1, (len(src), n_nodes)
    return MergeLog(S=S.astype(np.int32), src=np.asarray(src, dtype=np.int32),
                    dst=np.asarray(dst, dtype=np.int32), weight=np.asarray(wt, dtype=np.float64))


def replay(log: MergeLog, taus: Sequence[float]) -> list[np.ndarray]:
    """Label rasters for each tau: union-find of the first k(tau) log entries, k = first weight >= tau."""
    taus = [float(t) for t in taus]
    if any(np.isnan(t) for t in taus):
        raise ValueError("tau must not be NaN")
    K = len(log.weight)
    S = log.S
    parent = np.arange(int(S.max()) + 1, dtype=np.int64)

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    # k(tau): index of the first entry with weight >= tau, else K. Never filter by weight < tau.
    ks = []
    for t in taus:
        ge = log.weight >= t
        ks.append(int(np.argmax(ge)) if ge.any() else K)
    out: list[np.ndarray | None] = [None] * len(taus)
    done = 0
    for i in sorted(range(len(taus)), key=lambda j: ks[j]):
        while done < ks[i]:
            rs, rd = find(int(log.src[done])), find(int(log.dst[done]))
            if rs != rd:
                parent[rs] = rd
            done += 1
        roots = parent.copy()
        while True:  # full path compression
            nxt = roots[roots]
            if np.array_equal(nxt, roots):
                break
            roots = nxt
        out[i] = _seq(roots[S])
    return out  # type: ignore[return-value]


def segment_track_a(f: np.ndarray, n_segments: int, m0: float, tau: float) -> np.ndarray:
    """One full Track A run: superpixels, merge log, replay at tau. int32, labels 1..n."""
    f = np.asarray(f, dtype=np.float64)
    if float(f.max() - f.min()) == 0.0:
        return np.ones(f.shape[:2], dtype=np.int32)
    S = superpixels(f, n_segments, m0)
    return replay(merge_log(f, S), [tau])[0]


def replay_k(log: MergeLog, ks: Sequence[int]) -> list[np.ndarray]:
    """Label rasters with exactly k segments: union-find of the first ``n_sp - k`` log entries.

    ``n_sp = len(log.weight) + 1`` is the number of superpixels. k must be an integer in 1..n_sp.
    Output order follows ``ks``; each raster is int32 with labels 1..k (sequential).
    """
    n_sp = len(log.weight) + 1
    ks = [int(k) for k in ks]
    if any(k < 1 or k > n_sp for k in ks):
        raise ValueError(f"k must be in 1..{n_sp}, got {ks}")
    S = log.S
    parent = np.arange(int(S.max()) + 1, dtype=np.int64)

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    out: list[np.ndarray | None] = [None] * len(ks)
    done = 0
    for i in sorted(range(len(ks)), key=lambda j: -ks[j]):  # most segments first = fewest merges first
        target = n_sp - ks[i]
        while done < target:
            rs, rd = find(int(log.src[done])), find(int(log.dst[done]))
            if rs != rd:
                parent[rs] = rd
            done += 1
        roots = parent.copy()
        while True:
            nxt = roots[roots]
            if np.array_equal(nxt, roots):
                break
            roots = nxt
        out[i] = _seq(roots[S])
    return out  # type: ignore[return-value]


def superpixel_adjacency(S: np.ndarray) -> sp.csr_matrix:
    """(n, n) symmetric 0/1 CSR matrix: 1 where two superpixels meet across a 4-neighbour pixel pair.

    Label ``j + 1`` is row/column ``j``, so ``S`` must hold the labels 1..n (sequential). This is the
    edge set of ``skimage.graph.RAG(S, connectivity=1)``. The diagonal is empty.
    """
    S = np.asarray(S)
    n = int(S.max())
    a = np.concatenate([S[:, :-1].ravel(), S[:-1, :].ravel()]).astype(np.int64)
    b = np.concatenate([S[:, 1:].ravel(), S[1:, :].ravel()]).astype(np.int64)
    diff = a != b
    a, b = a[diff] - 1, b[diff] - 1
    pairs = np.unique(np.minimum(a, b) * n + np.maximum(a, b))
    lo, hi = pairs // n, pairs % n
    rows = np.concatenate([lo, hi])
    cols = np.concatenate([hi, lo])
    data = np.ones(len(rows), dtype=np.int8)
    return sp.csr_matrix((data, (rows, cols)), shape=(n, n))
