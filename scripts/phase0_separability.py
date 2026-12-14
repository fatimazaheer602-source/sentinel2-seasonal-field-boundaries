#!/usr/bin/env python3
"""Phase 0 Part B: adjacent-parcel separability check (go/no-go gate).

Implements docs/design/phase0-spec.md Part B. Reports numbers; states no interpretation beyond the
fixed rule in B6. Run as:

    .venv/bin/python -I scripts/phase0_separability.py \
        --data-dir <root>/data/raw/ai4boundaries --out-dir <root>/results/phase0 [--spec-sha256 HEX]

Country (FR) and split (val) are constants. Nothing here opens a test-split file.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fieldseg import io as fio  # noqa: E402
from fieldseg import manifest as fman  # noqa: E402

# ----------------------------------------------------------------------------- constants (spec B1-B6)
COUNTRY = "FR"
SPLIT = "val"
CORE_MIN = 20                      # B2
HALF_FRAC = 0.4                    # B4
GROW_STEPS = 2                     # B3
CONTACT_MIN = 5                    # B3
BIN_EDGES = (20, 50, 200)          # B5: small [20,50), medium [50,200), large [200,inf)
BIN_NAMES = ("small", "medium", "large")
MIN_NULL_PER_BIN = 100             # B5 fallback to all-bins tau
TAU_PCT = 95.0
BOOT_B = 2000
BOOT_SEED = 20261201
GAP_NAMES = ("touching", "near")
# B6
MIN_CHIPS_WITH_PAIR = 100
MIN_PAIRS = 500
MIN_NULL_FIELDS = 300
SEP_NOGO = 0.50
SEP_GO = 0.70
SEP_CI_GO = 0.60

DIST_NAMES = (
    ["NDVI6"] + [f"NDVI1_{t}" for t in range(6)] + ["NDVImean", "NDVI6_inf", "REFL24"]
    + [f"REFL4_{t}" for t in range(6)]
)
ND = len(DIST_NAMES)
I_NDVI6, I_NDVI1, I_MEAN, I_INF, I_R24, I_R4 = 0, slice(1, 7), 7, 8, 9, slice(10, 16)
S4 = ndi.generate_binary_structure(2, 1)   # 4-connectivity / cross
S8 = ndi.generate_binary_structure(2, 2)   # 8-connectivity / 3x3

DEFINITIONS = {
    "Sep": "Fraction of qualifying adjacent pairs whose between-field distance b exceeds tau for the pair's size bin; chance floor 0.05 by construction.",
    "tau": "95th percentile (numpy linear) of the within-field distances w over qualifying fields in the same size bin, per distance; all-bins pooled if any bin has < 100 null fields.",
    "w": "Distance D between the mean feature vectors of the first and last 40% (along the principal axis) of a qualifying field's core pixels.",
    "b": "Distance D between the mean vectors of the half of f nearer to g and the half of g nearer to f (each 40% of the core); b_full uses full-core means.",
    "dT": "Sep_NDVI6 minus the best single-date Sep_NDVI1_t (argmax chosen in hindsight).",
    "dShape": "Sep_NDVI6 minus Sep_NDVImean (distance between 6-date mean NDVI values).",
    "AUC": "P(b > w) + 0.5 P(b = w) per size bin, pair-weighted across bins.",
    "R6": "Fraction of qualifying fields with at least one qualifying neighbour whose qualifying pairs are all NDVI6-separable.",
    "bins": "Size bins on core pixels: small [20,50), medium [50,200), large >= 200; a pair's bin is the bin of min(n_f, n_g).",
    "gap_classes": "touching: a pixel of f is 4-adjacent to a pixel of g; near: separated by 1-2 non-field pixels. Adjacent = min(contact(f->g), contact(g->f)) >= 5 after 2-step geodesic growth through background plus one dilation.",
    "core": "Pixels of the field ID with boundary == 0 and valid at all six dates.",
}


# ============================================================================ geometry
def split_halves(rows: np.ndarray, cols: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Positions (into rows/cols) of the first and last floor(0.4 n) pixels along the principal axis."""
    n = len(rows)
    k = int(math.floor(HALF_FRAC * n))
    coords = np.stack([rows, cols], axis=1).astype(np.float64)
    centred = coords - coords.mean(axis=0)
    cov = centred.T @ centred / n
    evals, evecs = np.linalg.eigh(cov)
    l2, l1 = evals[0], evals[1]
    if l1 - l2 <= 1e-9 * l1:
        a = np.array([0.0, 1.0])
    else:
        a = evecs[:, 1].copy()
        nz = np.flatnonzero(np.abs(a) > 1e-12)
        if nz.size and a[nz[0]] < 0:
            a = -a
    p = centred @ a
    order = np.lexsort((cols, rows, p))
    return order[:k], order[n - k:]


def adjacency(field_id: np.ndarray) -> dict[tuple[int, int], tuple[int, str]]:
    """Adjacent ID pairs (f < g) on the full ID raster: {(f, g): (min contact, gap_class)}."""
    fid = np.asarray(field_id)
    ids = np.unique(fid[fid > 0])
    if ids.size == 0:
        return {}
    uniq, inv = np.unique(fid, return_inverse=True)
    lab = inv.reshape(fid.shape)
    if uniq[0] != 0:
        lab = lab + 1  # keep 0 = background
    objs = ndi.find_objects(lab)
    h, w = fid.shape
    contact: dict[tuple[int, int], int] = {}
    for f in ids:
        li = int(np.searchsorted(uniq, f)) + (0 if uniq[0] == 0 else 1)
        sl = objs[li - 1]
        r0, r1 = max(sl[0].start - 4, 0), min(sl[0].stop + 4, h)
        c0, c1 = max(sl[1].start - 4, 0), min(sl[1].stop + 4, w)
        sub = fid[r0:r1, c0:c1]
        x0 = sub == f
        allowed = x0 | (sub == 0)
        x = x0
        for _ in range(GROW_STEPS):
            x = ndi.binary_dilation(x, S8) & allowed
        reach = ndi.binary_dilation(x, S8)
        vals, counts = np.unique(sub[reach], return_counts=True)
        for g, c in zip(vals, counts):
            if g > 0 and g != f:
                contact[(int(f), int(g))] = int(c)
    # 4-adjacent differing-ID pairs (touching)
    touch = set()
    for a, b in ((fid[:-1, :], fid[1:, :]), (fid[:, :-1], fid[:, 1:])):
        m = (a > 0) & (b > 0) & (a != b)
        for u, v in zip(a[m].tolist(), b[m].tolist()):
            touch.add((min(u, v), max(u, v)))
    out = {}
    for (f, g), c in contact.items():
        if f < g and (g, f) in contact:
            cm = min(c, contact[(g, f)])
            if cm >= CONTACT_MIN:
                out[(f, g)] = (cm, "touching" if (f, g) in touch else "near")
    return out


def size_bin(n) -> np.ndarray:
    n = np.asarray(n)
    return np.where(n < BIN_EDGES[1], 0, np.where(n < BIN_EDGES[2], 1, 2))


# ============================================================================ per-chip features
def process_chip_arrays(file_id, ndvi, refl, valid_all, field_id, boundary):
    """Per-field records and adjacent pairs for one chip. All arrays are plain numpy.

    ndvi (6,H,W) float, refl (6,4,H,W) float DN, valid_all (H,W) bool, field_id (H,W) int,
    boundary (H,W) bool. Returns (fields, pairs).
    """
    h, w = field_id.shape
    uniq, inv = np.unique(field_id, return_inverse=True)
    lab = inv.reshape(field_id.shape) + (0 if uniq[0] == 0 else 1)
    objs = ndi.find_objects(lab)
    ids = uniq[uniq > 0]
    fields = []
    for f in ids:
        li = int(np.searchsorted(uniq, f)) + (0 if uniq[0] == 0 else 1)
        sl = objs[li - 1]
        r0, c0 = sl[0].start, sl[1].start
        reg = field_id[sl] == f
        n_pix = int(reg.sum())
        n4 = int(ndi.label(reg, S4)[1])
        comp8, n8 = ndi.label(reg, S8)
        rr, cc = np.nonzero(reg)
        frame = bool((rr + r0 == 0).any() or (rr + r0 == h - 1).any() or (cc + c0 == 0).any() or (cc + c0 == w - 1).any())
        core_ok = ~boundary[sl] & valid_all[sl]
        n_whole = int((reg & core_ok).sum())
        used = reg
        if n8 > 1:
            sizes = np.bincount(comp8.ravel())[1:]
            used = comp8 == (int(np.argmax(sizes)) + 1)
        core = used & core_ok
        n_used = int(core.sum())
        rec = dict(chip=file_id, fid=int(f), n_pix=n_pix, n_whole=n_whole, n_used=n_used, n4=n4, n8=int(n8),
                   frame=frame, feat=None)
        if n_used >= CORE_MIN:
            rows, cols = np.nonzero(core)
            rows, cols = rows + r0, cols + c0
            i1, i2 = split_halves(rows, cols)
            nd = ndvi[:, rows, cols].astype(np.float64)       # (6, n)
            dn = refl[:, :, rows, cols].astype(np.float64)    # (6, 4, n)
            rec["feat"] = dict(
                ndvi_full=nd.mean(1), ndvi_h1=nd[:, i1].mean(1), ndvi_h2=nd[:, i2].mean(1),
                dn_full=dn.mean(2), dn_h1=dn[:, :, i1].mean(2), dn_h2=dn[:, :, i2].mean(2),
                cen_full=np.array([rows.mean(), cols.mean()]),
                cen_h1=np.array([rows[i1].mean(), cols[i1].mean()]),
                cen_h2=np.array([rows[i2].mean(), cols[i2].mean()]),
            )
        fields.append(rec)
    pairs = [dict(chip=file_id, f=f, g=g, contact=c, gap=gp) for (f, g), (c, gp) in adjacency(field_id).items()]
    return fields, pairs


def process_chip(chip, mask):
    valid_all = fio.valid_pixels(chip).all(axis=0)
    return process_chip_arrays(chip.file_id, fio.ndvi(chip), chip.refl, valid_all, mask.field_id, mask.boundary), valid_all


# ============================================================================ tables and distances
def compute_dist(an, bn, az, bz) -> np.ndarray:
    """an,bn (n,6) NDVI means; az,bz (n,6,4) standardised reflectance means -> (n,16)."""
    n = an.shape[0]
    d = an - bn
    out = np.empty((n, ND))
    out[:, 0] = np.linalg.norm(d, axis=1)
    out[:, I_NDVI1] = np.abs(d)
    out[:, I_MEAN] = np.abs(an.mean(1) - bn.mean(1))
    out[:, I_INF] = np.abs(d).max(1)
    dz = az - bz
    out[:, I_R24] = np.linalg.norm(dz.reshape(n, 24), axis=1)
    out[:, I_R4] = np.linalg.norm(dz, axis=2)
    return out


def build_tables(chip_results, med, iqr):
    """chip_results: list of (file_id, fields, pairs). Returns field table F and pair table P (dicts of arrays)."""
    recs, chip_of = [], []
    for ci, (fid_, fields, _) in enumerate(chip_results):
        for r in fields:
            if r["feat"] is not None:
                recs.append(r)
                chip_of.append(ci)
    nF = len(recs)
    key = {(r["chip"], r["fid"]): i for i, r in enumerate(recs)}
    F = dict(
        chip=np.array(chip_of, dtype=int), fid=np.array([r["fid"] for r in recs]),
        n_used=np.array([r["n_used"] for r in recs]), n_whole=np.array([r["n_whole"] for r in recs]),
        n8=np.array([r["n8"] for r in recs]), frame=np.array([r["frame"] for r in recs], dtype=bool),
    )
    st = lambda name: np.array([r["feat"][name] for r in recs])
    nd = {k: st(f"ndvi_{k}") for k in ("full", "h1", "h2")}
    zs = {k: (st(f"dn_{k}") - med) / iqr for k in ("full", "h1", "h2")}
    cen = {k: st(f"cen_{k}") for k in ("full", "h1", "h2")}
    F["w"] = compute_dist(nd["h1"], nd["h2"], zs["h1"], zs["h2"]) if nF else np.zeros((0, ND))
    F["cen_sep_within"] = np.linalg.norm(cen["h1"] - cen["h2"], axis=1) if nF else np.zeros(0)
    F["bin"] = size_bin(F["n_used"])
    # pairs (only those where both fields have features)
    pc, pf, pg, ct, gp = [], [], [], [], []
    for ci, (fid_, _, pairs) in enumerate(chip_results):
        for p in pairs:
            a, b = key.get((p["chip"], p["f"])), key.get((p["chip"], p["g"]))
            if a is not None and b is not None:
                pc.append(ci); pf.append(a); pg.append(b); ct.append(p["contact"]); gp.append(0 if p["gap"] == "touching" else 1)
    pf, pg = np.array(pf, dtype=int), np.array(pg, dtype=int)
    P = dict(chip=np.array(pc, dtype=int), f=pf, g=pg, contact=np.array(ct, dtype=int), gap=np.array(gp, dtype=int))
    if len(pf):
        def pick(f_idx, g_idx):
            d1 = np.linalg.norm(cen["h1"][f_idx] - cen["full"][g_idx], axis=1)
            d2 = np.linalg.norm(cen["h2"][f_idx] - cen["full"][g_idx], axis=1)
            use1 = d1 <= d2                                     # ties go to H1
            sel = lambda a: np.where(use1.reshape((-1,) + (1,) * (a["h1"].ndim - 1)), a["h1"][f_idx], a["h2"][f_idx])
            return sel(nd), sel(zs), sel(cen)
        fn, fz, fc = pick(pf, pg)
        gn, gz, gc = pick(pg, pf)
        P["b"] = compute_dist(fn, gn, fz, gz)
        P["bfull"] = compute_dist(nd["full"][pf], nd["full"][pg], zs["full"][pf], zs["full"][pg])
        P["cen_sep_between"] = np.linalg.norm(fc - gc, axis=1)
    else:
        P["b"] = P["bfull"] = np.zeros((0, ND)); P["cen_sep_between"] = np.zeros(0)
    P["nmin"] = np.minimum(F["n_used"][pf], F["n_used"][pg]) if len(pf) else np.zeros(0, dtype=int)
    P["bin"] = size_bin(P["nmin"])
    P["frame"] = (F["frame"][pf] | F["frame"][pg]) if len(pf) else np.zeros(0, dtype=bool)
    return F, P


def variant(F, P, qual):
    """Restrict tables to qualifying fields/pairs and build the structure used by stats()."""
    fsel = np.flatnonzero(qual)
    remap = -np.ones(len(qual), dtype=int)
    remap[fsel] = np.arange(len(fsel))
    psel = np.flatnonzero(qual[P["f"]] & qual[P["g"]]) if len(P["f"]) else np.zeros(0, dtype=int)
    V = dict(
        f_chip=F["chip"][fsel], f_bin=F["bin"][fsel], w=F["w"][fsel], f_frame=F["frame"][fsel],
        f_orig=fsel, p_orig=psel,
        p_chip=P["chip"][psel], p_f=remap[P["f"][psel]], p_g=remap[P["g"][psel]], p_bin=P["bin"][psel],
        p_gap=P["gap"][psel], p_frame=P["frame"][psel], b=P["b"][psel], bfull=P["bfull"][psel],
    )
    V["groups"] = {"all": np.ones(len(psel), dtype=bool)}
    for k, nm in enumerate(BIN_NAMES):
        V["groups"][f"bin={nm}"] = V["p_bin"] == k
    for k, nm in enumerate(GAP_NAMES):
        V["groups"][f"gap={nm}"] = V["p_gap"] == k
    V["groups"]["frame=yes"] = V["p_frame"]
    V["groups"]["frame=no"] = ~V["p_frame"]
    counts = np.bincount(V["f_bin"], minlength=3)
    V["fallback_all"] = bool((counts < MIN_NULL_PER_BIN).any())
    V["null_counts"] = counts.tolist()
    return V


# ============================================================================ statistics
def _auc(bv, wv):
    nb, nw = len(bv), len(wv)
    if nb == 0 or nw == 0:
        return float("nan")
    r = rankdata(np.concatenate([bv, wv]))
    return float((r[:nb].sum() - nb * (nb + 1) / 2) / (nb * nw))


def stats(V, mult, groups=True, bkeys=("b",), want_auc=False, want_r6=True):
    """All statistics for one (re)sample. mult[c] = times chip c is drawn (ones for the point estimate)."""
    nF, nP = len(V["f_chip"]), len(V["p_chip"])
    wF = mult[V["f_chip"]]
    rep = np.repeat(np.arange(nF), wF)
    Wr, fb = V["w"][rep], V["f_bin"][rep]
    tau = np.full((ND, 3), np.nan)
    if len(Wr):
        if V["fallback_all"]:
            tau[:] = np.percentile(Wr, TAU_PCT, axis=0, method="linear")[:, None]
        else:
            for k in range(3):
                s = fb == k
                if s.any():
                    tau[:, k] = np.percentile(Wr[s], TAU_PCT, axis=0, method="linear")
    wP = mult[V["p_chip"]].astype(float)
    tauP = tau[:, V["p_bin"]].T if nP else np.zeros((0, ND))
    ok = ~np.isnan(tauP)
    res = {}
    gdict = V["groups"] if groups else {"all": V["groups"]["all"]}
    seps = {}
    for bk in bkeys:
        pref = "Sep" if bk == "b" else "SepFull"
        sep = np.where(ok, (V[bk] > tauP).astype(float), 0.0)
        seps[bk] = sep
        for g, gm in gdict.items():
            wt = (wP * gm)[:, None] * ok
            den = wt.sum(0)
            S = np.where(den > 0, (wt * sep).sum(0) / np.where(den > 0, den, 1.0), np.nan)
            for j, nm in enumerate(DIST_NAMES):
                res[f"{pref}/{g}/{nm}"] = float(S[j])
            s1 = S[I_NDVI1]
            if np.isnan(s1).all():
                best, arg = np.nan, -1
            else:
                best, arg = float(np.nanmax(s1)), int(np.nanargmax(s1))
            res[f"{pref}/{g}/NDVI1best"] = best
            res[f"{pref}/{g}/NDVI1best_t"] = float(arg)
            res[f"{pref}/{g}/dT"] = float(S[0] - best)
            res[f"{pref}/{g}/dShape"] = float(S[0] - S[I_MEAN])
            r4 = S[I_R4]
            res[f"{pref}/{g}/REFL4best"] = float("nan") if np.isnan(r4).all() else float(np.nanmax(r4))
    if want_r6 and "b" in bkeys:
        sp = seps["b"][:, 0] * ok[:, 0]
        npf = np.bincount(V["p_f"], minlength=nF) + np.bincount(V["p_g"], minlength=nF)
        nsf = np.bincount(V["p_f"], weights=sp, minlength=nF) + np.bincount(V["p_g"], weights=sp, minlength=nF)
        flag = (npf > 0) & (nsf == npf)
        den = wF.sum()
        res["R6"] = float((wF * flag).sum() / den) if den > 0 else float("nan")
        has = npf > 0
        den2 = (wF * has).sum()
        res["R6_among_fields_with_pairs"] = float((wF * flag).sum() / den2) if den2 > 0 else float("nan")
    if want_auc:
        rp = np.repeat(np.arange(nP), wP.astype(int))
        Br, pb = V["b"][rp], V["p_bin"][rp]
        for j, nm in enumerate(DIST_NAMES):
            num = den = 0.0
            for k in range(3):
                bsel, wsel = Br[pb == k, j], Wr[fb == k, j]
                a = _auc(bsel, wsel)
                if not np.isnan(a):
                    num += a * len(bsel); den += len(bsel)
            res[f"AUC/{nm}"] = num / den if den > 0 else float("nan")
    return res, tau


def group_counts(V):
    out = {}
    for g, gm in V["groups"].items():
        out[g] = dict(n_pairs=int(gm.sum()), n_chips=int(np.unique(V["p_chip"][gm]).size))
    return out


def bootstrap(variants, n_chips, B, seed, **kw):
    """Chip-cluster bootstrap. variants: {name: (V, stats kwargs)}. Same draws for every variant."""
    rng = np.random.default_rng(seed)
    store = {nm: {} for nm in variants}
    for _ in range(B):
        draw = rng.integers(0, n_chips, n_chips)
        mult = np.bincount(draw, minlength=n_chips)
        for nm, (V, skw) in variants.items():
            res, _ = stats(V, mult, **skw)
            d = store[nm]
            for k, v in res.items():
                d.setdefault(k, []).append(v)
    return {nm: {k: np.array(v) for k, v in d.items()} for nm, d in store.items()}


def ci(arr):
    fin = arr[np.isfinite(arr)]
    if fin.size == 0:
        return float("nan"), float("nan")
    return float(np.percentile(fin, 2.5)), float(np.percentile(fin, 97.5))


# ============================================================================ verdict (B6)
def evaluable(n_chips_with_pair, n_pairs, n_null):
    return n_chips_with_pair >= MIN_CHIPS_WITH_PAIR and n_pairs >= MIN_PAIRS and n_null >= MIN_NULL_FIELDS


def category(sep, sep_lo, dT_lo, dS_lo, robust=True):
    """Steps 1-3 of B6. Returns (outcome, rule_checks, caveats)."""
    checks = {
        "sep_point_ge_0.70": bool(sep >= SEP_GO),
        "sep_ci_low_ge_0.60": bool(sep_lo >= SEP_CI_GO),
        "dT_ci_low_gt_0": bool(dT_lo > 0),
        "dShape_ci_low_gt_0": bool(dS_lo > 0),
        "robust": bool(robust),
    }
    if not sep >= SEP_NOGO:
        return "NO-GO", checks, []
    if all(checks.values()):
        return "GO", checks, []
    caveats = []
    if not (checks["sep_point_ge_0.70"] and checks["sep_ci_low_ge_0.60"]):
        caveats.append("C1 weak-premise")
    if not checks["dT_ci_low_gt_0"]:
        caveats.append("C2 no-time-gain")
    if not checks["dShape_ci_low_gt_0"]:
        caveats.append("C3 averaging-only")
    if not checks["robust"]:
        caveats.append("C4 not-robust")
    return "GO-WITH-CAVEATS", checks, caveats


def summary_for(point, boot, g="all"):
    """Pull Sep, dT, dShape point + CI-lows out of stats results."""
    p = lambda k: point[f"Sep/{g}/{k}"]
    lo = lambda k: ci(boot[f"Sep/{g}/{k}"])[0]
    return p("NDVI6"), lo("NDVI6"), lo("dT"), lo("dShape")


# ============================================================================ I/O helpers
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not math.isfinite(float(o)) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def free_path(out_dir: Path, stem: str, ext: str, suffix: str) -> Path:
    return out_dir / f"{stem}{suffix}{ext}"


def pick_suffix(out_dir: Path, stems_exts) -> str:
    k = 1
    while True:
        sfx = "" if k == 1 else f"_v{k}"
        if not any((out_dir / f"{s}{sfx}{e}").exists() for s, e in stems_exts):
            return sfx
        k += 1


def entry(point, boot, key, n):
    lo, hi = ci(boot[key]) if boot is not None else (float("nan"), float("nan"))
    return dict(point=point[key], ci_low=lo, ci_high=hi, **n)


# ============================================================================ main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", required=True, type=Path, help="<root>/data/raw/ai4boundaries")
    ap.add_argument("--out-dir", required=True, type=Path, help="<root>/results/phase0")
    ap.add_argument("--fig-dir", type=Path, default=None, help="default: <out-dir>/../figures")
    ap.add_argument("--spec-sha256", default=None, help="if given, must equal the sha256 of the spec")
    ap.add_argument("--waive-preflight", nargs="*", default=[], metavar="FILE_ID",
                    help="exclude these chips despite a mask-guard failure; allowed only if the mask has < 2*20 extent "
                         "pixels (cannot hold two qualifying fields, so the exclusion cannot change any statistic)")
    ap.add_argument("--limit-chips", type=int, default=None, help="smoke test only: first N chips")
    ap.add_argument("--bootstrap-b", type=int, default=BOOT_B)
    args = ap.parse_args(argv)

    data_dir, out_dir = args.data_dir.resolve(), args.out_dir.resolve()
    fig_dir = (args.fig_dir or out_dir.parent / "figures").resolve()
    spec_path = ROOT / "docs" / "design" / "phase0-spec.md"
    spec_sha = sha256_file(spec_path)
    if args.spec_sha256 is not None and args.spec_sha256.lower() != spec_sha:
        print(f"REFUSED: spec sha256 {spec_sha} != --spec-sha256 {args.spec_sha256}", file=sys.stderr)
        return 2
    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    records = fman.load_manifest(data_dir / fman.MANIFEST_FILENAME)
    sel = fman.select(records, country=COUNTRY, split=SPLIT, limit=args.limit_chips)
    assert all(r.split == SPLIT and r.country == COUNTRY for r in sel)
    n_listed = len(sel)
    img = lambda r: data_dir / "images" / COUNTRY / f"{r.file_id}_S2_10m_256.nc"
    msk = lambda r: data_dir / "masks" / COUNTRY / f"{r.file_id}_S2label_10m_256.tif"
    present = [r for r in sel if img(r).exists() and msk(r).exists()]
    missing = [r.file_id for r in sel if r not in present]

    # ---- preflight (A3): mask guards + alignment on every chip, before any statistic
    pre, pre_fail = [], []
    chips_ok = []
    chip_load_failed = []
    empty_ids = []
    for r in present:
        row = dict(file_id=r.file_id, mask="pass", alignment="pass", empty=False, code=None, warnings=[])
        try:
            m = fio.load_mask(msk(r))
            row["empty"] = fio.is_empty(m)
            row["warnings"] = list(m.warnings)
        except fio.MaskIntegrityError as e:
            row.update(mask="FAIL", code=e.code, detail=str(e)); pre_fail.append(r.file_id); pre.append(row); continue
        try:
            c = fio.load_chip(img(r))
        except Exception as e:  # chip integrity problem: excluded and counted, not a mask failure
            row.update(alignment="not-run", chip_load="FAIL", detail=f"{type(e).__name__}: {e}")
            chip_load_failed.append(r.file_id); pre.append(row); continue
        try:
            fio.check_alignment(c, m)
        except fio.AlignmentError as e:
            row.update(alignment="FAIL", detail=str(e))
            if not row["empty"]:
                pre_fail.append(r.file_id)
        pre.append(row)
        if row["empty"]:
            empty_ids.append(r.file_id)
        else:
            chips_ok.append(r)
    waived = {}
    for fid_ in list(pre_fail):
        if fid_ in args.waive_preflight:
            import tifffile
            n_ext = int((tifffile.imread(str(msk(next(r for r in present if r.file_id == fid_))))[..., 0] == 1).sum())
            if n_ext < 2 * CORE_MIN:
                waived[fid_] = dict(extent_pixels=n_ext, reason="fewer than 2*CORE_MIN extent pixels: cannot contribute a qualifying pair")
                pre_fail.remove(fid_)
    chips_ok = [r for r in chips_ok if r.file_id not in waived]   # a waived chip is excluded, not merely tolerated
    pre_sfx = pick_suffix(out_dir, [("mask_preflight", ".json")])
    pre_path = out_dir / f"mask_preflight{pre_sfx}.json"
    pre_path.write_text(json.dumps(clean(dict(
        n_checked=len(pre), n_empty=len(empty_ids), n_failed_nonempty=len(pre_fail), failed_file_ids=pre_fail, waived=waived,
        guards="load_mask M1-M7 (M7 warning only), check_alignment; chip load errors listed in chip_load_failed",
        chip_load_failed=chip_load_failed, per_chip=pre)), indent=1))
    print(f"preflight: checked={len(pre)} empty={len(empty_ids)} failed_nonempty={len(pre_fail)} chip_load_failed={len(chip_load_failed)}")
    if pre_fail:
        print("STOP: mask guard failures, no statistic computed:", pre_fail, file=sys.stderr)
        return 4

    # ---- per-chip features (no distance computed here)
    chip_results, pool = [], [[] for _ in range(4)]
    for i, r in enumerate(chips_ok):
        chip, mask = fio.load_chip(img(r)), fio.load_mask(msk(r))
        (fields, pairs), _ = process_chip(chip, mask)
        chip_results.append((r.file_id, fields, pairs))
        vp = fio.valid_pixels(chip)
        for b in range(4):
            pool[b].append(chip.refl[:, b][vp])
        if (i + 1) % 50 == 0:
            print(f"  features {i + 1}/{len(chips_ok)}", flush=True)
    med = np.empty(4); iqr = np.empty(4)
    for b in range(4):
        v = np.concatenate(pool[b]); pool[b] = None
        q1, q2, q3 = np.percentile(v, [25, 50, 75])
        med[b], iqr[b] = q2, q3 - q1
    del pool
    used_ids = [c[0] for c in chip_results]
    n_used = len(used_ids)

    # ---- qc counts and evaluability (counts only)
    all_fields = [r for _, fl, _ in chip_results for r in fl]
    nfld = len(all_fields)
    tot_pix = sum(r["n_pix"] for r in all_fields)
    dropped = [r for r in all_fields if r["n_whole"] < CORE_MIN]
    multi8 = [r for r in all_fields if r["n8"] > 1]
    multi4 = [r for r in all_fields if r["n4"] > 1]
    qual_rec = [r for r in all_fields if r["n8"] == 1 and r["n_whole"] >= CORE_MIN]
    qkeys = {(r["chip"], r["fid"]) for r in qual_rec}
    all_pairs = [p for _, _, ps in chip_results for p in ps]
    kept_pairs = [p for p in all_pairs if (p["chip"], p["f"]) in qkeys and (p["chip"], p["g"]) in qkeys]
    cnt = lambda ps, gname: sum(1 for p in ps if p["gap"] == gname)
    deg_all = 2 * len(all_pairs) / nfld if nfld else float("nan")
    degq = {}
    for p in kept_pairs:
        for k in ((p["chip"], p["f"]), (p["chip"], p["g"])):
            degq[k] = degq.get(k, 0) + 1
    qc = dict(
        n_fields=nfld, n_multipart_8conn=len(multi8), share_multipart_8conn=len(multi8) / nfld if nfld else None,
        n_multipart_4conn=len(multi4), share_multipart_4conn=len(multi4) / nfld if nfld else None,
        n_frame_touching=sum(r["frame"] for r in all_fields), share_frame_touching=sum(r["frame"] for r in all_fields) / nfld if nfld else None,
        core_floor_20=dict(n_fields_dropped=len(dropped), share_fields_dropped=len(dropped) / nfld if nfld else None,
                           share_extent_area_dropped=sum(r["n_pix"] for r in dropped) / tot_pix if tot_pix else None,
                           note="core = boundary==0 and valid at all six dates, whole ID"),
        n_qualifying_fields=len(qual_rec),
        n_pairs_before_qualification=dict(total=len(all_pairs), touching=cnt(all_pairs, "touching"), near=cnt(all_pairs, "near")),
        n_pairs_after_qualification=dict(total=len(kept_pairs), touching=cnt(kept_pairs, "touching"), near=cnt(kept_pairs, "near")),
        mean_neighbour_degree_all_ids=deg_all,
        mean_neighbour_degree_qualifying_fields_in_qualifying_pairs=float(np.mean(list(degq.values()))) if degq else None,
        mean_neighbour_degree_all_qualifying_fields=2 * len(kept_pairs) / len(qual_rec) if qual_rec else None,
    )
    chips_with_pair = len({p["chip"] for p in kept_pairs})
    sample = dict(n_listed=n_listed, n_present_on_disk=len(present), n_missing_download=len(missing), missing_file_ids=missing,
                  n_chip_load_failed=len(chip_load_failed), chip_load_failed=chip_load_failed,
                  n_empty=len(empty_ids), n_preflight_waived=len(waived), preflight_waived=waived, n_used=n_used, used_file_ids=used_ids,
                  n_chips_with_qualifying_pair=chips_with_pair, n_qualifying_pairs=len(kept_pairs),
                  n_qualifying_null_fields=len(qual_rec),
                  reflectance_standardisation=dict(median_per_band_DN=med.tolist(), iqr_per_band_DN=iqr.tolist(), bands=list(fio.BANDS),
                                                   pool="all valid pixels, all six dates, all used chips"))
    sfx = pick_suffix(out_dir, [("separability", ".json"), ("separability_pairs", ".csv"), ("separability_fields", ".csv")])
    protocol = dict(
        spec_path=str(spec_path), spec_sha256=spec_sha, spec_sha256_verified_against_argument=args.spec_sha256 is not None,
        script_sha256=sha256_file(Path(__file__).resolve()), run_utc=_dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        interpreter=sys.executable, python=sys.version.split()[0], numpy=np.__version__,
        scipy=__import__("scipy").__version__, country=COUNTRY, split=SPLIT, limit_chips=args.limit_chips)
    json_path = out_dir / f"separability{sfx}.json"
    ok0 = evaluable(chips_with_pair, len(kept_pairs), len(qual_rec))
    if not ok0:
        json_path.write_text(json.dumps(clean(dict(protocol=protocol, sample=sample, qc=qc, definitions=DEFINITIONS,
                             verdict=dict(outcome="INCONCLUSIVE", rule_checks={"evaluable": False}, caveats=[], robust=None))), indent=1))
        print("INCONCLUSIVE (step 0). Wrote", json_path)
        return 0

    # ---- distances, variants, point estimates
    F, P = build_tables(chip_results, med, iqr)
    qc["median_centroid_sep_within_px"] = float(np.median(F["cen_sep_within"][(F["n8"] == 1) & (F["n_whole"] >= CORE_MIN)]))
    q_prim = (F["n8"] == 1) & (F["n_whole"] >= CORE_MIN)
    V1 = variant(F, P, q_prim)
    qc["median_centroid_sep_between_px"] = float(np.median(P["cen_sep_between"][np.isin(np.arange(len(P["f"])), V1["p_orig"])]))
    qc["null_fields_per_bin"] = dict(zip(BIN_NAMES, V1["null_counts"]))
    qc["tau_fallback_all_bins"] = V1["fallback_all"]
    V_r1 = variant(F, P, np.ones(len(F["chip"]), dtype=bool))      # n_used >= 20 by construction
    V_r2 = variant(F, P, q_prim & ~F["frame"])
    ones = np.ones(n_used, dtype=int)
    point, tau = stats(V1, ones, want_auc=True)
    pt_r1, _ = stats(V_r1, ones, groups=False)
    pt_r2, _ = stats(V_r2, ones, groups=False)
    pt_r3, _ = stats(V1, ones, groups=False, bkeys=("bfull",), want_r6=False)
    print(f"point: Sep_NDVI6={point['Sep/all/NDVI6']:.4f} pairs={len(V1['p_chip'])} fields={len(V1['f_chip'])}", flush=True)

    boot = bootstrap({
        "primary": (V1, dict(want_auc=True)),
        "row1": (V_r1, dict(groups=False, want_r6=False)),
        "row2": (V_r2, dict(groups=False, want_r6=False)),
        "row3": (V1, dict(groups=False, bkeys=("bfull",), want_r6=False)),
    }, n_used, args.bootstrap_b, BOOT_SEED)
    bp = boot["primary"]

    # ---- verdict
    def cat_of(pt, bt, robust=True, prefix="Sep"):
        s = pt[f"{prefix}/all/NDVI6"]
        return category(s, ci(bt[f"{prefix}/all/NDVI6"])[0], ci(bt[f"{prefix}/all/dT"])[0], ci(bt[f"{prefix}/all/dShape"])[0], robust)
    prim_cat = cat_of(point, bp, robust=True)[0]
    sens_cats = {"row1_multipart_largest_component": cat_of(pt_r1, boot["row1"])[0],
                 "row2_frame_touching_excluded": cat_of(pt_r2, boot["row2"])[0]}
    prim_noRobust = category(point["Sep/all/NDVI6"], ci(bp["Sep/all/NDVI6"])[0], ci(bp["Sep/all/dT"])[0], ci(bp["Sep/all/dShape"])[0], True)[0]
    robust = all(c == prim_noRobust for c in sens_cats.values())
    outcome, checks, caveats = cat_of(point, bp, robust=robust)
    verdict = dict(outcome=outcome, rule_checks=checks, caveats=caveats, robust=robust,
                   category_primary_ignoring_robust=prim_noRobust, sensitivity_categories=sens_cats)

    # ---- assemble JSON
    gc = group_counts(V1)
    n_of = lambda g: dict(n_pairs=gc[g]["n_pairs"], n_chips=gc[g]["n_chips"])
    def four(g, tag):
        d = {}
        for nm, key in (("Sep_NDVI6", f"Sep/{g}/NDVI6"), ("Sep_NDVI1best", f"Sep/{g}/NDVI1best"), ("dT", f"Sep/{g}/dT"),
                        ("dShape", f"Sep/{g}/dShape"), ("Sep_NDVImean", f"Sep/{g}/NDVImean"), ("Sep_REFL24", f"Sep/{g}/REFL24")):
            d[nm] = entry(point, bp, key, n_of(g))
        d["NDVI1best_argmax_date_index_point"] = int(point[f"Sep/{g}/NDVI1best_t"])
        return d
    primary = dict(
        Sep=entry(point, bp, "Sep/all/NDVI6", n_of("all")),
        Sep_1best=dict(**entry(point, bp, "Sep/all/NDVI1best", n_of("all")), argmax_date_index=int(point["Sep/all/NDVI1best_t"]),
                       argmax_date=str(fio.DATES[int(point["Sep/all/NDVI1best_t"])])),
        dT=entry(point, bp, "Sep/all/dT", n_of("all")), dShape=entry(point, bp, "Sep/all/dShape", n_of("all")),
        AUC_NDVI6=entry(point, bp, "AUC/NDVI6", n_of("all")),
        R6=entry(point, bp, "R6", dict(n_fields=len(V1["f_chip"]), n_chips=n_used)),
        R6_among_fields_with_a_pair=entry(point, bp, "R6_among_fields_with_pairs", dict(n_fields=len(V1["f_chip"]), n_chips=n_used)))
    per_date = {}
    for j, nm in enumerate(DIST_NAMES):
        per_date[nm] = entry(point, bp, f"Sep/all/{nm}", n_of("all"))
    n_nan = {nm: int(np.isnan(bp[f"Sep/bin={nm}/NDVI6"]).sum()) for nm in BIN_NAMES}
    secondary = dict(
        AUC_by_distance={nm: entry(point, bp, f"AUC/{nm}", n_of("all")) for nm in DIST_NAMES},
        Sep_REFL24=per_date["REFL24"], Sep_REFL4best=entry(point, bp, "Sep/all/REFL4best", n_of("all")),
        Sep_NDVI6_inf=per_date["NDVI6_inf"],
        Sep_using_b_full_NDVI6=entry(pt_r3, boot["row3"], "SepFull/all/NDVI6", n_of("all")))
    def sens(pt, bt, V, name, prefix="Sep"):
        g = group_counts(V)["all"]
        d = {k: entry(pt, bt, f"{prefix}/all/{k}", g) for k in ("NDVI6", "NDVI1best", "dT", "dShape", "NDVImean")}
        d["n_qualifying_fields"] = len(V["f_chip"])
        return d
    sensitivity = dict(
        row1_multipart_largest_component=dict(**sens(pt_r1, boot["row1"], V_r1, "row1"), category=sens_cats["row1_multipart_largest_component"]),
        row2_frame_touching_excluded=dict(**sens(pt_r2, boot["row2"], V_r2, "row2"), category=sens_cats["row2_frame_touching_excluded"]),
        row3_b_full=dict(**sens(pt_r3, boot["row3"], V1, "row3", prefix="SepFull"), note="not in robust; full-core between-means vs half-mean null"))
    thresholds = {nm: {**{BIN_NAMES[k]: float(tau[j, k]) for k in range(3)}} for j, nm in enumerate(DIST_NAMES)}
    result = dict(
        protocol=protocol, sample=sample, qc=qc, definitions=DEFINITIONS,
        thresholds_used=dict(tau=thresholds, percentile=TAU_PCT, fallback_all_bins=V1["fallback_all"],
                             null_fields_per_bin=dict(zip(BIN_NAMES, V1["null_counts"]))),
        primary=primary, per_date=per_date,
        by_size_bin={nm: four(f"bin={nm}", nm) for nm in BIN_NAMES},
        by_gap_class={nm: four(f"gap={nm}", nm) for nm in GAP_NAMES},
        by_frame={"frame_touching_pair": four("frame=yes", "y"), "not_frame_touching_pair": four("frame=no", "n"),
                  "note": "pair is frame-touching if either field touches the chip frame"},
        secondary=secondary, sensitivity=sensitivity,
        bootstrap=dict(B=args.bootstrap_b, seed=BOOT_SEED, method="chip cluster, percentile", n_chips_resampled=n_used,
                       n_nan_replicates_per_bin=n_nan),
        verdict=verdict)
    json_path.write_text(json.dumps(clean(result), indent=1))
    write_csvs(out_dir, sfx, F, P, V1, V_r1, chip_results)
    make_figures(fig_dir, sfx, result, point, bp, V1, F, P, chip_results, tau, data_dir, msk, sel)
    print("outcome:", verdict["outcome"], "| wrote", json_path)
    return 0


def write_csvs(out_dir, sfx, F, P, V1, V_r1, chip_results):
    import csv
    ids = [c[0] for c in chip_results]
    qprim = np.zeros(len(F["chip"]), dtype=bool); qprim[V1["f_orig"]] = True
    qpair = np.zeros(len(P["f"]), dtype=bool); qpair[V1["p_orig"]] = True
    with open(out_dir / f"separability_fields{sfx}.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["chip", "fid", "n_core_used", "n_core_whole_id", "bin", "multipart_8conn", "frame", "qualifies_primary"] + [f"w_{d}" for d in DIST_NAMES])
        for i in range(len(F["chip"])):
            wr.writerow([ids[F["chip"][i]], F["fid"][i], F["n_used"][i], F["n_whole"][i], BIN_NAMES[F["bin"][i]], int(F["n8"][i] > 1),
                         int(F["frame"][i]), int(qprim[i])] + [f"{x:.6g}" for x in F["w"][i]])
    with open(out_dir / f"separability_pairs{sfx}.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["chip", "f", "g", "n_f", "n_g", "gap_class", "contact", "bin", "qualifies_primary"] + [f"b_{d}" for d in DIST_NAMES] + [f"bfull_{d}" for d in DIST_NAMES])
        for i in range(len(P["f"])):
            f, g = P["f"][i], P["g"][i]
            wr.writerow([ids[P["chip"][i]], F["fid"][f], F["fid"][g], F["n_used"][f], F["n_used"][g], GAP_NAMES[P["gap"][i]], P["contact"][i],
                         BIN_NAMES[P["bin"][i]], int(qpair[i])] + [f"{x:.6g}" for x in P["b"][i]] + [f"{x:.6g}" for x in P["bfull"][i]])


CAPTION = "France validation split, reference field IDs used as an oracle; not a pipeline result"


def make_figures(fig_dir, sfx, result, point, bp, V1, F, P, chip_results, tau, data_dir, msk, sel):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    C = dict(b="#0072B2", w="#D55E00", g="#009E73")
    # 1. ECDFs
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.6), sharey=True)
    for k, nm in enumerate(BIN_NAMES):
        ax = axs[k]
        for arr, lab, col in ((V1["b"][V1["p_bin"] == k, 0], "between (b)", C["b"]), (V1["w"][V1["f_bin"] == k, 0], "within (w)", C["w"])):
            if len(arr):
                x = np.sort(arr); ax.step(x, np.arange(1, len(x) + 1) / len(x), where="post", color=col, label=f"{lab}, n={len(x)}")
        ax.axvline(tau[0, k], color="k", ls="--", lw=1, label=f"tau = {tau[0, k]:.3f}")
        ax.set_title(f"{nm}"); ax.set_xlabel("NDVI6 distance"); ax.legend(frameon=False, fontsize=7)
    axs[0].set_ylabel("ECDF")
    fig.suptitle("NDVI6: between-field vs within-field distance by size bin"); fig.text(0.5, 0.005, CAPTION, ha="center", fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95)); fig.savefig(fig_dir / f"phase0-sep-distributions{sfx}.png", dpi=150); plt.close(fig)
    # 2. time
    labels = [str(d)[5:7] + "/" + str(d)[:4] for d in fio.DATES]
    names = [f"NDVI1_{t}" for t in range(6)] + ["NDVImean", "NDVI6", "REFL24"]
    xl = [f"NDVI\n{l}" for l in labels] + ["NDVI\nmean", "NDVI\n6 dates", "REFL24\n6 dates"]
    pts = [result["per_date"][n] for n in names]
    fig, ax = plt.subplots(figsize=(9, 4))
    y = np.array([p["point"] for p in pts]); lo = y - np.array([p["ci_low"] for p in pts]); hi = np.array([p["ci_high"] for p in pts]) - y
    cols = [C["w"]] * 6 + ["#999999", C["b"], C["g"]]
    ax.bar(range(9), y, color=cols, alpha=0.85); ax.errorbar(range(9), y, yerr=[lo, hi], fmt="none", ecolor="k", capsize=3)
    ax.axhline(0.05, color="k", ls=":", lw=1); ax.text(8.45, 0.06, "chance 0.05", ha="right", fontsize=7)
    ax.set_xticks(range(9)); ax.set_xticklabels(xl, fontsize=7); ax.set_ylabel("Sep (95% chip-cluster CI)"); ax.set_ylim(0, 1)
    ax.set_title(f"Separable fraction, {result['primary']['Sep']['n_pairs']} pairs / {result['sample']['n_used']} chips")
    fig.text(0.5, 0.005, CAPTION, ha="center", fontsize=7); fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(fig_dir / f"phase0-sep-time{sfx}.png", dpi=150); plt.close(fig)
    # 3. size
    fig, ax = plt.subplots(figsize=(7, 4))
    for off, key, col, lab in ((-0.18, "Sep_NDVI6", C["b"], "NDVI6"), (0.18, "Sep_NDVI1best", C["w"], "best single date")):
        e = [result["by_size_bin"][n][key] for n in BIN_NAMES]
        y = np.array([x["point"] if x["point"] is not None else np.nan for x in e])
        lo = y - np.array([x["ci_low"] if x["ci_low"] is not None else np.nan for x in e])
        hi = np.array([x["ci_high"] if x["ci_high"] is not None else np.nan for x in e]) - y
        ax.bar(np.arange(3) + off, y, 0.34, color=col, alpha=0.85, label=lab); ax.errorbar(np.arange(3) + off, y, yerr=[lo, hi], fmt="none", ecolor="k", capsize=3)
    for k, n in enumerate(BIN_NAMES):
        ax.text(k, 1.02, f"n pairs = {result['by_size_bin'][n]['Sep_NDVI6']['n_pairs']}", ha="center", fontsize=8)
    ax.set_xticks(range(3)); ax.set_xticklabels(["small [20,50)", "medium [50,200)", "large >=200"]); ax.set_ylim(0, 1.1)
    ax.set_ylabel("Sep (95% chip-cluster CI)"); ax.legend(frameon=False, loc="lower right"); ax.axhline(0.05, color="k", ls=":", lw=1)
    fig.text(0.5, 0.005, CAPTION, ha="center", fontsize=7); fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(fig_dir / f"phase0-sep-size{sfx}.png", dpi=150); plt.close(fig)
    # 4. example chip: median count of qualifying pairs (lower median; first in CSV order)
    from fieldseg import io as _io
    chips = [c[0] for c in chip_results]
    cnts = np.bincount(V1["p_chip"], minlength=len(chips))
    target = np.sort(cnts)[(len(cnts) - 1) // 2]
    ci_ = int(np.flatnonzero(cnts == target)[0])
    rec = next(r for r in sel if r.file_id == chips[ci_])
    mask = _io.load_mask(msk(rec))
    pm = V1["p_chip"] == ci_
    fig, axs = plt.subplots(1, 2, figsize=(11, 5), gridspec_kw=dict(width_ratios=[1.2, 1]))
    ax = axs[0]
    rng = np.random.default_rng(0)
    pal = rng.permutation(len(np.unique(mask.field_id)) + 1)
    img = np.where(mask.field_id > 0, np.unique(mask.field_id, return_inverse=True)[1].reshape(mask.field_id.shape) % 12, np.nan)
    ax.imshow(img, cmap="Pastel1", interpolation="nearest")
    cen = lambda fi: (F["chip"] == ci_) & (F["fid"] == fi)
    pidx = np.flatnonzero(pm)
    ratio = []
    for q in pidx:
        fo, go = V1["p_orig"][q], None
        f, g = V1["p_f"][q], V1["p_g"][q]
        fo, go = V1["f_orig"][f], V1["f_orig"][g]
        sep = V1["b"][q, 0] > tau[0, V1["p_bin"][q]]
        ratio.append(V1["b"][q, 0] / tau[0, V1["p_bin"][q]])
    # field centroids from chip_results
    cents = {}
    for r in chip_results[ci_][1]:
        if r["feat"] is not None:
            cents[r["fid"]] = r["feat"]["cen_full"]
    for n_, q in enumerate(pidx):
        fo, go = V1["f_orig"][V1["p_f"][q]], V1["f_orig"][V1["p_g"][q]]
        a, b = cents[int(F["fid"][fo])], cents[int(F["fid"][go])]
        sep = ratio[n_] > 1
        ax.plot([a[1], b[1]], [a[0], b[0]], color=C["g"] if sep else C["w"], ls="-" if sep else "--", lw=2)
    for fid_, c in cents.items():
        ax.text(c[1], c[0], str(fid_), fontsize=5, ha="center", va="center")
    ax.set_title(f"{chips[ci_]}: {len(pidx)} qualifying pairs (green = separable, orange dashed = not)", fontsize=8); ax.set_axis_off()
    ax = axs[1]
    if len(pidx):
        order = np.argsort(ratio); picks = [("least separable", order[0], ":"), ("most separable", order[-1], "-")]
        recs = {r["fid"]: r for r in chip_results[ci_][1]}
        cmap = [C["b"], C["w"], C["g"], "#CC79A7"]
        k = 0
        for lab, o, ls in picks:
            q = pidx[o]
            for fi in (V1["f_orig"][V1["p_f"][q]], V1["f_orig"][V1["p_g"][q]]):
                fid_ = int(F["fid"][fi]); traj = recs[fid_]["feat"]["ndvi_full"]
                ax.plot(range(6), traj, marker="o", color=cmap[k % 4], ls=ls, label=f"{lab}: field {fid_}"); k += 1
        ax.set_xticks(range(6)); ax.set_xticklabels([str(d)[5:7] for d in fio.DATES]); ax.set_xlabel("month (2019)")
        ax.set_ylabel("core-mean NDVI"); ax.legend(frameon=False, fontsize=7)
    fig.text(0.5, 0.005, CAPTION, ha="center", fontsize=7); fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(fig_dir / f"phase0-sep-example{sfx}.png", dpi=150); plt.close(fig)


if __name__ == "__main__":
    sys.exit(main())
