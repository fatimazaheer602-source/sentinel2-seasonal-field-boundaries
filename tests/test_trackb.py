"""B1-B5 (build-spec-full Section 16) and a known-partition arm test for Track B."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from skimage.metrics import variation_of_information

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import cews, trackb  # noqa: E402


def _halves(h=32):
    f = np.zeros((h, h, 6))
    f[:, : h // 2] = np.linspace(0.1, 0.6, 6)
    f[:, h // 2 :] = np.linspace(0.6, 0.1, 6)
    return f


def test_b1_dissimilarity_hand_values():
    f = np.array([[0, 1, 1], [0, 0, 3]], dtype=float)[..., None]
    expected = np.array([[0.5, 0.666667, 1.0], [0.0, 1.333333, 2.5]])
    got = trackb.dissimilarity(f)
    assert got.shape == (2, 3) and got.dtype == np.float64
    assert np.allclose(got, expected, atol=1e-6)


def test_b2_constant_gives_ones():
    f = np.full((32, 32, 6), 0.4)
    assert trackb.b_surface(f, 1.0) is None
    L = trackb.segment_b(f, 1.0, 1.0)
    assert np.array_equal(L, np.ones((32, 32), np.int32))


def test_b3_scale_invariance_exact():
    f = np.random.default_rng(0).random((32, 32, 6))
    for k in (2 ** -3.5, 1.0, 2 ** 2.0):
        assert np.array_equal(trackb.segment_b(2 * f, 1.0, k), trackb.segment_b(f, 1.0, k))


def test_b4_two_halves_two_segments():
    f = _halves()
    L = trackb.segment_b(f, 1.0, 2.0 ** -7)
    assert L.max() == 2
    assert (L[:, :14] == L[0, 0]).all() and (L[:, 18:] == L[0, 31]).all()
    assert L[0, 0] != L[0, 31]


def test_b5_format():
    f = np.random.default_rng(1).random((32, 32, 6))
    for k in (2 ** -7, 1.0):
        L = trackb.segment_b(f, 2.0, k)
        assert L.dtype == np.int32 and L.shape == (32, 32) and L.min() == 1
        assert np.array_equal(np.unique(L), np.arange(1, L.max() + 1))


def test_b_shares_marker_stage_with_c6():
    f = _halves()
    Gs = trackb.b_surface(f, 1.0)
    assert np.array_equal(trackb.segment_b(f, 1.0, 0.5), cews.c6_from_surface(Gs, 0.5))


def test_arm_b_known_four_blocks():
    f = np.zeros((48, 48, 6))
    base = np.array([np.linspace(0.1, 0.6, 6), np.linspace(0.6, 0.1, 6),
                     [0.3, 0.7, 0.3, 0.7, 0.3, 0.7], [0.5] * 6])
    truth = np.zeros((48, 48), int)
    truth[:24, 24:], truth[24:, :24], truth[24:, 24:] = 1, 2, 3
    for q in range(4):
        f[truth == q] = base[q]
    L = trackb.segment_b(f, 1.0, 2.0 ** -3)
    assert L.max() == 4
    vi = sum(variation_of_information(L, truth + 1, ignore_labels=()))
    assert vi < 0.35  # the watershed line sits on the border to within a pixel or two
