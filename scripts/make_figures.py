"""Figures of the validation evaluation (build-spec-full.md Section 13.2). Row R25 (opens validation masks and the gate's
pair table). Selection numbers, not results. Viridis-family sequential maps, a diverging map only for signed
differences, never rainbow.

Reads <out>/selection.json, tables.json, per_parcel.npz, predictions/ (written by evaluate_val.py), the frozen file and,
for the example figures, chip images and masks. `--stress` draws stress-si.png from results/stress/ instead.
Run: python -I -B scripts/make_figures.py [--frozen F] [--cfg-root D --out-root D] [--fig-root D] [--stress]
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from fieldseg import aggregate as A, features as F, frozen_run, io, metrics, protocol, report, select as S, skarms, xlayer  # noqa: E402

VIRIDIS = plt.get_cmap("viridis")
C1 = report.C1  # Section 5.6: the verbatim statement under every field-level figure (F1, recall, OS, US)
MASKED_ONLY = "Masked object F1 only; unmasked F1 at each choice is in tables.md T1, and the unmasked-objective argmax in T8."
STRESS_CAPTION = "parameters frozen on France; out-of-distribution; scores in the stress table"  # Section 9.6, verbatim
RULE3 = "Large French parcels validate the pipeline; they do not settle the fragmented case."


def caption(n_chips, n_parcels, extra=""):
    return (f"France validation ({n_chips} chips, {int(n_parcels)} scored parcels): selection numbers, not results. IoU > 0.5 strict. "
            "Training-free, validation-tuned. Rows A6-LF, C6-LF, C6-LF-Esp, KM-LF, GMM-LF: " + report.LF_CAPTION + " " + extra)


def save(fig, path, cap):
    import textwrap

    width = max(40, int(fig.get_figwidth() * 19))  # fontsize 6: about 20 characters per inch; wrapped by hand so
    wrapped = "\n".join(textwrap.fill(par, width) for par in cap.split("\n"))  # the tight box grows below the axes
    fig.text(0.01, -0.01, wrapped, fontsize=6, ha="left", va="top")
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)


def _rgb(chip, month=4):
    r = chip.refl[month][[2, 1, 0]].astype(float)  # B4, B3, B2 of July
    r = np.moveaxis(r, 0, -1)
    lo, hi = np.percentile(r, [2, 98])
    return np.clip((r - lo) / max(hi - lo, 1e-9), 0, 1)


def _over(ax, rgb, layers):
    ax.imshow(rgb)
    for L, col, lw in layers:
        b = metrics.boundary_raster(L)
        ov = np.zeros(b.shape + (4,))
        ov[b] = (*col, 1.0)
        ax.imshow(ov, interpolation="nearest")
    ax.set_xticks([]), ax.set_yticks([])


def fig_sensitivity(sel, frozen, fr, cap):
    arms = [a for a in ("A6", "Amean", "A1") if a in sel]
    fig, axs = plt.subplots(2, len(arms), figsize=(5 * len(arms), 7), squeeze=False)
    for j, a in enumerate(arms):
        s = sel[a]
        ax = s["effective_axes"]
        lens = [len(ax[n]) for n in S.ARMS[a].axes]
        f1 = np.array(s["F1"]).reshape(lens)
        med = np.array(s["median_n_pred_total"]).reshape(lens)
        ch = tuple(s["index"])
        names = list(S.ARMS[a].axes)
        if "month" in names:
            f1, med, ch = f1[ch[0]], med[ch[0]], ch[1:]
            names = names[1:]
        ni, mi, ti = names.index("N"), names.index("m0"), names.index("tau")
        new = {float(v["values"][i]) for e in frozen["arms"][a].get("extension", []) for v in [e] if v.get("values") for i in range(len(v["values"]))
               if e["axis"] == "tau"}
        cols = VIRIDIS(np.linspace(0, 0.9, len(ax["N"]) * len(ax["m0"])))
        k = 0
        for n_i in range(len(ax["N"])):
            for m_i in range(len(ax["m0"])):
                idx = [slice(None)] * 3
                idx[ni], idx[mi] = n_i, m_i
                axs[0, j].plot(ax["tau"], f1[tuple(idx)], color=cols[k], lw=0.9)
                axs[1, j].plot(med[tuple(idx)], f1[tuple(idx)], color=cols[k], lw=0.9)
                k += 1
        for v in new:
            axs[0, j].axvline(v, color="0.8", lw=0.4)
        mx = f1.max()
        pl = np.argwhere(f1 >= mx - 0.01)
        axs[0, j].plot([ax["tau"][p[ti]] for p in pl], [f1[tuple(p)] for p in pl], "o", mfc="none", mec="k", ms=3, lw=0)
        axs[0, j].plot([ax["tau"][ch[ti]]], [f1[ch]], "*", color="r", ms=11)
        axs[1, j].plot([med[ch]], [f1[ch]], "*", color="r", ms=11)
        axs[0, j].set_xscale("log"), axs[1, j].set_xscale("log")
        axs[0, j].set_title(f"{a}" + (f" (month {sel[a]['chosen']['month']})" if a == "A1" else "") + ": masked F1 vs tau (1 = perfect)", fontsize=8)
        axs[1, j].set_xlabel("median n_pred_total"), axs[1, j].set_ylabel("masked F1"), axs[0, j].set_xlabel("tau")
    save(fig, fr / "val-sensitivity.png", cap + " Star: chosen; circles: plateau within 0.01; grey lines: extension tau values. " + MASKED_ONLY + " " + C1)


def fig_months(sel, cap, fr):
    fig, ax = plt.subplots(figsize=(6, 4))
    for a, mk in (("A1", "o-"), ("E1", "s--")):
        if a in sel:
            s = sel[a]
            lens = [len(s["effective_axes"][n]) for n in S.ARMS[a].axes]
            f1 = np.array(s["F1"]).reshape(lens)
            ax.plot(range(6), f1.reshape(6, -1).max(axis=1), mk, label=f"{a} best per month", color=VIRIDIS(0.2 if a == "A1" else 0.6))
    for a, c in (("A6", 0.0), ("Amean", 0.4), ("C6", 0.8)):
        if a in sel:
            ax.axhline(sel[a]["F1_chosen"], color=VIRIDIS(c), ls=":", label=f"{a} chosen")
    ax.set_xticks(range(6), ["Mar", "Apr", "May", "Jun", "Jul", "Aug"]), ax.set_ylabel("masked F1 (1 = perfect)")
    ax.legend(fontsize=6)
    save(fig, fr / "val-months.png", cap + " " + MASKED_ONLY + " " + C1)


def fig_size_bins(tables, cap, fr):
    t5 = tables["T5"]
    arms = list(t5["arms"])
    fig, ax = plt.subplots(figsize=(8, 4))
    w = 0.8 / len(arms)
    for i, a in enumerate(arms):
        v = [t5["arms"][a][f"recall_{b}"] for b in t5["n_b"]]
        ax.bar(np.arange(4) + i * w, [x[0] for x in v], w, yerr=[[x[0] - x[1] for x in v], [x[2] - x[0] for x in v]],
               color=VIRIDIS(i / max(len(arms) - 1, 1)), label=a, capsize=1)
    ax.set_xticks(np.arange(4) + 0.4, [f"{b} (n_b={t5['n_b'][b]})" for b in t5["n_b"]])
    ax.set_ylabel("recall (1 = perfect)"), ax.legend(fontsize=5, ncol=4)
    save(fig, fr / "val-size-bins.png", cap + " " + C1)


def fig_examples(P, scored, frozen, pred_dir, loader, cap, fr):
    pick = np.random.default_rng(20261201).choice(sorted(scored), size=min(4, len(scored)), replace=False)
    arms = [a for a in ("A6", "A1", "C6", "KM", "B") if a in frozen["arms"]]
    fig, axs = plt.subplots(len(pick), len(arms) + 1, figsize=(2.6 * (len(arms) + 1), 2.6 * len(pick)), squeeze=False)
    for r, fid in enumerate(pick):
        chip, mask = io.load_chip(P.img(fid)), loader(fid)
        rgb = _rgb(chip)
        R = np.where(mask.extent, mask.field_id, 0)
        _over(axs[r, 0], rgb, [(R, (1, 1, 1), 1)]), axs[r, 0].set_title(f"{fid} reference", fontsize=6)
        for c, a in enumerate(arms, 1):
            _over(axs[r, c], rgb, [(R, (1, 1, 1), 1), (report._load_pred(pred_dir, a, fid), (1, 0, 0), 1)])
            axs[r, c].set_title(a, fontsize=6)
    save(fig, fr / "val-examples.png", cap + " White: reference boundaries; red: predicted boundaries. " + C1)


def stress_chip(per_parcel, scored):
    best = None
    for ci, fid in enumerate(scored):
        m = (per_parcel["chip"] == ci) & ~per_parcel["frame"]
        if m.sum() >= 20:
            med = float(np.median(per_parcel["area_px"][m]))
            if best is None or (med, fid) < (best[0], best[1]):
                best = (med, fid, ci)
    return best


def chip_count_ratio(pred, mask) -> float:
    """The tables' count ratio, (TP + FP_masked) / (TP + FN) (aggregate.METRICS), of one prediction on one chip."""
    return float(A.METRICS["count_ratio"](A.stack_tuples([metrics.score_chip(pred, mask.extent, mask.field_id)])))


def _ndvi_panel(ax, chip, month=4):
    ax.imshow(F.ndvi_stack(chip)[month], cmap="viridis", vmin=-0.2, vmax=1.0)
    ax.set_xticks([]), ax.set_yticks([])


def _stress_hist(ax, ra, pa):
    bins = np.logspace(0, 4.9, 25)
    ax.hist(ra, bins=bins, color=VIRIDIS(0.2), alpha=0.8, label="reference parcels")
    ax.hist(pa, bins=bins, color=VIRIDIS(0.7), alpha=0.6, label="A6 segments")
    for e in (50, 200, 1000):
        ax.axvline(e, color="k", lw=0.6, ls=":")
    ax.set_xscale("log"), ax.legend(fontsize=6), ax.set_xlabel("area (px); dotted: size-bin edges 50, 200, 1000")


def fig_stress(P, per_parcel, scored, frozen, pred_dir, loader, cap, fr, stress=False):
    """stress=False: the French validation stress chip (val-stress.png, Tier 1). stress=True: the Slovenian figure of
    Section 9.6 (stress-si.png): true colour, NDVI, frozen A6 alone, predicted over reference boundaries, count ratio and
    area histograms; qualitative; its own caption. The two never share a file name."""
    b = stress_chip(per_parcel, scored)
    if b is None:
        return False
    _, fid, ci = b
    chip, mask = io.load_chip(P.img(fid)), loader(fid)
    rgb = _rgb(chip)
    R = np.where(mask.extent, mask.field_id, 0)
    m = (per_parcel["chip"] == ci) & ~per_parcel["frame"]
    ra = per_parcel["area_px"][m]
    L6 = report._load_pred(pred_dir, "A6", fid)
    pa = np.bincount(L6.ravel())[1:]
    pa = pa[pa > 0]
    ratio = chip_count_ratio(L6, mask)
    if stress:
        fig, axs = plt.subplots(2, 3, figsize=(11, 7.4))
        fig.suptitle(f"QUALITATIVE: one chip ({fid}), out-of-distribution; not a result", fontsize=9)
        _over(axs[0, 0], rgb, []), axs[0, 0].set_title(f"{fid} true colour (July B4/B3/B2)", fontsize=7)
        _ndvi_panel(axs[0, 1], chip), axs[0, 1].set_title("NDVI, July (viridis, -0.2 to 1)", fontsize=7)
        _over(axs[0, 2], rgb, [(L6, (1, 0, 0), 1)]), axs[0, 2].set_title("frozen A6 alone (red: predicted boundaries)", fontsize=7)
        _over(axs[1, 0], rgb, [(R, (1, 1, 1), 1), (L6, (1, 0, 0), 1)])
        axs[1, 0].set_title("frozen A6 (red) over reference (white) boundaries", fontsize=7)
        _stress_hist(axs[1, 1], ra, pa)
        axs[1, 2].axis("off")
        axs[1, 2].text(0, 0.5, f"count ratio, frozen A6 on this chip (the tables' definition,\n(TP + FP_masked) / (TP + FN); 1 = right count): {ratio:.2f}\n"
                       f"{len(ra)} non-frame reference parcels; median area {np.median(ra):.0f} px\n"
                       f"{len(pa)} A6 segments\nQualitative figure; scores are in the stress table.", fontsize=8)
        save(fig, fr / "stress-si.png", STRESS_CAPTION + ". Qualitative: the chip is chosen by the pinned rule (smallest median area of "
             "non-frame parcels, ties to the lowest file_id); no number on this figure is a result. " + cap)
        return True
    arms = [a for a in ("A6", "A1", "C6") if a in frozen["arms"]]
    fig, axs = plt.subplots(2, 3, figsize=(11, 7))
    _over(axs[0, 0], rgb, []), axs[0, 0].set_title(f"{fid} true colour", fontsize=7)
    _over(axs[0, 1], rgb, [(R, (1, 1, 1), 1)]), axs[0, 1].set_title("reference boundaries", fontsize=7)
    cols = {"A6": (1, 0, 0), "A1": (1, 0.8, 0), "C6": (0, 0.8, 1)}
    _over(axs[0, 2], rgb, [(R, (1, 1, 1), 1)] + [(report._load_pred(pred_dir, a, fid), cols[a], 1) for a in arms])
    axs[0, 2].set_title("A6 red, A1 yellow, C6 cyan over reference", fontsize=7)
    _stress_hist(axs[1, 0], ra, pa)
    axs[1, 1].axis("off")
    axs[1, 1].text(0, 0.5, f"count ratio (the tables' definition, frozen A6 on this chip; 1 = right count): {ratio:.2f}\n"
                   f"{len(ra)} non-frame reference parcels; median area {np.median(ra):.0f} px", fontsize=8)
    axs[1, 2].axis("off")
    save(fig, fr / "val-stress.png", "France validation chip chosen by a fixed rule that reads validation labels; parameters frozen; "
         "selection data, not a result; French parcels, not the smallholder case. " + cap + " " + C1)
    return True


def fig_forest(tables, cap, fr):
    rows = []
    if "h1_four" in tables:
        h = tables["h1_four"]
        for k in ("tile_masked", "tile_unmasked", "block_masked", "block_unmasked"):
            rows.append((f"H1 A6-A1 {k}", h[k]["point"], h[k]["lo"], h[k]["hi"], False))
    for r in tables.get("holm", {}).get("rows", []):
        for mode in ("masked", "unmasked"):
            m = r[mode]
            rows.append((f"Holm {r['a']}-{r['b']} {mode}", m["point"], m["lo"], m["hi"], True))
    for r in tables["descriptive"]["rows"]:
        for mode in ("masked", "unmasked"):
            m = r[mode]
            rows.append((f"{r['a']}-{r['b']} {mode}", m["point"], m["lo"], m["hi"], False))
    fig, ax = plt.subplots(figsize=(7, 0.22 * len(rows) + 1.5))
    for i, (n, p, lo, hi, holm) in enumerate(rows):
        ax.plot([lo, hi], [i, i], color=VIRIDIS(0.1 if holm else 0.6), lw=2)
        ax.plot([p], [i], "o", color="k", ms=3)
    ax.axvline(0, color="r", lw=0.6)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=5), ax.invert_yaxis()
    ax.set_xlabel("paired delta F1 (signed difference; 0 = no difference); dark: Holm family")
    save(fig, fr / "val-forest.png", cap + " Descriptive rows: no multiplicity correction. " + C1)


def fig_hero(P, scored, loader, cap, fr, lf):
    p = P.root / "results" / "phase0" / "separability_pairs_v2.csv"
    if not p.exists():
        return False
    rows = [r for r in csv.DictReader(open(p)) if r["qualifies_primary"] == "1"]
    rows.sort(key=lambda r: (float(r["b_NDVI6"]), r["chip"], int(r["f"]), int(r["g"])))
    mid = (len(rows) - 1) // 2
    cand = [r for r in rows[mid::-1] + rows[mid + 1:] if r["chip"] in set(lf)]
    if not cand:
        return False
    r = cand[0]
    fid = r["chip"]
    chip, mask = io.load_chip(P.img(fid)), loader(fid)
    stack = F.ndvi_stack(chip)
    R = np.where(mask.extent, mask.field_id, 0).astype(np.int32)
    traj = xlayer.label_trajectories(stack, R)
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.6))
    for lab, c in ((int(r["f"]), 0.2), (int(r["g"]), 0.7)):
        if lab in traj.coords["label"].values:
            axs[0].plot(range(6), traj.sel(label=lab).values, "o-", color=VIRIDIS(c), label=f"parcel {lab}")
    axs[0].set_xticks(range(6), ["Mar", "Apr", "May", "Jun", "Jul", "Aug"]), axs[0].set_ylabel("mean NDVI"), axs[0].legend(fontsize=6)
    _over(axs[1], _rgb(chip), [(R, (1, 1, 1), 1)])
    axs[1].set_title(f"{fid}: parcels {r['f']} and {r['g']}", fontsize=7)
    save(fig, fr / "val-hero.png", "Oracle wording (R12/R25): reference parcels were used to pick the pair; the figure shows that two adjacent "
         "fields can differ in their six-date NDVI trajectory. " + cap)
    return True


def fig_label_ceiling(P, scored, frozen, pred_dir, loader, cap, fr):
    if "A6" not in frozen["arms"]:
        return False
    U, M = {}, {}
    for fid in scored:
        mask = loader(fid)
        refs, preds = metrics.object_tables(report._load_pred(pred_dir, "A6", fid), mask.extent, mask.field_id)
        v = [p for p in preds if p["status"] == "void"]
        f = [r for r in refs if r["status"] == "FN"]
        U[fid] = (sum(p["area_px"] for p in v), max(v, key=lambda p: (p["area_px"], -p["label"]))["label"] if v else None)
        M[fid] = (sum(r["area_px"] for r in f), max(f, key=lambda r: (r["area_px"], -r["field_id"]))["field_id"] if f else None)
    topU = sorted(scored, key=lambda f: (-U[f][0], f))[:3]
    topM = sorted(scored, key=lambda f: (-M[f][0], f))[:3]
    fig, axs = plt.subplots(2, 3, figsize=(9, 6))
    for row, (name, tops, D) in enumerate((("A6 predictions on undeclared land (U)", topU, U), ("missed reference parcels (M)", topM, M))):
        for c, fid in enumerate(tops):
            chip, mask = io.load_chip(P.img(fid)), loader(fid)
            L6 = report._load_pred(pred_dir, "A6", fid)
            R = np.where(mask.extent, mask.field_id, 0)
            lab = D[fid][1]
            src = (L6 == lab) if row == 0 else (R == lab)
            cy, cx = (np.argwhere(src).mean(axis=0) if src.any() else (128, 128))
            y0, x0 = int(np.clip(round(cy) - 32, 0, 192)), int(np.clip(round(cx) - 32, 0, 192))
            sl = (slice(y0, y0 + 64), slice(x0, x0 + 64))
            _over(axs[row, c], _rgb(chip)[sl], [(R[sl], (1, 1, 1), 1), (L6[sl], (1, 0, 0), 1)])
            axs[row, c].set_title(f"{fid} {name.split(' (')[1][:-1]}={D[fid][0]} px", fontsize=6)
    save(fig, fr / "val-label-ceiling.png", "Left to right by largest U and M (ties by file_id), 64 x 64 crops. Predictions on undeclared "
         "land and missed parcels; this does not assert that the labels are wrong. " + cap)
    return True


def fig_strata(tables, cap, fr):
    if "strata" not in tables:
        return False
    rows = tables["strata"]["rows"]
    fig, ax = plt.subplots(figsize=(5, 3.5))
    d = np.array([r["delta"] for r in rows])
    ax.bar(range(3), d, yerr=[d - [r["lo"] for r in rows], [r["hi"] for r in rows] - d], color=VIRIDIS([0.2, 0.5, 0.8]), capsize=2)
    ax.axhline(0, color="r", lw=0.6)
    ax.set_xticks(range(3), ["low contrast", "mid", "high contrast"]), ax.set_ylabel("delta recall A6 - A1 (signed)")
    ax.set_title("EXPLORATORY", fontsize=8)
    save(fig, fr / "val-strata.png", cap + " EXPLORATORY; never qualifies H1. " + C1)
    return True


def fig_pca(P, lf, scored, cap, fr, pred_chip):
    idx = skarms.pca_sample_indices()
    rows = []
    for fid in lf:
        st = F.ndvi_stack(io.load_chip(P.img(fid)))
        rows.append(st.reshape(6, -1).T[idx])
    res = skarms.pca_ndvi(np.concatenate(rows))
    fig, axs = plt.subplots(1, 5, figsize=(16, 3.2))
    axs[0].bar(range(6), res["explained_variance_ratio"], color=VIRIDIS(0.4)), axs[0].set_title("explained variance ratio", fontsize=7)
    for i in range(3):
        axs[1].plot(range(6), res["components"][i], "o-", color=VIRIDIS(i / 3), label=f"PC{i + 1}")
    axs[1].set_xticks(range(6), ["Mar", "Apr", "May", "Jun", "Jul", "Aug"]), axs[1].legend(fontsize=6), axs[1].set_title("loadings by month", fontsize=7)
    st = F.ndvi_stack(io.load_chip(P.img(pred_chip)))
    X = st.reshape(6, -1).T - res["mean"]
    for i in range(3):
        axs[2 + i].imshow((X @ res["components"][i]).reshape(256, 256), cmap="viridis"), axs[2 + i].set_title(f"{pred_chip} PC{i + 1} score", fontsize=7)
        axs[2 + i].set_xticks([]), axs[2 + i].set_yticks([])
    save(fig, fr / "val-pca.png", f"PCA of raw six-date NDVI, {len(lf)} LF chips x {len(idx)} pixels; images only, feeds no arm. " + cap)


def fig_k_curves(tables, cap, fr):
    kc = tables.get("k_curves")
    if not kc:
        return False
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.6))
    for j, arm in enumerate(("KM", "GMM")):
        if arm not in kc:
            continue
        d = kc[arm]
        f1 = np.array(d["F1_masked"])
        ai = d["a"].index(d["chosen"]["a"])
        axs[j].plot(d["k"], f1[:, ai], "o-", color=VIRIDIS(0.3), label=f"a = {d['chosen']['a']} (chosen)")
        axs[j].plot(d["k"], f1[:, 0], "s--", color=VIRIDIS(0.7), label="a = 1")
        axs[j].axvline(d["chosen"]["k"], color="r", lw=0.6)
        if d.get("label_free_k"):
            axs[j].axvline(d["label_free_k"], color="k", ls=":", lw=0.8)
        axs[j].set_title(f"{arm}: masked F1 vs k (red: labelled argmax; dotted: label-free k)", fontsize=7), axs[j].legend(fontsize=6)
    if "KM" in kc and "mean_silhouette" in kc["KM"]:
        axs[2].plot(kc["KM"]["silhouette_k"], kc["KM"]["mean_silhouette"], "o-", color=VIRIDIS(0.5), label="KM mean silhouette (higher better)")
    if "GMM" in kc and "summed_bic" in kc["GMM"]:
        ax2 = axs[2].twinx()
        ax2.plot(range(2, 2 + len(kc["GMM"]["summed_bic"])), kc["GMM"]["summed_bic"], "s--", color=VIRIDIS(0.9), label="GMM summed BIC (lower better)")
    axs[2].legend(fontsize=6, loc="upper left")
    save(fig, fr / "val-k-curves.png", cap + " " + MASKED_ONLY + " " + C1)
    return True


def fig_skw(P, tables, scored, pred_dir, cap, fr):
    if "skw_agreement" not in tables:
        return False
    s = tables["skw_agreement"]
    fid = scored[0]
    chip = io.load_chip(P.img(fid))
    fig, axs = plt.subplots(1, 4, figsize=(14, 3.4))
    axs[0].hist(s["vi"], bins=20, color=VIRIDIS(0.3)), axs[0].set_title("VI(A6, SKW), 0 = identical", fontsize=7)
    axs[1].hist(s["ari"], bins=20, color=VIRIDIS(0.7)), axs[1].set_title("ARI(A6, SKW), 1 = identical", fontsize=7)
    _over(axs[2], _rgb(chip), [(report._load_pred(pred_dir, "A6", fid), (1, 0, 0), 1)]), axs[2].set_title(f"{fid} A6", fontsize=7)
    _over(axs[3], _rgb(chip), [(report._load_pred(pred_dir, "SKW", fid), (0, 0.8, 1), 1)]), axs[3].set_title("SKW", fontsize=7)
    save(fig, fr / "val-skw.png", cap)
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--frozen", default=None)
    ap.add_argument("--fig-root", default=None)
    ap.add_argument("--stress", action="store_true")
    ap.add_argument("--stress-root", default=None)
    args = ap.parse_args(argv)
    P = protocol.paths_from(args)
    fr = Path(args.fig_root) if args.fig_root else P.root / "results" / "figures" / "full"
    fr.mkdir(parents=True, exist_ok=True)
    fpath = Path(args.frozen) if args.frozen else P.cfg / "frozen.json"
    protocol.require_touch(P.root, "R27" if args.stress else "R25")
    try:
        frozen = frozen_run.verify_frozen(P.root, fpath, P.out, cfg=P.cfg, worklog=P.worklog)
    except protocol.ProtocolError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    loader = report.make_mask_loader(P)
    if args.stress:
        sr = Path(args.stress_root) if args.stress_root else P.root / "results" / "stress"
        info = json.loads((sr / "stress_set.json").read_text())
        pp = dict(np.load(sr / "per_parcel.npz"))
        ok = fig_stress(P, pp, info["stress_chips"], frozen, sr / "predictions", loader,
                        f"Out-of-distribution, fragmented, Slovenian train chips, French-frozen, never used for selection ({len(info['stress_chips'])} chips).",
                        fr, stress=True)  # writes stress-si.png itself; never touches val-stress.png
        print("stress-si.png", ok)
        return 0
    cs = S.load_chipsets(P.root, P.cfg / "chipsets.json")
    scored, lf = cs["scored"]["ids"], cs["lf"]["ids"]
    sel = json.loads((P.out / "selection.json").read_text())["arms"]
    tables = json.loads((P.out / "tables.json").read_text())
    pp = dict(np.load(P.out / "per_parcel.npz"))
    pred_dir = P.out / "predictions"
    meta = tables["T1"]["meta"]
    cap = caption(meta["n_chips"], meta["n_scored_reference_parcels"])
    done = {}
    fig_sensitivity(sel, frozen, fr, cap), fig_months(sel, cap, fr), fig_size_bins(tables, cap, fr)
    fig_examples(P, scored, frozen, pred_dir, loader, cap, fr)
    done["val-stress"] = fig_stress(P, pp, scored, frozen, pred_dir, loader, cap, fr)
    fig_forest(tables, cap, fr)
    done["val-hero"] = fig_hero(P, scored, loader, cap, fr, lf)
    done["val-label-ceiling"] = fig_label_ceiling(P, scored, frozen, pred_dir, loader, cap, fr)
    done["val-strata"] = fig_strata(tables, cap, fr)
    if "KM" in frozen["arms"] or "GMM" in frozen["arms"] or "SKW" in frozen["arms"]:
        fig_pca(P, lf, scored, cap, fr, scored[0])
        done["val-k-curves"] = fig_k_curves(tables, cap, fr)
        done["val-skw"] = fig_skw(P, tables, scored, pred_dir, cap, fr)
    print("figures written to", fr, {k: v for k, v in done.items()}, sorted(p.name for p in fr.glob("*.png")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
