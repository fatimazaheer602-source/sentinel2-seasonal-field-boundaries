"""Label raster -> polygons -> simplified coverage -> WGS84 GeoJSON (build-spec-full 14.2 steps 2-5).

Everything here is for display. No number shown in the demo is computed from these geometries.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right

import numpy as np
import rasterio.features
import shapely
from pyproj import Transformer
from rasterio import Affine
from rasterio.transform import from_origin
from shapely.geometry import MultiPolygon, Polygon, mapping
from shapely.geometry.polygon import orient

PIXEL_M = 10.0
SIMPLIFY_TOLERANCE_M = 10.0  # one pixel; a display constant [a priori]
_TO_WGS84 = None


def affine(x: np.ndarray, y: np.ndarray) -> Affine:
    """Transform from pixel (row, col) to EPSG:3035: pixel centres (x[0], y[0]) -> upper-left corner."""
    return from_origin(float(x[0]) - PIXEL_M / 2, float(y[0]) + PIXEL_M / 2, PIXEL_M, PIXEL_M)


def _node_rings(polys_by_label: dict[int, list[Polygon]]) -> dict[int, list[Polygon]]:
    """Insert, on every edge, each vertex of any polygon that lies on that edge.

    The raster polygonizer puts a vertex only where a polygon's own boundary turns, so an edge shared
    with two neighbours is one long segment on one side and two short ones on the other. A coverage
    needs matching nodes (``coverage_is_valid`` rejects partial overlaps). All edges here are
    axis-aligned and all coordinates are exact on the pixel grid, so the insertion is exact.
    """
    col: dict[float, set[float]] = {}
    row: dict[float, set[float]] = {}
    for polys in polys_by_label.values():
        for poly in polys:
            for ring in (poly.exterior, *poly.interiors):
                for cx, cy in ring.coords:
                    col.setdefault(cx, set()).add(cy)
                    row.setdefault(cy, set()).add(cx)
    col_s = {k: sorted(v) for k, v in col.items()}
    row_s = {k: sorted(v) for k, v in row.items()}

    def noded(coords):
        out = [coords[0]]
        for (ax, ay), (bx, by) in zip(coords[:-1], coords[1:]):
            if ax == bx:
                vs = col_s[ax]
                lo, hi = (ay, by) if ay < by else (by, ay)
                mid = vs[bisect_right(vs, lo):bisect_left(vs, hi)]
                out.extend((ax, v) for v in (mid if ay < by else mid[::-1]))
            elif ay == by:
                vs = row_s[ay]
                lo, hi = (ax, bx) if ax < bx else (bx, ax)
                mid = vs[bisect_right(vs, lo):bisect_left(vs, hi)]
                out.extend((v, ay) for v in (mid if ax < bx else mid[::-1]))
            out.append((bx, by))
        return out

    return {
        k: [Polygon(noded(list(p.exterior.coords)), [noded(list(r.coords)) for r in p.interiors]) for p in v]
        for k, v in polys_by_label.items()
    }


def polygonize(labels: np.ndarray, x, y) -> list[tuple[int, "shapely.Geometry"]]:
    """One (label, Polygon | MultiPolygon) per label value, in EPSG:3035 metres, 4-connectivity.

    Label 0 is background (the reference's "no field") and never becomes a polygon. A label with several
    4-connected components gives a MultiPolygon. Interior rings are kept. Vertices are added so that
    shared borders have matching nodes on both sides (a valid coverage; see ``_node_rings``).
    """
    labels = np.asarray(labels)
    L = labels.astype(np.int32)
    if not np.array_equal(L, labels):
        raise ValueError("label raster must hold integers that fit int32")
    parts: dict[int, list[Polygon]] = {}
    for geom, value in rasterio.features.shapes(L, mask=L != 0, connectivity=4, transform=affine(x, y)):
        parts.setdefault(int(value), []).append(shapely.geometry.shape(geom))
    parts = _node_rings(parts)
    out = []
    for value in sorted(parts):
        polys = parts[value]
        out.append((value, polys[0] if len(polys) == 1 else MultiPolygon(polys)))
    return out


def simplify_coverage(geoms, tolerance_m: float = SIMPLIFY_TOLERANCE_M) -> tuple[list, bool]:
    """Topology-preserving simplification of one coverage, shared borders stay shared.

    Returns (geoms, simplified). The result must pass ``shapely.coverage_is_valid`` and keep every
    geometry non-empty; otherwise the unsimplified input comes back with simplified=False.
    """
    geoms = list(geoms)
    if not geoms:
        return [], False
    arr = np.asarray(geoms, dtype=object)
    result = shapely.coverage_simplify(arr, tolerance_m, simplify_boundary=True)
    if shapely.is_empty(result).any() or not bool(np.all(shapely.coverage_is_valid(result))):
        return geoms, False
    return list(result), True


def _transformer() -> Transformer:
    global _TO_WGS84
    if _TO_WGS84 is None:
        _TO_WGS84 = Transformer.from_crs("EPSG:3035", "EPSG:4326", always_xy=True)
    return _TO_WGS84


def to_wgs84(geoms) -> list:
    """EPSG:3035 -> [lon, lat] (``always_xy``), rounded to 6 decimals."""
    tr = _transformer()

    def fn(xs, ys):
        lon, lat = tr.transform(xs, ys)
        return np.round(lon, 6), np.round(lat, 6)

    return [shapely.transform(g, fn, interleaved=False) for g in geoms]


def _rfc7946(geom) -> dict:
    """GeoJSON mapping with RFC 7946 ring order (exterior counter-clockwise, holes clockwise)."""
    if isinstance(geom, Polygon):
        geom = orient(geom, 1.0)
    elif isinstance(geom, MultiPolygon):
        geom = MultiPolygon([orient(p, 1.0) for p in geom.geoms])
    return mapping(geom)


def feature_collection(features: list[dict]) -> dict:
    """RFC 7946 FeatureCollection with no ``crs`` member.

    Each item is {"geometry": shapely geometry or GeoJSON mapping, "properties": dict} (a full
    Feature dict passes too). Rings are re-oriented to the RFC's right-hand rule.
    """
    out = []
    for f in features:
        g = f["geometry"]
        out.append({
            "type": "Feature",
            "geometry": _rfc7946(g) if not isinstance(g, dict) else g,
            "properties": dict(f.get("properties", {})),
        })
    return {"type": "FeatureCollection", "features": out}
