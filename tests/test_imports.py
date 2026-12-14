"""D14 (import boundary), D16 (LZW masks), D17 (label-free selection guards)."""
import ast
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import tifffile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from conftest import good_mask_raw  # noqa: E402
from fieldseg import io as fio  # noqa: E402
import driver_helpers as H  # noqa: E402

FORBIDDEN = {"django", "shapely", "pyproj", "rasterio"}


def test_D14_src_imports_no_django_shapely_pyproj_rasterio():
    for p in sorted((ROOT / "src" / "fieldseg").glob("*.py")):
        for node in ast.walk(ast.parse(p.read_text())):
            mods = []
            if isinstance(node, ast.Import):
                mods = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                mods = [node.module or ""]
            for m in mods:
                assert m.split(".")[0] not in FORBIDDEN, f"{p.name} imports {m}"


def test_D16_lzw_mask_roundtrip(tmp_path):
    raw = good_mask_raw()
    p = tmp_path / "FR_1_S2label_10m_256.tif"
    extratags = [(33550, "d", 3, (10.0, 10.0, 0.0), True), (33922, "d", 6, (0.0, 0.0, 0.0, 4362234.5 - 5.0, 2709663.5 + 5.0, 0.0), True)]
    tifffile.imwrite(str(p), raw, photometric="minisblack", planarconfig="contig", compression="lzw", extratags=extratags)
    with tifffile.TiffFile(str(p)) as t:
        assert t.pages[0].compression.name == "LZW"
    m = fio.load_mask(p)
    assert np.array_equal(m.extent, raw[..., 0] == 1.0)
    assert np.array_equal(m.field_id[m.extent], raw[..., 3][m.extent].astype(np.int32))
    assert np.array_equal(m.boundary, raw[..., 1] == 1.0)


def test_select_lf_script_imports_no_scoring_module_ast():
    src = (ROOT / "scripts" / "select_lf.py").read_text()
    names = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
            names |= {a.name for a in node.names}
    assert names.isdisjoint({"metrics", "aggregate", "strata", "contrasts", "report", "xlayer", "frozen_run"})
    assert ".tif" not in src and "masks" not in src


def test_D17_select_lf_imports_no_label_module_and_guards_forbid_labels(tmp_path):
    code = f"""
import sys
sys.path.insert(0, {str(ROOT / 'scripts')!r}); sys.path.insert(0, {str(ROOT / 'src')!r})
import select_lf
bad = [m for m in ('fieldseg.metrics', 'fieldseg.aggregate', 'fieldseg.strata', 'fieldseg.contrasts', 'fieldseg.report',
                   'fieldseg.xlayer', 'fieldseg.frozen_run') if m in sys.modules]
assert not bad, bad
from pathlib import Path
from fieldseg import protocol
import h5py, numpy as np
root = Path({str(tmp_path)!r})
out = root / 'results' / 'val-full'
for d in ('sweep/LF/A6LF', 'sweep/A6'):
    (out / d).mkdir(parents=True)
(out / 'sweep/LF/A6LF/FR_1.npz').write_bytes(b'x')
(out / 'sweep/A6/FR_1.npz').write_bytes(b'x')
(out / 'sweep/A6.nc').write_bytes(b'x')
(root / 'data/raw/ai4boundaries/masks/FR').mkdir(parents=True)
(root / 'data/raw/ai4boundaries/images/FR').mkdir(parents=True)
(root / 'data/raw/ai4boundaries/masks/FR/FR_1_S2label_10m_256.tif').write_bytes(b'x')
(root / 'results/phase0').mkdir(parents=True)
(root / 'results/phase0/mask_preflight_v2.json').write_text('{{}}')
with h5py.File(root / 'data/raw/ai4boundaries/images/FR/FR_1_S2_10m_256.nc', 'w') as f:
    f.create_dataset('x', data=np.zeros(2))
with h5py.File(out / 'sweep/A6.nc', 'w') as f:
    f.create_dataset('x', data=np.zeros(2))
protocol.install_label_free_guards(out, root)
open(out / 'sweep/LF/A6LF/FR_1.npz', 'rb').close()                    # allowed
h5py.File(root / 'data/raw/ai4boundaries/images/FR/FR_1_S2_10m_256.nc', 'r').close()   # a chip image opens
refused = []
for p in (out / 'sweep/A6/FR_1.npz', root / 'data/raw/ai4boundaries/masks/FR/FR_1_S2label_10m_256.tif',
          root / 'results/phase0/mask_preflight_v2.json'):
    try:
        open(p, 'rb'); refused.append((str(p), 'OPENED'))
    except protocol.ForbiddenRead:
        pass
try:
    h5py.File(out / 'sweep/A6.nc', 'r'); refused.append(('h5py nc', 'OPENED'))
except protocol.ForbiddenRead:
    pass
assert not refused, refused
print('GUARDS OK')
"""
    r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    assert r.returncode == 0 and "GUARDS OK" in r.stdout, r.stdout + r.stderr
