"""Tests of atpk/a6px.py (design Section 7). Tiny synthetic stacks, hand-checked expectations, no real data."""

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from atpk import a6px as X  # noqa: E402
from atpk import at_protocol as AP  # noqa: E402
from atpk import common as C  # noqa: E402
from fieldseg import cews  # noqa: E402


# ------------------------------------------------------------------ the Ward increment pin (hand-worked)
def test_delta_is_distance_squared_over_two_hand_worked():
    f = np.array([0.0, 0.2, 3.0, 3.4]).reshape(1, 4, 1)  # a line of four pixels
    children, delta = X.ward_merge_log(f)
    # merge (0,1): 1*1/2 * 0.2^2 = 0.02; merge (2,3): 1*1/2 * 0.4^2 = 0.08;
    # final: n = 2 and 2, means 0.1 and 3.2: 2*2/4 * 3.1^2 = 9.61
    assert delta == pytest.approx([0.02, 0.08, 9.61])
    assert children.tolist() == [[0, 1], [2, 3], [4, 5]]


def test_feature_divisor_sqrt6_gives_one_half_d_squared():
    stack = np.zeros((6, 1, 2))
    stack[:, 0, 1] = 0.3  # every month differs by 0.3
    _, delta = X.ward_merge_log(X.a6px_feature(stack))
    assert delta == pytest.approx([0.5 * 0.3 ** 2])  # |diff|^2 = 6 * (0.3 / sqrt 6)^2 = 0.09; times n_a n_b/(n_a+n_b)


def naive_replay(children, delta, n, tau):
    parent = list(range(2 * n - 1))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    ge = [i for i, d in enumerate(delta) if d >= tau]
    k = ge[0] if ge else len(delta)
    for i in range(k):
        a, b = children[i]
        parent[find(int(a))] = n + i
        parent[find(int(b))] = n + i
    roots = [find(i) for i in range(n)]
    order = sorted(set(roots))
    return np.array([order.index(r) + 1 for r in roots])


def canon(a):
    """Partition in first-appearance numbering (the label numbers themselves are the sorted root ids)."""
    seen = {}
    return [seen.setdefault(int(v), len(seen) + 1) for v in a]


def test_replay_hand_worked_line():
    f = np.array([0.0, 0.2, 3.0, 3.4]).reshape(1, 4, 1)
    ch, de = X.ward_merge_log(f)
    got = X.replay_taus(ch, de, (1, 4), [0.01, 0.05, 1.0, 100.0])
    assert [canon(g.ravel()) for g in got] == [[1, 2, 3, 4],  # k = 0
                                                 [1, 1, 2, 3],  # first delta >= 0.05 is 0.08 (index 1): one merge
                                                 [1, 1, 2, 2],  # first delta >= 1 is 9.61 (index 2): two merges
                                                 [1, 1, 1, 1]]  # none >= 100: all K = 3 merges
    assert all(g.dtype == np.int32 for g in got)


def test_replay_matches_naive_union_find_on_random_stack():
    rng = np.random.default_rng(3)
    f = rng.random((6, 7, 3))
    ch, de = X.ward_merge_log(f)
    taus = [1e-3, 1e-2, 0.05, 0.2, 0.5, 1.0, 5.0]
    got = X.replay_taus(ch, de, (6, 7), taus)
    for t, g in zip(taus, got):
        assert np.array_equal(g.ravel(), naive_replay(ch, de, 42, t)), t
    # k(tau) is the FIRST merge with delta >= tau, so more tau never gives more segments only if non-monotone is
    # respected: the count is that of the first-k rule, checked against the naive rule above
    assert [int(g.max()) for g in got] == [int(naive_replay(ch, de, 42, t).max()) for t in taus]


# ------------------------------------------------------------------ the segmentation on a synthetic scene
BG, VA, VB = 0.1, 0.3, 0.6


def scene():
    """8x8 chip, six identical months: background 0.1, field A (rows 2-5, cols 2-3) 0.3, field B (cols 5-6) 0.6."""
    v = np.full((8, 8), BG)
    fa = np.zeros((8, 8), bool)
    fb = np.zeros((8, 8), bool)
    fa[2:6, 2:4] = True
    fb[2:6, 5:7] = True
    v[fa], v[fb] = VA, VB
    return np.repeat(v[None], 6, axis=0), fa, fb


def test_segments_on_scene_hand_worked_breakpoints():
    stack, fa, fb = scene()
    # |f diff|^2 = (dv)^2, cross merges: A+bg: 8*48/56 * 0.2^2 = 0.27429 ; (A+bg)+B: 56*8/64 * (0.6-0.12857)^2 = 1.55571
    lab = X.segment_a6px_many(stack, [0.2, 0.3, 1.0, 1.6])
    assert [int(l.max()) for l in lab] == [3, 2, 2, 1]
    three = lab[0]
    assert len(np.unique(three[fa])) == 1 and len(np.unique(three[fb])) == 1
    assert three[fa][0] != three[fb][0] != three[0, 0]
    assert (three == three[0, 0]).sum() == 48
    # two segments: A merged into the background
    assert len(np.unique(lab[1][fa | (lab[1] == lab[1][0, 0])])) == 1


def test_tau_grid_is_logspace_and_matches_the_base_grid_file():
    assert len(X.TAU_BASE) == 37 and X.TAU_BASE[0] == pytest.approx(1e-3) and X.TAU_BASE[-1] == pytest.approx(1e3)
    base = json.loads((_ROOT / "configs" / "grids-full.json").read_text())["grid"]["trackA"]["tau"]
    assert list(X.TAU_BASE) == pytest.approx(base, rel=1e-12)


# ------------------------------------------------------------------ C6x (7.2)
C6_EFF = {"sigma_c": [0.5, 1.0, 2.0, 4.0], "q_hi": [0.8, 0.85, 0.9, 0.95], "sigma_g": [0.5, 1.0, 2.0, 3.0, 4.0],
          "k": [0.25, 0.5, 1.0]}


def test_c6x_grid_adds_exactly_the_two_values_whatever_c6_chose():
    g = X.c6x_grid(C6_EFF)
    assert g["sigma_c"] == [0.25, 0.5, 1.0, 2.0, 4.0] and g["q_hi"] == [0.75, 0.8, 0.85, 0.9, 0.95]
    assert g["sigma_g"] == C6_EFF["sigma_g"] and g["k"] == C6_EFF["k"]
    assert len(X.c6x_configs(g)) == 5 * 5 * 5 * 3
    again = X.c6x_grid(g)  # already present: unchanged
    assert again == g
    with pytest.raises(ValueError):
        X.c6x_grid({"sigma_c": [1.0]})


def test_c6x_segmentation_is_c6_with_low_threshold_q_minus_point_one():
    stack, _, _ = scene()
    stack = stack + np.arange(6)[:, None, None] * 0.01 * (np.arange(64).reshape(8, 8) % 3)
    p = {"sigma_c": 0.25, "q_hi": 0.75, "sigma_g": 1.0, "k": 0.5}
    assert np.array_equal(X.segment_c6x(stack, p), cews.segment_c6(stack, 0.25, 0.75, 1.0, 0.5))


# ------------------------------------------------------------------ selection and the extension
def counts_for(tp, fp, fn, npred):
    return [tp, fp, fp, fn, npred]


def test_select_tau_objective_ties_and_tau_descending():
    taus = [0.1, 1.0, 10.0]
    # two chips; pooled F1 identical (0.6667: TP 3, FP 1, FN 2 -> 6/9) for all taus; medians 10, 5, 5
    c = np.array([[counts_for(1, 0, 1, 10), counts_for(1, 0, 1, 5), counts_for(1, 0, 1, 5)],
                  [counts_for(2, 1, 1, 10), counts_for(2, 1, 1, 5), counts_for(2, 1, 1, 5)]], dtype=np.int64)
    s = X.select_tau(c, taus)
    assert s["F1"] == pytest.approx([6 / 9] * 3)
    assert s["index"] == 2 and s["tau"] == 10.0  # smaller median (5), then tau descending
    assert s["edges"]["tau"] == "high" and s["span"] == {"max_median": 10.0, "min_median": 5.0}
    c2 = c.copy()
    c2[:, 1, 0] += 3  # a better F1 at the middle tau wins outright
    s2 = X.select_tau(c2, taus)
    assert s2["index"] == 1 and s2["edges"]["tau"] is None


EXT = {"low": [1e-4, 1.5e-4, 2.2e-4, 3.2e-4, 4.6e-4, 6.8e-4], "high": [1468.0, 2154.0, 3162.0, 4642.0, 6813.0, 1e4]}


def sel_stub(index, n, max_med, min_med):
    return {"index": index, "span": {"max_median": max_med, "min_median": min_med}}


def test_extension_triggers_edge_and_span():
    base = list(X.TAU_BASE)
    p = X.tau_extension_plan(base, sel_stub(0, 37, 5000, 5), EXT)  # edge low only
    assert [(t["side"], t["reason"]) for t in p["triggers"]] == [("low", "edge")] and p["n_eff"] == 43
    p = X.tau_extension_plan(base, sel_stub(36, 37, 5000, 5), EXT)
    assert [(t["side"], t["reason"]) for t in p["triggers"]] == [("high", "edge")] and p["axes_eff"]["tau"][-1] == 1e4
    p = X.tau_extension_plan(base, sel_stub(10, 37, 999, 11), EXT)  # span both ways, none at the edge
    assert [(t["side"], t["reason"]) for t in p["triggers"]] == [("low", "span"), ("high", "span")] and p["n_eff"] == 49
    p = X.tau_extension_plan(base, sel_stub(10, 37, 1000, 10), EXT)  # span met exactly: no trigger
    assert p["triggers"] == [] and p["n_eff"] == 37 and p["n_new"] == 0
    p = X.tau_extension_plan(base, sel_stub(0, 37, 5000, 5), {"low": None, "high": EXT["high"]})
    assert p["flags"] and "bounded" in p["flags"][0] and p["n_eff"] == 37


# ------------------------------------------------------------------ the guard, write places, order (reusing at_protocol)
@pytest.fixture
def root(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "configs").mkdir()
    (tmp_path / "docs" / "worklog.md").write_text("")
    (tmp_path / "configs" / "label_touch.json").write_text("[]")
    return tmp_path


def set_worklog(root, probe=True, drop=False):
    lines = []
    if probe:
        lines.append("A6-px probe 2026-12-05: mean 3.1 s per chip (first 6 AT LF chips)")
    if drop:
        lines.append("A6-px dropped (probe guard) 2026-12-05: mean 41 s per chip > 30 s")
    (root / "docs" / "worklog.md").write_text("\n".join(lines) + "\n")


def set_rows(root, *ids):
    (root / "configs" / "label_touch.json").write_text(json.dumps([{"id": i} for i in ids]))


class FakeClock:
    def __init__(self, per_call):
        self.t, self.per, self.n = 0.0, per_call, 0

    def __call__(self):
        self.n += 1
        if self.n % 2 == 0:
            self.t += self.per
        return self.t


def test_probe_guard_over_30_s_drops_and_is_not_a_score_file(root):
    stack, _, _ = scene()
    t = X.time_segmentation([stack] * 3, clock=FakeClock(41.0))
    assert t["mean_s"] == pytest.approx(41.0) and t["drop"] is True and X.probe_guard_drops(t["mean_s"])
    t = X.time_segmentation([stack] * 3, clock=FakeClock(30.0))
    assert t["mean_s"] == pytest.approx(30.0) and t["drop"] is False  # exactly 30 s does not drop
    assert not X.probe_guard_drops(2.2) and X.probe_guard_drops(30.1)
    out = X.run_probe(root, [stack] * 6, check_conditions=False, clock=FakeClock(2.0))
    path = C.AtPaths(root).a6px_timing
    assert json.loads(path.read_text())["mean_s"] == pytest.approx(2.0) and out["drop"] is False
    # the timing is measured, not a score: the drop is still allowed (AT-T4d's rule)
    assert AP.a6px_drop_allowed(root)
    with pytest.raises(C.AtRefusal):
        X.run_probe(root, [stack] * 5, check_conditions=False)  # not the first 6 chips


def test_probe_conditions():
    assert X.probe_condition_problems({"OMP_NUM_THREADS": "1"}, 10.0) == []
    assert len(X.probe_condition_problems({"OMP_NUM_THREADS": "6"}, 10.0)) == 1
    assert len(X.probe_condition_problems({"OMP_NUM_THREADS": "1"}, 3.9)) == 1


def test_write_location_refusals(root):
    P = C.AtPaths(root)
    ok = [P.fr_a6px / "selection.json", P.at_a6px / "x" / "y.json", P.a6px_timing, P.predictions_dir / "X" / "C6x" / "a.npz"]
    for p in ok:
        assert X.safe_write_path(root, p) == p
    bad = [P.out_val / "a6px.json", P.out_val / "sweep" / "A6.nc", P.results_at / "a6px-probe" / "other.json",
           root / "configs" / "at" / "a6px_frozen.json", P.predictions_dir / "T" / "A6" / "a.npz",
           P.fr_a6px / ".." / "val" / "x.json", root / "results" / "test" / "read_1" / "x"]
    for p in bad:
        with pytest.raises(X.WriteLocationError):
            X.safe_write_path(root, p)
    with pytest.raises(X.WriteLocationError):
        X._write_text(root, P.out_val / "leak.json", "{}")
    assert not P.out_val.exists()


def stacks_and_masks(n=3):
    """(ids, stack_loader, mask_loader) of n identical synthetic chips."""
    stack, fa, fb = scene()
    field = np.zeros((8, 8), dtype=np.int32)
    field[fa], field[fb] = 2, 3

    @dataclass
    class M:
        extent: np.ndarray
        field_id: np.ndarray

    mask = M(extent=field > 0, field_id=field)
    return [f"AT_{i:03d}" for i in range(n)], (lambda fid: stack), (lambda fid: mask)


def test_selection_order_checks_are_the_at_protocol_ones(root):
    ids, sl, ml = stacks_and_masks()
    with pytest.raises(C.AtRefusal, match="A6-px probe"):
        X.select_tau_side(root, "fr", ids, sl, ml, EXT)  # no probe line
    set_worklog(root, probe=True)
    with pytest.raises(C.AtRefusal, match="R42"):
        X.select_tau_side(root, "fr", ids, sl, ml, EXT)  # no label-touch row
    set_rows(root, "R42", "R43")
    with pytest.raises(C.AtRefusal, match="selection.json"):
        X.select_tau_side(root, "at", ids, sl, ml, EXT)  # R43 before the French selection
    set_worklog(root, probe=True, drop=True)
    with pytest.raises(C.AtRefusal, match="dropped"):
        X.select_tau_side(root, "fr", ids, sl, ml, EXT)
    assert not C.AtPaths(root).fr_a6px.exists()  # nothing was written by a refusal


def test_selection_end_to_end_hand_worked_and_drop_refused_afterwards(root):
    ids, sl, ml = stacks_and_masks()
    set_worklog(root, probe=True)
    set_rows(root, "R42", "R43")
    ext = json.loads((_ROOT / "configs" / "grids-full.json").read_text())["extension"]["trackA"]["tau"]
    assert AP.a6px_drop_allowed(root)
    sel = X.select_tau_side(root, "fr", ids, sl, ml, ext)
    # three segments (F1 = 1) hold for tau <= 0.27429: the largest base tau below it is 10**(-2/3 ...) = 0.2154
    assert sel["chosen"]["tau"] == pytest.approx(10 ** (-3 + 14 / 6)) and sel["F1_chosen"] == pytest.approx(1.0)
    assert sel["edges"]["tau"] is None and sel["flags"] == []
    # the median count (3) is below 1000: the span trigger extends tau low once (6 values), not high (median 3 <= 10)
    assert [(t["side"], t["reason"]) for t in sel["extension"]["triggers"]] == [("low", "span")]
    assert sel["configs_searched_base"] == 37 and sel["configs_searched_effective"] == 43
    P = C.AtPaths(root)
    for name in ("selection.json", "selection_pass1.json", "extension_runs.jsonl", "extension.json", "counts.npz"):
        assert (P.fr_a6px / name).exists(), name
    assert len((P.fr_a6px / "extension_runs.jsonl").read_text().splitlines()) == 1
    assert not P.out_val.exists()
    # a selection file now exists: a drop line is refused (at_protocol, AT-T4d) and a second run is refused
    assert not AP.a6px_drop_allowed(root)
    with pytest.raises(C.AtRefusal, match="already"):
        X.select_tau_side(root, "fr", ids, sl, ml, ext)
    # R43 may now run; C6x too (tiny grid)
    sel_at = X.select_tau_side(root, "at", ids, sl, ml, ext)
    assert sel_at["chosen"]["tau"] == sel["chosen"]["tau"] and (P.at_a6px / "selection.json").exists()
    c6x = X.select_c6x(root, ids[:1], sl, ml, {"sigma_c": [1.0], "q_hi": [0.9], "sigma_g": [1.0], "k": [0.5, 1.0]})
    assert c6x["grid"]["sigma_c"] == [0.25, 1.0] and c6x["grid"]["q_hi"] == [0.75, 0.9]
    assert c6x["configs_searched_effective"] == 2 * 2 * 1 * 2
    assert set(c6x["chosen"]) == {"sigma_c", "q_hi", "sigma_g", "k"} and (P.at_a6px / "c6x_selection.json").exists()
    frozen = X.build_frozen_x(sel, sel_at, c6x)
    assert set(frozen["arms"]) == {"A6-px", "A6-px@T", "C6x"}
    assert frozen["arms"]["A6-px"]["configs_searched_effective"] == 43 and frozen["code_sha256"] == X.code_sha256()
    X.write_frozen_x_copy(root, frozen)
    assert (P.at_a6px / "a6px_frozen_copy.json").exists()
    # the budget note of the frozen contrasts module works on this document (counts of A6-px and C6x)
    from fieldseg import contrasts as CT
    note = CT.budget_note(frozen, "A6-px", "C6x")
    assert "A6-px: 43 configs over 1 free axes (tau)" in note and "C6x: 8 configs over 4 free axes" in note


# ------------------------------------------------------------------ predict_X
def test_predict_x_returns_the_three_arms_and_writes_only_under_x(root):
    stack, _, _ = scene()
    fz = {"arms": {"A6-px": {"params": {"tau": 0.2}}, "A6-px@T": {"params": {"tau": 0.3}},
                   "C6x": {"params": {"sigma_c": 0.25, "q_hi": 0.75, "sigma_g": 1.0, "k": 0.5}}}}
    out = X.predict_X(stack, fz)
    assert set(out) == {"A6-px", "A6-px@T", "C6x"} and all(v.dtype == np.int32 and v.shape == (8, 8) for v in out.values())
    assert np.array_equal(out["A6-px"], X.segment_a6px(stack, 0.2)) and out["A6-px"].max() == 3
    assert np.array_equal(out["A6-px@T"], X.segment_a6px(stack, 0.3)) and out["A6-px@T"].max() == 2
    assert np.array_equal(out["C6x"], cews.segment_c6(stack, 0.25, 0.75, 1.0, 0.5))
    with pytest.raises(KeyError):
        X.predict_X(stack, {"arms": {"A6-px": fz["arms"]["A6-px"]}})
    paths = X.write_x_labels(root, "AT_001", out)
    names = sorted(p.parent.name for p in paths)
    assert names == ["A6px", "A6px_at_T", "C6x"]
    with np.load(paths[0]) as z:
        assert z["labels"].dtype == np.int32
    cj = X.write_x_chips_json(root, ["AT_001"], {"AT_001": [1.0, 2.0]}, {})
    assert json.loads(cj.read_text())["arms"] == ["A6-px", "A6-px@T", "C6x"]
    assert all(str(p).startswith(str(C.AtPaths(root).predictions_dir / "X")) for p in paths + [cj])
    assert not C.AtPaths(root).out_val.exists()


# ------------------------------------------------------------------ extension decided before any extension score
def test_no_score_of_an_unopened_extension_side_exists(root, monkeypatch):
    ids, sl, ml = stacks_and_masks()
    set_worklog(root)
    set_rows(root, "R42")
    ext = json.loads((_ROOT / "configs" / "grids-full.json").read_text())["extension"]["trackA"]["tau"]
    scored = []
    real = X.count_vector
    monkeypatch.setattr(X, "count_vector", lambda lab, m: (scored.append(1), real(lab, m))[1])
    sel = X.select_tau_side(root, "fr", ids, sl, ml, ext)
    # the scene needs only the low side (span trigger): 37 base + 6 low values per chip, never the 6 high ones
    assert [t["side"] for t in sel["extension"]["triggers"]] == ["low"]
    assert len(scored) == 3 * (37 + 6)
    with np.load(C.AtPaths(root).fr_a6px / "counts.npz") as z:
        assert z["counts"].shape == (3, 43, 5) and z["taus"].max() < 1e3 + 1e-9
    # the pass-1 file holds only base-grid facts, and was written from the base columns
    p1 = json.loads((C.AtPaths(root).fr_a6px / "selection_pass1.json").read_text())
    assert p1["taus_base"] == pytest.approx(list(X.TAU_BASE))


# ------------------------------------------------------------------ the command line
def build_full_root(tmp_path, n=3):
    r = tmp_path
    (r / "docs").mkdir(exist_ok=True)
    (r / "configs" / "at").mkdir(parents=True, exist_ok=True)
    ids = [f"AT_{i:03d}" for i in range(n)]
    fr = [f"FR_{i:03d}" for i in range(n)]
    ext = json.loads((_ROOT / "configs" / "grids-full.json").read_text())["extension"]
    grids = {"extension": ext}
    (r / "configs" / "grids-full.json").write_text(json.dumps(grids))
    (r / "configs" / "at" / "grids-full.json").write_text(json.dumps(grids))
    (r / "configs" / "chipsets.json").write_text(json.dumps({"scored": {"ids": fr}, "lf": {"ids": fr}}))
    at_lf = [f"AT_{i:03d}" for i in range(8)]
    (r / "configs" / "at" / "chipsets.json").write_text(json.dumps({"scored": {"ids": ids}, "lf": {"ids": at_lf}}))
    (r / "configs" / "at" / "grids-full-ext.json").write_text(json.dumps(
        {"arms": {"C6": {"axes_eff": {"sigma_c": [1.0], "q_hi": [0.9], "sigma_g": [1.0], "k": [0.5, 1.0]}}}}))
    (r / "docs" / "worklog.md").write_text("A6-px probe 2026-12-05: mean 0.0 s per chip (first 6 AT LF chips)\n")
    (r / "configs" / "label_touch.json").write_text(json.dumps([{"id": i} for i in ("R37", "R42", "R43")]))
    return r


def snapshot(r):
    return {str(p.relative_to(r)) for p in Path(r).rglob("*") if p.is_file()}


def cli(r, step, capsys, **kw):
    stack, fa, fb = scene()
    field = np.zeros((8, 8), dtype=np.int32)
    field[fa], field[fb] = 2, 3

    @dataclass
    class M:
        extent: np.ndarray
        field_id: np.ndarray

    m = M(field > 0, field)
    kw.setdefault("stack_loader", lambda fid: stack)
    kw.setdefault("mask_loader", lambda fid: m)
    rc = X.main([step, "--root", str(r), "--date", "2026-12-05"], guard=lambda root: None, check_conditions=False, **kw)
    cap = capsys.readouterr()
    return rc, cap.out, cap.err


def test_probe_line_format_exact():
    assert X.probe_lines(3.14, "2026-12-05") == ["A6-px probe 2026-12-05: mean 3.1 s per chip (first 6 AT LF chips)"]
    assert X.probe_lines(41.26, "2026-12-05") == [
        "A6-px probe 2026-12-05: mean 41.3 s per chip (first 6 AT LF chips)",
        "A6-px dropped (probe guard) 2026-12-05: mean 41.3 s per chip > 30 s"]
    assert X.probe_lines(30.0, "d")[1:] == []  # exactly 30 s: no drop line


def test_cli_probe_on_synthetic_chips_prints_the_line_and_writes_only_the_timing(tmp_path, capsys):
    r = build_full_root(tmp_path)
    before = snapshot(r)
    rc, out, err = cli(r, "probe", capsys)
    assert rc == 0 and err == ""
    lines = out.splitlines()
    assert len(lines) == 1
    import re
    assert re.fullmatch(r"A6-px probe 2026-12-05: mean \d+\.\d s per chip \(first 6 AT LF chips\)", lines[0])
    assert snapshot(r) - before == {"results/at/a6px-probe/timing.json"}
    t = json.loads((r / "results/at/a6px-probe/timing.json").read_text())
    assert t["n_chips"] == 6 and t["drop"] is False
    assert AP.a6px_drop_allowed(r)


def test_cli_probe_prints_the_drop_line_only_above_30_s(tmp_path, capsys, monkeypatch):
    r = build_full_root(tmp_path)
    monkeypatch.setattr(X, "run_probe", lambda root, stacks, **k: {"mean_s": 41.26, "drop": True})
    rc, out, _ = cli(r, "probe", capsys)
    assert rc == 0 and out.splitlines() == [
        "A6-px probe 2026-12-05: mean 41.3 s per chip (first 6 AT LF chips)",
        "A6-px dropped (probe guard) 2026-12-05: mean 41.3 s per chip > 30 s"]


@pytest.mark.parametrize("step,row", [("probe", "R37"), ("select-fr", "R42"), ("select-at", "R43"), ("freeze", "R43")])
def test_cli_refuses_without_its_row_and_writes_nothing(tmp_path, capsys, step, row):
    r = build_full_root(tmp_path)
    rows = [{"id": i} for i in ("R37", "R42", "R43") if i != row]
    (r / "configs" / "label_touch.json").write_text(json.dumps(rows))
    before = snapshot(r)
    rc, out, err = cli(r, step, capsys)
    assert rc == 2 and "REFUSED" in err and row in err and out == ""
    assert snapshot(r) == before


def test_cli_ordering_refusals(tmp_path, capsys):
    r = build_full_root(tmp_path)
    (r / "docs" / "worklog.md").write_text("")  # no probe line
    for step in ("select-fr", "select-at"):
        rc, _, err = cli(r, step, capsys)
        assert rc == 2 and "A6-px probe" in err
    (r / "docs" / "worklog.md").write_text("A6-px probe 2026-12-05: mean 0.0 s per chip (first 6 AT LF chips)\n")
    rc, _, err = cli(r, "select-at", capsys)  # R43 before the French selection
    assert rc == 2 and "selection.json" in err
    rc, _, err = cli(r, "freeze", capsys)
    assert rc == 2 and "freeze needs" in err
    assert not (r / "results" / "at" / "a6px").exists() and not (r / "results" / "fr-a6px").exists()


def test_cli_end_to_end_select_fr_select_at_freeze_writes_only_allowed_folders(tmp_path, capsys):
    r = build_full_root(tmp_path)
    before = snapshot(r)
    rc, out, err = cli(r, "select-fr", capsys)
    assert rc == 0, err
    assert "R42 done: A6-px French tau 0.215443" in out
    new = snapshot(r) - before
    assert new and all(p.startswith("results/fr-a6px/") for p in new)
    assert {"results/fr-a6px/selection.json", "results/fr-a6px/extension_runs.jsonl"} <= new
    rc, out, err = cli(r, "select-fr", capsys)  # a second run is refused
    assert rc == 2 and "already" in err
    before2 = snapshot(r)
    rc, out, err = cli(r, "select-at", capsys)
    assert rc == 0, err
    assert "R43 done" in out
    new2 = snapshot(r) - before2
    assert new2 and all(p.startswith("results/at/a6px/") for p in new2)
    assert not (r / "results" / "at" / "val").exists()
    before3 = snapshot(r)
    rc, out, err = cli(r, "freeze", capsys)
    assert rc == 0, err
    assert snapshot(r) - before3 == {"results/at/a6px/a6px_frozen_copy.json"}
    assert "copies it to" in out and "configs/at/a6px_frozen.json" in out
    doc = json.loads((r / "results/at/a6px/a6px_frozen_copy.json").read_text())
    assert doc["arms"]["A6-px@T"]["params"]["tau"] == pytest.approx(10 ** (-3 + 14 / 6))
    assert not (r / "configs" / "at" / "a6px_frozen.json").exists()  # the project lead copies it
    # after a selection exists, the probe is refused (before any score only)
    rc, _, err = cli(r, "probe", capsys)
    assert rc == 2 and "belongs before any A6-px score" in err


def test_default_guard_runs_entry_guard_then_installs_the_hook(tmp_path, monkeypatch):
    from atpk import at_download
    calls = []
    monkeypatch.setattr(C, "require_not_unsealed", lambda root: calls.append("unsealed"))
    monkeypatch.setattr(AP, "entry_guard", lambda root: calls.append("entry_guard"))
    monkeypatch.setattr(at_download, "load_records", lambda root: calls.append("records") or [])
    monkeypatch.setattr(at_download, "val_records", lambda root, recs: [])
    monkeypatch.setattr(C, "install_audit_hook", lambda ctx: calls.append("hook"))
    X.default_guard(tmp_path)
    assert calls == ["unsealed", "entry_guard", "records", "hook"]


def test_main_runs_the_guard_first_and_a_guard_refusal_stops_everything(tmp_path, capsys):
    r = build_full_root(tmp_path)
    seen = []

    def bad_guard(root):
        seen.append(root)
        raise C.AtRefusal("UNSEALED")

    rc = X.main(["select-fr", "--root", str(r)], guard=bad_guard, stack_loader=lambda f: 1 / 0,
                mask_loader=lambda f: 1 / 0)
    assert rc == 2 and seen == [r] and "UNSEALED" in capsys.readouterr().err
    assert not (r / "results").exists()


def test_c6x_counts_serial_equals_parallel_two_workers():
    """FIX 8: the per-chip counts do not depend on the number of workers; chips differ, so a mis-ordered pool shows."""
    ids, _, ml = stacks_and_masks(5)
    base, _, _ = scene()

    def sl(fid):
        rng = np.random.default_rng(int(fid[-3:]))
        return np.asarray(base, dtype=np.float64) + rng.normal(0.0, 0.05, size=np.shape(base))

    axes = {"sigma_c": [1.0], "q_hi": [0.9], "sigma_g": [1.0], "k": [0.5, 1.0]}
    grid = X.c6x_grid(axes)
    cfgs = X.c6x_configs(grid)
    serial = X.c6x_counts(ids, sl, ml, grid, cfgs, workers=1)
    par = X.c6x_counts(ids, sl, ml, grid, cfgs, workers=2)
    assert serial.shape == (5, len(cfgs), len(X.COUNT_NAMES))
    assert np.array_equal(serial, par)
    assert len({tuple(serial[i].ravel()) for i in range(5)}) > 1  # the chips really differ
    assert X.MAX_WORKERS == 6
