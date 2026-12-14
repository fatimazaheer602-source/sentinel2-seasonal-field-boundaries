"""Per-chip scoring in raster space (build-spec-week.md Section 5). No polygon library.

score_chip returns a tuple of integer numerators and denominators, never ratios.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

SIZE_BIN_EDGES_PX = (50, 200, 1000)
SIZE_BIN_NAMES = ("XS", "S", "M", "L")
D_TOL = (1, 2, 3)

_BASE_KEYS = (
    "TP", "FP_masked", "FP_unmasked", "FN", "n_void", "n_pred_total",
    "n_ref_frame_excl", "n_pred_frame_excl", "sum_iou_tp", "os_num", "os_den", "us_den",
    "sum_os_r", "sum_us_r",  # build-spec-full.md 9.2.1: unweighted OS/US numerators
)
_BIN_KEYS = tuple(f"TP_{b}" for b in SIZE_BIN_NAMES) + tuple(f"n_{b}" for b in SIZE_BIN_NAMES)
_BD_SUFFIXES = ("bp_num_m", "bp_den_m", "bp_num_u", "bp_den_u", "br_num", "br_den")
TUPLE_KEYS = (
    _BASE_KEYS + _BIN_KEYS + tuple(f"{s}_{d}" for d in D_TOL for s in _BD_SUFFIXES)
)
COUNT_KEYS = ("TP", "FP_masked", "FP_unmasked", "FN", "n_pred_total")


class EmptyReferenceError(ValueError):
    """The chip's extent has no pixel."""


def size_bin(area: int) -> int:
    """Index into SIZE_BIN_NAMES: XS < 50, S 50-199, M 200-999, L >= 1000 px."""
    return int(np.searchsorted(SIZE_BIN_EDGES_PX, area, side="right"))


def boundary_raster(L: np.ndarray) -> np.ndarray:
    """B[i,j] = L[i,j] != L[i,j+1] or L[i,j] != L[i+1,j]; right and down neighbours only."""
    L = np.asarray(L)
    B = np.zeros(L.shape, dtype=bool)
    B[:, :-1] |= L[:, :-1] != L[:, 1:]
    B[:-1, :] |= L[:-1, :] != L[1:, :]
    return B


def _edt_to(B: np.ndarray) -> np.ndarray:
    """Distance of every pixel to the nearest True pixel of B; +inf if B is empty."""
    if not B.any():
        return np.full(B.shape, np.inf)
    return ndimage.distance_transform_edt(~B)


def _reference(extent, field_id):
    extent = np.asarray(extent, dtype=bool)
    return np.where(extent, np.asarray(field_id).astype(np.int64), 0), extent


def _boundary_counts(P, R, extent, d, edt_r, edt_p, B_P, B_R, dom_dist) -> dict[str, int]:
    H, W = R.shape
    inner = np.zeros((H, W), dtype=bool)
    inner[d:H - d, d:W - d] = True
    domain = dom_dist <= d
    bp_u = B_P & inner
    bp_m = bp_u & domain
    br = B_R & inner
    return {
        "bp_num_m": int((bp_m & (edt_r <= d)).sum()), "bp_den_m": int(bp_m.sum()),
        "bp_num_u": int((bp_u & (edt_r <= d)).sum()), "bp_den_u": int(bp_u.sum()),
        "br_num": int((br & (edt_p <= d)).sum()), "br_den": int(br.sum()),
    }


def boundary_counts(pred, extent, field_id, d: int) -> dict[str, int]:
    """Boundary precision/recall numerators and denominators at tolerance d (px), any d >= 0.

    Keys: bp_num_m, bp_den_m, bp_num_u, bp_den_u, br_num, br_den.
    """
    if d < 0:
        raise ValueError("d must be >= 0")
    R, extent = _reference(extent, field_id)
    P = np.asarray(pred)
    B_R, B_P = boundary_raster(R), boundary_raster(P)
    dom = ndimage.distance_transform_edt(~extent) if extent.any() else np.full(R.shape, np.inf)
    return _boundary_counts(P, R, extent, d, _edt_to(B_R), _edt_to(B_P), B_P, B_R, dom)


def _frame_labels(L: np.ndarray) -> np.ndarray:
    edge = np.concatenate([L[0, :], L[-1, :], L[:, 0], L[:, -1]])
    return np.unique(edge)


def score_chip(pred, extent, field_id, *, frame_rule: bool = True, counts_only: bool = False):
    """Score one chip. See the module docstring and spec Section 5 for every rule."""
    R, extent = _reference(extent, field_id)
    if not extent.any():
        raise EmptyReferenceError("extent has no pixel")
    P = np.asarray(pred)
    if P.shape != R.shape:
        raise ValueError(f"pred shape {P.shape} != reference shape {R.shape}")

    p_ids, p_inv = np.unique(P.ravel(), return_inverse=True)  # sorted: ties go to smallest label
    p_size = np.bincount(p_inv, minlength=len(p_ids))
    p_in = np.bincount(p_inv[extent.ravel()], minlength=len(p_ids))  # |p ∩ extent|
    r_ids = np.unique(R[R != 0])
    r_area = {int(r): int(a) for r, a in zip(*np.unique(R[R != 0], return_counts=True))}

    # contingency of (R != 0, P)
    m = R.ravel() != 0
    r_idx = np.searchsorted(r_ids, R.ravel()[m])
    key = r_idx.astype(np.int64) * len(p_ids) + p_inv[m]
    ukey, inter = np.unique(key, return_counts=True)
    cr, cp = ukey // len(p_ids), ukey % len(p_ids)

    if frame_rule:
        r_frame = np.isin(r_ids, _frame_labels(R))
        p_frame = np.isin(p_ids, _frame_labels(P))
    else:
        r_frame = np.zeros(len(r_ids), dtype=bool)
        p_frame = np.zeros(len(p_ids), dtype=bool)

    r_sz = np.array([r_area[int(r)] for r in r_ids])
    match = 3 * inter > r_sz[cr] + p_size[cp]
    mr, mp, mi = cr[match], cp[match], inter[match]
    assert len(np.unique(mr)) == len(mr) and len(np.unique(mp)) == len(mp), "matching not unique"

    r_matched = np.zeros(len(r_ids), dtype=bool)
    r_matched[mr] = True
    p_matched = np.zeros(len(p_ids), dtype=bool)
    p_matched[mp] = True

    tp_sel = ~r_frame[mr]
    TP = int(tp_sel.sum())
    FN_mask = ~r_matched & ~r_frame
    FN = int(FN_mask.sum())
    up = ~p_matched & ~p_frame  # unmatched, not frame-touching
    eligible = 2 * p_in > p_size
    FP_m = int((up & eligible).sum())
    FP_u = int(up.sum())
    out = {
        "TP": TP, "FP_masked": FP_m, "FP_unmasked": FP_u, "FN": FN,
        "n_pred_total": int(len(p_ids)),
    }
    if counts_only:
        return out

    out["n_void"] = FP_u - FP_m
    out["n_ref_frame_excl"] = int(r_frame.sum())
    out["n_pred_frame_excl"] = int((~p_matched & p_frame).sum())
    tp_r, tp_p, tp_i = mr[tp_sel], mp[tp_sel], mi[tp_sel]
    out["sum_iou_tp"] = float((tp_i / (r_sz[tp_r] + p_size[tp_p] - tp_i)).sum()) if TP else 0.0

    # OS / US over scored parcels (not frame-excluded)
    scored = ~r_frame
    os_num = os_den = us_den = 0
    sum_os_r = sum_us_r = 0.0
    if scored.any():
        best_i = np.zeros(len(r_ids), dtype=np.int64)
        best_p = np.zeros(len(r_ids), dtype=np.int64)
        # ukey is sorted by (r, p); keep first max per r (smallest p index) -> smallest label
        order = np.lexsort((cp, -inter, cr))
        first = np.ones(len(order), dtype=bool)
        first[1:] = cr[order][1:] != cr[order][:-1]
        sel = order[first]
        best_i[cr[sel]] = inter[sel]
        best_p[cr[sel]] = cp[sel]
        os_num = int(best_i[scored].sum())
        os_den = int(r_sz[scored].sum())
        us_den = int(p_size[best_p[scored]].sum())
        # per-parcel (unweighted) sums: 1 - |r∩p*|/|r| and 1 - |r∩p*|/|p*|, in r order
        sum_os_r = float((1.0 - best_i[scored] / r_sz[scored]).sum())
        sum_us_r = float((1.0 - best_i[scored] / p_size[best_p[scored]]).sum())
    out.update(os_num=os_num, os_den=os_den, us_den=us_den, sum_os_r=sum_os_r, sum_us_r=sum_us_r)

    bins = np.searchsorted(SIZE_BIN_EDGES_PX, r_sz, side="right")
    tp_flag = np.zeros(len(r_ids), dtype=bool)
    tp_flag[tp_r] = True
    for b, name in enumerate(SIZE_BIN_NAMES):
        in_b = scored & (bins == b)
        out[f"n_{name}"] = int(in_b.sum())
        out[f"TP_{name}"] = int((in_b & tp_flag).sum())

    B_R, B_P = boundary_raster(R), boundary_raster(P)
    edt_r, edt_p = _edt_to(B_R), _edt_to(B_P)
    dom = ndimage.distance_transform_edt(~extent)
    for d in D_TOL:
        for k, v in _boundary_counts(P, R, extent, d, edt_r, edt_p, B_P, B_R, dom).items():
            out[f"{k}_{d}"] = v
    assert set(out) == set(TUPLE_KEYS), set(out) ^ set(TUPLE_KEYS)
    return out


# ----------------------------------------------------------------------------- build-spec-full 9.2 / 14.2


def _contingency(P, R):
    """Shared contingency of (R != 0, P): r_ids, p_ids, p_size, p_in_extent is added by callers.

    Returns r_ids, r_sz, p_ids, p_size, cr, cp, inter (cr/cp index r_ids/p_ids; sorted by (r, p)).
    """
    p_ids, p_inv = np.unique(P.ravel(), return_inverse=True)
    p_size = np.bincount(p_inv, minlength=len(p_ids))
    r_ids, r_sz = np.unique(R[R != 0], return_counts=True)
    m = R.ravel() != 0
    r_idx = np.searchsorted(r_ids, R.ravel()[m])
    key = r_idx.astype(np.int64) * len(p_ids) + p_inv[m]
    ukey, inter = np.unique(key, return_counts=True)
    return r_ids, r_sz, p_ids, p_inv, p_size, ukey // len(p_ids), ukey % len(p_ids), inter


def _is_multipart(R, r_ids):
    """Per reference ID: more than one 4-connected component."""
    out = np.zeros(len(r_ids), dtype=bool)
    if not len(r_ids):
        return out
    lab = np.searchsorted(r_ids, R) + 1
    lab = np.where(R != 0, lab, 0)
    objs = ndimage.find_objects(lab)
    for k, sl in enumerate(objs):
        if sl is None:
            continue
        crop = lab[sl] == (k + 1)
        out[k] = ndimage.label(crop)[1] > 1
    return out


def object_tables(pred, extent, field_id, *, frame_rule: bool = True) -> tuple[list[dict], list[dict]]:
    """Per-object statuses with the same rules as `score_chip` (masked mode; build-spec-full 14.2).

    Returns (refs, preds). Each ref row: field_id, area_px, size_bin (XS|S|M|L), touches_frame,
    multipart, status (TP|FN|frame), best_pred (label of p*(r), ties to the smallest label),
    iou_best (IoU of r with p*), os_r = 1 - |r∩p*|/|r| and us_r = 1 - |r∩p*|/|p*| (both None when
    the reference is frame-excluded). Each pred row: label, area_px (unclipped), touches_frame,
    status (TP|FP|void|frame), matched_ref (field_id or None), iou (or None), best_for_refs (the
    number of scored references with p* = this segment), under_seg (best_for_refs >= 2).
    """
    R, extent = _reference(extent, field_id)
    if not extent.any():
        raise EmptyReferenceError("extent has no pixel")
    P = np.asarray(pred)
    if P.shape != R.shape:
        raise ValueError(f"pred shape {P.shape} != reference shape {R.shape}")
    r_ids, r_sz, p_ids, p_inv, p_size, cr, cp, inter = _contingency(P, R)
    p_in = np.bincount(p_inv[extent.ravel()], minlength=len(p_ids))
    if frame_rule:
        r_frame = np.isin(r_ids, _frame_labels(R))
        p_frame = np.isin(p_ids, _frame_labels(P))
    else:
        r_frame = np.zeros(len(r_ids), dtype=bool)
        p_frame = np.zeros(len(p_ids), dtype=bool)

    match = 3 * inter > r_sz[cr] + p_size[cp]
    mr, mp, mi = cr[match], cp[match], inter[match]
    assert len(np.unique(mr)) == len(mr) and len(np.unique(mp)) == len(mp), "matching not unique"
    r_match_p = np.full(len(r_ids), -1, dtype=np.int64)
    r_match_p[mr] = mp
    r_match_i = np.zeros(len(r_ids), dtype=np.int64)
    r_match_i[mr] = mi
    p_match_r = np.full(len(p_ids), -1, dtype=np.int64)
    p_match_r[mp] = mr
    p_match_i = np.zeros(len(p_ids), dtype=np.int64)
    p_match_i[mp] = mi

    # p*(r): largest intersection, ties to the smallest label (p index is label-sorted)
    order = np.lexsort((cp, -inter, cr))
    first = np.ones(len(order), dtype=bool)
    first[1:] = cr[order][1:] != cr[order][:-1]
    sel = order[first]
    best_i = np.zeros(len(r_ids), dtype=np.int64)
    best_p = np.zeros(len(r_ids), dtype=np.int64)
    best_i[cr[sel]] = inter[sel]
    best_p[cr[sel]] = cp[sel]

    scored = ~r_frame
    best_for = np.bincount(best_p[scored], minlength=len(p_ids))
    multipart = _is_multipart(R, r_ids)
    bins = np.searchsorted(SIZE_BIN_EDGES_PX, r_sz, side="right")

    refs = []
    for k in range(len(r_ids)):
        if r_frame[k]:
            status = "frame"
        elif r_match_p[k] >= 0:
            status = "TP"
        else:
            status = "FN"
        bp = int(best_p[k])
        refs.append({
            "field_id": int(r_ids[k]),
            "area_px": int(r_sz[k]),
            "size_bin": SIZE_BIN_NAMES[int(bins[k])],
            "touches_frame": bool(r_frame[k]),
            "multipart": bool(multipart[k]),
            "status": status,
            "best_pred": int(p_ids[bp]),
            "iou_best": float(best_i[k] / (r_sz[k] + p_size[bp] - best_i[k])),
            "os_r": None if r_frame[k] else float(1.0 - best_i[k] / r_sz[k]),
            "us_r": None if r_frame[k] else float(1.0 - best_i[k] / p_size[bp]),
        })

    preds = []
    for j in range(len(p_ids)):
        matched = p_match_r[j] >= 0
        if matched:
            k = int(p_match_r[j])
            status = "frame" if r_frame[k] else "TP"
        elif p_frame[j]:
            status = "frame"
        elif 2 * p_in[j] > p_size[j]:
            status = "FP"
        else:
            status = "void"
        preds.append({
            "label": int(p_ids[j]),
            "area_px": int(p_size[j]),
            "touches_frame": bool(p_frame[j]),
            "status": status,
            "matched_ref": int(r_ids[p_match_r[j]]) if matched else None,
            "iou": float(p_match_i[j] / (r_sz[p_match_r[j]] + p_size[j] - p_match_i[j])) if matched else None,
            "best_for_refs": int(best_for[j]),
            "under_seg": bool(best_for[j] >= 2),
        })
    return refs, preds


def score_empty(pred) -> dict[str, int]:
    """S-empty (build-spec-full 9.2.2): an LF chip with an empty mask. Every segment that does not
    touch the frame is an unmasked FP. Returns FP_unmasked_empty and n_pred_empty (all segments)."""
    P = np.asarray(pred)
    p_ids = np.unique(P)
    return {
        "FP_unmasked_empty": int(len(p_ids) - len(np.intersect1d(p_ids, _frame_labels(P)))),
        "n_pred_empty": int(len(p_ids)),
    }


def split_multipart(field_id, extent) -> np.ndarray:
    """Every 4-connected component of each reference ID becomes its own ID (build-spec-full 9.2.4).

    New IDs are sequential from 1: original IDs ascending, components in scipy.ndimage.label raster
    order. Pixels outside the extent (and ID 0) are 0, so `where(extent, out, 0) == out`.
    """
    R, _ = _reference(extent, field_id)
    out = np.zeros(R.shape, dtype=np.int32)
    ids = np.unique(R[R != 0])
    if not len(ids):
        return out
    lab = np.searchsorted(ids, R) + 1
    lab = np.where(R != 0, lab, 0)
    objs = ndimage.find_objects(lab)
    nxt = 1
    for k, sl in enumerate(objs):
        if sl is None:
            continue
        comp, n = ndimage.label(lab[sl] == (k + 1))  # default structure: 4-connected
        region = out[sl]
        region[comp > 0] = comp[comp > 0] + (nxt - 1)
        nxt += n
    return out
