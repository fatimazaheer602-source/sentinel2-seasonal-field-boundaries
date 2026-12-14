"""Part B precompute: per-run size and season statistics for the map dashboard (spec demo-viz-spec.md, B.0).

Reads only the demo database (exportrun, chip and pred rows of layer; never chipscore) and the prediction GeoJSON files it
lists. Every feature goes through vizdata.common.pred_props, so no label-derived property is ever read. Image-derived
numbers only: segment sizes and the mean greenness (NDVI) of each segment per month. Nothing is scored here.

Run as a file (not -m), because -I removes the current directory from sys.path:
  .venv/bin/python -I -B vizdata/dashboard.py --root "$PWD" --db webapp/db.sqlite3 --out webapp/fieldmap/static/fieldmap/viz
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
for _p in (_HERE, _HERE / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import numpy as np  # noqa: E402

from vizdata import common  # noqa: E402

SCHEMA = 1
NMONTHS = 6
FREEZE_FILE = "frozen_v3.json"
REGION_ARM = {"at-test": "A6^T"}  # every region row uses one set of settings; Austria uses the French settings


def is_block(run_id):
    return run_id.startswith("block-")


def run_kind(run_id, split):
    if is_block(run_id):
        return "block"
    return {"val": "val", "test": "test", "at-test": "at-test", "unlabelled": "unlabelled"}.get(split, "synthetic")


def wquantile(values, weights, q):
    """Weighted quantile: the first value (in ascending order) whose cumulative weight reaches q of the total."""
    values = np.asarray(values, dtype=float)
    weights = np.asarray(weights, dtype=float)
    if values.size == 0 or weights.sum() <= 0:
        return None
    order = np.argsort(values, kind="stable")
    cw = np.cumsum(weights[order])
    idx = int(np.searchsorted(cw, q * cw[-1] - 1e-12, side="left"))
    return float(values[order][min(idx, values.size - 1)])


def rows_from_features(features):
    """Allow-listed properties only -> arrays: px, ha, cls, ndvi (n x 6, NaN where missing)."""
    px, ha, cls, nd = [], [], [], []
    for f in features:
        p = common.pred_props(f)
        if p["area_px"] is None:
            continue
        px.append(float(p["area_px"]))
        ha.append(float(p["area_ha"]) if p["area_ha"] is not None else float(p["area_px"]) / 100.0)
        cls.append(common.size_class(p["area_px"], bool(p["touches_frame"])))
        v = p["ndvi_mean"]
        row = [float("nan")] * NMONTHS
        if isinstance(v, list) and len(v) == NMONTHS:
            row = [float(x) if isinstance(x, (int, float)) else float("nan") for x in v]
        nd.append(row)
    return (np.array(px), np.array(ha), np.array(cls, dtype=int), np.array(nd).reshape(-1, NMONTHS))


def arm_stats(px, ha, cls, nd):
    """The schema entry of one arm on one tile (or pooled over a block): sizes and the area-weighted greenness band."""
    n = int(px.size)
    total = float(px.sum())
    share = [float(px[cls == k].sum() / total) if total > 0 else 0.0 for k in range(5)]
    count = [int((cls == k).sum()) for k in range(5)]
    inner = cls != 4
    awm = wquantile(ha[inner], px[inner], 0.5) if inner.any() else None
    band = [[], [], []]
    tile = []
    for m in range(NMONTHS):
        ok = ~np.isnan(nd[:, m])
        for qi, q in enumerate((0.25, 0.5, 0.75)):
            band[qi].append(wquantile(nd[ok, m], px[ok], q) if ok.any() else None)
        tile.append(float((nd[ok, m] * px[ok]).sum() / px[ok].sum()) if ok.any() and px[ok].sum() > 0 else None)
    return common.rnd({"n": n, "n_edge": count[4], "area_share": share, "count": count,
                       "awm_ha": awm, "ndvi_band": band, "ndvi_tile": tile})


def load_features(path):
    """One prediction GeoJSON file; the only place a prediction file is opened."""
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh).get("features", [])


def read_runs(conn):
    return conn.execute("SELECT id, run_id, split, frozen_sha256, manifest_sha256, created_utc FROM fieldmap_exportrun "
                        "ORDER BY created_utc DESC, id DESC").fetchall()


def read_layers(conn, run_pk):
    """Prediction layers only (kind = 'pred'): (file_id, arm, relpath). No reference layer is ever selected."""
    return conn.execute("SELECT c.file_id, l.arm, l.relpath FROM fieldmap_layer l JOIN fieldmap_chip c ON c.id = l.chip_id "
                        "WHERE c.run_id = ? AND l.kind = 'pred' ORDER BY c.file_id, l.arm", (run_pk,)).fetchall()


def build_run(conn, run_row, data_dir):
    """-> (run json, pooled) where pooled[arm] = stacked arrays over all tiles of the run (for the region comparison)."""
    pk, run_id, split, _f, manifest, _c = run_row
    data_dir = Path(data_dir)
    tiles, parts = {}, {}
    for file_id, arm, relpath in read_layers(conn, pk):
        feats = load_features(data_dir / relpath)
        if not feats:
            continue
        rows = rows_from_features(feats)
        tiles.setdefault(file_id, {})[arm] = arm_stats(*rows)
        parts.setdefault(arm, []).append(rows)
    pooled = {a: tuple(np.concatenate([p[i] for p in ps]) for i in range(4)) for a, ps in parts.items()}
    out = {"schema": SCHEMA, "run_id": run_id, "manifest_sha256": manifest, "kind": run_kind(run_id, split),
           "classes": common.CLASSES, "class_px": common.CLASS_PX, "tiles": tiles}
    if is_block(run_id):
        out["block"] = {a: arm_stats(*pooled[a]) for a in sorted(pooled)}
    return out, pooled


def select_runs(rows):
    """Newest run of each kind: val (the frozen_v3 one preferred is handled by the caller), at-test, pk, one block per region."""
    chosen, seen = [], set()
    for r in rows:  # newest first
        run_id, split = r[1], r[2]
        if split == "synthetic":
            continue
        key = ("block", run_id.split("-")[1]) if is_block(run_id) else (split,)
        if key in seen:
            continue
        seen.add(key)
        chosen.append(r)
    return chosen


def season_of(tile_values):
    """Median and quartiles across tiles of the tile's mean greenness, per month."""
    a = np.array([[np.nan if v is None else v for v in t] for t in tile_values], dtype=float)
    return common.rnd({"median": np.nanmedian(a, axis=0), "q25": np.nanpercentile(a, 25, axis=0),
                       "q75": np.nanpercentile(a, 75, axis=0)})


def region_row(key, label, run_id, run_json, pooled, arm):
    tiles = [t[arm]["ndvi_tile"] for t in run_json["tiles"].values() if arm in t]
    if arm not in pooled or not tiles:
        return None
    st = arm_stats(*pooled[arm])
    return {"key": key, "label": label, "run_id": run_id, "arm": arm, "area_share": st["area_share"], "count": st["count"], "awm_ha": st["awm_ha"],
            "n_tiles": len(tiles), "n_segments": st["n"], "season": season_of(tiles)}


def build_regions(built, frozen_sha):
    """built: {run_id: (split, frozen_sha, run_json, pooled)} -> regions.json (A6 everywhere)."""
    def pick(pred):
        for rid, (split, fsha, rj, pooled) in built.items():  # built is newest first
            if pred(rid, split, fsha):
                return rid, rj, pooled
        return None

    def n_of(rj, arm):
        return sum(1 for t in rj["tiles"].values() if arm in t)

    g1, g2 = [], []
    spec1 = [("block-fr", "Beauce, France", "fr"), ("block-at", "Marchfeld, Austria", "at"), ("block-pk", "Sahiwal, Punjab", "pk")]
    for key, name, reg in spec1:
        hit = pick(lambda rid, s, f, reg=reg: is_block(rid) and rid.split("-")[1] == reg)
        if hit:
            row = region_row(key, "%s (%d tiles)" % (name, n_of(hit[1], "A6")), hit[0], hit[1], hit[2], "A6")
            if row:
                g1.append(row)
    hit = pick(lambda rid, s, f: s == "unlabelled" and not is_block(rid))
    if hit:
        row = region_row("pk", "Punjab, %d single tiles" % n_of(hit[1], "A6"), hit[0], hit[1], hit[2], "A6")
        if row:
            g1.append(row)
    hit = (pick(lambda rid, s, f: s == "val" and f == frozen_sha) or pick(lambda rid, s, f: s == "val"))
    if hit:
        row = region_row("fr-val", "France, %d validation tiles with map layers" % n_of(hit[1], "A6"), hit[0], hit[1], hit[2], "A6")
        if row:
            g2.append(row)
    hit = pick(lambda rid, s, f: s == "at-test")
    if hit:
        row = region_row("at-test", "Austria, %d test tiles with map layers" % n_of(hit[1], "A6^T"), hit[0], hit[1], hit[2], "A6^T")
        if row:
            g2.append(row)
    groups = []
    if g1:
        groups.append({"title": "Our 2019 composites, same recipe", "rows": g1})
    if g2:
        groups.append({"title": "AI4Boundaries composites", "rows": g2})
    return {"schema": SCHEMA, "classes": common.CLASSES, "groups": groups}


def build(db, data_dir, out, run_ids=None, frozen_sha=None):
    """Write runs/<run_id>.json for each chosen run and regions.json. Returns the list of files written."""
    conn = common.open_ro(db)
    try:
        rows = read_runs(conn)
        chosen = [r for r in rows if r[1] in run_ids] if run_ids else select_runs(rows)
        built, written = {}, []
        for r in chosen:
            rj, pooled = build_run(conn, r, data_dir)
            built[r[1]] = (r[2], r[3], rj, pooled)
            path = Path(out) / "runs" / (r[1] + ".json")
            common.write_json(path, rj)
            written.append(path)
        reg = build_regions(built, frozen_sha)
        if reg["groups"]:
            common.write_json(Path(out) / "regions.json", reg)
            written.append(Path(out) / "regions.json")
        return written
    finally:
        conn.close()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data", default=None, help="demo data directory (default: <root>/data/processed/demo)")
    ap.add_argument("--runs", nargs="*", default=None)
    a = ap.parse_args(argv)
    root = common.add_paths(a.root)
    data = Path(a.data) if a.data else root / "data" / "processed" / "demo"
    try:
        frozen = hashlib.sha256((root / "configs" / FREEZE_FILE).read_bytes()).hexdigest()
    except OSError:
        frozen = None
    files = build(Path(a.db), data, Path(a.out), a.runs, frozen)
    total = sum(f.stat().st_size for f in files)
    print("wrote %d files, %.1f KB" % (len(files), total / 1024))


if __name__ == "__main__":
    main()
