"""Part A image panels and curve JSON for /method/. Reads only the image files (.nc) of the tiles it names and the
demo database (read-only) to list the validation tiles with a map layer. No label, mask or reference layer is opened.
Frozen settings of configs/frozen_v3.json, through the existing src/fieldseg functions, read-only."""
import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vizdata.common import (MONTHS, PALETTE, add_paths, fnv1a, hex_rgb, open_ro, rnd, sha256_file,  # noqa: E402
                            viridis_rgb, write_json, write_png)

TILE = "FR_49917"
WORKED_TILE = "FR_69573"
MIN_PX, MIN_BORDER, MAX_JULY_GAP = 200, 20, 0.03
JULY = 4
CROP = 128
VIOLET, YELLOW = "#6a4ce2", "#f2a600"
SCALE_STRIP, SCALE_FULL = 3, 2
ENVELOPE_BINS, EXACT_TAIL = 600, 400


# ----------------------------------------------------------------------------- pair rule (image only)
def adjacency_counts(L):
    """dict {(a, b): number of 4-neighbour pixel pairs across the border}, a < b."""
    import numpy as np
    pairs = []
    for x, y in ((L[:, :-1], L[:, 1:]), (L[:-1, :], L[1:, :])):
        m = x != y
        a, b = x[m].astype(np.int64), y[m].astype(np.int64)
        pairs.append(np.stack([np.minimum(a, b), np.maximum(a, b)], axis=1))
    p = np.concatenate(pairs)
    if len(p) == 0:
        return {}
    key = p[:, 0] * 100000 + p[:, 1]
    u, c = np.unique(key, return_counts=True)
    return {(int(k // 100000), int(k % 100000)): int(n) for k, n in zip(u, c)}


def segment_stats(stack, L):
    """per-month mean and SD of NDVI per label: arrays (n+1, 6); plus pixel counts (n+1,)."""
    import numpy as np
    n = int(L.max()) + 1
    flat = L.ravel()
    cnt = np.bincount(flat, minlength=n).astype(float)
    mean = np.zeros((n, stack.shape[0]))
    sd = np.zeros((n, stack.shape[0]))
    for m in range(stack.shape[0]):
        v = stack[m].ravel()
        s1 = np.bincount(flat, weights=v, minlength=n)
        s2 = np.bincount(flat, weights=v * v, minlength=n)
        with np.errstate(invalid="ignore", divide="ignore"):
            mu = s1 / cnt
            var = np.maximum(s2 / cnt - mu * mu, 0)
        mean[:, m], sd[:, m] = np.nan_to_num(mu), np.sqrt(np.nan_to_num(var))
    return cnt, mean, sd


def modal_label(La, Lb, n_a):
    """for every label of La, the most common label of Lb inside it (ties to the smaller label)."""
    import numpy as np
    key = La.ravel().astype(np.int64) * 100000 + Lb.ravel()
    u, c = np.unique(key, return_counts=True)
    best = {}
    for k, n in zip(u, c):
        a, b = int(k // 100000), int(k % 100000)
        if a not in best or n > best[a][1]:
            best[a] = (b, int(n))
    return {a: v[0] for a, v in best.items()}


def best_pair(file_id, stack, A6, A1):
    """The best candidate pair on one tile by the fixed rule, or None. Returns (score, a, b, details)."""
    import numpy as np
    adj = adjacency_counts(A6)
    cnt, mean, sd = segment_stats(stack, A6)
    mode = modal_label(A6, A1, int(A6.max()))
    best = None
    for (a, b), nb in adj.items():
        if nb < MIN_BORDER or cnt[a] < MIN_PX or cnt[b] < MIN_PX:
            continue
        if abs(mean[a, JULY] - mean[b, JULY]) >= MAX_JULY_GAP or mode.get(a) != mode.get(b):
            continue
        den = max(sd[a].mean(), sd[b].mean())
        if den <= 0:
            continue
        score = float(np.abs(mean[a] - mean[b]).max() / den)
        cand = (-score, file_id, a, b)
        if best is None or cand < best:
            best = cand
    return None if best is None else (-best[0], best[2], best[3])


# ----------------------------------------------------------------------------- merge curve
def merge_curve(weights, n_sp, tau):
    """Envelope (log-spaced bins of 'segments left') above EXACT_TAIL and every merge below it."""
    import numpy as np
    w = np.asarray(weights, dtype=float)
    K = len(w)
    left = n_sp - 1 - np.arange(K)  # segments left after merge i (0-based)
    ge = w >= tau
    k_tau = int(np.argmax(ge)) if ge.any() else K
    hi = left > EXACT_TAIL
    edges = np.unique(np.round(np.geomspace(EXACT_TAIL + 1, n_sp, ENVELOPE_BINS + 1)).astype(int))
    env = []
    lh, wh = left[hi], w[hi]
    which = np.digitize(lh, edges[1:-1], right=False)
    for b in range(len(edges) - 1):
        sel = which == b
        if sel.any():
            x = float(np.sqrt(max(lh[sel].min(), 1) * lh[sel].max()))
            env.append([round(x, 1), float(wh[sel].min()), float(wh[sel].max())])
    tail = [[int(a), float(c)] for a, c in zip(left[~hi], w[~hi])]
    out = {"tau": tau, "n_sp": int(n_sp), "K": int(K), "k_stop": k_tau, "segments_at_stop": int(n_sp - k_tau),
           "cost_last_done": float(w[k_tau - 1]) if k_tau > 0 else None,
           "cost_first_not_done": float(w[k_tau]) if k_tau < K else None,
           "n_decreases": int(np.sum(w[:-1] > w[1:])),  # over the whole merge log
           "envelope": env, "exact_tail": tail}
    return out


# ----------------------------------------------------------------------------- drawing
def true_colour(chip, month=JULY):
    """float (256, 256, 3) in 0..1 from B4, B3, B2 of one month; each channel stretched 2nd-98th percentile over the tile."""
    import numpy as np
    refl = chip.refl[month]  # (4, 256, 256), bands B2 B3 B4 B8
    out = np.zeros((256, 256, 3))
    for i, band in enumerate((2, 1, 0)):
        v = refl[band].astype(float)
        v = np.where(np.isfinite(v) & (v != 0), v, np.nan)
        lo, hi = np.nanpercentile(v, [2, 98])
        out[..., i] = np.clip(np.nan_to_num((v - lo) / max(hi - lo, 1e-9)), 0, 1)
    return out


def up(a, s):
    import numpy as np
    return np.repeat(np.repeat(a, s, axis=0), s, axis=1)


def inner_boundary(L):
    """bool mask of pixels with a different label to the right or below, or to the left or above (1 px lines)."""
    import numpy as np
    b = np.zeros(L.shape, dtype=bool)
    d = L[:, 1:] != L[:, :-1]
    b[:, 1:] |= d
    d = L[1:, :] != L[:-1, :]
    b[1:, :] |= d
    return b


def ring(mask, width=2):
    """outline of a boolean mask, about `width` px wide, straddling the edge."""
    from scipy import ndimage as ndi
    if width <= 1:
        return mask & ~ndi.binary_erosion(mask)
    return ndi.binary_dilation(mask) & ~ndi.binary_erosion(mask)


def paint(img, m, colour):
    img[m] = [c / 255 for c in hex_rgb(colour)] if isinstance(colour, str) else colour
    return img


def dashed(m, period=4):
    import numpy as np
    r, c = np.indices(m.shape)
    return m & (((r + c) // period) % 2 == 0)


def crop_of(A6, a, b):
    """128 px crop centred on the border pixels of a and b, clamped to the tile."""
    import numpy as np
    ma, mb = A6 == a, A6 == b
    from scipy import ndimage as ndi
    st = ndi.generate_binary_structure(2, 1)
    border = (ma & ndi.binary_dilation(mb, st)) | (mb & ndi.binary_dilation(ma, st))
    r, c = np.nonzero(border)
    r0 = int(np.clip(round(r.mean()) - CROP // 2, 0, 256 - CROP))
    c0 = int(np.clip(round(c.mean()) - CROP // 2, 0, 256 - CROP))
    return r0, c0


def run(root, out_dir, tile=TILE, worked=WORKED_TILE, quiet=False):
    import numpy as np
    from scipy import ndimage as ndi
    from fieldseg import cews, features, io, track_a
    from fieldseg import select as S
    root = Path(root).resolve()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    frozen_path = root / "configs/frozen_v3.json"
    frozen = json.loads(frozen_path.read_text())
    fsha = sha256_file(frozen_path)
    pa6, pa1, pc6 = (frozen["arms"][k]["params"] for k in ("A6", "A1", "C6"))
    con = open_ro(root / "webapp/db.sqlite3")
    rows = con.execute(
        "select distinct c.file_id from fieldmap_layer l join fieldmap_chip c on c.id=l.chip_id "
        "join fieldmap_exportrun r on r.id=c.run_id where r.split='val' and r.frozen_sha256=? and l.kind='pred' "
        "and l.arm='A6' order by c.file_id", (fsha,)).fetchall()
    pool = [r[0] for r in rows]
    con.close()
    img_dir = root / "data/raw/ai4boundaries/images/FR"

    def load(fid):
        chip = io.load_chip(img_dir / f"{fid}_S2_10m_256.nc")
        stack = features.ndvi_stack(chip)
        return chip, stack

    def a6_a1(stack):
        data = S.ChipData(stack)
        A6 = track_a.segment_track_a(data.f("six"), pa6["N"], pa6["m0"], pa6["tau"])
        A1 = track_a.segment_track_a(data.f("month", pa1["month"]), pa1["N"], pa1["m0"], pa1["tau"])
        return data, A6, A1

    # 1. the fixed pair rule over the pool
    scores = []
    for i, fid in enumerate(pool):
        try:
            _, stack = load(fid)
        except Exception as exc:  # unusable tile: not a candidate
            print("skip", fid, type(exc).__name__)
            continue
        _, A6, A1 = a6_a1(stack)
        bp = best_pair(fid, stack, A6, A1)
        if bp:
            scores.append((-bp[0], fid, bp[1], bp[2]))
        if not quiet:
            print(f"[{i + 1}/{len(pool)}] {fid} {bp[0] if bp else None}", flush=True)
    scores.sort()
    (s0, fid0, a, b), (s1, fid1, _, _) = scores[0], scores[1]
    s0, s1 = -s0, -s1
    if fid0 != tile:
        print("WARNING: the rule picked", fid0, "not", tile)
    tile = fid0

    # 2. the pipeline tile
    chip, stack = load(tile)
    data, A6, A1 = a6_a1(stack)
    C6 = cews.segment_c6(stack, pc6["sigma_c"], pc6["q_hi"], pc6["sigma_g"], pc6["k"])
    f6 = data.f("six")
    SP = track_a.superpixels(f6, pa6["N"], pa6["m0"])
    log = track_a.merge_log(f6, SP)
    cnt, mean, sd = segment_stats(stack, A6)
    mode = modal_label(A6, A1, int(A6.max()))
    a1_lab = mode[a]
    share = {k: float(((A6 == lab) & (A1 == a1_lab)).sum() / cnt[lab]) for k, lab in (("a", a), ("b", b))}
    adj = adjacency_counts(A6)
    nb = {}
    for (x, y), n in adj.items():
        if x in (a, b) and y not in (a, b):
            nb[y] = nb.get(y, 0) + n
        if y in (a, b) and x not in (a, b):
            nb[x] = nb.get(x, 0) + n
    context = sorted(nb, key=lambda k: (-cnt[k], k))[:2]
    r0, c0 = crop_of(A6, a, b)
    sl = (slice(r0, r0 + CROP), slice(c0, c0 + CROP))

    tc = true_colour(chip)
    ndvi_rgb = lambda m: viridis_rgb((stack[m] + 0.2) / 1.2) / 255  # noqa: E731
    k3 = SCALE_STRIP
    for m in range(6):
        write_png(out / f"strip_ndvi_m{m}.png", up(ndvi_rgb(m)[sl], k3))
    # locator: whole tile downscaled to 192 px with the crop box
    idx = (np.arange(192) * 256 / 192).astype(int)
    loc = tc[np.ix_(idx, idx)].copy()
    s = 192 / 256
    br0, bc0, bsz = int(r0 * s), int(c0 * s), int(CROP * s)
    box = np.zeros(loc.shape[:2], bool)
    box[br0:br0 + bsz, bc0:bc0 + bsz] = True
    paint(loc, ring(box, 2), "#FFD166")
    write_png(out / "strip_locator.png", np.repeat(np.repeat(loc, 2, 0), 2, 1))  # 384 px
    write_png(out / "strip_truecolour.png", up(tc[sl], k3))
    # superpixels over grey July NDVI, with a zoom inset
    lo, hi = np.percentile(stack[JULY][sl], [2, 98])  # grey stretch over the crop so the white lines show
    g = np.clip((stack[JULY] - lo) / max(hi - lo, 1e-6), 0, 1) * 0.85 + 0.05
    grey = np.stack([g] * 3, axis=-1)
    sp3 = up(SP[sl], k3)
    img = up(grey[sl], k3).copy()
    bm = inner_boundary(sp3)
    img[bm] = img[bm] * 0.65 + 0.35  # faint white boundaries (35% alpha): the July greenness stays visible
    ZN, ZK = 28, 8  # inset: 28 px square at 8x = 224 px
    zr, zc = CROP // 2 + 6, CROP // 2 - 12
    z = (slice(r0 + zr, r0 + zr + ZN), slice(c0 + zc, c0 + zc + ZN))
    zi = up(grey[z], ZK).copy()
    zb = inner_boundary(up(SP[z], ZK))
    zi[zb] = zi[zb] * 0.4 + 0.6  # clearer lines in the zoom
    zi[:1], zi[-1:], zi[:, :1], zi[:, -1:] = 0.09, 0.09, 0.09, 0.09
    img[2:2 + ZN * ZK, -2 - ZN * ZK:-2] = zi
    zbox = np.zeros(img.shape[:2], bool)
    zbox[zr * k3:(zr + ZN) * k3, zc * k3:(zc + ZN) * k3] = True
    paint(img, ring(zbox, 2), "#16261F")
    write_png(out / "strip_superpixels.png", img)
    # Ward segments: identity colours
    pal = np.array([hex_rgb(c) for c in PALETTE]) / 255.0
    col = pal[[fnv1a(f"{tile}:{i}") % 8 for i in range(int(A6.max()) + 1)]]
    a63 = up(A6[sl], k3)
    img = col[a63].copy()
    img[inner_boundary(a63)] = 1.0
    write_png(out / "strip_segments.png", img)
    # outlines on true colour
    img = up(tc[sl], k3).copy()
    img[inner_boundary(a63)] = 1.0
    for lab, colr in ((a, VIOLET), (b, YELLOW)):
        m = a63 == lab
        r = ring(m, 2)
        paint(img, ndi.binary_dilation(r) & ~r, "#ffffff")
        paint(img, r, colr)
    write_png(out / "strip_outlines.png", img)
    # inset: crop in true colour, a and b, and the A1 segment dashed white over black
    img = up(tc[sl], k3).copy()
    for lab, colr in ((a, VIOLET), (b, YELLOW)):
        m = a63 == lab
        r = ring(m, 2)
        paint(img, ndi.binary_dilation(r) & ~r, "#ffffff")
        paint(img, r, colr)
    ma1 = up((A1 == a1_lab)[sl], k3)
    r1 = ring(ma1, 2)
    paint(img, r1, "#000000")
    paint(img, dashed(r1), "#ffffff")
    write_png(out / "pheno_inset.png", img)
    # full-tile panels
    k2 = SCALE_FULL
    base = up(tc, k2)
    cm = np.zeros(base.shape[:2], bool)
    cm[r0 * k2:(r0 + CROP) * k2, c0 * k2:(c0 + CROP) * k2] = True
    cbox = dashed(ring(cm, 2), 6)
    for name, L in (("a1_full", A1), ("a6_full", A6), ("c6_full", C6)):
        L2 = up(L, k2)
        img = base.copy()
        img[inner_boundary(L2)] = 1.0
        if name == "a1_full":
            r = ring(L2 == a1_lab, 2)
            paint(img, r, "#000000")
            paint(img, dashed(r), "#ffffff")
        if name == "a6_full":
            for lab, colr in ((a, VIOLET), (b, YELLOW)):
                m = L2 == lab
                r = ring(m, 2)
                paint(img, ndi.binary_dilation(r) & ~r, "#ffffff")
                paint(img, r, colr)
        paint(img, cbox, "#FFD166")
        write_png(out / f"{name}.png", img)

    # label positions (fractions of the crop) for the HTML letters
    def centroid(lab):
        rr, cc = np.nonzero((A6 == lab)[sl])
        return [round(float(cc.mean() / CROP), 3), round(float(rr.mean() / CROP), 3)]

    # 3. merge curve, frozen A6, and the worked-maths tile with A6-LF settings
    mc = merge_curve(log.weight, int(SP.max()), pa6["tau"])
    wchip, wstack = load(worked)
    wd = S.ChipData(wstack)
    lf = frozen["arms"]["A6-LF"]["params"]
    wlog = track_a.merge_log(wd.f("six"), track_a.superpixels(wd.f("six"), lf["N"], lf["m0"]))
    mw = merge_curve(wlog.weight, int(wlog.S.max()), lf["tau"])
    mw.update({"tile": worked, "arm": "A6-LF", "N": lf["N"], "tau": lf["tau"]})

    res = {
        "schema": 1, "tile": tile, "pool_size": len(pool), "frozen_sha256": fsha[:8] + "\u2026",
        "pair_rule": {"min_px": MIN_PX, "min_border": MIN_BORDER, "max_july_gap": MAX_JULY_GAP,
                      "score": s0, "runner_up": [fid1, s1]},
        "crop": {"row0": r0, "col0": c0, "size": CROP, "scale": k3},
        "months": MONTHS,
        "counts": {"A6": int(A6.max()), "A1": int(A1.max()), "C6": int(C6.max()), "superpixels": int(SP.max())},
        "pair": {"a": {"label": int(a), "px": int(cnt[a]), "mean": mean[a], "sd": sd[a], "xy": centroid(a)},
                 "b": {"label": int(b), "px": int(cnt[b]), "mean": mean[b], "sd": sd[b], "xy": centroid(b)},
                 "a1_shared_label": int(a1_lab), "a1_share": share},
        "context": [{"label": int(k), "px": int(cnt[k]), "mean": mean[k]} for k in context],
        "merge": mc, "merge_worked": mw,
    }
    outj = rnd(res, 4)
    outj["merge"]["tau"] = mc["tau"]  # the exact frozen value
    write_json(out / "method.json", outj)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    root = add_paths(a.root)
    import os
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    res = run(root, a.out)
    print("tile", res["tile"], res["pair"]["a"]["label"], res["pair"]["b"]["label"], res["pair_rule"], res["counts"])


if __name__ == "__main__":
    main()
