"""S1, S2, S3 and the presentational nits of the G7 review (report.py). Synthetic tables only."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from fieldseg import report  # noqa: E402
import driver_helpers as H  # noqa: E402


@pytest.fixture(scope="module")
def pipe():
    return H.get_pipeline()


@pytest.fixture(scope="module")
def base(pipe):
    t = json.loads((pipe / "results" / "val-full" / "tables.json").read_text())
    t["T7"]["draft_author_answer"] = "unknown"
    return t


def _copy(t):
    return json.loads(json.dumps(t))


def _section(md, start, stop=r"\n#{2,3} "):
    i = md.index(start)
    m = re.search(stop, md[i + len(start):])
    return md[i: i + len(start) + (m.start() if m else len(md))]


def _row(md, first_cell):
    rows = [l for l in md.splitlines() if l.startswith(f"| {first_cell} |")]
    assert len(rows) == 1, (first_cell, rows)
    return rows[0]


# ---------------------------------------------------------------- S1
def test_S1_like_for_like_captions(base):
    t = _copy(base)
    t["T6"]["arms"]["C6@base"]["flags"] = ["choice unchanged by the extension"]
    t["T6"]["arms"]["A6@base"]["flags"] = []
    md = report.render_markdown(t)
    d = _section(md, "### Descriptive contrasts", r"\n## ")
    for x in ("A6 - A6-LF", "C6 - C6-LF-Esp"):
        assert "includes the label-triggered extension" in _row(d, x), x
        assert "label-selected a" not in _row(d, x)
    for x in ("KM - KM-LF", "GMM - GMM-LF"):
        r = _row(d, x)
        assert "includes the label-triggered extension" in r and "and the label-selected a" in r, x
    assert "choice unchanged by the extension" in _row(d, "C6@base - C6-LF-Esp")
    assert "choice unchanged by the extension" not in _row(d, "A6@base - A6-LF")
    assert "same configurations" in _row(d, "A6@base - A6-LF")  # the like-for-like row says what it is
    assert "includes the label-triggered extension" not in _row(d, "A6@base - A6-LF")


# ---------------------------------------------------------------- S2
def test_S2_a_cut_extension_is_not_listed_as_applied(base):
    t = _copy(base)
    ext = [{"axis": "k", "side": "low", "values": [0.123456], "reason": "span", "bounded": False}]
    e1 = t["T6"]["arms"]["E1"]
    e1["extension"], e1["flags"] = ext, ["extension cut by cost rule (E1 extension)", "span-limited"]
    e1["configs_searched_effective"] = e1["configs_searched_base"]
    a6 = t["T6"]["arms"]["A6"]
    a6["extension"] = [{"axis": "N", "side": "high", "values": [98765], "reason": "edge", "bounded": False}]
    a6["configs_searched_effective"] = a6["configs_searched_base"] + 3
    a6["flags"] = [f for f in a6["flags"] if not f.startswith("extension cut")]
    md = report.render_markdown(t)
    sec = _section(md, "## T6 how parameters were set")
    r1, r6 = _row(sec, "E1"), _row(sec, "A6")
    assert "0.123456" not in r1 and "cut by cost rule" in r1
    assert "98765" in r6


# ---------------------------------------------------------------- S3
def test_S3_holm_ci_macro_skip_s_empty_and_no_contrast_are_printed(base):
    t = _copy(base)
    row = t["holm"]["rows"][0]
    row["masked"]["lo_holm_ci"], row["masked"]["hi_holm_ci"] = -0.31416, 0.27182
    row["unmasked"]["lo_holm_ci"], row["unmasked"]["hi_holm_ci"] = -0.16180, 0.14142
    a0 = next(iter(t["sensitivity"]["macro_F1_masked"]))
    t["sensitivity"]["macro_F1_masked"][a0][4] = 7
    se = t["sensitivity"]["s_empty"]
    a1 = next(a for a in se if a != "_n_empty_chips")
    se[a1]["P_unmasked"] = 0.76543
    t["strata"] = t.get("strata") or {"label": "EXPLORATORY", "rows": [{"tertile": 0, "n_parcels": 1, "recall_A6": .1, "recall_A1": .1,
                                                                      "delta": 0.0, "lo": -.1, "hi": .1, "p_holm": 1.0}], "cuts": [0, 1],
                                      "text_if_none": ""}
    t["strata"]["n_without_contrast"] = 13
    md = report.render_markdown(t)
    ho = _section(md, "### Holm family S", r"\n### ")
    for v in ("-0.3142", "0.2718", "-0.1618", "0.1414"):
        assert v in ho, v
    assert "1 - 0.05/3" in ho
    t8 = _section(md, "## T8 sensitivity", r"\n## ")
    assert "skipped" in _section(t8, "| Arm | macro F1 masked", r"\n\n")
    assert re.search(rf"\| {re.escape(a0)} \|[^\n]*\| 7 \|\n", t8)
    assert "0.7654" in t8 and "P unmasked" in t8
    assert "13 parcels without a neighbour contrast" in _section(md, "## T9 stratified", r"\n## ")


def test_S3_test_mode_prints_exposure_exclusions_drop_and_f6_panels(base):
    t = _copy(base)
    t["T1"]["meta"]["split"] = "test"
    arm = next(iter(t["T6"]["arms"]))
    t["exposure"] = {"n_test_chips": 31, "n_gap_le_2560_m": 17, "n_gap_le_0_m": 5}
    t["test_exclusions"] = {"n_empty": 2, "empty": ["FR_7001", "FR_7002"], "guard_failed": {"FR_7003": "MaskIntegrityError: bad"},
                            "chip_rule_and_load_exclusions": {"FR_7004": "load guard: FileNotFoundError"}}
    t["val_test_drop"] = {arm: {"val_F1_masked": 0.4321, "test_F1_masked": 0.3210}}
    t["f6_panels"] = {"chips": ["FR_7101", "FR_7102"]}
    md = report.render_markdown(t)
    ex = _section(md, "## Exposure", r"\n## ")
    assert "31" in ex and "17" in ex and "5" in ex
    te = _section(md, "## Test exclusions", r"\n## ")
    for v in ("FR_7001", "FR_7002", "FR_7003", "MaskIntegrityError", "FR_7004", "FileNotFoundError"):
        assert v in te, v
    dr = _section(md, "## Validation to test drop", r"\n## ")
    assert "0.4321" in dr and "0.3210" in dr and arm in dr
    assert "FR_7101" in _section(md, "## F6 panel chips", r"\n## ")
    # validation tables carry none of the four
    assert "## Exposure" not in report.render_markdown(base)


# ---------------------------------------------------------------- nits
def test_nits_none_p_values_and_duplicate_split(base):
    md = report.render_markdown(base)
    h1 = _section(md, "## T4 contrasts", r"\n### ")
    assert "None" not in h1 and "not declared" in h1
    t = _copy(base)
    t["holm"]["rows"][0]["masked"]["p_raw"] = 0.0
    t["holm"]["rows"][0]["masked"]["p_holm"] = 0.0
    t["holm"]["rows"][0]["unmasked"]["p_holm"] = 0.00003
    ho = _section(report.render_markdown(t), "### Holm family S", r"\n### ")
    cells = [c.strip() for c in _row(ho, "A6 - Amean").split("|")]
    assert cells[4] == "< 0.0001" and cells[5] == "< 0.0001" and cells[8] == "< 0.0001", cells
    t = _copy(base)
    for r in t["T7"]["rows"]:
        r["labels_read"], r["split"] = "test", "test"
    t7 = _section(report.render_markdown(t), "## T7 label-touch log", r"\n## ")
    assert "test (test)" not in t7 and "| test |" in t7
