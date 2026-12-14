"""Synthetic-only tests for scripts/phase0_separability.py (spec B9). No real data, no network."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import phase0_separability as ps  # noqa: E402
from fieldseg import io as fio  # noqa: E402

H = 256


# ----------------------------------------------------------------------------- split halves
def test_split_halves_sizes_and_determinism():
    rows, cols = np.nonzero(np.ones((10, 3), bool))
    a1, a2 = ps.split_halves(rows, cols)
    b1, b2 = ps.split_halves(rows, cols)
    assert len(a1) == len(a2) == int(np.floor(0.4 * 30))
    assert np.array_equal(a1, b1) and np.array_equal(a2, b2)
    assert not set(a1) & set(a2)


def test_horizontal_strip_splits_left_right():
    rows, cols = np.nonzero(np.ones((3, 30), bool))
    i1, i2 = ps.split_halves(rows, cols)
    assert cols[i1].max() < cols[i2].min()
    assert cols[i1].max() <= 11 and cols[i2].min() >= 18


def test_square_uses_axis_0_1():
    rows, cols = np.nonzero(np.ones((8, 8), bool))
    i1, i2 = ps.split_halves(rows, cols)
    assert cols[i1].max() < cols[i2].min()  # axis (0, 1): left vs right


def test_n20_gives_8_and_8():
    rows, cols = np.nonzero(np.ones((4, 5), bool))
    i1, i2 = ps.split_halves(rows, cols)
    assert (len(i1), len(i2)) == (8, 8)


# ----------------------------------------------------------------------------- adjacency
def raster(*rects):
    a = np.zeros((H, H), np.int32)
    for fid, r0, r1, c0, c1 in rects:
        a[r0:r1, c0:c1] = fid
    return a


def test_touching_rectangles():
    adj = ps.adjacency(raster((2, 10, 30, 10, 30), (3, 10, 30, 30, 50)))
    assert adj[(2, 3)][1] == "touching" and adj[(2, 3)][0] >= 5


@pytest.mark.parametrize("gap,expected", [(1, "near"), (2, "near"), (3, None)])
def test_background_gap(gap, expected):
    adj = ps.adjacency(raster((2, 10, 30, 10, 30), (3, 10, 30, 30 + gap, 50 + gap)))
    if expected is None:
        assert (2, 3) not in adj
    else:
        assert adj[(2, 3)][1] == expected


def test_corner_contact_is_below_threshold_with_a_gap():
    # exact corner touch: the literal B3 rule gives contact == 5 (see deviations); a 1-px diagonal gap gives less
    adj = ps.adjacency(raster((2, 10, 20, 10, 20), (3, 21, 31, 21, 31)))
    assert (2, 3) not in adj


def test_exact_corner_touch_literal_rule():
    # DEVIATION: the spec lists a diagonal corner as "not adjacent, since contact < 5". Implemented literally,
    # B3 gives contact == 5 for two 10x10 squares meeting at one corner pixel pair, so the pair is kept as `near`.
    a = ps.adjacency(raster((2, 10, 20, 10, 20), (3, 20, 30, 20, 30)))
    assert a == {(2, 3): (5, "near")}


def test_third_id_blocks_adjacency():
    adj = ps.adjacency(raster((2, 10, 30, 10, 30), (4, 10, 30, 31, 33), (3, 10, 30, 34, 54)))
    assert (2, 3) not in adj and (2, 4) in adj and (3, 4) in adj


def test_multipart_and_small_fields_dropped_but_still_block():
    ndvi = np.full((6, H, H), 0.5); refl = np.full((6, 4, H, H), 1000.0)
    fid = raster((2, 10, 30, 10, 30), (4, 10, 28, 31, 33), (3, 10, 30, 34, 54))   # id 4: 18 x 2 = 36 px
    fid[10:19, 31:33] = 4; fid[19:28, 31:33] = 0                                   # shrink id 4 to 18 px
    fid[100:110, 100:110] = 5; fid[100:110, 120:130] = 5                           # multipart id 5
    fields, pairs = ps.process_chip_arrays("X", ndvi, refl, np.ones((H, H), bool), fid, np.zeros((H, H), bool))
    byid = {r["fid"]: r for r in fields}
    assert byid[5]["n8"] == 2 and byid[4]["n_whole"] == 18 and byid[4]["feat"] is None
    pk = {(p["f"], p["g"]) for p in pairs}
    assert (2, 3) not in pk                                                        # field 4 sits between them
    F, P = ps.build_tables([("X", fields, pairs)], np.full(4, 1000.0), np.full(4, 70.0))
    qual = (F["n8"] == 1) & (F["n_whole"] >= 20)
    assert 4 not in F["fid"][qual] and 5 not in F["fid"][qual]
    assert len(ps.variant(F, P, qual)["p_chip"]) == 0                               # no qualifying pair remains


# ----------------------------------------------------------------------------- known answers
def synth_chip(rng, offsets, noise=0.05, date_shift=None, ndates_signal=None):
    """Strip of fields 22 wide x 100 tall, 2-px gaps. offsets[i] = trajectory (6,) of field i."""
    fid = np.zeros((H, H), np.int32)
    ndvi = np.zeros((6, H, H)); 
    for i, tr in enumerate(offsets):
        c0 = 2 + i * 24
        fid[50:150, c0:c0 + 22] = i + 2
        ndvi[:, 50:150, c0:c0 + 22] = np.asarray(tr)[:, None, None]
    ndvi = ndvi + rng.normal(0, noise, ndvi.shape)
    refl = 1000.0 + rng.normal(0, 50, (6, 4, H, H))
    return fid, ndvi, refl


def run(offsets_fn, n_chips=50, seed=1, noise=0.05):
    rng = np.random.default_rng(seed)
    res = []
    for c in range(n_chips):
        fid, ndvi, refl = synth_chip(rng, offsets_fn(c), noise)
        f, p = ps.process_chip_arrays(f"C{c}", ndvi, refl, np.ones((H, H), bool), fid, np.zeros((H, H), bool))
        res.append((f"C{c}", f, p))
    F, P = ps.build_tables(res, np.full(4, 1000.0), np.full(4, 70.0))
    q = (F["n8"] == 1) & (F["n_whole"] >= 20)
    V = ps.variant(F, P, q)
    pt, tau = ps.stats(V, np.ones(n_chips, int), want_auc=True)
    return V, pt, tau


FLAT = np.full(6, 0.5)


def test_identical_trajectories_are_inseparable():
    V, pt, _ = run(lambda c: [FLAT] * 10)
    assert len(V["p_chip"]) == 450 or len(V["p_chip"]) == 50 * 9
    assert 0.02 <= pt["Sep/all/NDVI6"] <= 0.09
    assert 0.35 <= pt["AUC/NDVI6"] <= 0.65


def test_offset_trajectories_are_separable():
    V, pt, _ = run(lambda c: [FLAT + 0.3 * (i % 2) for i in range(10)])
    assert pt["Sep/all/NDVI6"] > 0.95
    assert abs(pt["Sep/all/dShape"]) < 0.02        # constant offset: averaging is enough


def test_single_date_difference_can_beat_six_dates():
    k = 0.4 * 2200
    delta = 2 * 0.05 / np.sqrt(k)                   # 2x the per-date noise sd of a half-mean
    def offs(c):
        out = []
        for i in range(10):
            tr = FLAT.copy(); tr[3] += delta * (i % 2); out.append(tr)
        return out
    V, pt, _ = run(offs)
    assert pt["Sep/all/NDVI1_3"] > pt["Sep/all/NDVI6"]
    assert pt["Sep/all/dT"] < 0


# ----------------------------------------------------------------------------- bootstrap
def toy_variant(n_chips, pairs_per_chip, rng):
    nF = n_chips * 2
    f_chip = np.repeat(np.arange(n_chips), 2)
    w = np.abs(rng.normal(0, 1, (nF, ps.ND)))
    p_chip = np.repeat(np.arange(n_chips), pairs_per_chip)
    nP = len(p_chip)
    V = dict(f_chip=f_chip, f_bin=np.full(nF, 2), w=w, f_frame=np.zeros(nF, bool), f_orig=np.arange(nF), p_orig=np.arange(nP),
             p_chip=p_chip, p_f=2 * p_chip, p_g=2 * p_chip + 1, p_bin=np.full(nP, 2), p_gap=np.zeros(nP, int),
             p_frame=np.zeros(nP, bool), b=np.abs(rng.normal(0.5, 1, (nP, ps.ND))), bfull=np.zeros((nP, ps.ND)))
    V["groups"] = {"all": np.ones(nP, bool)}
    V["fallback_all"] = True
    V["null_counts"] = [0, 0, nF]
    return V


def test_bootstrap_resamples_chips_and_is_seeded():
    rng = np.random.default_rng(0)
    V = toy_variant(10, 1, rng)
    big = np.zeros(1000, int)                       # one chip carrying 1000 pairs
    V["p_chip"] = np.concatenate([V["p_chip"], big]); n = len(V["p_chip"])
    V["p_f"] = np.concatenate([V["p_f"], np.zeros(1000, int)]); V["p_g"] = np.concatenate([V["p_g"], np.ones(1000, int)])
    V["p_bin"] = np.full(n, 2); V["p_gap"] = np.zeros(n, int); V["p_frame"] = np.zeros(n, bool)
    V["b"] = np.abs(rng.normal(0.5, 1, (n, ps.ND))); V["bfull"] = V["b"]; V["groups"] = {"all": np.ones(n, bool)}
    kw = dict(groups=False, want_r6=False)
    a = ps.bootstrap({"v": (V, kw)}, 10, 200, 7)["v"]["Sep/all/NDVI6"]
    b = ps.bootstrap({"v": (V, kw)}, 10, 200, 7)["v"]["Sep/all/NDVI6"]
    assert np.array_equal(a, b, equal_nan=True)
    # chip-cluster CI is much wider than the pair-resampling CI would be (sd ~ 0.016 for n=1010)
    lo, hi = ps.ci(a[np.isfinite(a)])
    assert hi - lo > 0.15


# ----------------------------------------------------------------------------- verdict
def test_constants_match_spec():
    assert (ps.SEP_NOGO, ps.SEP_GO, ps.SEP_CI_GO) == (0.50, 0.70, 0.60)
    assert (ps.MIN_CHIPS_WITH_PAIR, ps.MIN_PAIRS, ps.MIN_NULL_FIELDS) == (100, 500, 300)
    assert (ps.BOOT_B, ps.BOOT_SEED, ps.TAU_PCT, ps.CORE_MIN, ps.CONTACT_MIN) == (2000, 20261201, 95.0, 20, 5)


def test_verdict_table():
    assert not ps.evaluable(99, 1000, 1000) and not ps.evaluable(200, 499, 1000) and not ps.evaluable(200, 1000, 299)
    assert ps.evaluable(100, 500, 300)
    assert ps.category(0.49, 0.4, 0.1, 0.1)[0] == "NO-GO"
    assert ps.category(0.80, 0.65, 0.01, 0.01, True) == ("GO", ps.category(0.80, 0.65, 0.01, 0.01, True)[1], [])
    assert ps.category(0.60, 0.5, 0.1, 0.1)[2] == ["C1 weak-premise"]
    assert ps.category(0.80, 0.65, 0.0, 0.1)[2] == ["C2 no-time-gain"]
    assert ps.category(0.80, 0.65, 0.1, -0.1)[2] == ["C3 averaging-only"]
    o, _, cav = ps.category(0.80, 0.65, 0.1, 0.1, robust=False)
    assert o == "GO-WITH-CAVEATS" and cav == ["C4 not-robust"]
    assert ps.category(0.50, 0.3, -1, -1)[0] == "GO-WITH-CAVEATS"


def test_components_agree_with_io_field_table(tmp_path):
    fid = raster((2, 10, 20, 10, 20), (3, 50, 60, 50, 60)); fid[100:105, 100:105] = 4; fid[100:105, 110:115] = 4
    ext = fid > 0
    mask = fio.Mask(file_id="X", extent=ext, boundary=np.zeros((H, H), bool), distance=np.zeros((H, H), np.float32),
                    field_id=fid, tiepoint=(0.0, 0.0), warnings=(), pixel_scale=(10.0, 10.0))
    tbl = {r.fid: r for r in fio.field_table(mask)}
    fields, _ = ps.process_chip_arrays("X", np.zeros((6, H, H)), np.ones((6, 4, H, H)), np.ones((H, H), bool), fid, np.zeros((H, H), bool))
    for r in fields:
        assert (r["n4"], r["n8"], r["frame"]) == (tbl[r["fid"]].n_components_4, tbl[r["fid"]].n_components_8, tbl[r["fid"]].touches_frame)


# ============================================================================ review round 1: mutation-driven tests
import json  # noqa: E402

from conftest import HEADER, X0, Y0, csv_row, good_mask_raw  # noqa: E402
from fieldseg import manifest as fman  # noqa: E402

SQ6 = np.sqrt(6.0)


# ----------------------------------------------------------------------------- bins
@pytest.mark.parametrize("n,expected", [(20, 0), (49, 0), (50, 1), (199, 1), (200, 2), (5000, 2)])
def test_size_bin_edges(n, expected):
    assert int(ps.size_bin(n)) == expected


def mixed_chip():
    """Three fields of different sizes in a row (1-px gaps), the large one with a real boundary ring."""
    fid = np.zeros((H, H), np.int32)
    fid[10:16, 10:16] = 2            # 6 x 6   = 36 px   -> small
    fid[10:20, 17:27] = 3            # 10 x 10 = 100 px  -> medium
    fid[10:30, 28:48] = 4            # 20 x 20 = 400 px  -> large (ring removes 76 -> core 324)
    boundary = np.zeros((H, H), bool)
    boundary[10:30, 28:48] = True
    boundary[11:29, 29:47] = False
    ndvi = np.full((6, H, H), 0.5)
    ndvi[:, boundary] = 9.0          # ring pixels carry a sentinel value
    refl = np.full((6, 4, H, H), 1000.0)
    return fid, ndvi, refl, boundary


def test_mixed_sizes_fill_all_three_bins_and_ring_is_not_in_cores():
    fid, ndvi, refl, boundary = mixed_chip()
    fields, pairs = ps.process_chip_arrays("X", ndvi, refl, np.ones((H, H), bool), fid, boundary)
    byid = {r["fid"]: r for r in fields}
    assert [byid[i]["n_used"] for i in (2, 3, 4)] == [36, 100, 324]
    # the sentinel ring is excluded from every mean, full or half
    for i in (2, 3, 4):
        for k in ("ndvi_full", "ndvi_h1", "ndvi_h2"):
            assert np.allclose(byid[i]["feat"][k], 0.5), (i, k)
    F, P = ps.build_tables([("X", fields, pairs)], np.full(4, 1000.0), np.full(4, 70.0))
    assert sorted(F["bin"].tolist()) == [0, 1, 2]
    key = {int(F["fid"][i]): i for i in range(len(F["fid"]))}
    pair_bins = {(int(F["fid"][f]), int(F["fid"][g])): int(b) for f, g, b in zip(P["f"], P["g"], P["bin"])}
    assert pair_bins == {(2, 3): 0, (3, 4): 1}               # bin of min(n_f, n_g), not max
    assert set(P["gap"].tolist()) == {1}                       # all separated by a 1-px gap: "near"


def test_core_excludes_pixels_invalid_at_any_date():
    fid, ndvi, refl, boundary = mixed_chip()
    valid = np.ones((H, H), bool)
    valid[10:12, 10:16] = False                                # two rows of the small field
    fields, _ = ps.process_chip_arrays("X", ndvi, refl, valid, fid, boundary)
    byid = {r["fid"]: r for r in fields}
    assert byid[2]["n_used"] == 24 and byid[2]["n_whole"] == 24


# ----------------------------------------------------------------------------- b uses the facing halves (closed form)
def gradient_pair(transpose=False, flip=False):
    """f and g are 10 x 30 strips side by side; NDVI = 0.001 * coordinate along the long axis."""
    fid = np.zeros((H, H), np.int32)
    fid[10:20, 10:40] = 2
    fid[10:20, 40:70] = 3
    grad = 0.001 * (np.arange(H)[None, :] if not flip else (H - 1 - np.arange(H))[None, :]) * np.ones((H, 1))
    ndvi = np.repeat(grad[None], 6, axis=0)
    refl = np.full((6, 4, H, H), 1000.0)
    if transpose:
        fid, ndvi, refl = fid.T.copy(), ndvi.transpose(0, 2, 1).copy(), refl.transpose(0, 1, 3, 2).copy()
    fields, pairs = ps.process_chip_arrays("X", ndvi, refl, np.ones((H, H), bool), fid, np.zeros((H, H), bool))
    F, P = ps.build_tables([("X", fields, pairs)], np.full(4, 1000.0), np.full(4, 70.0))
    return F, P


@pytest.mark.parametrize("transpose", [False, True])
@pytest.mark.parametrize("flip", [False, True])
def test_b_is_between_the_facing_halves_closed_form(transpose, flip):
    F, P = gradient_pair(transpose, flip)
    assert len(P["f"]) == 1
    # facing halves: f cols 28..39 (mean 33.5) vs g cols 40..51 (mean 45.5) -> 12 * 0.001 per date
    assert P["b"][0, 0] == pytest.approx(SQ6 * 0.012, rel=1e-9)
    assert P["b"][0, 1] == pytest.approx(0.012, rel=1e-9)
    # full-core means (24.5 vs 54.5): 30 * 0.001 per date; the farther halves would give 0.048
    assert P["bfull"][0, 0] == pytest.approx(SQ6 * 0.030, rel=1e-9)
    # within-field w: first vs last 40% of a 30-long strip: 12 + 6 = 18 columns apart
    assert F["w"][0, 0] == pytest.approx(SQ6 * 0.018, rel=1e-9)


# ----------------------------------------------------------------------------- adjacency uses min of the two contacts
def test_asymmetric_contact_uses_the_smaller_side():
    # a 2x2 stub (4 px) against a long edge of g: contact(f->g) is large, contact(g->f) <= 4 < 5
    a = ps.adjacency(raster((2, 10, 40, 10, 30), (3, 20, 22, 30, 32)))
    assert (2, 3) not in a
    # a 3x3 stub (9 px): both contacts reach 5, and the recorded value is the smaller one (<= 9)
    b = ps.adjacency(raster((2, 10, 40, 10, 30), (3, 20, 23, 30, 33)))
    assert 5 <= b[(2, 3)][0] <= 9 and b[(2, 3)][1] == "touching"


# ----------------------------------------------------------------------------- tau per bin, Sep, AUC, R6 on hand-built tables
def make_V(w_by_bin, pairs, n_fields_chip=0):
    """w_by_bin: list of 3 arrays of NDVI6-column w values. pairs: list of (bin, b_value)."""
    ws, bins = [], []
    for k, arr in enumerate(w_by_bin):
        ws += list(arr); bins += [k] * len(arr)
    nF = len(ws)
    w = np.tile(np.asarray(ws, float)[:, None], (1, ps.ND))
    nP = len(pairs)
    b = np.tile(np.asarray([p[1] for p in pairs], float)[:, None], (1, ps.ND))
    V = dict(f_chip=np.zeros(nF, int), f_bin=np.array(bins), w=w, f_frame=np.zeros(nF, bool), f_orig=np.arange(nF),
             p_orig=np.arange(nP), p_chip=np.zeros(nP, int), p_f=np.zeros(nP, int), p_g=np.ones(nP, int),
             p_bin=np.array([p[0] for p in pairs]), p_gap=np.zeros(nP, int), p_frame=np.zeros(nP, bool), b=b, bfull=b)
    V["groups"] = {"all": np.ones(nP, bool)}
    V["fallback_all"] = bool((np.bincount(V["f_bin"], minlength=3) < ps.MIN_NULL_PER_BIN).any())
    V["null_counts"] = np.bincount(V["f_bin"], minlength=3).tolist()
    return V


SCALES = (1.0, 2.0, 4.0)
W_BINS = [np.linspace(0, 1, 150) * s for s in SCALES]


def test_tau_is_the_95th_percentile_per_bin_and_sep_is_pair_weighted():
    taus = [float(np.percentile(w, 95)) for w in W_BINS]
    pairs = ([(0, 1.01 * taus[0])] * 2                                      # bin 0: 2 of 2 separable
             + [(1, 0.99 * taus[1])] * 2                                    # bin 1: 0 of 2
             + [(2, 1.01 * taus[2])] + [(2, 0.99 * taus[2])] * 3)           # bin 2: 1 of 4
    V = make_V(W_BINS, pairs)
    assert not V["fallback_all"]
    pt, tau = ps.stats(V, np.ones(1, int))
    for k in range(3):
        assert tau[0, k] == pytest.approx(taus[k], rel=1e-12)
    assert pt["Sep/all/NDVI6"] == pytest.approx(3 / 8)


def test_tau_falls_back_to_pooled_when_a_bin_has_fewer_than_100_null_fields():
    w = [W_BINS[0][:50], W_BINS[1], W_BINS[2]]
    V = make_V(w, [(0, 1.0), (1, 1.0)])
    assert V["fallback_all"]
    _, tau = ps.stats(V, np.ones(1, int))
    pooled = float(np.percentile(np.concatenate(w), 95))
    assert np.allclose(tau[0], pooled)


def test_variant_flags_fallback_from_qualifying_field_counts():
    nF = 300
    F = dict(chip=np.zeros(nF, int), bin=np.repeat([0, 1, 2], 100), w=np.zeros((nF, ps.ND)), frame=np.zeros(nF, bool))
    P = dict(chip=np.zeros(1, int), f=np.array([0]), g=np.array([1]), bin=np.array([0]), gap=np.array([0]),
             frame=np.array([False]), b=np.zeros((1, ps.ND)), bfull=np.zeros((1, ps.ND)))
    assert not ps.variant(F, P, np.ones(nF, bool))["fallback_all"]
    q = np.ones(nF, bool); q[0] = False                          # bin 0 drops to 99
    assert ps.variant(F, P, q)["fallback_all"]


def test_auc_known_answers():
    assert ps._auc(np.array([5., 6, 7]), np.array([1., 2, 3])) == 1.0
    assert ps._auc(np.array([1., 2, 3]), np.array([5., 6, 7])) == 0.0
    assert ps._auc(np.array([1., 1]), np.array([1., 1])) == 0.5
    assert ps._auc(np.array([2., 0]), np.array([1., 1])) == 0.5
    assert np.isnan(ps._auc(np.array([]), np.array([1.0])))


@pytest.mark.parametrize("b_value,expected", [(100.0, 1.0), (-1.0, 0.0)])
def test_stats_auc_is_one_when_b_exceeds_every_w(b_value, expected):
    V = make_V(W_BINS, [(k, b_value) for k in range(3) for _ in range(5)])
    pt, _ = ps.stats(V, np.ones(1, int), want_auc=True)
    assert pt["AUC/NDVI6"] == pytest.approx(expected)
    assert pt["AUC/NDVI1_0"] == pytest.approx(expected)


def test_r6_hand_computed():
    # four fields, pairs (0,1) separable and (1,2) not; field 3 has no pair
    w = [np.array([0.1, 0.2, 0.3, 0.4]), np.zeros(0), np.zeros(0)]
    V = make_V(w, [(0, 1.0), (0, 0.0)])
    V["p_f"], V["p_g"] = np.array([0, 1]), np.array([1, 2])
    assert V["fallback_all"]
    pt, _ = ps.stats(V, np.ones(1, int))
    assert pt["Sep/all/NDVI6"] == pytest.approx(0.5)
    assert pt["R6"] == pytest.approx(1 / 4)                      # only field 0: all its pairs separable
    assert pt["R6_among_fields_with_pairs"] == pytest.approx(1 / 3)


# ----------------------------------------------------------------------------- main() on a tiny synthetic data dir
def write_dataset(tmp_path, make_nc, make_tif, chips, extra_rows=()):
    data = tmp_path / "ai4boundaries"
    (data / "images" / "FR").mkdir(parents=True)
    (data / "masks" / "FR").mkdir(parents=True)
    rows = [(fid, "val") for fid in chips] + list(extra_rows)
    (data / fman.MANIFEST_FILENAME).write_text("\n".join([HEADER] + [csv_row(f, s) for f, s in rows]) + "\n")
    red = np.full((256, 256), 1000.0, np.float32)
    red[:, 60:] = 2000.0                                          # right-hand fields have a different NDVI
    for fid, spec in chips.items():
        def edit(b2, b3, b4, b8):                                  # non-constant B2/B3 so the reflectance IQR is non-zero
            b2 += np.linspace(0, 200, 256, dtype=np.float32)[None, None, :]
            b3 += np.linspace(0, 300, 256, dtype=np.float32)[None, :, None]
        make_nc(data / "images" / "FR" / f"{fid}_S2_10m_256.nc", red=red, edit=edit)
        raw = spec.get("raw")
        path = data / "masks" / "FR" / f"{fid}_S2label_10m_256.tif"
        if raw is None:
            make_tif(path, np.zeros((256, 256, 4), np.float32), tags=False)
        else:
            make_tif(path, raw, **spec.get("tif_kw", {}))
    return data


@pytest.fixture
def small_gate(monkeypatch):
    """Evaluability floors scaled down to a handful of synthetic chips, and the manifest count check off."""
    monkeypatch.setattr(ps, "MIN_CHIPS_WITH_PAIR", 3)
    monkeypatch.setattr(ps, "MIN_PAIRS", 3)
    monkeypatch.setattr(ps, "MIN_NULL_FIELDS", 4)
    original = fman.load_manifest
    monkeypatch.setattr(fman, "load_manifest", lambda p, **kw: original(p, strict_counts=False))


def run_main(data, tmp_path, *extra):
    out = tmp_path / "out"
    rc = ps.main(["--data-dir", str(data), "--out-dir", str(out), "--fig-dir", str(tmp_path / "fig"),
                  "--bootstrap-b", "20", *extra])
    return rc, out


def multipart_raw():
    """Rects A(5) B(7) C(5) D(11) E(13) in a row: ID 5 is two pieces, so (5,7) and (5,11) must be dropped."""
    raw = good_mask_raw((3, 7, 5, 11, 13))
    raw[40:80, 40:60, 3] = 5.0
    return raw


@pytest.mark.filterwarnings("ignore::RuntimeWarning")   # synthetic B4/B8 have a zero IQR; irrelevant to the NDVI statistics
def test_main_end_to_end_counts_and_exclusions(tmp_path, make_nc, make_tif, small_gate):
    chips = {f"FR_{i}": dict(raw=good_mask_raw((3, 7))) for i in range(1, 6)}
    chips["FR_6"] = dict(raw=multipart_raw())
    chips["FR_7"] = dict(raw=None)                                # empty tile
    data = write_dataset(tmp_path, make_nc, make_tif, chips, extra_rows=[("FR_900", "test"), ("SI_1696", "test")])
    spec_sha = ps.sha256_file(ps.ROOT / "docs" / "design" / "phase0-spec.md")
    rc, out = run_main(data, tmp_path, "--spec-sha256", spec_sha)
    assert rc == 0
    r = json.loads((out / "separability.json").read_text())
    assert r["protocol"]["spec_sha256_verified_against_argument"] is True and r["protocol"]["spec_sha256"] == spec_sha
    s = r["sample"]
    assert (s["n_listed"], s["n_empty"], s["n_used"], s["n_missing_download"]) == (7, 1, 6, 0)
    assert "FR_7" not in s["used_file_ids"] and "FR_900" not in s["used_file_ids"]
    qc = r["qc"]
    assert qc["n_multipart_8conn"] == 1 and qc["n_fields"] == 2 * 5 + 4          # chip 6 has four distinct IDs
    assert qc["n_pairs_before_qualification"]["total"] == 5 + 3          # 5 plain pairs + (5,7), (5,11), (11,13)
    assert qc["n_pairs_after_qualification"]["total"] == 5 + 1           # multipart ID 5 is not admitted
    assert qc["n_qualifying_fields"] == 10 + 3          # 7, 11, 13; not the multipart 5
    assert s["n_qualifying_pairs"] == 6
    assert r["primary"]["Sep"]["point"] == pytest.approx(5 / 6)       # 5 left/right pairs differ; (11,13) are alike
    v = r["verdict"]
    assert v["outcome"] in ("GO", "GO-WITH-CAVEATS") and set(v["rule_checks"]) >= {"sep_point_ge_0.70", "robust"}
    for name in ("mask_preflight.json", "separability_pairs.csv", "separability_fields.csv"):
        assert (out / name).exists()
    assert list((tmp_path / "fig").glob("*"))                         # figures written


def test_main_refuses_a_wrong_spec_sha_and_writes_nothing(tmp_path, make_nc, make_tif, small_gate):
    data = write_dataset(tmp_path, make_nc, make_tif, {"FR_1": dict(raw=good_mask_raw())})
    rc, out = run_main(data, tmp_path, "--spec-sha256", "0" * 64)
    assert rc == 2 and not out.exists()


def test_main_is_inconclusive_below_the_evaluability_floor(tmp_path, make_nc, make_tif, small_gate, monkeypatch):
    monkeypatch.setattr(ps, "MIN_CHIPS_WITH_PAIR", 100)
    chips = {f"FR_{i}": dict(raw=good_mask_raw((3, 7))) for i in range(1, 4)}
    rc, out = run_main(write_dataset(tmp_path, make_nc, make_tif, chips), tmp_path)
    assert rc == 0
    assert json.loads((out / "separability.json").read_text())["verdict"]["outcome"] == "INCONCLUSIVE"


def test_main_stops_on_a_mask_guard_failure_before_any_statistic(tmp_path, make_nc, make_tif, small_gate):
    chips = {f"FR_{i}": dict(raw=good_mask_raw((3, 7))) for i in range(1, 5)}
    chips["FR_9"] = dict(raw=good_mask_raw((3, 7)), tif_kw=dict(ulx=X0 - 15.0))   # grid shifted by 10 m
    rc, out = run_main(write_dataset(tmp_path, make_nc, make_tif, chips), tmp_path)
    assert rc == 4
    pre = json.loads((out / "mask_preflight.json").read_text())
    assert pre["failed_file_ids"] == ["FR_9"] and pre["n_failed_nonempty"] == 1
    assert not list(out.glob("separability*"))                                    # no statistic, no verdict


def _tiny_raw(binary_distance):
    tiny = np.zeros((256, 256, 4), np.float32)
    tiny[..., 3] = -10000.0
    tiny[40:45, 40:45, 0] = 1.0; tiny[40:45, 40:45, 3] = 3.0
    ramp = np.tile(np.array([0.3, 0.5, 0.7, 0.5, 0.3], np.float32), (5, 1))
    tiny[40:45, 40:45, 2] = 1.0 if binary_distance else ramp          # binary distance trips M6 (the FR_16124 case)
    return tiny


def test_main_waiver_refused_for_a_large_mask(tmp_path, make_nc, make_tif, small_gate):
    chips = {f"FR_{i}": dict(raw=good_mask_raw((3, 7))) for i in range(1, 5)}
    chips["FR_9"] = dict(raw=good_mask_raw((3, 7)), tif_kw=dict(ulx=X0 - 15.0))
    rc, _ = run_main(write_dataset(tmp_path, make_nc, make_tif, chips), tmp_path, "--waive-preflight", "FR_9")
    assert rc == 4                                                                 # 1600 extent px: waiver refused


@pytest.mark.filterwarnings("ignore::RuntimeWarning")
@pytest.mark.parametrize("binary_distance", [False, True])
def test_main_waived_tiny_mask_is_excluded_from_every_count(tmp_path, make_nc, make_tif, small_gate, binary_distance):
    chips = {f"FR_{i}": dict(raw=good_mask_raw((3, 7))) for i in range(1, 5)}
    chips["FR_9"] = dict(raw=_tiny_raw(binary_distance), tif_kw=dict(ulx=X0 - 15.0))   # also misaligned
    data = write_dataset(tmp_path, make_nc, make_tif, chips)
    assert run_main(data, tmp_path)[0] == 4                                        # not waived: STOP
    rc, out = run_main(data, tmp_path, "--waive-preflight", "FR_9")
    assert rc == 0
    s = json.loads((out / "separability.json").read_text())["sample"]
    assert s["preflight_waived"]["FR_9"]["extent_pixels"] == 25
    assert "FR_9" not in s["used_file_ids"] and s["n_used"] == 4
