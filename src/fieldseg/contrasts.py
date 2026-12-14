"""H1, the Holm family and the descriptive contrasts (build-spec-full.md Sections 9.3 and 9.4).

Every function takes per-chip tuple tables (`aggregate.stack_tuples`, chip order = sorted scored
ids) and the shared bootstrap index matrix, so every contrast is paired on the same rows.
"""

from __future__ import annotations

import numpy as np

from . import aggregate as A

HOLM_FAMILY = (("A6", "Amean"), ("Amean", "A1"), ("A6", "C6"))
ALPHA = 0.05
HOLM_M = len(HOLM_FAMILY)

# Section 9.4 order. Tier 1, 2, 3.
_DESCRIPTIVE = (
    ("A6", "A6-LF"), ("C6", "C6-LF-Esp"), ("A6-LF", "C6-LF-Esp"), ("A6-LF", "C6-LF"),
    ("A6", "FG"), ("A6", "FS"),
    ("A6", "KM"), ("A6", "GMM"), ("KM", "KM-LF"), ("GMM", "GMM-LF"), ("A6", "SKW"),
    ("B", "C6"), ("A6", "B"), ("C6", "E1"),
)
# every flag of either side that limits what a search could find is disclosed on the contrast (never a grid change)
_DISCLOSED_FLAG_WORDS = ("under-search", "cost rule", "cost-cut", "edge-limited", "span-limited", "bounded axis",
                         "extension cut")
_CAPPED_OPPONENTS = ("B", "KM", "GMM")
_LIKE_FOR_LIKE = {"A6", "C6", "KM", "GMM"}  # X - X-LF rows that get an X@base - X-LF row first
A6_C6_SENTENCE = ("A6 also got design work that C6 did not (the m0/r compactness scaling and the "
                  "sqrt(D) feature divisor).")


def descriptive_pairs(arms_built: set[str]) -> tuple[tuple[str, str], ...]:
    """The Section 9.4 descriptive pairs whose two arms are both built, in order.

    For each X - X-LF pair the like-for-like row (X@base, X-LF) comes first, when "X@base" is in
    `arms_built` too. KM - GMM is not in the Section 9.4 list and is not returned.
    """
    built = set(arms_built)
    out: list[tuple[str, str]] = []
    for a, b in _DESCRIPTIVE:
        if a in _LIKE_FOR_LIKE and (b == f"{a}-LF" or (a, b) == ("C6", "C6-LF-Esp")):
            if f"{a}@base" in built and b in built:
                out.append((f"{a}@base", b))
        if a in built and b in built:
            out.append((a, b))
    return tuple(out)


# ----------------------------------------------------------------------------- budget notes
def _arm_entry(frozen: dict, arm: str) -> dict | None:
    arms = frozen.get("arms", frozen)
    return arms.get(arm) if isinstance(arms, dict) else None


def _flags(entry: dict | None) -> list[str]:
    f = (entry or {}).get("flags", [])
    if isinstance(f, dict):
        out = []
        for k, v in f.items():
            if isinstance(v, (list, tuple)):
                out += [str(x) for x in v]
            elif v:
                out.append(str(k) if v is True else f"{k}: {v}")
        return out
    if isinstance(f, str):
        return [f]
    return [str(x) for x in f]


def _budget(frozen: dict, arm: str) -> tuple[str, list[str]]:
    """('<arm>: N configs over K free axes (axes)', flags) for one side."""
    entry, key = _arm_entry(frozen, arm), "configs_searched_effective"
    if entry is None and arm.endswith("@base"):
        x = arm[:-5]
        # KM@base and GMM@base search exactly X-LF's space (k at a = 1); A6/C6 search their base grid
        src = _arm_entry(frozen, f"{x}-LF") if x in ("KM", "GMM") else _arm_entry(frozen, x)
        if src is None:
            return f"{arm}: no entry in frozen.json", []
        n = src["configs_searched_base"] if x in ("A6", "C6") else src[key]
        axes = list(src.get("free_axes", []))
        return f"{arm}: {n} configs over {len(axes)} free axes ({', '.join(axes)})", []
    if entry is None:
        return f"{arm}: no entry in frozen.json", []
    axes = list(entry.get("free_axes", []))
    n = entry.get(key, 0)
    return f"{arm}: {n} configs over {len(axes)} free axes ({', '.join(axes)})", _flags(entry)


def _is_control(arm: str) -> bool:
    return arm in ("A1", "Amean")


def budget_note(frozen: dict, a: str, b: str) -> str:
    """The budget line of Section 9.4 for the contrast a - b, from `frozen.json`:
    "a: <configs_searched_effective> configs over <len(free_axes)> free axes (<free_axes>); b: ...".

    Appended: the A6 design-work sentence beside every contrast between A6 and a C6-family arm;
    every under-search or cost-cut flag of either side; and the flag propagation of 10.4 (a control
    that is edge-limited or cost-cut gives "control under-searched" on H1 and the Holm contrasts
    that involve it; C6 gives "baseline under-searched"; E1 gives "control under-searched" on
    C6 - E1; "control grid cut by cost rule" on a cost-cut control).
    """
    la, fa = _budget(frozen, a)
    lb, fb = _budget(frozen, b)
    parts = [f"{la}; {lb}"]
    c6_family = ("C6", "C6-LF", "C6-LF-Esp", "C6@base")
    if (a.startswith("A6") and b in c6_family) or (b.startswith("A6") and a in c6_family):
        parts.append(A6_C6_SENTENCE)
    seen: list[str] = []
    for arm, fl in ((a, fa), (b, fb)):
        for f in fl:
            low = f.lower()
            if any(w in low for w in _DISCLOSED_FLAG_WORDS):
                s = f"{arm}: {f}"
                if s not in seen:
                    seen.append(s)
        edge = any("edge-limited" in f.lower() for f in fl)
        cut = any("cut by cost rule" in f.lower() for f in fl)
        if edge or cut:
            if _is_control(arm) or (arm == "E1" and {a, b} == {"C6", "E1"}):
                note = f"{arm}: control under-searched"
                if cut and _is_control(arm):
                    note += "; control grid cut by cost rule"
                seen.append(note)
            elif arm == "C6":
                seen.append("C6: baseline under-searched")
    # the clustering arms and B are structurally capped (their grids cannot reach the A6 segment-count range and lose
    # their whole extension first in the worst-case cut order): say so on every contrast with A6, opponent side
    for arm, other in ((a, b), (b, a)):
        if arm in _CAPPED_OPPONENTS and other.startswith("A6"):
            seen.append(f"{arm}: opponent under-searched")
    if seen:
        parts.append("Flags: " + "; ".join(seen) + ".")
    return " ".join(parts)


# ----------------------------------------------------------------------------- H1
def _delta(t_a, t_b, idx, metric):
    point, lo, hi, n_nan = A.paired_delta_ci(t_a, t_b, idx, metric)
    return {"point": point, "lo": lo, "hi": hi, "n_nan": n_nan}


def h1_four(t_a6, t_a1, idx, clusters, cidx, *, declare: bool = True) -> dict:
    """The four H1 computations: paired 95% CI of F1(A6) - F1(A1), tile and block bootstrap,
    masked and unmasked. Keys tile_masked, tile_unmasked, block_masked, block_unmasked, each
    {point, lo, hi, n_nan, outcome}; plus "verdict" (least favourable of the four), "outcomes",
    "n_clusters" and "largest_cluster". With declare=False every outcome and the verdict are None
    (validation wording, Section 9.3).
    """
    c6, c1 = A.cluster_table(t_a6, clusters), A.cluster_table(t_a1, clusters)
    out: dict = {}
    for kind, (ta, tb, ix) in (("tile", (t_a6, t_a1, idx)), ("block", (c6, c1, cidx))):
        for mode in ("masked", "unmasked"):
            r = _delta(ta, tb, ix, f"F1_{mode}")
            r["outcome"] = A.h1_outcome(r["lo"], r["hi"]) if declare else None
            out[f"{kind}_{mode}"] = r
    keys = ("tile_masked", "tile_unmasked", "block_masked", "block_unmasked")
    out["outcomes"] = [out[k]["outcome"] for k in keys]
    out["verdict"] = A.least_favourable(out["outcomes"]) if declare else None
    out["n_clusters"] = len(clusters)
    out["largest_cluster"] = max((len(c) for c in clusters), default=0)
    return out


# ----------------------------------------------------------------------------- Holm family S
def _holm_percentiles(m: int):
    a = ALPHA / m
    return 100.0 * a / 2.0, 100.0 * (1.0 - a / 2.0)


def _pair_stats(t_a, t_b, idx, metric, m=HOLM_M):
    reps = A._replicates(t_a, idx, metric) - A._replicates(t_b, idx, metric)
    point, lo, hi, n_nan = A.paired_delta_ci(t_a, t_b, idx, metric)
    ok = reps[~np.isnan(reps)]
    plo, phi = _holm_percentiles(m)
    lo_adj, hi_adj = (float(x) for x in np.percentile(ok, [plo, phi], method="linear")) if ok.size \
        else (float("nan"), float("nan"))
    return {"point": point, "lo": lo, "hi": hi, "n_nan": n_nan,
            "lo_holm_ci": lo_adj, "hi_holm_ci": hi_adj, "p_raw": A.boot_p(reps)}


def holm_rows(tables: dict, idx) -> list[dict]:
    """Holm family S (A6 - Amean, Amean - A1, A6 - C6) in masked object F1, with the unmasked
    counterpart beside each. Per row, for each of "masked" and "unmasked": point, 95% CI (lo, hi),
    n_nan, the 1 - 0.05/3 percentile CI (lo_holm_ci, hi_holm_ci), p_raw, p_holm (Holm over the three
    contrasts of that mode) and excludes_zero (p_holm < 0.05). Row-level "excludes_zero_both"
    is True iff both modes exclude 0 on the same side (the reading uses the less favourable to A6).
    """
    rows = []
    for a, b in HOLM_FAMILY:
        rows.append({"a": a, "b": b, "metric": "F1_masked",
                     "masked": _pair_stats(tables[a], tables[b], idx, "F1_masked"),
                     "unmasked": _pair_stats(tables[a], tables[b], idx, "F1_unmasked")})
    for mode in ("masked", "unmasked"):
        adj = A.holm([r[mode]["p_raw"] for r in rows])
        for r, p in zip(rows, adj):
            r[mode]["p_holm"] = p
            r[mode]["excludes_zero"] = bool(p < ALPHA)
    for r in rows:
        sm, su = np.sign(r["masked"]["point"]), np.sign(r["unmasked"]["point"])
        r["excludes_zero_both"] = bool(r["masked"]["excludes_zero"] and r["unmasked"]["excludes_zero"]
                                       and sm == su)
    return rows


# ----------------------------------------------------------------------------- descriptive
def descriptive_rows(tables: dict, idx, pairs) -> list[dict]:
    """95% paired CI for each (a, b) in `pairs`, masked and unmasked object F1. No multiplicity
    correction. A pair naming an arm missing from `tables` raises KeyError."""
    rows = []
    for a, b in pairs:
        for arm in (a, b):
            if arm not in tables:
                raise KeyError(f"descriptive pair ({a}, {b}): no table for arm {arm!r}")
        rows.append({"a": a, "b": b,
                     "masked": _delta(tables[a], tables[b], idx, "F1_masked"),
                     "unmasked": _delta(tables[a], tables[b], idx, "F1_unmasked")})
    return rows


# ----------------------------------------------------------------------------- stratified
_ALIASES = {
    "chip": ("chip", "chip_index", "chip_idx"),
    "frame": ("frame", "touches_frame", "frame_flag"),
    "contrast": ("contrast",),
    "tertile": ("tertile",),
    "matched_A6": ("matched_A6", "match_A6", "matched_a6"),
    "matched_A1": ("matched_A1", "match_A1", "matched_a1"),
}


def _col(pp, name):
    for k in _ALIASES[name]:
        if k in pp:
            return np.asarray(pp[k])
    raise KeyError(f"per_parcel has no column {name!r} (tried {_ALIASES[name]})")


def strata_rows(per_parcel: dict, idx) -> list[dict]:
    """Stratified analysis, Section 9.5: per contrast tertile, delta recall = recall(A6) - recall(A1)
    from pooled TP over pooled parcels, chips resampled with `idx`, cuts fixed. Columns used:
    chip (0-based index into the chip axis of idx), frame, contrast, tertile (0..2),
    matched_A6, matched_A1. Parcels that touch the frame, have no contrast or no tertile are left
    out. Per row: tertile, n_parcels, recall_A6, recall_A1, delta, lo, hi, n_nan, p_raw, p_holm,
    excludes_zero, pattern_described (the lowest tertile's p_holm < 0.05).
    """
    chip, frame = _col(per_parcel, "chip").astype(np.int64), _col(per_parcel, "frame").astype(bool)
    contrast, tert = _col(per_parcel, "contrast").astype(np.float64), _col(per_parcel, "tertile").astype(np.int64)
    m6, m1 = _col(per_parcel, "matched_A6").astype(bool), _col(per_parcel, "matched_A1").astype(bool)
    n_chips = idx.shape[1]
    keep = ~frame & ~np.isnan(contrast) & (tert >= 0)
    rows = []
    for t in range(3):
        sel = keep & (tert == t)
        n = np.bincount(chip[sel], minlength=n_chips).astype(np.float64)
        tp6 = np.bincount(chip[sel & m6], minlength=n_chips).astype(np.float64)
        tp1 = np.bincount(chip[sel & m1], minlength=n_chips).astype(np.float64)
        s = {"n": n[idx].sum(axis=1), "tp6": tp6[idx].sum(axis=1), "tp1": tp1[idx].sum(axis=1)}
        reps = A._div(s["tp6"], s["n"]) - A._div(s["tp1"], s["n"])
        r6, r1 = float(A._div(tp6.sum(), n.sum())), float(A._div(tp1.sum(), n.sum()))
        ok = reps[~np.isnan(reps)]
        lo, hi = ((float(x) for x in np.percentile(ok, [2.5, 97.5], method="linear")) if ok.size
                  else (float("nan"), float("nan")))
        rows.append({"tertile": t, "n_parcels": int(n.sum()), "recall_A6": r6, "recall_A1": r1,
                     "delta": r6 - r1, "lo": lo, "hi": hi, "n_nan": int(reps.size - ok.size),
                     "p_raw": A.boot_p(reps)})
    adj = A.holm([r["p_raw"] for r in rows])
    for r, p in zip(rows, adj):
        r["p_holm"] = p
        r["excludes_zero"] = bool(p < ALPHA)
    described = bool(rows[0]["p_holm"] < ALPHA)
    for r in rows:
        r["pattern_described"] = described
    return rows
