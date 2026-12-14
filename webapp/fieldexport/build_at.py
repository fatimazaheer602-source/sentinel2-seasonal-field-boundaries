"""Display export of the Austrian test read (extension design 3.2 Web, 2.4, R46). No Django, no mask.

    .venv/bin/python -I -B "<root>/webapp/fieldexport/build_at.py" [--root R] [--out R/data/processed/demo/at-test] --read-manifest-sha256 <sha256 of read_<n>/MANIFEST.sha256>

Reads only the artefacts ``atpk/at_read.py`` wrote for the COMPLETED Austrian read (``results/at/test/read_<n>/``, ``n``
taken from ``test_reads.jsonl``: exactly one read may be completed; read 1 crashed before any mask was fetched, read 2
completed). Layout: ``tuples/{T,L,X}``,
``object_tables/{T,L,X}/<arm_file>/<fid>.json.gz``, ``ref_rasters/<fid>.npz``, ``summary.json``), the hashed predictions and
the chip images. It never calls ``io.load_mask``, computes no score, aggregate, CI or contrast, and never calls
``metrics.object_tables``: match statuses are copied from the stored object tables, chip numbers come from the stored
tuples through ``aggregate.METRICS``. The functions below are copies of ``build.py`` (which stays byte-identical, R1).

Refuses (exit 2) unless: no ``results/test/read_1/UNSEALED`` marker (the FRENCH read 1); row R46 in ``configs/label_touch.json``; exactly one
Austrian read is completed in ``results/at/test/test_reads.jsonl``; ``read_<n>/MANIFEST.sha256`` and the predictions manifest verify;
``read_<n>/MANIFEST.sha256`` equals the hash pinned on the command line; when n >= 2 ``docs/worklog.md`` holds the
``GO AT-test-read-2`` line; ``predictions/freezes.json`` agrees with the freeze files on disk; the output directory is absent or empty.

Arms are shown per freeze: ``A6^T`` (frozen_v3), ``A6^L`` (Austrian freeze); the A6-px freeze shows ``A6-px^L``,
``C6x^L`` and ``A6-px^T``. Layers are drawn only for the arms that have stored object tables.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import gzip  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from dataclasses import dataclass  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "webapp", _ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import numpy as np  # noqa: E402

from atpk import common as C  # noqa: E402  (paths, R46 row, UNSEALED marker, read state; installs no hook)
from fieldexport import polygons, rasters  # noqa: E402
from fieldexport.banners import BANNERS  # noqa: E402
from fieldseg import aggregate, io, select as _select, xlayer  # noqa: E402

SPLIT = "at-test"
SIMPLIFY_TOLERANCE_M = polygons.SIMPLIFY_TOLERANCE_M
NDVI_RANGE = (-0.2, 1.0)
EXCLUDED_ARMS = ("PIXEL", "ONE")
SCORE_KEYS = ("F1_masked", "F1_unmasked", "P_masked", "R", "OS", "US", "BF_2", "TP", "FP_masked",
              "FP_unmasked", "FN", "n_pred_total", "n_ref_scored")
SEED_DEMO = 20261201
SIZE_LIMIT_BYTES = 300_000_000
MAX_MEDIAN_SEGMENTS = 2000
FREEZES = ("T", "L", "X")
#: display name of an X arm (A6-px's own names carry the freeze: the Austrian tau is ^L, the French tau ^T)
X_DISPLAY = {"A6-px": "A6-px^L", "C6x": "C6x^L", "A6-px@T": "A6-px^T"}


class Refusal(Exception):
    pass


@dataclass(frozen=True)
class RefRaster:
    extent: np.ndarray
    field_id: np.ndarray


# ----------------------------------------------------------------------------- helpers copied from build.py
def _py(v):
    if v is None:
        return None
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else float(v)
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    return v


def _round(v, nd: int):
    v = _py(v)
    return None if v is None else round(v, nd)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def chip_numbers(t: dict) -> dict:
    out = {k: _py(float(aggregate.METRICS[k](t))) for k in ("F1_masked", "F1_unmasked", "P_masked", "R", "OS", "US")}
    out["BF_2"] = _py(float(aggregate.METRICS["BF_2"](t)))
    for k in ("TP", "FP_masked", "FP_unmasked", "FN", "n_pred_total"):
        out[k] = int(t[k])
    out["n_ref_scored"] = int(t["TP"]) + int(t["FN"])
    return {k: out[k] for k in SCORE_KEYS}


def footprint(x, y) -> tuple[dict, list[float]]:
    import shapely

    x0, x1 = float(x[0]) - 5.0, float(x[-1]) + 5.0
    y1, y0 = float(y[0]) + 5.0, float(y[-1]) - 5.0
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


def _coverage_features(L, x, y, props_for, events: list, what: str) -> list[dict]:
    pairs = polygons.polygonize(L, x, y)
    geoms, ok = polygons.simplify_coverage([g for _, g in pairs], SIMPLIFY_TOLERANCE_M)
    if pairs and not ok:
        events.append(f"{what}: coverage_simplify result not valid; exported unsimplified")
    wgs = polygons.to_wgs84(geoms)
    return [{"geometry": g, "properties": props_for(lab)} for (lab, _), g in zip(pairs, wgs)]


def seeded_draw(scored: list[str], n: int) -> list[str]:
    ids = sorted(scored)
    return [str(i) for i in np.random.default_rng(SEED_DEMO).choice(ids, n, replace=False)]


def demo_chip_sets(scored: list[str], n_seeded: int = 40) -> dict:
    draw = seeded_draw(scored, min(n_seeded, len(scored)))
    examples = seeded_draw(scored, min(4, len(scored)))
    return {"draw": draw, "seeded": sorted(draw), "examples": sorted(examples)}


def limited_arms(tuples_by_arm: dict[str, dict]) -> list[str]:
    return sorted(a for a, t in tuples_by_arm.items()
                  if float(np.median(np.asarray(t["n_pred_total"], dtype=np.float64))) > MAX_MEDIAN_SEGMENTS)


def verify_hash_manifest(directory: Path, name: str = "MANIFEST.sha256") -> list[str]:
    mpath = Path(directory) / name
    if not mpath.is_file():
        raise ValueError(f"{mpath} is missing")
    rels = []
    for line in mpath.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, _, rel = line.partition("  ")
        rel = rel.strip().lstrip("*")
        target = Path(directory) / rel
        if not target.is_file():
            raise ValueError(f"{target} listed but missing")
        if sha256_file(target) != digest.strip():
            raise ValueError(f"sha256 mismatch: {target}")
        rels.append(rel)
    return rels


def code_sha256(root: Path) -> str:
    h = hashlib.sha256()
    for sub in ("src/fieldseg", "webapp/fieldexport"):
        for p in sorted((root / sub).glob("*.py")):
            h.update(str(p.relative_to(root)).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def write_manifest(out_dir: Path, *, run_id: str, split: str, banner: str, frozen_sha256: str, code_sha256: str,
                   arms: list[str], chips: list[dict], extra: dict | None = None, created_utc: str | None = None) -> Path:
    doc = {"run_id": run_id, "split": split, "banner": banner, "frozen_sha256": frozen_sha256, "code_sha256": code_sha256,
           "created_utc": created_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "arms": list(arms), "chips": chips}
    doc.update(extra or {})
    path = Path(out_dir) / "demo_manifest.json"
    path.write_text(json.dumps(doc, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    return path


# ----------------------------------------------------------------------------- one chip (copy of build.export_chip)
def export_chip(fid: str, ds, layers: dict[str, np.ndarray], mask: RefRaster | None, scores: dict, tables_given: dict,
                out_dir: Path, display: dict[str, str]) -> dict:
    """Layers keyed by a unique stem (``T_A6``); ``display`` maps it to the arm name shown. ``tables_given`` is
    {stem: (refs, preds)} read from read_<n>/object_tables: there is no fallback that computes them."""
    if mask is not None and not isinstance(mask, RefRaster):
        raise ValueError("the reference comes only from read_<n>/ref_rasters (a RefRaster)")
    out_dir = Path(out_dir)
    chip_dir = out_dir / fid
    chip_dir.mkdir(parents=True, exist_ok=True)
    x, y = np.asarray(ds["x"].values), np.asarray(ds["y"].values)
    stack = np.asarray(ds["ndvi"].values, dtype=np.float64)
    dates = [str(np.datetime_as_string(t, unit="D")) for t in ds["time"].values]
    labelled = mask is not None
    scores = dict(scores or {})
    arms = sorted(layers)
    disp = (lambda a: display.get(a, a))
    events: list[str] = []

    R = None
    tables: dict[str, tuple[list, list]] = {}
    if labelled:
        R = np.where(np.asarray(mask.extent, dtype=bool), np.asarray(mask.field_id).astype(np.int64), 0)
        for arm in arms:
            if arm not in tables_given:
                raise Refusal(f"{fid}: no stored object table for {arm}")
            tables[arm] = (list(tables_given[arm][0]), list(tables_given[arm][1]))

    entry_layers: list[dict] = []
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
            return {"chip_id": fid, "split": SPLIT, "arm": disp(arm), "label": int(lab),
                    "area_px": area, "area_ha": round(area * 0.01, 4),
                    "touches_frame": bool(row["touches_frame"]) if row else lab in frame,
                    "status": row["status"] if row else "none",
                    "matched_ref": _py(row["matched_ref"]) if row else None,
                    "iou": _round(row["iou"], 4) if row else None,
                    "best_for_refs": int(row["best_for_refs"]) if row else None,
                    "under_seg": bool(row["under_seg"]) if row else False,
                    "ndvi_mean": [_round(v, 4) for v in traj_vals[traj_idx[lab]]]}

        feats = _coverage_features(P, x, y, props, events, f"pred_{arm}")
        name = f"pred_{arm}.geojson"
        _write_geojson(polygons.feature_collection(feats), chip_dir / name)
        entry_layers.append(_layer(chip_dir, name, "pred", arm=disp(arm), n_features=len(feats)))

    if labelled and arms:
        traj = xlayer.label_trajectories(stack, R)
        traj_vals, traj_idx = traj.values, {int(v): i for i, v in enumerate(traj["label"].values)}
        static = {r["field_id"]: r for r in tables[arms[0]][0]}
        per_arm = {arm: {r["field_id"]: r for r in tables[arm][0]} for arm in arms}

        def rprops(lab):
            r0 = static[lab]
            area = int(r0["area_px"])
            return {"chip_id": fid, "field_id": int(lab), "area_px": area, "area_ha": round(area * 0.01, 4),
                    "size_bin": r0["size_bin"], "touches_frame": bool(r0["touches_frame"]),
                    "multipart": bool(r0["multipart"]),
                    "ndvi_mean": [_round(v, 4) for v in traj_vals[traj_idx[lab]]],
                    "per_arm": {disp(arm): {"status": per_arm[arm][lab]["status"],
                                            "best_pred": int(per_arm[arm][lab]["best_pred"]),
                                            "iou_best": _round(per_arm[arm][lab]["iou_best"], 4),
                                            "os_r": _round(per_arm[arm][lab]["os_r"], 4),
                                            "us_r": _round(per_arm[arm][lab]["us_r"], 4)} for arm in arms}}

        feats = _coverage_features(R, x, y, rprops, events, "ref")
        _write_geojson(polygons.feature_collection(feats), chip_dir / "ref.geojson")
        entry_layers.append(_layer(chip_dir, "ref.geojson", "ref", n_features=len(feats)))

    for t, d in enumerate(dates):
        name = f"ndvi_{d}.png"
        b = rasters.warp_png(stack[t], x, y, cmap="viridis", vmin=NDVI_RANGE[0], vmax=NDVI_RANGE[1], out=chip_dir / name)
        entry_layers.append(_layer(chip_dir, name, "ndvi", month=d, bounds=b))
    b = rasters.truecolour_png(ds, chip_dir / "truecolour.png")
    entry_layers.append(_layer(chip_dir, "truecolour.png", "truecolour", bounds=b))

    fp, bbox = footprint(x, y)
    return {"file_id": fid, "country": fid[:2], "labelled": labelled, "scored": labelled, "note": "",
            "bbox_wgs84": bbox, "footprint": fp, "layers": entry_layers,
            "scores": {disp(arm): {k: _py(v) for k, v in scores[arm].items()} for arm in scores} if labelled else {},
            "events": events}


def footprint_entry(fid: str, x, y, *, note: str, labelled: bool = False, scores: dict | None = None) -> dict:
    fp, bbox = footprint(x, y)
    return {"file_id": fid, "country": fid[:2], "labelled": labelled, "scored": labelled, "note": note,
            "bbox_wgs84": bbox, "footprint": fp, "layers": [], "scores": scores or {}, "events": []}


# ----------------------------------------------------------------------------- the read-1 artefacts
def stem_display(frozen_t: dict, frozen_l: dict) -> dict[str, dict[str, str]]:
    """{freeze: {file stem: arm name shown}}."""
    d = {"T": {_select.arm_file(a): f"{a}^T" for a in frozen_t.get("arms", {})},
         "L": {_select.arm_file(a): f"{a}^L" for a in frozen_l.get("arms", {})},
         "X": {_select.arm_file(a): n for a, n in X_DISPLAY.items()}}
    return d


def load_tuples(read: Path, freeze: str) -> dict[str, dict]:
    out = {}
    for p in sorted((Path(read) / "tuples" / freeze).glob("*.npz")):
        if p.stem in EXCLUDED_ARMS:
            continue
        with np.load(p, allow_pickle=False) as z:
            out[p.stem] = {k: z[k] for k in z.files}
    return out


def tuple_scores(tuples: dict[str, dict], fid: str) -> dict:
    out = {}
    for stem, t in tuples.items():
        chips = [str(c) for c in t["chips"]]
        if fid in chips:
            i = chips.index(fid)
            out[stem] = chip_numbers({k: v[i] for k, v in t.items() if k != "chips"})
    return out


def object_table_stems(read: Path, freeze: str) -> list[str]:
    d = Path(read) / "object_tables" / freeze
    return sorted(p.name for p in d.iterdir() if p.is_dir()) if d.is_dir() else []


def load_object_table(read: Path, freeze: str, stem: str, fid: str) -> tuple[list, list]:
    with gzip.open(Path(read) / "object_tables" / freeze / stem / f"{fid}.json.gz", "rt", encoding="utf-8") as fh:
        d = json.load(fh)
    return (d["refs"], d["preds"]) if isinstance(d, dict) else (d[0], d[1])


def load_labels(pred_dir: Path, freeze: str, stem: str, fid: str) -> np.ndarray:
    with np.load(Path(pred_dir) / freeze / stem / f"{fid}.npz", allow_pickle=False) as z:
        return z["labels"].astype(np.int32)


def _dir_bytes(p: Path) -> int:
    return sum(f.stat().st_size for f in Path(p).rglob("*") if f.is_file())


# ----------------------------------------------------------------------------- refusals
def completed_read(text: str) -> int:
    """The one Austrian read number whose latest status in test_reads.jsonl is 'completed' (a missing ``read`` is 1,
    as in ``atpk.common.read_state_from_log``). Refuses unless exactly one read is completed."""
    state: dict[int, str] = {}
    for ln in text.splitlines():
        if not ln.strip():
            continue
        try:
            row = json.loads(ln)
            n = int(row.get("read", 1))
        except (ValueError, TypeError, AttributeError):
            continue
        st = row.get("status")
        if st in ("started", "completed"):
            state[n] = st
        elif st == "void":
            state.pop(n, None)
    done = sorted(n for n, st in state.items() if st == "completed")
    if len(done) != 1:
        raise Refusal("exactly one Austrian read must be completed in results/at/test/test_reads.jsonl "
                      f"(not completed or ambiguous: completed reads = {done})")
    return done[0]


def check_preconditions(root: Path, out: Path, read_manifest_sha256: str | None = None) -> dict:
    """Every refusal before anything is written. Returns the facts the export needs."""
    P = C.AtPaths(root)
    try:
        C.require_not_unsealed(root)
        C.require_row(root, C.ROW_DEMO_AT)
    except C.AtRefusal as exc:
        raise Refusal(str(exc)) from None
    text = P.test_reads.read_text() if P.test_reads.exists() else ""
    n = completed_read(text)
    if n >= 2 and not C.worklog_lines(P.worklog, C.GO_READ2_PREFIX):
        raise Refusal(f"read {n} is completed but docs/worklog.md has no '{C.GO_READ2_PREFIX}' line")
    if read_manifest_sha256 is None:
        raise Refusal("the read MANIFEST hash must be pinned (--read-manifest-sha256)")
    read, preds = P.test_dir / f"read_{n}", P.predictions_dir
    try:
        verify_hash_manifest(read)
        verify_hash_manifest(preds)
        if sha256_file(read / "MANIFEST.sha256") != read_manifest_sha256:
            raise Refusal(f"read_{n}/MANIFEST.sha256 differs from the pinned hash given on the command line")
        fj = json.loads((preds / "freezes.json").read_text())
        disk = {"T": sha256_file(P.freeze_t), "L": sha256_file(P.freeze_l),
                "X": sha256_file(P.freeze_x) if P.freeze_x.exists() else None}
    except (ValueError, OSError) as exc:
        raise Refusal(str(exc)) from None
    for k in FREEZES:
        if fj.get(k) != disk[k]:
            raise Refusal(f"predictions/freezes.json {k} differs from the freeze file on disk")
    if Path(out).exists() and any(Path(out).iterdir()):
        raise Refusal(f"{out} exists and is not empty (never overwritten)")
    return {"read": read, "read_n": n, "preds": preds, "freezes": fj}


# ----------------------------------------------------------------------------- main
def build(root: Path, out: Path, *, read_manifest_sha256: str | None = None, run_created_utc: str | None = None) -> Path:
    root, out = Path(root), Path(out)
    P = C.AtPaths(root)
    facts = check_preconditions(root, out, read_manifest_sha256)
    read, preds, fj = facts["read"], facts["preds"], facts["freezes"]
    read_n = facts["read_n"]
    frozen_t, frozen_l = json.loads(P.freeze_t.read_text()), json.loads(P.freeze_l.read_text())
    names = stem_display(frozen_t, frozen_l)
    active = [k for k in FREEZES if fj[k] is not None]
    tuples = {k: load_tuples(read, k) for k in active}
    # one key per (freeze, arm): the layer stem ``T_A6`` and the shown name ``A6^T``
    key = lambda k, stem: f"{k}_{stem}"  # noqa: E731
    display = {key(k, s): names[k].get(s, s) for k in active for s in tuples[k]}
    all_tuples = {key(k, s): t for k in active for s, t in tuples[k].items()}
    scored = sorted({str(c) for t in all_tuples.values() for c in t["chips"]})
    if not scored:
        raise Refusal("the read tuples hold no scored chip")
    summary = json.loads((read / "summary.json").read_text())
    not_shown: dict[str, str] = {}
    ids_pred = sorted(json.loads((preds / "T" / "chips.json").read_text())["predicted"])
    sets = demo_chip_sets(scored)
    detailed = set(sets["seeded"]) | set(sets["examples"])
    layer_stems = {k: [s for s in object_table_stems(read, k) if (preds / k / s).is_dir()] for k in active}
    limited = limited_arms({key(k, s): tuples[k][s] for k in active for s in layer_stems[k] if s in tuples[k]})
    out.mkdir(parents=True, exist_ok=True)
    chips: list[dict] = []
    shown_images = Path(P.data) / "images"

    def image(fid):
        return shown_images / fid[:2] / f"{fid}_S2_10m_256.nc"

    def scores_of(fid):
        return {key(k, s): v for k in active for s, v in tuple_scores(tuples[k], fid).items()}

    for fid in ids_pred:
        try:
            chip = io.load_chip(image(fid))
        except Exception as exc:  # a chip the load guards refuse has no footprint; it is listed, not shown
            not_shown[fid] = f"not shown: image load guard ({type(exc).__name__})"
            continue
        if fid not in scored:
            why = ("no declared reference parcels" if fid in summary.get("empty", [])
                   else "excluded: reference mask failed a guard" if fid in summary.get("guard_failed", {})
                   else "excluded")
            chips.append(footprint_entry(fid, chip.x, chip.y, note=why))
            continue
        if fid not in detailed:
            sc = {display[k_]: v for k_, v in scores_of(fid).items()}
            chips.append(footprint_entry(fid, chip.x, chip.y, note="", labelled=True, scores=sc))
            continue
        ds = xlayer.chip_dataset(chip)
        layer_keys = [key(k, s) for k in active for s in layer_stems[k]
                      if key(k, s) not in limited or fid in sets["examples"]]
        with np.load(read / "ref_rasters" / f"{fid}.npz", allow_pickle=False) as z:
            mask = RefRaster(z["extent"].astype(bool), z["field_id"])
        layers = {key(k, s): load_labels(preds, k, s, fid) for k in active for s in layer_stems[k] if key(k, s) in layer_keys}
        given = {key(k, s): load_object_table(read, k, s, fid) for k in active for s in layer_stems[k] if key(k, s) in layer_keys}
        chips.append(export_chip(fid, ds, layers, mask, scores_of(fid), given, out, display))

    manifest_extra = {
        "layers_limited": {display[a]: "median segment count > 2,000" for a in limited},
        "code_sha256_scope": "the export's own hash: sha256 over src/fieldseg/*.py and webapp/fieldexport/*.py",
        "arm_naming": "^T: parameters frozen on French validation (frozen_v3); ^L: parameters selected on Austrian "
                      "validation; A6-px^L / C6x^L / A6-px^T: the A6-px freeze",
        "frozen_parts": {"T": fj["T"], "L": fj["L"], "X": fj["X"]},
        "frozen_sha256_scope": "sha256 of the lines 'T:<sha>', 'L:<sha>', 'X:<sha>|none' joined by newlines",
        "read": read_n,
        "read_manifest_sha256": sha256_file(read / "MANIFEST.sha256"),
        "predictions_manifest_sha256": sha256_file(preds / "MANIFEST.sha256"),
        "label_touch_row": C.ROW_DEMO_AT,
        "not_shown": not_shown,
    }
    total = _dir_bytes(out)
    if total > SIZE_LIMIT_BYTES:
        keep = set(sets["draw"][:20]) | set(sets["examples"])
        for e in [e for e in chips if e["layers"] and e["file_id"] in set(sets["seeded"]) and e["file_id"] not in keep]:
            for lay in e["layers"]:
                (out / e["file_id"] / lay["name"]).unlink()
            (out / e["file_id"]).rmdir()
            e["layers"] = []
            e["events"].append("layers dropped: total over 300 MB, seeded set cut to the first 20 draws")
        manifest_extra["size_rule_2"] = ("40 seeded chips reduced to the first 20 of the draw order; the 4 example chips "
                                         "keep their layers")
        if _dir_bytes(out) > SIZE_LIMIT_BYTES:
            raise Refusal("export still over 300 MB after the cut to 20 chips; nothing cut silently, escalate")
    joined = "\n".join(f"{k}:{fj[k] or 'none'}" for k in FREEZES)
    frozen_sha = hashlib.sha256(joined.encode()).hexdigest()
    run_id = f"at-test-{fj['T'][:12]}-{fj['L'][:12]}"
    return write_manifest(out, run_id=run_id, split=SPLIT, banner=BANNERS[SPLIT], frozen_sha256=frozen_sha,
                          code_sha256=code_sha256(root), arms=sorted(set(display[k] for k in all_tuples)),
                          chips=chips, extra=manifest_extra, created_utc=run_created_utc)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--out", default=None)
    ap.add_argument("--read-manifest-sha256", required=True, help="sha256 of results/at/test/read_<n>/MANIFEST.sha256")
    a = ap.parse_args(argv)
    root = Path(a.root)
    out = Path(a.out) if a.out else C.AtPaths(root).demo_at_test
    try:
        import threadpoolctl

        threadpoolctl.threadpool_limits(1)
        p = build(root, out, read_manifest_sha256=a.read_manifest_sha256)
    except Refusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
