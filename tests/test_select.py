"""Synthetic tests for src/fieldseg/select.py (spec Section 11, S1-S5) plus driver-seam checks."""

import ast
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fieldseg import select as S  # noqa: E402


def test_s1_espindola_terms():
    V, I, n = S.espindola_terms(np.array([[0.0, 2.0], [4.0, 4.0]])[..., None], np.array([[1, 1], [2, 2]]))
    assert V == pytest.approx(0.5) and I == pytest.approx(-1.0) and n == 2
    f = np.array([[0.0, 1.0, 5.0]])[..., None]
    V, I, n = S.espindola_terms(f, np.array([[1, 2, 3]]))
    assert V == pytest.approx(0.0, abs=1e-12) and I == pytest.approx(-3 / 28) and n == 3
    f2 = np.concatenate([f, np.full_like(f, 7.0)], axis=-1)
    V2, I2, _ = S.espindola_terms(f2, np.array([[1, 2, 3]]))
    assert I2 == pytest.approx(-3 / 56)
    V, I, n = S.espindola_terms(f, np.ones((1, 3), int))
    assert np.isnan(I) and n == 1


def test_s2_espindola_select():
    V = np.array([[1.0, 2.0, 3.0], [2.0, 2.0, 9.0]])
    I = np.array([[0.5, 0.1, 0.3], [0.2, 0.4, np.nan]])
    nseg = np.array([[5, 5, 5], [5, 5, 1]])
    m = S.espindola_select(V, I, nseg)
    assert np.allclose(m, [1.0, 0.75, 0.25])
    assert int(np.argmax(m)) == 0


def test_s3_ties():
    score = np.array([0.41234, 0.41231, 0.30])
    # both tie at 4 decimals: smaller median count wins
    assert S.argmax_with_ties(score, np.array([50, 40, 10]), [np.array([0, 0, 0])]) == 1
    # equal counts: larger N wins (key -N, smaller key wins)
    N = np.array([1500, 3000, 6000])
    assert S.argmax_with_ties(score, np.array([40, 40, 10]), [-N]) == 1
    # a clear maximum ignores keys
    assert S.argmax_with_ties(np.array([0.1, 0.5, 0.2]), np.array([1, 9, 1]), [np.array([0, 5, 0])]) == 1


def test_s4_code_hash(tmp_path):
    (tmp_path / "b.py").write_bytes(b"print(2)\n")
    (tmp_path / "a.py").write_bytes(b"print(1)\n")
    h, files = S.code_hash(tmp_path, ["b.py", "a.py"])
    exp = hashlib.sha256()
    for rel, data in (("a.py", b"print(1)\n"), ("b.py", b"print(2)\n")):
        exp.update(rel.encode() + b"\0" + data + b"\0")
    assert h == exp.hexdigest()
    assert files["a.py"] == hashlib.sha256(b"print(1)\n").hexdigest()
    (tmp_path / "a.py").write_bytes(b"print(3)\n")
    assert S.code_hash(tmp_path, ["b.py", "a.py"])[0] != h


def test_s5_edge_flags():
    grid = {"N": [1500, 3000, 6000], "m0": [0.05, 0.16, 0.5], "tau": list(np.logspace(-3, 3, 37)), "month": list(range(6))}
    fl = S.edge_flags(grid, {"N": 6000, "m0": 0.16, "tau": grid["tau"][5], "month": 0})
    assert fl["N"] is True and fl["m0"] is False and fl["tau"] is False and fl["month"] is False
    assert S.edge_flags(grid, {"tau": grid["tau"][0]})["tau"] is True
    assert S.edge_flags(grid, {"month": 5})["month"] is False


def test_vi_pick_and_fallback():
    assert S.vi_pick(np.array([3.0, 1.0, 1.0, 2.0])) == 3  # tie: larger tau; interior index = position + 1
    a = np.array([[1, 1, 2, 2]] * 2)
    b = np.array([[1, 2, 3, 4]] * 2)
    sets = [[a, a, a, b, b]]  # VI(L0,L2)=0, VI(L1,L3)>0, VI(L2,L4)>0
    assert S.vi_fallback(sets) == 1


def test_enumeration_orders_and_counts():
    g = json.loads((ROOT / "configs" / "grids.json").read_text())["grid"]
    a6, a1, c6 = S.enum_a6(g), S.enum_a1(g), S.enum_c6(g)
    assert (len(a6), len(a1), len(c6)) == (333, 1998, 378)
    assert a6[0][:2] == (1500, 0.05) and a6[1][2] == g["tau"][1] and a6[37][1] == 0.16
    assert a1[0][0] == 0 and a1[333][0] == 1
    assert len(S.enum_a6(g, drop_n6000=True)) == 222
    assert c6[1][3] == g["c6"]["k"][1]


def test_grid_tau_is_explicit_logspace():
    g = json.loads((ROOT / "configs" / "grids.json").read_text())["grid"]
    assert np.array_equal(np.array(g["tau"]), np.logspace(-3, 3, 37))
    assert np.allclose(g["c6"]["k"], [2 ** (i / 2) for i in range(-14, 7)])


def test_scored_ids(tmp_path):
    pre = {"per_chip": [{"file_id": "FR_1", "empty": False}, {"file_id": "FR_2", "empty": True},
                        {"file_id": "FR_16124", "empty": False}, {"file_id": "FR_3", "empty": False}]}
    p = tmp_path / "pre.json"
    p.write_text(json.dumps(pre))
    lf = ["FR_1", "FR_16124", "FR_2", "FR_3"]
    assert S.scored_ids(lf, p) == ["FR_1", "FR_3"]


def test_select_lf_script_reads_no_mask():
    """The label-free selection script must not import metrics, aggregate or any mask loader."""
    src = (ROOT / "scripts" / "select_lf.py").read_text()
    tree = ast.parse(src)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.Name):
            names.add(node.id)
    for bad in ("metrics", "aggregate", "load_mask", "scored_ids", "tifffile", "SCORED_EXCLUDE", "field_id", "report", "strata", "contrasts"):
        assert not any(bad in n for n in names), bad
    assert ".tif" not in src and "masks" not in src
