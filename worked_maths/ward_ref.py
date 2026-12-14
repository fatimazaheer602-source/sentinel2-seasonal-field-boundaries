"""Ward replay with explicit (n, s) state per region, for the worked maths.

Replays a ``track_a.MergeLog`` with union-find while keeping the pixel count n and the feature sum s of every
region, and recomputes the Ward increment of each logged merge from that state:
    delta(a, b) = n_a n_b / (n_a + n_b) * || s_a / n_a - s_b / n_b ||^2.
"""
from __future__ import annotations

import numpy as np


def replay_state(f: np.ndarray, S: np.ndarray, src: np.ndarray, dst: np.ndarray, stop: int | None = None) -> dict:
    """Recompute the weight of every log entry from region state. ``stop`` limits the entries replayed."""
    f = np.asarray(f, dtype=np.float64)
    D = f.shape[-1]
    size = int(S.max()) + 1
    flat = S.ravel()
    n = np.bincount(flat, minlength=size).astype(np.float64)
    s = np.stack([np.bincount(flat, weights=f[..., d].ravel(), minlength=size) for d in range(D)], axis=1)
    parent = np.arange(size)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    K = len(src) if stop is None else stop
    w = np.empty(K)
    ra = np.empty(K, dtype=np.int64)
    rb = np.empty(K, dtype=np.int64)
    states = {}
    for t in range(K):
        a, b = find(int(src[t])), find(int(dst[t]))
        diff = s[a] / n[a] - s[b] / n[b]
        w[t] = n[a] * n[b] / (n[a] + n[b]) * float(diff @ diff)
        ra[t], rb[t] = a, b
        states[t] = (n[a], n[b], s[a].copy(), s[b].copy())
        parent[a] = b
        n[b] += n[a]
        s[b] = s[b] + s[a]
    return {"weight": w, "root_src": ra, "root_dst": rb, "states": states}


def region_mask(S: np.ndarray, src: np.ndarray, dst: np.ndarray, t: int, node: int) -> np.ndarray:
    """Pixels of the region whose root is ``node``, just before log entry ``t`` is applied."""
    size = int(S.max()) + 1
    parent = np.arange(size)

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for u in range(t):
        parent[find(int(src[u]))] = find(int(dst[u]))
    root = find(int(node))
    roots = np.array([find(x) for x in range(size)])
    return roots[S] == root
