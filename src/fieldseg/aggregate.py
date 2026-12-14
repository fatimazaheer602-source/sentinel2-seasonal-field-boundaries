"""Pooling, chip-level bootstrap and paired deltas (build-spec-week.md Section 5.5)."""

from __future__ import annotations

from typing import Callable

import numpy as np

from .metrics import D_TOL, SIZE_BIN_NAMES


def _div(a, b):
    """a / b, NaN where b == 0. Works on scalars and arrays."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(b == 0, np.nan, a / np.where(b == 0, 1.0, b))


def _f1(tp, fp, fn):
    return _div(2 * tp, 2 * tp + fp + fn)


def _bf(p, r):
    return _div(2 * p * r, p + r)


METRICS: dict[str, Callable] = {
    "F1_masked": lambda t: _f1(t["TP"], t["FP_masked"], t["FN"]),
    "F1_unmasked": lambda t: _f1(t["TP"], t["FP_unmasked"], t["FN"]),
    "P_masked": lambda t: _div(t["TP"], t["TP"] + t["FP_masked"]),
    "P_unmasked": lambda t: _div(t["TP"], t["TP"] + t["FP_unmasked"]),
    "R": lambda t: _div(t["TP"], t["TP"] + t["FN"]),
    "OS": lambda t: 1.0 - _div(t["os_num"], t["os_den"]),
    "US": lambda t: 1.0 - _div(t["os_num"], t["us_den"]),
    "SQ": lambda t: _div(t["sum_iou_tp"], t["TP"]),
    "count_ratio": lambda t: _div(t["TP"] + t["FP_masked"], t["TP"] + t["FN"]),
    # build-spec-full.md 9.2.1: per-parcel (unweighted) OS / US; 0 is perfect
    "OS_unweighted": lambda t: _div(t["sum_os_r"], t["TP"] + t["FN"]),
    "US_unweighted": lambda t: _div(t["sum_us_r"], t["TP"] + t["FN"]),
}
for _b in SIZE_BIN_NAMES:
    METRICS[f"recall_{_b}"] = (lambda b: lambda t: _div(t[f"TP_{b}"], t[f"n_{b}"]))(_b)
for _d in D_TOL:
    METRICS[f"BP_m_{_d}"] = (lambda d: lambda t: _div(t[f"bp_num_m_{d}"], t[f"bp_den_m_{d}"]))(_d)
    METRICS[f"BP_u_{_d}"] = (lambda d: lambda t: _div(t[f"bp_num_u_{d}"], t[f"bp_den_u_{d}"]))(_d)
    METRICS[f"BR_{_d}"] = (lambda d: lambda t: _div(t[f"br_num_{d}"], t[f"br_den_{d}"]))(_d)
    METRICS[f"BF_{_d}"] = (
        lambda d: lambda t: _bf(
            _div(t[f"bp_num_m_{d}"], t[f"bp_den_m_{d}"]), _div(t[f"br_num_{d}"], t[f"br_den_{d}"])
        )
    )(_d)


def stack_tuples(rows: list[dict]) -> dict[str, np.ndarray]:
    """List of per-chip tuples -> one float64 array per key, chip order kept."""
    if not rows:
        raise ValueError("no rows")
    keys = list(rows[0])
    for r in rows:
        if set(r) != set(keys):
            raise ValueError("rows have different keys")
    return {k: np.array([r[k] for r in rows], dtype=np.float64) for k in keys}


def pooled(table: dict[str, np.ndarray], metric: str) -> float:
    """Metric of the summed tuple (micro aggregation)."""
    return float(METRICS[metric]({k: v.sum() for k, v in table.items()}))


def boot_indices(n: int, B: int = 10000, seed: int = 20261201) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, n, size=(B, n))


def _replicates(table, idx, metric) -> np.ndarray:
    sums = {k: v[idx].sum(axis=1) for k, v in table.items()}
    return np.asarray(METRICS[metric](sums), dtype=np.float64)


def _ci(point: float, reps: np.ndarray):
    ok = ~np.isnan(reps)
    n_nan = int((~ok).sum())
    if not ok.any():
        return point, float("nan"), float("nan"), n_nan
    lo, hi = np.percentile(reps[ok], [2.5, 97.5], method="linear")
    return point, float(lo), float(hi), n_nan


def bootstrap_ci(table, idx, metric) -> tuple[float, float, float, int]:
    """(point, lo, hi, n_nan). Point from the full sample; NaN replicates dropped and counted."""
    return _ci(pooled(table, metric), _replicates(table, idx, metric))


def paired_delta_ci(table_a, table_b, idx, metric) -> tuple[float, float, float, int]:
    """CI of metric(a) - metric(b) on the same replicate rows. n_nan counts replicates where
    either arm is NaN."""
    point = pooled(table_a, metric) - pooled(table_b, metric)
    return _ci(point, _replicates(table_a, idx, metric) - _replicates(table_b, idx, metric))


def per_chip(table, metric="F1_masked") -> np.ndarray:
    return np.asarray(METRICS[metric](table), dtype=np.float64)


def macro(table, metric="F1_masked") -> tuple[float, int]:
    """Mean of per-chip values, skipping chips with a zero denominator -> (mean, n_skipped)."""
    v = per_chip(table, metric)
    ok = ~np.isnan(v)
    return (float(v[ok].mean()) if ok.any() else float("nan")), int((~ok).sum())


def chip_median(table, metric="count_ratio") -> tuple[float, int]:
    """Per-chip median, skipping NaN chips (e.g. TP + FN = 0) -> (median, n_skipped)."""
    v = per_chip(table, metric)
    ok = ~np.isnan(v)
    return (float(np.median(v[ok])) if ok.any() else float("nan")), int((~ok).sum())


# ----------------------------------------------------------------------------- build-spec-full 9.2.7, 9.4
CHIP_SIDE_M = 2560.0  # a chip is 256 px x 10 m
BLOCK_SEED = 20261202
VERDICT_ORDER = ("REVERSED", "NULL", "SUPPORTED")  # least favourable first


def block_clusters(ids, cx, cy, gap_m: float = 2560.0) -> list[list[int]]:
    """Connected components of the chip graph: a and b are linked iff
    Gap(a, b) = max(|cx_a - cx_b|, |cy_a - cy_b|) - 2560 <= gap_m (metres, chip centres).

    Returns lists of indices into `ids`; members and clusters are sorted by file_id string (a
    cluster's position is that of its smallest file_id).
    """
    n = len(ids)
    cx = np.asarray(cx, dtype=np.float64)
    cy = np.asarray(cy, dtype=np.float64)
    if not (len(cx) == len(cy) == n):
        raise ValueError("ids, cx and cy must have the same length")
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    gap = np.maximum(np.abs(cx[:, None] - cx[None, :]), np.abs(cy[:, None] - cy[None, :])) - CHIP_SIDE_M
    ii, jj = np.nonzero(np.triu(gap <= gap_m, k=1))
    for a, b in zip(ii.tolist(), jj.tolist()):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)
    clusters = [sorted(g, key=lambda i: ids[i]) for g in groups.values()]
    clusters.sort(key=lambda g: ids[g[0]])
    return clusters


def block_indices(n_clusters: int, B: int = 10000, seed: int = BLOCK_SEED) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, n_clusters, size=(B, n_clusters))


def cluster_table(table: dict[str, np.ndarray], clusters) -> dict[str, np.ndarray]:
    """Per-cluster sums of every key (chip order inside `table`); feed it, with `block_indices`,
    to `bootstrap_ci` / `paired_delta_ci` exactly as a chip table is fed with `boot_indices`."""
    return {k: np.array([np.asarray(v)[list(c)].sum() for c in clusters], dtype=np.float64)
            for k, v in table.items()}


def boot_p(reps: np.ndarray) -> float:
    """Two-sided bootstrap p = min(1, 2 * min(mean(d <= 0), mean(d >= 0))) over the non-NaN
    replicates; NaN if there is none."""
    r = np.asarray(reps, dtype=np.float64)
    r = r[~np.isnan(r)]
    if r.size == 0:
        return float("nan")
    return float(min(1.0, 2.0 * min(float((r <= 0).mean()), float((r >= 0).mean()))))


def holm(p) -> list[float]:
    """Holm step-down adjusted p: sort ascending, adj_(i) = max_{k<=i} min(1, (m - k + 1) p_(k)).

    Returned in the input order. m counts every entry; a NaN p stays NaN and does not change the
    others.
    """
    p = [float(x) for x in p]
    m = len(p)
    order = sorted((i for i in range(m) if not np.isnan(p[i])), key=lambda i: p[i])
    out = [float("nan")] * m
    run = 0.0
    for rank, i in enumerate(order):  # rank 0-based: multiplier m - rank
        run = max(run, min(1.0, (m - rank) * p[i]))
        out[i] = run
    return out


def h1_outcome(lo: float, hi: float) -> str:
    """SUPPORTED if lo > 0; REVERSED if hi < 0; otherwise NULL (0 included; NaN bounds give NULL)."""
    if lo > 0:
        return "SUPPORTED"
    if hi < 0:
        return "REVERSED"
    return "NULL"


def least_favourable(outcomes) -> str:
    """The least favourable outcome, SUPPORTED > NULL > REVERSED."""
    outcomes = list(outcomes)
    if not outcomes:
        raise ValueError("no outcomes")
    bad = [o for o in outcomes if o not in VERDICT_ORDER]
    if bad:
        raise ValueError(f"unknown outcome {bad[0]!r}")
    return min(outcomes, key=VERDICT_ORDER.index)
