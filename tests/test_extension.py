"""D2-D5 and D15: the one logged grid extension, the extension cost cap, the refusal to run twice."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fieldseg import frozen_run, protocol, select as S  # noqa: E402
import driver_helpers as H  # noqa: E402

BASE = json.loads((ROOT / "configs" / "grids.json").read_text())
G = S.build_grids_full(BASE, H.ALL_ARMS)
SPAN_OK = {"max_median": 5000.0, "min_median": 2.0}


def plan(arm, chosen, span=SPAN_OK, cut=False, grid=None):
    return S.extension_plan(arm, grid or S.base_axes(arm, G, False), {"chosen": chosen}, span, G["extension"][S.FAMILY[arm]], cut)


def test_D2_edge_triggers_and_effective_grid():
    p = plan("A6", {"N": 3000, "m0": 0.05, "tau": 1000.0})
    assert [(t["axis"], t["side"]) for t in p["triggers"]] == [("m0", "low"), ("tau", "high")]
    assert p["n_eff"] == 3 * 4 * 43 == 516 and p["n_new"] == 183
    assert p["axes_eff"]["tau"][-6:] == G["extension"]["trackA"]["tau"]["high"] and p["axes_eff"]["m0"][0] == G["extension"]["trackA"]["m0"]["low"][0]


def test_D3_bounded_axes_are_flagged_never_extended():
    c6 = plan("C6", {"sigma_c": 1.0, "q_hi": 0.95, "sigma_g": 2.0, "k": 2.0 ** 0.5})
    assert "edge-limited (bounded axis q_hi)" in c6["flags"] and "q_hi" not in c6["new"]
    a1 = plan("A1", {"month": 5, "N": 3000, "m0": 0.16, "tau": 1.0})
    assert a1["n_new"] == 0 and "month" not in a1["new"]
    km = plan("KM", {"k": 2, "a": 1})
    assert "edge-limited (bounded axis k)" in km["flags"] and "edge-limited (bounded axis a)" in km["flags"]
    assert km["n_new"] == 0


def test_D4_span_trigger_uses_counts_and_the_n6000_cut():
    p = plan("A6", {"N": 3000, "m0": 0.16, "tau": 1.0}, {"max_median": 900.0, "min_median": 3.0})
    assert [(t["axis"], t["side"]) for t in p["triggers"]] == [("tau", "low")]
    cut_grid = S.base_axes("A6", G, True)
    a6 = plan("A6", {"N": 3000, "m0": 0.16, "tau": 1.0}, cut=True, grid=cut_grid)
    a1 = plan("A1", {"month": 1, "N": 1500, "m0": 0.16, "tau": 1.0}, cut=True, grid={**S.base_axes("A1", G, True)})
    for q in (a6, a1):
        assert "N" not in q["new"] and "N cut by cost rule" in q["flags"] and not any(f.startswith("edge-limited (N") for f in q["flags"])
    assert "control grid cut by cost rule" in a1["flags"] and "control grid cut by cost rule" not in a6["flags"]
    km = plan("KM", {"k": 5, "a": 4}, {"max_median": 400.0, "min_median": 50.0})
    assert [(t["axis"], t["side"]) for t in km["triggers"]] == [("k", "high")] and any(f.startswith("span-limited") for f in km["flags"])


def _timings(plans):
    return {"t_log": {S.log_key(n, m): 2.0 for n in (750, 1500, 3000, 6000, 12000) for m in (0.05 / 10 ** 0.5, 0.05, 0.16, 0.5, 0.5 * 10 ** 0.5)},
            "t_cfg": {"C6": 0.03, "E1": 0.03, "B": 0.03}, "t_fit": {"KM": {13: 1.0, 14: 1.0}, "GMM": {13: 2.0, 14: 2.0}}, "t_mmu": 0.1, "t_score": 0.0031}


def test_extension_cost_cut_order_is_fixed_and_never_halts():
    chosen = {"A6": {"N": 1500, "m0": 0.05, "tau": 0.001}, "A1": {"month": 0, "N": 1500, "m0": 0.05, "tau": 0.001},
              "C6": {"sigma_c": 1.0, "q_hi": 0.85, "sigma_g": 1.0, "k": 2.0 ** -7}, "E1": {"month": 0, "sigma_c": 1.0, "q_hi": 0.85, "sigma_g": 1.0, "k": 2.0 ** -7},
              "B": {"sigma_g": 1.0, "k": 2.0 ** -7}, "KM": {"k": 12, "a": 49}, "GMM": {"k": 12, "a": 49}}
    plans = {a: plan(a, c, {"max_median": 5000.0, "min_median": 2.0}) for a, c in chosen.items()}
    t = _timings(plans)
    free = S.extension_cost_plan(plans, t, cap_min=10 ** 9)
    assert free["steps"] == [] and free["final_min"] == free["initial_min"] > 0
    tight = S.extension_cost_plan(plans, t, cap_min=0.0)
    names = [s["step"] for s in tight["steps"]]
    assert names[:3] == ["1 E1's extension", "2 B's extension", "3 KM's and GMM's extensions"] and names[-1].startswith("10 A6")
    assert tight["plans"]["E1"]["n_new"] == 0 and tight["plans"]["A6"]["n_new"] > 0 and tight["plans"]["A1"]["n_new"] == 0
    assert all(s["projection_min"] <= s["before_min"] + 1e-9 for s in tight["steps"][:-1])
    assert any("cut by cost rule" in f for f in tight["plans"]["E1"]["flags"])
    assert tight["final_min"] > 0


# ----------------------------------------------------------------------------- the real scripts on the synthetic project
@pytest.fixture(scope="module")
def pipe():
    return H.get_pipeline()


def _copy(tmp_path):
    return H.copy_pipeline(tmp_path / "proj")


def test_D5_second_run_exits_2(tmp_path, pipe):
    root = _copy(tmp_path)
    assert (root / "results/val-full/extension_runs.jsonl").read_text().count("\n") == 1
    r = H.run(root, "extend_grids.py", "--grids-sha256", H.sha(root / "configs/grids-full.json"))
    assert r.returncode == 2 and "runs once" in r.stderr


def test_extension_writes_the_ext_file_the_jsonl_line_and_extension_json(pipe):
    ext = pipe / "configs/grids-full-ext.json"
    line = json.loads((pipe / "results/val-full/extension_runs.jsonl").read_text().splitlines()[0])
    assert line["grids_ext_sha256"] == H.sha(ext) and set(line) == {"utc", "grids_ext_sha256", "triggers"}
    ej = json.loads((pipe / "results/val-full/extension.json").read_text())
    assert ej["grids_ext_sha256"] == line["grids_ext_sha256"] and "worst_case_minutes" in ej and "projected_minutes" in ej
    assert not (pipe / "configs/grids-full-ext.json.tmp").exists()
    protocol.check_single_extension(pipe, json.loads((pipe / "configs/frozen.json").read_text()))


def test_D15_rerun_after_deleting_the_ext_file_exits_2_and_a_different_extension_is_refused(tmp_path, pipe):
    root = _copy(tmp_path)
    g = H.sha(root / "configs/grids-full.json")
    (root / "configs/grids-full-ext.json").unlink()
    assert H.run(root, "extend_grids.py", "--grids-sha256", g).returncode == 2
    # delete both and rerun on different pass-1 data P': another trigger set, another hash
    (root / "results/val-full/extension_runs.jsonl").unlink()
    p1 = json.loads((root / "results/val-full/selection_pass1.json").read_text())
    p1["arms"]["A6"]["chosen"]["N"] = 40
    p1["arms"]["A6"]["span"] = {"max_median": 10.0, "min_median": 5.0, "reaches_1000": False, "reaches_10": True, "pass": False}
    (root / "results/val-full/selection_pass1.json").write_text(json.dumps(p1))
    assert H.run(root, "extend_grids.py", "--grids-sha256", g).returncode == 0
    h_new = H.sha(root / "configs/grids-full-ext.json")
    assert h_new != pipe_hash(pipe)
    for n in ("selection.json", "span.json"):
        (root / "results/val-full" / n).rename(root / "results/val-full" / (n + ".bak"))
    r = H.run(root, "select_params.py", "--grids-sha256", g, "--grids-ext-sha256", h_new, "--frozen-path", str(root / "configs/frozen_x.json"))
    assert r.returncode == 2 and "worklog hash" in r.stderr, r.stderr[-300:]
    for n in ("selection.json", "span.json"):
        (root / "results/val-full" / (n + ".bak")).rename(root / "results/val-full" / n)
    with pytest.raises(protocol.ProtocolError, match="worklog"):
        frozen_run.verify_frozen(root, root / "configs/frozen.json", root / "results/val-full")


def pipe_hash(pipe):
    return H.sha(pipe / "configs/grids-full-ext.json")


def test_extend_complete_renames_only_the_recorded_tmp(tmp_path, pipe):
    root = _copy(tmp_path)
    ext = root / "configs/grids-full-ext.json"
    tmp = root / "configs/grids-full-ext.json.tmp"
    ext.rename(tmp)
    g = H.sha(root / "configs/grids-full.json")
    assert H.run(root, "extend_grids.py", "--grids-sha256", g, "--complete").returncode == 0 and ext.exists()
    ext.rename(tmp)
    tmp.write_text(tmp.read_text() + " ")
    assert H.run(root, "extend_grids.py", "--grids-sha256", g, "--complete").returncode == 2


def test_the_sweep_extension_refuses_without_the_worklog_line(tmp_path, pipe):
    root = _copy(tmp_path)
    (root / "docs/worklog.md").write_text("# Worklog\n")
    r = H.run(root, "sweep_val.py", "--grids-sha256", H.sha(root / "configs/grids-full.json"), "--extension", "--grids-ext-sha256",
              H.sha(root / "configs/grids-full-ext.json"))
    assert r.returncode == 2 and "worklog" in r.stderr
