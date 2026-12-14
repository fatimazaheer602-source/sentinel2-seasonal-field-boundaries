"""io.py: chip loading, scaling guard, mask guards, field enumeration, alignment."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import io as fio  # noqa: E402
from conftest import X0, Y0, good_mask_raw  # noqa: E402

# ============================================================================ chips


def test_axis_order_and_band_order(tmp_path, make_nc):
    def edit(b2, b3, b4, b8):
        b4[2, 5, 7] = 1234.0

    chip = fio.load_chip(make_nc(tmp_path / "AT_1_S2_10m_256.nc", edit=edit))
    assert chip.file_id == "AT_1"
    assert chip.refl.shape == (6, 4, 256, 256) and chip.refl.dtype == np.float32
    assert chip.refl[2, 2, 5, 7] == 1234.0  # time 2, band B4 (index 2), row 5, col 7
    assert chip.refl[2, 0, 5, 7] == 500.0  # B2
    assert chip.refl[2, 3, 5, 7] == 3000.0  # B8
    assert chip.x[1] - chip.x[0] == 10.0 and chip.y[1] - chip.y[0] == -10.0
    assert chip.crs_wkt.startswith("PROJCS")


def test_crs_attribute_may_be_named_crs_wkt(tmp_path, make_nc):
    # FR_35945 (a valid val chip) stores the CRS under "crs_wkt", not "spatial_ref"
    chip = fio.load_chip(make_nc(tmp_path / "FR_35945_S2_10m_256.nc", crs_attr="crs_wkt"))
    assert chip.file_id == "FR_35945" and chip.crs_wkt.startswith("PROJCS")


def test_missing_crs_attribute_raises(tmp_path, make_nc):
    with pytest.raises(fio.ChipIntegrityError):
        fio.load_chip(make_nc(tmp_path / "a.nc", crs_attr=None))


def test_dates_and_offsets():
    assert fio.TIME_OFFSETS == (0, 31, 61, 92, 122, 153)
    start = fio.DATES[0]
    assert [(d - start).days for d in fio.DATES] == list(fio.TIME_OFFSETS)
    assert fio.BANDS == ("B2", "B3", "B4", "B8")


def test_wrong_time_axis_raises(tmp_path, make_nc):
    with pytest.raises(fio.ChipIntegrityError):
        fio.load_chip(make_nc(tmp_path / "a.nc", time_vals=(0, 31, 61, 92, 122, 154)))


def test_wrong_grid_direction_raises(tmp_path, make_nc):
    import h5py

    p = make_nc(tmp_path / "a.nc")
    with h5py.File(p, "r+") as f:
        f["y"][:] = f["y"][:][::-1]
    with pytest.raises(fio.ChipIntegrityError):
        fio.load_chip(p)


def test_zero_in_b8_is_invalid_and_ndvi_nan(tmp_path, make_nc):
    def edit(b2, b3, b4, b8):
        b8[1, 10, 10] = 0.0

    chip = fio.load_chip(make_nc(tmp_path / "a.nc", edit=edit))
    valid = fio.valid_pixels(chip)
    assert valid.shape == (6, 256, 256)
    assert not valid[1, 10, 10] and valid[1, 10, 11] and valid[0, 10, 10]
    nd = fio.ndvi(chip)
    assert np.isnan(nd[1, 10, 10]) and np.isfinite(nd[1, 10, 11])
    assert chip.refl[1, 3, 10, 10] == 0.0  # never filled or altered


def test_nonpositive_sum_and_nan_are_invalid(tmp_path, make_nc):
    def edit(b2, b3, b4, b8):
        b4[0, 0, 0] = 5.0
        b8[0, 0, 0] = -5.0  # B4 + B8 == 0
        b2[0, 0, 1] = np.nan

    chip = fio.load_chip(make_nc(tmp_path / "a.nc", edit=edit))
    valid = fio.valid_pixels(chip)
    assert not valid[0, 0, 0] and not valid[0, 0, 1] and valid[0, 0, 2]


def test_ndvi_matches_closed_form(tmp_path, make_nc):
    chip = fio.load_chip(make_nc(tmp_path / "a.nc", red=1000.0, nir=3000.0))
    nd = fio.ndvi(chip)
    assert nd.dtype == np.float32
    assert np.allclose(nd, (3000.0 - 1000.0) / (3000.0 + 1000.0))  # 0.5, scale-free


def test_shipped_ndvi_nan_stays_nan(tmp_path, make_nc):
    import h5py

    p = make_nc(tmp_path / "a.nc")
    with h5py.File(p, "r+") as f:
        f["NDVI"][3, 4, 5] = np.nan
    chip = fio.load_chip(p)
    assert np.isnan(chip.ndvi_shipped[3, 4, 5])
    assert np.isfinite(fio.ndvi(chip)[3, 4, 5])  # the recomputed one is the project's NDVI


def test_swapped_b4_b8_trips_c4(tmp_path, make_nc):
    with pytest.raises(fio.ChipIntegrityError, match="band order"):
        fio.load_chip(make_nc(tmp_path / "a.nc", swap=True))


def test_reflectance_scaling_guard(tmp_path, make_nc):
    chip = fio.load_chip(make_nc(tmp_path / "a.nc"))
    refl01 = fio.reflectance(chip)
    assert refl01.dtype == np.float32
    assert np.allclose(refl01, chip.refl / 10000.0)
    assert refl01.max() < 1.0 < chip.refl.max()  # stored scale is x10000; never mixed raw with NDVI
    # frozen dataclass: the stored array is not rescaled in place by reflectance()
    assert chip.refl[0, 3, 0, 0] == 3000.0


# ============================================================================ masks


def write_good(tmp_path, make_tif, ids=(3, 7), name="AT_1_S2label_10m_256.tif"):
    return make_tif(tmp_path / name, good_mask_raw(ids))


def test_good_mask_loads(tmp_path, make_tif):
    m = fio.load_mask(write_good(tmp_path, make_tif))
    assert m.file_id == "AT_1"
    assert m.extent.dtype == bool and m.boundary.dtype == bool
    assert m.distance.dtype == np.float32 and m.field_id.dtype == np.int32
    assert m.warnings == ()
    assert m.pixel_scale == (10.0, 10.0)
    assert m.tiepoint == (X0 - 5.0, Y0 + 5.0)
    assert (m.field_id[~m.extent] == 0).all()  # -10000 background becomes 0


def test_empty_mask(tmp_path, make_tif):
    p = make_tif(tmp_path / "AT_2_S2label_10m_256.tif", np.zeros((256, 256, 4), np.float32), tags=False)
    m = fio.load_mask(p)
    assert fio.is_empty(m)
    assert len(fio.field_ids(m)) == 0 and fio.field_table(m) == []
    assert not m.field_id.any()  # band-3 zeros do not become a field


def test_empty_mask_with_minus_10000_background_is_not_a_field(tmp_path, make_tif):
    raw = np.zeros((256, 256, 4), np.float32)
    raw[..., 3] = -10000.0
    with pytest.raises(fio.MaskIntegrityError) as e:  # empty tiles must be all 0.0 (M3), not -10000
        fio.load_mask(make_tif(tmp_path / "AT_2_S2label_10m_256.tif", raw))
    assert e.value.code == "M3"


def test_nonempty_background_minus_10000_is_handled(tmp_path, make_tif):
    raw = good_mask_raw()
    assert (raw[..., 3] == -10000.0).any()
    m = fio.load_mask(make_tif(tmp_path / "a.tif", raw))
    assert list(fio.field_ids(m)) == [3, 7]


def test_noncontiguous_ids_enumerate_exactly(tmp_path, make_tif):
    m = fio.load_mask(write_good(tmp_path, make_tif, ids=(3, 7, 12)))
    assert list(fio.field_ids(m)) == [3, 7, 12]
    assert [f.fid for f in fio.field_table(m)] == [3, 7, 12]


def test_two_ids_in_one_extent_blob_are_two_fields(tmp_path, make_tif):
    m = fio.load_mask(write_good(tmp_path, make_tif, ids=(3, 7)))
    # the two rectangles touch, so the extent is one connected blob
    assert fio._count_components(m.extent, 4) == 1
    assert len(fio.field_ids(m)) == 2


def test_two_piece_id_is_one_field_with_two_components(tmp_path, make_tif):
    raw = good_mask_raw((3,))
    raw[150:160, 150:160, 0] = 1.0
    raw[150:160, 150:160, 3] = 3.0
    raw[150:160, 150:160, 2] = 0.5
    m = fio.load_mask(make_tif(tmp_path / "a.tif", raw))
    table = fio.field_table(m)
    assert len(table) == 1
    assert table[0].n_components_8 == 2 and table[0].n_components_4 == 2


def test_diagonal_pieces_differ_between_4_and_8(tmp_path, make_tif):
    raw = good_mask_raw((3,))
    raw[100, 100, :] = [1.0, 0.0, 0.5, 3.0]
    raw[101, 101, :] = [1.0, 0.0, 0.5, 3.0]
    info = fio.field_table(fio.load_mask(make_tif(tmp_path / "a.tif", raw)))[0]
    assert info.n_components_4 == 3 and info.n_components_8 == 2


def test_touches_frame_and_n_core(tmp_path, make_tif):
    raw = good_mask_raw((3, 7))
    raw[0:10, 0:10, 0] = 1.0  # a field in the corner
    raw[0:10, 0:10, 3] = 9.0
    raw[0:10, 0:10, 2] = 0.5
    raw[5, 5, 1] = 1.0  # a boundary pixel inside the corner field
    m = fio.load_mask(make_tif(tmp_path / "a.tif", raw))
    by_id = {f.fid: f for f in fio.field_table(m)}
    assert by_id[9].touches_frame and not by_id[3].touches_frame
    for info in by_id.values():
        region = m.field_id == info.fid
        assert info.n_pixels == region.sum()
        assert info.n_core == (region & ~m.boundary).sum() < info.n_pixels


@pytest.mark.parametrize("mutate,code", [
    (lambda r: r.__setitem__((50, 50, 0), 0.5), "M2"),
    (lambda r: r.__setitem__((50, 50, 3), 2.5), "M5"),
    (lambda r: r.__setitem__((50, 50, 3), 1.0), "M5"),
    (lambda r: r.__setitem__((200, 200, 3), 5.0), "M4"),  # instance pixel outside the extent
    (lambda r: r.__setitem__((200, 200, 2), 0.3), "M6"),  # distance nonzero outside the extent
    (lambda r: r.__setitem__((50, 50, 2), 1.5), "M6"),  # distance out of range
])
def test_guard_fires_on_its_own_violation(tmp_path, make_tif, mutate, code):
    raw = good_mask_raw()
    mutate(raw)
    with pytest.raises(fio.MaskIntegrityError) as e:
        fio.load_mask(make_tif(tmp_path / "a.tif", raw))
    assert e.value.code == code


def test_m3_empty_mask_with_nonzero_distance(tmp_path, make_tif):
    raw = np.zeros((256, 256, 4), np.float32)
    raw[5, 5, 2] = 0.4
    with pytest.raises(fio.MaskIntegrityError) as e:
        fio.load_mask(make_tif(tmp_path / "a.tif", raw))
    assert e.value.code == "M3"


def test_m4_swapped_bands_message(tmp_path, make_tif):
    raw = good_mask_raw()
    raw[..., [0, 1]] = raw[..., [1, 0]]
    with pytest.raises(fio.MaskIntegrityError, match="bands 0 and 1 appear swapped") as e:
        fio.load_mask(make_tif(tmp_path / "a.tif", raw))
    assert e.value.code == "M4"


def test_m6_binary_distance(tmp_path, make_tif):
    raw = good_mask_raw()
    raw[..., 2] = raw[..., 0]  # binary band 2
    with pytest.raises(fio.MaskIntegrityError) as e:
        fio.load_mask(make_tif(tmp_path / "a.tif", raw))
    assert e.value.code == "M6"


def test_m1_shape_and_dtype(tmp_path, make_tif):
    with pytest.raises(fio.MaskIntegrityError) as e:
        fio.load_mask(make_tif(tmp_path / "a.tif", good_mask_raw().astype(np.float64)))
    assert e.value.code == "M1"
    with pytest.raises(fio.MaskIntegrityError):
        fio.load_mask(make_tif(tmp_path / "b.tif", good_mask_raw()[:, :200]))


def test_m7_is_a_warning_not_an_error(tmp_path, make_tif):
    raw = good_mask_raw()
    ext = raw[..., 0] == 1.0
    raw[..., 1] = (ext & ~fio_erode(ext)).astype(np.float32)  # ring entirely inside the extent
    m = fio.load_mask(make_tif(tmp_path / "a.tif", raw))
    assert len(m.warnings) == 1 and m.warnings[0].startswith("M7")


def fio_erode(b):
    p = np.pad(b, 1)
    return b & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]


def test_missing_geotags_on_nonempty_mask(tmp_path, make_tif):
    with pytest.raises(fio.MaskIntegrityError) as e:
        fio.load_mask(make_tif(tmp_path / "a.tif", good_mask_raw(), tags=False))
    assert e.value.code == "GEO"


# ---- alignment


def test_alignment_passes_at_plus5(tmp_path, make_nc, make_tif):
    chip = fio.load_chip(make_nc(tmp_path / "AT_1_S2_10m_256.nc"))
    fio.check_alignment(chip, fio.load_mask(write_good(tmp_path, make_tif)))


def test_alignment_fails_at_plus15_and_bad_scale(tmp_path, make_nc, make_tif):
    chip = fio.load_chip(make_nc(tmp_path / "AT_1_S2_10m_256.nc"))
    shifted = make_tif(tmp_path / "s.tif", good_mask_raw(), ulx=X0 - 15.0)
    with pytest.raises(fio.AlignmentError):
        fio.check_alignment(chip, fio.load_mask(shifted))
    shifted_y = make_tif(tmp_path / "t.tif", good_mask_raw(), uly=Y0 + 15.0)
    with pytest.raises(fio.AlignmentError):
        fio.check_alignment(chip, fio.load_mask(shifted_y))
    scaled = make_tif(tmp_path / "u.tif", good_mask_raw(), scale=(20.0, 20.0))
    with pytest.raises(fio.AlignmentError):
        fio.check_alignment(chip, fio.load_mask(scaled))
