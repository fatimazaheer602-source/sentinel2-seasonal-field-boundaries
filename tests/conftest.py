"""Shared synthetic-data helpers. No network, no real data."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

import h5py
import numpy as np
import pytest
import tifffile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import manifest  # noqa: E402

# ----------------------------------------------------------------------------- manifest CSV

HEADER = ",".join(manifest.EXPECTED_COLUMNS)
URL_BASE = "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/DRLL/AI4BOUNDARIES/sentinel2"


def url_image(fid: str) -> str:
    return f"{URL_BASE}/images/{fid[:2]}/{fid}_S2_10m_256.nc"


def url_mask(fid: str) -> str:
    return f"{URL_BASE}/masks/{fid[:2]}/{fid}_S2label_10m_256.tif"


def csv_row(fid: str, split: str) -> str:
    return f"{fid},{split},{url_mask(fid)},{url_image(fid)}"


@pytest.fixture
def write_manifest(tmp_path):
    """Write a synthetic URL list and return its path. rows = [(file_id, split), ...]."""

    def _write(rows, header: str = HEADER, extra_lines: tuple[str, ...] = ()) -> Path:
        path = tmp_path / "urls.csv"
        lines = [header] + [csv_row(f, s) for f, s in rows] + list(extra_lines)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="")
        return path

    return _write


# ----------------------------------------------------------------------------- chips (.nc)

WKT = 'PROJCS["ETRS89 / LAEA Europe",AUTHORITY["EPSG","3035"]]'
X0, Y0 = 4362234.5, 2709663.5  # pixel-centre of row 0 / col 0


@pytest.fixture
def make_nc():
    """Write a synthetic chip. Returns the path. Overrides: red/nir arrays or scalars, time, swap."""

    def _make(path: Path, *, red=1000.0, nir=3000.0, time_vals=(0, 31, 61, 92, 122, 153), swap=False,
              edit=None, x0=X0, y0=Y0, crs_attr="spatial_ref") -> Path:
        shape = (6, 256, 256)
        b2 = np.full(shape, 500.0, np.float32)
        b3 = np.full(shape, 700.0, np.float32)
        b4 = np.broadcast_to(np.asarray(red, np.float32), shape).copy()
        b8 = np.broadcast_to(np.asarray(nir, np.float32), shape).copy()
        if edit is not None:
            edit(b2, b3, b4, b8)
        with np.errstate(invalid="ignore", divide="ignore"):
            ndvi = ((b8 - b4) / (b8 + b4)).astype(np.float32)
        if swap:  # upstream mislabelling: the file stores NIR under B4 and red under B8
            b4, b8 = b8, b4
        with h5py.File(path, "w") as f:
            for name, arr in (("B2", b2), ("B3", b3), ("B4", b4), ("B8", b8), ("NDVI", ndvi)):
                f.create_dataset(name, data=arr)
            f.create_dataset("time", data=np.asarray(time_vals, dtype=np.int64))
            f.create_dataset("x", data=x0 + 10.0 * np.arange(256))
            f.create_dataset("y", data=y0 - 10.0 * np.arange(256))
            sr = f.create_dataset("spatial_ref", data=np.int32(0))
            if crs_attr is not None:
                sr.attrs[crs_attr] = WKT.encode()
        return Path(path)

    return _make


# ----------------------------------------------------------------------------- masks (.tif)


def good_mask_raw(ids=(3, 7)) -> np.ndarray:
    """A valid non-empty (256, 256, 4) float32 mask: len(ids) side-by-side rectangles that touch."""
    raw = np.zeros((256, 256, 4), np.float32)
    raw[..., 3] = -10000.0
    width = 20
    for k, fid in enumerate(ids):
        c0 = 40 + k * width
        raw[40:80, c0 : c0 + width, 0] = 1.0
        raw[40:80, c0 : c0 + width, 3] = float(fid)
        yy, xx = np.mgrid[40:80, c0 : c0 + width]
        edge = np.minimum.reduce([yy - 40, 79 - yy, xx - c0, c0 + width - 1 - xx]).astype(np.float32)
        raw[40:80, c0 : c0 + width, 2] = np.clip(edge / 10.0, 0.0, 1.0)
        raw[40:80, c0 : c0 + width, 2] = np.maximum(raw[40:80, c0 : c0 + width, 2], 0.05)
    ext = raw[..., 0] == 1.0
    # boundary ring straddling the outline: inside edge pixels plus a 1-px halo outside
    inner = ext & ~_erode(ext)
    outer = _dilate(ext) & ~ext
    raw[..., 1] = (inner | outer).astype(np.float32)
    return raw


def _erode(b):
    p = np.pad(b, 1)
    return b & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]


def _dilate(b):
    p = np.pad(b, 1)
    return b | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]


@pytest.fixture
def make_tif():
    """Write a mask GeoTIFF from a raw array. ulx/uly are the top-left corner."""

    def _make(path: Path, raw: np.ndarray, *, ulx=X0 - 5.0, uly=Y0 + 5.0, scale=(10.0, 10.0), tags=True) -> Path:
        extratags = []
        if tags:
            extratags = [
                (33550, "d", 3, (scale[0], scale[1], 0.0), True),
                (33922, "d", 6, (0.0, 0.0, 0.0, ulx, uly, 0.0), True),
            ]
        tifffile.imwrite(str(path), raw, photometric="minisblack", planarconfig="contig", extratags=extratags)
        return Path(path)

    return _make


# ----------------------------------------------------------------------------- fake HTTP


class FakeResponse:
    def __init__(self, net: "FakeNet", status: int, body: bytes = b""):
        self.net, self.status_code, self.body = net, status, body

    def iter_content(self, chunk_size):
        for i in range(0, len(self.body), chunk_size):
            yield self.body[i : i + chunk_size]

    def close(self):
        with self.net.lock:
            self.net.in_flight -= 1

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, net: "FakeNet"):
        self.net = net
        self.headers: dict[str, str] = {}

    def get(self, url, headers=None, stream=True, timeout=None):
        net = self.net
        with net.lock:
            net.in_flight += 1
            net.max_in_flight = max(net.max_in_flight, net.in_flight)
            net.calls.append((url, dict(headers or {})))
            script = net.scripts.get(url)
            if script is None:
                raise AssertionError(f"unscripted request: {url}")
            item = script.pop(0) if len(script) > 1 else script[0]
        time.sleep(net.delay)
        if isinstance(item, Exception):
            with net.lock:
                net.in_flight -= 1
            raise item
        status, body = item
        return FakeResponse(net, status, body)


class FakeNet:
    """Scripted network: scripts[url] = [(status, body) or Exception, ...]; the last item repeats."""

    def __init__(self, delay: float = 0.0):
        self.scripts: dict[str, list] = {}
        self.calls: list[tuple[str, dict]] = []
        self.in_flight = 0
        self.max_in_flight = 0
        self.delay = delay
        self.lock = threading.Lock()

    def session_factory(self):
        return FakeSession(self)


@pytest.fixture
def fake_net():
    return FakeNet()
