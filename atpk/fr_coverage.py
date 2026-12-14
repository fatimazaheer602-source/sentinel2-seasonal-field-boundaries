"""France coverage figure (design Section 10, Decision 15): where the French numbers come from. Image-only.

    .venv/bin/python -I -B atpk/fr_coverage.py --outline <France GeoJSON under data/raw/naturalearth/> --out-dir <dir>
                                               [--root R]

Inputs, and only these (Section 10):
  - ``configs/chipsets.json``: ``lf.ids`` (the French validation LF chips) and the top-level ``centres`` of those ids;
  - ``results/test/predictions/chips.json``: ``predicted`` and ``centres`` (written from images by the prediction step,
    before any test mask existed). This single file is the only path under ``results/test/`` that may be opened;
  - a Natural Earth admin-0 GeoJSON (outline), clipped to metropolitan France.
No mask, no reference raster, no exclusion list, nothing under the sealed folder is opened: ``read_json`` refuses.

Writes ``fr-coverage.png``, ``fr-coverage-caption.txt`` and ``fr-coverage.json`` into ``--out-dir``.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from atpk import common as C  # noqa: E402

TILE_M = 2560.0
TILE_KM2 = (TILE_M / 1000.0) ** 2        # 6.5536
UAA_KM2 = 267_000.0                      # France utilised agricultural area, about 26.7 Mha (Section 10)
EXPECTED = {"val": 269, "test": 282}     # Decision 15
METROPOLE_LON, METROPOLE_LAT = (-6.0, 10.0), (41.0, 52.0)  # keeps mainland and Corsica, drops overseas departements
TEST_CHIPS_REL = ("results", "test", "predictions", "chips.json")


class ForbiddenCoverageRead(C.AtRefusal):
    """The coverage figure may open only the inputs of Section 10."""


def check_readable(root: Path, path: Path) -> Path:
    """Pure string check. Allowed: configs/chipsets.json, the one test chips.json, and a GeoJSON under
    data/raw/naturalearth/. Everything else is refused, the sealed folder, masks and ``results/test`` in particular."""
    root = os.path.normpath(os.path.abspath(str(root)))
    ap = os.path.normpath(os.path.abspath(str(path)))
    allowed = {os.path.join(root, "configs", "chipsets.json"), os.path.join(root, *TEST_CHIPS_REL)}
    ne = os.path.join(root, "data", "raw", "naturalearth") + os.sep
    if ap in allowed or (ap.startswith(ne) and ap.endswith((".geojson", ".json"))):
        return Path(ap)
    raise ForbiddenCoverageRead(f"fr_coverage may not open {ap}")


def read_json(root: Path, path: Path):
    p = check_readable(root, path)
    with open(p, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ----------------------------------------------------------------------------- inputs
def tile_centres(root: Path) -> dict:
    """{"val": {id: (x, y)}, "test": {id: (x, y)}} in EPSG:3035 metres, from the two image-only lists."""
    root = Path(root)
    cs = read_json(root, root / "configs" / "chipsets.json")
    val_ids = list(cs["lf"]["ids"])
    cen = cs["centres"]
    val = {i: (float(cen[i][0]), float(cen[i][1])) for i in val_ids}
    ts = read_json(root, root.joinpath(*TEST_CHIPS_REL))
    test = {i: (float(ts["centres"][i][0]), float(ts["centres"][i][1])) for i in ts["predicted"]}
    both = set(val) & set(test)
    if both:
        raise C.AtRefusal(f"{len(both)} ids are in both lists, e.g. {sorted(both)[:3]}")
    return {"val": val, "test": test}


def arithmetic(n_val: int, n_test: int) -> dict:
    n = n_val + n_test
    area = n * TILE_KM2
    pct = 100.0 * area / UAA_KM2
    return {"n_val": n_val, "n_test": n_test, "n_tiles": n, "tile_km2": TILE_KM2, "area_km2": round(area, 1),
            "uaa_km2": UAA_KM2, "percent": pct, "at_most_percent": math.ceil(pct * 10 - 1e-9) / 10.0,
            "rounding": "at_most_percent = ceiling of percent to one decimal (1.3524 -> 1.4); percent is printed to 2 dp",
            "matches_decision_15": (n_val, n_test) == (EXPECTED["val"], EXPECTED["test"])}


def caption(a: dict) -> str:
    return (f"Where the French numbers come from: {a['n_tiles']} Sentinel-2 tiles of 2.56 × 2.56 km "
            f"({a['n_val']} validation and {a['n_test']} test tiles that passed the image-only chip rule), at most "
            f"{a['at_most_percent']:.1f}% of France's farmland. They are the AI4Boundaries sample, whose split into "
            "validation and test is random; results describe these tiles. "
            f"Arithmetic: {a['n_tiles']} × {a['tile_km2']:.4f} km² = {a['area_km2']:,.1f} km²; France's utilised "
            f"agricultural area is about 26.7 Mha ({a['uaa_km2']:,.0f} km², 2020 agricultural census, provisional), so "
            f"the tiles cover at most {a['percent']:.2f}%, written \"at most {a['at_most_percent']:.1f}%\" "
            "(\"at most\" because the tiles also contain forest, towns and water).")


# ----------------------------------------------------------------------------- outline
def metropolitan_france(doc: dict):
    """Polygons (EPSG:4326) of metropolitan France from a Natural Earth admin-0 GeoJSON: the France feature, keeping the
    parts whose representative point lies in lon -6..10, lat 41..52."""
    from shapely.geometry import shape

    def is_france(p):
        return p.get("ADM0_A3") == "FRA" or p.get("ISO_A3") == "FRA" or p.get("ADMIN") == "France" or p.get("NAME") == "France"

    hits = [f for f in doc.get("features", []) if is_france(f.get("properties", {}))]
    if len(hits) != 1:
        raise C.AtRefusal(f"{len(hits)} France features in the outline file, expected 1")
    g = shape(hits[0]["geometry"])
    parts = list(g.geoms) if hasattr(g, "geoms") else [g]
    keep = []
    for p in parts:
        pt = p.representative_point()
        if METROPOLE_LON[0] <= pt.x <= METROPOLE_LON[1] and METROPOLE_LAT[0] <= pt.y <= METROPOLE_LAT[1]:
            keep.append(p)
    if not keep:
        raise C.AtRefusal("no metropolitan part found in the France outline")
    return keep


def outline_3035(parts) -> list:
    from pyproj import Transformer
    from shapely.ops import transform

    t = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    return [transform(t.transform, p) for p in parts]


# ----------------------------------------------------------------------------- the figure
def draw(parts_3035, centres: dict, a: dict, cap: str, out_png: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import textwrap
    from matplotlib.patches import Patch, Polygon, Rectangle

    fig, ax = plt.subplots(figsize=(8, 9.6), dpi=150)
    for p in parts_3035:
        polys = list(p.geoms) if hasattr(p, "geoms") else [p]
        for q in polys:
            ax.add_patch(Polygon(list(q.exterior.coords), closed=True, facecolor="#f0f0f0", edgecolor="#555555",
                                 linewidth=0.6))
    colours = {"val": "#1b6ca8", "test": "#d95f02"}
    for split, pts in centres.items():
        for (x, y) in pts.values():  # true 2,560 m squares; a thin edge keeps them visible at this scale
            ax.add_patch(Rectangle((x - TILE_M / 2, y - TILE_M / 2), TILE_M, TILE_M, facecolor=colours[split],
                                   edgecolor=colours[split], linewidth=0.8))
    if parts_3035:
        b = [p.bounds for p in parts_3035]
        ax.set_xlim(min(v[0] for v in b) - 20000, max(v[2] for v in b) + 20000)
        ax.set_ylim(min(v[1] for v in b) - 20000, max(v[3] for v in b) + 20000)
    ax.set_aspect("equal")
    ax.set_xlabel("EPSG:3035 easting (m)")
    ax.set_ylabel("EPSG:3035 northing (m)")
    ax.legend(handles=[Patch(color=colours["val"], label=f"validation ({a['n_val']})"),
                       Patch(color=colours["test"], label=f"test ({a['n_test']})")], loc="upper left", frameon=False)
    ax.set_title("Coverage of the French sample")
    fig.text(0.02, 0.01, "\n".join(textwrap.wrap(cap, 105)), fontsize=6.5, va="bottom", ha="left")
    fig.subplots_adjust(bottom=0.17)
    fig.savefig(out_png)
    plt.close(fig)


def make_figure(root: Path, outline_path: Path, out_dir: Path, *, expected=(EXPECTED["val"], EXPECTED["test"])) -> dict:
    """``expected``: the ruled counts (Decision 15). Any other count halts before anything is drawn or written; the
    command line never changes it (tests pass ``None`` to use small synthetic footprints)."""
    root, out_dir = Path(root), Path(out_dir)
    centres = tile_centres(root)
    got = (len(centres["val"]), len(centres["test"]))
    if expected is not None and got != tuple(expected):
        raise C.AtRefusal(f"tile counts {got} (validation, test) differ from the ruled {tuple(expected)} of Decision 15 "
                          "(551 tiles, 'at most 1.4%'): halt and ask")
    parts = outline_3035(metropolitan_france(read_json(root, outline_path)))
    a = arithmetic(len(centres["val"]), len(centres["test"]))
    cap = caption(a)
    out_dir.mkdir(parents=True, exist_ok=True)
    draw(parts, centres, a, cap, out_dir / "fr-coverage.png")
    (out_dir / "fr-coverage-caption.txt").write_text(cap + "\n", encoding="utf-8")
    (out_dir / "fr-coverage.json").write_text(json.dumps(a, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return a


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--outline", required=True)
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        from atpk import at_protocol as AP
        AP.entry_guard(root)
        C.install_standard_hook(root)
        r = make_figure(root, Path(a.outline), Path(a.out_dir))
        print(f"tiles {r['n_tiles']} ({r['n_val']} val + {r['n_test']} test), {r['area_km2']} km2, "
              f"at most {r['at_most_percent']}% of farmland; matches Decision 15: {r['matches_decision_15']}")
        return 0
    except C.protocol.ProtocolError as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
