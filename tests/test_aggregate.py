"""Synthetic tests A1-A6 (build-spec-week.md Section 11)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import aggregate as A  # noqa: E402


def rows(*tfn):
    return [{"TP": tp, "FP_masked": fp, "FP_unmasked": fp, "FN": fn} for tp, fp, fn in tfn]


def tab(*tfn):
    return A.stack_tuples(rows(*tfn))


def test_A1_constant_chips_zero_width_ci():
    t = tab(*[(2, 1, 1)] * 5)
    idx = A.boot_indices(5, B=200)
    p, lo, hi, nn = A.bootstrap_ci(t, idx, "F1_masked")
    assert p == pytest.approx(0.6667, abs=1e-4)
    assert lo == pytest.approx(p) and hi == pytest.approx(p) and nn == 0


def test_A2_micro_vs_macro():
    t = tab((1, 0, 0), (1, 9, 0))
    assert A.pooled(t, "F1_masked") == pytest.approx(4 / 13)
    m, sk = A.macro(t)
    assert m == pytest.approx(13 / 22) and sk == 0


def test_A3_macro_skips_zero_denominator():
    t = tab((1, 1, 0), (0, 0, 0))
    assert A.pooled(t, "F1_masked") == pytest.approx(2 / 3)
    m, sk = A.macro(t)
    assert m == pytest.approx(2 / 3) and sk == 1


def test_A4_boot_indices_seed():
    got = A.boot_indices(3, B=4)
    want = np.random.default_rng(20261201).integers(0, 3, size=(4, 3))
    assert (got == want).all()
    assert A.boot_indices(265).shape == (10000, 265)


def test_A5_paired_delta_same_table():
    t = tab((2, 1, 1), (1, 3, 0), (0, 2, 2))
    idx = A.boot_indices(3, B=100)
    assert A.paired_delta_ci(t, t, idx, "F1_masked") == (0, 0, 0, 0)


def test_A6_nan_replicates_counted():
    t = tab((1, 1, 1), (0, 0, 0), (0, 0, 0), (0, 0, 0))
    idx = A.boot_indices(4, B=500)
    p, lo, hi, nn = A.bootstrap_ci(t, idx, "F1_masked")
    assert nn == int((~(idx == 0).any(axis=1)).sum()) and nn > 0
    assert p == pytest.approx(0.5)


def test_paired_delta_direction_and_ci_contains_point():
    a = tab(*[(3, 0, 0)] * 10)
    b = tab(*[(1, 1, 1)] * 10)
    idx = A.boot_indices(10, B=300)
    p, lo, hi, nn = A.paired_delta_ci(a, b, idx, "F1_masked")
    assert p == pytest.approx(1 - 0.5) and lo > 0 and hi >= lo


def test_chip_median_and_zero_denominator_nan():
    t = tab((1, 1, 0), (0, 0, 0), (2, 0, 2))
    med, sk = A.chip_median(t, "count_ratio")
    assert sk == 1 and med == pytest.approx(np.median([2.0, 0.5]))
    assert np.isnan(A.pooled(tab((0, 0, 0)), "F1_masked"))


def test_stack_tuples_order_and_key_mismatch():
    r = rows((1, 0, 0), (2, 0, 0))
    t = A.stack_tuples(r)
    assert t["TP"].tolist() == [1, 2]
    with pytest.raises(ValueError):
        A.stack_tuples([r[0], {"TP": 1}])


def test_metric_names_present():
    need = {"F1_masked", "F1_unmasked", "P_masked", "P_unmasked", "R", "OS", "US", "SQ", "count_ratio",
            "recall_XS", "recall_S", "recall_M", "recall_L"}
    for d in (1, 2, 3):
        need |= {f"BP_m_{d}", f"BP_u_{d}", f"BR_{d}", f"BF_{d}"}
    assert need <= set(A.METRICS)


def test_ci_percentiles_are_2p5_and_97p5():
    """Known replicate vector 0..100: linear 2.5th / 97.5th percentiles are 2.5 and 97.5 (m12)."""
    reps = np.arange(101, dtype=np.float64)
    p, lo, hi, nn = A._ci(0.5, reps)
    assert (p, nn) == (0.5, 0)
    assert lo == pytest.approx(2.5) and hi == pytest.approx(97.5)
    p, lo, hi, nn = A._ci(0.5, np.concatenate([reps, [np.nan, np.nan]]))
    assert nn == 2 and lo == pytest.approx(2.5) and hi == pytest.approx(97.5)
    # and through the public path: per-replicate values 0..K come from chips with distinct TP counts
    t = tab(*[(1, 0, 0)] * 4)
    idx = A.boot_indices(4, B=50)
    assert A.bootstrap_ci(t, idx, "F1_masked")[1:3] == (1.0, 1.0)


# ----------------------------------------------------------------------------- build-spec-full EVAL: A7-A12
def test_A7_holm():
    assert A.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    assert A.holm([0.5, 0.9, 0.8]) == pytest.approx([1.0, 1.0, 1.0])
    assert A.holm([]) == []
    got = A.holm([0.2, float("nan"), 0.01])
    assert got[2] == pytest.approx(0.03) and got[0] == pytest.approx(0.4) and np.isnan(got[1])


def test_A8_boot_p():
    assert A.boot_p(np.array([-1.0, 1, 2, 3])) == 0.5
    assert A.boot_p(np.array([1.0, 2, 3, 4])) == 0.0
    assert A.boot_p(np.array([np.nan, -1, 1])) == 1.0
    assert np.isnan(A.boot_p(np.array([np.nan, np.nan])))


def test_A9_block_clusters():
    ids = ["FR_1", "FR_2", "FR_3", "FR_4"]
    cx, cy = [0, 5120, 10241, 0], [0, 0, 0, 5121]
    assert A.block_clusters(ids, cx, cy) == [[0, 1], [2], [3]]
    # clusters sorted by smallest file_id, members by file_id, regardless of input order
    got = A.block_clusters(["FR_4", "FR_3", "FR_2", "FR_1"], cx[::-1], cy[::-1])
    assert got == [[3, 2], [1], [0]]
    # chain linking through a middle chip; diagonal uses the Chebyshev distance
    assert A.block_clusters(["a", "b", "c"], [0, 5120, 10240], [0, 5120, 10240]) == [[0, 1, 2]]


def test_A10_block_indices():
    assert (A.block_indices(3, B=4) == np.random.default_rng(20261202).integers(0, 3, size=(4, 3))).all()
    assert A.block_indices(7).shape == (10000, 7)


def test_A11_outcomes():
    assert A.h1_outcome(0.0, 0.03) == "NULL"
    assert A.h1_outcome(1e-9, 0.03) == "SUPPORTED"
    assert A.h1_outcome(-0.05, -1e-9) == "REVERSED"
    assert A.h1_outcome(float("nan"), float("nan")) == "NULL"
    assert A.least_favourable(["SUPPORTED", "NULL", "SUPPORTED", "REVERSED"]) == "REVERSED"
    assert A.least_favourable(["SUPPORTED", "NULL"]) == "NULL"
    assert A.least_favourable(["SUPPORTED", "SUPPORTED"]) == "SUPPORTED"
    with pytest.raises(ValueError):
        A.least_favourable(["MAYBE"])


def test_A12_singleton_clusters_equal_tile_ci():
    ta = tab((2, 1, 1), (1, 3, 0), (0, 2, 2), (4, 1, 1))
    tb = tab((1, 1, 2), (1, 1, 1), (1, 2, 1), (2, 2, 2))
    n = 4
    idx = A.boot_indices(n, B=300)
    clusters = [[i] for i in range(n)]
    ca, cb = A.cluster_table(ta, clusters), A.cluster_table(tb, clusters)
    for m in ("F1_masked", "F1_unmasked"):
        assert A.paired_delta_ci(ca, cb, idx, m) == A.paired_delta_ci(ta, tb, idx, m)
        assert A.bootstrap_ci(ca, idx, m) == A.bootstrap_ci(ta, idx, m)


def test_cluster_table_sums_members():
    t = tab((1, 2, 3), (4, 5, 6), (7, 8, 9))
    c = A.cluster_table(t, [[0, 2], [1]])
    assert c["TP"].tolist() == [8, 4] and c["FN"].tolist() == [12, 6]


def test_unweighted_os_us_metrics_registered():
    t = {"TP": np.array(1.0), "FN": np.array(3.0), "sum_os_r": np.array(0.5), "sum_us_r": np.array(1.0)}
    assert float(A.METRICS["OS_unweighted"](t)) == 0.125 and float(A.METRICS["US_unweighted"](t)) == 0.25
    z = {"TP": np.array(0.0), "FN": np.array(0.0), "sum_os_r": np.array(0.0), "sum_us_r": np.array(0.0)}
    assert np.isnan(float(A.METRICS["OS_unweighted"](z)))
