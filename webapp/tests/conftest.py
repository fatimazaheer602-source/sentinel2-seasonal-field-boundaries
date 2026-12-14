"""Paths for the webapp tests. They run under `python -I -m pytest webapp/tests`, which drops the script
directory from sys.path, so this file adds <root>/webapp and <root>/src itself."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "webapp", ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
