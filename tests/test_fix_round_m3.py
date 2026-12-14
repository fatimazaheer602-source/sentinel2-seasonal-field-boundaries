"""M3 (G7 review): the test branch of evaluate_test.py runs to the completed line on a synthetic tree, and every
Section 12.3 output exists. Synthetic data in a temporary directory only; nothing real is read."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from fieldseg import report, select as S  # noqa: E402
import driver_helpers as H  # noqa: E402


@pytest.fixture(scope="module")
def pipe():
    return H.get_pipeline()


@pytest.fixture(scope="module")
def read1(tmp_path_factory, pipe):
    """A copy of the synthetic tree with the four preconditions written as fake worklog lines, the rehearsal
    predictions standing in for the test predictions, and evaluate_test.py run in TEST mode (not --rehearse-val)."""
    import shutil

    root = H.copy_pipeline(tmp_path_factory.mktemp("m3") / "proj")
    shutil.copytree(root / "results/rehearsal/predictions", root / "results/test/predictions")
    h = H.sha(root / "results/test/predictions/MANIFEST.sha256")
    with open(root / "docs/worklog.md", "a") as fh:
        fh.write("GO test-read (Fatimah, 2026-12-02): synthetic\nSCRATCH-INVENTORY test-files-removed (Fatimah, 2026-12-02): synthetic\n")
        fh.write(f"TEST-SCRIPTS reviewed (lead review, 2026-12-02): {H.sha(root / 'scripts/predict_test.py')} {H.sha(root / 'scripts/evaluate_test.py')}\n")
        fh.write(f"PREDICTIONS test h_pred={h}\n")
    r = H.run(root, "evaluate_test.py", "--predictions-sha256", h, "--frozen", str(root / "configs/frozen.json"))
    return root, h, r


def test_M3_evaluate_test_runs_in_test_mode_to_the_completed_line(read1):
    root, h, r = read1
    assert r.returncode == 0, r.stderr[-3000:]
    log = [json.loads(l) for l in (root / "results/test/test_reads.jsonl").read_text().splitlines()]
    assert [x["status"] for x in log] == ["started", "completed"] and all(x["read"] == 1 and x["mode"] == "test" for x in log)
    assert log[0]["h_pred"] == h and len(log[0]["frozen_sha256"]) == 64


def test_M3_every_section_12_3_output_exists_and_is_listed_in_the_manifest(read1):
    root, h, r = read1
    out = root / "results/test/read_1"
    assert r.returncode == 0, r.stderr[-3000:]
    for name in ("tables.json", "tables.md", "summary.json", "per_parcel.npz", "MANIFEST.sha256"):
        assert (out / name).is_file(), name
    assert (out / "figures").is_dir()
    frozen = json.loads((root / "configs/frozen.json").read_text())
    cl = json.loads((root / "results/rehearsal/classification.json").read_text())
    arms = report.arms_of(frozen)
    listed = {}
    for ln in (out / "MANIFEST.sha256").read_text().splitlines():
        sha, rel = ln.split("  ", 1)
        listed[rel] = sha
    assert "MANIFEST.sha256" not in listed
    for rel, sha in listed.items():
        assert H.sha(out / rel) == sha, rel
    on_disk = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256"}
    assert on_disk == set(listed)
    for fid in cl["scored"]:
        assert f"ref_rasters/{fid}.npz" in listed
        with np.load(out / "ref_rasters" / f"{fid}.npz") as z:
            assert set(z.files) == {"extent", "field_id"}
        for a in arms:
            assert f"object_tables/{S.arm_file(a)}/{fid}.json" in listed
            d = json.loads((out / "object_tables" / S.arm_file(a) / f"{fid}.json").read_text())
            assert set(d) == {"refs", "preds"}
    for a in arms + ["PIXEL", "ONE"]:
        assert f"tuples/{S.arm_file(a)}.npz" in listed, a


def test_M3_tables_summary_and_the_declared_verdict(read1):
    root, h, r = read1
    out = root / "results/test/read_1"
    assert r.returncode == 0, r.stderr[-3000:]
    t = json.loads((out / "tables.json").read_text())
    s = json.loads((out / "summary.json").read_text())
    assert t["T1"]["meta"]["split"] == "test" and t["T1"]["meta"]["title"].startswith("France test split")
    for k in ("exposure", "test_exclusions", "val_test_drop", "f6_panels"):
        assert k in t, k
    assert set(t["exposure"]) == {"n_test_chips", "n_gap_le_2560_m", "n_gap_le_0_m"}
    assert t["test_exclusions"]["n_empty"] == 1 and "FR_1004" in t["test_exclusions"]["empty"]
    assert len(t["f6_panels"]["chips"]) == 3 and set(t["val_test_drop"]) <= set(t["T6"]["arms"])
    tv = json.loads((root / "results/val-full/tables.json").read_text())
    assert tv["h1_four"]["verdict"] is None  # validation: never declared
    assert isinstance(t["h1_four"]["verdict"], str) and t["h1_four"]["verdict"] in ("SUPPORTED", "NULL", "REVERSED")
    assert all(t["h1_four"][k]["outcome"] in ("SUPPORTED", "NULL", "REVERSED") for k in ("tile_masked", "tile_unmasked", "block_masked", "block_unmasked"))
    assert s["verdict"] == t["h1_four"]["verdict"] and s["verdict"] is not None
    assert s["read"] == 1 and s["n_scored"] == 3 and s["h_pred"] == h and s["frozen_sha256"] == H.sha(root / "configs/frozen.json")
    md = (out / "tables.md").read_text()
    assert md.startswith("# France test split") and "TEST READ (single read)" in md
    # the four test-only items of Section 9.7 are printed in tables.md too (S3)
    for head in ("## Exposure", "## Test exclusions", "## Validation to test drop", "## F6 panel chips"):
        assert head in md, head
    assert "FR_1004" in md.split("## Test exclusions")[1].split("\n## ")[0]
