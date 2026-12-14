"""Stratified analysis helpers (build-spec-full.md Section 9.5). EXPLORATORY; never qualifies H1.

`adjacency` is phase0-spec B3, copied from scripts/phase0_separability.py (a script cannot be
imported from the package); test S6 checks the two stay equal.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

GROW_STEPS = 2   # B3
CONTACT_MIN = 5  # B3
S8 = ndi.generate_binary_structure(2, 2)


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


def neighbour_contrast(field_id, extent, ndvi_month, scored: set[int]) -> tuple[dict[int, float], int]:
    """Per scored parcel r: min over scored neighbours s of |mu_r - mu_s| (Section 9.5).

    Neighbours are the `adjacency` pairs of the chip's full `field_id` raster, with B3's qualifying
    rules not applied beyond adjacency itself. mu is the mean of `ndvi_month` (H, W) over the
    parcel's extent pixels. Returns ({field_id: contrast}, n_without), where n_without counts the
    scored parcels left out because they have no scored neighbour (or no extent pixel).
    """
    fid = np.asarray(field_id)
    ext = np.asarray(extent, dtype=bool)
    nd = np.asarray(ndvi_month, dtype=np.float64)
    scored = {int(s) for s in scored}
    mu: dict[int, float] = {}
    for r in sorted(scored):
        m = (fid == r) & ext
        if m.any():
            mu[r] = float(nd[m].mean())
    nbrs: dict[int, set[int]] = {r: set() for r in mu}
    for f, g in adjacency(fid):
        if f in mu and g in mu:
            nbrs[f].add(g)
            nbrs[g].add(f)
    out: dict[int, float] = {}
    for r, ns in nbrs.items():
        if ns:
            out[r] = min(abs(mu[r] - mu[s]) for s in ns)
    return out, len(scored) - len(out)


def tertile_cuts(values) -> tuple[float, float]:
    """np.quantile(values, [1/3, 2/3], method='linear'), over the non-NaN values."""
    v = np.asarray(values, dtype=np.float64)
    v = v[~np.isnan(v)]
    c = np.quantile(v, [1 / 3, 2 / 3], method="linear")
    return float(c[0]), float(c[1])


def tertile_bin(values, cuts) -> np.ndarray:
    """np.digitize(values, cuts, right=True): 0 lowest contrast .. 2 highest; NaN gives -1."""
    v = np.asarray(values, dtype=np.float64)
    b = np.digitize(v, np.asarray(cuts, dtype=np.float64), right=True).astype(np.int64)
    b[np.isnan(v)] = -1
    return b
