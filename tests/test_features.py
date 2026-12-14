"""F1, F2 (build-spec-week Section 11) on synthetic chips."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import features, io  # noqa: E402


def _chip(refl: np.ndarray) -> io.Chip:
    return io.Chip(file_id="SYN_1", refl=refl.astype(np.float32),
                   ndvi_shipped=np.zeros((6, 4, 4), np.float32),
                   x=np.arange(4) * 10.0, y=-np.arange(4) * 10.0, crs_wkt="")


def _refl(h=4, w=4):
    r = np.zeros((6, 4, h, w), np.float32)
    r[:, 0] = 500
    r[:, 1] = 700
    r[:, 2] = 1000  # B4 red
    r[:, 3] = 3000  # B8 nir -> NDVI 0.5
    return r


def test_f1_interior_gap_interpolated():
    r = _refl()
    r[:, 3, 0, 0] = 1500.0  # NDVI 0.2 at every month for pixel (0,0) ...
    r[3, 3, 0, 0] = 3000.0  # ... except month 3 = 0.5
    r[0, 3, 0, 0] = 1500.0
    r[2, 3, 0, 0] = 0.0  # month 2 invalid (B8 = 0)
    r[4:, 3, 0, 0] = 1500.0
    st = features.ndvi_stack(_chip(r))
    assert st.dtype == np.float64 and st.shape == (6, 4, 4)
    assert st[2, 0, 0] == pytest.approx(0.2 + 0.3 * 30 / 61, abs=1e-6)
    assert st[2, 0, 0] == pytest.approx(0.347541, abs=1e-6)
    assert st[1, 0, 0] == pytest.approx(0.2, abs=1e-6)
    assert st[3, 0, 0] == pytest.approx(0.5, abs=1e-6)
    assert not np.isnan(st).any()
    assert st[2, 1, 1] == pytest.approx(0.5, abs=1e-6)  # untouched pixel


def test_f1_edge_gap_holds_nearest():
    r = _refl()
    r[0, 3, 1, 1] = 0.0
    r[1, 3, 1, 1] = 1500.0  # NDVI 0.2
    st = features.ndvi_stack(_chip(r))
    assert st[0, 1, 1] == pytest.approx(0.2, abs=1e-6)


def test_f1_matches_np_interp_multi_gap():
    rng = np.random.default_rng(0)
    r = _refl()
    r[:, 3] = rng.uniform(1500, 4000, size=r[:, 3].shape)
    r[[1, 4], 3, 2, 2] = 0.0
    r[[0, 1, 2], 3, 3, 3] = 0.0
    chip = _chip(r)
    raw = io.ndvi(chip).astype(np.float64)
    st = features.ndvi_stack(chip)
    for (i, j) in ((2, 2), (3, 3)):
        v = raw[:, i, j]
        ok = ~np.isnan(v)
        t = np.asarray(io.TIME_OFFSETS, float)
        assert np.allclose(st[:, i, j], np.interp(t, t[ok], v[ok]), atol=1e-12)


def test_f1_all_invalid_raises():
    r = _refl()
    r[:, 3, 2, 2] = 0.0
    with pytest.raises(features.UnusableChipError):
        features.ndvi_stack(_chip(r))


def test_f2_feature_scaling_and_layout():
    rng = np.random.default_rng(1)
    st = rng.normal(size=(6, 5, 7))
    f = features.feature(st, range(6))
    assert f.shape == (5, 7, 6) and f.dtype == np.float64
    assert np.array_equal(f, np.moveaxis(st, 0, -1) / np.sqrt(6))
    f1 = features.feature(st, (3,))
    assert np.array_equal(f1, st[3][..., None])
    f2 = features.feature(st, (4, 1))
    assert np.array_equal(f2[..., 0], st[4] / np.sqrt(2))


def test_feature_rejects_bad_months():
    st = np.zeros((6, 2, 2))
    for bad in ((), (6,), (-1,), (1, 1)):
        with pytest.raises(ValueError):
            features.feature(st, bad)


# ---------------------------------------------------------------------------- build-spec-full F3, F4
def test_f3_feature_mean_equals_numpy_mean():
    stack = np.random.default_rng(3).random((6, 9, 7))
    fm = features.feature_mean(stack)
    assert fm.shape == (9, 7, 1) and fm.dtype == np.float64
    assert np.array_equal(fm, stack.mean(axis=0)[..., None])


def test_f4_unusable_pixel_count(tmp_path, make_nc):
    def dead(b2, b3, b4, b8):
        b8[:, 5, 5] = 0.0  # no valid month at (5, 5)

    chip = io.load_chip(make_nc(tmp_path / "FR_00001_S2_10m_256.nc", edit=dead))
    assert features.unusable_pixel_count(chip) == 1
    with pytest.raises(features.UnusableChipError):
        features.ndvi_stack(chip)

    def alive_in_month_2(b2, b3, b4, b8):
        b8[:, 5, 5] = 0.0
        b8[2, 5, 5] = 3000.0

    chip2 = io.load_chip(make_nc(tmp_path / "FR_00002_S2_10m_256.nc", edit=alive_in_month_2))
    assert features.unusable_pixel_count(chip2) == 0
    assert not np.isnan(features.ndvi_stack(chip2)).any()
