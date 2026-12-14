"""Punjab imagery access: Earth Search STAC and windowed COG reads (design Sections 9.2, 9.3, 9.5 items 1-2, 9.8).

``requests`` (STAC search) and ``rasterio`` (windowed reads over HTTPS) only. Every network function takes a session
object (``requests.Session``-like: ``.post(url, json=..., timeout=...)`` returning an object with ``.json()``,
``.content`` and ``.raise_for_status()``) or an ``open_fn`` (``open_fn(href)`` -> context manager with
``.read(band, window=...)``), so tests inject fakes. Nothing runs at import time.

Byte counting
-------------
``Meter`` counts (a) the bytes of every STAC response body and (b) the DECODED bytes of every raster window read. A COG
transfer is compressed and block-granular, which rasterio does not expose, so (b) is a proxy for the transfer, not an
exact count. The pilot report says so.
"""

from __future__ import annotations

import re
import time as _time
from dataclasses import dataclass, field
from datetime import date, datetime

import numpy as np

EARTH_SEARCH = "https://earth-search.aws.element84.com/v1"
COLLECTION = "sentinel-2-l2a"
COLLECTION_CANDIDATES = ("sentinel-2-l2a", "sentinel-2-c1-l2a")
ASSET_KEYS = {"B2": "blue", "B3": "green", "B4": "red", "B8": "nir", "SCL": "scl"}
PLANETARY_ASSET_KEYS = {"B2": "B02", "B3": "B03", "B4": "B04", "B8": "B08", "SCL": "SCL"}
PLANETARY_API = "https://planetarycomputer.microsoft.com/api/stac/v1"
PLANETARY_TOKEN_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token/{collection}"
CLEAR_SCL = (2, 4, 5, 6, 7)
MIN_CLEAR_ITEM = 0.01
SCENE_START, SCENE_END = date(2019, 1, 1), date(2019, 10, 31)
CHIP = 256
BOA_OFFSET = 1000
BASELINE_WITH_OFFSET = (4, 0)
ATTRIBUTION = ("Contains modified Copernicus Sentinel-2 data (2019), accessed through Element 84 Earth Search "
               "(AWS Registry of Open Data).")
_BASELINE_RE = re.compile(r"^(\d+)\.(\d+)")


class StacError(RuntimeError):
    """A STAC or raster read failed in a way the caller must see (never a silent skip)."""


@dataclass
class Meter:
    """Bytes and requests of one run. ``stac_bytes``: response bodies; ``raster_bytes``: decoded window bytes."""

    stac_bytes: int = 0
    raster_bytes: int = 0
    n_search: int = 0
    n_windows: int = 0
    hrefs: list = field(default_factory=list)
    t0: float = field(default_factory=_time.monotonic)

    @property
    def total_bytes(self) -> int:
        return self.stac_bytes + self.raster_bytes

    def minutes(self) -> float:
        return (_time.monotonic() - self.t0) / 60.0


# ----------------------------------------------------------------------------- STAC search
def _post(session, url: str, body: dict, meter: Meter | None, *, tries: int = 3, timeout: int = 60):
    last = None
    for k in range(tries):
        try:
            resp = session.post(url, json=body, timeout=timeout)
            resp.raise_for_status()
            if meter is not None:
                meter.stac_bytes += len(resp.content)
                meter.n_search += 1
            return resp.json()
        except Exception as exc:  # network errors, HTTP errors, bad JSON
            last = exc
            if k + 1 < tries:
                _time.sleep(min(2.0 * (k + 1), 10.0))
    raise StacError(f"search failed after {tries} tries: {type(last).__name__}: {last}")


def search_items(session, *, collection: str, intersects: dict, start: date, end: date, api: str = EARTH_SEARCH,
                 meter: Meter | None = None, limit: int = 100, max_pages: int = 20) -> list[dict]:
    """All items of ``collection`` intersecting a GeoJSON geometry between two dates (inclusive), following ``next``
    links. Items are returned sorted by (datetime, id)."""
    body = {"collections": [collection], "intersects": intersects, "limit": limit,
            "datetime": f"{start.isoformat()}T00:00:00Z/{end.isoformat()}T23:59:59Z"}
    items: list[dict] = []
    url = api.rstrip("/") + "/search"
    for _ in range(max_pages):
        page = _post(session, url, body, meter)
        items += list(page.get("features", []))
        nxt = next((ln for ln in page.get("links", []) if ln.get("rel") == "next"), None)
        if not nxt:
            break
        url = nxt.get("href", url)
        if nxt.get("body"):
            body = {**body, **nxt["body"]} if nxt.get("merge") else nxt["body"]
    else:
        raise StacError(f"search did not finish within {max_pages} pages")
    return sorted(items, key=lambda it: (it["properties"].get("datetime", ""), it.get("id", "")))


def point_geometry(lon: float, lat: float) -> dict:
    return {"type": "Point", "coordinates": [float(lon), float(lat)]}


# ----------------------------------------------------------------------------- item metadata
def tile_id(item: dict) -> str:
    """MGRS tile of an item, e.g. ``43REN``: from ``grid:code`` (``MGRS-43REN``), else from the item id."""
    code = item.get("properties", {}).get("grid:code")
    if isinstance(code, str) and code.startswith("MGRS-"):
        return code[5:]
    m = re.search(r"_(\d{2}[A-Z]{3})_", item.get("id", ""))
    if m:
        return m.group(1)
    raise StacError(f"cannot tell the MGRS tile of item {item.get('id')}")


def item_day(item: dict) -> int:
    """Day index from 2019-01-01 of an item's acquisition date (UTC date part of ``datetime``)."""
    dt = item["properties"]["datetime"]
    return (datetime.fromisoformat(dt.replace("Z", "+00:00")).date() - date(2019, 1, 1)).days


def parse_baseline(value) -> tuple[int, int] | None:
    """``"02.13"`` -> (2, 13); ``None`` if unparseable."""
    m = _BASELINE_RE.match(str(value)) if value is not None else None
    return (int(m.group(1)), int(m.group(2))) if m else None


def item_baseline(item: dict):
    return item.get("properties", {}).get("s2:processing_baseline")


def needs_offset_removal(props: dict, offset_property: str | None) -> bool:
    """Design 9.3: 1000 is subtracted iff the processing baseline is >= 04.00 AND the offset property named by the pilot
    check (if any) does not say the offset was already removed. ``offset_property is None``: baseline alone decides."""
    base = parse_baseline(props.get("s2:processing_baseline"))
    if base is None or base < BASELINE_WITH_OFFSET:
        return False
    if offset_property and props.get(offset_property):
        return False
    return True


def detect_offset_property(items: list[dict]) -> str | None:
    """The item property that records whether the +1000 BOA offset was removed, if any: a key containing ``offset``
    (``earthsearch:boa_offset_applied`` is the one expected). Several distinct candidates -> StacError (a human decides)."""
    keys = sorted({k for it in items for k in it.get("properties", {}) if "offset" in k.lower()})
    if len(keys) > 1:
        raise StacError(f"several candidate offset properties {keys}; halt and ask")
    return keys[0] if keys else None


def check_asset_keys(items: list[dict], asset_keys: dict) -> dict:
    """Which of the expected asset keys every item has. Returns ``{"expected": {...}, "missing": {key: n_items}}``."""
    missing: dict = {}
    for it in items:
        for band, key in asset_keys.items():
            if key not in it.get("assets", {}):
                missing[key] = missing.get(key, 0) + 1
    return {"expected": dict(asset_keys), "missing": missing, "n_items": len(items)}


@dataclass(frozen=True)
class TileGeom:
    """Footprint of an MGRS tile on its native grid: ``transform`` = (a, b, c, d, e, f) with a = 10, e = -10."""

    tile: str
    epsg: int
    transform: tuple
    height: int
    width: int


def tile_geometry(item: dict, asset_key: str = "red") -> TileGeom:
    """From ``proj:epsg``, ``proj:transform`` and ``proj:shape`` (item properties, else the 10 m asset)."""
    props = item.get("properties", {})
    asset = item.get("assets", {}).get(asset_key, {})

    def find(name):
        return props.get(name) if props.get(name) is not None else asset.get(name)

    epsg, tr, shape = find("proj:epsg"), find("proj:transform"), find("proj:shape")
    if epsg is None or tr is None or shape is None:
        raise StacError(f"item {item.get('id')}: proj:epsg / proj:transform / proj:shape not found")
    tr = tuple(float(v) for v in tr)[:6]
    if len(tr) != 6 or tr[0] != 10.0 or tr[4] != -10.0 or tr[1] != 0.0 or tr[3] != 0.0:
        raise StacError(f"item {item.get('id')}: transform {tr} is not a north-up 10 m grid")
    return TileGeom(tile_id(item), int(epsg), tr, int(shape[0]), int(shape[1]))


# ----------------------------------------------------------------------------- raster windows
def default_open_fn(sas_query: str = ""):
    """The real opener (rasterio over HTTPS). Created inside the call so nothing happens at import."""
    import rasterio

    def raw_open(href: str):
        return rasterio.open(href + sas_query if sas_query else href)

    return CachedOpener(raw_open)


class CachedOpener:
    """Keeps up to ``max_open`` rasterio datasets open (least recently used closed first) so a COG is opened once per
    chip and not once per window: the screen, the composite and neighbouring candidates in one tile reuse the same
    items. ``open_fn(href)`` must return a dataset-like object with ``.read`` and ``.close``; ``close()`` ends the run."""

    def __init__(self, open_fn, max_open: int = 200):
        self._open, self._max, self._cache, self.n_opened = open_fn, int(max_open), {}, 0

    def __call__(self, href: str):
        if href in self._cache:
            self._cache[href] = self._cache.pop(href)   # most recently used last
        else:
            if len(self._cache) >= self._max:
                self._cache.pop(next(iter(self._cache))).close()
            self._cache[href] = self._open(href)
            self.n_opened += 1
        ds = self._cache[href]
        return _Borrowed(ds)

    def close(self) -> None:
        for ds in self._cache.values():
            ds.close()
        self._cache.clear()


class _Borrowed:
    """Context manager over a cached dataset: leaving the ``with`` block does not close it."""

    def __init__(self, ds):
        self._ds = ds

    def __enter__(self):
        return self._ds

    def __exit__(self, *a):
        return False


def read_window(open_fn, href: str, row0: int, col0: int, size: int, meter: Meter | None = None) -> np.ndarray:
    """Band 1 of ``href`` over ``size`` x ``size`` pixels at (row0, col0), as read (2-D array)."""
    from rasterio.windows import Window

    try:
        with open_fn(href) as src:
            arr = src.read(1, window=Window(col0, row0, size, size))
    except Exception as exc:
        raise StacError(f"read failed for {href}: {type(exc).__name__}: {exc}") from exc
    if arr.shape != (size, size):
        raise StacError(f"{href}: window came back {arr.shape}, expected {(size, size)}")
    if meter is not None:
        meter.raster_bytes += int(arr.nbytes)
        meter.n_windows += 1
        meter.hrefs.append(href)
    return arr


def read_scl(open_fn, item: dict, asset_keys: dict, row0: int, col0: int, meter: Meter | None = None) -> np.ndarray:
    """SCL over the chip window on the 10 m grid: the 20 m window of 128 x 128 pixels, each pixel repeated 2 x 2."""
    if row0 % 2 or col0 % 2:
        raise StacError("chip offsets must be even for the 20 m SCL grid")
    href = item["assets"][asset_keys["SCL"]]["href"]
    scl = read_window(open_fn, href, row0 // 2, col0 // 2, CHIP // 2, meter)
    return np.repeat(np.repeat(scl, 2, axis=0), 2, axis=1)


def clear_mask(scl: np.ndarray) -> np.ndarray:
    return np.isin(scl, CLEAR_SCL)


def read_bands(open_fn, item: dict, asset_keys: dict, row0: int, col0: int, clear: np.ndarray, offset_property,
               meter: Meter | None = None) -> np.ndarray:
    """float32 (4, 256, 256) DN of B2, B3, B4, B8 (NaN where not clear or DN = 0 in any band; 1000 removed when the
    offset rule says so, values <= 0 then missing)."""
    out = np.empty((4, CHIP, CHIP), dtype=np.float32)
    for i, band in enumerate(("B2", "B3", "B4", "B8")):
        raw = read_window(open_fn, item["assets"][asset_keys[band]]["href"], row0, col0, CHIP, meter)
        out[i] = raw.astype(np.float32)
    zero = (out == 0.0).any(axis=0)
    if needs_offset_removal(item.get("properties", {}), offset_property):
        out -= np.float32(BOA_OFFSET)
        zero |= (out <= 0.0).any(axis=0)
    out[:, ~clear | zero] = np.nan
    return out


def first_per_tile_day(items: list[dict]) -> tuple[list[dict], list[dict]]:
    """One scene per (MGRS tile, acquisition day): the first in (datetime, id) order is kept, the others are returned as
    dropped. Same-tile, same-day duplicates occur on Earth Search; the composite chain assumes one scene per day."""
    kept, dropped, seen = [], [], {}
    for it in sorted(items, key=lambda i: (i["properties"].get("datetime", ""), i.get("id", ""))):
        try:
            tid = tile_id(it)
        except StacError:
            tid = None   # no tile information: duplicates are judged by day alone
        key = (tid, item_day(it))
        if key in seen:
            dropped.append({"id": it.get("id"), "kept": seen[key]})
        else:
            seen[key] = it.get("id")
            kept.append(it)
    return kept, dropped


def read_chip_series(open_fn, items: list[dict], asset_keys: dict, row0: int, col0: int, offset_property,
                     meter: Meter | None = None, log: list | None = None):
    """All scenes of one chip window: ``(days int array, obs float32 (T, 4, 256, 256))``. An item with under 1% clear
    pixels is skipped after its SCL read (design 9.5 item 2). ``log`` receives one dict per item (baseline, offset
    property value, clear fraction, used)."""
    days, obs = [], []
    items, dropped = first_per_tile_day(items)
    if log is not None:
        log += [{"id": d["id"], "used": False, "dropped": f"same tile and day as {d['kept']}"} for d in dropped]
    for it in items:
        scl = read_scl(open_fn, it, asset_keys, row0, col0, meter)
        clear = clear_mask(scl)
        frac = float(clear.mean())
        props = it.get("properties", {})
        used = frac >= MIN_CLEAR_ITEM
        if log is not None:
            log.append({"id": it.get("id"), "baseline": props.get("s2:processing_baseline"),
                        "offset_property": props.get(offset_property) if offset_property else None,
                        "clear_fraction": frac, "used": used})
        if not used:
            continue
        days.append(item_day(it))
        obs.append(read_bands(open_fn, it, asset_keys, row0, col0, clear, offset_property, meter))
    order = np.argsort(days, kind="stable") if days else np.array([], dtype=int)
    if not days:
        return np.array([], dtype=np.int64), np.empty((0, 4, CHIP, CHIP), dtype=np.float32)
    return np.asarray(days, dtype=np.int64)[order], np.stack(obs)[order]


# ----------------------------------------------------------------------------- fallback source (design 9.2)
def planetary_token(session, collection: str = COLLECTION, meter: Meter | None = None) -> str:
    """Anonymous SAS token query string of Microsoft Planetary Computer (fallback only), fetched with ``requests``."""
    resp = session.get(PLANETARY_TOKEN_URL.format(collection=collection), timeout=60)
    resp.raise_for_status()
    if meter is not None:
        meter.stac_bytes += len(resp.content)
    token = resp.json().get("token")
    if not token:
        raise StacError("Planetary Computer returned no token")
    return "?" + token
