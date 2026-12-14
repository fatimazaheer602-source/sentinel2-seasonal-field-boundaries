"""Interactive figures of /method/ (Figures 1b, 1c, 3c): merge-threshold frames, one outline overlay, boundary-strength
maps. Reads only the image file (.nc) of one tile, configs/frozen_v3.json and the crop in method.json.
Everything is deterministic: no timestamps. Run:
.venv/bin/python -I -B vizdata/interactive_figs.py --root "$PWD" --out webapp/fieldmap/static/fieldmap/viz/method/interactive"""
import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vizdata.common import MONTHS, VIRIDIS, add_paths, rnd, write_json, write_png  # noqa: E402
from vizdata.method_figs import TILE, inner_boundary, true_colour, up  # noqa: E402

TAU_LO, TAU_HI, N_GRID = 0.02, 16.0, 14  # log-spaced grid; the frozen value is inserted exactly
PIXEL_HA = 0.01  # 10 m x 10 m
CLIP_PCT = 99
METHOD_JSON = "webapp/fieldmap/static/fieldmap/viz/method/method.json"


def tau_grid(frozen_tau):
    """Log-spaced values rounded to 3 significant figures, plus the frozen value exactly. Sorted, unique."""
    import numpy as np
    vals = {float(f"{v:.3g}") for v in np.geomspace(TAU_LO, TAU_HI, N_GRID)}
    vals = {v for v in vals if abs(v / frozen_tau - 1) > 0.10}  # no near-duplicate next to the frozen value
    vals.add(float(frozen_tau))
    return sorted(vals)


def same_partition(a, b):
    """True when two label rasters group the pixels identically (labels may differ)."""
    import numpy as np
    a, b = np.asarray(a).ravel().astype(np.int64), np.asarray(b).ravel().astype(np.int64)
    if a.shape != b.shape:
        return False
    key = a * (int(b.max()) + 1) + b
    return len(np.unique(key)) == len(np.unique(a)) == len(np.unique(b))


def edge_strength(f):
    """(H, W) max over the 4 neighbours of the Euclidean distance between feature vectors (border pixels use the
    neighbours they have)."""
    import numpy as np
    f = np.asarray(f, dtype=np.float64)
    dx = np.sqrt(((f[:, 1:] - f[:, :-1]) ** 2).sum(-1))  # between (r, c) and (r, c+1)
    dy = np.sqrt(((f[1:, :] - f[:-1, :]) ** 2).sum(-1))  # between (r, c) and (r+1, c)
    s = np.zeros(f.shape[:2])
    s[:, :-1] = np.maximum(s[:, :-1], dx)
    s[:, 1:] = np.maximum(s[:, 1:], dx)
    s[:-1, :] = np.maximum(s[:-1, :], dy)
    s[1:, :] = np.maximum(s[1:, :], dy)
    return s


def outline_on(base, L, scale, halo=False):
    """base (h, w, 3) in 0..1 already upscaled; white 1 px outlines of the label raster L (not upscaled)."""
    import numpy as np
    from scipy import ndimage as ndi
    img = base.copy()
    b = inner_boundary(up(L, scale))
    if halo:
        h = ndi.binary_dilation(b) & ~b
        img[h] = img[h] * 0.45
    img[b] = 1.0
    return img


def run(root, out_dir):
    import numpy as np
    from fieldseg import features, io, track_a
    from fieldseg import select as S
    root = Path(root).resolve()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("thr_*.png"):  # frames of an earlier grid
        old.unlink()
    frozen = json.loads((root / "configs/frozen_v3.json").read_text())
    pa6 = frozen["arms"]["A6"]["params"]
    N, m0, tau0 = int(pa6["N"]), float(pa6["m0"]), float(pa6["tau"])
    meth = json.loads((root / METHOD_JSON).read_text())
    cr = meth["crop"]
    r0, c0, size, k = int(cr["row0"]), int(cr["col0"]), int(cr["size"]), int(cr["scale"])
    sl = (slice(r0, r0 + size), slice(c0, c0 + size))
    expect = int(meth["counts"]["A6"])

    chip = io.load_chip(root / "data/raw/ai4boundaries/images/FR" / f"{TILE}_S2_10m_256.nc")
    stack = features.ndvi_stack(chip)
    data = S.ChipData(stack)
    f6 = data.f("six")
    H, W = f6.shape[:2]
    SP = track_a.superpixels(f6, N, m0)
    log = track_a.merge_log(f6, SP)
    taus = tau_grid(tau0)
    rasters = track_a.replay(log, taus)

    base = up(true_colour(chip)[sl], k)  # July true colour of the crop, same as strip_truecolour.png
    levels, counts = [], []
    frozen_i = taus.index(tau0)
    for i, (t, L) in enumerate(zip(taus, rasters)):
        n_tile = int(len(np.unique(L)))
        n_crop = int(len(np.unique(L[sl])))
        name = f"thr_{i:02d}.png"
        write_png(out / name, outline_on(base, L[sl], k))
        levels.append({"i": i, "tau": t, "file": "interactive/" + name, "tile_segments": n_tile,
                       "crop_segments": n_crop, "mean_ha": H * W * PIXEL_HA / n_tile, "frozen": i == frozen_i})
        counts.append(n_tile)
    # asserts: the frozen level is the exported A6, the counts never rise with tau
    assert counts[frozen_i] == expect, (counts[frozen_i], expect)
    ref = track_a.segment_track_a(f6, N, m0, tau0)
    assert same_partition(rasters[frozen_i], ref), "frozen level differs from segment_track_a"
    assert all(a >= b for a, b in zip(counts, counts[1:])), counts

    # month slider: the six NDVI strips exist already; one transparent overlay of the frozen outlines
    L6 = rasters[frozen_i][sl]
    b = inner_boundary(up(L6, k))
    from scipy import ndimage as ndi
    halo = ndi.binary_dilation(b) & ~b
    ov = np.zeros((size * k, size * k, 4))
    ov[halo] = [0, 0, 0, 0.55]
    ov[b] = [1, 1, 1, 1]
    write_png(out / "outlines_a6.png", ov)

    # boundary strength: one shared colour scale, clip at the 99th percentile of the six-month map (whole tile)
    maps = [("six", "All six months", edge_strength(f6))]
    for m in range(6):
        maps.append((f"m{m}", MONTHS[m], edge_strength(data.f("month", m))))
    clip = float(np.percentile(maps[0][2], CLIP_PCT))
    bstats = []
    for key, name_, s in maps:
        name = f"edge_{key}.png"
        rgb = np.repeat(np.repeat(np.clip(s[sl] / clip, 0, 1), k, 0), k, 1)
        from vizdata.common import viridis_rgb
        write_png(out / name, viridis_rgb(rgb) / 255)
        c = s[sl]
        bstats.append({"key": key, "name": name_, "file": "interactive/" + name,
                       "median": float(np.median(c)), "p90": float(np.percentile(c, 90)),
                       "share_above_clip": float((c > clip).mean())})

    res = {
        "schema": 1, "tile": TILE, "crop": cr, "months": MONTHS,
        "frozen": {"arm": "A6", "N": N, "m0": m0, "tau": tau0, "segments": counts[frozen_i], "level": frozen_i},
        "threshold": {"pixel_ha": PIXEL_HA, "tile_px": [H, W], "levels": levels,
                      "superpixels": int(SP.max()), "tau_grid": [TAU_LO, TAU_HI, N_GRID]},
        "month": {"files": [f"strip_ndvi_m{m}.png" for m in range(6)], "overlay": "interactive/outlines_a6.png",
                  "overlay_segments_on_tile": counts[frozen_i], "overlay_segments_on_crop": levels[frozen_i]["crop_segments"]},
        "boundary": {"clip": clip, "clip_percentile": CLIP_PCT, "clip_from": "the six-month map over the whole tile",
                     "unit": "NDVI difference", "maps": bstats,
                     "colourbar": {"min": 0.0, "max": clip, "stops": VIRIDIS}},
    }
    o = rnd(res, 5)
    o["frozen"]["tau"] = tau0  # exact frozen value
    for lv, t in zip(o["threshold"]["levels"], taus):
        lv["tau"] = t
    o["boundary"]["clip"] = o["boundary"]["colourbar"]["max"] = round(clip, 5)
    write_json(out / "interactive.json", o)
    return o


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    root = add_paths(a.root)
    import os
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    res = run(root, a.out)
    print("levels", [(lv["tau"], lv["tile_segments"]) for lv in res["threshold"]["levels"]])
    print("clip", res["boundary"]["clip"], [(m["key"], m["median"], m["p90"]) for m in res["boundary"]["maps"]])


if __name__ == "__main__":
    main()
