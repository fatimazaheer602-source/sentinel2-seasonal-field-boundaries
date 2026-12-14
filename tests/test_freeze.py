"""Freeze pins: runtime, lock, derived files, label-touch prefix; the degenerate reference rows (build-spec-full.md 10.5).
Rewritten for the full spec: the week-spec forms (dict flags, build-spec-week.md, evaluate_val.LABEL_TOUCH) are gone."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fieldseg import contrasts as C, frozen_run, metrics as M, protocol, report, select as S  # noqa: E402


def test_runtime_versions_cover_the_section_2_4_packages():
    rv = S.runtime_versions()
    assert set(rv) == {"python", *S.RUNTIME_PACKAGES}
    assert set(S.RUNTIME_PACKAGES) == {"numpy", "scipy", "scikit-image", "scikit-learn", "joblib", "networkx", "h5py", "h5netcdf",
                                       "tifffile", "imagecodecs", "xarray", "pandas", "threadpoolctl", "matplotlib"}
    assert S.runtime_mismatches(rv) == []


def test_runtime_mismatch_and_missing_block_are_reported():
    rv = S.runtime_versions()
    assert S.runtime_mismatches({**rv, "scikit-image": "0.0.1"})
    assert S.runtime_mismatches({k: v for k, v in rv.items() if k != "numpy"})
    assert S.runtime_mismatches(None) and S.runtime_mismatches({})


def test_the_lock_matches_the_installed_environment_and_detects_changes(tmp_path):
    lock = ROOT / "requirements.lock"
    assert S.lock_mismatches(lock) == []
    txt = lock.read_text()
    bad = tmp_path / "lock"
    bad.write_text(txt.replace("numpy==1.24.3", "numpy==1.24.2"))
    assert any("numpy" in m for m in S.lock_mismatches(bad))
    bad.write_text("\n".join(l for l in txt.splitlines() if not l.startswith("pandas==")))
    assert any("pandas" in m and "not in requirements.lock" in m for m in S.lock_mismatches(bad))
    pins = {l.split("==")[0].lower() for l in (ROOT / "requirements.txt").read_text().splitlines() if "==" in l and not l.startswith("#")}
    locked = {l.split("==")[0].lower() for l in txt.splitlines() if "==" in l}
    assert pins <= locked and len(pins) == 19


def test_requirements_pin_what_the_spec_lists():
    want = "numpy scipy scikit-image scikit-learn networkx h5py tifffile imagecodecs threadpoolctl requests matplotlib xarray pandas h5netcdf shapely pyproj rasterio django pytest".split()
    pins = {l.split("==")[0].lower() for l in (ROOT / "requirements.txt").read_text().splitlines() if "==" in l and not l.startswith("#")}
    assert pins == set(want)


def test_code_relpaths_cover_the_freeze_list():
    rel = S.code_relpaths(ROOT)
    for f in ("src/fieldseg/protocol.py", "src/fieldseg/frozen_run.py", "src/fieldseg/report.py", "scripts/sweep_val.py", "scripts/chipsets.py",
              "configs/grids.json", "configs/grids-full.json", "configs/grids-full-ext.json", "configs/chipsets.json", "requirements.txt",
              "requirements.lock"):
        assert f in rel
    assert not any("__pycache__" in r for r in rel)


def test_label_touch_prefix_hash_is_order_and_content_sensitive():
    rows = protocol.touch_rows(ROOT)
    h = frozen_run.canonical_rows_sha(rows[:30])
    assert frozen_run.canonical_rows_sha(rows[:30]) == h and frozen_run.canonical_rows_sha(rows[:29]) != h
    changed = [dict(r) for r in rows[:30]]
    changed[3]["what"] += "!"
    assert frozen_run.canonical_rows_sha(changed) != h


def test_budget_notes_read_the_full_freeze_format():
    fz = {"arms": {"A6": {"configs_searched_base": 333, "configs_searched_effective": 516, "free_axes": ["N", "m0", "tau"], "flags": []},
                   "A1": {"configs_searched_base": 1998, "configs_searched_effective": 1998, "free_axes": ["month", "N", "m0", "tau"],
                          "flags": ["edge-limited (N)", "control under-searched"]},
                   "C6": {"configs_searched_base": 378, "configs_searched_effective": 378, "free_axes": ["sigma_c", "q_hi", "sigma_g", "k"],
                          "flags": ["edge-limited (sigma_c)", "baseline under-searched"]}}}
    a1 = C.budget_note(fz, "A6", "A1")
    assert "516 configs over 3 free axes" in a1 and "1998 configs over 4 free axes" in a1 and "control under-searched" in a1
    assert "design work" in C.budget_note(fz, "A6", "C6") and "baseline under-searched" in C.budget_note(fz, "A6", "C6")


def test_arm_label_prints_flags():
    fz = {"arms": {"A6": {"flags": ["edge-limited (N)"]}, "FG": {"flags": []}}}
    assert report.arm_label(fz, "A6") == "A6 [edge-limited (N)]" and report.arm_label(fz, "FG") == "FG"


def test_degenerate_reference_rows_are_defined():
    assert report.REFS == ("PIXEL", "ONE") and not set(report.REFS) & set(report.ARM_ORDER)


def test_one_segment_per_pixel_has_full_boundary_recall_and_no_field_f1():
    """The degenerate PIXEL prediction: boundary recall 1, field-level F1 about 0 (why T3 carries a reference row)."""
    R = np.ones((16, 16), np.int32)
    R[:, 8:] = 2
    ext = np.ones((16, 16), bool)
    P = np.arange(1, 257, dtype=np.int32).reshape(16, 16)
    t = M.score_chip(P, ext, R, frame_rule=False)
    from fieldseg.aggregate import METRICS
    assert float(METRICS["BR_2"](t)) == 1.0
    assert t["TP"] == 0 and float(METRICS["F1_masked"](t)) == 0.0
