"""A6-px and C6x (design extension-AT-PK-design.md, Section 7).

A6-px is pixel-level Ward with no SLIC: the endpoint of A6's own edge-limited N axis (N -> H*W).
C6x is the matched opponent for C6. Both are variants fixed before any A6-px score exists.

Algorithm (7.1)
  f = features.feature(stack, range(6))              (H, W, 6), divided by sqrt(6) as A6
  ward_tree(f.reshape(-1, 6), connectivity=grid_to_graph(H, W), return_distance=True)   4-connectivity
  merge increment  delta = distance**2 / 2            (pinned by the hand-worked fixture in the tests)
  replay as track_a.replay: k(tau) = index of the first merge with delta >= tau, else K; the first k(tau)
  merges are joined; labels are relabelled sequentially from 1.
  Free axis: tau only, on np.logspace(-3, 3, 37), ties tau descending; one extension (edge + span trigger
  on tau, the grids' trackA.tau table), logged once per selection in extension_runs.jsonl.

C6x (7.2): the effective C6 grid with sigma_c + {0.25} and q_hi + {0.75}; same objective and tie rules as C6.

Writes only under ``results/fr-a6px/``, ``results/at/a6px/``, the one file
``results/at/a6px-probe/timing.json`` and the AT test ``predictions/X/`` (``safe_write_path``). Never under
``results/at/val/``. The ordering checks (R42 needs the probe line, R43 needs results/fr-a6px/selection.json, a
drop only before any score file) are the ones in ``atpk.at_protocol``; they are called, not re-implemented.

``predict_X(stack, frozen_x)`` is the entry for ``at_predict.py``.

Frozen X document (``build_frozen_x``), consumed by ``predict_X`` and by ``contrasts.budget_note``::

  {"version": 1, "code_sha256": <sha256 of this file>,
   "arms": {"A6-px":   {"params": {"tau": <Austrian tau>}, "free_axes": ["tau"], "configs_searched_base": 37,
                        "configs_searched_effective": n, "flags": [...]},
            "A6-px@T": {"params": {"tau": <French tau>}, ...},
            "C6x":     {"params": {sigma_c, q_hi, sigma_g, k}, "free_axes": [...], ...}},
   "grids": {"tau_base": [...], "tau_eff_fr": [...], "tau_eff_at": [...], "c6x": {axis: [...]}},
   "extension": {"fr": <record>, "at": <record>}}

The arm names ``A6-px`` (Austrian tau, A6-px^L), ``A6-px@T`` (French tau, A6-px^T) and ``C6x`` (C6x^L) map to
``select.arm_file`` names ``A6px``, ``A6px_at_T`` and ``C6x``.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):  # BS 2.6, before numpy is imported
    os.environ[_v] = "1"

import argparse  # noqa: E402
import datetime as dt  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_ROOT), str(_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402
from sklearn.cluster import ward_tree  # noqa: E402
from sklearn.feature_extraction.image import grid_to_graph  # noqa: E402

from atpk import at_protocol as AP  # noqa: E402
from atpk import common as C  # noqa: E402
from fieldseg import aggregate as A  # noqa: E402
from fieldseg import cews, features, metrics  # noqa: E402
from fieldseg import select as S  # noqa: E402

TAU_BASE = tuple(float(x) for x in np.logspace(-3, 3, 37))  # design 7.1
PROBE_LIMIT_S = 30.0  # design 7.1 cost guard
PROBE_N_CHIPS = 6  # "the first 6 AT LF chips"
PROBE_MIN_FREE_GB = 4.0
SPAN_HIGH, SPAN_LOW = 1000, 10  # select.span_check
C6X_EXTRA = {"sigma_c": 0.25, "q_hi": 0.75}  # design 7.2
ARM_A6PX, ARM_A6PX_T, ARM_C6X = "A6-px", "A6-px@T", "C6x"
X_ARMS = (ARM_A6PX, ARM_A6PX_T, ARM_C6X)
COUNT_NAMES = ("TP", "FP_masked", "FP_unmasked", "FN", "n_pred_total")


class WriteLocationError(C.AtRefusal):
    """A6-px code tried to write outside its allowed places."""


# ============================================================================= write locations
def allowed_write_roots(root: Path) -> tuple[Path, ...]:
    P = C.AtPaths(root)
    return (P.fr_a6px, P.at_a6px, P.predictions_dir / "X")


def safe_write_path(root: Path, path) -> Path:
    """Return ``path`` if it lies under results/fr-a6px, results/at/a6px, predictions/X, or is exactly the probe
    timing file; refuse everything else (results/at/val in particular)."""
    root = Path(root)
    p = Path(path)
    p = p if p.is_absolute() else root / p
    p = Path(_norm(p))
    if p == Path(_norm(C.AtPaths(root).a6px_timing)):
        return p
    for d in allowed_write_roots(root):
        try:
            p.relative_to(_norm(d))
            return p
        except ValueError:
            continue
    raise WriteLocationError(f"a6px.py may not write {p}: allowed are results/fr-a6px/, results/at/a6px/, "
                             f"predictions/X/ and the probe timing file")


def _norm(p) -> str:
    return os.path.normpath(str(p))


def _write_text(root: Path, path, text: str) -> Path:
    p = safe_write_path(root, path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def _write_json(root: Path, path, obj) -> Path:
    return _write_text(root, path, json.dumps(obj, indent=1, sort_keys=True, default=_json_default))


def _json_default(o):
    if isinstance(o, np.generic):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def code_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


# ============================================================================= A6-px segmentation
def ward_merge_log(f: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(children (K, 2) int64, delta (K,) float64) of the pixel-level Ward tree on f (H, W, D), 4-connectivity.
    delta = distance**2 / 2 is the Ward increment n_a n_b / (n_a + n_b) |m_a - m_b|^2 of each merge, in merge order
    (not monotone)."""
    f = np.asarray(f, dtype=np.float64)
    h, w, d = f.shape
    if h * w < 2:
        return np.zeros((0, 2), dtype=np.int64), np.zeros(0)
    children, _, _, _, dist = ward_tree(f.reshape(-1, d), connectivity=grid_to_graph(h, w), return_distance=True)
    return np.asarray(children, dtype=np.int64), np.asarray(dist, dtype=np.float64) ** 2 / 2.0


def replay_taus(children: np.ndarray, delta: np.ndarray, shape: tuple[int, int], taus) -> list[np.ndarray]:
    """int32 label rasters (labels 1..n) of the tree cut at each tau: the first k(tau) merges are joined, with
    k(tau) the index of the first merge whose delta >= tau (K if none). Never filters by delta < tau."""
    taus = [float(t) for t in taus]
    if any(np.isnan(t) for t in taus):
        raise ValueError("tau must not be NaN")
    n = int(shape[0]) * int(shape[1])
    K = len(delta)
    parent = np.full(2 * n - 1 if n > 1 else 1, -1, dtype=np.int64)
    if K:
        ids = n + np.arange(K, dtype=np.int64)
        parent[children[:, 0]] = ids
        parent[children[:, 1]] = ids
    out = []
    for t in taus:
        ge = delta >= t
        k = int(np.argmax(ge)) if ge.any() else K
        ptr = np.arange(len(parent), dtype=np.int64)
        up = (parent >= 0) & (parent < n + k)
        ptr[up] = parent[up]
        while True:  # pointer doubling to the root of the first k merges
            nxt = ptr[ptr]
            if np.array_equal(nxt, ptr):
                break
            ptr = nxt
        lab = (np.unique(ptr[:n], return_inverse=True)[1] + 1).astype(np.int32)  # sorted root ids -> 1..n
        assert lab.min() >= 1
        out.append(lab.reshape(shape))
    return out


def a6px_feature(stack: np.ndarray) -> np.ndarray:
    return features.feature(stack, range(6))


def segment_a6px_many(stack: np.ndarray, taus) -> list[np.ndarray]:
    """One merge log, one replay per tau."""
    f = a6px_feature(stack)
    children, delta = ward_merge_log(f)
    return replay_taus(children, delta, f.shape[:2], taus)


def segment_a6px(stack: np.ndarray, tau: float) -> np.ndarray:
    return segment_a6px_many(stack, [tau])[0]


# ============================================================================= C6x
def c6x_grid(c6_axes_eff: dict) -> dict:
    """Design 7.2: C6^L's effective axes with sigma_c + {0.25} and q_hi + {0.75}; sigma_g and k unchanged."""
    need = ("sigma_c", "q_hi", "sigma_g", "k")
    missing = [a for a in need if a not in c6_axes_eff]
    if missing:
        raise ValueError(f"C6 effective axes lack {missing}")
    g = {a: [float(v) for v in c6_axes_eff[a]] for a in need}
    for ax, extra in C6X_EXTRA.items():
        g[ax] = sorted(set(g[ax]) | {extra})
    return g


def segment_c6x(stack: np.ndarray, params: dict) -> np.ndarray:
    """C6 exactly as frozen (low threshold = q_hi - 0.10 for every q_hi)."""
    return cews.segment_c6(stack, params["sigma_c"], params["q_hi"], params["sigma_g"], params["k"])


def c6x_configs(grid: dict) -> list[tuple]:
    """(sigma_c, q_hi, sigma_g, k), outermost first, as select.enum_c6."""
    return S.enum_c6({"c6": grid})


# ============================================================================= probe-time guard (7.1)
def mem_available_gb() -> float:
    for ln in Path("/proc/meminfo").read_text().splitlines():
        if ln.startswith("MemAvailable:"):
            return int(ln.split()[1]) / 1024 / 1024
    raise RuntimeError("MemAvailable not found")


def probe_condition_problems(env: dict | None = None, free_gb: float | None = None) -> list[str]:
    """Design 7.1: OMP_NUM_THREADS=1 and free memory >= 4 GB (no other heavy job cannot be checked here)."""
    env = os.environ if env is None else env
    free = mem_available_gb() if free_gb is None else free_gb
    bad = []
    if env.get("OMP_NUM_THREADS") != "1":
        bad.append("OMP_NUM_THREADS must be 1 for the A6-px probe")
    if free < PROBE_MIN_FREE_GB:
        bad.append(f"only {free:.1f} GB available; the probe needs >= {PROBE_MIN_FREE_GB} GB")
    return bad


def time_segmentation(stacks, tau: float = 1.0, clock=time.perf_counter) -> dict:
    """Mean serial seconds of the whole A6-px segmentation (feature, Ward tree, one replay) per chip. Reads no
    label and scores nothing."""
    secs = []
    for st in stacks:
        t0 = clock()
        segment_a6px(st, tau)
        secs.append(clock() - t0)
    if not secs:
        raise ValueError("no chips to time")
    mean = float(np.mean(secs))
    return {"n_chips": len(secs), "seconds_per_chip": [float(s) for s in secs], "mean_s": mean,
            "limit_s": PROBE_LIMIT_S, "drop": bool(mean > PROBE_LIMIT_S), "tau": float(tau)}


def probe_guard_drops(mean_s: float) -> bool:
    """True iff the mean exceeds 30 s per chip (the only allowed drop, B1)."""
    return bool(mean_s > PROBE_LIMIT_S)


def write_probe_timing(root: Path, timing: dict) -> Path:
    """results/at/a6px-probe/timing.json. Not a selection or score file (at_protocol.a6px_score_files)."""
    return _write_json(root, C.AtPaths(root).a6px_timing, timing)


def run_probe(root: Path, stacks, *, check_conditions: bool = True, clock=time.perf_counter) -> dict:
    if check_conditions:
        bad = probe_condition_problems()
        if bad:
            raise C.AtRefusal("; ".join(bad))
    stacks = list(stacks)
    if len(stacks) != PROBE_N_CHIPS:
        raise C.AtRefusal(f"the probe times the first {PROBE_N_CHIPS} AT LF chips, got {len(stacks)}")
    t = time_segmentation(stacks, clock=clock)
    write_probe_timing(root, t)
    return t


# ============================================================================= counts and selection
def count_vector(labels: np.ndarray, mask) -> list[int]:
    d = metrics.score_chip(np.asarray(labels, dtype=np.int32), mask.extent, mask.field_id, counts_only=True)
    return [int(d[k]) for k in COUNT_NAMES]


def _f1_masked(summed: dict) -> np.ndarray:
    return np.asarray(A.METRICS["F1_masked"](summed), dtype=np.float64)


def objective_and_medians(counts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """counts (chip, config, 5): pooled masked object F1 per config (aggregate.METRICS) and the median
    n_pred_total over chips."""
    c = np.asarray(counts, dtype=np.int64)
    s = c.sum(axis=0)  # (config, 5)
    f1 = _f1_masked({"TP": s[:, 0], "FP_masked": s[:, 1], "FN": s[:, 3]})
    med = np.median(c[:, :, 4], axis=0)
    return f1, med


def select_tau(counts: np.ndarray, taus) -> dict:
    """BS 10.1 objective, ties: smaller median n_pred_total, then tau descending (``argmax_with_ties``)."""
    taus = np.asarray(taus, dtype=np.float64)
    f1, med = objective_and_medians(counts)
    i = S.argmax_with_ties(f1, med, [-taus])
    n = len(taus)
    return {"index": int(i), "tau": float(taus[i]), "F1": f1, "F1_chosen": float(f1[i]), "median_n_pred_total": med,
            "ties": S.tie_set(f1), "edges": {"tau": "low" if i == 0 else ("high" if i == n - 1 else None)},
            "span": {"max_median": float(med.max()), "min_median": float(med.min())}}


def tau_extension_plan(taus_base, sel: dict, ext_tau: dict) -> dict:
    """The single extension on tau (BS 10.4): edge trigger plus span trigger, the table's values. ``ext_tau`` is
    grids-full.json extension.trackA.tau ({"low": [...], "high": [...]}). Uses select._finalize_plan for the
    effective grid, so the arithmetic is the frozen one."""
    taus_base = [float(t) for t in taus_base]
    trig: dict[str, str] = {}
    if sel["index"] == 0:
        trig["low"] = "edge"
    if sel["index"] == len(taus_base) - 1:
        trig["high"] = "edge"
    if sel["span"]["max_median"] < SPAN_HIGH:
        trig.setdefault("low", "span")
    if sel["span"]["min_median"] > SPAN_LOW:
        trig.setdefault("high", "span")
    new, triggers, flags = {}, [], []
    for side in ("low", "high"):
        if side not in trig:
            continue
        vals = ext_tau.get(side)
        if vals is None:
            flags.append(S._BOUNDED_FLAG.format("tau"))
            triggers.append({"axis": "tau", "side": side, "reason": trig[side], "values": None, "bounded": True})
            continue
        new.setdefault("tau", {})[side] = [float(v) for v in vals]
        triggers.append({"axis": "tau", "side": side, "reason": trig[side], "values": [float(v) for v in vals],
                         "bounded": False})
    return S._finalize_plan(ARM_A6PX, {"tau": taus_base}, new, triggers, flags)


def all_candidate_taus(taus_base, ext_tau: dict) -> list[float]:
    """Base plus both possible extension sides, sorted ascending (computed once per chip)."""
    vals = set(float(t) for t in taus_base)
    for side in ("low", "high"):
        vals |= set(float(v) for v in (ext_tau.get(side) or []))
    return sorted(vals)


def _check_order(root: Path, row: str) -> None:
    bad = AP.check_a6px_order(root, row)
    if bad:
        raise C.AtRefusal("; ".join(bad))
    C.require_row(root, row)


def _extension_runs_path(out: Path) -> Path:
    return out / "extension_runs.jsonl"


def select_tau_side(root: Path, side: str, ids, stack_loader, mask_loader, ext_tau: dict, *, taus_base=TAU_BASE) -> dict:
    """R42 (side 'fr', French validation) or R43 (side 'at', Austrian validation): the tau selection with the single
    extension. ``ids``: scored file ids in sorted order; ``stack_loader(fid)`` returns the (6, H, W) NDVI stack;
    ``mask_loader(fid)`` an object with ``extent`` and ``field_id``. Writes counts.npz, selection_pass1.json,
    extension_runs.jsonl, extension.json and selection.json under results/fr-a6px or results/at/a6px.

    Two passes, as the French procedure: the base taus are scored first and the extension is decided from those
    columns alone; only then are the extension values scored, and only the sides the decision opened (no score of
    an unopened side ever exists). The Ward merge log of each chip (image only, no label) is kept in memory between
    the passes so that it is built once."""
    if side not in ("fr", "at"):
        raise ValueError(side)
    row = C.ROW_A6PX_FR if side == "fr" else C.ROW_A6PX_AT
    _check_order(root, row)
    P = C.AtPaths(root)
    out = P.fr_a6px if side == "fr" else P.at_a6px
    if (out / "selection.json").exists() or _extension_runs_path(out).exists():
        raise C.AtRefusal(f"{out}: a selection already exists; the extension runs once per selection")
    ids = list(ids)
    if ids != sorted(ids):
        raise ValueError("ids must be in sorted file_id order")
    taus_base = [float(t) for t in taus_base]
    logs, masks = [], []
    base = np.zeros((len(ids), len(taus_base), len(COUNT_NAMES)), dtype=np.int64)
    for i, fid in enumerate(ids):  # pass 1: base columns
        f = a6px_feature(stack_loader(fid))
        children, delta = ward_merge_log(f)
        logs.append((children.astype(np.int32), delta, f.shape[:2]))
        masks.append(mask_loader(fid))
        for j, lab in enumerate(replay_taus(children, delta, f.shape[:2], taus_base)):
            base[i, j] = count_vector(lab, masks[i])
    sel1 = select_tau(base, taus_base)
    plan = tau_extension_plan(taus_base, sel1, ext_tau)  # decided from the base columns alone
    eff = [float(t) for t in plan["axes_eff"]["tau"]]
    new = [t for t in eff if t not in set(taus_base)]
    col = {t: base[:, j] for j, t in enumerate(taus_base)}
    if new:  # pass 2: only the values the decision opened
        extra = np.zeros((len(ids), len(new), len(COUNT_NAMES)), dtype=np.int64)
        for i, (children, delta, shape) in enumerate(logs):
            for j, lab in enumerate(replay_taus(children.astype(np.int64), delta, shape, new)):
                extra[i, j] = count_vector(lab, masks[i])
        col.update({t: extra[:, j] for j, t in enumerate(new)})
    counts = np.stack([col[t] for t in eff], axis=1)
    sel = select_tau(counts, eff)
    flags = list(plan["flags"])
    if sel["edges"]["tau"] is not None:
        flags.append("edge-limited (tau)")
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(safe_write_path(root, out / "counts.npz"), chips=np.array(ids), taus=np.array(eff), counts=counts)
    doc1 = {"side": side, "row": row, "taus_base": taus_base, "chosen": {"tau": sel1["tau"]},
            "F1_chosen": sel1["F1_chosen"], "span": sel1["span"], "edges": sel1["edges"]}
    _write_json(root, out / "selection_pass1.json", doc1)
    line = json.dumps({"triggers": plan["triggers"], "pass1_argmax": doc1["chosen"], "span": sel1["span"]}, sort_keys=True)
    _write_text(root, _extension_runs_path(out), line + "\n")
    _write_json(root, out / "extension.json", {k: plan[k] for k in ("triggers", "axes_base", "axes_eff", "n_base", "n_eff",
                                                                    "n_new", "flags")})
    sel_doc = {"side": side, "row": row, "chosen": {"tau": sel["tau"]}, "F1_chosen": sel["F1_chosen"], "ties": sel["ties"],
               "edges": sel["edges"], "span": sel["span"], "taus_eff": eff, "n_scored": len(ids),
               "configs_searched_base": len(taus_base), "configs_searched_effective": len(eff), "flags": flags,
               "extension": {"triggers": plan["triggers"]}, "code_sha256": code_sha256()}
    _write_json(root, out / "selection.json", sel_doc)
    return sel_doc


MAX_WORKERS = 6  # BS 2.6 / project rule: at most 6 worker processes
_C6X: dict = {}


def _c6x_init(state: dict) -> None:
    """Pool initializer (fork): the loaders and the grid come through inherited state, one BLAS thread per worker."""
    global _C6X
    _C6X = state
    from threadpoolctl import threadpool_limits
    _C6X["_tp"] = threadpool_limits(1)


def _c6x_chip_counts(fid: str) -> np.ndarray:
    """int64 (n_configs, len(COUNT_NAMES)): the count vector of every C6x configuration on one chip. Chips are
    independent, so the result does not depend on how they are distributed over workers."""
    grid, cfgs, index = _C6X["grid"], _C6X["cfgs"], _C6X["index"]
    stack, mask = _C6X["stack_loader"](fid), _C6X["mask_loader"](fid)
    row = np.zeros((len(cfgs), len(COUNT_NAMES)), dtype=np.int64)
    for sc in grid["sigma_c"]:
        for q in grid["q_hi"]:
            for sg in grid["sigma_g"]:
                gs = cews.c6_surface(stack, sc, q, sg)
                for k in grid["k"]:
                    lab = cews.c6_from_surface(gs, k, shape=tuple(np.asarray(stack).shape[1:]))
                    row[index[(sc, q, sg, k)]] = count_vector(lab, mask)
    return row


def c6x_counts(ids, stack_loader, mask_loader, grid: dict, cfgs: list, workers: int = 1) -> np.ndarray:
    """int64 (n_chips, n_configs, len(COUNT_NAMES)). ``workers`` > 1 uses a fork pool (at most MAX_WORKERS); the
    array is identical to the serial one (per-chip work, results placed by chip index)."""
    import multiprocessing as mp

    ids = list(ids)
    state = {"grid": grid, "cfgs": cfgs, "index": {c: j for j, c in enumerate(cfgs)},
             "stack_loader": stack_loader, "mask_loader": mask_loader}
    workers = max(1, min(int(workers), MAX_WORKERS, len(ids) or 1))
    if workers == 1:
        _c6x_init(state)
        rows = [_c6x_chip_counts(f) for f in ids]
    else:
        with mp.get_context("fork").Pool(workers, initializer=_c6x_init, initargs=(state,)) as pool:
            rows = pool.map(_c6x_chip_counts, ids, chunksize=1)
    if not rows:
        return np.zeros((0, len(cfgs), len(COUNT_NAMES)), dtype=np.int64)
    return np.stack(rows)


def select_c6x(root: Path, ids, stack_loader, mask_loader, c6_axes_eff: dict, workers: int = MAX_WORKERS) -> dict:
    """C6x on the Austrian validation chips: same objective and tie rules as C6 (k, sigma_c, sigma_g, q_hi all
    descending after the smaller median count). Not extended again. Written under results/at/a6px/.
    The per-chip counting runs in up to ``workers`` (at most 6) processes; the result equals the serial run."""
    _check_order(root, C.ROW_A6PX_AT)
    P = C.AtPaths(root)
    out = P.at_a6px
    grid = c6x_grid(c6_axes_eff)
    cfgs = c6x_configs(grid)
    ids = list(ids)
    counts = c6x_counts(ids, stack_loader, mask_loader, grid, cfgs, workers)
    f1, med = objective_and_medians(counts)
    arr = np.asarray(cfgs, dtype=np.float64)  # columns sigma_c, q_hi, sigma_g, k
    keys = [-arr[:, 3], -arr[:, 0], -arr[:, 2], -arr[:, 1]]  # S._C6_TIES order
    j = S.argmax_with_ties(f1, med, keys)
    sc, q, sg, k = cfgs[j]
    params = {"sigma_c": sc, "q_hi": q, "sigma_g": sg, "k": k}
    edge = [("sigma_c", sc), ("q_hi", q), ("sigma_g", sg), ("k", k)]
    flags = [f"edge-limited ({ax})" for ax, v in edge if v in (min(grid[ax]), max(grid[ax]))]
    doc = {"chosen": params, "F1_chosen": float(f1[j]), "ties": S.tie_set(f1), "grid": grid,
           "configs_searched_effective": len(cfgs), "configs_searched_base": len(cfgs), "flags": flags,
           "n_scored": len(ids), "code_sha256": code_sha256()}
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(safe_write_path(root, out / "c6x_counts.npz"), chips=np.array(ids),
                        configs=arr, counts=counts)
    _write_json(root, out / "c6x_selection.json", doc)
    return doc


# ============================================================================= the freeze and predict_X
def build_frozen_x(fr_sel: dict, at_sel: dict, c6x_sel: dict, taus_base=TAU_BASE) -> dict:
    """The X freeze document (module docstring). Written by the project lead to configs/at/a6px_frozen.json; this
    module writes only a copy under results/at/a6px/ (``write_frozen_x_copy``)."""
    def tau_arm(sel):
        return {"params": {"tau": sel["chosen"]["tau"]}, "free_axes": ["tau"],
                "configs_searched_base": sel["configs_searched_base"],
                "configs_searched_effective": sel["configs_searched_effective"], "flags": list(sel["flags"]),
                "mechanism": "val-F1"}
    return {"version": 1, "code_sha256": code_sha256(),
            "arms": {ARM_A6PX: tau_arm(at_sel), ARM_A6PX_T: tau_arm(fr_sel),
                     ARM_C6X: {"params": dict(c6x_sel["chosen"]), "free_axes": ["sigma_c", "q_hi", "sigma_g", "k"],
                               "configs_searched_base": c6x_sel["configs_searched_base"],
                               "configs_searched_effective": c6x_sel["configs_searched_effective"],
                               "flags": list(c6x_sel["flags"]), "mechanism": "val-F1"}},
            "grids": {"tau_base": list(taus_base), "tau_eff_fr": fr_sel["taus_eff"], "tau_eff_at": at_sel["taus_eff"],
                      "c6x": c6x_sel["grid"]},
            "extension": {"fr": fr_sel["extension"], "at": at_sel["extension"]}}


def write_frozen_x_copy(root: Path, doc: dict) -> Path:
    return _write_json(root, C.AtPaths(root).at_a6px / "a6px_frozen_copy.json", doc)


def predict_X(stack: np.ndarray, frozen_x: dict) -> dict[str, np.ndarray]:
    """Label rasters (int32, labels 1..n) of every X arm on one chip.

    ``stack``: float64 (6, H, W) NDVI stack (``features.ndvi_stack(chip)``), as frozen_run uses. ``frozen_x``: the X
    freeze document. Returns {"A6-px": ..., "A6-px@T": ..., "C6x": ...}. One Ward tree serves both A6-px taus."""
    arms = frozen_x["arms"]
    missing = [a for a in X_ARMS if a not in arms]
    if missing:
        raise KeyError(f"frozen X lacks arms {missing}")
    taus = [arms[ARM_A6PX]["params"]["tau"], arms[ARM_A6PX_T]["params"]["tau"]]
    lab_l, lab_t = segment_a6px_many(stack, taus)
    out = {ARM_A6PX: lab_l, ARM_A6PX_T: lab_t, ARM_C6X: segment_c6x(stack, arms[ARM_C6X]["params"])}
    for n, L in out.items():
        assert L.dtype == np.int32 and L.min() >= 1, n
    return out


def x_dir(root: Path) -> Path:
    return C.AtPaths(root).predictions_dir / "X"


def write_x_labels(root: Path, fid: str, labels: dict[str, np.ndarray]) -> list[Path]:
    """<predictions>/X/<arm_file>/<fid>.npz (key ``labels``), the layout of frozen_run.predict_split."""
    paths = []
    for arm, L in labels.items():
        p = safe_write_path(root, x_dir(root) / S.arm_file(arm) / f"{fid}.npz")
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(p, labels=np.asarray(L, dtype=np.int32))
        paths.append(p)
    return paths


def write_x_chips_json(root: Path, predicted, centres: dict, exclusions: dict) -> Path:
    """<predictions>/X/chips.json with predicted, centres, exclusions and arms (design 2.3 step 2)."""
    info = {"predicted": list(predicted), "centres": centres, "exclusions": exclusions, "arms": sorted(X_ARMS)}
    return _write_text(root, x_dir(root) / "chips.json", json.dumps(info, indent=1, sort_keys=True))


# ============================================================================= command line (design 7.3, Section 12 E1/E5)
def probe_lines(mean_s: float, date: str) -> list[str]:
    """The worklog lines for the project lead to copy (design 2.6): the probe line always, the drop line only above
    30 s. This module never writes the worklog."""
    lines = [f"{C.A6PX_PROBE_PREFIX}{date}: mean {mean_s:.1f} s per chip (first {PROBE_N_CHIPS} AT LF chips)"]
    if probe_guard_drops(mean_s):
        lines.append(f"{C.A6PX_DROP_PREFIX}{date}: mean {mean_s:.1f} s per chip > {PROBE_LIMIT_S:g} s")
    return lines


def default_guard(root: Path) -> None:
    """The entry sequence of every atpk step: UNSEALED marker, verify_frozen(frozen_v3), PREREG lock, AP7, then the
    audit hook (irreversible; never called in a test process)."""
    C.require_not_unsealed(root)
    AP.entry_guard(root)
    from atpk import at_download
    recs = at_download.load_records(root)
    ctx = C.load_context(root, at_val_ids=[r.file_id for r in at_download.val_records(root, recs)])
    C.install_audit_hook(ctx)


def _chipset_ids(path: Path, key: str) -> list[str]:
    return list(json.loads(Path(path).read_text())[key]["ids"])


def real_stack_loader(root: Path):
    from fieldseg import features as F, io
    P = C.AtPaths(root)
    return lambda fid: F.ndvi_stack(io.load_chip(P.img(fid)))


def real_mask_loader(root: Path):
    """The guarded loader of the French sweep: ``io.load_mask`` then ``io.check_alignment`` against the chip."""
    from fieldseg import report
    return report.make_mask_loader(C.AtPaths(root))


def _ext_tau(grids_path: Path) -> dict:
    return json.loads(Path(grids_path).read_text())["extension"]["trackA"]["tau"]


def cmd_probe(root: Path, *, today: str, check_conditions: bool, stack_loader) -> list[str]:
    C.require_row(root, C.ROW_DESIGN_SCOPE)  # image-only: no label is opened; the A6-px design row is R37
    if not AP.a6px_drop_allowed(root):
        raise C.AtRefusal("an A6-px selection or score file exists: the probe belongs before any A6-px score")
    P = C.AtPaths(root)
    ids = _chipset_ids(P.chipsets_at, "lf")[:PROBE_N_CHIPS]
    stacks = [stack_loader(f) for f in ids]
    t = run_probe(root, stacks, check_conditions=check_conditions)
    return probe_lines(t["mean_s"], today)


def cmd_select_fr(root: Path, *, stack_loader, mask_loader) -> dict:
    C.require_row(root, C.ROW_A6PX_FR)
    P = C.AtPaths(root)
    ids = _chipset_ids(P.chipsets_fr, "scored")
    return select_tau_side(root, "fr", ids, stack_loader, mask_loader, _ext_tau(P.grids_base))


def cmd_select_at(root: Path, *, stack_loader, mask_loader) -> dict:
    C.require_row(root, C.ROW_A6PX_AT)
    P = C.AtPaths(root)
    ids = _chipset_ids(P.chipsets_at, "scored")
    ext = P.cfg_at / "grids-full-ext.json"
    if not ext.exists():
        raise C.AtRefusal(f"{ext} is missing: C6x needs C6's effective Austrian grid")
    c6_axes = json.loads(ext.read_text())["arms"]["C6"]["axes_eff"]
    _check_order(root, C.ROW_A6PX_AT)  # before any work, so a refusal leaves nothing behind
    sel = select_tau_side(root, "at", ids, stack_loader, mask_loader, _ext_tau(P.grids_at))
    c6x = select_c6x(root, ids, stack_loader, mask_loader, c6_axes)
    return {"a6px": sel, "c6x": c6x}


def cmd_freeze(root: Path) -> dict:
    C.require_row(root, C.ROW_A6PX_AT)
    P = C.AtPaths(root)
    need = [P.fr_a6px / "selection.json", P.at_a6px / "selection.json", P.at_a6px / "c6x_selection.json"]
    missing = [str(p) for p in need if not p.exists()]
    if missing:
        raise C.AtRefusal(f"freeze needs {missing}")
    fr, at, c6x = (json.loads(p.read_text()) for p in need)
    doc = build_frozen_x(fr, at, c6x)
    write_frozen_x_copy(root, doc)
    return doc


def main(argv=None, *, guard=default_guard, stack_loader=None, mask_loader=None, check_conditions: bool = True) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("step", choices=("probe", "select-fr", "select-at", "freeze"))
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--date", default=None, help="YYYY-MM-DD for the printed worklog lines (default: today, UTC)")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        guard(root)
        sl = stack_loader or real_stack_loader(root)
        if a.step == "probe":
            today = a.date or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
            for ln in cmd_probe(root, today=today, check_conditions=check_conditions, stack_loader=sl):
                print(ln)
        elif a.step == "select-fr":
            sel = cmd_select_fr(root, stack_loader=sl, mask_loader=mask_loader or real_mask_loader(root))
            print(f"R42 done: A6-px French tau {sel['chosen']['tau']:.6g} (F1 {sel['F1_chosen']:.4f}); "
                  f"{C.AtPaths(root).fr_a6px / 'selection.json'}")
        elif a.step == "select-at":
            r = cmd_select_at(root, stack_loader=sl, mask_loader=mask_loader or real_mask_loader(root))
            print(f"R43 done: A6-px Austrian tau {r['a6px']['chosen']['tau']:.6g}; C6x {r['c6x']['chosen']}")
        else:
            doc = cmd_freeze(root)
            P = C.AtPaths(root)
            print(f"wrote {P.at_a6px / 'a6px_frozen_copy.json'}; the project lead copies it to {P.freeze_x} "
                  f"(code sha256 {doc['code_sha256']})")
        return 0
    except (C.protocol.ProtocolError, ValueError, KeyError, OSError) as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
