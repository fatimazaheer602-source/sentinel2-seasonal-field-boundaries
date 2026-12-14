"""G1, G2 (build-spec-week Section 11)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from skimage.segmentation import relabel_sequential

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import floors, track_a  # noqa: E402


@pytest.mark.parametrize("n,a,count", [(256, 16, 256), (100, 26, 100), (1, 256, 1), (65536, 1, 65536)])
def test_g1_grid(n, a, count):
    L = floors.floor_grid((256, 256), n)
    assert L.dtype == np.int32 and L.min() == 1
    assert L.max() == count and np.unique(L).size == count
    if a == 26:  # 256 = 9*26 + 22: truncated edge blocks
        assert (L == L[0, 0]).sum() == 26 * 26
        assert L[0, 255] == 10 and L[255, 0] == 91
    # blocks are a x a
    assert (L == 1).sum() == min(a, 256) ** 2


def test_grid_non_square_and_truncated():
    L = floors.floor_grid((10, 25), 10)  # a = floor(sqrt(25)+.5) = 5
    assert L.shape == (10, 25) and L.max() == 10
    L = floors.floor_grid((5, 7), 1)  # a = 6: 2 columns of blocks, 1 row
    assert L.max() == 2 and (L[:, :6] == 1).all() and (L[:, 6] == 2).all()
    with pytest.raises(ValueError):
        floors.floor_grid((4, 4), 0)


def test_g2_slic_floor_equals_relabelled_superpixels():
    rng = np.random.default_rng(3)
    f = rng.normal(size=(40, 40, 2))
    a = floors.floor_slic(f, 30, 0.2)
    b = relabel_sequential(track_a.superpixels(f, 30, 0.2))[0]
    assert np.array_equal(a, b) and a.dtype == np.int32 and a.min() == 1
    assert np.array_equal(np.unique(a), np.arange(1, a.max() + 1))


def _quads():
    truth = np.zeros((64, 64), int)
    truth[:32, 32:], truth[32:, :32], truth[32:, 32:] = 1, 2, 3
    base = np.array([[0.2] * 6, [0.7] * 6, [0.2, 0.3, 0.5, 0.8, 0.7, 0.3], [0.7, 0.6, 0.4, 0.2, 0.1, 0.1]])
    stack = np.zeros((6, 64, 64))
    for q in range(4):
        for m in range(6):
            stack[m][truth == q] = base[q, m]
    return stack, truth


def test_arm_fg_known_partition():
    """A frozen count of 4 on a chip of four 32 x 32 blocks gives exactly those blocks."""
    _, truth = _quads()
    L = floors.floor_grid((64, 64), 4)
    pairs = {(a, b) for a, b in zip(L.ravel().tolist(), truth.ravel().tolist())}
    assert len(pairs) == 4 == L.max()


def test_arm_fs_refines_known_partition():
    """Unmerged SLIC of frozen (N, m0) on a piecewise-constant chip: every superpixel lies in one block."""
    from fieldseg import features

    stack, truth = _quads()
    f = features.feature(stack, range(6))
    L = floors.floor_slic(f, 64, 0.16)
    assert L.max() > 4
    for lab in range(1, L.max() + 1):
        assert np.unique(truth[L == lab]).size == 1
