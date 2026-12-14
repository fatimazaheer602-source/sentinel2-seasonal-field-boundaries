import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_f6_panels", ROOT / "post_read" / "make_f6_panels.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def test_picks_tables_chips_and_writes_five_pngs(tmp_path):
    want = json.loads((ROOT / "results/test/read_1/tables.json").read_text())["f6_panels"]["chips"]
    assert m.chips_from_tables(ROOT) == want and len(want) == 4
    assert m.main(["--out-dir", str(tmp_path)]) == 0
    names = sorted(p.name for p in tmp_path.glob("*.png"))
    assert names == sorted([f"f6-test-{c}.png" for c in want] + ["f6-test-panels.png"])
    assert all(p.stat().st_size > 5000 for p in tmp_path.glob("*.png"))
