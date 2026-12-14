"""Tests for contrasts.py (build-spec-full.md Sections 9.3-9.5). Synthetic tables, no data."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import aggregate as A  # noqa: E402
from fieldseg import contrasts as C  # noqa: E402


def tab(*tfn):
    rows = [{"TP": tp, "FP_masked": fp, "FP_unmasked": fp + 1, "FN": fn} for tp, fp, fn in tfn]
    return A.stack_tuples(rows)


def make(n=30, seed=0, tp_mu=5, shift=0):
    rng = np.random.default_rng(seed)
    return tab(*[(int(rng.poisson(tp_mu)) + shift, int(rng.poisson(3)), int(rng.poisson(3))) for _ in range(n)])


def test_holm_family_constant():
    assert C.HOLM_FAMILY == (("A6", "Amean"), ("Amean", "A1"), ("A6", "C6"))


def test_descriptive_pairs_order_and_filter():
    tier1 = {"A6", "A6-LF", "C6", "C6-LF", "C6-LF-Esp", "FG", "FS", "A1", "Amean"}
    assert C.descriptive_pairs(tier1) == (
        ("A6", "A6-LF"), ("C6", "C6-LF-Esp"), ("A6-LF", "C6-LF-Esp"), ("A6-LF", "C6-LF"),
        ("A6", "FG"), ("A6", "FS"))
    assert C.descriptive_pairs({"A6"}) == ()
    full = tier1 | {"KM", "GMM", "KM-LF", "GMM-LF", "SKW", "B", "E1"}
    got = C.descriptive_pairs(full)
    assert got[6:] == (("A6", "KM"), ("A6", "GMM"), ("KM", "KM-LF"), ("GMM", "GMM-LF"), ("A6", "SKW"),
                       ("B", "C6"), ("A6", "B"), ("C6", "E1"))
    # Tier 3 not built: no B or E1 pair
    assert not any("B" in p or "E1" in p for p in C.descriptive_pairs(full - {"B", "E1"}))


def test_descriptive_pairs_like_for_like_rows_come_first():
    built = {"A6", "A6-LF", "A6@base", "C6", "C6-LF-Esp", "KM", "KM-LF", "KM@base"}
    assert C.descriptive_pairs(built) == (
        ("A6@base", "A6-LF"), ("A6", "A6-LF"), ("C6", "C6-LF-Esp"), ("A6-LF", "C6-LF-Esp"),
        ("A6", "KM"), ("KM@base", "KM-LF"), ("KM", "KM-LF"))
    # X@base alone (X itself not built) still gives its like-for-like row
    assert C.descriptive_pairs({"A6@base", "A6-LF"}) == (("A6@base", "A6-LF"),)


def _frozen():
    return {"arms": {
        "A6": {"configs_searched_effective": 516, "configs_searched_base": 333, "free_axes": ["N", "m0", "tau"], "flags": []},
        "A1": {"configs_searched_effective": 1998, "free_axes": ["month", "N", "m0", "tau"],
               "flags": ["edge-limited (tau)", "N cut by cost rule"]},
        "Amean": {"configs_searched_effective": 333, "free_axes": ["N", "m0", "tau"], "flags": []},
        "C6": {"configs_searched_effective": 378, "configs_searched_base": 378,
               "free_axes": ["sigma_c", "q_hi", "sigma_g", "k"], "flags": ["edge-limited (bounded axis q_hi)"]},
        "E1": {"configs_searched_effective": 2268, "free_axes": ["month", "sigma_c", "q_hi", "sigma_g", "k"], "flags": []},
        "KM-LF": {"configs_searched_effective": 11, "free_axes": ["k"], "flags": []},
        "KM": {"configs_searched_effective": 66, "configs_searched_base": 66, "free_axes": ["k", "a"], "flags": []},
        "FG": {"configs_searched_effective": 0, "free_axes": [], "flags": []},
    }}


def test_budget_note_line_and_flags():
    fz = _frozen()
    n = C.budget_note(fz, "A6", "Amean")
    assert n.startswith("A6: 516 configs over 3 free axes (N, m0, tau); Amean: 333 configs over 3 free axes (N, m0, tau)")
    assert "design work" not in n and "Flags" not in n
    n = C.budget_note(fz, "A6", "C6")
    assert "C6: 378 configs over 4 free axes (sigma_c, q_hi, sigma_g, k)" in n
    assert "A6 also got design work that C6 did not" in n
    assert "C6: baseline under-searched" in n
    n = C.budget_note(fz, "A6", "A1")
    assert "A1: control under-searched" in n and "control grid cut by cost rule" in n
    assert "N cut by cost rule" in n
    assert "design work" not in C.budget_note(fz, "KM", "KM-LF")
    assert "FG: 0 configs over 0 free axes ()" in C.budget_note(fz, "A6", "FG")
    # E1 under-searched only matters on C6 - E1
    fz["arms"]["E1"]["flags"] = ["edge-limited (month)"]
    assert "E1: control under-searched" in C.budget_note(fz, "C6", "E1")
    assert "control under-searched" not in C.budget_note(fz, "A6", "Amean")
    # arm without an entry is named, not invented
    assert "B: no entry in frozen.json" in C.budget_note(fz, "B", "C6")


def test_budget_note_base_arms():
    fz = _frozen()
    assert "A6@base: 333 configs over 3 free axes (N, m0, tau)" in C.budget_note(fz, "A6@base", "A6-LF") \
        or "A6@base: 333" in C.budget_note(fz, "A6@base", "A6")
    n = C.budget_note(fz, "KM@base", "KM-LF")
    assert "KM@base: 11 configs over 1 free axes (k)" in n


def test_h1_four_clear_win_and_clear_loss():
    a6, a1 = make(40, 1, 8), make(40, 2, 5)
    n = 40
    idx = A.boot_indices(n, B=500)
    clusters = [list(range(i, min(i + 4, n))) for i in range(0, n, 4)]
    cidx = A.block_indices(len(clusters), B=500)
    r = C.h1_four(a6, a1, idx, clusters, cidx)
    assert r["verdict"] == "SUPPORTED" and r["outcomes"] == ["SUPPORTED"] * 4
    for k in ("tile_masked", "tile_unmasked", "block_masked", "block_unmasked"):
        assert set(r[k]) == {"point", "lo", "hi", "n_nan", "outcome"}
    assert r["n_clusters"] == 10 and r["largest_cluster"] == 4
    assert r["tile_masked"]["point"] == pytest.approx(A.pooled(a6, "F1_masked") - A.pooled(a1, "F1_masked"))
    r = C.h1_four(a1, a6, idx, clusters, cidx)
    assert r["verdict"] == "REVERSED"
    r = C.h1_four(a1, a1, idx, clusters, cidx)
    assert r["verdict"] == "NULL" and r["tile_masked"]["lo"] == 0 == r["tile_masked"]["hi"]
    # validation wording: outcomes are null
    r = C.h1_four(a6, a1, idx, clusters, cidx, declare=False)
    assert r["verdict"] is None and all(r[k]["outcome"] is None for k in ("tile_masked", "block_unmasked"))


def test_h1_four_least_favourable_picks_the_weakest_of_four():
    # masked clearly supports, unmasked CI contains 0: verdict NULL
    n = 30
    a6 = {"TP": np.full(n, 6.0), "FP_masked": np.full(n, 1.0), "FP_unmasked": np.full(n, 6.0), "FN": np.full(n, 1.0)}
    a1 = {"TP": np.full(n, 3.0), "FP_masked": np.full(n, 1.0), "FP_unmasked": np.full(n, 1.0), "FN": np.full(n, 4.0)}
    # unmasked F1: a6 12/(12+6+1)=0.63; a1 6/(6+1+4)=0.55: still SUPPORTED with zero variance. Make them equal:
    a1["FP_unmasked"] = np.full(n, 6.0)
    a1["TP"], a1["FN"] = np.full(n, 6.0), np.full(n, 1.0)
    a1["FP_masked"] = np.full(n, 6.0)  # masked: a6 better; unmasked: identical
    idx = A.boot_indices(n, B=200)
    clusters = [[i] for i in range(n)]
    r = C.h1_four(a6, a1, idx, clusters, A.block_indices(n, B=200))
    assert r["tile_masked"]["outcome"] == "SUPPORTED" and r["tile_unmasked"]["outcome"] == "NULL"
    assert r["verdict"] == "NULL"


def test_holm_rows_structure_and_adjustment():
    tabs = {"A6": make(40, 1, 18), "Amean": make(40, 2, 6), "A1": make(40, 3, 6), "C6": make(40, 4, 5)}
    idx = A.boot_indices(40, B=800)
    rows = C.holm_rows(tabs, idx)
    assert [(r["a"], r["b"]) for r in rows] == list(C.HOLM_FAMILY)
    for r in rows:
        for mode in ("masked", "unmasked"):
            m = r[mode]
            assert m["lo_holm_ci"] <= m["lo"] + 1e-12 and m["hi_holm_ci"] >= m["hi"] - 1e-12  # wider CI
            assert 0 <= m["p_raw"] <= m["p_holm"] <= 1
            assert m["excludes_zero"] == (m["p_holm"] < 0.05)
    # recompute the masked p by hand
    reps = A._replicates(tabs["A6"], idx, "F1_masked") - A._replicates(tabs["Amean"], idx, "F1_masked")
    assert rows[0]["masked"]["p_raw"] == A.boot_p(reps)
    adj = A.holm([r["masked"]["p_raw"] for r in rows])
    assert [r["masked"]["p_holm"] for r in rows] == adj
    assert rows[0]["masked"]["excludes_zero"] is True and rows[0]["excludes_zero_both"] is True
    # Holm CI is the 1 - 0.05/3 percentile interval
    ok = reps[~np.isnan(reps)]
    lo, hi = np.percentile(ok, [100 * 0.05 / 6, 100 * (1 - 0.05 / 6)], method="linear")
    assert rows[0]["masked"]["lo_holm_ci"] == lo and rows[0]["masked"]["hi_holm_ci"] == hi


def test_holm_rows_identical_arms_are_not_significant():
    t = make(30, 5)
    rows = C.holm_rows({"A6": t, "Amean": t, "A1": t, "C6": t}, A.boot_indices(30, B=300))
    assert all(not r["masked"]["excludes_zero"] and r["masked"]["p_raw"] == 1.0 for r in rows)
    assert all(r["excludes_zero_both"] is False for r in rows)


def test_descriptive_rows():
    tabs = {"A6": make(25, 1, 8), "A6-LF": make(25, 2, 5)}
    idx = A.boot_indices(25, B=300)
    rows = C.descriptive_rows(tabs, idx, [("A6", "A6-LF")])
    assert len(rows) == 1 and rows[0]["a"] == "A6"
    p, lo, hi, nn = A.paired_delta_ci(tabs["A6"], tabs["A6-LF"], idx, "F1_unmasked")
    assert (rows[0]["unmasked"]["point"], rows[0]["unmasked"]["lo"], rows[0]["unmasked"]["hi"]) == (p, lo, hi)
    assert rows[0]["masked"]["lo"] > 0
    with pytest.raises(KeyError):
        C.descriptive_rows(tabs, idx, [("A6", "FG")])
    assert C.descriptive_rows(tabs, idx, []) == []


def _pp(n_chips=20, per=12, seed=0, gain=True):
    rng = np.random.default_rng(seed)
    chip = np.repeat(np.arange(n_chips), per)
    contrast = rng.random(chip.size)
    from fieldseg import strata
    cuts = strata.tertile_cuts(contrast)
    tert = strata.tertile_bin(contrast, cuts)
    m1 = rng.random(chip.size) < 0.5
    m6 = m1 | ((rng.random(chip.size) < 0.4) & (tert == 2 if gain else False))
    return {"chip": chip, "frame": np.zeros(chip.size, bool), "contrast": contrast, "tertile": tert,
            "matched_A6": m6, "matched_A1": m1}


def test_strata_rows_gain_in_one_tertile():
    pp = _pp()
    idx = A.boot_indices(20, B=1000)
    rows = C.strata_rows(pp, idx)
    assert [r["tertile"] for r in rows] == [0, 1, 2]
    assert sum(r["n_parcels"] for r in rows) == pp["chip"].size
    assert rows[0]["delta"] == 0 and rows[1]["delta"] == 0 and rows[2]["delta"] > 0
    assert rows[2]["delta"] == pytest.approx(rows[2]["recall_A6"] - rows[2]["recall_A1"])
    assert rows[2]["p_holm"] >= rows[2]["p_raw"]
    assert rows[0]["pattern_described"] is False  # lowest tertile shows nothing


def test_strata_rows_exclusions_and_pooling():
    pp = _pp(gain=False)
    pp["frame"][:30] = True
    pp["contrast"][30:40] = np.nan
    pp["tertile"][30:40] = -1
    rows = C.strata_rows(pp, A.boot_indices(20, B=200))
    assert sum(r["n_parcels"] for r in rows) == pp["chip"].size - 40
    # pooled recall = pooled TP / pooled parcels
    sel = (~pp["frame"]) & (pp["tertile"] == 1)
    assert rows[1]["recall_A6"] == pytest.approx(pp["matched_A6"][sel].sum() / sel.sum())
    with pytest.raises(KeyError):
        C.strata_rows({"chip": pp["chip"]}, A.boot_indices(20, B=10))


# ----------------------------------------------------------------------------- pins found by the mutation review (M08, M10, M11)
def _tab_indep_unmasked(n, seed, tp_mu):
    """FP_unmasked is NOT a fixed offset of FP_masked, so a masked/unmasked mix-up changes the numbers."""
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        fp = int(rng.poisson(3))
        rows.append({"TP": int(rng.poisson(tp_mu)), "FP_masked": fp, "FP_unmasked": fp + int(rng.poisson(6)),
                     "FN": int(rng.poisson(3))})
    return A.stack_tuples(rows)


def test_h1_four_block_computations_use_the_cluster_tables_and_cluster_indices():
    """M11: the block rows are exactly the paired CI of the cluster tables on the block indices."""
    n = 40
    t6, t1 = _tab_indep_unmasked(n, 1, 8), _tab_indep_unmasked(n, 2, 6)
    idx = A.boot_indices(n, B=400)
    clusters = [list(range(0, 15)), list(range(15, 22)), [22], [23, 24], list(range(25, 40))]
    assert len(clusters) != 10 and max(len(c) for c in clusters) > 1
    cidx = A.block_indices(len(clusters), B=400)
    assert not np.array_equal(cidx, idx[:, : len(clusters)])
    r = C.h1_four(t6, t1, idx, clusters, cidx)
    ct6, ct1 = A.cluster_table(t6, clusters), A.cluster_table(t1, clusters)
    for mode in ("masked", "unmasked"):
        p, lo, hi, nn = A.paired_delta_ci(ct6, ct1, cidx, f"F1_{mode}")
        assert (r[f"block_{mode}"]["point"], r[f"block_{mode}"]["lo"], r[f"block_{mode}"]["hi"]) == (p, lo, hi)
        p, lo, hi, nn = A.paired_delta_ci(t6, t1, idx, f"F1_{mode}")
        assert (r[f"tile_{mode}"]["point"], r[f"tile_{mode}"]["lo"], r[f"tile_{mode}"]["hi"]) == (p, lo, hi)


def test_holm_rows_unmasked_counterpart_is_computed_on_unmasked_f1():
    """M08: the unmasked p_raw and CI come from F1_unmasked, and differ from the masked ones here."""
    tabs = {"A6": _tab_indep_unmasked(40, 1, 12), "Amean": _tab_indep_unmasked(40, 2, 7),
            "A1": _tab_indep_unmasked(40, 3, 7), "C6": _tab_indep_unmasked(40, 4, 6)}
    idx = A.boot_indices(40, B=600)
    rows = C.holm_rows(tabs, idx)
    for r in rows:
        ta, tb = tabs[r["a"]], tabs[r["b"]]
        reps = A._replicates(ta, idx, "F1_unmasked") - A._replicates(tb, idx, "F1_unmasked")
        assert r["unmasked"]["p_raw"] == A.boot_p(reps)
        p, lo, hi, _ = A.paired_delta_ci(ta, tb, idx, "F1_unmasked")
        assert (r["unmasked"]["point"], r["unmasked"]["lo"], r["unmasked"]["hi"]) == (p, lo, hi)
    assert any(r["masked"]["point"] != r["unmasked"]["point"] for r in rows)


def test_strata_rows_holm_adjusts_across_the_three_tertiles():
    """M10: p_holm is the Holm adjustment of the three raw p; a raw p < 0.05 can be adjusted above 0.05, and then the
    pattern is not described (Section 9.5)."""
    rng = np.random.default_rng(0)
    n_chips, per = 20, 12
    from fieldseg import strata
    chip = np.repeat(np.arange(n_chips), per)
    contrast = rng.random(chip.size)
    tert = strata.tertile_bin(contrast, strata.tertile_cuts(contrast))
    m1 = rng.random(chip.size) < 0.5
    m6 = m1 | ((rng.random(chip.size) < 0.10) & (tert == 0))
    pp = {"chip": chip, "frame": np.zeros(chip.size, bool), "contrast": contrast, "tertile": tert,
          "matched_A6": m6, "matched_A1": m1}
    rows = C.strata_rows(pp, A.boot_indices(n_chips, B=1000))
    assert [r["p_holm"] for r in rows] == A.holm([r["p_raw"] for r in rows])
    assert rows[0]["p_raw"] < 0.05 <= rows[0]["p_holm"]
    assert rows[0]["excludes_zero"] is False and rows[0]["pattern_described"] is False


def test_budget_note_discloses_every_limiting_flag_of_either_side():
    """Spec gap closed by disclosure only: edge-, span- and extension-cut flags of the opponent reach the contrast."""
    fz = _frozen()
    fz["arms"]["KM"]["flags"] = ["span-limited (no k reaches <= 10 segments)", "edge-limited (a)", "choice unchanged by the extension"]
    fz["arms"]["B"] = {"configs_searched_effective": 63, "free_axes": ["sigma_g", "k"], "flags": ["extension cut by cost rule (B extension)"]}
    n = C.budget_note(fz, "A6", "KM")
    assert "KM: span-limited (no k reaches <= 10 segments)" in n and "KM: edge-limited (a)" in n
    assert "KM: opponent under-searched" in n and "choice unchanged" not in n
    n = C.budget_note(fz, "A6", "B")
    assert "B: extension cut by cost rule (B extension)" in n and "B: opponent under-searched" in n
    assert "opponent under-searched" not in C.budget_note(fz, "A6", "Amean")
    assert "opponent under-searched" not in C.budget_note(fz, "KM", "KM-LF")
    assert "KM: edge-limited (a)" in C.budget_note(fz, "KM", "KM-LF")
