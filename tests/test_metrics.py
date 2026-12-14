"""Synthetic tests E1-E14 (build-spec-week.md Section 11) plus extra cases. No data, no network."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import metrics as M  # noqa: E402
from fieldseg.aggregate import METRICS  # noqa: E402


def full(h=8, w=8):
    return np.ones((h, w), bool)


def grid(h, w, fill=0):
    return np.full((h, w), fill, dtype=np.int32)


def sc(P, ext, fid, **kw):
    kw.setdefault("frame_rule", False)
    return M.score_chip(P, ext, fid, **kw)


def mt(t, name):
    return float(METRICS[name](t))


def two_halves(n=8, a=2, b=5, split=None):
    split = n // 2 if split is None else split
    R = grid(n, n)
    R[:, :split] = a
    R[:, split:] = b
    return R


def test_E1_perfect():
    R = two_halves()
    P = two_halves(a=1, b=2)
    t = sc(P, full(), R)
    assert (t["TP"], t["FP_masked"], t["FP_unmasked"], t["FN"]) == (2, 0, 0, 0)
    assert mt(t, "F1_masked") == 1 and mt(t, "F1_unmasked") == 1
    assert mt(t, "OS") == 0 and mt(t, "US") == 0 and mt(t, "SQ") == 1
    assert t["bp_den_m_2"] == t["bp_num_m_2"] == t["br_den_2"] == t["br_num_2"] == 4
    assert mt(t, "BP_m_2") == mt(t, "BR_2") == mt(t, "BF_2") == 1
    assert mt(t, "BP_u_1") == mt(t, "BR_3") == 1
    assert mt(t, "count_ratio") == 1


def test_E1_bins_perfect_recall():
    # 32 px parcels are XS: recall 1 there
    t = sc(two_halves(a=1, b=2), full(), two_halves())
    assert t["n_XS"] == 2 and t["TP_XS"] == 2 and mt(t, "recall_XS") == 1


def test_E2_split_into_quadrants():
    R = grid(8, 8, 3)
    P = grid(8, 8)
    P[:4, :4], P[:4, 4:], P[4:, :4], P[4:, 4:] = 1, 2, 3, 4
    t = sc(P, full(), R)
    assert (t["TP"], t["FN"], t["FP_masked"], t["FP_unmasked"]) == (0, 1, 4, 4)
    assert mt(t, "OS") == pytest.approx(0.75) and mt(t, "US") == 0
    assert mt(t, "count_ratio") == 4


def test_E3_iou_exactly_half_no_match():
    R = two_halves(a=2, b=4)
    t = sc(grid(8, 8, 1), full(), R)
    assert (t["TP"], t["FN"], t["FP_masked"]) == (0, 2, 1)
    assert mt(t, "OS") == 0 and mt(t, "US") == pytest.approx(0.5)


def test_E4_phi_exactly_half_is_void():
    ext = np.zeros((8, 8), bool)
    ext[:, :4] = True
    R = grid(8, 8)
    R[:, :4] = 2
    t = sc(grid(8, 8, 1), ext, R)
    assert (t["TP"], t["FN"], t["FP_masked"], t["n_void"], t["FP_unmasked"]) == (0, 1, 0, 1, 1)
    assert mt(t, "US") == pytest.approx(0.5) and mt(t, "OS") == 0


def test_E5_mostly_outside_extent():
    ext = np.zeros((10, 10), bool)
    ext[:, :2] = True
    R = grid(10, 10)
    R[:, :2] = 7
    t = sc(grid(10, 10, 1), ext, R)
    assert (t["TP"], t["FN"], t["FP_masked"], t["n_void"], t["FP_unmasked"]) == (0, 1, 0, 1, 1)


def e6():
    R = grid(8, 8, 3)
    R[2:6, 2:6] = 9
    P = grid(8, 8)
    P[0:6, 2:6] = 1
    P[:, 0:2] = 2
    P[:, 6:8] = 3
    P[6:8, 2:6] = 4
    return P, R


def test_E6_frame_rule():
    P, R = e6()
    t = sc(P, full(), R, frame_rule=True)
    assert (t["TP"], t["FN"], t["FP_masked"], t["FP_unmasked"]) == (1, 0, 0, 0)
    assert (t["n_ref_frame_excl"], t["n_pred_frame_excl"]) == (1, 3)
    assert t["sum_iou_tp"] == pytest.approx(16 / 24)
    assert mt(t, "F1_masked") == 1
    t0 = sc(P, full(), R, frame_rule=False)
    assert (t0["TP"], t0["FN"], t0["FP_masked"]) == (1, 1, 3)
    assert mt(t0, "F1_masked") == pytest.approx(1 / 3)


def test_E7_boundary_tolerance_one_px_shift():
    R = two_halves(16, 2, 3)
    P = two_halves(16, 1, 2, split=9)
    t = sc(P, full(16, 16), R)
    assert t["bp_den_m_1"] == t["br_den_1"] == 14
    assert mt(t, "BP_m_1") == mt(t, "BR_1") == 1
    c0 = M.boundary_counts(P, full(16, 16), R, 0)
    assert c0["bp_num_m"] == 0 and c0["br_num"] == 0
    assert np.isnan(mt({"bp_num_m_1": 0, "bp_den_m_1": 0, "br_num_1": 0, "br_den_1": 14}, "BF_1"))
    bf0 = METRICS["BF_1"]({"bp_num_m_1": 0, "bp_den_m_1": 14, "br_num_1": 0, "br_den_1": 14})
    assert np.isnan(bf0)  # P + R == 0


def test_boundary_three_px_shift_vs_tolerance():
    R = two_halves(16, 2, 3)  # boundary at col 7
    P = two_halves(16, 1, 2, split=11)  # boundary at col 10, shift 3
    ext = full(16, 16)
    for d, expect in ((1, 0), (2, 0), (3, 1)):
        c = M.boundary_counts(P, ext, R, d)
        assert c["bp_num_m"] == c["bp_den_m"] * expect, d
        assert c["br_num"] == c["br_den"] * expect, d
    # two-px shift passes at d = 2 (<= 2.0) and fails at d = 1
    P2 = two_halves(16, 1, 2, split=10)
    assert M.boundary_counts(P2, ext, R, 2)["br_num"] == M.boundary_counts(P2, ext, R, 2)["br_den"]
    assert M.boundary_counts(P2, ext, R, 1)["br_num"] == 0


def test_E8_label_permutation_invariance():
    P, R = e6()
    P2 = P.copy()
    for a, b in ((1, 40), (2, 7), (3, 12), (4, 3)):
        P2[P == a] = b
    for fr in (True, False):
        assert sc(P, full(), R, frame_rule=fr) == sc(P2, full(), R, frame_rule=fr)


def test_E9_empty_reference():
    R = two_halves()
    with pytest.raises(M.EmptyReferenceError):
        M.score_chip(grid(8, 8, 1), np.zeros((8, 8), bool), R)
    with pytest.raises(M.EmptyReferenceError):
        M.score_chip(grid(8, 8, 1), np.zeros((8, 8), bool), grid(8, 8))


def test_E10_multipart_single_parcel():
    ext = np.zeros((8, 8), bool)
    ext[:, :3] = ext[:, 5:] = True
    R = np.where(ext, 4, 0).astype(np.int32)
    P = grid(8, 8, 2)
    P[:, :3] = 1
    t = sc(P, ext, R)
    assert t["n_XS"] + t["n_S"] == 1
    assert (t["TP"], t["FN"], t["FP_masked"]) == (0, 1, 2)
    assert t["os_num"] == 24 and t["os_den"] == 48 and t["us_den"] == 24  # p* = label 1
    assert mt(t, "OS") == pytest.approx(0.5) and mt(t, "US") == 0


def test_E11_size_bins():
    got = [M.size_bin(a) for a in (49, 50, 199, 200, 999, 1000)]
    assert got == [0, 1, 1, 2, 2, 3]
    assert M.SIZE_BIN_NAMES[got[0]] == "XS" and M.SIZE_BIN_NAMES[got[-1]] == "L"
    # through score_chip: one 1000-px parcel in a 40x40 chip
    R = grid(40, 40)
    R[:25, :40] = 5
    R[25:, :] = 6  # 600 px
    t = sc(R.copy(), full(40, 40), R)
    assert t["n_L"] == 1 and t["n_M"] == 1 and t["TP_L"] == 1 and t["TP_M"] == 1
    assert mt(t, "recall_L") == 1


def test_E12_empty_predicted_boundary():
    t = sc(grid(8, 8, 1), full(), two_halves())
    assert t["bp_den_m_2"] == 0 and np.isnan(mt(t, "BP_m_2"))
    assert t["br_den_2"] == 4 and mt(t, "BR_2") == 0
    assert np.isnan(mt(t, "BF_2"))


def test_E13_direction_split_and_merge():
    R = two_halves()
    ext = full()
    base = sc(two_halves(a=1, b=2), ext, R)
    split = two_halves(a=1, b=2)
    split[:4, :4] = 3  # one correct parcel split into two (16 / 16)
    ts = sc(split, ext, R)
    assert mt(ts, "OS") > mt(base, "OS")
    merged = sc(grid(8, 8, 1), ext, R)
    assert mt(merged, "US") > mt(base, "US")


def test_E14_counts_only():
    P6, R6 = e6()
    P2, R2 = grid(8, 8), grid(8, 8, 3)
    P2[:4, :4], P2[:4, 4:], P2[4:, :4], P2[4:, 4:] = 1, 2, 3, 4
    for P, R, fr in ((P6, R6, True), (P6, R6, False), (P2, R2, False)):
        full_t = sc(P, full(), R, frame_rule=fr)
        co = sc(P, full(), R, frame_rule=fr, counts_only=True)
        assert set(co) == set(M.COUNT_KEYS)
        assert all(co[k] == full_t[k] for k in co)


# ---------------------------------------------------------------- extra cases

def test_perfect_prediction_all_metrics_perfect():
    R = np.full((48, 48), 99, dtype=np.int32)  # frame ring = one parcel, excluded under the frame rule
    inner = np.kron(np.arange(2, 18).reshape(4, 4), np.ones((10, 10), int))  # 16 interior parcels
    R[4:44, 4:44] = inner
    ext = np.ones(R.shape, bool)
    P = R * 3
    for fr in (True, False):
        t = M.score_chip(P, ext, R, frame_rule=fr)
        for name, want in (("F1_masked", 1), ("F1_unmasked", 1), ("P_masked", 1), ("P_unmasked", 1),
                           ("R", 1), ("OS", 0), ("US", 0), ("SQ", 1), ("count_ratio", 1)):
            assert mt(t, name) == pytest.approx(want), name
        for d in M.D_TOL:
            for n in ("BP_m", "BP_u", "BR", "BF"):
                assert mt(t, f"{n}_{d}") == pytest.approx(1), (n, d)


def test_one_field_split_in_two():
    R = grid(8, 8, 3)
    R[:, 4:] = 4
    P = R.copy()
    P[:4, :4] = 9  # field 3 split 16/16
    t = sc(P, full(), R)
    assert t["TP"] == 1 and t["FN"] == 1 and t["FP_masked"] == 2


def test_two_fields_merged_into_one():
    t = sc(grid(8, 8, 1), full(), two_halves())
    assert (t["TP"], t["FN"], t["FP_masked"]) == (0, 2, 1)
    assert mt(t, "US") == pytest.approx(0.5)
    assert mt(t, "count_ratio") == pytest.approx(0.5)


def test_wholly_missed_field():
    R = two_halves()
    P = grid(8, 8, 1)
    P[:3, :] = 2  # horizontal strips: neither vertical half is matched
    t = sc(P, full(), R)
    assert t["FN"] == 2 and t["TP"] == 0 and mt(t, "R") == 0 and mt(t, "recall_XS") == 0


def test_prediction_entirely_outside_scoring_area():
    ext = np.zeros((8, 8), bool)
    ext[:4, :] = True
    R = np.where(ext, 6, 0).astype(np.int32)
    P = grid(8, 8, 1)
    P[:4, :] = 2
    P[4:, :] = 1
    P[:4, :] = 2  # matches parcel; add a segment fully outside
    P[7, :] = 3  # 8 px, entirely outside extent
    t = sc(P, ext, R)
    assert t["TP"] == 1 and t["FP_masked"] == 0 and t["n_void"] == 2 and t["FP_unmasked"] == 2
    assert mt(t, "F1_masked") == 1 and mt(t, "F1_unmasked") == pytest.approx(0.5)


def test_pred_unclipped_in_matching():
    # p extends far outside the extent: IoU uses the whole segment
    ext = np.zeros((8, 8), bool)
    ext[:2, :] = True
    R = np.where(ext, 6, 0).astype(np.int32)  # 16 px
    t = sc(grid(8, 8, 1), ext, R)  # |p| = 64, IoU 0.25
    assert t["TP"] == 0 and t["FN"] == 1


def test_matched_frame_touching_p_to_inner_r_is_tp_only_when_r_inner():
    P, R = e6()
    t = sc(P, full(), R)
    assert t["TP"] == 1 and t["n_pred_total"] == 4


def test_uniqueness_ok_with_many_parcels():
    rng = np.random.default_rng(1)
    R = rng.integers(2, 9, size=(32, 32)).astype(np.int32)
    P = rng.integers(1, 5, size=(32, 32)).astype(np.int32)
    t = M.score_chip(P, full(32, 32), R)  # asserts uniqueness internally
    assert t["TP"] + t["FN"] + t["n_ref_frame_excl"] == len(np.unique(R))


def test_empty_pred_boundary_helpers():
    assert not M.boundary_raster(np.ones((4, 4), int)).any()
    L = np.array([[1, 2], [1, 2]])
    assert M.boundary_raster(L).tolist() == [[True, False], [True, False]]
    assert set(M.TUPLE_KEYS) >= {"TP", "bp_num_m_2", "br_den_3", "n_XS", "TP_L"}


# ------------------------------------------- review findings (mutation survivors m03, m08, m11, m17, m18, m19)

def test_frame_rule_right_edge_only_reference_parcel():
    """Mirror of E6 on the right edge: a parcel touching only column W-1 is frame-touching (m03)."""
    R = grid(8, 8, 3)
    R[2:6, 5:8] = 9  # touches the right column only
    P = grid(8, 8, 2)
    P[2:6, 5:8] = 1
    t = sc(P, full(), R, frame_rule=True)
    assert t["n_ref_frame_excl"] == 2  # parcel 9 and the background ring 3
    assert (t["TP"], t["FN"], t["FP_masked"], t["FP_unmasked"]) == (0, 0, 0, 0)
    t0 = sc(P, full(), R, frame_rule=False)
    assert (t0["TP"], t0["n_ref_frame_excl"]) == (2, 0)


def test_frame_rule_right_edge_only_predicted_segment():
    R = grid(8, 8, 3)
    R[1:7, 1:7] = 9  # interior parcel, touches no edge
    P = grid(8, 8, 2)
    P[1:7, 1:7] = 1
    P[2:5, 7] = 4  # 3 px, touches the right column only, matches nothing
    t = sc(P, full(), R, frame_rule=True)
    assert (t["TP"], t["FN"], t["FP_masked"], t["FP_unmasked"]) == (1, 0, 0, 0)
    assert (t["n_ref_frame_excl"], t["n_pred_frame_excl"]) == (1, 1)
    t0 = sc(P, full(), R, frame_rule=False)
    assert (t0["FP_masked"], t0["n_pred_frame_excl"]) == (1, 0)


def test_count_ratio_and_n_void_separate_masked_from_unmasked():
    """FP_masked > 0 and n_void > 0 on one chip (m11, m17)."""
    ext = np.zeros((8, 8), bool)
    ext[:6, :] = True
    R = np.zeros((8, 8), np.int32)
    R[:6, :4], R[:6, 4:] = 6, 7
    P = grid(8, 8, 1)  # rows 6-7 label 1: wholly outside the extent -> void
    P[:6, :4] = 2  # matches parcel 6
    P[:6, 4:6] = 3  # 12 of 24 px: IoU = 12/24 = 0.5, not a match
    P[:6, 6:8] = 4
    t = sc(P, ext, R)
    assert (t["TP"], t["FN"], t["FP_masked"], t["n_void"], t["FP_unmasked"]) == (1, 1, 2, 1, 3)
    assert mt(t, "count_ratio") == pytest.approx(3 / 2)  # uses FP_masked; FP_unmasked would give 2


def test_sq_uses_unclipped_predicted_area():
    """A TP segment reaching outside the extent: IoU uses the whole segment (m19)."""
    ext = np.zeros((8, 8), bool)
    ext[:4, :] = True
    R = np.where(ext, 6, 0).astype(np.int32)  # 32 px
    P = grid(8, 8, 2)
    P[:6, :] = 1  # 48 px: IoU 32/48
    t = sc(P, ext, R)
    assert t["TP"] == 1
    assert t["sum_iou_tp"] == pytest.approx(32 / 48)
    assert mt(t, "SQ") == pytest.approx(2 / 3)


def test_boundary_domain_edge_and_unmasked_numerator():
    """Extent = columns 8-15. P boundary at column 5 is exactly d = 3 px from the extent (inside the
    masked domain, <= d); at column 4 it is 4 px away (outside the domain) but 3 px from R's boundary
    pixel at column 7, so BP_u counts it (m08, m18)."""
    ext = np.zeros((16, 16), bool)
    ext[:, 8:] = True
    R = np.where(ext, 5, 0).astype(np.int32)
    P = grid(16, 16, 3)
    P[:, :5] = 1
    P[:, 5] = 2  # boundary pixels at columns 4 and 5 (right neighbour differs)
    c = M.boundary_counts(P, ext, R, 3)
    assert (c["bp_den_u"], c["bp_num_u"]) == (20, 20)  # rows 3..12 x two columns
    assert (c["bp_den_m"], c["bp_num_m"]) == (10, 10)  # column 5 only: dom_dist 3 <= d
    t = sc(P, ext, R)
    assert (t["bp_den_u_3"], t["bp_num_u_3"], t["bp_den_m_3"], t["bp_num_m_3"]) == (20, 20, 10, 10)


# ----------------------------------------------------------------------------- build-spec-full EVAL: E15-E18
def syn0001():
    """SYN_0001 (build-spec-full.md 14.7): 256 x 256, extent rows/cols 64-191, refs 11-14."""
    fid = np.zeros((256, 256), np.int32)
    fid[64:128, 64:128], fid[64:128, 128:192] = 11, 12
    fid[128:192, 64:128], fid[128:192, 128:192] = 13, 14
    ext = np.zeros((256, 256), bool)
    ext[64:192, 64:192] = True
    P = np.ones((256, 256), np.int32)
    P[64:128, 64:128] = 2
    P[64:128, 128:160] = 3
    P[64:128, 160:192] = 4
    P[128:192, 64:192] = 5
    return P, ext, fid


def test_E15_object_tables_syn0001():
    P, ext, fid = syn0001()
    refs, preds = M.object_tables(P, ext, fid)
    r = {x["field_id"]: x for x in refs}
    assert [x["field_id"] for x in refs] == [11, 12, 13, 14]
    assert r[11]["status"] == "TP" and r[11]["iou_best"] == 1.0 and r[11]["os_r"] == 0 and r[11]["us_r"] == 0
    assert r[11]["best_pred"] == 2
    assert r[12]["status"] == "FN" and r[12]["best_pred"] == 3
    assert r[12]["os_r"] == 0.5 and r[12]["us_r"] == 0
    for f in (13, 14):
        assert r[f]["status"] == "FN" and r[f]["best_pred"] == 5
        assert r[f]["os_r"] == 0 and r[f]["us_r"] == 0.5
    assert all(x["area_px"] == 4096 and x["size_bin"] == "L" and not x["touches_frame"]
               and not x["multipart"] for x in refs)
    p = {x["label"]: x for x in preds}
    assert p[1]["status"] == "frame" and p[1]["touches_frame"]
    assert p[2]["status"] == "TP" and p[2]["matched_ref"] == 11 and p[2]["iou"] == 1.0
    assert [p[k]["status"] for k in (3, 4, 5)] == ["FP", "FP", "FP"]
    assert p[3]["matched_ref"] is None and p[3]["iou"] is None
    assert [p[k]["best_for_refs"] for k in (1, 2, 3, 4, 5)] == [0, 1, 1, 0, 2]
    assert p[5]["under_seg"] is True and not p[3]["under_seg"] and not p[2]["under_seg"]
    assert p[5]["area_px"] == 8192

    t = M.score_chip(P, ext, fid)
    assert (t["TP"], t["FP_masked"], t["FP_unmasked"], t["FN"]) == (1, 3, 3, 3)
    assert mt(t, "F1_masked") == pytest.approx(0.25)
    assert t["os_num"] == 14336 and t["os_den"] == 16384 and t["us_den"] == 22528
    assert mt(t, "OS") == pytest.approx(0.125) and mt(t, "US") == pytest.approx(4 / 11)
    assert mt(t, "count_ratio") == 1 and t["n_pred_total"] == 5 and t["n_pred_frame_excl"] == 1


def test_E16_unweighted_os_us():
    P, ext, fid = syn0001()
    t = M.score_chip(P, ext, fid)
    assert t["sum_os_r"] == pytest.approx(0.5) and t["sum_us_r"] == pytest.approx(1.0)
    assert t["TP"] + t["FN"] == 4
    assert mt(t, "OS_unweighted") == pytest.approx(0.125)
    assert mt(t, "US_unweighted") == pytest.approx(0.25)


def test_object_tables_agree_with_score_chip_on_random_chips():
    rng = np.random.default_rng(7)
    for _ in range(6):
        fid = np.kron(rng.integers(1, 6, (6, 7)), np.ones((6, 6), int)).astype(np.int32)
        ext = rng.random(fid.shape) > 0.2
        P = np.kron(rng.integers(1, 9, (5, 6)), np.ones((8, 7), int))[:36, :42].astype(np.int32)
        for fr in (True, False):
            refs, preds = M.object_tables(P, ext, fid, frame_rule=fr)
            t = M.score_chip(P, ext, fid, frame_rule=fr)
            assert sum(x["status"] == "TP" for x in refs) == t["TP"] == sum(x["status"] == "TP" for x in preds)
            assert sum(x["status"] == "FN" for x in refs) == t["FN"]
            assert sum(x["status"] == "FP" for x in preds) == t["FP_masked"]
            assert sum(x["status"] == "void" for x in preds) == t["n_void"]
            assert sum(x["status"] == "frame" for x in refs) == t["n_ref_frame_excl"]
            assert sum(x["status"] == "frame" and x["matched_ref"] is None for x in preds) == t["n_pred_frame_excl"]
            sc_ = [x for x in refs if x["os_r"] is not None]
            assert sum(x["os_r"] for x in sc_) == pytest.approx(t["sum_os_r"])
            assert sum(x["us_r"] for x in sc_) == pytest.approx(t["sum_us_r"])
            assert sum(x["best_for_refs"] for x in preds) == len(sc_)


def test_object_tables_multipart_flag_and_empty():
    ext = np.zeros((8, 8), bool)
    ext[:, :3] = ext[:, 5:] = True
    R = np.where(ext, 4, 0).astype(np.int32)
    P = grid(8, 8, 2)
    P[:, :3] = 1
    refs, _ = M.object_tables(P, ext, R, frame_rule=False)
    assert refs[0]["multipart"] is True and refs[0]["best_pred"] == 1
    with pytest.raises(M.EmptyReferenceError):
        M.object_tables(P, np.zeros((8, 8), bool), R)


def test_E17_split_multipart():
    ext = np.zeros((8, 8), bool)
    ext[:, :3] = ext[:, 5:] = True
    R = np.where(ext, 4, 0).astype(np.int32)
    P = grid(8, 8, 2)
    P[:, :3] = 1
    t = sc(P, ext, R)
    assert (t["TP"], t["FN"], t["FP_masked"]) == (0, 1, 2)
    S = M.split_multipart(R, ext)
    assert S.dtype == np.int32
    assert set(np.unique(S)) == {0, 1, 2} and (S[:, :3] == 1).all() and (S[:, 5:] == 2).all()
    assert (S[~ext] == 0).all()
    t2 = sc(P, ext, S)
    assert (t2["TP"], t2["FN"], t2["FP_masked"]) == (2, 0, 0)
    assert t2["sum_iou_tp"] == pytest.approx(1.0 + 24 / 40)


def test_split_multipart_order_and_connectivity():
    R = np.zeros((6, 6), np.int32)
    R[0, 0] = 9
    R[1, 1] = 9            # diagonal: 4-connectivity makes it a separate component
    R[4:, 4:] = 2
    ext = np.ones((6, 6), bool)
    ext[5, 0] = False
    S = M.split_multipart(R, ext)
    # IDs ascending: original 2 first (one component) -> 1; original 9 -> components 2 and 3 in raster order
    assert S[4, 4] == 1 and S[0, 0] == 2 and S[1, 1] == 3
    assert M.split_multipart(np.zeros((3, 3), int), np.ones((3, 3), bool)).max() == 0


def test_E18_score_empty():
    P = np.ones((10, 10), np.int32)
    P[3:7, 3:7] = 2
    assert M.score_empty(P) == {"FP_unmasked_empty": 1, "n_pred_empty": 2}
    assert M.score_empty(np.ones((4, 4), np.int32)) == {"FP_unmasked_empty": 0, "n_pred_empty": 1}
