"""Worked maths for the course requirement "mathematical expressions with actual dataset values".

One real VALIDATION chip (chosen by a fixed rule), the frozen parameters of configs/frozen_v3.json, and by-hand
formulas that are cross-checked against the frozen pipeline's own output. It reports no result: validation numbers
are selection numbers. Writes docs/worked-maths/values.json and docs/worked-maths/worked-maths.md.

Run:  "<root>/.venv/bin/python" -I -B "<root>/worked_maths/compute.py" --out-json J --out-md M [--force]
      [--with-iou --touch-row ID]
The hand formulas below are plain numpy and never call the pipeline function they are checked against.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import datetime
import hashlib
import json
import sys
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

CHIP_EXPECTED = "FR_69573"
CHIP_RULE = 'ids[int(np.random.default_rng(20261203).integers(len(ids)))]'
SEED_CHIP = 20261203
SQRT6 = float(np.sqrt(6.0))
NOTICE = ("The worked steps below use one chip of the validation split (FR_69573); the selection aggregates in sections "
          "(e), (f) and (f2) use the 269 label-free validation chips. Validation numbers are selection "
          "numbers: they illustrate the method and are never presented as results. This document reports no F1 "
          "or any other label-derived score.")
SEC_ORDER = ("a", "b", "b2", "c", "d", "e_resp", "e_bic", "f", "f2", "g")


# ------------------------------------------------------------------------------------------ json helpers
def jsonable(o):
    """Recursively convert numpy types; NaN becomes None; arrays become lists. Floats keep full precision."""
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if x != x else x
    return o


class Sec:
    """One worked section: inputs, intermediates, result and its cross-checks."""

    def __init__(self):
        self.d = {"inputs": {}, "intermediates": {}, "result": {}, "crosschecks": []}

    def num(self, name, hand, pipe, tol=1e-9, role="anchor"):
        """Pass iff |hand - pipe| <= tol * max(1, |pipe|) elementwise (relative above 1).

        role: "anchor" = compared with real pipeline, library or stored-data output; "identity" = an algebraic identity,
        a constant or one quantity computed twice by hand; "reimpl" = compared with the numpy reimplementation of
        skimage's SLIC (slic_ref), not with skimage itself.
        """
        h = np.asarray(hand, dtype=np.float64)
        p = np.asarray(pipe, dtype=np.float64)
        if h.shape != p.shape:
            raise AssertionError(f"{name}: shape {h.shape} vs {p.shape}")
        ad = np.abs(h - p)
        scale = np.maximum(1.0, np.abs(p))
        ok = bool(np.all(ad <= tol * scale)) and not np.isnan(h).any() and not np.isnan(p).any()
        big = h.size > 64
        keep = (lambda a: a.ravel()[:8].tolist()) if big else (lambda a: a.tolist())
        self.d["crosschecks"].append({"name": name, "n": int(h.size), "hand": jsonable(keep(h)), "pipeline": jsonable(keep(p)),
                                      "abs_diff": float(ad.max()) if ad.size else 0.0,
                                      "rel_diff": float((ad / scale).max()) if ad.size else 0.0,
                                      "tol": tol, "kind": "float", "role": role, "pass": ok})
        return ok

    def exact(self, name, hand, pipe, role="anchor"):
        h, p = np.asarray(hand), np.asarray(pipe)
        ok = bool(h.shape == p.shape and np.array_equal(h, p))
        summ = (lambda x: x if np.ndim(x) == 0 else {"shape": list(np.shape(x)),
                                                     "sha256": hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()})
        self.d["crosschecks"].append({"name": name, "hand": jsonable(summ(hand)), "pipeline": jsonable(summ(pipe)),
                                      "abs_diff": 0.0 if ok else 1.0, "rel_diff": 0.0 if ok else 1.0, "tol": 0.0,
                                      "kind": "exact", "role": role, "pass": ok})
        return ok

    @property
    def ok(self):
        return all(c["pass"] for c in self.d["crosschecks"])


def label_sig(L):
    L = np.asarray(L)
    return {"sha256": hashlib.sha256(np.ascontiguousarray(L.astype(np.int64)).tobytes()).hexdigest(),
            "n_segments": int(len(np.unique(L)))}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------ hand NDVI
def hand_ndvi_series(refl_px, offsets):
    """refl_px (6, 4) as stored (x10000), bands B2 B3 B4 B8. Returns per-month dict by hand.

    NDVI_t = (B8 - B4) / (B8 + B4) in float64, then rounded to float32 (as io.ndvi does). A month is invalid when
    any band is non-finite or zero, or B4 + B8 <= 0. Invalid months are filled by linear interpolation in time
    over the day offsets (nearest valid value held beyond the ends).
    """
    refl_px = np.asarray(refl_px, dtype=np.float64)
    T = refl_px.shape[0]
    b4, b8 = refl_px[:, 2], refl_px[:, 3]
    valid, reason, nd = [], [], np.full(T, np.nan)
    for t in range(T):
        bands = refl_px[t]
        if not np.all(np.isfinite(bands)):
            valid.append(False); reason.append("a band is not finite"); continue
        if np.any(bands == 0.0):
            valid.append(False); reason.append("a band is exactly 0 (missing)"); continue
        if not (b4[t] + b8[t] > 0):
            valid.append(False); reason.append("B4 + B8 <= 0"); continue
        valid.append(True); reason.append("")
        nd[t] = float(np.float32((b8[t] - b4[t]) / (b8[t] + b4[t])))
    filled = nd.copy()
    interp = []
    ok_idx = [t for t in range(T) if valid[t]]
    for t in range(T):
        if valid[t]:
            continue
        left = [u for u in ok_idx if u < t]
        right = [u for u in ok_idx if u > t]
        if left and right:
            a, b = left[-1], right[0]
            val = nd[a] + (offsets[t] - offsets[a]) / (offsets[b] - offsets[a]) * (nd[b] - nd[a])
            interp.append({"month": t, "left": a, "right": b, "t_m": offsets[t], "t_a": offsets[a], "t_b": offsets[b],
                           "ndvi_a": float(nd[a]), "ndvi_b": float(nd[b]), "value": float(val), "held": False})
        else:
            a = left[-1] if left else right[0]
            val = nd[a]
            interp.append({"month": t, "left": a, "right": a, "t_m": offsets[t], "t_a": offsets[a], "t_b": offsets[a],
                           "ndvi_a": float(nd[a]), "ndvi_b": float(nd[a]), "value": float(val), "held": True})
        filled[t] = val
    return {"b4": b4, "b8": b8, "valid": valid, "reason": reason, "ndvi_raw": nd, "ndvi": filled, "interp": interp}


# ------------------------------------------------------------------------------------------ context
class Ctx:
    pass


def setup(with_iou: bool, touch_row: str | None):
    """Section 5 protections, in order, then the chip."""
    from fieldseg import features as F, frozen_run, io, protocol, select as S, skarms

    C = Ctx()
    C.root = ROOT
    cfg = ROOT / "configs"
    # 2. the freeze in force must be frozen_v3 with no reason
    fp, reason = protocol.current_freeze(cfg, ROOT / "docs" / "worklog.md")
    if fp is None or fp.name != "frozen_v3.json" or reason is not None:
        raise SystemExit(f"REFUSED: current freeze is {fp} ({reason})")
    # 3. nothing changed since the freeze
    frozen = frozen_run.verify_frozen(ROOT, fp, out_root=None, check_extension=False)
    # (g) first: the touch row must exist before any label is read
    if with_iou:
        if not touch_row:
            raise SystemExit("REFUSED: --with-iou needs --touch-row ID")
        protocol.require_touch(ROOT, touch_row)
    else:
        protocol.install_label_free_guards(ROOT / "results" / "val-full", ROOT)  # 4. irreversible
    C.frozen, C.frozen_path = frozen, fp
    C.P = protocol.Paths.make(ROOT)
    C.out = C.P.out
    C.grids_path = cfg / "grids-full.json"
    C.grids = json.loads(C.grids_path.read_text())
    C.cost = json.loads((C.out / "cost.json").read_text())
    C.cs = S.load_chipsets(ROOT, cfg / "chipsets.json")
    # 5. the chip, by rule
    ids = C.cs["scored"]["ids"]
    assert ids == sorted(ids) == frozen["scored_val_chips"]["ids"]
    fid = ids[int(np.random.default_rng(SEED_CHIP).integers(len(ids)))]
    assert fid == CHIP_EXPECTED, fid
    assert fid == np.random.default_rng(SEED_CHIP).choice(ids)
    C.fid = fid
    C.chip = io.load_chip(C.P.img(fid))
    assert F.unusable_pixel_count(C.chip) == 0
    C.stack = F.ndvi_stack(C.chip)
    C.data = S.ChipData(C.stack)
    C.f = C.data.f("six")
    C.X = skarms.pixels(C.f)
    C.idx = skarms.silhouette_indices()
    C.pix = [int(i) for i in C.idx[:3]]
    C.fmin, C.fmax = float(C.f.min()), float(C.f.max())
    C.r = C.fmax - C.fmin
    C.lf_ids = C.cs["lf"]["ids"]
    C.grids_sha = S.sha256_file(C.grids_path)
    C.key, C.key_code_sha = S.make_key_fn(ROOT, cfg, C.grids_sha, C.cost["arms_run"], False)
    C.lf_sel = json.loads((C.out / "lf_selection.json").read_text())
    C.timing = {}
    return C


def pred_labels(C, arm):
    with np.load(C.out / "predictions" / arm / f"{C.fid}.npz") as z:
        return z["labels"]


def load_lf(C, arm_file, ids):
    rows = []
    for fid in ids:
        p = C.out / "sweep" / "LF" / arm_file / f"{fid}.npz"
        with np.load(p) as z:
            if str(z["key"]) != C.key(fid):
                raise SystemExit(f"REFUSED: {p} was not produced by the final code (key differs)")
            rows.append({k: z[k] for k in z.files if k not in ("key", "grids_sha256", "timing_json")})
    return rows


def px_info(C, i):
    return {"index": int(i), "row": int(i // 256), "col": int(i % 256)}


def fmt_params(C, arm):
    return C.frozen["arms"][arm]["params"]


# ------------------------------------------------------------------------------------------ (a)
def sec_a(C):
    from fieldseg import features as F, io
    s = Sec()
    offs = [float(t) for t in io.TIME_OFFSETS]
    ref_f = F.feature(F.ndvi_stack(C.chip), range(6))
    pxs = []
    for i in C.pix:
        r, c = divmod(i, 256)
        h = hand_ndvi_series(C.chip.refl[:, :, r, c], offs)
        x = h["ndvi"] / SQRT6
        s.num(f"a: feature vector of pixel {i} (row {r}, col {c}) vs features.feature", x, ref_f[r, c], tol=1e-12)
        pxs.append({**px_info(C, i), "b4": h["b4"], "b8": h["b8"], "valid": h["valid"], "reason": h["reason"],
                    "ndvi": h["ndvi"], "interp": h["interp"], "x": x,
                    "bands": C.chip.refl[:, :, r, c].astype(np.float64)})
    d12 = (pxs[0]["ndvi"] - pxs[1]["ndvi"])
    s.d["inputs"] = {"dates": [d.isoformat() for d in io.DATES], "offsets": offs, "sqrt6": SQRT6}
    s.d["intermediates"] = {"pixels": pxs, "d12_ndvi": d12, "d12_sq_mean": float(np.sum(d12 ** 2) / 6.0)}
    dist12 = float(np.sum((pxs[0]["x"] - pxs[1]["x"]) ** 2))
    s.num("a: ||x(P1)-x(P2)||^2 == (1/6) sum dNDVI^2 (identity: both sides from the hand vectors)", s.d["intermediates"]["d12_sq_mean"], dist12, tol=1e-12, role="identity")
    s.d["intermediates"]["dist12"] = dist12
    s.d["result"] = {"fmin": C.fmin, "fmax": C.fmax, "r": C.r, "n_invalid_months_in_P": int(sum(not v for p in pxs for v in p["valid"]))}
    # r = ptp(f) by the hand route
    s.num("a: r == np.ptp(f) (identity: the same quantity computed twice)", C.r, float(np.ptp(C.f)), role="identity")
    return s.d


# ------------------------------------------------------------------------------------------ (b), (b2)
def sec_b(C):
    """One SLIC assignment, A6-LF: N=3000, m0=0.16."""
    import slic_ref
    from skimage.segmentation import slic
    from skimage.segmentation._slic import _enforce_label_connectivity_cython
    from skimage.util import regular_grid
    from fieldseg import track_a

    s = Sec()
    prm = fmt_params(C, "A6-LF")
    N, m0 = int(prm["N"]), float(prm["m0"])
    H, W, D = C.f.shape
    r = C.r
    comp = m0 / r
    # 1. steps and seeds, N = 3000 and (auxiliary) 12000
    step_info = {}
    for n in (N, int(fmt_params(C, "A6")["N"])):
        step, start = slic_ref.grid_step_and_start(H, W, n)
        cy, cx, _ = slic_ref.grid_seeds(H, W, n)
        sl = regular_grid((1, H, W), n)
        pipe_step = max(float(q.step) for q in sl)
        pipe_n = len(range(*sl[1].indices(H))) * len(range(*sl[2].indices(W)))
        s.num(f"b: step S for N={n}", step, pipe_step)
        s.num(f"b: seed count for N={n}", len(cy), pipe_n)
        s.num(f"b: first seed offset for N={n}", start, float(sl[1].start))
        step_info[n] = {"N": n, "S": step, "start": start, "seeds": len(cy),
                        "sqrt_HW_over_N": float((H * W / n) ** 0.5)}
    # 2. the reimplementation, full raster
    t0 = time.time()
    ref = slic_ref.slic_ref(C.f, N, comp, 10)
    C.timing["slic_ref_s"] = time.time() - t0
    kw = dict(n_segments=N, compactness=comp, sigma=0, convert2lab=False, enforce_connectivity=False,
              start_label=1, channel_axis=-1)
    iter_equal = []
    for it in range(1, 11):
        L = slic(C.f, max_num_iter=it, **kw)
        iter_equal.append(bool(np.array_equal(L, ref["labels"][it - 1])))
    s.exact("b: reimplementation L(10) == skimage slic(max_num_iter=10, no connectivity), all 65536 pixels",
            ref["labels"][9], slic(C.f, max_num_iter=10, **kw))
    s.exact("b: reimplementation L(9) == skimage slic(max_num_iter=9, no connectivity)",
            ref["labels"][8], slic(C.f, max_num_iter=9, **kw))
    s.exact("b: reimplementation equals skimage after each of iterations 1..10 (count of equal iterations)",
            np.array(sum(iter_equal)), np.array(10))
    # 3. connectivity pass
    K = ref["n_seeds"]
    seg_size = (1 * H * W) / K
    min_size, max_size = int(0.5 * seg_size), int(3 * seg_size)
    L10 = ref["labels"][9]
    cc = _enforce_label_connectivity_cython(L10[None].astype(np.intp), min_size, max_size, start_label=1)[0]
    Sfin = track_a.superpixels(C.f, N, m0)
    s.exact("b: connectivity pass on L(10) == track_a.superpixels(f, 3000, 0.16)", cc, Sfin)
    # 4. the final A6-LF segmentation
    # the pixel: first in idx order whose raw segment is unchanged by connectivity
    raw_cnt = np.bincount(L10.ravel())
    fin_cnt = np.bincount(Sfin.ravel())
    both = np.bincount((L10.ravel().astype(np.int64) * (int(Sfin.max()) + 1) + Sfin.ravel()))
    chosen = None
    for pos, i in enumerate(C.idx):
        rr, cc_ = divmod(int(i), 256)
        k_raw, fin = int(L10[rr, cc_]), int(Sfin[rr, cc_])
        n_both = both[k_raw * (int(Sfin.max()) + 1) + fin] if k_raw * (int(Sfin.max()) + 1) + fin < len(both) else 0
        if raw_cnt[k_raw] == fin_cnt[fin] == n_both:
            chosen = (pos, int(i), k_raw, fin)
            break
    assert chosen is not None
    pos, p, k_raw, fin = chosen
    py, px = divmod(p, 256)
    # the centres used by the 10th assignment: C(9), the update after assignment 9
    C9 = ref["centres"][9]
    I = (C.f - C.fmin) / r / comp  # internal colour I = (f - fmin) / r * (r / m0)
    I_int = ref["image"]
    s.num("b: hand internal image I = (f - fmin)/m0 == slic_ref.internal_image (reimplementation check)", I, I_int, tol=1e-12, role="reimpl")
    I_p = I[py, px]
    S_ = step_info[N]["S"]
    sw = 1.0 / (S_ * S_)
    cand = []
    for k in range(K):
        cy_, cx_ = C9[k, 0], C9[k, 1]
        y0, y1 = int(max(cy_ - 2 * S_, 0)), int(min(cy_ + 2 * S_ + 1, H))
        x0, x1 = int(max(cx_ - 2 * S_, 0)), int(min(cx_ + 2 * S_ + 1, W))
        if y0 <= py < y1 and x0 <= px < x1:
            spatial = ((cy_ - py) ** 2 + (cx_ - px) ** 2) * sw
            col = float(np.sum((I_p - C9[k, 2:]) ** 2))
            mu = C.fmin + m0 * C9[k, 2:]            # centre colour back in f units
            col_f = float(np.sum((C.f[py, px] - mu) ** 2) / m0 ** 2)
            cand.append({"k": k, "label": k + 1, "y": float(cy_), "x": float(cx_), "spatial": float(spatial),
                         "color": col, "color_f_units": col_f, "D": float(spatial + col), "c_internal": C9[k, 2:].copy(),
                         "ndvi_centre": SQRT6 * mu, "mu_f": mu, "dy": float(cy_ - py), "dx": float(cx_ - px)})
    order = sorted(cand, key=lambda q: (q["D"], q["k"]))
    win = order[0]
    top3 = order[:3]
    s.exact("b: arg-min of D over the candidate centres == L(10) of the reimplementation at the pixel (reimplementation check)", np.array(win["label"]), np.array(int(L10[py, px])), role="reimpl")
    s.num("b: D of the winner == the reimplementation's stored minimum distance at the pixel (reimplementation check)", win["D"],
          float(ref["distance"][py, px]), role="reimpl")
    for q in top3:
        direct = slic_ref.distance_at(ref, py, px, q["k"], 9)
        s.num(f"b: D of centre {q['label']} == direct evaluation of the reimplementation (reimplementation check)", q["D"], direct, role="reimpl")
        s.num(f"b: colour term of centre {q['label']}: ||I - c||^2 == ||f - mu||^2 / m0^2 (identity check)", q["color"], q["color_f_units"], tol=1e-9, role="identity")
    s.exact("b: final superpixel id of the raw segment == id read back from track_a.superpixels (identity check)", np.array(int(Sfin[py, px])), np.array(fin), role="identity")
    s.d["inputs"] = {"N": N, "m0": m0, "r": r, "compactness_passed": comp, "ratio_1_over_compactness": 1.0 / comp,
                     "fmin": C.fmin, "fmax": C.fmax, "steps": step_info, "min_size": min_size, "max_size": max_size,
                     "pixel": {**px_info(C, p), "position_in_idx": pos, "f": C.f[py, px].copy(), "I": I_p.copy()},
                     "window_half": 2 * S_}
    s.d["intermediates"] = {"n_candidates": len(cand), "top": top3, "raw_label": k_raw, "final_id": fin,
                            "empty_segments_per_iteration": ref["empty"], "n_seeds": K,
                            "n_raw_segments": int(len(np.unique(L10))), "n_superpixels": int(Sfin.max()),
                            "iterations": ref["n_iter"]}
    s.d["result"] = {"winner_label": win["label"], "winner_D": win["D"], "L10_at_pixel": int(L10[py, px])}
    C.slic = {"ref": ref, "Sfin": Sfin, "pixel": (pos, p, py, px, k_raw, fin), "win": win, "I": I, "comp": comp}
    return s.d


def sec_b2(C):
    from skimage.segmentation import slic
    s = Sec()
    ref, comp = C.slic["ref"], C.slic["comp"]
    pos, p, py, px, k_raw, fin = C.slic["pixel"]
    win = C.slic["win"]
    k = win["k"]
    prm = fmt_params(C, "A6-LF")
    L9 = slic(C.f, n_segments=int(prm["N"]), compactness=comp, sigma=0, max_num_iter=9, convert2lab=False,
              enforce_connectivity=False, start_label=1, channel_axis=-1)   # skimage's own output
    m = L9 == (k + 1)
    yy, xx = np.nonzero(m)
    nk = int(m.sum())
    sy, sx = float(yy.sum()), float(xx.sum())
    sI = C.slic["I"][m].sum(axis=0)
    cy, cx, cI = sy / nk, sx / nk, sI / nk
    mu = C.fmin + float(prm["m0"]) * cI
    s.num("b2: hand centre (y, x) == reimplementation C(9) (reimplementation check)", [cy, cx], ref["centres"][9][k, :2], role="reimpl")
    s.num("b2: hand centre colour == reimplementation C(9) (reimplementation check)", cI, ref["centres"][9][k, 2:], role="reimpl")
    s.num("b2: hand centre == the centre used in the distance of (b) (identity check)", np.concatenate([[cy, cx], cI]),
          np.concatenate([[win["y"], win["x"]], win["c_internal"]]), role="identity")
    s.d["inputs"] = {"k": k, "label": k + 1}
    s.d["intermediates"] = {"n_k": nk, "sum_y": sy, "sum_x": sx, "sum_I": sI, "n_pixels_L9_total": int(L9.size)}
    s.d["result"] = {"y": cy, "x": cx, "c": cI, "mu_f": mu, "ndvi": SQRT6 * mu}
    return s.d


# ------------------------------------------------------------------------------------------ (c)
def km_fit(X, k):
    from sklearn.cluster import KMeans
    from threadpoolctl import threadpool_limits
    from fieldseg import skarms
    with threadpool_limits(limits=1):
        return KMeans(n_clusters=int(k), **skarms.KM_KW).fit(X)


def sec_c(C):
    from sklearn.cluster import KMeans
    from threadpoolctl import threadpool_limits
    from fieldseg import select as S, skarms

    s = Sec()
    prm = fmt_params(C, "KM-LF")
    k = int(prm["k"])
    X = C.X
    t0 = time.time()
    km = km_fit(X, k)
    C.timing["km_fit_s"] = time.time() - t0
    lab = km.labels_
    s.exact("c: refit labels_ == select.km_map(ChipData, k)", lab.reshape(256, 256), S.km_map(C.data, k))
    cen = km.cluster_centers_.copy()
    # (1) assignment by hand: squared distances to every centre
    d2 = np.stack([np.sum((X - cen[j]) ** 2, axis=1) for j in range(k)], axis=1)
    hand_lab = d2.argmin(axis=1)
    s.exact("c: arg-min of ||x - c_j||^2 over cluster_centers_ reproduces labels_ on all 65536 pixels", hand_lab, lab)
    p1 = C.pix[0]
    # (2) centre update by hand
    nj = np.bincount(lab, minlength=k)
    sums = np.stack([X[lab == j].sum(axis=0) for j in range(k)])
    mu = sums / nj[:, None]
    with threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        one = KMeans(n_clusters=k, init=cen, n_init=1, max_iter=1, algorithm="lloyd", tol=1e-4).fit(X)
    s.num("c: member means mu_j == one Lloyd step of KMeans from cluster_centers_ (library anchor)", mu, one.cluster_centers_)
    shift = float(np.sum((mu - cen) ** 2))
    strict = bool(np.max(np.abs(mu - cen)) <= 1e-9)
    inertia = float(d2.min(axis=1).sum())
    s.num("c: inertia = sum_i min_j ||x_i - c_j||^2 == km.inertia_", inertia, km.inertia_)
    # (3) the arm raster
    Cm = lab.reshape(256, 256)
    L_arm = skarms.mmu_merge(skarms.cluster_components(Cm), int(prm["a"]))
    stored = pred_labels(C, "KMLF")
    s.exact("c: skarms.mmu_merge(cluster_components(C), 1) == predictions/KMLF", L_arm, stored)
    s.d["inputs"] = {"k": k, "a": int(prm["a"]), "kw": {a: (b if not isinstance(b, float) else b) for a, b in skarms.KM_KW.items()},
                     "pixel": {**px_info(C, p1), "x": X[p1].copy()}}
    s.d["intermediates"] = {"centres": cen, "centres_ndvi": SQRT6 * cen, "d2_P1": d2[p1], "n_j": nj, "sums": sums,
                            "mu": mu, "shift": shift, "strict": strict, "n_iter": int(km.n_iter_),
                            "tol_abs": float(np.mean(np.var(X, axis=0)) * 1e-4), "mean_feature_var": float(np.mean(np.var(X, axis=0))),
                            "n_pixels": int(X.shape[0])}
    s.d["result"] = {"assign_P1": int(hand_lab[p1]), "inertia": inertia, "n_segments_arm": int(L_arm.max()),
                     "arm_label_sig": label_sig(L_arm)}
    C.km2 = {"labels": lab, "centres": cen}
    return s.d


# ------------------------------------------------------------------------------------------ (d)
def sec_d(C):
    import ward_ref
    from fieldseg import track_a

    s = Sec()
    prm = fmt_params(C, "A6-LF")
    N, m0, tau = int(prm["N"]), float(prm["m0"]), float(prm["tau"])
    f = C.f
    t0 = time.time()
    Sfin = C.slic["Sfin"]
    s.exact("d: track_a.superpixels(f, N, m0) used for the log == the connectivity output of (b)",
            track_a.superpixels(f, N, m0), Sfin)
    log = track_a.merge_log(f, Sfin)
    C.timing["merge_log_s"] = time.time() - t0
    K = len(log.weight)
    n_sp = K + 1
    rs = ward_ref.replay_state(f, Sfin, log.src, log.dst)
    w_hand = rs["weight"]
    rel = np.abs(w_hand - log.weight) / np.maximum(1.0, np.abs(log.weight))
    s.num(f"d: Ward increment recomputed from (n, s) state for every one of the {K} log entries == log.weight",
          w_hand, log.weight)
    s.exact("d: union-find roots of the replay equal the logged (src, dst) nodes", np.stack([rs["root_src"], rs["root_dst"]]),
            np.stack([log.src.astype(np.int64), log.dst.astype(np.int64)]))
    ge = log.weight >= tau
    k_tau = int(np.argmax(ge)) if ge.any() else K
    seg_count = n_sp - k_tau
    L = track_a.replay(log, [tau])[0]
    stored = pred_labels(C, "A6LF")
    s.exact("d: track_a.replay(log, [tau]) == predictions/A6LF", L, stored)
    s.exact("d: segment count of the replay == n_sp - k(tau)", np.array(int(L.max())), np.array(seg_count))
    non_mono = int(np.sum(log.weight[:k_tau] > log.weight[1:k_tau + 1]))
    # the two example merges
    def merge_detail(t):
        n_a, n_b, s_a, s_b = rs["states"][t]
        mu_a, mu_b = s_a / n_a, s_b / n_b
        diff = mu_a - mu_b
        d2 = float(diff @ diff)
        delta = n_a * n_b / (n_a + n_b) * d2
        n_ab = n_a + n_b
        mu_ab = (s_a + s_b) / n_ab
        a_mask = ward_ref.region_mask(Sfin, log.src, log.dst, t, int(log.src[t]))
        b_mask = ward_ref.region_mask(Sfin, log.src, log.dst, t, int(log.dst[t]))
        wc = lambda m: float(np.sum((f[m] - f[m].mean(axis=0)) ** 2))
        wc_a, wc_b, wc_ab = wc(a_mask), wc(b_mask), wc(a_mask | b_mask)
        s.num(f"d: n_a of merge {t} == pixel count of the region (identity check: both from the hand replay)", n_a, float(a_mask.sum()), role="identity")
        s.num(f"d: n_b of merge {t} == pixel count of the region (identity check: both from the hand replay)", n_b, float(b_mask.sum()), role="identity")
        s.num(f"d: Delta of merge {t} == log.weight[{t}]", delta, float(log.weight[t]))
        s.num(f"d: Delta of merge {t} == WCSS(a u b) - WCSS(a) - WCSS(b), from pixel values (identity check)", delta, wc_ab - wc_a - wc_b, role="identity")
        return {"t": t, "src": int(log.src[t]), "dst": int(log.dst[t]), "n_a": n_a, "n_b": n_b, "mu_a": mu_a,
                "mu_b": mu_b, "ndvi_a": SQRT6 * mu_a, "ndvi_b": SQRT6 * mu_b, "dist2": d2, "delta": delta,
                "n_ab": n_ab, "mu_ab": mu_ab, "wcss_a": wc_a, "wcss_b": wc_b, "wcss_ab": wc_ab, "weight_log": float(log.weight[t]),
                "wcss_diff": wc_ab - wc_a - wc_b, "below_tau": bool(delta < tau)}
    m_prev = merge_detail(k_tau - 1)
    m_stop = merge_detail(k_tau)
    # d-aux: the val-tuned A6 (N=12000)
    pa = fmt_params(C, "A6")
    t1 = time.time()
    S12 = track_a.superpixels(f, int(pa["N"]), float(pa["m0"]))
    log12 = track_a.merge_log(f, S12)
    ge12 = log12.weight >= float(pa["tau"])
    k12 = int(np.argmax(ge12)) if ge12.any() else len(log12.weight)
    L12 = track_a.replay(log12, [float(pa["tau"])])[0]
    C.timing["aux_s"] = time.time() - t1
    s.exact("d-aux: track_a.segment_track_a(f, 12000, 0.16, tau_A6) == predictions/A6",
            track_a.segment_track_a(f, int(pa["N"]), float(pa["m0"]), float(pa["tau"])), pred_labels(C, "A6"))
    s.exact("d-aux: replay at tau_A6 == predictions/A6", L12, pred_labels(C, "A6"))
    s.exact("d-aux: segments == n_sp - k(tau)", np.array(int(L12.max())), np.array(len(log12.weight) + 1 - k12))
    s.d["inputs"] = {"N": N, "m0": m0, "tau": tau}
    s.d["intermediates"] = {"K": K, "n_sp": n_sp, "k_tau": k_tau, "max_rel_diff": float(rel.max()), "n_entries": K,
                            "non_monotone_before_k": non_mono, "merge_prev": m_prev, "merge_stop": m_stop,
                            "weight_min": float(log.weight.min()), "weight_max": float(log.weight.max())}
    s.d["result"] = {"segments": seg_count, "label_sig": label_sig(L),
                     "aux": {"N": int(pa["N"]), "m0": float(pa["m0"]), "tau": float(pa["tau"]), "n_sp": len(log12.weight) + 1,
                             "k_tau": k12, "segments": int(L12.max())}}
    C.A6LF = L
    return s.d


# ------------------------------------------------------------------------------------------ (e)
def gmm_fit(X, k, labels):
    from sklearn.mixture import GaussianMixture
    from sklearn.exceptions import ConvergenceWarning
    from threadpoolctl import threadpool_limits
    from fieldseg import skarms
    init = skarms.gmm_init(X, labels, k)
    with threadpool_limits(limits=1), warnings.catch_warnings():
        warnings.simplefilter("ignore", ConvergenceWarning)
        gm = GaussianMixture(n_components=int(k), **skarms.GMM_KW, **init).fit(X)
    return gm, init


def sec_e(C):
    from fieldseg import select as S, skarms

    sr, sb = Sec(), Sec()
    X, f = C.X, C.f
    n = X.shape[0]
    ln_n = float(np.log(n))
    g_ax = S.lf_base_axes("GMM-LF", C.grids, bool(C.cost["n6000_cut"]))["k"]
    k_star = int(fmt_params(C, "GMM-LF")["k"])
    ks = [int(g_ax[0]), int(g_ax[len(g_ax) // 2]), int(g_ax[-1])]
    assert ks == [2, 7, 12] and k_star == 12, (ks, k_star)
    p1 = C.pix[0]
    stored_row = load_lf(C, "GMMLF", [C.fid])[0]
    assert [int(v) for v in stored_row["ks"]] == [int(v) for v in g_ax]
    table = []
    resp = None
    for k in ks:
        t0 = time.time()
        km = km_fit(X, k)
        gm, init = gmm_fit(X, k, km.labels_)
        km_pipe = S.km_map(C.data, k)
        sr.exact(f"e: k={k}: refit KMeans labels == select.km_map", km.labels_.reshape(256, 256), km_pipe)
        ids_pipe, bic_pipe, conv_pipe = skarms.gmm_clusters(f, k, km_pipe)
        sr.exact(f"e: k={k}: gm.predict(X) == skarms.gmm_clusters labels", gm.predict(X).reshape(256, 256), ids_pipe)
        sr.exact(f"e: k={k}: converged_ == skarms.gmm_clusters converged flag", np.array(bool(gm.converged_)), np.array(conv_pipe))
        score = gm.score_samples(X)
        lnL = float(score.sum())
        p_par = 28 * k - 1
        bic_hand = -2.0 * lnL + p_par * ln_n
        sb.exact(f"e: k={k}: parameter count 28k-1 == gm._n_parameters()", np.array(p_par), np.array(gm._n_parameters()))
        sb.num(f"e: k={k}: hand BIC == gm.bic(X)", bic_hand, float(gm.bic(X)))
        sb.num(f"e: k={k}: hand BIC == stored sweep/LF/GMMLF BIC", bic_hand, float(stored_row["bic"][g_ax.index(k)]))
        sb.num(f"e: k={k}: gm.bic(X) == skarms.gmm_clusters BIC", float(gm.bic(X)), bic_pipe)
        table.append({"k": k, "n": n, "lnL": lnL, "p": p_par, "p_ln_n": p_par * ln_n, "minus2lnL": -2.0 * lnL,
                      "bic": bic_hand, "converged": bool(gm.converged_), "n_iter": int(gm.n_iter_)})
        if k == k_star:
            resp = (gm, init)
    # responsibilities of P1 at k = 12
    gm, init = resp
    x = X[p1]
    kk = k_star
    d = X.shape[1]
    ln_pi = np.log(gm.weights_)
    L = gm.precisions_cholesky_                       # (k, d, d), Sigma^-1 = L L^T
    half_logdet = np.array([np.sum(np.log(np.diag(L[j]))) for j in range(kk)])   # -1/2 ln|Sigma_j|
    maha = np.array([float(np.sum(((x - gm.means_[j]) @ L[j]) ** 2)) for j in range(kk)])
    ln_N = -0.5 * (d * np.log(2 * np.pi) + maha) + half_logdet
    ell = ln_pi + ln_N
    m = float(ell.max())
    sum_exp = float(np.sum(np.exp(ell - m)))
    ln_px = m + float(np.log(sum_exp))
    gamma = np.exp(ell - ln_px)
    sr.num("e: sum_j gamma_j == 1 (identity check: true by construction)", float(gamma.sum()), 1.0, role="identity")
    sr.num("e: gamma == gm.predict_proba(x)", gamma, gm.predict_proba(x[None])[0])
    sr.num("e: ln p(x) == gm.score_samples(x)", ln_px, float(gm.score_samples(x[None])[0]))
    sr.exact("e: arg-max gamma == gm.predict(x) (0-based component index)", np.array(int(gamma.argmax())), np.array(int(gm.predict(x[None])[0])))
    sld = np.array([-0.5 * np.linalg.slogdet(gm.covariances_[j])[1] for j in range(kk)])
    sr.num("e: -1/2 ln|Sigma_j| from slogdet == sum ln diag(L_j) (identity check)", sld, half_logdet, role="identity")
    prec_inv = np.array([np.linalg.inv(gm.covariances_[j]) for j in range(kk)])
    sr.num("e: Sigma_j^-1 == L_j L_j^T for every component (identity check)", np.array([L[j] @ L[j].T for j in range(kk)]), prec_inv, tol=1e-9, role="identity")
    maha_direct = np.array([float((x - gm.means_[j]) @ prec_inv[j] @ (x - gm.means_[j])) for j in range(kk)])
    sr.num("e: Mahalanobis^2 via ||(x-mu)^T L||^2 == (x-mu)^T Sigma^-1 (x-mu) (identity check)", maha, maha_direct, role="identity")
    top = int(gamma.argmax())
    sr.d["inputs"] = {"k": kk, "pixel": {**px_info(C, p1), "x": x.copy()}, "d": d}
    sr.d["intermediates"] = {"weights": gm.weights_, "ln_pi": ln_pi, "half_logdet": half_logdet, "maha": maha, "ln_N": ln_N,
                             "ell": ell, "gamma": gamma, "m": m, "sum_exp": sum_exp, "ln_px": ln_px, "top": top,
                             "mu_top": gm.means_[top], "cov_top": gm.covariances_[top], "L_top": L[top],
                             "prec_top": prec_inv[top], "means": gm.means_, "n_iter": int(gm.n_iter_),
                             "converged": bool(gm.converged_), "init_weights": init["weights_init"]}
    sr.d["result"] = {"top": top, "gamma_top": float(gamma[top]), "ln_px": ln_px}
    # BIC curve: stored, and the actual rule
    lf_rows = load_lf(C, "GMMLF", C.lf_ids)
    bic_all = np.stack([r["bic"] for r in lf_rows])
    tot = bic_all.sum(axis=0)
    j = int(np.flatnonzero(tot == tot.min())[0])
    sel = C.lf_sel["arms"]["GMM-LF"]
    sb.num("e: summed BIC over the 269 LF chips == lf_selection.json summed_bic", tot, np.array(sel["summed_bic"]))
    sb.exact("e: arg-min of the summed BIC is k = 12 and equals the frozen choice", np.array(int(g_ax[j])), np.array(k_star))
    chip_bic = np.asarray(stored_row["bic"])
    sb.exact("e: argmin of this chip's stored BIC curve is k = 12 (constant check)", np.array(int(g_ax[int(chip_bic.argmin())])), np.array(12), role="identity")
    sb.d["inputs"] = {"n": n, "ln_n": ln_n, "d": d, "ks_fit": ks}
    sb.d["intermediates"] = {"table": table, "stored_ks": g_ax, "stored_bic_chip": chip_bic,
                             "stored_bic_chip_decreasing_at_edge": bool(chip_bic[-1] < chip_bic[-2]),
                             "summed_bic": tot, "n_lf_chips": len(C.lf_ids), "n_not_converged_per_k": sel["n_not_converged_per_k"],
                             "flags": C.frozen["arms"]["GMM-LF"].get("flags", []), "edge": sel["edge"]}
    sb.d["result"] = {"k_selected": int(g_ax[j]), "bic_table": [(t["k"], t["bic"]) for t in table]}
    return sr.d, sb.d


# ------------------------------------------------------------------------------------------ (f)
def sec_f(C):
    from sklearn.metrics import silhouette_samples
    from fieldseg import select as S, skarms

    s = Sec()
    k = int(fmt_params(C, "KM-LF")["k"])
    Cm = S.km_map(C.data, k)
    lab = Cm.ravel()[C.idx]
    Xs = C.X[C.idx]
    i = 0
    xi = Xs[i]
    cl = int(lab[i])
    dist = np.sqrt(np.sum((Xs - xi) ** 2, axis=1))
    A = lab == cl
    nA = int(A.sum())
    sumA = float(dist[A].sum())          # the self distance is 0
    a_i = sumA / (nA - 1)
    others = {}
    for q in np.unique(lab):
        if q != cl:
            Bq = lab == q
            others[int(q)] = {"n": int(Bq.sum()), "sum": float(dist[Bq].sum()), "mean": float(dist[Bq].sum() / Bq.sum())}
    qB = min(others, key=lambda z: others[z]["mean"])
    b_i = others[qB]["mean"]
    s_i = (b_i - a_i) / max(a_i, b_i)
    ssamp = silhouette_samples(Xs, lab, metric="euclidean")
    s.num("f: s(P1) == sklearn.metrics.silhouette_samples", s_i, float(ssamp[i]))
    # chip mean by hand for all 5000 samples (pairwise distances in blocks)
    sil_all = np.empty(len(lab))
    labs = np.unique(lab)
    for st in range(0, len(lab), 250):
        blk = Xs[st:st + 250]
        dm = np.sqrt(np.sum((blk[:, None, :] - Xs[None, :, :]) ** 2, axis=2))
        for r_ in range(len(blk)):
            ci = lab[st + r_]
            row = dm[r_]
            aa = row[lab == ci].sum() / ((lab == ci).sum() - 1)
            bb = min(row[lab == q].mean() for q in labs if q != ci)
            sil_all[st + r_] = (bb - aa) / max(aa, bb)
    mean_hand = float(sil_all.mean())
    s.num("f: chip mean silhouette (hand, all 5000 samples) == skarms.silhouette_fixed", mean_hand, skarms.silhouette_fixed(C.f, Cm), tol=1e-9)
    stored = load_lf(C, "KMLF", [C.fid])[0]
    ks = [int(v) for v in stored["ks"]]
    s.num("f: chip mean silhouette == stored sweep/LF/KMLF sil[0]", mean_hand, float(stored["sil"][ks.index(k)]))
    rows = load_lf(C, "KMLF", C.lf_ids)
    sil = np.stack([r["sil"] for r in rows])
    ok = ~np.isnan(sil).any(axis=1)
    mean = sil[ok].mean(axis=0)
    j = int(np.flatnonzero(mean == mean.max())[0])
    sel = C.lf_sel["arms"]["KM-LF"]
    s.num("f: mean silhouette over the LF chips == lf_selection.json mean_silhouette", mean, np.array(sel["mean_silhouette"]))
    s.exact("f: arg-max (first max wins) is k = 2 and equals the frozen choice", np.array(ks[j]), np.array(k))
    s.d["inputs"] = {"k": k, "sample_size": int(len(lab)), "pixel": {**px_info(C, int(C.idx[i])), "x": xi.copy()},
                     "sample_seed": skarms.SIL_SEED}
    s.d["intermediates"] = {"cluster": cl, "n_A": nA, "sum_A": sumA, "a": a_i, "others": others, "B": qB, "b": b_i,
                            "stored_ks": ks, "stored_sil_chip": stored["sil"], "mean_over_lf": mean,
                            "n_chips_averaged": int(ok.sum()), "n_chips_dropped_nan": int((~ok).sum()),
                            "edge": sel["edge"], "flags": C.frozen["arms"]["KM-LF"].get("flags", []),
                            "cluster_sizes_sample": {int(q): int((lab == q).sum()) for q in labs}}
    s.d["result"] = {"s_P1": s_i, "mean_s": mean_hand, "k_selected": ks[j]}
    return s.d


# ------------------------------------------------------------------------------------------ (f2)
def esp_hand(f, L):
    """V, I and the pieces, by hand: two-pass segment variances, unique 4-neighbour edges, Moran's I."""
    H, W, D = f.shape
    uniq, inv = np.unique(L, return_inverse=True)
    inv = inv.reshape(H, W)
    n = len(uniq)
    cnt = np.bincount(inv.ravel(), minlength=n).astype(np.float64)
    tot = float(cnt.sum())
    mu = np.empty((n, D))
    within = np.empty((n, D))
    for sgm in range(n):
        px = f[inv == sgm]
        mu[sgm] = px.mean(axis=0)
        within[sgm] = np.sum((px - mu[sgm]) ** 2, axis=0)      # n_s * var_{s,d}
    within_d = within.sum(axis=0)
    V = float(np.mean(within_d / tot))
    a = np.concatenate([inv[:, :-1].ravel(), inv[:-1, :].ravel()])
    b = np.concatenate([inv[:, 1:].ravel(), inv[1:, :].ravel()])
    m = a != b
    lo, hi = np.minimum(a[m], b[m]), np.maximum(a[m], b[m])
    pairs = np.unique(lo.astype(np.int64) * n + hi)
    ea, eb = pairs // n, pairs % n
    z = mu - mu.mean(axis=0)
    num = 2.0 * (z[ea] * z[eb]).sum(axis=0)
    den = (z * z).sum(axis=0)
    I_d = (n / (2.0 * len(pairs))) * num / den
    return {"V": V, "I": float(I_d.mean()), "n_seg": n, "n_pixels": tot, "cnt": cnt, "within": within, "within_d": within_d,
            "n_edges": int(len(pairs)), "num": num, "den": den, "I_d": I_d, "mu": mu, "z": z}


def sec_f2(C):
    from fieldseg import select as S

    s = Sec()
    prm = fmt_params(C, "A6-LF")
    ax = S.lf_base_axes("A6-LF", C.grids, bool(C.cost["n6000_cut"]))
    enum = S.enumerate_grid("A6", {**ax})
    gi = int(C.lf_sel["arms"]["A6-LF"]["index"])
    s.exact("f2: len(enum) == 333 (constant check)", np.array(len(enum)), np.array(333), role="identity")
    s.exact("f2: enum[166] == (3000, 0.16, 1.0) (constant check)", np.array(enum[166], dtype=np.float64), np.array([3000, 0.16, 1.0]), role="identity")
    s.exact("f2: frozen grid index == 166 (constant check)", np.array(gi), np.array(166), role="identity")
    assert enum[gi] == (int(prm["N"]), float(prm["m0"]), float(prm["tau"]))
    L = C.A6LF
    h = esp_hand(C.f, L)
    V_p, I_p, n_p = S.espindola_terms(C.f, L)
    stored = load_lf(C, "A6LF", [C.fid])[0]
    s.num("f2: V hand == select.espindola_terms", h["V"], V_p)
    s.num("f2: I hand == select.espindola_terms", h["I"], I_p)
    s.exact("f2: n_seg hand == select.espindola_terms", np.array(h["n_seg"]), np.array(n_p))
    s.num("f2: V hand == stored A6LF V[166]", h["V"], float(stored["V"][gi]))
    s.num("f2: I hand == stored A6LF I[166]", h["I"], float(stored["I"][gi]))
    s.exact("f2: n_seg hand == stored A6LF nseg[166]", np.array(h["n_seg"]), np.array(int(stored["nseg"][gi])))
    # two largest segments
    big = np.argsort(-h["cnt"])[:2]
    # F_c(166) for this chip from its stored 333-row arrays
    Vc, Ic, nc = (np.asarray(stored[k]) for k in ("V", "I", "nseg"))
    ok = nc >= 2
    Vmin, Vmax, Imin, Imax = Vc[ok].min(), Vc[ok].max(), Ic[ok].min(), Ic[ok].max()
    Fv = (Vmax - Vc[gi]) / (Vmax - Vmin)
    Fi = (Imax - Ic[gi]) / (Imax - Imin)
    Fc = float(Fv + Fi)
    s.num("f2: F_c(166) hand == select.espindola_select(V[None], I[None], nseg[None])[166]", Fc,
          float(S.espindola_select(Vc[None], Ic[None], nc[None])[gi]))
    rows = load_lf(C, "A6LF", C.lf_ids)
    Vs, Is, ns = (np.stack([r[k] for r in rows]) for k in ("V", "I", "nseg"))
    Fm = S.espindola_select(Vs, Is, ns)
    sel = C.lf_sel["arms"]["A6-LF"]
    s.num("f2: mean F over the 269 LF chips == lf_selection.json mean_F", Fm, np.array(sel["mean_F"]))
    med = np.median(ns, axis=0)
    keys = [(-np.array([e[S.ARMS["A6"].axes.index(a)] for e in enum], float) if d == "desc"
             else np.array([e[S.ARMS["A6"].axes.index(a)] for e in enum], float)) for a, d in S.ARMS["A6"].tie_keys]
    idx0 = S.argmax_with_ties(Fm, med, keys)
    s.exact("f2: argmax_with_ties (select_lf.espindola_row replay) == 166", np.array(idx0), np.array(166))
    taus = ax["tau"]
    ti = taus.index(float(prm["tau"]))
    on_edge = ti in (0, len(taus) - 1)          # the condition in scripts/select_lf.py
    s.exact(f"f2: tau = {float(prm['tau'])} is index {ti} of {len(taus)} (interior: {not on_edge}); edge fallback predicted == lf_selection.json edge_fallback_applied",
            np.array(on_edge), np.array(bool(sel["edge_fallback_applied"])))
    s.d["inputs"] = {"grid_index": gi, "config": list(enum[gi]), "n_configs": len(enum)}
    s.d["intermediates"] = {"hand": {k: v for k, v in h.items() if k not in ("mu", "z", "cnt", "within")},
                            "big": [{"seg": int(q), "n": float(h["cnt"][q]), "within": h["within"][q],
                                     "mu": h["mu"][q]} for q in big],
                            "Vmin": float(Vmin), "Vmax": float(Vmax), "Imin": float(Imin), "Imax": float(Imax),
                            "V_cell": float(Vc[gi]), "I_cell": float(Ic[gi]), "Fv": float(Fv), "Fi": float(Fi),
                            "n_cells_valid": int(ok.sum()), "Fbar_166": float(Fm[gi]), "median_nseg_166": float(med[gi]),
                            "tie_set": sel["tie_set_espindola"], "n_lf": len(C.lf_ids),
                            "tau_index": ti, "n_tau": len(taus), "tau_interior": not on_edge,
                            "n_cells_degenerate": int((~ok).sum())}
    s.d["result"] = {"V": h["V"], "I": h["I"], "n_seg": h["n_seg"], "F_c": Fc, "grid_index_selected": idx0}
    return s.d


# ------------------------------------------------------------------------------------------ (g)
def g_pair(L, extent, field_id, p1_flat):
    """Reference field r and predicted segment p* by the pair rule; IoU and the match test by hand."""
    R = np.where(np.asarray(extent, dtype=bool), np.asarray(field_id).astype(np.int64), 0)
    edge = np.unique(np.concatenate([R[0, :], R[-1, :], R[:, 0], R[:, -1]]))
    ids = [int(q) for q in np.unique(R[R != 0]) if q not in set(int(e) for e in edge)]
    if not ids:
        return None
    py, px = divmod(int(p1_flat), R.shape[1])
    at_p1 = int(R[py, px])
    r_id = at_p1 if at_p1 in ids else min(ids)
    m = R == r_id
    labs, inter = np.unique(L[m], return_counts=True)
    j = int(np.lexsort((labs, -inter))[0])                # largest intersection, ties to the smallest label
    p_id, i_cnt = int(labs[j]), int(inter[j])
    r_sz, p_sz = int(m.sum()), int((L == p_id).sum())
    iou = i_cnt / (r_sz + p_sz - i_cnt)
    return {"r_id": r_id, "p_id": p_id, "r": r_sz, "p": p_sz, "i": i_cnt, "iou": iou, "lhs": 3 * i_cnt,
            "rhs": r_sz + p_sz, "match": bool(3 * i_cnt > r_sz + p_sz), "p1_inside": r_id == at_p1}


def sec_g(C, enabled):
    if not enabled:
        return {"computed": False, "reason": "not computed: needs label-touch row and Fatimah's go"}
    from fieldseg import io, metrics
    s = Sec()
    mask = io.load_mask(C.P.msk(C.fid))
    g = g_pair(C.A6LF, mask.extent, mask.field_id, C.pix[0])
    refs, _ = metrics.object_tables(C.A6LF, mask.extent, mask.field_id)
    row = next(q for q in refs if q["field_id"] == g["r_id"])
    s.num("g: IoU == metrics.object_tables iou_best", g["iou"], row["iou_best"])
    s.exact("g: status (TP iff 3i > r + p) == object_tables status", np.array(g["match"]), np.array(row["status"] == "TP"))
    s.d["inputs"] = {"pixel": px_info(C, C.pix[0])}
    s.d["intermediates"] = g
    s.d["result"] = {"iou": g["iou"], "match": g["match"]}
    s.d["computed"] = True
    return s.d


# ------------------------------------------------------------------------------------------ run
def run(with_iou=False, touch_row=None):
    from fieldseg import select as S
    C = setup(with_iou, touch_row)
    V = {}
    V["a"] = sec_a(C)
    V["b"] = sec_b(C)
    V["b2"] = sec_b2(C)
    V["c"] = sec_c(C)
    V["d"] = sec_d(C)
    V["e_resp"], V["e_bic"] = sec_e(C)
    V["f"] = sec_f(C)
    V["f2"] = sec_f2(C)
    V["g"] = sec_g(C, with_iou)
    params = {a: C.frozen["arms"][a]["params"] for a in ("A6-LF", "A6", "KM-LF", "GMM-LF")}
    meta = {"chip_id": C.fid, "chip_rule": CHIP_RULE, "seed": SEED_CHIP,
            "pixels": [px_info(C, i) for i in C.pix],
            "frozen_path": "configs/frozen_v3.json", "frozen_sha256": sha256_file(C.frozen_path),
            "code_sha256": C.frozen["code_sha256"], "runtime": S.runtime_versions(), "params": params,
            "selection_numbers_notice": NOTICE, "generated": datetime.date.today().isoformat()}
    checks = [c for k in SEC_ORDER for c in V[k].get("crosschecks", [])]
    V = {"meta": meta, **V}
    V["all_pass"] = bool(all(c["pass"] for c in checks))
    return jsonable(V)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--out-md", required=True)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--with-iou", action="store_true")
    ap.add_argument("--touch-row", default=None)
    a = ap.parse_args(argv)
    oj, om = Path(a.out_json), Path(a.out_md)
    if (oj.exists() or om.exists()) and not a.force:
        print("REFUSED: an output exists (pass --force to replace it)", file=sys.stderr)
        return 2
    import render
    V = run(a.with_iou, a.touch_row)
    bad = [c["name"] for k in SEC_ORDER for c in V[k].get("crosschecks", []) if not c["pass"]]
    if bad:
        print("CROSS-CHECK FAILURES (nothing written):", file=sys.stderr)
        for b in bad:
            print("  ", b, file=sys.stderr)
        return 1
    md = render.render(V)
    for path, text in ((oj, json.dumps(V, indent=1) + "\n"), (om, md)):
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    n = sum(len(V[k].get("crosschecks", [])) for k in SEC_ORDER)
    print(f"wrote {oj} and {om}: {n} cross-checks, all pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
