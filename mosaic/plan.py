"""Block placement (pure geometry, no network): where the 4 x 4 chip block of a region goes.

Rule (docs/worklog.md, "Demo extension ... pre-registered 2026-12-07"): the block is 4 x 4 chips of 256 px on the 256-px
grid of one MGRS tile, wholly inside it. Chip row/col indices below are lattice cells counted from the tile's upper-left
corner (pixel offset = 256 * index).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

CHIP = 256
PIXEL = 10.0
N = 4                      # chips per side
BLOCK_PX = N * CHIP        # 1024
CHIP_M = CHIP * PIXEL      # 2560 m


class PlanError(RuntimeError):
    pass


@dataclass(frozen=True)
class Tile:
    name: str
    epsg: int
    c: float               # x of the upper-left corner of the tile
    f: float               # y of the upper-left corner
    height: int
    width: int

    @property
    def n_rows(self) -> int:   # whole 256-px cells that fit
        return self.height // CHIP

    @property
    def n_cols(self) -> int:
        return self.width // CHIP


def tile_from_geom(g) -> Tile:
    """From ``pk_stac.TileGeom``."""
    a, _, c, _, e, f = g.transform
    return Tile(g.tile, int(g.epsg), float(c), float(f), int(g.height), int(g.width))


def point_to_rc(tile: Tile, x: float, y: float) -> tuple[float, float]:
    """Fractional (row, col) pixel position of a projected point in the tile."""
    return (y - tile.f) / -PIXEL, (x - tile.c) / PIXEL


def edge_distance(tile: Tile, x: float, y: float) -> float:
    """Metres from the point to the nearest tile edge (negative: outside)."""
    return min(x - tile.c, tile.c + tile.width * PIXEL - x, y - (tile.f - tile.height * PIXEL), tile.f - y)


def choose_tile(tiles: dict, x_by_epsg: dict) -> Tile:
    """The tile whose footprint contains the point, farthest from its edge; ties go to the smallest tile id.
    ``x_by_epsg``: ``{epsg: (x, y)}`` of the point in each candidate CRS."""
    best = None
    for tid in sorted(tiles):
        t = tiles[tid]
        x, y = x_by_epsg[t.epsg]
        d = edge_distance(t, x, y)
        if d < 0:
            continue
        if best is None or d > best[0]:
            best = (d, t)
    if best is None:
        raise PlanError("no tile contains the point")
    return best[1]


def centred_topleft(tile: Tile, x: float, y: float) -> tuple[int, int]:
    """(i0, j0): top-left cell of the block whose centre (a lattice corner) is nearest the point, clamped so the block
    stays wholly inside the tile's whole cells."""
    row, col = point_to_rc(tile, x, y)
    i0 = math.floor(row / CHIP + 0.5) - N // 2
    j0 = math.floor(col / CHIP + 0.5) - N // 2
    return max(0, min(i0, tile.n_rows - N)), max(0, min(j0, tile.n_cols - N))


def block_inside_tile(tile: Tile, i0: int, j0: int) -> bool:
    return 0 <= i0 and 0 <= j0 and i0 + N <= tile.n_rows and j0 + N <= tile.n_cols


def block_corner(tile: Tile, i0: int, j0: int) -> tuple[float, float]:
    """(x0, y0): upper-left corner of the block in the tile CRS."""
    return tile.c + j0 * CHIP_M, tile.f - i0 * CHIP_M


def block_box(tile: Tile, i0: int, j0: int):
    from shapely.geometry import box

    x0, y0 = block_corner(tile, i0, j0)
    return box(x0, y0 - N * CHIP_M, x0 + N * CHIP_M, y0)


def shift_candidates(max_cells: int = 6):
    """Whole-chip shifts (di, dj) in a fixed order: by Chebyshev size, then Manhattan size, then (di, dj) ascending,
    with (0, 0) first. Used only if the fixed block leaves the tile or the district."""
    cand = [(di, dj) for di in range(-max_cells, max_cells + 1) for dj in range(-max_cells, max_cells + 1)]
    return sorted(cand, key=lambda s: (max(abs(s[0]), abs(s[1])), abs(s[0]) + abs(s[1]), s))


def fit_fixed(tile: Tile, i0: int, j0: int, ok_fn, max_cells: int = 6):
    """The fixed block if ``ok_fn(i, j)`` (and inside the tile) holds, else the first shift in ``shift_candidates``
    order that does. Returns ``(i, j, shift)`` with ``shift`` a (di, dj) tuple, (0, 0) if none."""
    for di, dj in shift_candidates(max_cells):
        i, j = i0 + di, j0 + dj
        if block_inside_tile(tile, i, j) and ok_fn(i, j):
            return i, j, (di, dj)
    raise PlanError("no block placement within the shift limit satisfies the rule")


def move_east(tile: Tile, i0: int, j0: int, clear_fn):
    """Move east by whole chips until ``clear_fn(i, j)`` holds. Returns ``(j, moves)`` (moves = number of chips)."""
    j = j0
    while True:
        if not block_inside_tile(tile, i0, j):
            raise PlanError("moving east left the tile before the block cleared the test footprints")
        if clear_fn(i0, j):
            return j, j - j0
        j += 1


def chip_list(tile: Tile, i0: int, j0: int, prefix: str) -> list[dict]:
    """The 16 chips: name, row0/col0 (pixels in the tile), x0/y0 (upper-left corner, tile CRS), block-relative r, c."""
    out = []
    for r in range(N):
        for c in range(N):
            row0, col0 = (i0 + r) * CHIP, (j0 + c) * CHIP
            out.append({"name": f"{prefix}_{r}{c}", "r": r, "c": c, "row0": row0, "col0": col0,
                        "x0": tile.c + col0 * PIXEL, "y0": tile.f - row0 * PIXEL})
    return out
