"""K1-K10 (build-spec-full Section 16) plus known-partition tests for KM, GMM, SKW."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from skimage.metrics import variation_of_information

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import features, skarms, track_a  # noqa: E402


def _vi(a, b) -> float:
    return float(sum(variation_of_information(a, b, ignore_labels=())))


def _halves_f(h=32):
    rng = np.random.default_rng(0)
    f = np.zeros((h, h, 6))
    f[:, : h // 2] = np.linspace(0.1, 0.6, 6)
    f[:, h // 2 :] = np.linspace(0.6, 0.1, 6)
    return f + 0.001 * rng.normal(size=f.shape)


def _truth_halves(h=32):
    t = np.ones((h, h), int)
    t[:, h // 2 :] = 2
    return t


def test_constants_match_spec():
    assert skarms.KM_KW == dict(init="k-means++", n_init=10, max_iter=300, tol=1e-4, algorithm="lloyd",
                                random_state=20261201)
    assert skarms.GMM_KW == dict(covariance_type="full", tol=1e-3, reg_covar=1e-6, max_iter=100, n_init=1,
                                 init_params="random_from_data", random_state=20261201)
    assert skarms.AGG_KW == dict(metric="euclidean", linkage="ward", compute_full_tree="auto")
    assert skarms.PCA_KW == dict(n_components=6, svd_solver="full", whiten=False)
    assert (skarms.SIL_N, skarms.SIL_SEED, skarms.PCA_PER_CHIP, skarms.PCA_SEED) == (5000, 20261201, 750, 20261201)
    assert skarms.MMU_BASE == (1, 4, 9, 16, 25, 49)


def test_pixels_layout():
    f = np.arange(2 * 3 * 4, dtype=float).reshape(2, 3, 4)
    X = skarms.pixels(f)
    assert X.shape == (6, 4) and X.flags.c_contiguous and np.array_equal(X[4], f[1, 1])


def test_k1_cluster_components():
    C = np.array([[0, 0, 1], [1, 0, 1]])
    L = skarms.cluster_components(C)
    assert L.dtype == np.int32 and set(np.unique(L).tolist()) == {1, 2, 3}
    assert L[0, 0] == L[0, 1] == L[1, 1] and L[0, 2] == L[1, 2] and L[1, 0] not in (L[0, 0], L[0, 2])


def test_k2_kmeans_recovers_halves():
    f = _halves_f()
    L = skarms.cluster_components(skarms.kmeans_clusters(f, 2))
    assert L.max() == 2 and _vi(L, _truth_halves()) == 0.0


def test_k3_kmeans_deterministic():
    f = _halves_f()
    assert np.array_equal(skarms.kmeans_clusters(f, 2), skarms.kmeans_clusters(f, 2))


def test_k4_gmm_recovers_halves():
    f = _halves_f()
    km = skarms.kmeans_clusters(f, 2)
    ids, bic, conv = skarms.gmm_clusters(f, 2, km)
    assert np.isfinite(bic) and conv is True
    assert _vi(skarms.cluster_components(ids), _truth_halves()) == 0.0


def test_k5_silhouette():
    f = _halves_f()
    km = skarms.kmeans_clusters(f, 2)
    assert skarms.silhouette_fixed(f, km) > 0.9
    assert np.isnan(skarms.silhouette_fixed(f, np.zeros((32, 32), int)))


def test_silhouette_indices_fixed():
    idx = skarms.silhouette_indices()
    assert np.array_equal(idx, np.random.default_rng(20261201).choice(65536, 5000, replace=False))
    assert idx.shape == (5000,) and np.unique(idx).size == 5000
    assert skarms.silhouette_indices(1024).shape == (1024,)  # small images use every pixel


def test_k6_skw_equals_project_ward_on_equal_superpixels():
    S = (np.arange(16)[:, None] // 4) * 4 + np.arange(16)[None, :] // 4 + 1
    f = np.repeat(np.repeat(np.random.default_rng(0).random((4, 4, 2)), 4, axis=0), 4, axis=1)
    log = track_a.merge_log(f, S.astype(np.int32))
    for k in range(1, 17):
        skw = skarms.skw_labels(f, S, k)
        ref = track_a.replay_k(log, [k])[0]
        assert skw.dtype == np.int32 and skw.max() == k
        assert _vi(skw, ref) == 0.0, k


def test_k7_pca_rank_one():
    v = np.array([1, 2, 3, 0, 0, 0]) / np.sqrt(14)
    X = 0.3 + np.outer(np.random.default_rng(0).normal(size=1000), v)
    p = skarms.pca_ndvi(X)
    assert p["explained_variance_ratio"][0] > 1 - 1e-12
    assert np.allclose(p["components"][0], [0.267261, 0.534522, 0.801784, 0, 0, 0], atol=1e-9)
    assert p["components"].shape == (6, 6) and p["mean"].shape == (6,)
    # sign rule: the largest-|loading| entry of every component is positive
    for c in p["components"]:
        assert c[np.argmax(np.abs(c))] > 0


def test_pca_sample_indices_fixed():
    idx = skarms.pca_sample_indices()
    assert np.array_equal(idx, np.random.default_rng(20261201).choice(65536, 750, replace=False))


_K8 = np.array([[1, 1, 2, 2], [1, 3, 2, 2], [1, 1, 2, 2], [4, 4, 4, 4]])


def test_k8_mmu_merge_hand_values():
    assert np.array_equal(skarms.mmu_merge(_K8, 1), _K8)
    r = [[1, 1, 2, 2]] * 3
    assert np.array_equal(skarms.mmu_merge(_K8, 4), np.array(r + [[3, 3, 3, 3]]))
    assert np.array_equal(skarms.mmu_merge(_K8, 5), np.array(r + [[1, 1, 1, 1]]))
    assert (skarms.mmu_merge(_K8, 9) == 1).all()
    out = skarms.mmu_merge(_K8, 4)
    assert out.dtype == np.int32


def test_k9_mmu_series_equals_independent_runs():
    C = np.random.default_rng(0).integers(0, 4, (32, 32))
    L0 = skarms.cluster_components(C)
    a_vals = (1, 4, 9, 16, 25, 49, 100)
    series = skarms.mmu_series(L0, a_vals)
    counts = []
    for a, got in zip(a_vals, series):
        assert np.array_equal(got, skarms.mmu_merge(L0, a)), a
        counts.append(int(got.max()))
    assert counts == sorted(counts, reverse=True)
    assert series[0].max() == L0.max()
    # unsorted input is returned in ascending-a order
    again = skarms.mmu_series(L0, (49, 4, 1))
    assert all(np.array_equal(x, y) for x, y in zip(again, [series[0 + i] for i in (0, 1, 5)]))


def test_mmu_every_segment_reaches_a_or_one_left():
    C = np.random.default_rng(1).integers(0, 5, (40, 40))
    L0 = skarms.cluster_components(C)
    for a in (4, 16, 49):
        L = skarms.mmu_merge(L0, a)
        areas = np.bincount(L.ravel())[1:]
        assert areas.min() >= a or L.max() == 1
        # partition is a coarsening of L0
        assert len({(x, y) for x, y in zip(L0.ravel().tolist(), L.ravel().tolist())}) == L0.max()


def test_k10_gmm_init_and_determinism():
    f = _halves_f()
    km = skarms.kmeans_clusters(f, 2)
    X = skarms.pixels(f)
    init = skarms.gmm_init(X, km, 2)
    assert np.allclose(init["weights_init"], [0.5, 0.5])
    for j in range(2):
        assert np.allclose(init["means_init"][j], X[km.ravel() == j].mean(0), atol=1e-12)
    assert init["precisions_init"].shape == (2, 6, 6)
    r1 = skarms.gmm_clusters(f, 2, km)
    r2 = skarms.gmm_clusters(f, 2, km)
    assert np.array_equal(r1[0], r2[0]) and r1[1] == r2[1] and r1[2] == r2[2]


def test_gmm_init_rejects_empty_cluster():
    X = np.random.default_rng(0).random((10, 6))
    with pytest.raises(AssertionError):
        skarms.gmm_init(X, np.zeros(10, int), 2)


def test_arm_skw_recovers_known_partition():
    truth = np.zeros((64, 64), int)
    truth[:32, 32:], truth[32:, :32], truth[32:, 32:] = 1, 2, 3
    base = np.array([[0.2] * 6, [0.7] * 6, [0.2, 0.3, 0.5, 0.8, 0.7, 0.3], [0.7, 0.6, 0.4, 0.2, 0.1, 0.1]])
    stack = np.zeros((6, 64, 64))
    for q in range(4):
        for m in range(6):
            stack[m][truth == q] = base[q, m]
    f = features.feature(stack, range(6))
    S = track_a.superpixels(f, 64, 0.16)
    assert S.max() > 4
    L = skarms.skw_labels(f, S, 4)
    assert L.max() == 4 and _vi(L, truth + 1) == 0.0
    assert np.array_equal(skarms.skw_labels(f, S, 10 ** 6), S)
    assert (skarms.skw_labels(f, S, 1) == 1).all()


def test_arm_km_gmm_known_four_blocks_with_mmu():
    rng = np.random.default_rng(5)
    truth = np.zeros((48, 48), int)
    truth[:24, 24:], truth[24:, :24], truth[24:, 24:] = 1, 2, 3
    base = np.array([np.linspace(0.1, 0.6, 6), np.linspace(0.6, 0.1, 6),
                     [0.3, 0.7, 0.3, 0.7, 0.3, 0.7], [0.5] * 6])
    f = base[truth] + 0.002 * rng.normal(size=(48, 48, 6))
    km = skarms.kmeans_clusters(f, 4)
    L = skarms.cluster_components(km)
    assert L.max() == 4 and _vi(L, truth + 1) == 0.0
    ids, _, _ = skarms.gmm_clusters(f, 4, km)
    assert _vi(skarms.cluster_components(ids), truth + 1) == 0.0
    # a speckled pixel is removed by the minimum mapping unit
    C = km.copy()
    C[10, 10] = (C[10, 10] + 1) % 4
    L1 = skarms.cluster_components(C)
    assert L1.max() == 5
    assert _vi(skarms.mmu_merge(L1, 4), truth + 1) == 0.0
