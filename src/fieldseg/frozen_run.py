"""Frozen arms: verification of a freeze, segmentation of one chip by every frozen arm, prediction of a split
(build-spec-full Sections 10.5, 10.5a, 12). No label is read here."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np

from . import features as F, floors, io, protocol, select as S, skarms, track_a, cews, trackb

SEEDS = {"bootstrap": 20261201, "block": 20261202, "silhouette": 20261201, "pca": 20261201, "examples": 20261201,
         "B": 10000}


# ----------------------------------------------------------------------------- pins
def code_overrides(root: Path, cfg: Path) -> dict[str, Path]:
    return {f"configs/{n}": Path(cfg) / n for n in S.CFG_FILES}


def canonical_rows_sha(rows: list) -> str:
    return hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def sweep_lf_sha(out: Path) -> str:
    lines = []
    base = Path(out) / "sweep" / "LF"
    if base.exists():
        for p in sorted(base.glob("*/*.npz")):
            lines.append(f"{S.sha256_file(p)}  {p.relative_to(out).as_posix()}")
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def derived_files(out: Path) -> dict[str, str]:
    out = Path(out)
    d = {n: S.sha256_file(out / n) for n in S.DERIVED_NAMES}
    for p in sorted((out / "sweep").glob("*.nc")):
        d[f"sweep/{p.name}"] = S.sha256_file(p)
    d["sweep/LF"] = sweep_lf_sha(out)
    return d


def build_pins(root: Path, cfg: Path, out: Path, worklog: Path) -> dict:
    """The hash blocks of a freeze (Section 10.5), everything except the per-arm content."""
    root, cfg, out = Path(root), Path(cfg), Path(out)
    ov = code_overrides(root, cfg)
    code_sha, files = S.code_hash(root, S.code_relpaths(root), ov)
    rows = protocol.touch_rows(root)
    ext_line = [ln for ln in (out / "extension_runs.jsonl").read_text().splitlines() if ln.strip()]
    return {
        "spec_sha256": S.sha256_file(root / S.SPEC_RELPATH),
        "grids_sha256": S.sha256_file(cfg / "grids-full.json"),
        "grids_ext_sha256": S.sha256_file(cfg / "grids-full-ext.json"),
        "chipsets_sha256": S.sha256_file(cfg / "chipsets.json"),
        "cost_sha256": S.sha256_file(out / "cost.json"),
        "extension_sha256": S.sha256_file(out / "extension.json"),
        "requirements_lock_sha256": S.sha256_file(root / "requirements.lock"),
        "manifest_sha256": S.sha256_file(root / S.MANIFEST_RELPATH),
        "extension_runs": [json.loads(ln) for ln in ext_line],
        "seeds": dict(SEEDS),
        "code_files": files, "code_sha256": code_sha,
        "runtime": S.runtime_versions(),
        "derived_files": derived_files(out),
        "label_touch": {"n_rows": len(rows), "sha256": canonical_rows_sha(rows)},
    }


def verify_frozen(root: Path, frozen_path: Path, out_root: Path | None = None, *, cfg: Path | None = None,
                  worklog: Path | None = None, check_extension: bool = True) -> dict:
    """Refuse (ProtocolError) on any change since the freeze: every code file and config, the spec, the grids, the
    chip sets, cost.json and extension.json, requirements.lock (bytes and every ``name==version`` line against the
    running interpreter), the runtime versions, the manifest CSV, the single extension, the label-touch prefix
    and (when ``out_root`` is given) the derived files."""
    root = Path(root)
    p = protocol.Paths.make(root, cfg, out_root, worklog)
    fz = json.loads(Path(frozen_path).read_text())
    bad: list[str] = []
    cf = fz.get("code_files")
    if not cf:
        raise protocol.ProtocolError("frozen.json has no code_files block")
    code, files = S.code_hash(root, list(cf), code_overrides(root, p.cfg))
    bad += [f"code changed since the freeze: {k}" for k, v in files.items() if v != cf[k]]
    if code != fz.get("code_sha256"):
        bad.append("code_sha256 differs")
    now_rel = set(S.code_relpaths(root))
    bad += [f"code file not in the freeze: {r}" for r in sorted(now_rel - set(cf))]
    pairs = [("spec_sha256", root / S.SPEC_RELPATH), ("grids_sha256", p.cfg / "grids-full.json"),
             ("grids_ext_sha256", p.cfg / "grids-full-ext.json"), ("chipsets_sha256", p.cfg / "chipsets.json"),
             ("requirements_lock_sha256", root / "requirements.lock"), ("manifest_sha256", root / S.MANIFEST_RELPATH)]
    if out_root is not None:
        pairs += [("cost_sha256", p.out / "cost.json"), ("extension_sha256", p.out / "extension.json")]
    for key, path in pairs:
        if not path.exists():
            bad.append(f"{key}: {path.name} is missing")
        elif S.sha256_file(path) != fz.get(key):
            bad.append(f"{key}: {path.name} differs from the freeze")
    bad += S.runtime_mismatches(fz.get("runtime"))
    if (root / "requirements.lock").exists():
        bad += [f"requirements.lock: {m}" for m in S.lock_mismatches(root / "requirements.lock")]
    lt = fz.get("label_touch")
    rows = protocol.touch_rows(root)
    if not lt or len(rows) < lt["n_rows"] or canonical_rows_sha(rows[: lt["n_rows"]]) != lt["sha256"]:
        bad.append("label_touch: the rows present at the freeze changed")
    if out_root is not None:
        pinned = fz.get("derived_files")
        if not pinned:
            bad.append("frozen.json has no derived_files block")
        else:
            now = derived_files(p.out)
            for k, v in sorted(pinned.items()):
                if now.get(k) != v:
                    bad.append(f"derived file {k}: changed or missing since the freeze")
            bad += [f"derived file {k}: not pinned" for k in sorted(set(S.DERIVED_NAMES) - set(pinned))]
    if check_extension:
        try:
            protocol.check_single_extension(root, fz, cfg=p.cfg, out=p.out, worklog=p.worklog)
        except (protocol.ProtocolError, OSError, ValueError, KeyError) as exc:
            bad.append(f"extension: {exc}")
    if bad:
        raise protocol.ProtocolError("; ".join(bad))
    return fz


# ----------------------------------------------------------------------------- segmentation
def _comp_mmu(C: np.ndarray, a: int) -> np.ndarray:
    L0 = skarms.cluster_components(C)
    return skarms.mmu_merge(L0, int(a))


def segment_frozen(chip: io.Chip, stack: np.ndarray, frozen: dict) -> dict[str, np.ndarray]:
    """int32 label raster of every frozen arm on one chip (labels 1..n, sequential). Derived arms follow frozen A6."""
    arms = frozen["arms"]
    data = S.ChipData(stack)
    f6 = data.f("six")
    memo: dict = {}

    def track(kind, params):
        key = ("A", kind, params.get("month"), params["N"], params["m0"], params["tau"])
        if key not in memo:
            f = f6 if kind == "six" else (data.f("mean") if kind == "mean" else data.f("month", params["month"]))
            memo[key] = track_a.segment_track_a(f, params["N"], params["m0"], params["tau"])
        return memo[key]

    def c6(params, month=None):
        stk = data.stack if month is None else data.stack[[int(month)]]
        return cews.segment_c6(stk, params["sigma_c"], params["q_hi"], params["sigma_g"], params["k"])

    def km(params):
        return _comp_mmu(S.km_map(data, params["k"]), params.get("a", 1))

    def gmm(params):
        C, _, _ = skarms.gmm_clusters(f6, params["k"], S.km_map(data, params["k"]))
        return _comp_mmu(C, params.get("a", 1))

    out: dict[str, np.ndarray] = {}
    a6 = arms["A6"]["params"]
    for name, spec in arms.items():
        p = spec["params"]
        if name in ("A6", "A6-LF", "A6@base"):
            out[name] = track("six", p)
        elif name == "Amean":
            out[name] = track("mean", p)
        elif name == "A1":
            out[name] = track("month", p)
        elif name in ("C6", "C6-LF", "C6-LF-Esp", "C6@base"):
            out[name] = c6(p)
        elif name == "E1":
            out[name] = c6(p, p["month"])
        elif name == "B":
            out[name] = trackb.segment_b(f6, p["sigma_g"], p["k"])
        elif name in ("KM", "KM-LF", "KM@base"):
            out[name] = km(p)
        elif name in ("GMM", "GMM-LF", "GMM@base"):
            out[name] = gmm(p)
        elif name in ("FG", "FS", "SKW"):
            continue
        else:
            raise KeyError(f"unknown frozen arm {name!r}")
    if any(n in arms for n in ("FG", "FS", "SKW")):
        L6 = out.get("A6")
        if L6 is None:
            L6 = track("six", a6)
        if "FG" in arms:
            out["FG"] = floors.floor_grid(L6.shape, int(L6.max()))
        if "FS" in arms:
            out["FS"] = floors.floor_slic(f6, a6["N"], a6["m0"])
        if "SKW" in arms:
            Ssp = track_a.superpixels(f6, a6["N"], a6["m0"])
            out["SKW"] = skarms.skw_labels(f6, Ssp, int(L6.max()))
    for n, L in out.items():
        assert L.dtype == np.int32 and L.min() >= 1, (n, L.dtype)
    return out


# ----------------------------------------------------------------------------- prediction
_G: dict = {}


def _init_pred(cfg):
    global _G
    _G = cfg
    from threadpoolctl import threadpool_limits
    _G["_tp"] = threadpool_limits(1)
    os.sched_setaffinity(0, range(os.cpu_count()))


def _save_npz(path: Path, **arrs) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        np.savez_compressed(fh, **arrs)
    os.replace(tmp, path)


def _predict_one(item):
    fid, path = item
    out_dir, frozen = Path(_G["out_dir"]), _G["frozen"]
    try:
        chip = io.load_chip(Path(path))
    except Exception as exc:  # guard failure: excluded and logged
        return {"file_id": fid, "excluded": f"load guard: {type(exc).__name__}: {exc}"}
    n_bad = F.unusable_pixel_count(chip)
    if n_bad > 0:
        return {"file_id": fid, "excluded": f"chip rule: {n_bad} pixel(s) with no valid month"}
    stack = F.ndvi_stack(chip)
    labs = segment_frozen(chip, stack, frozen)
    for arm, L in labs.items():
        _save_npz(out_dir / S.arm_file(arm) / f"{fid}.npz", labels=L)
    return {"file_id": fid, "centre": [float(chip.x.mean()), float(chip.y.mean())]}


def write_manifest(out_dir: Path) -> str:
    out_dir = Path(out_dir)
    lines = []
    for p in sorted(out_dir.rglob("*")):
        if p.is_file() and p.name not in ("MANIFEST.sha256",):
            lines.append(f"{S.sha256_file(p)}  {p.relative_to(out_dir).as_posix()}")
    (out_dir / "MANIFEST.sha256").write_text("\n".join(lines) + "\n")
    return hashlib.sha256((out_dir / "MANIFEST.sha256").read_bytes()).hexdigest()


def predict_split(chips, out_dir: Path, frozen: dict, workers: int = 6) -> str:
    """Segment every chip with every frozen arm. ``chips``: [(file_id, image path), ...]. Writes
    ``<out_dir>/<arm file>/<fid>.npz`` (key ``labels``, int32), ``chips.json`` and ``MANIFEST.sha256``; returns
    h_pred = sha256 of the manifest. The result does not depend on ``workers``."""
    import multiprocessing as mp

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    chips = sorted(((str(f), Path(p)) for f, p in chips), key=lambda t: t[0])
    workers = max(1, min(int(workers), 6))
    if workers == 1:
        _init_pred({"out_dir": str(out_dir), "frozen": frozen})
        res = [_predict_one(c) for c in chips]
    else:
        with mp.get_context("fork").Pool(workers, initializer=_init_pred,
                                         initargs=({"out_dir": str(out_dir), "frozen": frozen},)) as pool:
            res = pool.map(_predict_one, chips, chunksize=1)
    ok = [r for r in res if "excluded" not in r]
    info = {"predicted": [r["file_id"] for r in ok], "centres": {r["file_id"]: r["centre"] for r in ok},
            "exclusions": {r["file_id"]: r["excluded"] for r in res if "excluded" in r},
            "arms": sorted(frozen["arms"])}
    (out_dir / "chips.json").write_text(json.dumps(info, indent=1, sort_keys=True))
    return write_manifest(out_dir)


def check_manifest(out_dir: Path, h_pred: str) -> None:
    """Recompute the manifest hash and every file hash; refuse (ProtocolError) on any difference, missing or extra file."""
    out_dir = Path(out_dir)
    mpath = out_dir / "MANIFEST.sha256"
    if not mpath.exists():
        raise protocol.ProtocolError(f"{mpath} is missing")
    if hashlib.sha256(mpath.read_bytes()).hexdigest() != h_pred:
        raise protocol.ProtocolError("h_pred does not match MANIFEST.sha256")
    listed = {}
    for ln in mpath.read_text().splitlines():
        if ln.strip():
            h, _, rel = ln.partition("  ")
            listed[rel] = h
    present = {p.relative_to(out_dir).as_posix() for p in out_dir.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256"}
    if present != set(listed):
        raise protocol.ProtocolError(f"file set differs from the manifest: {sorted(present ^ set(listed))[:5]}")
    bad = [r for r, h in listed.items() if S.sha256_file(out_dir / r) != h]
    if bad:
        raise protocol.ProtocolError(f"file hash differs from the manifest: {bad[:5]}")
