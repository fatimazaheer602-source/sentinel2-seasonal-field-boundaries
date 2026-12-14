"""T1-T4 and a known-partition arm test (build-spec-week Section 11)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from skimage.graph import RAG, merge_hierarchical
from skimage.metrics import variation_of_information

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import features, track_a  # noqa: E402


def _vi(a, b) -> float:
    return float(sum(variation_of_information(a, b, ignore_labels=())))


def _same_partition(a, b) -> bool:
    """Exact equality up to relabelling: the label pairs form a bijection."""
    pairs = set(zip(a.ravel().tolist(), b.ravel().tolist()))
    return len(pairs) == len(np.unique(a)) == len(np.unique(b))


def _blocky(seed, h=32, d=2, noise=0.03, block=8):
    """Piecewise-constant blocks plus mild noise: realistic for SLIC (pure white noise degenerates)."""
    rng = np.random.default_rng(seed)
    nb = -(-h // block)
    lab = (np.arange(h)[:, None] // block) * nb + (np.arange(h)[None, :] // block)
    base = rng.uniform(0, 1, size=(nb * nb, d))
    return base[lab] + noise * rng.normal(size=(h, h, d))


def _t1():
    S = np.array([[1, 1, 2, 2], [1, 1, 2, 2], [3, 3, 4, 4], [3, 3, 4, 4]], dtype=np.int32)
    vals = {1: 0.0, 2: 0.1, 3: 1.0, 4: 1.3}
    f = np.vectorize(vals.get)(S).astype(np.float64)[..., None]
    return S, f


def test_t1_ward_log_and_replay_counts():
    S, f = _t1()
    log = track_a.merge_log(f, S)
    assert len(log.weight) == 3
    assert np.allclose(log.weight, [0.02, 0.18, 4.84])
    assert log.src.dtype == np.int32 and log.dst.dtype == np.int32 and log.S.dtype == np.int32
    counts = {0.01: 4, 0.05: 3, 1.0: 2, 4.0: 2, 5.0: 1}
    taus = list(counts)
    out = track_a.replay(log, taus)
    for t, L in zip(taus, out):
        assert L.max() == counts[t], t
        assert L.dtype == np.int32 and L.min() == 1
    top_bottom = out[taus.index(1.0)]
    assert (top_bottom[:2] == top_bottom[0, 0]).all() and (top_bottom[2:] == top_bottom[3, 0]).all()
    assert top_bottom[0, 0] != top_bottom[3, 0]


def test_replay_order_independent_of_input_order():
    S, f = _t1()
    log = track_a.merge_log(f, S)
    taus = [5.0, 0.01, 1.0, 0.05]
    out = track_a.replay(log, taus)
    for t, L in zip(taus, out):
        assert np.array_equal(L, track_a.replay(log, [t])[0])


def test_replay_tau_extremes():
    S, f = _t1()
    log = track_a.merge_log(f, S)
    lo, hi = track_a.replay(log, [0.0, np.inf])
    assert lo.max() == 4 and hi.max() == 1


def _fresh_merge(f, S, tau):
    d = f.shape[-1]
    size = int(S.max()) + 1
    n = np.bincount(S.ravel(), minlength=size).astype(float)
    sums = np.stack([np.bincount(S.ravel(), weights=f[..., k].ravel(), minlength=size) for k in range(d)], 1)
    G = RAG(S, connectivity=1)

    def ward(g, a, b):
        da = g.nodes[a]["s"] / g.nodes[a]["n"] - g.nodes[b]["s"] / g.nodes[b]["n"]
        na, nb = g.nodes[a]["n"], g.nodes[b]["n"]
        return float(na * nb / (na + nb) * da @ da)

    for u in G.nodes:
        G.nodes[u].update(n=float(n[u]), s=sums[u].copy(), labels=[u])
    for a, b in G.edges:
        G[a][b]["weight"] = ward(G, a, b)

    def mf(g, s, t):
        g.nodes[t]["n"] += g.nodes[s]["n"]
        g.nodes[t]["s"] = g.nodes[t]["s"] + g.nodes[s]["s"]

    return merge_hierarchical(S, G, thresh=tau, rag_copy=False, in_place_merge=True, merge_func=mf,
                              weight_func=lambda g, s, t, nbr: {"weight": ward(g, t, nbr)})


def test_t2_replay_equals_direct_merge():
    f = _blocky(7)
    S = track_a.superpixels(f, 60, 0.16)
    assert S.max() > 10
    log = track_a.merge_log(f, S)
    assert len(log.weight) == S.max() - 1
    taus = list(np.quantile(log.weight, [0.05, 0.3, 0.5, 0.8, 0.95])) + [log.weight.max() * 2]
    # the sequence is generally not monotone, which is why replay uses the first weight >= tau
    for tau, L in zip(taus, track_a.replay(log, taus)):
        fresh = _fresh_merge(f, S, tau)
        assert _same_partition(L, fresh)
        assert _vi(L, fresh) < 1e-12  # the spec's VI == 0, up to float rounding of the entropies
        assert 1 <= L.max() < S.max() or tau <= log.weight.min()


def test_t3_monotone_count_and_format():
    f = _blocky(11, h=48, d=3)
    taus = np.logspace(-3, 3, 37)
    out = track_a.replay(track_a.merge_log(f, track_a.superpixels(f, 100, 0.16)), taus)
    counts = [int(L.max()) for L in out]
    assert all(a >= b for a, b in zip(counts, counts[1:]))
    for L in out:
        assert L.dtype == np.int32 and L.min() == 1 and L.shape == (48, 48)
        assert np.array_equal(np.unique(L), np.arange(1, L.max() + 1))
    assert counts[-1] == 1


def test_t4_compactness_scale_invariance():
    f = _blocky(5, h=40)
    a = track_a.superpixels(f, 50, 0.4)
    assert a.max() > 10
    assert np.array_equal(a, track_a.superpixels(2 * f, 50, 2 * 0.4))
    assert np.array_equal(a, track_a.superpixels(4 * f, 50, 4 * 0.4))


def test_constant_feature_one_segment():
    f = np.full((16, 16, 2), 0.3)
    assert np.array_equal(track_a.superpixels(f, 20, 0.1), np.ones((16, 16), np.int32))
    L = track_a.segment_track_a(f, 20, 0.1, 1.0)
    assert L.dtype == np.int32 and (L == 1).all()


def test_determinism():
    f = _blocky(2)
    a = track_a.segment_track_a(f, 40, 0.3, 0.5)
    b = track_a.segment_track_a(f.copy(), 40, 0.3, 0.5)
    assert np.array_equal(a, b)


def _quadrant_stack():
    truth = np.zeros((64, 64), int)
    truth[:32, 32:] = 1
    truth[32:, :32] = 2
    truth[32:, 32:] = 3
    base = np.array([[0.2] * 6, [0.7] * 6, [0.2, 0.3, 0.5, 0.8, 0.7, 0.3], [0.7, 0.6, 0.4, 0.2, 0.1, 0.1]])
    base[1, 3] = 0.2  # month 3: quadrants 0, 1 and 3 all read 0.2; only quadrant 2 differs (0.2/0.2/0.8/0.2)
    stack = np.zeros((6, 64, 64))
    for q in range(4):
        for m in range(6):
            stack[m][truth == q] = base[q, m]
    return stack, truth


def test_arm_a6_recovers_known_partition():
    stack, truth = _quadrant_stack()
    f = features.feature(stack, range(6))
    L = track_a.segment_track_a(f, 64, 0.16, 0.05)
    assert L.max() == 4 and _vi(L, truth + 1) == 0.0


def test_arm_a1_recovers_known_partition_with_informative_month():
    stack, truth = _quadrant_stack()
    # month 2 reads 0.2 / 0.7 / 0.5 / 0.4 on the four quadrants: all distinct
    f = features.feature(stack, (2,))
    L = track_a.segment_track_a(f, 64, 0.16, 0.01)
    assert L.max() == 4 and _vi(L, truth + 1) == 0.0
    # month 3: adjacent quadrants 0, 1, 3 coincide, so one date cannot split them (under-segmentation)
    f3 = features.feature(stack, (3,))
    L3 = track_a.segment_track_a(f3, 64, 0.16, 0.01)
    assert L3.max() == 2


# ---------------------------------------------------------------------------- build-spec-full T5, T6
def test_t5_replay_k_on_t1():
    S, f = _t1()
    log = track_a.merge_log(f, S)
    out = track_a.replay_k(log, [4, 3, 2, 1])
    for k, L in zip([4, 3, 2, 1], out):
        assert L.dtype == np.int32 and L.min() == 1 and L.max() == k
    assert _same_partition(out[0], S)
    assert _same_partition(out[1], np.array([[1, 1, 1, 1], [1, 1, 1, 1], [2, 2, 3, 3], [2, 2, 3, 3]]))  # {1,2} merged
    assert _same_partition(out[2], np.array([[1] * 4, [1] * 4, [2] * 4, [2] * 4]))  # top / bottom
    assert (out[3] == 1).all()
    # order of ks does not matter, and agrees with the tau replay at the same count
    for k in (1, 2, 3, 4):
        assert np.array_equal(track_a.replay_k(log, [k])[0], out[4 - k])
    assert np.array_equal(out[2], track_a.replay(log, [1.0])[0])
    with pytest.raises(ValueError):
        track_a.replay_k(log, [5])
    with pytest.raises(ValueError):
        track_a.replay_k(log, [0])


def test_t6_superpixel_adjacency_on_t1():
    S, _ = _t1()
    A = track_a.superpixel_adjacency(S)
    assert A.shape == (4, 4) and A.nnz == 8
    dense = A.toarray()
    assert np.array_equal(dense, dense.T) and (np.diag(dense) == 0).all()
    got = {(i + 1, j + 1) for i, j in zip(*np.nonzero(np.triu(dense)))}
    assert got == {(1, 2), (1, 3), (2, 4), (3, 4)}
    assert set(np.unique(dense).tolist()) == {0, 1}


def test_superpixel_adjacency_equals_rag_edges():
    stack, _ = _quadrant_stack()
    f = features.feature(stack, range(6))
    S = track_a.superpixels(f, 64, 0.16)
    A = track_a.superpixel_adjacency(S)
    G = RAG(S, connectivity=1)
    assert {(min(a, b), max(a, b)) for a, b in G.edges} == {
        (i + 1, j + 1) for i, j in zip(*np.nonzero(np.triu(A.toarray())))}


def test_arm_amean_recovers_known_partition():
    stack, truth = _quadrant_stack()
    # six-date means 0.2 / 0.617 / 0.467 / 0.35: all four quadrants distinct
    f = features.feature_mean(stack)
    assert f.shape == (64, 64, 1)
    L = track_a.segment_track_a(f, 64, 0.16, 0.01)
    assert L.max() == 4 and _vi(L, truth + 1) == 0.0
