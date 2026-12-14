"""Arm registry, grids, selection over xarray (D6), registry independence (D7), cost rule (D8), chip sets (D1),
sweep labellings equal the frozen segmentation, worker-count determinism."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from fieldseg import aggregate as A, features as F, io, select as S, xlayer  # noqa: E402
import driver_helpers as H  # noqa: E402

BASE = json.loads((ROOT / "configs" / "grids.json").read_text())
GRIDS = S.build_grids_full(BASE, H.ALL_ARMS)
EXPECTED = {"A6": 333, "A1": 1998, "Amean": 333, "C6": 378, "E1": 2268, "B": 63, "KM": 66, "GMM": 66}


def test_master_table_config_counts():
    for arm, n in EXPECTED.items():
        ax = S.arm_axes(arm, GRIDS)
        assert len(S.enumerate_grid(arm, ax)) == n, arm
    assert S.lf_base_axes("KM-LF", GRIDS) == {"k": list(range(2, 13))}
    assert set(S.TUNED) == set(EXPECTED) and S.ARMS["E1"].tier == 3 and S.ARMS["KM"].tier == 2


def test_grids_full_values_are_the_section_10_4_expressions():
    import math
    ext = GRIDS["extension"]
    assert ext["trackA"]["m0"]["low"] == [float(0.05 / math.sqrt(10))] and ext["trackA"]["m0"]["high"] == [float(0.5 * math.sqrt(10))]
    assert ext["trackA"]["tau"]["low"] == [float(10.0 ** (-4 + j / 6)) for j in range(6)]
    assert ext["trackA"]["tau"]["high"] == [float(10.0 ** (3 + j / 6)) for j in range(1, 7)]
    assert ext["c6"]["k"]["low"] == [2.0 ** (-8.0), 2.0 ** (-7.5)] and ext["c6"]["k"]["high"] == [2.0 ** 3.5, 16.0]
    assert ext["cluster"]["k"] == {"low": None, "high": [13, 14]} and ext["cluster"]["a"] == {"low": None, "high": [100]}
    assert ext["c6"]["q_hi"] == {"low": [0.80], "high": None}
    assert json.loads(json.dumps(GRIDS)) == GRIDS  # JSON round trip keeps every float


def _random_counts(arm, grid, n_chips, seed):
    rng = np.random.default_rng(seed)
    lens = [len(v) for v in grid.values()]
    c = rng.integers(0, 60, size=(n_chips, *lens, 5)).astype(np.int64)
    c[..., 4] = rng.integers(1, 3000, size=(n_chips, *lens))
    return c


def _numpy_select(arm, grid, counts):
    spec = S.ARMS[arm]
    enum = S.enumerate_grid(arm, grid)
    flat = counts.reshape(counts.shape[0], len(enum), 5)
    s = flat.sum(axis=0)
    t = {k: s[:, i].astype(float) for i, k in enumerate(("TP", "FP_masked", "FP_unmasked", "FN"))}
    f1 = np.asarray(A.METRICS["F1_masked"](t), dtype=np.float64)
    med = np.median(flat[..., 4], axis=0)
    keys = []
    for ax, d in spec.tie_keys:
        v = np.array([e[spec.axes.index(ax)] for e in enum], dtype=float)
        keys.append(-v if d == "desc" else v)
    return S.argmax_with_ties(f1, med, keys), f1


@pytest.mark.parametrize("arm", sorted(EXPECTED))
def test_D6_xarray_selection_equals_numpy_selection(arm):
    grid = S.arm_axes(arm, GRIDS)
    counts = _random_counts(arm, grid, 5, seed=hash(arm) % 1000)
    # ties are common with small counts: that is the point
    da = xlayer.counts_dataset(counts, [f"c{i}" for i in range(5)], grid)
    sel = S.select_arm(da, arm)
    i, f1 = _numpy_select(arm, grid, counts)
    assert sel["flat_index"] == i and np.array_equal(sel["F1"], f1)
    assert sel["chosen"] == dict(zip(S.ARMS[arm].axes, S.enumerate_grid(arm, grid)[i]))


def test_D6_on_an_assembled_effective_grid():
    grid = S.arm_axes("A6", GRIDS)
    plan = S._finalize_plan("A6", grid, {"m0": {"low": [0.0158], "high": []}, "tau": {"high": [1500.0, 2000.0, 3000.0, 5000.0, 7000.0, 10000.0]}}, [], [])
    names = list(S.ARMS["A6"].axes)
    eff = {n: plan["axes_eff"][n] for n in names}
    full = _random_counts("A6", eff, 4, seed=3)
    bidx = [tuple(plan["base_pos"][a][i] for a, i in zip(names, ix)) for ix in S.index_grid([len(grid[n]) for n in names])]
    nidx = [ix for ix in S.index_grid([len(eff[n]) for n in names]) if any(ix[k] in set(plan["new_pos"][n]) for k, n in enumerate(names))]
    parts = [(np.stack([full[(slice(None), *b)] for b in bidx], axis=1), bidx), (np.stack([full[(slice(None), *b)] for b in nidx], axis=1), nidx)]
    da = xlayer.assemble_effective(parts, list("abcd"), eff)
    assert plan["n_eff"] == 3 * 4 * 43 == 516 and plan["n_new"] == 516 - 333 == 183
    sel = S.select_arm(da, "A6")
    i, f1 = _numpy_select("A6", eff, full)
    assert sel["flat_index"] == i and np.array_equal(sel["F1"], f1)


def test_D7_a6_selection_does_not_depend_on_the_other_registered_arms(monkeypatch):
    grid = S.arm_axes("A6", GRIDS)
    da = xlayer.counts_dataset(_random_counts("A6", grid, 4, 11), list("abcd"), grid)
    full = S.select_arm(da, "A6")
    core = {k: v for k, v in S.ARMS.items() if v.tier == 1}
    monkeypatch.setattr(S, "ARMS", core)
    only = S.select_arm(da, "A6")
    assert full["flat_index"] == only["flat_index"] and np.array_equal(full["F1"], only["F1"])


def test_D8_cost_plan_cases():
    r = S.cost_plan({"core": 150, "E1": 90, "B": 10, "GMM": 30, "KM": 20}, 0)
    assert r["removals"] == ["E1"] and r["totals"] == [210] and r["core_cut"] is None and not r["halt"]
    r = S.cost_plan({"core": 200, "E1": 30, "B": 20, "GMM": 40, "KM": 10}, 0)
    assert r["removals"] == ["E1", "B", "GMM"] and r["totals"] == [270, 250, 210] and "KM" in r["arms_run"]
    r = S.cost_plan({"core": 260, "E1": 10, "B": 5, "GMM": 5, "KM": 5}, 200)
    assert r["removals"] == ["E1", "B", "GMM", "KM", "N 6000"] and r["totals"] == [275, 270, 265, 260, 200]
    assert r["core_cut"] == "N = 6000 dropped (cost rule)" and r["arms_run"] == ["core"] and not r["halt"]
    r = S.cost_plan({"core": 260, "E1": 10, "B": 5, "GMM": 5, "KM": 5}, 250)
    assert r["halt"] and "escalate" in r["message"]


def test_D1_chip_sets_from_images_and_preflight(tmp_path, make_nc):
    import chipsets as CS

    def dead(b2, b3, b4, b8):
        b8[:, 5, 5] = 0.0

    ids = ["FR_1", "FR_2", "FR_3", "FR_4"]
    for i in ids:
        make_nc(tmp_path / f"{i}_S2_10m_256.nc", edit=dead if i == "FR_3" else None)
    pre = tmp_path / "pre.json"
    pre.write_text(json.dumps({"per_chip": [{"file_id": i, "empty": i == "FR_2"} for i in ids]}))
    cs = CS.build(ids, lambda f: tmp_path / f"{f}_S2_10m_256.nc", pre, expected_excluded=["FR_3"])
    assert cs["lf"]["ids"] == ["FR_1", "FR_2", "FR_4"] and cs["lf"]["n"] == 3
    assert cs["scored"]["ids"] == ["FR_1", "FR_4"] and cs["lf_only"]["ids"] == ["FR_2"] and cs["empty_lf"] == ["FR_2"]
    assert cs["lf"]["sha256"] == S.ids_sha256(["FR_1", "FR_2", "FR_4"]) and cs["chip_rule_exclusions"] == {"FR_3": 1}
    assert set(cs["centres"]) == {"FR_1", "FR_2", "FR_4"}
    with pytest.raises(SystemExit, match="HALT"):
        CS.build(ids, lambda f: tmp_path / f"{f}_S2_10m_256.nc", pre, expected_excluded=["FR_9"])


def test_dryrun_subset_rule():
    import chipsets as CS
    lf = [f"FR_{i}" for i in range(1, 30)] + ["FR_16124"]
    full = {"lf": CS._block(lf), "scored": CS._block([i for i in lf if i not in ("FR_5", "FR_16124")]), "empty_lf": ["FR_5"],
            "guard_failed": ["FR_16124"], "centres": {i: [0, 0] for i in lf}}
    sub = CS.dryrun_subset(full)
    assert len(sub["lf"]["ids"]) == 10 and "FR_16124" in sub["lf"]["ids"] and "FR_5" in sub["lf"]["ids"]
    assert sub["scored"]["n"] == 8 and sub["lf_only"]["ids"] == ["FR_16124", "FR_5"] or sorted(sub["lf_only"]["ids"]) == ["FR_16124", "FR_5"]


def test_labelings_follow_enumeration_order_and_equal_the_frozen_segmentation(tmp_path):
    from fieldseg import frozen_run

    H.write_chip(tmp_path / "FR_1_S2_10m_256.nc", 0)
    chip = io.load_chip(tmp_path / "FR_1_S2_10m_256.nc")
    stack = F.ndvi_stack(chip)
    g = H.tiny_grids(H.ALL_ARMS)
    data = S.ChipData(stack)
    fz = {"arms": {}}
    for arm in ("A6", "A1", "Amean", "C6", "E1", "B"):
        ax = S.arm_axes(arm, g)
        got = list(S.labelings(arm, ax, data))
        assert [i for i, _ in got] == S.index_grid([len(v) for v in ax.values()]), arm
        pick = len(got) // 2 + 1
        idx, lab = got[pick]
        params = {a: ax[a][i] for a, i in zip(S.ARMS[arm].axes, idx)}
        fz["arms"][arm] = {"params": params}
        out = frozen_run.segment_frozen(chip, stack, {"arms": {"A6": {"params": {"N": 40, "m0": 0.5, "tau": 1.0}}, arm: {"params": params}}})
        assert np.array_equal(out[arm], lab), arm
    for arm in ("KM", "GMM"):
        ax = S.arm_axes(arm, g)
        got = list(S.cluster_labelings(arm, ax, data))
        assert [i for i, _ in got] == S.index_grid([len(v) for v in ax.values()])
        for idx, lab in got[::4]:
            params = {"k": ax["k"][idx[0]], "a": ax["a"][idx[1]]}
            out = frozen_run.segment_frozen(chip, stack, {"arms": {"A6": {"params": {"N": 40, "m0": 0.5, "tau": 1.0}}, arm: {"params": params}}})
            assert np.array_equal(out[arm], lab), (arm, params)


def test_counts_do_not_depend_on_the_number_of_workers(tmp_path):
    arms = ["A6", "A6-LF", "C6", "C6-LF-Esp", "KM", "KM-LF"]
    outs = []
    for w in (1, 2):
        root = H.make_project(tmp_path / f"w{w}", arms)
        g = H.sha(root / "configs" / "grids-full.json")
        H.run(root, "sweep_val.py", "--probe", "--grids-sha256", g, check=True)
        H.run(root, "sweep_val.py", "--grids-sha256", g, "--workers", str(w), check=True)
        outs.append(root)
    for arm in ("A6", "C6", "KM"):
        for fid in ("FR_1001", "FR_1002", "FR_1003"):
            a = np.load(outs[0] / "results/val-full/sweep" / arm / f"{fid}.npz")
            b = np.load(outs[1] / "results/val-full/sweep" / arm / f"{fid}.npz")
            assert np.array_equal(a["counts"], b["counts"]) and a["counts"].dtype == np.int64
    for arm in ("A6LF", "C6LFEsp", "KMLF"):
        a = np.load(outs[0] / "results/val-full/sweep/LF" / arm / "FR_1004.npz")
        b = np.load(outs[1] / "results/val-full/sweep/LF" / arm / "FR_1004.npz")
        for k in a.files:
            if k not in ("timing_json", "key", "grids_sha256"):
                assert np.array_equal(a[k], b[k], equal_nan=True), (arm, k)
    # the key does not cover the timings, and refuses another code version
    assert str(np.load(outs[0] / "results/val-full/sweep/A6/FR_1001.npz")["key"]) == str(np.load(outs[1] / "results/val-full/sweep/A6/FR_1001.npz")["key"])


def test_resume_key_refuses_outputs_of_other_code(tmp_path):
    arms = ["A6", "A6-LF"]
    root = H.make_project(tmp_path / "p", arms)
    g = H.sha(root / "configs" / "grids-full.json")
    H.run(root, "sweep_val.py", "--probe", "--grids-sha256", g, check=True)
    H.run(root, "sweep_val.py", "--grids-sha256", g, "--workers", "1", check=True)
    assert H.run(root, "sweep_val.py", "--grids-sha256", g, "--assemble").returncode == 0
    p = root / "src" / "fieldseg" / "trackb.py"
    p.write_text(p.read_text() + "\n# a change to a key file\n")
    r = H.run(root, "sweep_val.py", "--grids-sha256", g, "--assemble")
    assert r.returncode != 0 and "key differs" in (r.stderr + r.stdout)
    r = H.run(root, "select_lf.py", "--grids-sha256", g)
    assert r.returncode != 0 and "key differs" in (r.stderr + r.stdout)
