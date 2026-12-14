"""Select the label-free rows A6-LF, C6-LF-Esp, KM-LF, GMM-LF (build-spec-full.md Sections 6.10, 10.2).
Opens no label file of any kind, and no label-derived file.

Inputs: <out>/sweep/LF/<arm>/<id>.npz (criteria written from imagery alone, key-checked), the LF ids of
chipsets.json, grids-full.json, cost.json, and, only when an Espindola optimum sits on the first or last tau (A6-LF)
or k (C6-LF-Esp), the chip images (for the VI-stability fallback). Two guards are installed at the start: an audit
hook on open and a wrapper around h5py.File (protocol.install_label_free_guards). The imports are restricted on
purpose: a test (tests/test_imports.py, D17, and tests/test_select.py) checks that this file imports no scoring
module and no label loader.
Writes <out>/lf_selection.json (never overwritten).
Run: python -I -B scripts/select_lf.py --grids-sha256 HEX [--cfg-root D --out-root D --worklog F]
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from fieldseg import cews, features as F, io, protocol, select as S, track_a  # noqa: E402

_G: dict = {}


def _init(cfg):
    global _G
    _G = cfg
    _G["_tp"] = threadpool_limits(1)
    os.sched_setaffinity(0, range(os.cpu_count()))


def _stack(fid):
    return F.ndvi_stack(io.load_chip(_G["img"](fid)))


def vi_row_a6(fid):
    g = _G
    f6 = F.feature(_stack(fid), range(6))
    Sp = track_a.superpixels(f6, g["N"], g["m0"])
    return S.vi_stability_row(track_a.replay(track_a.merge_log(f6, Sp), g["tau"]))


def vi_row_c6(fid):
    g = _G
    stack = _stack(fid)
    Gs = cews.c6_surface(stack, g["sigma_c"], g["q_hi"], g["sigma_g"])
    return S.vi_stability_row([cews.c6_from_surface(Gs, k, shape=stack.shape[1:]) for k in g["k"]])


def load_lf(out: Path, arm_file: str, ids, key):
    rows = []
    for fid in ids:
        p = out / "sweep" / "LF" / arm_file / f"{fid}.npz"
        with np.load(p) as z:
            if str(z["key"]) != key(fid):
                raise SystemExit(f"REFUSED: {p} was not produced by the final code (key differs)")
            rows.append({k: z[k] for k in z.files if k not in ("key", "grids_sha256", "timing_json")})
    return rows


def _vi_pool(fn, cfg, ids, workers):
    with mp.get_context("fork").Pool(max(1, min(workers, 6)), initializer=_init, initargs=(cfg,)) as pool:
        return np.stack(pool.map(fn, ids, chunksize=4)).mean(axis=0)


def espindola_row(rows, enum, tie_axes, grid_axes, edge_axis, vi_cfg_fn, vi_fn, ids, workers, img):
    """Mean F over LF chips, ties, edge fallback on ``edge_axis``. Returns (result dict, chosen tuple)."""
    V, I, ns = (np.stack([r[k] for r in rows]) for k in ("V", "I", "nseg"))
    if V.shape[1] != len(enum):
        raise SystemExit(f"REFUSED: {V.shape[1]} criteria per chip, the grid has {len(enum)} configurations")
    Fm = S.espindola_select(V, I, ns)
    med = np.median(ns, axis=0)
    keys = [(-np.array([e[grid_axes.index(a)] for e in enum], float) if d == "desc" else np.array([e[grid_axes.index(a)] for e in enum], float))
            for a, d in tie_axes]
    idx0 = S.argmax_with_ties(Fm, med, keys)
    opt = enum[idx0]
    res = {"mean_F": [float(x) for x in Fm], "median_nseg": [float(x) for x in med], "tie_set_espindola": S.tie_set(Fm),
           "espindola_optimum": {"index": idx0, "config": [float(x) for x in opt], "mean_F": float(Fm[idx0])}}
    return res, idx0, opt, Fm


def main() -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--grids-sha256", required=True)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    P = protocol.paths_from(args)
    protocol.install_label_free_guards(P.out, P.root)
    gpath = P.cfg / "grids-full.json"
    gsha = S.sha256_file(gpath)
    if gsha != args.grids_sha256:
        print("REFUSED: grids-full.json sha256 mismatch", file=sys.stderr)
        return 2
    out_path = P.out / "lf_selection.json"
    if out_path.exists():
        print(f"REFUSED: {out_path} exists (never overwritten)", file=sys.stderr)
        return 2
    grids = json.loads(gpath.read_text())
    cost = json.loads((P.out / "cost.json").read_text())
    cs = S.load_chipsets(P.root, P.cfg / "chipsets.json")
    ids = cs["lf"]["ids"]
    arms_run, cut = set(cost["arms_run"]), bool(cost["n6000_cut"])
    key, _ = S.make_key_fn(P.root, P.cfg, gsha, cost["arms_run"], False)
    res = {"grids_sha256": gsha, "lf_chips_n": len(ids), "lf_chips_sha256": S.ids_sha256(ids), "reads_no_label_file": True,
           "arms": {}}
    cfg0 = {"img": P.img}
    if "A6-LF" in arms_run:
        ax = S.lf_base_axes("A6-LF", grids, cut)
        enum = S.enumerate_grid("A6", {**ax})
        rows = load_lf(P.out, "A6LF", ids, key)
        Fm_res, idx0, opt, Fm = espindola_row(rows, enum, S.ARMS["A6"].tie_keys, S.ARMS["A6"].axes, "tau", None, None, ids,
                                              args.workers, P.img)
        N0, m00, t0 = opt
        taus = ax["tau"]
        ti = taus.index(t0)
        r = {**Fm_res, "axes": list(S.ARMS["A6"].axes)}
        if ti in (0, len(taus) - 1):
            t_start = time.time()
            mean_vi = _vi_pool(vi_row_a6, {**cfg0, "N": N0, "m0": m00, "tau": taus}, ids, args.workers)
            j = S.vi_pick(mean_vi)
            chosen = (N0, m00, taus[j])
            r.update({"edge_fallback_applied": True, "mean_vi_interior": [float(x) for x in mean_vi],
                      "vi_seconds": time.time() - t_start, "mechanism": "vi-stability"})
        else:
            chosen = (N0, m00, t0)
            r.update({"edge_fallback_applied": False, "mechanism": "espindola"})
        r["params"] = {"N": int(chosen[0]), "m0": float(chosen[1]), "tau": float(chosen[2])}
        r["index"] = enum.index(chosen)
        res["arms"]["A6-LF"] = r
    if "C6-LF-Esp" in arms_run:
        ax = S.lf_base_axes("C6-LF-Esp", grids, cut)
        enum = S.enumerate_grid("C6", {**ax})
        rows = load_lf(P.out, "C6LFEsp", ids, key)
        Fm_res, idx0, opt, Fm = espindola_row(rows, enum, S.ARMS["C6"].tie_keys, S.ARMS["C6"].axes, "k", None, None, ids,
                                              args.workers, P.img)
        sc, q, sg, k0 = opt
        ks = ax["k"]
        ki = ks.index(k0)
        r = {**Fm_res, "axes": list(S.ARMS["C6"].axes)}
        if ki in (0, len(ks) - 1):
            t_start = time.time()
            mean_vi = _vi_pool(vi_row_c6, {**cfg0, "sigma_c": sc, "q_hi": q, "sigma_g": sg, "k": ks}, ids, args.workers)
            j = S.vi_pick(mean_vi)
            chosen = (sc, q, sg, ks[j])
            r.update({"edge_fallback_applied": True, "mean_vi_interior": [float(x) for x in mean_vi],
                      "vi_seconds": time.time() - t_start, "mechanism": "vi-stability"})
        else:
            chosen = (sc, q, sg, k0)
            r.update({"edge_fallback_applied": False, "mechanism": "espindola"})
        r["params"] = {"sigma_c": float(chosen[0]), "q_hi": float(chosen[1]), "sigma_g": float(chosen[2]), "k": float(chosen[3])}
        r["index"] = enum.index(chosen)
        res["arms"]["C6-LF-Esp"] = r
    if "KM-LF" in arms_run:
        ks = S.lf_base_axes("KM-LF", grids, cut)["k"]
        rows = load_lf(P.out, "KMLF", ids, key)
        sil = np.stack([r["sil"] for r in rows])
        ok = ~np.isnan(sil).any(axis=1)
        mean = sil[ok].mean(axis=0)
        j = int(np.flatnonzero(mean == mean.max())[0])
        res["arms"]["KM-LF"] = {"params": {"k": int(ks[j]), "a": 1}, "mechanism": "silhouette",
                                "mean_silhouette": [float(x) for x in mean], "n_chips_averaged": int(ok.sum()),
                                "n_chips_dropped_nan": int((~ok).sum()), "index": j,
                                "edge": "low" if j == 0 else ("high" if j == len(ks) - 1 else None)}
    if "GMM-LF" in arms_run:
        ks = S.lf_base_axes("GMM-LF", grids, cut)["k"]
        rows = load_lf(P.out, "GMMLF", ids, key)
        bic = np.stack([r["bic"] for r in rows])
        conv = np.stack([r["conv"] for r in rows])
        tot = bic.sum(axis=0)
        j = int(np.flatnonzero(tot == tot.min())[0])
        res["arms"]["GMM-LF"] = {"params": {"k": int(ks[j]), "a": 1}, "mechanism": "bic",
                                 "summed_bic": [float(x) for x in tot], "index": j,
                                 "n_not_converged_per_k": [int((~conv[:, i]).sum()) for i in range(len(ks))],
                                 "edge": "low" if j == 0 else ("high" if j == len(ks) - 1 else None)}
    out_path.write_text(json.dumps(res, indent=1))
    for a, r in res["arms"].items():
        print(a, json.dumps(r["params"]), r["mechanism"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
