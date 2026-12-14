"""C1-C4 (build-spec-week Section 11) and a known-partition arm test."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from skimage.metrics import variation_of_information

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import cews  # noqa: E402


def _blocks(seed=0, noise=0.0):
    rng = np.random.default_rng(seed)
    truth = np.zeros((96, 96), int)
    truth[:, 48:] = 1
    truth[48:, :48] = 2
    truth[48:, 48:] = 3
    levels = np.array([[0.2, 0.3, 0.4, 0.5, 0.5, 0.4], [0.8, 0.7, 0.6, 0.5, 0.4, 0.3],
                       [0.1, 0.5, 0.2, 0.8, 0.3, 0.7], [0.6, 0.2, 0.9, 0.1, 0.8, 0.2]])
    stack = np.stack([levels[:, m][truth] for m in range(6)])
    return stack + noise * rng.normal(size=stack.shape), truth


def _fmt(L, shape):
    assert L.dtype == np.int32 and L.shape == shape and L.min() == 1
    assert np.array_equal(np.unique(L), np.arange(1, L.max() + 1))


def test_c1_constant_stack_gives_ones():
    L = cews.segment_c6(np.full((6, 20, 20), 0.4), 1.0, 0.9, 1.0, 1.0)
    assert (L == 1).all() and L.dtype == np.int32 and L.shape == (20, 20)
    assert cews.c6_surface(np.full((6, 20, 20), 0.4), 1.0, 0.9, 1.0) is None
    assert cews.c6_from_surface(None, 1.0, shape=(7, 9)).shape == (7, 9)


def test_c2_affine_scale_invariance():
    stack, _ = _blocks(1, noise=0.02)
    a = cews.segment_c6(stack, 1.0, 0.9, 1.0, 1.0)
    b = cews.segment_c6(2 * stack, 1.0, 0.9, 1.0, 1.0)
    assert np.array_equal(a, b)


def test_c3_huge_k_gives_one_segment():
    stack, _ = _blocks(2, noise=0.02)
    Gs = cews.c6_surface(stack, 1.0, 0.9, 1.0)
    k = 2 * np.ptp(Gs) / Gs.std()
    assert (cews.c6_from_surface(Gs, k) == 1).all()


def test_c4_format_and_surface_reuse():
    stack, _ = _blocks(3, noise=0.03)
    Gs = cews.c6_surface(stack, 1.0, 0.9, 2.0)
    for k in (0.1, 0.5, 1.0, 2.0):
        L = cews.c6_from_surface(Gs, k)
        _fmt(L, (96, 96))
        assert np.array_equal(L, cews.segment_c6(stack, 1.0, 0.9, 2.0, k))
    assert cews.c6_from_surface(Gs, 0.1).max() >= cews.c6_from_surface(Gs, 2.0).max()


def test_arm_c6_known_partition():
    """Edge votes along the two block borders make the surface high there; interiors become basins."""
    stack, truth = _blocks()
    Gs = cews.c6_surface(stack, 1.0, 0.9, 1.0)
    found = None
    for i in range(-14, 7):
        L = cews.c6_from_surface(Gs, 2 ** (i / 2))
        if L.max() == 4:
            found = L
            break
    assert found is not None, "no k in the grid yields the four blocks"
    vi = sum(variation_of_information(found, truth + 1, ignore_labels=()))
    assert vi < 0.35  # watershed lines sit on the borders (+-1-2 px), so near-exact, not exact


def test_arm_e1_single_date_known_partition_and_underseg():
    """E1 = C6's machinery on one date. Month 2 separates all four blocks; month 0's ties under-segment."""
    stack, truth = _blocks()
    # month 2 levels 0.4 / 0.6 / 0.2 / 0.9: all four blocks distinct
    one = stack[[2]]
    Gs = cews.c6_surface(one, 1.0, 0.9, 1.0)
    found = None
    for i in range(-14, 7):
        L = cews.c6_from_surface(Gs, 2 ** (i / 2))
        if L.max() == 4:
            found = L
            break
    assert found is not None
    assert sum(variation_of_information(found, truth + 1, ignore_labels=())) < 0.35
    # the single-date input goes through segment_c6 unchanged and keeps the format
    L = cews.segment_c6(one, 1.0, 0.9, 1.0, 2 ** -3)
    _fmt(L, (96, 96))
