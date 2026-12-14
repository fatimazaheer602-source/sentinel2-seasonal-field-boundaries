"""Regression: the existing metrics stay bit-identical after the EVAL additions (build-spec-full.md
Section 16 EVAL, "keep every existing metric bit-identical").

The expected values in tests/data/metrics_baseline.json were recorded with the code as it stood
before the EVAL changes (metrics.py / aggregate.py of the week spec), on the fixed synthetic chip
set built by `build_chips` below. Every pre-existing tuple key and every pre-existing metric is
compared exactly (==), not approximately.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import aggregate as A  # noqa: E402
from fieldseg import metrics as M  # noqa: E402

BASELINE = Path(__file__).parent / "data" / "metrics_baseline.json"
N_CHIPS = 7


def _blocks(rng, h, w, n_lab, cell):
    """Blocky random label raster: random labels on a coarse grid, upsampled."""
    gh, gw = -(-h // cell), -(-w // cell)
    g = rng.integers(1, n_lab + 1, size=(gh, gw))
    return np.kron(g, np.ones((cell, cell), dtype=np.int64))[:h, :w].astype(np.int32)


def build_chips():
    chips = []
    for c in range(N_CHIPS):
        rng = np.random.default_rng(1000 + c)
        h, w = 48, 56
        fid = _blocks(rng, h, w, 9, 8) * 10 + c  # ids unique-ish per chip
        ext = np.ones((h, w), bool)
        ext[:, : 4 + c] = False
        ext[: 3 * (c % 3), :] = False
        if c == 3:  # a multipart parcel
            fid[ext & (fid == fid[20, 30])] = 77
            fid[5:9, 5:9] = 77
        if c in (0, 1, 2):  # aligned with the reference blocks, some labels merged
            pred = (fid // 10) % 5 + 1 + (np.arange(w)[None, :] // 28) * 7
        elif c in (3, 4):  # reference blocks shifted by 2 px, relabelled
            pred = np.roll(fid // 10, 2, axis=1) + 100 * (np.arange(h)[:, None] // 24)
        elif c == 5:
            pred = np.ones((h, w), np.int32)
        else:
            pred = _blocks(rng, h, w, 14, 6)
        chips.append((np.asarray(pred, np.int32), ext, fid))
    return chips


def _tuples(frame_rule, counts_only=False):
    return [M.score_chip(p, e, f, frame_rule=frame_rule, counts_only=counts_only)
            for p, e, f in build_chips()]


def record():  # pragma: no cover - run once, by hand, before the EVAL changes
    out = {}
    for name, fr in (("frame_on", True), ("frame_off", False)):
        out[name] = _tuples(fr)
    out["counts_only"] = _tuples(True, counts_only=True)
    pooled = {}
    tab = A.stack_tuples(out["frame_on"])
    idx = A.boot_indices(N_CHIPS, B=200)
    for m in A.METRICS:
        pooled[m] = {
            "pooled": A.pooled(tab, m),
            "macro": list(A.macro(tab, m)),
            "median": list(A.chip_median(tab, m)),
            "boot": list(A.bootstrap_ci(tab, idx, m)),
        }
    other = A.stack_tuples(out["frame_off"])
    pooled["_paired"] = {m: list(A.paired_delta_ci(tab, other, idx, m)) for m in ("F1_masked", "OS", "BF_2")}
    out["metrics"] = pooled
    out["bd"] = [M.boundary_counts(p, e, f, d) for (p, e, f) in build_chips() for d in (0, 1, 2, 5)]
    BASELINE.write_text(json.dumps(out))


def _load():
    return json.loads(BASELINE.read_text())


def _same(a, b):
    """Exact equality, NaN equal to NaN."""
    if isinstance(a, float) and isinstance(b, float) and np.isnan(a) and np.isnan(b):
        return True
    return a == b


def _assert_rows(got, want):
    assert len(got) == len(want)
    for g, w in zip(got, want):
        for k, v in w.items():
            assert k in g, k
            assert _same(g[k], v), (k, g[k], v)


def test_tuples_frame_on_bit_identical():
    _assert_rows(_tuples(True), _load()["frame_on"])


def test_tuples_frame_off_bit_identical():
    _assert_rows(_tuples(False), _load()["frame_off"])


def test_counts_only_bit_identical():
    _assert_rows(_tuples(True, counts_only=True), _load()["counts_only"])


def test_boundary_counts_bit_identical():
    got = [M.boundary_counts(p, e, f, d) for (p, e, f) in build_chips() for d in (0, 1, 2, 5)]
    assert got == _load()["bd"]


def test_every_existing_metric_bit_identical():
    base = _load()
    tab = A.stack_tuples(_tuples(True))
    idx = A.boot_indices(N_CHIPS, B=200)
    for m, want in base["metrics"].items():
        if m == "_paired":
            continue
        assert m in A.METRICS
        assert _same(A.pooled(tab, m), want["pooled"]), m
        assert all(_same(a, b) for a, b in zip(A.macro(tab, m), want["macro"])), m
        assert all(_same(a, b) for a, b in zip(A.chip_median(tab, m), want["median"])), m
        assert all(_same(a, b) for a, b in zip(A.bootstrap_ci(tab, idx, m), want["boot"])), m
    other = A.stack_tuples(_tuples(False))
    for m, want in base["metrics"]["_paired"].items():
        assert all(_same(a, b) for a, b in zip(A.paired_delta_ci(tab, other, idx, m), want)), m


def test_new_keys_are_additive_only():
    base = _load()["frame_on"][0]
    assert set(M.TUPLE_KEYS) == set(base) | {"sum_os_r", "sum_us_r"}
