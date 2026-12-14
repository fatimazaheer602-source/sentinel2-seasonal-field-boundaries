"""X1-X5 (build-spec-full Section 16): the xarray layer equals the numpy paths it mirrors."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import aggregate, features, io, xlayer  # noqa: E402


def test_x1_chip_dataset_equals_numpy_path(tmp_path, make_nc):
    chip = io.load_chip(make_nc(tmp_path / "FR_00001_S2_10m_256.nc"))
    ds = xlayer.chip_dataset(chip)
    assert dict(ds.sizes) == {"time": 6, "band": 4, "y": 256, "x": 256}
    assert np.array_equal(ds.x.values, chip.x) and np.array_equal(ds.y.values, chip.y)
    assert np.array_equal(ds.ndvi.values, features.ndvi_stack(chip))
    assert ds.ndvi.dims == ("time", "y", "x") and ds.ndvi.dtype == np.float64
    assert ds.refl.dims == ("time", "band", "y", "x") and ds.refl.dtype == np.float32
    assert ds.attrs["epsg"] == 3035 and ds.attrs["file_id"] == chip.file_id and ds.attrs["crs_wkt"] == chip.crs_wkt
    assert np.array_equal(ds.time.values, np.array(io.DATES, dtype="datetime64[ns]"))
    assert np.array_equal(ds.time_offset_days.values, io.TIME_OFFSETS)
    assert list(ds.band.values) == list(io.BANDS)
    # a precomputed stack is used as given; Amean's panel
    ds2 = xlayer.chip_dataset(chip, features.ndvi_stack(chip))
    assert np.array_equal(ds2.ndvi.mean("time", skipna=False).values, features.feature_mean(ds2.ndvi.values)[..., 0])


def test_x2_label_trajectories_equal_bincount_means():
    rng = np.random.default_rng(2)
    stack = rng.random((6, 20, 24))
    labels = rng.integers(1, 9, (20, 24)).astype(np.int32)
    tr = xlayer.label_trajectories(stack, labels)
    assert tr.dims == ("label", "time")
    n = np.bincount(labels.ravel())
    for m in range(6):
        want = np.bincount(labels.ravel(), weights=stack[m].ravel(), minlength=n.size)[1:] / n[1:]
        assert np.allclose(tr.values[:, m], want, atol=1e-12)
    assert list(tr.label.values) == sorted(np.unique(labels).tolist())


def test_x3_counts_dataset_netcdf_roundtrip(tmp_path):
    rng = np.random.default_rng(3)
    counts = rng.integers(0, 500, (3, 2, 1, 3, 5)).astype(np.int64)
    axes = {"N": [1500, 3000], "m0": [0.05], "tau": [0.001, 0.0316227766016838, 1e-9 + 0.1]}
    da = xlayer.counts_dataset(counts, ["FR_1", "FR_2", "FR_3"], axes)
    assert da.dims == ("chip", "N", "m0", "tau", "count") and da.dtype == np.int64
    assert list(da["count"].values) == list(xlayer.COUNT_NAMES)
    p = tmp_path / "A6.nc"
    da.to_netcdf(p, engine="h5netcdf")
    back = xr.open_dataarray(p, engine="h5netcdf").load()
    assert np.array_equal(back.values, da.values) and back.dtype == np.int64
    for d in da.dims:
        assert np.array_equal(back[d].values, da[d].values), d
    with pytest.raises(TypeError):
        xlayer.counts_dataset(counts.astype(np.float64), ["a", "b", "c"], axes)
    with pytest.raises(ValueError):
        xlayer.counts_dataset(counts, ["a", "b"], axes)


def _x4_setup():
    rng = np.random.default_rng(4)
    nchip, nN, nm, nt = 3, 3, 4, 43
    full = rng.integers(0, 10000, (nchip, nN, nm, nt, 5)).astype(np.int64)
    base_cfg = [(i, j, k) for i in range(nN) for j in range(1, nm) for k in range(0, 37)]
    ext_cfg = [(i, j, k) for i in range(nN) for j in range(nm) for k in range(nt)
               if not (1 <= j and k < 37)]
    assert len(base_cfg) == 3 * 3 * 37 and len(ext_cfg) == 183

    def part(cfg):
        return np.stack([full[:, i, j, k, :] for i, j, k in cfg], axis=1), cfg

    axes = {"N": [1500, 3000, 6000], "m0": [0.02, 0.05, 0.1, 0.2], "tau": [10.0 ** (-3 + 0.1 * i) for i in range(43)]}
    return full, part(base_cfg), part(ext_cfg), axes, ["FR_1", "FR_2", "FR_3"]


def test_x4_assemble_effective_bitwise_and_guards():
    full, base, ext, axes, chips = _x4_setup()
    got = xlayer.assemble_effective([base, ext], chips, axes)
    want = xlayer.counts_dataset(full, chips, axes)
    assert got.dtype == np.int64 and np.array_equal(got.values, want.values)
    for d in want.dims:
        assert np.array_equal(got[d].values, want[d].values)
    xr.testing.assert_identical(got, want)
    # one extension configuration dropped
    counts, cfg = ext
    with pytest.raises(AssertionError):
        xlayer.assemble_effective([base, (counts[:, 1:], cfg[1:])], chips, axes)
    # one configuration fed twice
    with pytest.raises(AssertionError):
        xlayer.assemble_effective([base, ext, (counts[:, :1], cfg[:1])], chips, axes)


def test_x5_pooled_f1_equals_aggregate_metrics_bitwise():
    rng = np.random.default_rng(5)
    summed = rng.integers(0, 50000, (3, 4, 5)).astype(np.int64)
    summed[0, 0] = 0  # a cell with no objects: NaN on both sides
    da = xlayer.counts_dataset(summed[None], ["only"], {"a": [1, 2, 3], "b": [0.1, 0.2, 0.3, 0.4]}).sum(
        "chip", skipna=False)
    for masked, name in ((True, "F1_masked"), (False, "F1_unmasked")):
        got = xlayer.pooled_f1(da, masked=masked)
        t = {k: summed[..., i] for i, k in enumerate(xlayer.COUNT_NAMES)}
        want = np.asarray(aggregate.METRICS[name](t), dtype=np.float64)
        assert got.dims == ("a", "b") and np.array_equal(got.values, want, equal_nan=True)
        assert got.values.tobytes() == want.tobytes()
    assert np.isnan(xlayer.pooled_f1(da).values[0, 0])
