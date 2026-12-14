"""Markdown renderer for the worked maths. Pure: takes the values dict (as stored in values.json), returns text.

Every number in the text is formatted from the values; nothing is typed by hand. Operands of a displayed equation
are printed to 6 significant figures (more where a difference cancels digits, and 3 decimals for the log-likelihood inside the BIC equation, 2 decimals for -2 ln L, p ln n and the BIC) so that each printed equation recomputes in its last printed digit from its printed operands.
"""
from __future__ import annotations

import re

SQ6 = "\\sqrt{6}"


def fm(x, sig=6):
    """A number as LaTeX (no dollar signs). Integers exact, floats to 6 s.f., exponents as \\times 10^{n}."""
    if x is None:
        return "\\text{n/a}"
    if isinstance(x, bool):
        return "\\text{true}" if x else "\\text{false}"
    if isinstance(x, int):
        return str(x)
    x = float(x)
    if x == 0:
        return "0"
    if x == int(x) and abs(x) < 1e9:
        return str(int(x))
    s = f"{x:.{sig}g}"
    if "e" in s:
        m, e = s.split("e")
        return f"{m}\\times 10^{{{int(e)}}}"
    return s


def fi(x):
    """Stored band value: exact integer when integral."""
    return str(int(x)) if float(x) == int(x) else fm(x, 6)


def tx(x, sig=6):
    return "$" + fm(x, sig) + "$"


def f2d(x):
    """A large number with exactly two decimals (BIC)."""
    return f"{float(x):.2f}"


def f3d(x):
    """A large number with three decimals (log-likelihood and the terms of the BIC sum: a two-decimal ln L would put the
    last digit of -2 ln L + p ln n up to 0.01 out)."""
    return f"{float(x):.3f}"


def de(x):
    return f"{float(x):.1e}"


def vec(a, sig=6):
    return "\\left(" + ",\\ ".join(fm(v, sig) for v in a) + "\\right)"


def mat(M, sig=6):
    return "\\begin{bmatrix}" + " \\\\ ".join(" & ".join(fm(v, sig) for v in row) for row in M) + "\\end{bmatrix}"


def pn(x):
    """A number for use after a minus sign: negatives are parenthesised."""
    return f"({fm(x)})" if float(x) < 0 else fm(x)


def pn7(x):
    """Like pn, at 10 significant figures."""
    return f"({fm(x, 10)})" if float(x) < 0 else fm(x, 10)


def cell(c):
    return str(c).replace("|", "\\|")


def tbl(head, rows):
    out = ["| " + " | ".join(cell(h) for h in head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def xc(c):
    """One cross-check line."""
    name = c["name"]
    st = "PASS" if c["pass"] else "FAIL"
    role = c.get("role", "anchor")
    word = {"anchor": "cross-check", "identity": "identity check", "reimpl": "reimplementation check"}[role]
    l1, l2 = {"anchor": ("pipeline value", "hand value"), "identity": ("left side", "right side"),
              "reimpl": ("reimplementation value", "hand value")}[role]
    if c["kind"] == "exact":
        h, p = c["hand"], c["pipeline"]
        if isinstance(h, dict):
            return f"**{word}:** {name}: exact equality of all {h['shape']} entries (sha256 {h['sha256'][:12]}), {st}"
        return f"**{word}:** {name}: {l1} = {p}, {l2} = {h}, exact equality, {st}"
    h, p = c["hand"], c["pipeline"]
    if c.get("n", 1) == 1 and isinstance(h, (int, float, list)):
        if isinstance(h, list):
            h, p = h[0], p[0]
        return (f"**{word}:** {name}: {l1} = {tx(p)}, {l2} = {tx(h)}, "
                f"|diff| = {de(c['abs_diff'])}, {st}")
    n = c.get("n", 1)
    return (f"**{word}:** {name}: over {n} values (the first {len(h)} are stored in values.json), max |diff| = {de(c['abs_diff'])} "
            f"(max relative-above-1 diff {de(c['rel_diff'])}), {st}")


def xcs(sec):
    return "\n\n".join(xc(c) for c in sec["crosschecks"]) + "\n"


def render(V):
    out = []
    w = out.append
    meta = V["meta"]
    fid = meta["chip_id"]
    pr = meta["params"]
    A, B, B2, Cc, D, ER, EB, Fs, F2, G = (V[k] for k in ("a", "b", "b2", "c", "d", "e_resp", "e_bic", "f", "f2", "g"))
    P = [q for q in A["intermediates"]["pixels"]]
    P1 = P[0]

    w(f"# Worked maths: the clustering formulas with real values from chip {fid}\n")
    w(f"**Notice.** {meta['selection_numbers_notice']} The chip is {fid}, from the validation split of the "
      "AI4Boundaries dataset. It was chosen by a fixed rule, not by eye: "
      f"`{meta['chip_rule']}` over the 255 scored validation chip ids, seed {meta['seed']}. The parameters are the "
      "frozen ones of `configs/frozen_v3.json`; nothing here was tuned. The purpose is to show that the formulas "
      "written on the poster are the formulas the code computes: each by-hand number is reproduced from the raw "
      "values and then compared with the pipeline's own output.\n")
    w("## Data\n")
    w("The data are the France validation chips of AI4Boundaries, an open dataset of Sentinel-2 imagery with field-parcel references "
      "(Earth System Science Data 15, 317, 2023; https://essd.copernicus.org/articles/15/317/2023/; licence CC BY 4.0; "
      "contains modified Copernicus Sentinel data 2019). Each chip is 256 by 256 pixels at 10 m (EPSG:3035) with six monthly steps "
      f"dated {', '.join(A['inputs']['dates'])} (day offsets {', '.join(str(int(o)) for o in A['inputs']['offsets'])}). The dataset "
      "authors built the monthly composites from Sentinel-2 L2A with a cloud mask, Hampel filtering, linear interpolation, "
      "Savitzky-Golay smoothing and a monthly median, which is why the stored reflectances (times 10000) carry fractions. "
      "Bands B2, B3, B4 and B8 are stored; the pipeline recomputes NDVI from B4 and B8 and does not use the shipped NDVI layer. "
      "No label of any kind is read in this document.\n")
    w("## Notation\n")
    w(tbl(["symbol", "meaning"], [
        ["$p$", "a pixel, index $i = 256\\,\\text{row} + \\text{col}$"],
        ["$\\text{NDVI}_t(p)$", "$(B8_t-B4_t)/(B8_t+B4_t)$, $t=1..6$ (1 March to 1 August 2019)"],
        ["$f(p),\\ x_i$", "feature vector $\\text{NDVI}(p)/\\sqrt{6}\\in\\mathbb{R}^6$. Write $x_i=f(p_i)$: $x$ is the same vector, used where a clustering step takes it as input. All distances, inertias, log-densities, "
                   "$\\tau$ and $V$ below are in these $f$ units. $\\lVert f(p)-f(q)\\rVert^2$ is the mean squared NDVI difference."],
        ["$r$", "$\\max f-\\min f$ over all pixels and the six channels"],
        ["$S$", "SLIC grid step; $m_0$ the compactness; $N$ the requested number of superpixels"],
        ["$n_R,\\ s_R$", "pixel count and feature sum of a region $R$; mean $\\mu_R=s_R/n_R$"],
        ["$\\Delta(a,b)$", "Ward increment of merging regions $a$ and $b$"],
        ["$\\tau$", "Ward stopping threshold (f units)"],
    ]))
    w("")
    w("Arms used: " + f"A6-LF (N={pr['A6-LF']['N']}, m0={fm(pr['A6-LF']['m0'])}, tau={fm(pr['A6-LF']['tau'])}), "
      f"A6 (N={pr['A6']['N']}, m0={fm(pr['A6']['m0'])}, tau={fm(pr['A6']['tau'])}), "
      f"KM-LF (k={pr['KM-LF']['k']}, a={pr['KM-LF']['a']}), GMM-LF (k={pr['GMM-LF']['k']}, a={pr['GMM-LF']['a']}). "
      "The label-free rows are used for the hand work because their whole chain is unsupervised. The label-free "
      "criteria differ by arm: A6-LF selects by the Espindola criterion (section f2), KM-LF by mean silhouette "
      "(section f), GMM-LF by BIC (section e). One chip only illustrates the per-chip term; the actual rule aggregates "
      "over the 269 label-free chips, and each section cites that aggregate from `lf_selection.json` and re-derives it "
      "from the stored label-free criteria.\n")

    # ---------------------------------------------------------------------------------------- a
    w("## (a) The feature vector of a pixel\n")
    pix = ", ".join(f"$P_{j+1}$ = pixel {q['index']} (row {q['row']}, column {q['col']})" for j, q in enumerate(P))
    w("The worked pixels are the first three entries of the fixed silhouette sample (`default_rng(20261201).choice(65536, 5000, "
      f"replace=False)`): {pix}.\n")
    w("$$\\text{NDVI}_t=\\frac{B8_t-B4_t}{B8_t+B4_t},\\qquad x=\\frac{1}{\\sqrt{6}}\\left(\\text{NDVI}_1,\\dots,\\text{NDVI}_6\\right)$$\n")
    w("The division is done in float64 and the result is then rounded to float32, as `io.ndvi` does; the table shows the "
      "rounded NDVI.\n")
    for j, q in enumerate(P):
        w(f"**$P_{j+1}$**\n")
        rows = []
        for t in range(6):
            note = "" if q["valid"][t] else f"invalid ({q['reason'][t]})"
            rows.append([t + 1, A["inputs"]["dates"][t], fi(q["b4"][t]), fi(q["b8"][t]), tx(q["ndvi"][t]), note or "valid"])
        w(tbl(["t", "date", "B4", "B8", "NDVI", "status"], rows))
        w("")
        if q["interp"]:
            for ip in q["interp"]:
                if ip["held"]:
                    w(f"Month {ip['month']+1} is held at the nearest valid value, {tx(ip['value'])}.\n")
                else:
                    w("$$\\text{NDVI}(t_m)=\\text{NDVI}(t_a)+\\frac{t_m-t_a}{t_b-t_a}\\left(\\text{NDVI}(t_b)-\\text{NDVI}(t_a)\\right)="
                      f"{fm(ip['ndvi_a'])}+\\frac{{{fm(ip['t_m'])}-{fm(ip['t_a'])}}}{{{fm(ip['t_b'])}-{fm(ip['t_a'])}}}"
                      f"\\left({fm(ip['ndvi_b'])}-{fm(ip['ndvi_a'])}\\right)={fm(ip['value'])}$$\n")
        t0 = 0
        w(f"For month 1: $$\\text{{NDVI}}_1=\\frac{{{fi(q['b8'][t0])}-{fi(q['b4'][t0])}}}{{{fi(q['b8'][t0])}+{fi(q['b4'][t0])}}}"
          f"={fm(q['ndvi'][t0])}$$\n")
        w(f"$$x(P_{j+1})=\\frac{{1}}{{{SQ6}}}{vec(q['ndvi'])}={vec(q['x'])}$$\n")
    if A["result"]["n_invalid_months_in_P"] == 0:
        w("None of the three pixels has an invalid month, so no interpolation is needed for them. The interpolation rule "
          "(linear in time over the day offsets, nearest valid value held at the ends) is checked on synthetic input in the test file.\n")
    d12 = A["intermediates"]["d12_ndvi"]
    w("Because of the factor $1/\\sqrt{6}$, the squared distance between two pixels is the mean squared NDVI difference:\n")
    w("$$\\lVert x(P_1)-x(P_2)\\rVert^2=\\frac{1}{6}\\sum_{t=1}^{6}\\left(\\text{NDVI}_t(P_1)-\\text{NDVI}_t(P_2)\\right)^2="
      f"\\frac{{1}}{{6}}\\left({' + '.join(fm(v * v) for v in d12)}\\right)={fm(A['intermediates']['dist12'])}$$\n")
    w(f"Over the whole chip $f_{{\\min}}={fm(A['result']['fmin'])}$, $f_{{\\max}}={fm(A['result']['fmax'])}$, "
      f"so $r={fm(A['result']['r'])}$. This $r$ is used in section (b).\n")
    w(xcs(A))

    # ---------------------------------------------------------------------------------------- b
    bi, bm = B["inputs"], B["intermediates"]
    st3, st12 = bi["steps"][str(bi["N"])], None
    other = [v for k, v in bi["steps"].items() if k != str(bi["N"])]
    st12 = other[0] if other else None
    w("## (b) One SLIC assignment (k-means in position and spectral space), A6-LF\n")
    w(f"SLIC is k-means on the 8-vector (row, column, six spectral values) with a restricted search window. Seeds sit on a grid "
      f"with step $S=\\mathrm{{round}}\\sqrt{{HW/N}}$ (computed {fm(st3['sqrt_HW_over_N'])}, rounded to $S={st3['S']}$, first seed at offset "
      f"{st3['start']}), giving {st3['seeds']} seeds for $N={bi['N']}$. The code passes compactness $m_0/r={fm(bi['compactness_passed'])}$ "
      f"with $r={fm(bi['r'])}$. skimage rescales the image to $[0,1]$ and multiplies by $r/m_0$, so the internal colour is "
      f"$I(p)=(f(p)-f_{{\\min}})/m_0$; the range $r$ cancels, which is why the code passes $m_0/r$. "
      f"Iteration 1 is purely spatial because the seed colours start at zero, so $\\lVert I(p)-0\\rVert^2$ is the same for every candidate centre. "
      f"The distance minimised (squared, no square root) is\n")
    w("$$D(p,k)=\\frac{(y_p-y_k)^2+(x_p-x_k)^2}{S^2}+\\lVert I(p)-c_k\\rVert^2=\\frac{\\lVert f(p)-\\mu_k\\rVert^2}{m_0^2}+\\frac{(y_p-y_k)^2+(x_p-x_k)^2}{S^2}$$\n")
    w("Each centre $k$ competes only for pixels in a window of $\\pm 2S$ around it. Ten iterations are run; the final labels "
      "come from the tenth assignment, made against the centres $C^{(9)}$ computed after the ninth. "
      f"The by-hand numbers use a numpy reimplementation of the skimage loop (`worked_maths/slic_ref.py`) that reproduces skimage's labels "
      f"on all 65536 pixels after every iteration 1 to 10.\n")
    px = bi["pixel"]
    w(f"**The pixel.** It must belong to a raw SLIC segment that the connectivity pass left unchanged. The first such pixel in the "
      f"silhouette-sample order is the sample entry number {px['position_in_idx']} (counting from 0): pixel {px['index']}, row {px['row']}, "
      f"column {px['col']}. Its feature vector is $f={vec(px['f'])}$ and its internal colour $I={vec(px['I'])}$.\n")
    w(f"{bm['n_candidates']} centres have this pixel in their window. The winner and the two runners-up:\n")
    rows = []
    for q in bm["top"]:
        rows.append([q["label"], f"({fm(q['y'])}, {fm(q['x'])})", tx(q["spatial"]), tx(q["color"]), tx(q["color_f_units"]), tx(q["D"])])
    w(tbl(["centre label", "(y_k, x_k)", "spatial term", "colour term, I-c squared norm", "same in f units, f-mu squared norm / m0^2", "D"], rows))
    w("")
    wn = bm["top"][0]
    w(f"Winner, centre {wn['label']}: centre colour $c_k={vec(wn['c_internal'])}$ (internal units), i.e. $\\mu_k=f_{{\\min}}+m_0 c_k$ "
      f"and NDVI trajectory ${SQ6}\\,\\mu_k={vec(wn['ndvi_centre'])}$.\n")
    sy, sx = wn["dy"], wn["dx"]
    w(f"$$D={'{'}\\frac{{({fm(-sy)})^2+({fm(-sx)})^2}}{{{st3['S']}^2}}{'}'}+\\lVert I-c_k\\rVert^2={fm(wn['spatial'])}+{fm(wn['color'])}={fm(wn['D'])}$$\n")
    w(f"The arg-min is centre {wn['label']}, which is the raw label of this pixel. The raw segment became superpixel {bm['final_id']} "
      f"after the connectivity pass. Raw segments: {bm['n_raw_segments']}; superpixels after the pass: {bm['n_superpixels']}; "
      f"empty segments per iteration: {bm['empty_segments_per_iteration']}.\n")
    if st12:
        w(f"For A6 (the validation-tuned arm, N={st12['N']}, same $m_0$) the same quantities are $S={st12['S']}$ and {st12['seeds']} seeds; "
          "no hand numbers are shown for it.\n")
    w(xcs(B))

    # ---------------------------------------------------------------------------------------- b2
    b2i, b2m, b2r = B2["inputs"], B2["intermediates"], B2["result"]
    w("## (b2) One SLIC centre update (the k-means step)\n")
    w(f"The centre used in (b) is the mean of the pixels that skimage's ninth assignment gave to centre {b2i['label']}:\n")
    w("$$C^{(9)}_k=\\frac{1}{n_k}\\sum_{p:\\,L^{(9)}(p)=k}\\left(y_p,\\,x_p,\\,I(p)\\right)$$\n")
    w(f"$$n_k={b2m['n_k']},\\quad \\sum y={fm(b2m['sum_y'])},\\quad \\sum x={fm(b2m['sum_x'])},\\quad \\sum I={vec(b2m['sum_I'])}$$\n")
    w(f"$$C^{{(9)}}_k=\\left({fm(b2r['y'])},\\ {fm(b2r['x'])},\\ {vec(b2r['c'])}\\right)$$\n")
    w(f"In NDVI units the centre colour is ${SQ6}(f_{{\\min}}+m_0c)={vec(b2r['ndvi'])}$. The update $C^{{(10)}}$ after the last assignment is "
      "computed by the library but never used for an assignment.\n")
    w(xcs(B2))

    # ---------------------------------------------------------------------------------------- c
    ci, cm, cr = Cc["inputs"], Cc["intermediates"], Cc["result"]
    k = ci["k"]
    w(f"## (c) One k-means assignment and one centre update (KM-LF, k={k})\n")
    w("scikit-learn `KMeans` (k-means++ start, 10 restarts, Lloyd iterations, `tol=1e-4`, seed 20261201; scikit-learn scales `tol` by the mean "
      f"per-feature variance of the data, here {de(cm['mean_feature_var'])}, to an absolute threshold of {de(cm['tol_abs'])} on the squared centre shift) is fitted on the 65536 "
      "six-dimensional pixel vectors $x_i$ (no scaling beyond the $1/\\sqrt{6}$ already in $f$). Lloyd's two steps:\n")
    w("$$j^*(x)=\\arg\\min_j\\lVert x-c_j\\rVert^2,\\qquad c_j\\leftarrow\\frac{1}{n_j}\\sum_{x\\in C_j}x$$\n")
    for j in range(k):
        w(f"$$c_{j+1}={vec(cm['centres'][j])}\\quad\\text{{(NDVI trajectory }}{SQ6}\\,c_{j+1}={vec(cm['centres_ndvi'][j])}\\text{{)}}$$\n")
    p1 = ci["pixel"]
    w(f"**Assignment of pixel {p1['index']}** ($x={vec(p1['x'])}$):\n")
    for j in range(k):
        xv, cv = p1["x"], cm["centres"][j]
        terms = [(a - b) ** 2 for a, b in zip(xv, cv)]
        w(f"$$\\lVert x-c_{j+1}\\rVert^2=\\sum_{{t=1}}^{{6}}(x_t-c_{{{j+1},t}})^2=" + " + ".join(f"({fm(a, 10)}-{pn7(b)})^2" for a, b in zip(xv, cv))
          + "=" + " + ".join(fm(q) for q in terms) + f"={fm(cm['d2_P1'][j])}$$\n")
    w(f"The smaller distance is to centre {cr['assign_P1']+1}, so the pixel is assigned to cluster {cr['assign_P1']+1}.\n")
    w("**Centre update** from the final assignment:\n")
    for j in range(k):
        w(f"$$n_{j+1}={cm['n_j'][j]},\\quad \\sum x={vec(cm['sums'][j])},\\quad \\mu_{j+1}=\\frac{{\\sum x}}{{n_{j+1}}}={vec(cm['mu'][j])}$$\n")
    w(f"The fitted centres are {'the member means to within 1e-9 (strict convergence)' if cm['strict'] else 'not exactly the member means: the last iteration stopped on the tolerance rule, so the stored centres differ slightly from the member means'} "
      f"(shift $\\sum_j\\lVert\\mu_j-c_j\\rVert^2={fm(cm['shift'])}$; `n_iter` = {cm['n_iter']}).\n")
    w(f"$$\\text{{inertia}}=\\sum_{{i=1}}^{{65536}}\\min_j\\lVert x_i-c_j\\rVert^2={fm(cr['inertia'])}$$\n")
    w(f"The KM-LF arm raster is the 4-connected components of the cluster map (minimum mapping unit a=1 changes nothing): {cr['n_segments_arm']} segments.\n")
    w(xcs(Cc))

    # ---------------------------------------------------------------------------------------- d
    di, dm, dr = D["inputs"], D["intermediates"], D["result"]
    w("## (d) One Ward merge and the $\\tau$ stopping rule (A6-LF)\n")
    w(f"The {dm['n_sp']} superpixels of (b) form a region adjacency graph (4-adjacency). Every edge carries the Ward increment\n")
    w("$$\\Delta(a,b)=\\frac{n_an_b}{n_a+n_b}\\left\\lVert\\mu_a-\\mu_b\\right\\rVert^2=\\mathrm{WCSS}(a\\cup b)-\\mathrm{WCSS}(a)-\\mathrm{WCSS}(b)$$\n")
    w("and the pair with the smallest increment is merged until one region is left; the merged mean is "
      "$\\mu_{a\\cup b}=(s_a+s_b)/(n_a+n_b)$. The log of all merges is replayed up to the first entry whose weight is at least $\\tau$. "
      f"With $\\tau={fm(di['tau'])}$: the log has {dm['K']} entries, the first entry with weight $\\ge\\tau$ is entry $k(\\tau)={dm['k_tau']}$ "
      f"(counting from 0), so the final segment count is $n_{{sp}}-k(\\tau)={dm['n_sp']}-{dm['k_tau']}={dr['segments']}$. "
      f"The weights are not monotone: {dm['non_monotone_before_k']} of the first {dm['k_tau']} entries are larger than their successor. "
      f"For all {dm['n_entries']} entries the increment recomputed from the (n, s) state of the two regions equals the logged weight, "
      f"largest relative difference {de(dm['max_rel_diff'])}.\n")
    for key, title, reg in (("merge_prev", "Last merge applied (weight below $\\tau$)", "Merged region"),
                            ("merge_stop", "First merge not applied (weight at least $\\tau$, replay stops)", "Region that would result (not applied)")):
        m = dm[key]
        w(f"**{title}**, log entry {m['t']}: regions $a$ (node {m['src']}) and $b$ (node {m['dst']}).\n")
        w(f"$$n_a={fm(m['n_a'])},\\ n_b={fm(m['n_b'])},\\quad \\mu_a={vec(m['mu_a'])},\\quad \\mu_b={vec(m['mu_b'])}$$\n")
        w(f"$$\\lVert\\mu_a-\\mu_b\\rVert^2={fm(m['dist2'])},\\qquad \\Delta=\\frac{{{fm(m['n_a'])}\\cdot {fm(m['n_b'])}}}{{{fm(m['n_a'])}+{fm(m['n_b'])}}}\\cdot {fm(m['dist2'])}={fm(m['delta'])}$$\n")
        cmp_ = "<" if m["below_tau"] else "\\ge"
        w(f"$$\\Delta={fm(m['delta'])}\\ {cmp_}\\ \\tau={fm(di['tau'])}\\ \\Rightarrow\\ \\text{{{'merge applied' if m['below_tau'] else 'stop'}}}$$\n")
        w(f"{reg}: $n={fm(m['n_ab'])}$, $\\mu_{{a\\cup b}}={vec(m['mu_ab'])}$; NDVI trajectories ${SQ6}\\mu_a={vec(m['ndvi_a'])}$, ${SQ6}\\mu_b={vec(m['ndvi_b'])}$. "
          "Direct check from pixel values:\n")
        w(f"$$\\mathrm{{WCSS}}(a\\cup b)-\\mathrm{{WCSS}}(a)-\\mathrm{{WCSS}}(b)={fm(m['wcss_ab'], 9)}-{fm(m['wcss_a'], 9)}-{fm(m['wcss_b'], 9)}={fm(m['wcss_diff'])}$$\n")
    ax = dr["aux"]
    w("Auxiliary arm A6 (validation-tuned), no hand detail:\n")
    w(tbl(["arm", "N", "m0", "tau", "n_sp", "k(tau)", "final segments"],
          [["A6-LF", di["N"], fm(di["m0"]), fm(di["tau"]), dm["n_sp"], dm["k_tau"], dr["segments"]],
           ["A6", ax["N"], fm(ax["m0"]), fm(ax["tau"]), ax["n_sp"], ax["k_tau"], ax["segments"]]]))
    w("")
    w("SKW (scikit-learn Ward on superpixel means) has the same Ward form, but each superpixel counts as one point: "
      "$n$ is the number of superpixels in a cluster and $\\mu$ is the unweighted mean of their means, not pixel-weighted as in A6 "
      "(`skarms.skw_labels` passes one row per superpixel to `AgglomerativeClustering`, and scikit-learn's `ward_tree` starts every "
      "leaf with a count of 1). It is not shown separately.\n")
    w(xcs(D))

    # ---------------------------------------------------------------------------------------- e
    ri, rm, rr = ER["inputs"], ER["intermediates"], ER["result"]
    w(f"## (e) Gaussian mixture by EM: responsibilities of a pixel and the BIC (GMM-LF, k={ri['k']})\n")
    w("A mixture of $k$ full-covariance Gaussians is initialised from the k-means partition (weights $n_j/n$, member means, member "
      "covariances plus $10^{-6}I$) and fitted by EM. The E-step gives the responsibility of component $j$ for $x$:\n")
    w("$$\\ell_j=\\ln\\pi_j+\\ln\\mathcal{N}(x\\mid\\mu_j,\\Sigma_j),\\quad \\ln\\mathcal{N}=-\\tfrac12\\left(d\\ln2\\pi+\\lVert(x-\\mu_j)^\\top L_j\\rVert^2\\right)+\\sum\\ln\\mathrm{diag}(L_j)$$\n")
    w("$$\\gamma_j(x)=\\exp\\left(\\ell_j-\\mathrm{LSE}(\\ell)\\right),\\quad \\mathrm{LSE}(\\ell)=m+\\ln\\sum_j e^{\\ell_j-m},\\ m=\\max_j\\ell_j,\\quad \\ln p(x)=\\mathrm{LSE}(\\ell)$$\n")
    w("where $\\Sigma_j^{-1}=L_jL_j^\\top$ and $\\sum\\ln\\mathrm{diag}(L_j)=-\\tfrac12\\ln|\\Sigma_j|$, $d=6$.\n")
    px = ri["pixel"]
    w(f"Pixel {px['index']}, $x={vec(px['x'])}$ (fitted model; EM ran {rm['n_iter']} iterations and "
      f"{'converged' if rm['converged'] else 'did not reach the tolerance'}):\n")
    rows = []
    for j in range(ri["k"]):
        rows.append([j + 1, tx(rm["ln_pi"][j]), tx(rm["half_logdet"][j]), tx(rm["maha"][j]), tx(rm["ln_N"][j]), tx(rm["ell"][j]), tx(rm["gamma"][j])])
    w(tbl(["j", "ln pi_j", "-1/2 ln|Sigma_j|", "Mahalanobis^2", "ln N_j", "l_j", "gamma_j"], rows))
    w("")
    w(f"$$m={fm(rm['m'])},\\quad \\sum_j e^{{\\ell_j-m}}={fm(rm['sum_exp'])},\\quad \\ln p(x)={fm(rm['m'])}+\\ln({fm(rm['sum_exp'])})={fm(rm['ln_px'])}$$\n")
    top = rm["top"]
    w(f"The largest responsibility is component {top+1}, $\\gamma_{{{top+1}}}={fm(rr['gamma_top'])}$. Its parameters:\n")
    w(f"$$\\mu_{{{top+1}}}={vec(rm['mu_top'])},\\qquad \\Sigma_{{{top+1}}}={mat(rm['cov_top'])}$$\n")
    w(xcs(ER))
    w("**BIC.** The M-step formulas ($\\pi_j=\\frac{1}{n}\\sum_i\\gamma_{ij}$, $\\mu_j=\\sum_i\\gamma_{ij}x_i/\\sum_i\\gamma_{ij}$, "
      "$\\Sigma_j$ the responsibility-weighted scatter plus $10^{-6}I$) are not shown with numbers. The model-selection score is\n")
    w("$$\\mathrm{BIC}=-2\\ln\\hat L+p\\ln n,\\qquad p=k\\frac{d(d+1)}{2}+kd+(k-1)=28k-1,\\qquad \\ln\\hat L=\\sum_{i=1}^{n}\\ln p(x_i)$$\n")
    bi_ = EB["inputs"]
    w(f"with $n={bi_['n']}$ and $\\ln n={fm(bi_['ln_n'], 8)}$ (all 65536 pixels).\n")
    rows = [[t["k"], "$" + f3d(t["lnL"]) + "$", t["p"], "$" + f2d(t["p_ln_n"]) + "$", "$" + f2d(t["minus2lnL"]) + "$", "$" + f2d(t["bic"]) + "$"]
            for t in EB["intermediates"]["table"]]
    w(tbl(["k", "ln L", "p = 28k-1", "p ln n", "-2 ln L", "BIC"], rows))
    w("")
    for t in EB["intermediates"]["table"]:
        w(f"$$k={t['k']}:\\ \\mathrm{{BIC}}=-2({f3d(t['lnL'])})+{t['p']}\\cdot{fm(bi_['ln_n'], 8)}={f2d(t['bic'])}$$\n")
    sk = EB["intermediates"]
    w("Stored BIC of this chip for every k of the search (no refitting): " + ", ".join(f"k={a}: ${f2d(b)}$" for a, b in zip(sk["stored_ks"], sk["stored_bic_chip"])) +
      f". Its minimum is at the largest k and the curve is {'still decreasing' if sk['stored_bic_chip_decreasing_at_edge'] else 'flat or rising'} at the grid edge.\n")
    w(f"**The actual GMM-LF rule** sums the BIC over the {sk['n_lf_chips']} label-free chips and takes the arg-min (first minimum wins). "
      "Summed BIC: " + ", ".join(f"k={a}: ${f2d(b)}$" for a, b in zip(sk["stored_ks"], sk["summed_bic"])) +
      f". The minimum is at k={EB['result']['k_selected']}. This is the edge of the grid (edge flag: {sk['edge']}; frozen flags: {sk['flags']}), so the choice is edge-limited. "
      f"Chips whose fit did not converge, per k: {sk['n_not_converged_per_k']}.\n")
    w(xcs(EB))

    # ---------------------------------------------------------------------------------------- f
    fi_, fm_, fr = Fs["inputs"], Fs["intermediates"], Fs["result"]
    w(f"## (f) Silhouette (KM-LF, k={fi_['k']})\n")
    w(f"Sample: the fixed {fi_['sample_size']} pixels of section (a); labels: the k-means cluster map at k={fi_['k']}; Euclidean distance in $f$ space. "
      "For a sample point $i$ in cluster $A$:\n")
    w("$$a(i)=\\frac{1}{|A|-1}\\sum_{j\\in A,\\,j\\ne i}\\lVert x_i-x_j\\rVert,\\quad b(i)=\\min_{B\\ne A}\\frac{1}{|B|}\\sum_{j\\in B}\\lVert x_i-x_j\\rVert,\\quad s(i)=\\frac{b(i)-a(i)}{\\max(a(i),b(i))}$$\n")
    px = fi_["pixel"]
    w(f"Pixel {px['index']} (sample position 0) is in cluster {fm_['cluster']+1}, which holds {fm_['n_A']} of the 5000 sample points; "
      f"the sum of its distances to them is {fm(fm_['sum_A'], 8)}.\n")
    w(f"$$a={fm(fm_['sum_A'], 8)}/({fm_['n_A']}-1)={fm(fm_['a'], 8)}$$\n")
    for q, o in fm_["others"].items():
        w(f"$$\\text{{cluster {int(q)+1}}}: |B|={o['n']},\\ \\textstyle\\sum\\lVert x_i-x_j\\rVert={fm(o['sum'], 8)},\\ \\text{{mean}}={fm(o['mean'], 8)}$$\n")
    w(f"$$b={fm(fm_['b'], 8)},\\qquad s=\\frac{{{fm(fm_['b'], 8)}-{fm(fm_['a'], 8)}}}{{\\max({fm(fm_['a'], 8)},{fm(fm_['b'], 8)})}}={fm(fr['s_P1'])}$$\n")
    w(f"The chip score is the mean of $s(i)$ over the 5000 samples: $\\bar s={fm(fr['mean_s'])}$.\n")
    w("**The actual KM-LF rule.** This chip's stored mean silhouette for each k: " +
      ", ".join(f"k={a}: {tx(b)}" for a, b in zip(fm_["stored_ks"], fm_["stored_sil_chip"])) +
      f". Averaged over the {fm_['n_chips_averaged']} label-free chips (chips with a NaN at any k dropped: {fm_['n_chips_dropped_nan']}): " +
      ", ".join(f"k={a}: {tx(b)}" for a, b in zip(fm_["stored_ks"], fm_["mean_over_lf"])) +
      f". The arg-max (first maximum wins) is k={fr['k_selected']}, the lowest k of the grid (edge: {fm_['edge']}; frozen flags: {fm_['flags']}), so this choice is edge-limited.\n")
    w(xcs(Fs))

    # ---------------------------------------------------------------------------------------- f2
    gi, gm, gr = F2["inputs"], F2["intermediates"], F2["result"]
    h = gm["hand"]
    w("## (f2) Espindola criterion (A6-LF)\n")
    w(f"The label-free choice of $(N,m_0,\\tau)$ for A6-LF minimises under-segmentation and over-segmentation together. For a labelling with "
      "segments $s$ (sizes $n_s$, total $n$), per-dimension segment means $\\mu_{s,d}$ and variances:\n")
    w("$$V=\\frac{1}{D}\\sum_{d=1}^{D}\\frac{\\sum_s n_s\\,\\mathrm{var}_{s,d}}{n},\\qquad I_d=\\frac{n_{seg}}{2|E|}\\cdot\\frac{2\\sum_{(a,b)\\in E}z_{a,d}z_{b,d}}{\\sum_s z_{s,d}^2},\\ z_{s,d}=\\mu_{s,d}-\\overline{\\mu_{\\cdot,d}},\\quad I=\\frac1D\\sum_d I_d$$\n")
    w(f"$E$ is the set of unique 4-neighbour segment pairs; $n_{{seg}}$ is the segment count. Grid index {gi['grid_index']} of {gi['n_configs']} is $(N,m_0,\\tau)=({gi['config'][0]:.0f},{fm(gi['config'][1])},{fm(gi['config'][2])})$. "
      f"With the A6-LF labelling of section (d): $n={fm(h['n_pixels'])}$, $n_{{seg}}={h['n_seg']}$.\n")
    w("Per-dimension within-segment sum $\\sum_s n_s\\mathrm{var}_{s,d}$ ($d=1..6$): $" + vec(h["within_d"]) + "$.\n")
    for q in gm["big"]:
        w(f"The largest segments contribute, e.g. segment {q['seg']+1} with $n_s={fm(q['n'])}$ pixels: $n_s\\mathrm{{var}}_{{s,d}}={vec(q['within'])}$.\n")
    w(f"$$V=\\frac{{1}}{{6}}\\sum_d\\frac{{\\sum_s n_s \\mathrm{{var}}_{{s,d}}}}{{{fm(h['n_pixels'])}}}={fm(h['V'])}$$\n")
    w(f"$|E|={h['n_edges']}$. Numerators $2\\sum_E z_az_b$: ${vec(h['num'])}$; denominators $\\sum_s z^2$: ${vec(h['den'])}$.\n")
    w(f"$$I_d=\\frac{{{h['n_seg']}}}{{2\\cdot{h['n_edges']}}}\\cdot\\frac{{\\text{{num}}_d}}{{\\text{{den}}_d}}={vec(h['I_d'])},\\qquad I={fm(h['I'])}$$\n")
    w("**Per-chip score.** Over the grid cells with $n_{seg}\\ge2$ of this chip (a cell with $n_{seg}<2$ is degenerate: it scores $F=0$ and is left out of the min and max, so the mean $\\bar F$ below includes those zeros):\n")
    w(f"$$F_c(g)=\\frac{{V_{{\\max}}-V_g}}{{V_{{\\max}}-V_{{\\min}}}}+\\frac{{I_{{\\max}}-I_g}}{{I_{{\\max}}-I_{{\\min}}}}=\\frac{{{fm(gm['Vmax'])}-{pn(gm['V_cell'])}}}{{{fm(gm['Vmax'])}-{pn(gm['Vmin'])}}}+\\frac{{{fm(gm['Imax'])}-{pn(gm['I_cell'])}}}{{{fm(gm['Imax'])}-{pn(gm['Imin'])}}}={fm(gm['Fv'])}+{fm(gm['Fi'])}={fm(gr['F_c'])}$$\n")
    w(f"**The actual A6-LF rule** averages $F_c(g)$ over the {gm['n_lf']} label-free chips and takes the arg-max, with ties (scores equal to 4 decimals) broken by the smaller median segment count and then the arm's tie keys. "
      f"At grid index {gi['grid_index']}: $\\bar F={fm(gm['Fbar_166'])}$, median segment count {fm(gm['median_nseg_166'])}; the tie set has {len(gm['tie_set'])} member(s); the arg-max with tie-break is index {gr['grid_index_selected']}. The frozen $\\tau={fm(F2['inputs']['config'][2])}$ is index {gm['tau_index']} of {gm['n_tau']} on the $\\tau$ axis, "
      f"{'an interior point, so the edge fallback is not applied' if gm['tau_interior'] else 'an end of the axis, so the edge fallback applies'}.\n")
    w(xcs(F2))

    # ---------------------------------------------------------------------------------------- g
    w("## (g) Object IoU and how it enters F1 (optional)\n")
    if not G.get("computed"):
        w(f"{G['reason']}.\n")
        w("The section opens one validation mask, which the project rules allow only after a pre-existing row in `configs/label_touch.json` and an explicit go. "
          "The match rule, for reference, is IoU $>\\frac12$, which is the same as $3|r\\cap p|>|r|+|p|$ (since $2i>r+p-i\\iff 3i>r+p$); "
          "F1 $=2TP/(2TP+FP+FN)$.\n")
    else:
        g = G["intermediates"]
        w(f"Reference field {g['r_id']}, predicted segment {g['p_id']}: $|r|={g['r']}$, $|p|={g['p']}$, $|r\\cap p|={g['i']}$.\n")
        gt = ">" if g["match"] else "\\le"
        w(f"$$\\mathrm{{IoU}}=\\frac{{{g['i']}}}{{{g['r']}+{g['p']}-{g['i']}}}={fm(g['iou'])},\\qquad 3\\cdot{g['i']}={g['lhs']}\\ {gt}\\ {g['rhs']}$$\n")
        w("The pair counts as " + ("a true positive." if g["match"] else "not a match.") + " F1 $=2TP/(2TP+FP+FN)$. No totals are printed here.\n")
        w(xcs(G))

    # ---------------------------------------------------------------------------------------- closing table
    w("## All cross-checks\n")
    rows = []
    n = 0
    cnt = {"anchor": 0, "identity": 0, "reimpl": 0}
    for key in ("a", "b", "b2", "c", "d", "e_resp", "e_bic", "f", "f2", "g"):
        for c in V[key].get("crosschecks", []):
            n += 1
            role = c.get("role", "anchor")
            cnt[role] += 1
            rows.append([n, key, c["name"].split(": ", 1)[-1], {"anchor": "pipeline anchor", "identity": "identity", "reimpl": "reimplementation"}[role],
                         c["kind"], de(c["abs_diff"]), "PASS" if c["pass"] else "FAIL"])
    w(tbl(["#", "section", "check", "role", "kind", "max abs diff", "result"], rows))
    w("")
    w(f"{n} checks, all pass: {V['all_pass']}. Of these, {cnt['anchor']} compare the hand value with real pipeline, library or "
      f"stored-data output (pipeline anchors), {cnt['reimpl']} compare it with the numpy reimplementation of skimage's SLIC "
      f"(`slic_ref.py`, itself anchored to skimage by the exact label checks in section b), and {cnt['identity']} are identity or "
      "constant checks (algebraic identities, one quantity computed twice, or a fixed constant) that carry no pipeline evidence.\n")
    return "\n".join(out)


def check_latex(md: str) -> list[str]:
    """Problems with delimiters: unbalanced $$ or $, unbalanced braces or \\left/\\right, NaN."""
    bad = []
    if md.count("$$") % 2:
        bad.append("odd number of $$")
    stripped = md.replace("$$", "")
    if stripped.count("$") % 2:
        bad.append("odd number of $")
    for m in re.finditer(r"\$\$(.+?)\$\$", md, flags=re.S):
        body = m.group(1)
        if body.count("{") != body.count("}"):
            bad.append("unbalanced braces in: " + body[:60])
        if len(re.findall(r"\\left(?![a-zA-Z])", body)) != len(re.findall(r"\\right(?![a-zA-Z])", body)):
            bad.append("unbalanced left/right in: " + body[:60])
    if re.search(r"\bnan\b|\\text\{n/a\}|\binf\b", md):
        bad.append("NaN or n/a in text")
    return bad
