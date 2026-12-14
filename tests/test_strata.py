"""Synthetic tests S6-S8 (build-spec-full.md Section 16, EVAL)."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from conftest import good_mask_raw  # noqa: E402
from fieldseg import strata as S  # noqa: E402


def _phase0():
    spec = importlib.util.spec_from_file_location("phase0_separability", ROOT / "scripts" / "phase0_separability.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_S6_adjacency_equals_phase0_b3():
    p0 = _phase0()
    raw = good_mask_raw()
    fid = np.where(raw[..., 0] == 1.0, raw[..., 3], 0).astype(np.int64)
    got = S.adjacency(fid)
    assert got == p0.adjacency(fid) and len(got) == 1 and next(iter(got)) == (3, 7)
    rng = np.random.default_rng(3)
    for seed in (0, 1, 2):
        rng = np.random.default_rng(seed)
        f2 = rng.integers(1, 7, (32, 32)).astype(np.int64)
        f3 = np.where(rng.random((32, 32)) < 0.25, 0, f2)
        for f in (f2, f3):
            assert S.adjacency(f) == p0.adjacency(f)
    assert S.adjacency(np.zeros((8, 8), int)) == {}


def test_S7_neighbour_contrast():
    fid = np.zeros((8, 8), np.int64)
    fid[:, :4], fid[:, 4:] = 2, 3
    nd = np.zeros((8, 8))
    nd[:, :4], nd[:, 4:] = 0.2, 0.5
    out, n_without = S.neighbour_contrast(fid, np.ones((8, 8), bool), nd, {2, 3})
    assert n_without == 0 and out.keys() == {2, 3}
    assert out[2] == pytest.approx(0.3) and out[3] == pytest.approx(0.3)

    fid = np.zeros((8, 14), np.int64)
    fid[:, :4], fid[:, 4:8], fid[:, 11:] = 2, 3, 4
    ext = fid > 0
    nd = np.zeros((8, 14))
    nd[:, :4], nd[:, 4:8], nd[:, 11:] = 0.2, 0.5, 0.9
    out, n_without = S.neighbour_contrast(fid, ext, nd, {2, 3, 4})
    assert out.keys() == {2, 3} and n_without == 1
    assert out[2] == pytest.approx(0.3) and out[3] == pytest.approx(0.3)


def test_neighbour_contrast_uses_only_scored_neighbours_and_min():
    fid = np.zeros((8, 12), np.int64)
    fid[:, :4], fid[:, 4:8], fid[:, 8:] = 1, 2, 3
    nd = np.zeros((8, 12))
    nd[:, :4], nd[:, 4:8], nd[:, 8:] = 0.1, 0.2, 0.9
    ext = np.ones((8, 12), bool)
    out, nw = S.neighbour_contrast(fid, ext, nd, {1, 2, 3})
    assert out[2] == pytest.approx(0.1) and out[1] == pytest.approx(0.1) and out[3] == pytest.approx(0.7)
    out, nw = S.neighbour_contrast(fid, ext, nd, {1, 3})  # 2 is not scored: 1 and 3 have no scored neighbour
    assert out == {} and nw == 2


def test_S8_tertiles():
    v = [1, 2, 3, 4, 5, 6]
    cuts = S.tertile_cuts(v)
    assert cuts == pytest.approx((8 / 3, 13 / 3))
    assert S.tertile_bin(v, cuts).tolist() == [0, 0, 1, 1, 2, 2]
    assert S.tertile_bin([np.nan, 1.0], cuts).tolist() == [-1, 0]


def test_tertile_bin_value_on_cut_goes_to_lower_bin():
    # Section 9: bin = np.digitize(contrast, cuts, right=True), so a value equal to a cut
    # belongs to the lower bin (bin i covers (cut[i-1], cut[i]]).
    # n = 7 (1 mod 3): linear quantiles at 1/3 and 2/3 sit at positions 2 and 4 -> values 3 and 5.
    v = [1, 2, 3, 4, 5, 6, 7]
    cuts = S.tertile_cuts(v)
    assert cuts == pytest.approx((3.0, 5.0))
    # hand-worked with cuts (3.0, 5.0): <=3 -> 0; (3, 5] -> 1; >5 -> 2
    assert S.tertile_bin(v, (3.0, 5.0)).tolist() == [0, 0, 0, 1, 1, 2, 2]
    assert S.tertile_bin(v, cuts).tolist() == [0, 0, 0, 1, 1, 2, 2]


def test_neighbour_contrast_mean_is_over_extent_pixels_only():
    # Field 2 fills columns 0-3 but its extent is columns 2-3 only; columns 0-1 carry NDVI 0.8
    # and must not count. Field 3 fills columns 4-7, all in extent, NDVI 0.6.
    fid = np.zeros((8, 8), np.int64)
    fid[:, :4], fid[:, 4:] = 2, 3
    ext = np.ones((8, 8), bool)
    ext[:, :2] = False
    nd = np.zeros((8, 8))
    nd[:, :2], nd[:, 2:4], nd[:, 4:] = 0.8, 0.2, 0.6
    out, n_without = S.neighbour_contrast(fid, ext, nd, {2, 3})
    # mu_2 = 0.2 (extent only), mu_3 = 0.6 -> contrast 0.4 for both.
    # (Over all field-2 pixels mu_2 would be 0.5 and the contrast 0.1.)
    assert n_without == 0 and out.keys() == {2, 3}
    assert out[2] == pytest.approx(0.4) and out[3] == pytest.approx(0.4)
