"""Scoring of stored predictions and the tables (build-spec-full Sections 9, 12.4, 13.1).

One code path scores a split, whether it is the validation evaluation, the rehearsal or the test read:
``score_predictions`` and ``sensitivity_extras`` read only the stored predictions and the masks; ``build_tables``
turns tuples into the items of Section 9.7. ``tables.json`` holds item ids at the top level and nothing else
(``build_tables`` raises on any other key); no timestamp, path or worker count is inside any item.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import aggregate as A, contrasts as C, metrics, protocol, select as S, strata

ARM_ORDER = ("A6", "A1", "Amean", "C6", "C6-LF", "A6-LF", "C6-LF-Esp", "FG", "FS", "KM", "GMM", "KM-LF", "GMM-LF",
             "SKW", "B", "E1", "A6@base", "C6@base", "KM@base", "GMM@base")
REFS = ("PIXEL", "ONE")
REF_NAME = {"PIXEL": "PIXEL (one segment per pixel; degenerate reference, not an arm)",
            "ONE": "ONE (one segment per chip; degenerate reference, not an arm)"}
ITEM_IDS = ("T1", "T2", "T3", "T5", "h1_four", "holm", "descriptive", "strata", "sensitivity", "block", "skw_agreement",
            "T6", "T7", "k_curves", "unmasked_objective", "spearman", "exposure", "test_exclusions", "val_test_drop",
            "f6_panels", "stress")
COMPARABLE = ("T1", "T2", "T3", "T5", "h1_four", "holm", "descriptive", "strata", "sensitivity", "block",
              "skw_agreement", "T6")
EXTRAS_KEYS = ("base_axes", "s_empty", "frame_off", "multipart", "skw_agreement", "unmasked_objective", "spearman", "k_curves",
               "exposure", "test_exclusions", "val_test_drop", "f6_panels", "label_touch_rows")
EXCLUDED_REASON = {
    "T7": "each row's performed/planned status depends on when the table was rendered",
    "k_curves": "needs the sweep and sweep/LF/ files",
    "unmasked_objective": "needs the sweep files, which the test scripts never read",
    "spearman": "needs the sweep files, which the test scripts never read",
    "exposure": "test only; not computed in rehearsal mode",
    "test_exclusions": "test only; not computed in rehearsal mode",
    "val_test_drop": "test only; not computed in rehearsal mode",
    "f6_panels": "test only; not computed in rehearsal mode",
    "stress": "a separate script and file",
}
C1 = ("Gate caveat C1 (Phase 0, France validation, reference parcels used as an oracle): with six NDVI dates, 59.7% of "
      "adjacent qualifying parcel pairs (95% CI 57.5–62.3%) differ by more than within-parcel noise; with the best single "
      "date (August), 41.1% (95% CI 39.6–43.7%). No gate size bin (core pixels: small 20–49, medium 50–199, large ≥ 200) "
      "reaches a lower CI bound of 60% (54.3%, 59.1%, 55.4%), so this table supports no field-level claim in any size bin. "
      "Heavy under-segmentation is expected. The gate bins are not this table's XS/S/M/L bins.")
LF_CAPTION = ("label-free selection: parameters chosen by an internal criterion that reads no mask (C6-LF: fixed constants, "
              "no selection); the NDVI feature was chosen after the validation-label separability gate, and the grids were "
              "fixed by authors who knew label-derived field-size statistics.")
R12_SENTENCE = ("row cut (week) and restored (full) after reading the validation-label separability gate (R12)")
AUTHORSHIP = ("Authorship and exposure: this revision's author opened no R13-R15 output (no file under /tmp/drv_full, "
              "/tmp/drv_dry, /tmp/drv_dry2, no floors_check.log, no score file of the week sweep). Whether the author of the "
              "first draft of the build spec read any R13-R15 output is not recorded; the project lead's answer follows.")
DRAFT_AUTHOR_PREFIX = "DRAFT-AUTHOR-EXPOSURE"  # the worklog line that answers it (written by the project lead before G2)
HOLM_CAPTION = ("Holm family S: A6 - Amean, Amean - A1, A6 - C6, masked object F1. The Amean row, and with it A6 - Amean and "
                "Amean - A1, was cut (week spec) and restored (this spec) after reading the validation-label separability "
                "gate (R12). 'Indistinguishable' never means 'equal'. Any reading uses the contrast less favourable to A6.")
A6_C6_NOTE = "A6 also got design work that C6 did not (the m0/r compactness scaling and the sqrt(D) feature divisor)."


# ----------------------------------------------------------------------------- scoring
def _load_pred(pred_dir: Path, arm: str, fid: str) -> np.ndarray:
    with np.load(Path(pred_dir) / S.arm_file(arm) / f"{fid}.npz") as z:
        return z["labels"]


def arms_of(frozen: dict) -> list[str]:
    return [a for a in ARM_ORDER if a in frozen["arms"]]


def score_predictions(pred_dir: Path, chip_ids, mask_loader, frozen: dict, *, image_loader=None) -> tuple[dict, dict]:
    """Tuples per arm (plus PIXEL and ONE) and the per-parcel cache of the stratified analysis, over ``chip_ids``
    (sorted). ``mask_loader(fid)`` returns a guarded, aligned ``io.Mask``. ``image_loader(fid)`` (optional) returns
    the chip's NDVI stack; it gives the contrast at A1's frozen month (images only). Reads only stored predictions."""
    chip_ids = list(chip_ids)
    arms = arms_of(frozen)
    rows = {a: [] for a in arms + list(REFS)}
    pp: dict[str, list] = {k: [] for k in ("chip", "field_id", "area_px", "frame", "size_bin", "contrast", "matched_A6", "matched_A1")}
    month = frozen["arms"].get("A1", {}).get("params", {}).get("month")
    n_without = 0
    for ci, fid in enumerate(chip_ids):
        mask = mask_loader(fid)
        ext, fidr = mask.extent, mask.field_id
        H, W = ext.shape
        preds = {a: _load_pred(pred_dir, a, fid) for a in arms}
        for a in arms:
            rows[a].append(metrics.score_chip(preds[a], ext, fidr))
        rows["PIXEL"].append(metrics.score_chip(np.arange(1, H * W + 1, dtype=np.int32).reshape(H, W), ext, fidr))
        rows["ONE"].append(metrics.score_chip(np.ones((H, W), dtype=np.int32), ext, fidr))
        if "A6" in preds:
            refs6, _ = metrics.object_tables(preds["A6"], ext, fidr)
            refs1 = metrics.object_tables(preds["A1"], ext, fidr)[0] if "A1" in preds else refs6
            m1 = {r["field_id"]: r["status"] == "TP" for r in refs1} if "A1" in preds else {}
            scored = {r["field_id"] for r in refs6 if not r["touches_frame"]}
            con = {}
            if image_loader is not None and month is not None:
                stack = image_loader(fid)
                con, nw = strata.neighbour_contrast(fidr, ext, stack[int(month)], scored)
                n_without += nw
            for r in refs6:
                pp["chip"].append(ci), pp["field_id"].append(r["field_id"]), pp["area_px"].append(r["area_px"])
                pp["frame"].append(r["touches_frame"]), pp["size_bin"].append(metrics.SIZE_BIN_NAMES.index(r["size_bin"]))
                pp["contrast"].append(con.get(r["field_id"], np.nan))
                pp["matched_A6"].append(r["status"] == "TP"), pp["matched_A1"].append(bool(m1.get(r["field_id"], False)))
    tuples = {a: A.stack_tuples(v) for a, v in rows.items()}
    per_parcel = {"chip": np.array(pp["chip"], dtype=np.int64), "field_id": np.array(pp["field_id"], dtype=np.int64),
                  "area_px": np.array(pp["area_px"], dtype=np.int64), "frame": np.array(pp["frame"], dtype=bool),
                  "size_bin": np.array(pp["size_bin"], dtype=np.int64),
                  "contrast": np.array(pp["contrast"], dtype=np.float64),
                  "matched_A6": np.array(pp["matched_A6"], dtype=bool), "matched_A1": np.array(pp["matched_A1"], dtype=bool)}
    ok = ~per_parcel["frame"] & ~np.isnan(per_parcel["contrast"])
    if ok.any():
        cuts = strata.tertile_cuts(per_parcel["contrast"][ok])
        per_parcel["tertile"] = strata.tertile_bin(per_parcel["contrast"], cuts)
        per_parcel["cuts"] = np.array(cuts)
    else:
        per_parcel["tertile"] = np.full(len(per_parcel["chip"]), -1, dtype=np.int64)
        per_parcel["cuts"] = np.array([np.nan, np.nan])
    per_parcel["n_without_contrast"] = np.array(n_without)
    return tuples, per_parcel


def sensitivity_extras(pred_dir: Path, chip_ids, empty_ids, mask_loader, frozen: dict) -> dict:
    """Items of Section 9.2 that need predictions again: S-empty (every arm, on the empty LF chips), frame-off
    (A6 and A1, counts only, per chip) and the multipart-split rescoring (every arm, per chip)."""
    arms = arms_of(frozen)
    s_empty = {a: {"FP_unmasked_empty": 0, "n_pred_empty": 0} for a in arms}
    for fid in empty_ids:
        for a in arms:
            r = metrics.score_empty(_load_pred(pred_dir, a, fid))
            for k in r:
                s_empty[a][k] += r[k]
    s_empty["_n_chips"] = len(list(empty_ids))
    frame_off = {a: [] for a in ("A6", "A1") if a in arms}
    multipart = {a: [] for a in arms}
    for fid in chip_ids:
        mask = mask_loader(fid)
        ext, fidr = mask.extent, mask.field_id
        split = metrics.split_multipart(fidr, ext)
        for a in arms:
            P = _load_pred(pred_dir, a, fid)
            if a in frame_off:
                frame_off[a].append(metrics.score_chip(P, ext, fidr, frame_rule=False, counts_only=True))
            multipart[a].append(metrics.score_chip(P, ext, split))
    return {"s_empty": s_empty, "frame_off": {a: A.stack_tuples(v) for a, v in frame_off.items()},
            "multipart": {a: A.stack_tuples(v) for a, v in multipart.items()}}


def write_tuples(out_dir: Path, tuples: dict, chips) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for a, tab in tuples.items():
        np.savez_compressed(out_dir / f"{S.arm_file(a)}.npz", chips=np.array(list(chips)), **tab)


def read_tuples(out_dir: Path) -> tuple[dict, list]:
    tuples, chips = {}, None
    for p in sorted(Path(out_dir).glob("*.npz")):
        with np.load(p) as z:
            chips = [str(c) for c in z["chips"]]
            tuples[p.stem] = {k: z[k] for k in z.files if k != "chips"}
    return tuples, chips


# ----------------------------------------------------------------------------- bootstrap helpers
class Boot:
    """Replicate sums of one table over the shared bootstrap rows, computed once."""

    def __init__(self, table, idx):
        self.t, self.idx = table, idx
        self.sums = {k: v[idx].sum(axis=1) for k, v in table.items()}

    def rep(self, m):
        return np.asarray(A.METRICS[m](self.sums), dtype=np.float64)

    def ci(self, m):
        return [float(x) if i < 3 else int(x) for i, x in enumerate(A._ci(A.pooled(self.t, m), self.rep(m)))]


def delta_ci(a: Boot, b: Boot, m):
    p, lo, hi, nn = A._ci(A.pooled(a.t, m) - A.pooled(b.t, m), a.rep(m) - b.rep(m))
    return [float(p), float(lo), float(hi), int(nn)]


def arm_label(frozen: dict, arm: str) -> str:
    fl = frozen["arms"].get(arm, {}).get("flags", [])
    fl = [f for f in fl if not str(f).startswith("choice unchanged")] if isinstance(fl, list) else []
    return arm + (" [" + "; ".join(fl) + "]" if fl else "")


def _pooled_counts(tab):
    return {k: float(v.sum()) for k, v in tab.items()}


def split_title(split: str, n: int, rehearsal: bool) -> str:
    if split == "test":
        return f"France test split ({n} chips): results of the single test read"
    return f"France validation ({n} chips): selection numbers, not results"


_DATA_READ = {"val-F1": "validation masks (scored chips)", "fixed": "nothing", "derived": "nothing beyond frozen A6",
              "espindola": "images only", "vi-stability": "images only", "silhouette": "images only", "bic": "images only"}


def base_axes_for(cfg: Path, frozen: dict) -> dict[str, dict]:
    """The base axis values of every frozen arm that searched a grid, from the grids file the freeze pins (its sha256
    is checked). Callers (evaluate_val, evaluate_test) pass the result as extras['base_axes'], so T6 is identical on
    every split."""
    path = Path(cfg) / "grids-full.json"
    if S.sha256_file(path) != frozen["grids_sha256"]:
        raise ValueError("grids-full.json differs from the freeze: no base axes")
    grids = json.loads(path.read_text())
    cut = bool(frozen.get("cost_rule", {}).get("n6000_cut"))
    out = {}
    for arm in frozen["arms"]:
        spec = S.ARMS.get(arm)
        if spec is None:
            continue
        if spec.kind == "tuned":
            out[arm] = S.base_axes(arm, grids, cut)
        elif spec.kind == "lf":
            out[arm] = S.lf_base_axes(arm, grids, cut)
        elif arm.endswith("@base"):
            x = arm[:-5]
            out[arm] = S.lf_base_axes(S.LF_OF[x], grids, cut) if x in ("KM", "GMM") else S.base_axes(x, grids, cut)
    return out


def _axis_text(vals: list) -> str:
    if len(vals) <= 8:
        return "[" + ", ".join(f"{v:.4g}" if isinstance(v, float) else str(v) for v in vals) + "]"
    lo, hi = min(vals), max(vals)
    return f"{len(vals)} values, {lo:.4g} to {hi:.4g}"


def _base_grid_text(axes: dict | None, entry: dict) -> str:
    """Base grid of one arm: each axis with its values (long axes as count and range) and the configuration count."""
    n = entry["configs_searched_base"]
    if not axes:
        return f"none ({n} configs)"
    return "; ".join(f"{k}: {_axis_text(v)}" for k, v in axes.items()) + f" ({n} configs)"


def _data_read(arm: str, mechanism: str) -> str:
    """What the arm's parameters read. X@base rows are written with mechanism 'derived' but are the labelled argmax of
    validation F1 on the base grid (restricted to X-LF's space for KM and GMM): they read the validation masks."""
    if arm.endswith("@base"):
        return "validation masks (scored chips): the F1 argmax on the base grid" + (
            ", restricted to the X-LF space" if arm[:-5] in ("KM", "GMM") else "")
    return _DATA_READ.get(mechanism, "")


# ----------------------------------------------------------------------------- tables
def build_tables(tuples: dict, per_parcel: dict, idx: np.ndarray, block: dict, frozen: dict, split: str,
                 rehearsal: bool, extras: dict) -> dict:
    """The items of Section 9.7. ``rehearsal=True`` only with split 'val': validation wording, and the items that
    need the sweep files or the test split are not computed. Raises on an unknown extras key or a bad split."""
    if split not in ("val", "test"):
        raise ValueError(f"split must be val or test, got {split!r}")
    if rehearsal and split != "val":
        raise ValueError("rehearsal=True only with split 'val'")
    bad = sorted(set(extras) - set(EXTRAS_KEYS))
    if bad:
        raise ValueError(f"unknown top-level item(s) {bad}")
    test_read = split == "test" and not rehearsal
    arms = arms_of(frozen)
    n = int(idx.shape[1])
    title = split_title(split, n, rehearsal)
    boots = {a: Boot(tuples[a], idx) for a in arms + list(REFS)}
    pooled = {a: _pooled_counts(tuples[a]) for a in arms}
    ref_arm = "A6" if "A6" in pooled else arms[0]
    n_ref = pooled[ref_arm]["TP"] + pooled[ref_arm]["FN"]
    n_excl = pooled[ref_arm]["n_ref_frame_excl"]
    meta = {"title": title, "n_chips": n, "n_scored_reference_parcels": n_ref, "n_ref_frame_excluded": n_excl,
            "split": split, "labels": {a: arm_label(frozen, a) for a in arms}}
    T: dict = {}
    # T1
    t1 = {}
    for a in arms:
        p = pooled[a]
        t1[a] = {"F1_masked": boots[a].ci("F1_masked"), "F1_unmasked": boots[a].ci("F1_unmasked"),
                 **{k: p[k] for k in ("TP", "FP_masked", "FP_unmasked", "FN", "n_void", "n_pred_total", "n_pred_frame_excl")},
                 "ref_frame_excl_share": float(p["n_ref_frame_excl"] / (p["TP"] + p["FN"] + p["n_ref_frame_excl"]))
                 if (p["TP"] + p["FN"] + p["n_ref_frame_excl"]) else float("nan")}
    T["T1"] = {"meta": meta, "arms": t1, "c1": C1}
    # T2
    import warnings
    t2 = {}
    for a in arms:
        b, tab = boots[a], tuples[a]
        d = {m: b.ci(m) for m in ("P_masked", "P_unmasked", "R", "OS", "US", "SQ", "count_ratio", "OS_unweighted", "US_unweighted")}
        pc_f1, pc_cr = A.per_chip(tab, "F1_masked"), A.per_chip(tab, "count_ratio")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            mac, med = np.nanmean(pc_f1[idx], axis=1), np.nanmedian(pc_cr[idx], axis=1)
        mp, sk = A.macro(tab, "F1_masked")
        cp, csk = A.chip_median(tab, "count_ratio")
        d["macro_F1_masked"] = [float(x) for x in A._ci(mp, mac)[:3]] + [int(A._ci(mp, mac)[3]), int(sk)]
        d["count_ratio_chip_median"] = [float(x) for x in A._ci(cp, med)[:3]] + [int(A._ci(cp, med)[3]), int(csk)]
        t2[a] = d
    T["T2"] = {"meta": meta, "arms": t2, "note": "OS, US: 0 = perfect; formula 1 - overlap/area. SQ is never shown without TP/FP/FN.", "c1": C1}
    # T3
    t3 = {}
    for dpx in (2, 1, 3):
        for a in arms + list(REFS):
            b = boots[a]
            t3[f"{a}|d{dpx}"] = {m: b.ci(f"{m}_{dpx}") for m in ("BP_m", "BP_u", "BR", "BF")}
    T["T3"] = {"meta": meta, "rows": t3, "ref_names": REF_NAME,
               "note": "Boundary tolerance d in pixels, <= d; 1 px = 10 m; 1 = perfect. d = 2 is primary."}
    # T5
    t5 = {a: {f"recall_{bn}": boots[a].ci(f"recall_{bn}") for bn in metrics.SIZE_BIN_NAMES} for a in arms}
    T["T5"] = {"meta": meta, "arms": t5, "n_b": {bn: int(pooled[ref_arm][f"n_{bn}"]) for bn in metrics.SIZE_BIN_NAMES},
               "note": "Bins by the parcel's full area: XS < 50 px, S 50-199, M 200-999, L >= 1000. Scored parcels only.", "c1": C1}
    # h1_four, holm, descriptive
    clusters, cidx = block["clusters"], block["cidx"]
    if "A6" in tuples and "A1" in tuples:
        h1 = C.h1_four(tuples["A6"], tuples["A1"], idx, clusters, cidx, declare=test_read)
        T["h1_four"] = {**h1, "heading": ("H1: four computations; the declared verdict is the least favourable of the four"
                                          if test_read else "validation: four H1 computations, selection numbers; no verdict"),
                        "budget_note": C.budget_note(frozen, "A6", "A1")}
    if all(a in tuples for a in ("A6", "Amean", "A1", "C6")):
        rows = C.holm_rows(tuples, idx)
        for r in rows:
            r["budget_note"] = C.budget_note(frozen, r["a"], r["b"])
        T["holm"] = {"rows": rows, "caption": HOLM_CAPTION if test_read else HOLM_CAPTION + " Parameters selected on these chips; CIs optimistic.",
                     "a6_c6_note": A6_C6_NOTE}
    built = set(arms)
    pairs = C.descriptive_pairs(built)
    drows = C.descriptive_rows(tuples, idx, pairs)
    notes = {}
    for r in drows:
        r["budget_note"] = C.budget_note(frozen, r["a"], r["b"])
        if (r["a"], r["b"]) in (("A6", "FG"), ("A6", "FS")):
            kind = "regular grid" if r["b"] == "FG" else "unmerged SLIC"
            r["floor_wording"] = [f"A6 did not beat a {kind} floor with the same segment count ({mode})."
                                  for mode in ("masked", "unmasked") if r[mode]["lo"] <= 0]
    if "KM" in built and "GMM" in built:
        notes["KM-GMM"] = C.budget_note(frozen, "KM", "GMM")
    T["descriptive"] = {"rows": drows, "caption": "descriptive, no multiplicity correction", "budget_notes": notes}
    # strata
    if "tertile" in per_parcel and (per_parcel["tertile"] >= 0).any() and "matched_A1" in per_parcel:
        T["strata"] = {"label": "EXPLORATORY", "rows": C.strata_rows(per_parcel, idx),
                       "cuts": [float(x) for x in per_parcel["cuts"]], "n_without_contrast": int(per_parcel["n_without_contrast"]),
                       "text_if_none": "no tertile shows a distinguishable difference"}
    # sensitivity
    sens: dict = {"macro_F1_masked": {a: T["T2"]["arms"][a]["macro_F1_masked"] for a in arms},
                  "OS_unweighted": {a: t2[a]["OS_unweighted"] for a in arms}, "US_unweighted": {a: t2[a]["US_unweighted"] for a in arms}}
    fo = extras.get("frame_off")
    if fo and "A6" in fo and "A1" in fo:
        a6, a1 = Boot(fo["A6"], idx), Boot(fo["A1"], idx)
        sens["frame_off"] = {"delta_F1_masked": delta_ci(a6, a1, "F1_masked"), "delta_F1_unmasked": delta_ci(a6, a1, "F1_unmasked"),
                             "note": "never changes the declared verdict"}
    se = extras.get("s_empty")
    if se:
        out = {}
        for a in arms:
            p, e = pooled[a], se[a]
            fpu = p["FP_unmasked"] + e["FP_unmasked_empty"]
            out[a] = {"P_unmasked": float(p["TP"] / (p["TP"] + fpu)) if (p["TP"] + fpu) else float("nan"),
                      "F1_unmasked": float(2 * p["TP"] / (2 * p["TP"] + fpu + p["FN"])) if (2 * p["TP"] + fpu + p["FN"]) else float("nan"),
                      "FP_unmasked_empty": int(e["FP_unmasked_empty"]), "n_pred_empty": int(e["n_pred_empty"])}
        out["_n_empty_chips"] = int(se["_n_chips"])
        sens["s_empty"] = out
    mp_ = extras.get("multipart")
    if mp_:
        sens["multipart"] = {a: {"F1_masked": Boot(mp_[a], idx).ci("F1_masked"), "F1_unmasked": Boot(mp_[a], idx).ci("F1_unmasked"),
                                 "primary_F1_masked": t1[a]["F1_masked"][0], "primary_F1_unmasked": t1[a]["F1_unmasked"][0]}
                             for a in arms if a in mp_}
    T["sensitivity"] = sens
    sizes = sorted((len(c) for c in clusters), reverse=True)
    T["block"] = {"n_clusters": len(clusters), "largest_cluster": sizes[0] if sizes else 0, "cluster_sizes": sizes}
    if "skw_agreement" in extras and extras["skw_agreement"] is not None:
        sa = extras["skw_agreement"]
        vi, ari = np.asarray(sa["vi"], dtype=float), np.asarray(sa["ari"], dtype=float)
        T["skw_agreement"] = {"n_chips": int(len(vi)), "vi_mean": float(np.mean(vi)), "vi_median": float(np.median(vi)),
                              "ari_mean": float(np.mean(ari)), "ari_median": float(np.median(ari)),
                              "vi": [float(x) for x in vi], "ari": [float(x) for x in ari], "chips": list(sa.get("chips", []))}
    # T6
    t6 = {}
    for a in arms:
        e = frozen["arms"][a]
        t6[a] = {"params": e["params"], "mechanism": e["mechanism"], "configs_searched_base": e["configs_searched_base"],
                 "configs_searched_effective": e["configs_searched_effective"], "free_axes": e["free_axes"],
                 "flags": e["flags"], "extension": e.get("extension", []),
                 "base_grid": _base_grid_text(extras.get("base_axes", {}).get(a), e),
                 "data_read": _data_read(a, e["mechanism"])}
    T["T6"] = {"arms": t6, "lf_caption": LF_CAPTION, "amean_note": R12_SENTENCE,
               "c6_lf_note": "adopted unmodified from Watkins where Watkins states a value; the rest a priori; not validated for this imagery",
               "selection_metric_code": frozen.get("selection_metric_code", ""),
               "grids_sha256": frozen.get("grids_sha256"), "grids_ext_sha256": frozen.get("grids_ext_sha256"),
               "code_sha256": frozen.get("code_sha256"), "arms_not_built": frozen.get("arms_not_built", {})}
    # T7 (not comparable)
    rows = extras.get("label_touch_rows") or protocol.touch_rows(protocol.PROJECT_ROOT)
    T["T7"] = {"rows": [{**r, "status": _touch_status(r)} for r in rows], "authorship": AUTHORSHIP,
               "draft_author_answer": draft_author_answer()}
    # validation-only (sweep-derived) items
    if split == "val" and not rehearsal:
        for k in ("k_curves", "unmasked_objective", "spearman"):
            if k in extras:
                T[k] = extras[k]
    if test_read:
        for k in ("exposure", "test_exclusions", "val_test_drop", "f6_panels"):
            if k in extras:
                T[k] = extras[k]
    unknown = sorted(set(T) - set(ITEM_IDS))
    if unknown:
        raise ValueError(f"unknown top-level item(s) {unknown}")
    return T


def _touch_status(row: dict) -> str:
    """'performed' iff the evidence exists. A worklog entry and a document reference (evidence that is not a file path:
    'design docs', 'WS 6.3') name a past exposure, so they are performed; a path is performed iff the file exists."""
    ev = str(row["evidence"])
    if ev.startswith("worklog:") or "/" not in ev:
        return "performed"
    return "performed" if (protocol.PROJECT_ROOT / ev).exists() else "planned"


def draft_author_answer(worklog: Path | None = None) -> str:
    """The worklog's answer to the Section 0 question (did the first draft's author read any R13-R15 output): the text of
    the line starting ``DRAFT-AUTHOR-EXPOSURE``, or 'unknown' with the reason when the worklog has none."""
    lines = protocol.worklog_lines(worklog or protocol.PROJECT_ROOT / "docs" / "worklog.md", DRAFT_AUTHOR_PREFIX)
    if not lines:
        return f"unknown (the worklog has no line starting '{DRAFT_AUTHOR_PREFIX}')"
    return lines[-1][len(DRAFT_AUTHOR_PREFIX):].lstrip(" :-")


def comparable_keys(tables: dict) -> list[str]:
    """The Section 9.7 items marked yes | yes that are present in ``tables``."""
    return [k for k in COMPARABLE if k in tables]


# ----------------------------------------------------------------------------- markdown
def _f(x, nd=4):
    return "nan" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{nd}f}"


def _p(x):
    """A bootstrap p-value: below the 1/B resolution (B = 10000) it prints '< 0.0001', never 0.0000."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "nan"
    return "< 0.0001" if x < 1e-4 else f"{x:.4f}"


def _decl(x):
    """An H1 outcome or verdict: None on validation tables, where nothing is declared."""
    return "not declared (validation)" if x is None else str(x)


def _lfl_caption(tables: dict, a: str, b: str) -> str:
    """Section 9.4 captions of the 'what the labels bought' rows (derived from the names and T6's flags only)."""
    lf = S.LF_OF
    if a in lf and b == lf[a]:
        return "includes the label-triggered extension" + (" and the label-selected a" if a in ("KM", "GMM") else "")
    if a.endswith("@base") and lf.get(a[:-5]) == b:
        cap = "like-for-like: both sides searched the same configurations, one with labels and one without"
        if any(str(f).startswith("choice unchanged") for f in tables["T6"]["arms"].get(a, {}).get("flags", [])):
            cap += "; choice unchanged by the extension"
        return cap
    return ""


def _ext_cell(v: dict) -> str:
    """T6's 'extension values applied': none when the extension was cut (its triggered values were never run)."""
    ext = v.get("extension", [])
    cut = any(str(f).startswith("extension cut") for f in v.get("flags", [])) or (
        bool(ext) and v["configs_searched_effective"] == v["configs_searched_base"])
    return "none applied (extension cut by cost rule)" if cut else _extension_text(ext)


def _cell(ci, nd=4):
    p, lo, hi, nn = ci[:4]
    return f"{_f(p, nd)} [{_f(lo, nd)}, {_f(hi, nd)}]" + (f" (n_nan {nn})" if nn else "")


def _md(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    return "\n".join(out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows])


def _lf_note(names) -> list[str]:
    """The Section 1 qualifier under any table that carries a label-free row: the full caption, with the row names."""
    lf = [a for a in names if "-LF" in str(a).split("|")[0]]
    lf = list(dict.fromkeys(str(a).split("|")[0] for a in lf))
    return [f"Label-free rows ({', '.join(lf)}): {LF_CAPTION}", ""] if lf else []


def _extension_text(ext) -> str:
    return "; ".join(f"{x['axis']} {x['side']}: {x['values']}" + (f" ({x['reason']}{', bounded' if x.get('bounded') else ''})" if x.get("reason") else "")
                     for x in ext) or "none"


def _t10_md(kc: dict) -> list[str]:
    """T10 in full (no truncation): per arm the chosen (k, a) (labelled), k at a = 1 (label-free), the F1(k, a) grid, the
    silhouette(k) or summed-BIC(k) curve and the counts of dropped / unconverged chips."""
    out = ["## T10 scikit-learn", ""]
    for arm in sorted(kc):
        d = kc[arm]
        ks, as_ = d.get("k", []), d.get("a", [])
        crit = "mean silhouette (higher is better)" if "mean_silhouette" in d else "summed BIC (lower is better)"
        out += [f"### {arm}", "",
                f"Chosen (k, a) by validation masked F1 (labelled): k = {d['chosen']['k']}, a = {d['chosen']['a']}. "
                f"k at a = 1, label-free ({crit.split(' (')[0]}): {d.get('label_free_k')}."
                + (f" Chips dropped from the silhouette mean (NaN): {d['n_chips_dropped_nan']}." if "n_chips_dropped_nan" in d else ""), "",
                _md(["k"] + [f"a = {x}" for x in as_], [[k] + [_f(v) for v in row] for k, row in zip(ks, d["F1_masked"])]), ""]
        curve = d.get("mean_silhouette") if "mean_silhouette" in d else d.get("summed_bic")
        if curve is not None:
            kk = d.get("silhouette_k", ks)
            out += [f"{crit} by k at a = 1: " + ", ".join(f"k={k}: {_f(v, 3)}" for k, v in zip(kk, curve)), ""]
        if "n_not_converged_per_k" in d:
            out += ["Chips not converged by k: " + ", ".join(f"k={k}: {v}" for k, v in zip(ks, d["n_not_converged_per_k"])), ""]
    return out + [C1, ""]


def _t8_extra_md(tables: dict) -> list[str]:
    sn = tables["sensitivity"]
    md: list[str] = []
    arms = list(sn["macro_F1_masked"])
    md += ["Unweighted OS and US (0 = perfect):", "",
           _md(["Arm", "OS unweighted", "US unweighted"], [[a, _cell(sn["OS_unweighted"][a]), _cell(sn["US_unweighted"][a])] for a in arms]), ""]
    if "multipart" in sn:
        md += ["Multipart-split sensitivity (each 4-connected component of a field ID is its own reference parcel), F1 beside the primary:", "",
               _md(["Arm", "F1 masked (split)", "F1 masked (primary)", "F1 unmasked (split)", "F1 unmasked (primary)"],
                   [[a, _cell(v["F1_masked"]), _f(v["primary_F1_masked"]), _cell(v["F1_unmasked"]), _f(v["primary_F1_unmasked"])]
                    for a, v in sn["multipart"].items()]), ""]
    if "unmasked_objective" in tables:
        t1 = tables["T1"]["arms"]
        md += ["Unmasked-objective argmax (selection by unmasked F1 instead; reported, never used), masked beside unmasked:", "",
               _md(["Arm", "argmax params", "F1 unmasked", "F1 masked at that argmax", "F1 masked at the masked choice"],
                   [[a, json.dumps(v["chosen"]), _f(v["F1_unmasked"]), _f(v["F1_masked_at_unmasked_argmax"]),
                     _f(t1[a]["F1_masked"][0]) if a in t1 else ""] for a, v in tables["unmasked_objective"].items()]), ""]
    if "spearman" in tables:
        md += ["Spearman correlation of each label-free criterion with validation masked F1 over its grid (reported, never used):", ""]
        md += [f"- {a}: {v['criterion']}, rho = {_f(v['rho'], 3)}, p = {v['p']:.3g}, {v['n_configs']} configs" for a, v in tables["spearman"].items()]
        md += [""]
    return md


def _test_items_md(tables: dict) -> list[str]:
    """The test-read-only items of Section 9.7 (exposure, test_exclusions, val_test_drop, f6_panels), when present."""
    md: list[str] = []
    if "exposure" in tables:
        e = tables["exposure"]
        md += ["## Exposure", "",
               f"- Test chips scored: {e['n_test_chips']}.",
               f"- Test chips within 2560 m of a validation chip (gap <= 2560 m, i.e. the chips touch or overlap or lie within one chip width): {e['n_gap_le_2560_m']}.",
               f"- Test chips whose footprint overlaps a validation chip (gap <= 0 m): {e['n_gap_le_0_m']}.", ""]
    if "test_exclusions" in tables:
        x = tables["test_exclusions"]
        md += ["## Test exclusions", "", f"- Empty chips (no declared reference parcels), counted: {x['n_empty']}"
               + (": " + ", ".join(x["empty"]) if x.get("empty") else "") + ".",
               "- Guard-failed chips (excluded identically for every arm): " + ("; ".join(f"{k}: {v}" for k, v in x.get("guard_failed", {}).items()) or "none") + ".",
               "- Chip-rule and load exclusions at prediction time: "
               + ("; ".join(f"{k}: {v}" for k, v in x.get("chip_rule_and_load_exclusions", {}).items()) or "none") + "."]
        md += [""]
    if "val_test_drop" in tables:
        md += ["## Validation to test drop", "",
               _md(["Arm", "val F1 masked (selection number)", "test F1 masked"],
                   [[a, _f(v["val_F1_masked"]), _f(v["test_F1_masked"])] for a, v in tables["val_test_drop"].items()]), ""]
    if "f6_panels" in tables:
        md += ["## F6 panel chips", "", "Chips drawn for the F6 panels (seeded draw): " + ", ".join(tables["f6_panels"]["chips"]) + ".", ""]
    return md


def render_markdown(tables: dict) -> str:
    t1 = tables["T1"]
    meta = t1["meta"]
    lab = meta["labels"]
    validation = meta["split"] == "val"
    head = (f"# {meta['title']}\n\n**{'VALIDATION SELECTION tables. Nothing below is a result.' if validation else 'TEST READ (single read).'}** "
            "Training-free, validation-tuned. No test-split score informed any choice.\n\n"
            f"IoU > 0.5 strict. Masked and unmasked both shown. Directions: F1, P, R, SQ, BP, BR, BF, recall: 1 = perfect; OS, US: 0 = perfect "
            f"(1 - overlap/area); count ratio 1 = right count. n chips = {meta['n_chips']}; n scored reference parcels = "
            f"{int(meta['n_scored_reference_parcels'])} (a further {int(meta['n_ref_frame_excluded'])} frame-touching parcels are excluded).\n")
    md = [head]
    md += [f"## T1 headline", "", _md(["Arm", "F1 masked [95% CI]", "F1 unmasked [95% CI]", "TP", "FP_masked", "FP_unmasked", "FN", "n_void", "n_pred_total"],
          [[lab[a], _cell(r["F1_masked"]), _cell(r["F1_unmasked"]), int(r["TP"]), int(r["FP_masked"]), int(r["FP_unmasked"]), int(r["FN"]),
            int(r["n_void"]), int(r["n_pred_total"])] for a, r in t1["arms"].items()]), "", t1["c1"], ""]
    md += _lf_note(t1["arms"])
    t2 = tables["T2"]
    ms = ("P_masked", "P_unmasked", "R", "OS", "US", "SQ", "count_ratio", "OS_unweighted", "US_unweighted")
    md += ["## T2 field-level", "", _md(["Arm"] + list(ms), [[lab[a]] + [_cell(r[m]) for m in ms] for a, r in t2["arms"].items()]), "", t2["note"], "", t2["c1"], ""]
    md += _lf_note(t2["arms"])
    t3 = tables["T3"]
    for dpx in (2, 1, 3):
        rows = [[lab.get(k.split("|")[0], t3["ref_names"].get(k.split("|")[0], k)), *[_cell(v[m]) for m in ("BP_m", "BP_u", "BR", "BF")]]
                for k, v in t3["rows"].items() if k.endswith(f"|d{dpx}")]
        md += [f"## T3 pixel-level boundary, d = {dpx} px", "", _md(["Arm", "BP masked", "BP unmasked", "BR", "BF"], rows), ""]
        md += _lf_note(t3["rows"])
    md += [t3["note"], ""]
    t5 = tables["T5"]
    md += ["## T5 recall per size bin", "", _md(["Arm"] + [f"{b} (n_b = {t5['n_b'][b]})" for b in t5["n_b"]],
          [[lab[a]] + [_cell(r[f"recall_{b}"]) for b in t5["n_b"]] for a, r in t5["arms"].items()]), "", t5["note"], "", t5["c1"], ""]
    md += _lf_note(t5["arms"])
    if "h1_four" in tables:
        h = tables["h1_four"]
        md += [f"## T4 contrasts: {h['heading']}", "",
               _md(["Computation", "Delta F1 [95% CI]", "outcome"], [[k, _cell([h[k]['point'], h[k]['lo'], h[k]['hi'], h[k]['n_nan']]), _decl(h[k]["outcome"])]
                    for k in ("tile_masked", "tile_unmasked", "block_masked", "block_unmasked")]),
               "", f"verdict: {_decl(h['verdict'])}; clusters {h['n_clusters']} (largest {h['largest_cluster']}). {h['budget_note']}", ""]
    if "holm" in tables:
        ho = tables["holm"]
        md += ["### Holm family S", "", ho["caption"], "",
               _md(["Contrast", "masked [95% CI]", "masked [1 - 0.05/3 CI]", "p_raw", "p_holm", "unmasked [95% CI]",
                    "unmasked [1 - 0.05/3 CI]", "p_holm (unmasked)", "budget"],
                   [[f"{r['a']} - {r['b']}", _cell([r['masked']['point'], r['masked']['lo'], r['masked']['hi'], r['masked']['n_nan']]),
                     f"[{_f(r['masked'].get('lo_holm_ci'))}, {_f(r['masked'].get('hi_holm_ci'))}]",
                     _p(r['masked']['p_raw']), _p(r['masked']['p_holm']),
                     _cell([r['unmasked']['point'], r['unmasked']['lo'], r['unmasked']['hi'], r['unmasked']['n_nan']]),
                     f"[{_f(r['unmasked'].get('lo_holm_ci'))}, {_f(r['unmasked'].get('hi_holm_ci'))}]",
                     _p(r['unmasked']['p_holm']), r['budget_note']] for r in ho["rows"]]), ""]
    d = tables["descriptive"]
    md += ["### Descriptive contrasts", "", d["caption"], "",
           _md(["Contrast", "masked [95% CI]", "unmasked [95% CI]", "budget", "like-for-like caption"],
               [[f"{r['a']} - {r['b']}", _cell([r['masked']['point'], r['masked']['lo'], r['masked']['hi'], r['masked']['n_nan']]),
                 _cell([r['unmasked']['point'], r['unmasked']['lo'], r['unmasked']['hi'], r['unmasked']['n_nan']]), r["budget_note"],
                 _lfl_caption(tables, r["a"], r["b"])]
                for r in d["rows"]]), ""]
    for r in d["rows"]:
        for w in r.get("floor_wording", []):
            md.append(w)
    md += ["", C1, ""]  # T4 carries the C1 statement (Section 13.1)
    md += _lf_note([x for r in d["rows"] for x in (r["a"], r["b"])])
    if "strata" in tables:
        s = tables["strata"]
        md += ["", f"## T9 stratified ({s['label']})", "", _md(["tertile", "n parcels", "recall A6", "recall A1", "delta [95% CI]", "p_holm"],
              [[r["tertile"], r["n_parcels"], _f(r["recall_A6"]), _f(r["recall_A1"]), f"{_f(r['delta'])} [{_f(r['lo'])}, {_f(r['hi'])}]", _p(r["p_holm"])]
               for r in s["rows"]]), "",
               f"{int(s.get('n_without_contrast', 0))} parcels without a neighbour contrast (in no tertile, so in no row above).", "", C1, ""]
    sn = tables["sensitivity"]
    md += ["## T8 sensitivity", "", _md(["Arm", "macro F1 masked", "macro F1 skipped chips (zero denominator)"],
                                       [[a, _cell(v), int(v[4]) if len(v) > 4 else ""] for a, v in sn["macro_F1_masked"].items()]), ""]
    md += _t8_extra_md(tables)
    if "frame_off" in sn:
        md += [f"frame-off delta F1 masked {_cell(sn['frame_off']['delta_F1_masked'])}; unmasked {_cell(sn['frame_off']['delta_F1_unmasked'])}", ""]
    if "s_empty" in sn:
        md += [f"S-empty ({sn['s_empty']['_n_empty_chips']} empty chips): " + "; ".join(
            f"{a} P unmasked {_f(v['P_unmasked'])}, F1 unmasked {_f(v['F1_unmasked'])}"
            for a, v in sn["s_empty"].items() if a != "_n_empty_chips"), ""]
    md += [C1, ""]  # T8 holds field-level numbers (F1, OS, US)
    t6 = tables["T6"]
    md += ["## T6 how parameters were set", "",
           _md(["Arm", "params", "mechanism", "data read", "base grid", "extension values applied", "configs base", "configs effective",
                "free axes", "flags"],
               [[a, json.dumps(v["params"]), v["mechanism"], v.get("data_read", ""), v.get("base_grid", ""),
                 _ext_cell(v), v["configs_searched_base"], v["configs_searched_effective"],
                 ",".join(v["free_axes"]), "; ".join(v["flags"])] for a, v in t6["arms"].items()]), "", t6["lf_caption"], ""]
    if "C6-LF" in t6["arms"] and t6.get("c6_lf_note"):
        md += [f"C6-LF: {t6['c6_lf_note']}.", ""]
    md += [f"Amean: {t6['amean_note']}.", t6["selection_metric_code"], ""]
    md += ["## T7 label-touch log", "", _md(["id", "what", "labels read (split)", "used for", "revisited", "status"],
          [[r["id"], r["what"], r["labels_read"] if str(r["labels_read"]) == str(r["split"]) else f"{r['labels_read']} ({r['split']})", r["used_for"], r["revisited_after_score"], r["status"]] for r in tables["T7"]["rows"]]),
           "", tables["T7"]["authorship"], "", f"Worklog answer about the draft author: {tables['T7'].get('draft_author_answer', 'unknown')}", ""]
    if "k_curves" in tables:
        md += _t10_md(tables["k_curves"])
    if "skw_agreement" in tables:
        s = tables["skw_agreement"]
        md += [f"SKW agreement with A6 over {s['n_chips']} chips: VI mean {_f(s['vi_mean'])}, median {_f(s['vi_median'])}; ARI mean {_f(s['ari_mean'])}, median {_f(s['ari_median'])}.", ""]
    md += _test_items_md(tables)
    md += ["## Limits (fixed list)", "", C1, "", "- Masked scoring is optimistic (unmasked beside it).",
           "- Labels are farmer declarations; 8.8% (8-conn) / 15.4% (4-conn) of IDs are multipart.",
           "- A1 is one NDVI scalar per pixel, so A6 vs A1 tests dates of NDVI, not one multispectral image against six.",
           "- Validation CIs ignore selection.", "- FR_16124 is excluded by name.", "- France only, 2019, one season.",
           "- C6 is a CEWS-inspired re-implementation, never 'CEWS'.",
           "- Large French parcels validate the pipeline; they do not settle the fragmented case.", ""]
    return "\n".join(md)


# ----------------------------------------------------------------------------- one scoring path for every split
def dump_json(obj, path: Path | None = None) -> str:
    """JSON with numpy values and NaN allowed; keys sorted; floats keep repr precision."""
    def default(o):
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        raise TypeError(f"not serialisable: {type(o)}")

    s = json.dumps(obj, indent=1, sort_keys=True, default=default)
    if path is not None:
        Path(path).write_text(s)
    return s


def skw_agreement(pred_dir: Path, chip_ids, frozen: dict) -> dict | None:
    """Per-chip agreement of frozen A6 with SKW: VI (sum, log2, 0 = identical) and ARI (1 = identical)."""
    if "SKW" not in frozen["arms"] or "A6" not in frozen["arms"]:
        return None
    from skimage.metrics import variation_of_information
    from sklearn.metrics import adjusted_rand_score

    vi, ari = [], []
    for fid in chip_ids:
        a, b = _load_pred(pred_dir, "A6", fid), _load_pred(pred_dir, "SKW", fid)
        vi.append(float(np.sum(variation_of_information(a, b, ignore_labels=()))))
        ari.append(float(adjusted_rand_score(a.ravel(), b.ravel())))
    return {"chips": list(chip_ids), "vi": np.array(vi), "ari": np.array(ari)}


def evaluate_split(pred_dir: Path, scored, empty, centres: dict, mask_loader, image_loader, frozen: dict) -> dict:
    """Everything ``build_tables`` needs from stored predictions: tuples, per-parcel cache, extras that are
    computed identically on every split, the tile bootstrap rows and the block clusters."""
    scored = list(scored)
    tuples, per_parcel = score_predictions(pred_dir, scored, mask_loader, frozen, image_loader=image_loader)
    extras = sensitivity_extras(pred_dir, scored, list(empty), mask_loader, frozen)
    extras["skw_agreement"] = skw_agreement(pred_dir, scored, frozen)
    idx = A.boot_indices(len(scored), B=10000, seed=20261201)
    cx = [centres[f][0] for f in scored]
    cy = [centres[f][1] for f in scored]
    clusters = A.block_clusters(scored, cx, cy)
    cidx = A.block_indices(len(clusters))
    return {"tuples": tuples, "per_parcel": per_parcel, "extras": extras, "idx": idx,
            "block": {"clusters": clusters, "cidx": cidx}}


def make_mask_loader(P, load_mask=None, load_chip=None):
    """Mask through ``io.load_mask`` and ``io.check_alignment`` against the chip image: the one loader authority.
    ``load_mask`` can be replaced (tests); it is looked up when called, never at import."""
    from . import io

    def load(fid):
        chip = (load_chip or io.load_chip)(P.img(fid))
        mask = (load_mask or io.load_mask)(P.msk(fid))
        io.check_alignment(chip, mask)
        return mask

    return load
