"""Validation sweep driver (build-spec-full.md Sections 5, 10.4, 10.5b, 11).

  --probe --grids-sha256 HEX                 cost rule: first 6 LF chips, serial, NO mask opened -> <out>/cost.json
  --grids-sha256 HEX                         the sweep: every LF chip, scored chips get counts, <= 6 forked workers
  --extension --grids-ext-sha256 HEX         the one extension sweep: only the new configurations, scored chips
  --assemble                                 (re)build sweep/<arm>.nc from the per-chip npz files (key checked)

Per chip it writes, atomically:
  sweep/LF/<A6LF|C6LFEsp|KMLF|GMMLF>/<id>.npz  label-free criteria, IMAGE-ONLY, written before any mask is opened;
  sweep/<arm>/<id>.npz                         counts (TP, FP_masked, FP_unmasked, FN, n_pred_total) per base
                                               configuration, scored chips only;
  sweep_ext/<arm>/<id>.npz                     counts of the new configurations of the extension.
Every npz stores key = sha256(grids_sha256 | arms_run | file_id | code_sha256(KEY_FILES)); anything with another
key is refused. Counts do not depend on the number of workers; timings are stored apart from counts and key.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import hashlib
import json
import multiprocessing as mp
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from fieldseg import features as F, io, metrics, protocol, select as S, xlayer  # noqa: E402

MAX_WORKERS = 6
_G: dict = {}


def mem_available_gb() -> float:
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) / 1048576.0
    return 0.0


def save_npz(path: Path, **arrs):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as fh:
        np.savez_compressed(fh, **arrs)
    os.replace(tmp, path)


def npz_ok(path: Path, key: str) -> bool:
    if not path.exists():
        return False
    try:
        with np.load(path) as z:
            return str(z["key"]) == key
    except Exception:
        return False


def make_key_fn(paths, grids_sha, arms_run, ext: bool):
    return S.make_key_fn(paths.root, paths.cfg, grids_sha, arms_run, ext)


# ----------------------------------------------------------------------------- one chip
class Scorer:
    """Counts-only scoring against the open mask, or (probe) a labelling counter that opens nothing."""

    def __init__(self, mask, tm):
        self.mask, self.tm = mask, tm

    def row(self, r, arm):
        t0 = time.perf_counter()
        if self.mask is None:
            self.tm[f"nlab:{arm}"] = self.tm.get(f"nlab:{arm}", 0) + 1
            return [0, 0, 0, 0, 0]
        d = metrics.score_chip(np.asarray(r, dtype=np.int32), self.mask.extent, self.mask.field_id, counts_only=True)
        self.tm[f"score:{arm}"] = self.tm.get(f"score:{arm}", 0.0) + time.perf_counter() - t0
        self.tm[f"nlab:{arm}"] = self.tm.get(f"nlab:{arm}", 0) + 1
        return [d[k] for k in metrics.COUNT_KEYS]


def _esp(f, r, tm, arm):
    t0 = time.perf_counter()
    v = S.espindola_terms(f, r)
    tm[f"lf:{arm}"] = tm.get(f"lf:{arm}", 0.0) + time.perf_counter() - t0
    return v


def process_chip(fid: str, cfg: dict, probe: bool = False) -> dict:
    """Phase 1 (image only): label-free criteria and cached labellings. Phase 2 (scored chips, mask open): counts."""
    P, grids, arms_run = cfg["paths"], cfg["grids"], set(cfg["arms_run"])
    cut = cfg["n6000_cut"]
    key = cfg["key"](fid)
    scored = fid in cfg["scored"]
    out = P.out
    ax = {a: S.base_axes(a, grids, cut) for a in S.TUNED if a in arms_run}
    lf_arms = [lf for x, lf in S.LF_OF.items() if x in arms_run and lf in arms_run]
    tuned_files = [out / "sweep" / S.SWEEP_ARM_FILE[a] / f"{fid}.npz" for a in ax] if scored and not probe else []
    lf_files = [out / "sweep" / "LF" / S.LF_FILE[lf] / f"{fid}.npz" for lf in lf_arms]
    if not probe and all(npz_ok(p, key) for p in lf_files + tuned_files):
        return {"file_id": fid, "skipped": True}
    tm: dict = {}
    t_all = time.perf_counter()
    chip = io.load_chip(P.img(fid))
    stack = F.ndvi_stack(chip)
    data = S.ChipData(stack)
    f6 = data.f("six")
    cache: dict[str, list] = {}

    def lf_write(lf, **arrs):
        if probe:
            return
        save_npz(out / "sweep" / "LF" / S.LF_FILE[lf] / f"{fid}.npz", key=np.array(key),
                 grids_sha256=np.array(cfg["grids_sha"]), timing_json=np.array(json.dumps(tm, sort_keys=True)), **arrs)

    # ---- phase 1: image only. No mask is open.
    if "A6" in arms_run:
        keep = scored or probe
        Vs, Is, ns, rs = [], [], [], []
        for idx, r in S.labelings("A6", ax["A6"], data, None, tm):
            if "A6-LF" in lf_arms:
                v, i, n = _esp(f6, r, tm, "A6-LF")
                Vs.append(v), Is.append(i), ns.append(n)
            if keep:
                assert r.max() <= 65535
                rs.append(r.astype(np.uint16))
        cache["A6"] = rs
        if "A6-LF" in lf_arms:
            lf_write("A6-LF", V=np.array(Vs), I=np.array(Is), nseg=np.array(ns, dtype=np.int32))
    if "C6" in arms_run:
        Vs, Is, ns, rs = [], [], [], []
        for idx, r in S.labelings("C6", ax["C6"], data, None, tm):
            if "C6-LF-Esp" in lf_arms:
                v, i, n = _esp(f6, r, tm, "C6-LF-Esp")
                Vs.append(v), Is.append(i), ns.append(n)
            if scored or probe:
                assert r.max() <= 65535
                rs.append(r.astype(np.uint16))
        cache["C6"] = rs
        if "C6-LF-Esp" in lf_arms:
            lf_write("C6-LF-Esp", V=np.array(Vs), I=np.array(Is), nseg=np.array(ns, dtype=np.int32))
    for arm in ("KM", "GMM"):
        if arm not in arms_run:
            continue
        side: dict = {}
        a_len = len(ax[arm]["a"])
        want = None if (scored or probe) else (lambda idx: idx[1] == 0)
        rs = []
        for idx, r in S.cluster_labelings(arm, ax[arm], data, want, tm, side):
            if scored or probe:
                rs.append(r)
        cache[arm] = rs
        lf = S.LF_OF[arm]
        if lf in lf_arms:
            ks = [int(k) for k in ax[arm]["k"]]
            if arm == "KM":
                lf_write(lf, ks=np.array(ks), sil=np.array([side["sil"][k] for k in ks]))
            else:
                lf_write(lf, ks=np.array(ks), bic=np.array([side["bic"][k] for k in ks]),
                         conv=np.array([side["conv"][k] for k in ks], dtype=bool))
    tm["phase1_s"] = time.perf_counter() - t_all
    if not scored and not probe:
        tm["total_s"] = time.perf_counter() - t_all
        return {"file_id": fid, "scored": False, "timing": tm}

    # ---- phase 2: scored chips (probe: counted only). Guards first, then every arm.
    mask = None
    if not probe:
        mask = io.load_mask(P.msk(fid))
        io.check_alignment(chip, mask)
        assert not io.is_empty(mask), fid
    sc = Scorer(mask, tm)

    def put(arm, rows, extra=None):
        if probe:
            return
        a = {"counts": np.array(rows, dtype=np.int64), "key": np.array(key), "grids_sha256": np.array(cfg["grids_sha"]),
             "timing_json": np.array(json.dumps(tm, sort_keys=True))}
        a.update(extra or {})
        save_npz(out / "sweep" / S.SWEEP_ARM_FILE[arm] / f"{fid}.npz", **a)

    for arm in ("A6", "C6", "KM", "GMM"):
        if arm in arms_run:
            put(arm, [sc.row(r.astype(np.int32), arm) for r in cache.pop(arm)])
    for arm in ("A1", "Amean", "E1", "B"):
        if arm in arms_run:
            put(arm, [sc.row(r, arm) for _, r in S.labelings(arm, ax[arm], data, None, tm)])
    tm["total_s"] = time.perf_counter() - t_all
    return {"file_id": fid, "scored": True, "timing": tm}


def process_chip_ext(fid: str, cfg: dict) -> dict:
    """Extension sweep for one scored chip: only configurations not in the base grid, effective-grid indices."""
    P, plans, arms_run = cfg["paths"], cfg["plans"], cfg["arms_run"]
    key = cfg["key"](fid)
    arms = [a for a, p in plans.items() if p["n_new"] > 0 and a in arms_run]
    if all(npz_ok(P.out / "sweep_ext" / S.SWEEP_ARM_FILE[a] / f"{fid}.npz", key) for a in arms):
        return {"file_id": fid, "skipped": True}
    tm: dict = {}
    t_all = time.perf_counter()
    chip = io.load_chip(P.img(fid))
    data = S.ChipData(F.ndvi_stack(chip))
    mask = io.load_mask(P.msk(fid))
    io.check_alignment(chip, mask)
    assert not io.is_empty(mask), fid
    sc = Scorer(mask, tm)
    for arm in sorted(arms):
        pl = plans[arm]
        axes = {a: pl["axes_eff"][a] for a in S.ARMS[arm].axes}
        newset = {a: set(pl["new_pos"][a]) for a in axes}
        names = list(axes)
        want = lambda idx: any(i in newset[a] for a, i in zip(names, idx))  # noqa: E731
        gen = (S.cluster_labelings(arm, axes, data, want, tm) if S.FAMILY[arm] == "cluster"
               else S.labelings(arm, axes, data, want, tm))
        idxs, rows = [], []
        for idx, r in gen:
            idxs.append(idx), rows.append(sc.row(r, arm))
        assert len(rows) == pl["n_new"], (arm, len(rows), pl["n_new"])
        save_npz(P.out / "sweep_ext" / S.SWEEP_ARM_FILE[arm] / f"{fid}.npz", counts=np.array(rows, dtype=np.int64),
                 index=np.array(idxs, dtype=np.int64), key=np.array(key), grids_sha256=np.array(cfg["grids_sha"]),
                 timing_json=np.array(json.dumps(tm, sort_keys=True)))
    tm["total_s"] = time.perf_counter() - t_all
    return {"file_id": fid, "scored": True, "timing": tm}


def _init_worker(cfg):
    global _G
    _G = cfg
    _G["_tp"] = threadpool_limits(1)
    os.sched_setaffinity(0, range(os.cpu_count()))  # forked workers inherit a 2-CPU pin from the BLAS runtime


def _work(fid):
    return process_chip_ext(fid, _G) if _G.get("ext") else process_chip(fid, _G)


# ----------------------------------------------------------------------------- assembly
def assemble_base(P, grids, arms_run, scored, key, n6000_cut) -> dict:
    """sweep/<arm>.nc from the per-chip npz files; refuses any npz whose key differs."""
    done = {}
    for arm in S.TUNED:
        if arm not in arms_run:
            continue
        axes = S.base_axes(arm, grids, n6000_cut)
        rows = []
        for fid in scored:
            p = P.out / "sweep" / S.SWEEP_ARM_FILE[arm] / f"{fid}.npz"
            if not npz_ok(p, key(fid)):
                raise SystemExit(f"REFUSED: {p} is missing or was not produced by the final code (key differs)")
            with np.load(p) as z:
                rows.append(z["counts"])
        counts = np.stack(rows).reshape(len(scored), *[len(v) for v in axes.values()], 5)
        da = xlayer.counts_dataset(counts, scored, axes)
        path = P.out / "sweep" / f"{arm}.nc"
        if path.exists():
            path.unlink()
        da.to_dataset(name="counts").to_netcdf(path, engine="h5netcdf")
        done[arm] = path.name
    return done


# ----------------------------------------------------------------------------- probe
def probe(P, grids, grids_sha, chips, cfg0) -> int:
    cost_path = P.out / "cost.json"
    if cost_path.exists():
        print(f"REFUSED: {cost_path} exists (never overwritten)", file=sys.stderr)
        return 2
    cc = grids["cost"]
    arms_all = [a for a in S.TUNED if a in grids["arms"]]
    cfg = dict(cfg0, arms_run=sorted(arms_all + [lf for x, lf in S.LF_OF.items() if x in arms_all and lf in grids["arms"]]),
               n6000_cut=False, scored=set(chips))
    per_chip = {}
    for fid in chips:
        r = process_chip(fid, cfg, probe=True)
        per_chip[fid] = r["timing"]
        print(f"probe {fid}: {r['timing']['total_s']:.1f} s", flush=True)
    keys = sorted({k for t in per_chip.values() for k in t})
    mean = {k: float(np.mean([t.get(k, 0.0) for t in per_chip.values()])) for k in keys}

    def pre(prefix):
        return sum(v for k, v in mean.items() if k.startswith(prefix))

    def arm_row(arm, n6000=True):
        """(scored-chip s, LF-only-chip s, n labellings) of one arm; n6000=False drops N = 6000 (Track A)."""
        share = 1.0
        if not n6000 and S.FAMILY.get(arm) == "trackA":
            Ns = grids["grid"]["trackA"]["N"]
            share = (len(Ns) - 1) / len(Ns)
        nlab = mean.get(f"nlab:{arm}", 0.0) * share
        if S.FAMILY[arm] == "trackA":
            keys_ = [k for k in mean if k.startswith(f"log:{arm}:") and (n6000 or not k.split(":")[2].startswith("6000|"))]
            gen = sum(mean[k] for k in keys_)
        elif S.FAMILY[arm] in ("c6", "b"):
            gen = mean.get(f"seg:{arm}", 0.0)
        else:
            gen = pre(f"fit:{arm}:") + pre(f"mmu:{arm}:") + (pre("sil:KM:") if arm == "KM" else 0.0)
        lf = mean.get(f"lf:{S.LF_OF[arm]}", 0.0) * share if arm in S.LF_OF and arm in ("A6", "C6") else 0.0
        scored_s = gen + lf + nlab * cc["metric_seconds_per_labelling"]
        if arm in S.LF_ONLY_RUN:
            if arm in ("KM", "GMM"):
                lfonly = pre(f"fit:{arm}:") + (pre("sil:KM:") if arm == "KM" else 0.0)
            else:
                lfonly = gen + lf
        else:
            lfonly = 0.0
        return scored_s, lfonly, nlab

    groups = {"core": ["A6", "A1", "Amean", "C6"], "E1": ["E1"], "B": ["B"], "KM": ["KM"], "GMM": ["GMM"]}
    proj, secs = {}, {}
    for g, arms in groups.items():
        arms = [a for a in arms if a in arms_all]
        if not arms:
            continue
        sc_s = sum(arm_row(a)[0] for a in arms)
        lf_s = sum(arm_row(a)[1] for a in arms)
        secs[g] = {"scored_chip_s": sc_s, "lf_only_chip_s": lf_s}
        proj[g] = (cc["n_scored"] * sc_s + cc["n_lf_only"] * lf_s) / cc["pool_speedup"] / 60.0
    core_wo = None
    if "core" in groups:
        a_s = sum(arm_row(a, n6000=False)[0] for a in groups["core"] if a in arms_all)
        a_l = sum(arm_row(a, n6000=False)[1] for a in groups["core"] if a in arms_all)
        core_wo = (cc["n_scored"] * a_s + cc["n_lf_only"] * a_l) / cc["pool_speedup"] / 60.0
    plan = S.cost_plan(proj, core_wo if core_wo is not None else 0.0, cc["cap_minutes"])
    # ---- extension timings (image-only, same chips)
    from fieldseg import skarms, track_a  # noqa: E402
    ext_t = {"t_log": {}, "t_fit": {"KM": {}, "GMM": {}}, "t_mmu": 0.0}
    ex = grids["extension"]
    tA = grids["grid"]["trackA"]
    Ns = sorted(set(tA["N"]) | set(ex["trackA"]["N"]["low"]) | set(ex["trackA"]["N"]["high"]))
    Ms = sorted(set(tA["m0"]) | set(ex["trackA"]["m0"]["low"]) | set(ex["trackA"]["m0"]["high"]))
    tau_all = sorted(set(tA["tau"]) | set(ex["trackA"]["tau"]["low"]) | set(ex["trackA"]["tau"]["high"]))
    log_t, fit_t, mmu_t = {}, {"KM": {}, "GMM": {}}, []
    for fid in chips:
        chip = io.load_chip(P.img(fid))
        data = S.ChipData(F.ndvi_stack(chip))
        f6 = data.f("six")
        if "A6" in arms_all:
            for n in Ns:
                for m in Ms:
                    if n in tA["N"] and m in tA["m0"]:
                        continue
                    t0 = time.perf_counter()
                    from fieldseg import track_a as TA
                    TA.replay(TA.merge_log(f6, TA.superpixels(f6, n, m)), tau_all)
                    log_t.setdefault(S.log_key(n, m), []).append(time.perf_counter() - t0)
        if "KM" in arms_all or "GMM" in arms_all:
            for k in ex["cluster"]["k"]["high"]:
                t0 = time.perf_counter()
                C = skarms.kmeans_clusters(f6, k)
                fit_t["KM"].setdefault(k, []).append(time.perf_counter() - t0)
                t0 = time.perf_counter()
                C2, _, _ = skarms.gmm_clusters(f6, k, C)
                fit_t["GMM"].setdefault(k, []).append(time.perf_counter() - t0)
                L0 = skarms.cluster_components(C)
                t0 = time.perf_counter()
                skarms.mmu_series(L0, list(grids["grid"]["cluster"]["a"]) + list(ex["cluster"]["a"]["high"]))
                mmu_t.append(time.perf_counter() - t0)
        print(f"probe extension timings {fid} done", flush=True)
    ext_t["t_log"] = {k: float(np.mean(v)) for k, v in log_t.items()}
    ext_t["t_fit"] = {a: {str(k): float(np.mean(v)) for k, v in d.items()} for a, d in fit_t.items()}
    ext_t["t_mmu"] = float(np.mean(mmu_t)) if mmu_t else 0.0
    # base t_cfg per arm: mean per-configuration segmentation seconds
    t_cfg = {a: mean[f"seg:{a}"] / mean[f"seg_n:{a}"] for a in ("C6", "E1", "B") if mean.get(f"seg_n:{a}")}
    base_log = {}
    for k, v in mean.items():
        if k.startswith("log:A6:"):
            base_log[k.split(":", 2)[2]] = v
    cost = {"grids_sha256": grids_sha, "probe_chips": chips, "memory_available_gb": mem_available_gb(),
            "mean_seconds_per_chip": mean, "per_chip_seconds": per_chip, "group_seconds": secs,
            "projection_min": proj, "projection_total_min": float(sum(proj.values())),
            "core_without_n6000_min": core_wo, "cost_plan": plan, "cap_minutes": cc["cap_minutes"],
            "projection_note": f"({cc['n_scored']} x scored-chip s + {cc['n_lf_only']} x LF-only-chip s) / {cc['pool_speedup']} / 60",
            "arms_run": sorted(_expand(plan["arms_run"], grids)), "removals": plan["removals"],
            "n6000_cut": plan["core_cut"] is not None, "core_cut": plan["core_cut"], "halt": plan["halt"],
            "t_cfg": t_cfg, "extension_timings": ext_t, "base_t_log_A6": base_log,
            "decided_from": "timings only; no mask opened, no score computed"}
    P.out.mkdir(parents=True, exist_ok=True)
    cost_path.write_text(json.dumps(cost, indent=1, sort_keys=True))
    print("projection (min):", {k: round(v, 1) for k, v in proj.items()}, "total", round(sum(proj.values()), 1),
          "cap", cc["cap_minutes"], "| cost rule fired:", bool(plan["removals"]), plan["removals"], "| halt:", plan["halt"])
    return 2 if plan["halt"] else 0


def _expand(groups, grids):
    arms = []
    for g in groups:
        arms += list(S.GROUP_ARMS[g])
    if any(g in groups for g in ("KM", "GMM")) or "SKW" in grids["arms"]:
        arms += ["SKW"] if "SKW" in grids["arms"] else []
    return [a for a in arms if a in grids["arms"]]


# ----------------------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--grids-sha256", default=None)
    ap.add_argument("--grids-ext-sha256", default=None)
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--extension", action="store_true")
    ap.add_argument("--assemble", action="store_true")
    ap.add_argument("--workers", type=int, default=MAX_WORKERS)
    args = ap.parse_args()
    P = protocol.paths_from(args)
    grids_path = P.cfg / "grids-full.json"
    grids_sha = S.sha256_file(grids_path)
    if args.grids_sha256 and grids_sha != args.grids_sha256:
        print(f"REFUSED: grids-full.json sha256 {grids_sha} != --grids-sha256 {args.grids_sha256}", file=sys.stderr)
        return 2
    if not args.grids_sha256:
        print("REFUSED: --grids-sha256 is required", file=sys.stderr)
        return 2
    grids = json.loads(grids_path.read_text())
    cs = S.load_chipsets(P.root, P.cfg / "chipsets.json")
    lf, scored = cs["lf"]["ids"], cs["scored"]["ids"]
    if not args.assemble and mem_available_gb() < 4.0:
        print(f"REFUSED: MemAvailable {mem_available_gb():.1f} GB < 4 GB", file=sys.stderr)
        return 2
    if args.probe:
        cfg0 = {"paths": P, "grids": grids, "grids_sha": grids_sha, "key": lambda f: "probe"}
        return probe(P, grids, grids_sha, lf[: grids["cost"]["probe_chips"]], cfg0)

    cost_path = P.out / "cost.json"
    if not cost_path.exists():
        print(f"REFUSED: {cost_path} missing; run --probe first", file=sys.stderr)
        return 2
    cost = json.loads(cost_path.read_text())
    if cost["grids_sha256"] != grids_sha:
        print("REFUSED: cost.json was made against a different grids-full.json", file=sys.stderr)
        return 2
    if cost.get("halt"):
        print("REFUSED: cost.json says halt (escalate)", file=sys.stderr)
        return 2
    arms_run = cost["arms_run"]
    cut = bool(cost["n6000_cut"])
    ext = bool(args.extension)
    plans = None
    if ext:
        protocol.require_touch(P.root, "R23")
        try:
            protocol.check_single_extension(P.root, None, cfg=P.cfg, out=P.out, worklog=P.worklog)
        except protocol.ProtocolError as exc:
            print(f"REFUSED: {exc}", file=sys.stderr)
            return 2
        ext_path = P.cfg / "grids-full-ext.json"
        if args.grids_ext_sha256 != S.sha256_file(ext_path):
            print("REFUSED: --grids-ext-sha256 does not match grids-full-ext.json on disk", file=sys.stderr)
            return 2
        plans = json.loads(ext_path.read_text())["arms"]
    elif not args.assemble:
        protocol.require_touch(P.root, "R21")
    key, code_sha = make_key_fn(P, grids_sha, arms_run, ext)
    base_key, _ = make_key_fn(P, grids_sha, arms_run, False)
    if args.assemble:
        done = assemble_base(P, grids, arms_run, scored, base_key, cut)
        print("assembled", done)
        return 0
    cfg = {"paths": P, "grids": grids, "grids_sha": grids_sha, "arms_run": arms_run, "n6000_cut": cut,
           "scored": set(scored), "key": key, "ext": ext, "plans": plans}
    workers = max(1, min(args.workers, MAX_WORKERS))
    todo = scored if ext else lf
    print(f"{'extension ' if ext else ''}sweep: {len(lf)} LF chips, {len(scored)} scored, arms {arms_run}, "
          f"workers {workers}, MemAvailable {mem_available_gb():.1f} GB", flush=True)
    t0 = time.time()
    done = {}
    if workers == 1:
        _init_worker(cfg)
        it = (_work(f) for f in todo)
        for i, res in enumerate(it, 1):
            done[res["file_id"]] = res
    else:
        ctx = mp.get_context("fork")
        with ctx.Pool(workers, initializer=_init_worker, initargs=(cfg,)) as pool:
            try:
                for i, res in enumerate(pool.imap_unordered(_work, todo, chunksize=1), 1):
                    done[res["file_id"]] = res
                    tot = res.get("timing", {}).get("total_s")
                    print(f"[{i}/{len(todo)}] {res['file_id']} " + ("skipped (done)" if res.get("skipped") else f"{tot:.1f}s")
                          + f"  elapsed {time.time() - t0:.0f}s", flush=True)
            except BaseException:
                pool.terminate()
                raise
    wall = time.time() - t0
    if not ext:
        print("assembled", assemble_base(P, grids, arms_run, scored, key, cut))
    tpath = P.out / ("sweep_ext_wall.json" if ext else "sweep_wall.json")
    tpath.write_text(json.dumps({"wall_seconds": wall, "workers": workers, "n_chips": len(todo),
                                 "per_chip": {f: r.get("timing", {}).get("total_s") for f, r in sorted(done.items())}}, indent=1))
    print(f"sweep complete in {wall:.0f} s wall")
    return 0


if __name__ == "__main__":
    sys.exit(main())
