"""sys.path setup and shared synthetic fixtures for the atpk core tests. Nothing here touches the real project tree:
every fixture writes under pytest's ``tmp_path``. No test installs the audit hook in the pytest process."""

import os
import sys
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT / "src"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import h5py  # noqa: E402
import numpy as np  # noqa: E402
import pytest  # noqa: E402
import tifffile  # noqa: E402

from fieldseg import io  # noqa: E402

WKT_3035 = ('PROJCS["ETRS89-extended / LAEA Europe",PROJECTION["Lambert_Azimuthal_Equal_Area"],'
            'UNIT["metre",1,AUTHORITY["EPSG","9001"]],AUTHORITY["EPSG","3035"]]')
WKT_OTHER = 'PROJCS["WGS 84 / UTM zone 43N",UNIT["metre",1,AUTHORITY["EPSG","9001"]],AUTHORITY["EPSG","32643"]]'
X0, Y0 = 4_300_005.0, 2_800_005.0


def write_chip(path, *, dead_pixel=False, wkt=WKT_3035, x0=X0, y0=Y0, bad_time=False):
    """A valid synthetic chip file (shipped NDVI consistent with the bands, so guard C4 passes)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    red = np.full((6, 256, 256), 1000.0, np.float32)
    nir = np.full((6, 256, 256), 3000.0, np.float32)
    red[:, ::2, :] = 1500.0
    blue = np.full((6, 256, 256), 500.0, np.float32)
    green = np.full((6, 256, 256), 700.0, np.float32)
    if dead_pixel:  # no valid month at (10, 10): the chip rule excludes the chip
        for a in (red, nir, blue, green):
            a[:, 10, 10] = 0.0
    ndvi = ((nir - red) / (nir + red + 1e-9)).astype(np.float32)
    ndvi[:, 10, 10] = np.nan if dead_pixel else ndvi[:, 10, 10]
    with h5py.File(path, "w") as f:
        for name, arr in (("B2", blue), ("B3", green), ("B4", red), ("B8", nir), ("NDVI", ndvi)):
            f.create_dataset(name, data=arr, compression="gzip")
        f.create_dataset("time", data=np.array([0, 31, 61, 92, 122, 154 if bad_time else 153]))
        f.create_dataset("x", data=x0 + 10.0 * np.arange(256))
        f.create_dataset("y", data=y0 - 10.0 * np.arange(256))
        sr = f.create_dataset("spatial_ref", data=0)
        sr.attrs["spatial_ref"] = wkt
    return path


def write_mask(path, kind="ok", *, x0=X0, y0=Y0):
    """A synthetic 4-band mask. kind: ok | empty | m6 (binary distance band) | misaligned (tiepoint shifted)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.zeros((256, 256, 4), np.float32)
    ulx, uly = x0 - 5.0, y0 + 5.0
    tags = []
    if kind != "empty":
        if kind == "misaligned":
            ulx += 10.0
        extent = np.zeros((256, 256), bool)
        extent[50:150, 50:150] = True
        ring = np.zeros((256, 256), bool)
        ring[50, 50:150] = ring[149, 50:150] = ring[50:150, 50] = ring[50:150, 149] = ring[50:150, 99] = True
        arr[..., 0] = extent
        arr[..., 1] = ring
        dist = np.zeros((256, 256), np.float32)
        yy, xx = np.nonzero(extent)
        dist[yy, xx] = (1 + np.minimum.reduce([yy - 50, 149 - yy, xx - 50, 149 - xx])) / 50.0
        arr[..., 2] = np.minimum(dist, 1.0)
        if kind == "m6":
            arr[..., 2] = extent.astype(np.float32)
        fid = np.full((256, 256), -10000.0, np.float32)
        fid[50:150, 50:100] = 2
        fid[50:150, 100:150] = 3
        arr[..., 3] = fid
        tags = [(33550, "d", 3, (10.0, 10.0, 0.0), True), (33922, "d", 6, (0.0, 0.0, 0.0, ulx, uly, 0.0), True)]
    tifffile.imwrite(str(path), arr, photometric="minisblack", planarconfig="contig", extratags=tags)
    return path


@pytest.fixture
def chip_files(tmp_path):
    """A tmp image directory with five chips: ok, ok, a chip-rule failure, a load-guard failure (bad time axis) and
    a wrong-CRS chip is added by the test that needs it. Self-checked through io.load_chip."""
    d = tmp_path / "images"
    ok1 = write_chip(d / "AT_0001_S2_10m_256.nc")
    ok2 = write_chip(d / "AT_0002_S2_10m_256.nc")
    dead = write_chip(d / "AT_0003_S2_10m_256.nc", dead_pixel=True)
    bad = write_chip(d / "AT_0004_S2_10m_256.nc", bad_time=True)
    for p in (ok1, ok2, dead):
        io.load_chip(p)
    with pytest.raises(io.ChipIntegrityError):
        io.load_chip(bad)
    return d


def img_of(d):
    return lambda fid: Path(d) / f"{fid}_S2_10m_256.nc"


@pytest.fixture
def fake_root(tmp_path):
    """An empty project-shaped tree under tmp_path (docs, configs, results). Returns the root Path."""
    root = tmp_path / "proj root"  # a space, like the real path
    for d in ("docs/design", "docs/decisions", "configs/at", "results", "atpk", "data/raw/ai4boundaries"):
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "docs" / "worklog.md").write_text("")
    (root / "configs" / "label_touch.json").write_text("[]")
    return root


def no_verify(*a, **k):
    """Stand-in for frozen_run.verify_frozen in tests that do not need the real freeze."""
    return {}


@pytest.fixture(autouse=True)
def block_hook(monkeypatch):
    """sys.addaudithook cannot be undone: no test may install the hook in the pytest process (the one subprocess test
    starts a fresh interpreter, which this patch does not reach). A test that drives a ``main`` overrides this."""
    from atpk import common

    def refuse(ctx):
        raise AssertionError("a test tried to install the audit hook in the pytest process")

    monkeypatch.setattr(common, "install_audit_hook", refuse)
