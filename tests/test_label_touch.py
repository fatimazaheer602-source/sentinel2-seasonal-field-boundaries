"""L1 (build-spec-full.md Section 16, EVAL): configs/label_touch.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS = {"id", "date", "what", "labels_read", "split", "used_for", "revisited_after_score", "evidence"}


def test_L1_label_touch_file():
    rows = json.loads((ROOT / "configs" / "label_touch.json").read_text(encoding="utf-8"))
    assert isinstance(rows, list)
    # R01-R30 are the spec's rows, in order; the file is append-only, so later rows (R31, the DRIVER dry run, ...) may follow
    assert [r["id"] for r in rows[:30]] == [f"R{i:02d}" for i in range(1, 31)]
    assert len({r["id"] for r in rows}) == len(rows) >= 30
    for r in rows:
        assert set(r) == KEYS, r["id"]
        assert all(isinstance(r[k], str) and r[k].strip() for k in KEYS), r["id"]
    assert not any(r["evidence"] == "same" for r in rows)
    by = {r["id"]: r for r in rows}
    assert by["R20"]["evidence"] == "results/val-full/env_check.json"
    assert by["R23"]["evidence"] == "results/val-full/extension.json"
    assert by["R29"]["evidence"] == "results/test/test_reads.jsonl"
    # every review that opened a label (R32) and every exposure of a dry-run outcome (R33) has its own appended row
    assert by["R32"]["split"] == "val" and "label_reads.log" in by["R32"]["evidence"]
    assert by["R33"]["revisited_after_score"].startswith("yes") and by["R31"]["revisited_after_score"] == "no"
    assert by["R34"]["split"] == "val" and "rerun-fixes" in by["R34"]["evidence"]
