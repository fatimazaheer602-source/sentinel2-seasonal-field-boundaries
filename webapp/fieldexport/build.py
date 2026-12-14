"""Export of frozen predictions to GeoJSON and warped PNGs (build-spec-full Section 14.2). No Django.

    .venv/bin/python -I -B "<root>/webapp/fieldexport/build.py" --frozen configs/frozen.json \
        --predictions results/val-full/predictions --tuples results/val-full/tuples \
        --out data/processed/demo/val

Exit codes: 0 done, 2 refused (frozen mismatch, hash mismatch, missing precondition).
Geometry is for display only. Every number shown comes from the unsimplified rasters through
``fieldseg.metrics`` and ``fieldseg.aggregate``.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT / "webapp", _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import numpy as np  # noqa: E402

from fieldexport import polygons, rasters  # noqa: E402
from fieldexport.banners import BANNERS  # noqa: E402,F401
from fieldseg import aggregate, io, metrics, protocol, select as _select, xlayer  # noqa: E402

SIMPLIFY_TOLERANCE_M = polygons.SIMPLIFY_TOLERANCE_M
NDVI_RANGE = (-0.2, 1.0)
EXCLUDED_ARMS = ("PIXEL", "ONE")  # references, not arms to draw
SCORE_KEYS = ("F1_masked", "F1_unmasked", "P_masked", "R", "OS", "US", "BF_2", "TP", "FP_masked",
              "FP_unmasked", "FN", "n_pred_total", "n_ref_scored")
INT_SCORE_KEYS = ("TP", "FP_masked", "FP_unmasked", "FN", "n_pred_total", "n_ref_scored")
SEED_DEMO = 20261201
SIZE_LIMIT_BYTES = 300_000_000  # spec 14.2: "300 MB" read as decimal megabytes (Fatimah, 2026-12-02)
MAX_MEDIAN_SEGMENTS = 2000
OBJECT_TABLES_KEY = "_object_tables"  # reserved key of `scores`: {arm: (refs, preds)} read from read_1/


@dataclass(frozen=True)
class RefRaster:
    """The reference of one chip as the export needs it: extent (bool) and field_id (int). On split
    "test" this comes from read_1/ref_rasters/<fid>.npz and never from ``io.load_mask``."""
    extent: np.ndarray
    field_id: np.ndarray


# ----------------------------------------------------------------------------- small helpers


def _py(v):
    """numpy scalar -> python; non-finite float -> None."""
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else float(v)
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    return v


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _round(v, nd: int):
    v = _py(v)
    return None if v is None else round(v, nd)


def chip_numbers(t: dict) -> dict:
    """Chip-level numbers from one score tuple, through ``aggregate.METRICS`` (never re-derived here).
    A zero denominator gives None."""
    out = {k: _py(float(aggregate.METRICS[k](t))) for k in ("F1_masked", "F1_unmasked", "P_masked", "R", "OS", "US")}
    out["BF_2"] = _py(float(aggregate.METRICS["BF_2"](t)))
    for k in ("TP", "FP_masked", "FP_unmasked", "FN", "n_pred_total"):
        out[k] = int(t[k])
    out["n_ref_scored"] = int(t["TP"]) + int(t["FN"])
    return {k: out[k] for k in SCORE_KEYS}


def footprint(x, y) -> tuple[dict, list[float]]:
    """(GeoJSON Polygon of the chip's four corners in lon/lat, [west, south, east, north]).
    The ring runs upper-left, lower-left, lower-right, upper-right (counter-clockwise)."""
    import shapely

    x0, x1 = float(x[0]) - 5.0, float(x[-1]) + 5.0
    y1, y0 = float(y[0]) + 5.0, float(y[-1]) - 5.0  # y1 north, y0 south
    ring = shapely.Polygon([(x0, y1), (x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    (g,) = polygons.to_wgs84([ring])
    coords = [[float(a), float(b)] for a, b in g.exterior.coords]
    lons, lats = [c[0] for c in coords], [c[1] for c in coords]
    return {"type": "Polygon", "coordinates": [coords]}, [min(lons), min(lats), max(lons), max(lats)]


def _frame_labels(L: np.ndarray) -> np.ndarray:
    return np.unique(np.concatenate([L[0, :], L[-1, :], L[:, 0], L[:, -1]]))


def _write_geojson(fc: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fc, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def _layer(chip_dir: Path, name: str, kind: str, arm=None, month=None, n_features=None, bounds=None) -> dict:
    d = {"name": name, "kind": kind, "arm": arm, "month": month, "sha256": sha256_file(chip_dir / name),
         "n_features": n_features}
    if bounds is not None:
        d["bounds"] = [float(b) for b in bounds]
    return d


def _coverage_features(L: np.ndarray, x, y, props_for, events: list, what: str) -> list[dict]:
    """polygonize -> simplify as one coverage -> lon/lat -> Features. ``props_for(label)`` gives properties."""
    pairs = polygons.polygonize(L, x, y)
    geoms, ok = polygons.simplify_coverage([g for _, g in pairs], SIMPLIFY_TOLERANCE_M)
    if pairs and not ok:
        events.append(f"{what}: coverage_simplify result not valid; exported unsimplified")
    wgs = polygons.to_wgs84(geoms)
    return [{"geometry": g, "properties": props_for(lab)} for (lab, _), g in zip(pairs, wgs)]


# ----------------------------------------------------------------------------- one chip


def display_names(frozen: dict) -> dict[str, str]:
    """{file stem: frozen arm name}, e.g. 'A6LF' -> 'A6-LF', 'KM_at_base' -> 'KM@base' (S8). File names keep the stem;
    everything a viewer reads (manifest arms, layer and score arms, GeoJSON properties) carries the arm name."""
    return {_select.arm_file(a): a for a in (frozen or {}).get("arms", {})}


def _display_scores(scores: dict, display: dict[str, str]) -> dict:
    return {display.get(arm, arm): v for arm, v in scores.items()}


def export_chip(fid: str, split: str, ds, layers: dict[str, np.ndarray], mask, scores: dict, out_dir: Path,
                display: dict[str, str] | None = None) -> dict:
    """Write one chip's layers under ``out_dir/<fid>/`` and return its manifest entry.

    ds: ``xlayer.chip_dataset`` of the chip. layers: {arm: int32 label raster}. mask: an object with
    ``extent`` and ``field_id`` (an ``io.Mask`` or a ``RefRaster``), or None for an unlabelled chip. On split
    "test" the mask must be a ``RefRaster`` built from read_1/ref_rasters. scores: {arm: chip-level numbers}
    (None-able); the reserved key "_object_tables" carries {arm: (refs, preds)} read from
    read_1/object_tables, which replaces the computation on a test chip. display: {file stem: arm name} (S8); layer
    files keep the stem, every arm field written to the manifest or a GeoJSON property uses the arm name.
    """
    if split == "test" and mask is not None and not isinstance(mask, RefRaster):
        raise ValueError("split 'test' takes its reference only from read_1/ref_rasters (a RefRaster)")
    out_dir = Path(out_dir)
    chip_dir = out_dir / fid
    chip_dir.mkdir(parents=True, exist_ok=True)
    x, y = np.asarray(ds["x"].values), np.asarray(ds["y"].values)
    stack = np.asarray(ds["ndvi"].values, dtype=np.float64)
    dates = [str(np.datetime_as_string(t, unit="D")) for t in ds["time"].values]
    labelled = mask is not None
    scores = dict(scores or {})
    given_tables = scores.pop(OBJECT_TABLES_KEY, None)
    arms = sorted(layers)
    disp = (lambda a: (display or {}).get(a, a))
    events: list[str] = []

    R = None
    tables: dict[str, tuple[list, list]] = {}
    if labelled:
        R = np.where(np.asarray(mask.extent, dtype=bool), np.asarray(mask.field_id).astype(np.int64), 0)
        for arm in arms:
            if given_tables is not None and arm in given_tables:
                tables[arm] = (list(given_tables[arm][0]), list(given_tables[arm][1]))
            else:
                tables[arm] = metrics.object_tables(layers[arm], mask.extent, mask.field_id)

    entry_layers: list[dict] = []

    # prediction layers, one coverage per arm
    for arm in arms:
        P = np.asarray(layers[arm])
        traj = xlayer.label_trajectories(stack, P)
        traj_vals, traj_idx = traj.values, {int(v): i for i, v in enumerate(traj["label"].values)}
        sizes = dict(zip(*[a.tolist() for a in np.unique(P, return_counts=True)]))
        frame = {int(v) for v in _frame_labels(P)}
        by_label = {r["label"]: r for r in tables[arm][1]} if labelled else {}

        def props(lab, arm=arm, by_label=by_label, sizes=sizes, frame=frame, traj_vals=traj_vals, traj_idx=traj_idx):
            row = by_label.get(lab)
            area = int(sizes[lab])
            return {
                "chip_id": fid, "split": split, "arm": disp(arm), "label": int(lab),
                "area_px": area, "area_ha": round(area * 0.01, 4),
                "touches_frame": bool(row["touches_frame"]) if row else lab in frame,
                "status": row["status"] if row else "none",
                "matched_ref": _py(row["matched_ref"]) if row else None,
                "iou": _round(row["iou"], 4) if row else None,
                "best_for_refs": int(row["best_for_refs"]) if row else None,
                "under_seg": bool(row["under_seg"]) if row else False,
                "ndvi_mean": [_round(v, 4) for v in traj_vals[traj_idx[lab]]],
            }

        feats = _coverage_features(P, x, y, props, events, f"pred_{arm}")
        name = f"pred_{arm}.geojson"
        _write_geojson(polygons.feature_collection(feats), chip_dir / name)
        entry_layers.append(_layer(chip_dir, name, "pred", arm=disp(arm), n_features=len(feats)))

    # reference layer
    if labelled:
        traj = xlayer.label_trajectories(stack, R)
        traj_vals, traj_idx = traj.values, {int(v): i for i, v in enumerate(traj["label"].values)}
        static = {r["field_id"]: r for r in tables[arms[0]][0]} if arms else {}
        per_arm = {arm: {r["field_id"]: r for r in tables[arm][0]} for arm in arms}

        def rprops(lab):
            r0 = static[lab]
            area = int(r0["area_px"])
            return {
                "chip_id": fid, "field_id": int(lab), "area_px": area, "area_ha": round(area * 0.01, 4),
                "size_bin": r0["size_bin"], "touches_frame": bool(r0["touches_frame"]),
                "multipart": bool(r0["multipart"]),
                "ndvi_mean": [_round(v, 4) for v in traj_vals[traj_idx[lab]]],
                "per_arm": {disp(arm): {"status": per_arm[arm][lab]["status"],
                                  "best_pred": int(per_arm[arm][lab]["best_pred"]),
                                  "iou_best": _round(per_arm[arm][lab]["iou_best"], 4),
                                  "os_r": _round(per_arm[arm][lab]["os_r"], 4),
                                  "us_r": _round(per_arm[arm][lab]["us_r"], 4)} for arm in arms},
            }

        if arms:
            feats = _coverage_features(R, x, y, rprops, events, "ref")
            _write_geojson(polygons.feature_collection(feats), chip_dir / "ref.geojson")
            entry_layers.append(_layer(chip_dir, "ref.geojson", "ref", n_features=len(feats)))

    # rasters: six NDVI months and the July true colour
    for t, d in enumerate(dates):
        name = f"ndvi_{d}.png"
        b = rasters.warp_png(stack[t], x, y, cmap="viridis", vmin=NDVI_RANGE[0], vmax=NDVI_RANGE[1], out=chip_dir / name)
        entry_layers.append(_layer(chip_dir, name, "ndvi", month=d, bounds=b))
    b = rasters.truecolour_png(ds, chip_dir / "truecolour.png")
    entry_layers.append(_layer(chip_dir, "truecolour.png", "truecolour", bounds=b))

    fp, bbox = footprint(x, y)
    return {
        "file_id": fid, "country": fid[:2], "labelled": labelled, "scored": labelled, "note": "",
        "bbox_wgs84": bbox, "footprint": fp, "layers": entry_layers,
        "scores": {disp(arm): {k: _py(v) for k, v in scores[arm].items()} for arm in scores} if labelled else {},
        "events": events,
    }


def footprint_entry(fid: str, x, y, *, note: str, labelled: bool = False, scores: dict | None = None) -> dict:
    """A chip with no layers (chip-rule exclusion, or a chip outside the detailed set)."""
    fp, bbox = footprint(x, y)
    return {"file_id": fid, "country": fid[:2], "labelled": labelled, "scored": labelled, "note": note,
            "bbox_wgs84": bbox, "footprint": fp, "layers": [], "scores": scores or {}, "events": []}


# ----------------------------------------------------------------------------- manifest


def write_manifest(out_dir: Path, *, run_id: str, split: str, banner: str, frozen_sha256: str, code_sha256: str,
                   arms: list[str], chips: list[dict], extra: dict | None = None, created_utc: str | None = None) -> Path:
    doc = {
        "run_id": run_id, "split": split, "banner": banner, "frozen_sha256": frozen_sha256,
        "code_sha256": code_sha256,
        "created_utc": created_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "arms": list(arms), "chips": chips,
    }
    doc.update(extra or {})
    path = Path(out_dir) / "demo_manifest.json"
    path.write_text(json.dumps(doc, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    return path


def code_sha256(root: Path) -> str:
    """sha256 over the sorted (relative path, bytes) of src/fieldseg/*.py and webapp/fieldexport/*.py."""
    h = hashlib.sha256()
    for sub in ("src/fieldseg", "webapp/fieldexport"):
        for p in sorted((root / sub).glob("*.py")):
            h.update(str(p.relative_to(root)).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


# ----------------------------------------------------------------------------- chip sets


def seeded_draw(scored: list[str], n: int) -> list[str]:
    """The seeded draw in its draw order: ``default_rng(20261201).choice(sorted scored ids, n, replace=False)``."""
    ids = sorted(scored)
    return [str(i) for i in np.random.default_rng(SEED_DEMO).choice(ids, n, replace=False)]


def demo_chip_sets(scored: list[str], lf_only: list[str], excluded: list[str], stress: str | None,
                   n_seeded: int = 40) -> dict:
    """The fixed demo chip set (Section 14.2). ``draw`` keeps the draw order (the cut to 20 takes its first 20)."""
    draw = seeded_draw(scored, min(n_seeded, len(scored)))
    examples = seeded_draw(scored, min(4, len(scored)))
    return {"draw": draw, "seeded": sorted(draw), "examples": sorted(examples), "stress": stress,
            "lf_only": sorted(lf_only), "excluded": sorted(excluded)}


def limited_arms(tuples_by_arm: dict[str, dict]) -> list[str]:
    """Arms whose median frozen segment count over the scored chips exceeds 2,000 (size rule 1)."""
    return sorted(a for a, t in tuples_by_arm.items()
                  if float(np.median(np.asarray(t["n_pred_total"], dtype=np.float64))) > MAX_MEDIAN_SEGMENTS)


# ----------------------------------------------------------------------------- refusals and verification


def _verify_frozen(root: Path, frozen_path: Path) -> dict:
    """``fieldseg.frozen_run.verify_frozen``; any failure (or its absence) refuses the export."""
    from fieldseg import frozen_run  # DRIVER's module; imported late so tests can replace this function

    return frozen_run.verify_frozen(root, frozen_path)


def verify_hash_manifest(directory: Path, name: str = "MANIFEST.sha256") -> list[str]:
    """Check every ``<sha256>  <relative path>`` line of ``directory/name``. Returns the relative paths.
    Raises ValueError on a missing manifest, a missing file or any mismatch."""
    mpath = Path(directory) / name
    if not mpath.is_file():
        raise ValueError(f"{mpath} is missing")
    rels = []
    for line in mpath.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, _, rel = line.partition("  ")
        rel = rel.strip().lstrip("*")
        target = (Path(directory) / rel)
        if not target.is_file():
            raise ValueError(f"{target} listed but missing")
        if sha256_file(target) != digest.strip():
            raise ValueError(f"sha256 mismatch: {target}")
        rels.append(rel)
    return rels


def _load_mask_for(fid: str, split: str, masks_dir: Path | None):
    """The only door to ``io.load_mask`` in this module. A test id never goes through it."""
    if split == "test":
        raise PermissionError(f"{fid}: a test chip's reference comes from read_1/ref_rasters, never from io.load_mask")
    return io.load_mask(Path(masks_dir) / f"{fid}_S2label_10m_256.tif")


def _image_path(images_dir: Path, fid: str) -> Path:
    return Path(images_dir) / f"{fid}_S2_10m_256.nc"


def _load_tuples(tuples_dir: Path, arms=None) -> dict[str, dict]:
    out = {}
    for p in sorted(Path(tuples_dir).glob("*.npz")):
        if arms is not None and p.stem not in arms:
            continue
        with np.load(p, allow_pickle=False) as z:
            out[p.stem] = {k: z[k] for k in z.files}
    return out


def _tuple_scores(tuples: dict[str, dict], fid: str) -> dict:
    out = {}
    for arm, t in tuples.items():
        chips = [str(c) for c in t["chips"]]
        if fid in chips:
            i = chips.index(fid)
            out[arm] = chip_numbers({k: v[i] for k, v in t.items() if k != "chips"})
    return out


def _load_labels(pred_dir: Path, arm: str, fid: str) -> np.ndarray:
    with np.load(Path(pred_dir) / arm / f"{fid}.npz", allow_pickle=False) as z:
        return z["labels"].astype(np.int32)


def _chipset_lists(cs: dict) -> tuple[list[str], list[str], list[str]]:
    """(scored, lf_only, excluded) ids from configs/chipsets.json (version 2). Keys read: "scored", "lf_only" (each a
    dict holding an "ids" list, or a list) and "chip_rule_exclusions" (a dict id -> count of pixels without a valid
    month; the older key "excluded" is accepted when it is the one present)."""
    def ids(v):
        if isinstance(v, dict) and "ids" in v:
            v = v["ids"]
        return sorted(v if not isinstance(v, dict) else v.keys())

    return ids(cs["scored"]), ids(cs["lf_only"]), ids(cs["chip_rule_exclusions"] if "chip_rule_exclusions" in cs else cs["excluded"])


def _dir_bytes(p: Path) -> int:
    return sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file())


# ----------------------------------------------------------------------------- main


def _fail(msg: str) -> int:
    print(f"refused: {msg}", file=sys.stderr)
    return 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--frozen", required=True)
    ap.add_argument("--predictions", required=True)
    ap.add_argument("--tuples", help="validation: results/val-full/tuples")
    ap.add_argument("--out", required=True)
    ap.add_argument("--split", choices=("val", "test"), default="val")
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--chipsets")
    ap.add_argument("--images-dir")
    ap.add_argument("--masks-dir")
    ap.add_argument("--read-dir", help="test: results/test/read_1 (hashed artefacts only)")
    ap.add_argument("--stress-chip")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        import threadpoolctl

        threadpoolctl.threadpool_limits(1)
        ver = _verify_frozen(root, Path(a.frozen))
    except Exception as e:  # any failure of the frozen check refuses
        return _fail(f"verify_frozen: {type(e).__name__}: {e}")
    try:  # 10.6: a script that reads labels refuses unless its label-touch row exists (R28 validation, R30 test)
        protocol.require_touch(root, "R30" if a.split == "test" else "R28")
    except SystemExit as e:
        return int(e.code or 2)
    frozen_sha = sha256_file(Path(a.frozen))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pred_dir = Path(a.predictions)

    if a.split == "test":
        if not a.read_dir or not a.images_dir:
            return _fail("--split test needs --read-dir and --images-dir")
        read = Path(a.read_dir)
        try:
            verify_hash_manifest(read)
            verify_hash_manifest(pred_dir)
        except ValueError as e:
            return _fail(str(e))
        tuples = _load_tuples(read / "tuples")
        tuples = {k: v for k, v in tuples.items() if k not in EXCLUDED_ARMS}
        scored = sorted({str(c) for t in tuples.values() for c in t["chips"]})
        sets = demo_chip_sets(scored, [], [], None)
        detailed = set(sets["seeded"]) | set(sets["examples"])
        split, run_id = "test", "test-" + frozen_sha[:12]
    else:
        if not (a.tuples and a.images_dir and a.masks_dir):
            return _fail("--split val needs --tuples, --images-dir and --masks-dir")
        cs_path = Path(a.chipsets) if a.chipsets else root / "configs" / "chipsets.json"
        scored, lf_only, excluded = _chipset_lists(json.loads(cs_path.read_text(encoding="utf-8")))
        tuples = {k: v for k, v in _load_tuples(a.tuples).items() if k not in EXCLUDED_ARMS}
        sets = demo_chip_sets(scored, lf_only, excluded, a.stress_chip)
        detailed = set(sets["seeded"]) | set(sets["examples"]) | set(sets["lf_only"]) | ({a.stress_chip} if a.stress_chip else set())
        split, run_id = "val", "val-" + frozen_sha[:12]

    arms = sorted(tuples)
    display = display_names(json.loads(Path(a.frozen).read_text(encoding="utf-8")))
    limited = limited_arms(tuples)
    manifest_extra = {"layers_limited": {display.get(a_, a_): "median segment count > 2,000" for a_ in limited},
                      # code_sha256 below is this export's own hash; the freeze's code hash is kept beside it (S8)
                      "code_sha256_scope": "the export's own hash: sha256 over src/fieldseg/*.py and webapp/fieldexport/*.py; "
                                           "not the code_sha256 of frozen.json, which is frozen_code_sha256",
                      "frozen_code_sha256": (ver or {}).get("code_sha256")}
    all_ids = sorted(set(scored) | set(sets["lf_only"]) | set(sets["excluded"]))
    chips: list[dict] = []

    def build_one(fid: str, layer_arms: list[str]) -> dict:
        chip = io.load_chip(_image_path(a.images_dir, fid))
        ds = xlayer.chip_dataset(chip)
        scores = _tuple_scores(tuples, fid)
        labelled = fid in scored
        mask = None
        if labelled and split == "test":
            with np.load(read / "ref_rasters" / f"{fid}.npz", allow_pickle=False) as z:
                mask = RefRaster(z["extent"].astype(bool), z["field_id"])
            scores[OBJECT_TABLES_KEY] = {}
            for arm in layer_arms:
                d = json.loads((read / "object_tables" / arm / f"{fid}.json").read_text(encoding="utf-8"))
                scores[OBJECT_TABLES_KEY][arm] = (d["refs"], d["preds"]) if isinstance(d, dict) else (d[0], d[1])
        elif labelled:
            mask = _load_mask_for(fid, split, a.masks_dir)
            io.check_alignment(chip, mask)
        layers = {arm: _load_labels(pred_dir, arm, fid) for arm in layer_arms}
        entry = export_chip(fid, split, ds, layers, mask, scores, out, display)
        return entry

    for fid in all_ids:
        if fid in sets["excluded"]:
            chip = io.load_chip(_image_path(a.images_dir, fid))
            chips.append(footprint_entry(fid, chip.x, chip.y, note="excluded: pixels with no valid month"))
            continue
        if fid in detailed:
            layer_arms = [x for x in arms if x not in limited or fid in sets["examples"]]
            entry = build_one(fid, layer_arms)
            if fid in sets["lf_only"]:
                entry["note"] = ("excluded from scoring (Phase 0 waiver); reference not shown" if fid == "FR_16124"
                                 else "no declared reference parcels")
        else:
            chip = io.load_chip(_image_path(a.images_dir, fid))
            entry = footprint_entry(fid, chip.x, chip.y, note="", labelled=fid in scored,
                                    scores=_display_scores(_tuple_scores(tuples, fid), display))
        chips.append(entry)

    total = _dir_bytes(out)
    if total > SIZE_LIMIT_BYTES:
        keep = set(sets["draw"][:20]) | set(sets["examples"]) | set(sets["lf_only"]) | ({a.stress_chip} if a.stress_chip else set())
        drop = [e for e in chips if e["layers"] and e["file_id"] in set(sets["seeded"]) and e["file_id"] not in keep]
        for e in drop:
            for lay in e["layers"]:
                (out / e["file_id"] / lay["name"]).unlink()
            (out / e["file_id"]).rmdir()
            e["layers"] = []
            e["events"].append("layers dropped: total over 300 MB, seeded set cut to the first 20 draws")
        manifest_extra["size_rule_2"] = "40 seeded chips reduced to the first 20 of the draw order"
        if _dir_bytes(out) > SIZE_LIMIT_BYTES:
            return _fail("export still over 300 MB after the cut to 20 chips; nothing cut silently, escalate")
    p = write_manifest(out, run_id=run_id, split=split, banner=BANNERS[split], frozen_sha256=frozen_sha,
                       code_sha256=code_sha256(root), arms=sorted(display.get(x, x) for x in arms), chips=chips, extra=manifest_extra)
    print(f"wrote {p} ({len(chips)} chips, {len(arms)} arms)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
