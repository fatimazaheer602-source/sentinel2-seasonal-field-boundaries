"""Rendering findings of the full-build review: C1 under every field-level table and figure, the label-free qualifier,
T6 columns, T7 status and the draft-author answer, T8 and T10 completeness. Uses the synthetic end-to-end pipeline."""
import importlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from fieldseg import protocol, report  # noqa: E402
import driver_helpers as H  # noqa: E402


@pytest.fixture(scope="module")
def pipe():
    return H.get_pipeline()


@pytest.fixture(scope="module")
def tables(pipe):
    return json.loads((pipe / "results" / "val-full" / "tables.json").read_text())


@pytest.fixture(scope="module")
def md(tables):
    t = json.loads(json.dumps(tables))
    t["T7"]["draft_author_answer"] = "unknown"
    return report.render_markdown(t)


def _section(md, start, stop_pattern=r"\n## "):
    i = md.index(start)
    m = re.search(stop_pattern, md[i + len(start):])
    return md[i: i + len(start) + (m.start() if m else len(md))]


def test_c1_uses_the_spec_bytes():
    spec = (ROOT / "docs/design/build-spec-full.md").read_text(encoding="utf-8")
    i = spec.index("**Gate caveat C1")
    block = re.sub(r"\n> ", " ", spec[i: spec.index("\n\n", i)]).replace("**", "")
    block = block.replace("> ", "", 1) if block.startswith("> ") else block
    assert report.C1 == re.sub(r"\s+", " ", block).strip()
    assert "–" in report.C1 and "≥" in report.C1 and ">=" not in report.C1


def test_t1_t2_t4_t5_each_carry_c1_verbatim(md):
    for head in ("## T1 headline", "## T2 field-level", "## T5 recall per size bin", "## T4 contrasts", "## T9 stratified",
                 "## T8 sensitivity", "## T10 scikit-learn"):
        assert report.C1 in _section(md, head), head
    assert "## T4 contrasts" in md


def test_label_free_qualifier_under_every_table_with_an_lf_row(md):
    for head in ("## T1 headline", "## T2 field-level", "## T3 pixel-level boundary, d = 2 px", "## T5 recall per size bin", "### Descriptive contrasts"):
        sec = _section(md, head, r"\n## |\n### ") if head.startswith("###") else _section(md, head)
        assert report.LF_CAPTION in sec and "Label-free rows (" in sec, head


def test_t6_columns_and_data_read_of_the_base_rows(md, tables, pipe):
    sec = _section(md, "## T6 how parameters were set")
    header = sec.splitlines()[2]
    for col in ("base grid", "extension values applied", "data read"):
        assert col in header
    arms = tables["T6"]["arms"]
    for a, v in arms.items():
        if a.endswith("@base"):
            assert "validation masks" in v["data_read"] and "nothing" not in v["data_read"], a
    # the base grid is the real axis values of the pinned grids file, identical on every split (T6 is comparable)
    grids = json.loads((pipe / "configs" / "grids-full.json").read_text())
    assert arms["A6"]["base_grid"].startswith("N: [")
    for ax, n in (("N", 3), ("m0", 2), ("tau", 4)):
        assert f"{ax}: [" in arms["A6"]["base_grid"] and len(grids["grid"]["trackA"][ax]) == n
    assert arms["A6"]["base_grid"].endswith(f"({arms['A6']['configs_searched_base']} configs)")
    assert arms["KM@base"]["base_grid"].startswith("k: [") and "a:" not in arms["KM@base"]["base_grid"]
    assert arms["C6-LF"]["base_grid"] == "none (0 configs)"
    assert "C6-LF:" in sec or "C6-LF" not in arms


def test_t7_past_exposures_are_performed_and_the_draft_author_line_is_printed(tables, tmp_path):
    st = {r["id"]: r["status"] for r in tables["T7"]["rows"]}
    for rid in ("R09", "R10", "R19", "R13", "R15"):
        assert st[rid] == "performed", rid
    assert report._touch_status({"evidence": "results/never/written.json"}) == "planned"
    wl = tmp_path / "worklog.md"
    assert report.draft_author_answer(wl).startswith("unknown")
    wl.write_text("x\nDRAFT-AUTHOR-EXPOSURE (project lead, 2026-12-01): the draft author read R13 and R14 output only\n")
    assert report.draft_author_answer(wl) == "(project lead, 2026-12-01): the draft author read R13 and R14 output only"
    t = json.loads(json.dumps(tables))
    t["T7"]["draft_author_answer"] = "ANSWER-LINE"
    assert "Worklog answer about the draft author: ANSWER-LINE" in report.render_markdown(t)


def test_t8_and_t10_hold_what_tables_json_holds(md, tables):
    t8 = _section(md, "## T8 sensitivity")
    assert "Unweighted OS and US" in t8 and "Multipart-split" in t8
    assert "Unmasked-objective argmax" in t8 and "Spearman" in t8
    for a in tables["unmasked_objective"]:
        assert f"| {a} | " in t8
    t10 = _section(md, "## T10 scikit-learn")
    for arm, d in tables["k_curves"].items():
        assert f"### {arm}" in t10 and "k at a = 1, label-free" in t10
        assert f"k = {d['chosen']['k']}, a = {d['chosen']['a']}" in t10
        for k in d["k"]:
            assert re.search(rf"\n\| {k} \|", t10), (arm, k)
    assert "```" not in t10 and "dropped" in t10 and "not converged" in t10


def test_figures_print_c1_verbatim_and_the_lf_qualifier(pipe, tmp_path, monkeypatch):
    sys.modules.pop("make_figures", None)
    mf = importlib.import_module("make_figures")
    seen = {}
    monkeypatch.setattr(mf, "save", lambda fig, path, cap: (seen.__setitem__(Path(path).name, cap), mf.plt.close(fig)))
    root = H.copy_pipeline(tmp_path / "proj")
    assert mf.main(["--root", str(root)]) == 0
    assert not hasattr(mf, "C1_SHORT")
    for name in ("val-sensitivity.png", "val-months.png", "val-size-bins.png", "val-forest.png", "val-strata.png", "val-k-curves.png"):
        assert name in seen, (name, sorted(seen))
        assert report.C1 in seen[name], name
    for name, cap in seen.items():
        assert report.LF_CAPTION in cap or "A6-LF" not in cap, name
    assert all(report.LF_CAPTION in c for c in seen.values() if "Rows A6-LF" in c)
