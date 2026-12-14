"""Selection helpers for the validation sweep (build-spec-week.md Sections 6 and 10).

Nothing here opens a mask. ``scored_ids`` reads the Phase 0 preflight JSON (a derived file that records
which chips have an empty mask), never a mask. Espindola terms are image-only.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from dataclasses import dataclass
from typing import Sequence

import numpy as np
from skimage.metrics import variation_of_information

SCORED_EXCLUDE = {"FR_16124": "mask fails M6; Phase 0 waiver"}
PREFLIGHT_RELPATH = "results/phase0/mask_preflight_v2.json"
TIE_DECIMALS = 4
PLATEAU_WIDTH = 0.01


# --------------------------------------------------------------------------------------- chip sets


def lf_ids(records) -> list[str]:
    """The LF set: every French validation chip of the manifest (EXCLUDED_FILE_IDS already dropped), sorted."""
    ids = sorted(r.file_id for r in records if r.country == "FR" and r.split == "val")
    return ids


def scored_ids(lf: Sequence[str], preflight_path: Path) -> list[str]:
    """LF set minus the empty-mask chips (from the Phase 0 preflight JSON) minus SCORED_EXCLUDE, sorted."""
    pre = json.loads(Path(preflight_path).read_text())
    empty = {row["file_id"] for row in pre["per_chip"] if row.get("empty")}
    return sorted(i for i in lf if i not in empty and i not in SCORED_EXCLUDE)


def ids_sha256(ids: Sequence[str]) -> str:
    return hashlib.sha256("\n".join(ids).encode()).hexdigest()


# --------------------------------------------------------------------------------------- grids


def n_list(grid: dict, drop_n6000: bool) -> list[int]:
    ns = [int(n) for n in grid["N"]]
    return [n for n in ns if not (drop_n6000 and n == 6000)]


def enum_a6(grid: dict, drop_n6000: bool = False) -> list[tuple]:
    """A6 enumeration, outermost first: (N, m0, tau)."""
    return [(n, m, t) for n in n_list(grid, drop_n6000) for m in grid["m0"] for t in grid["tau"]]


def enum_a1(grid: dict, drop_n6000: bool = False) -> list[tuple]:
    """A1 enumeration, outermost first: (month, N, m0, tau)."""
    return [(mo, *g) for mo in grid["month"] for g in enum_a6(grid, drop_n6000)]


def enum_c6(grid: dict) -> list[tuple]:
    """C6 enumeration, outermost first: (sigma_c, q_hi, sigma_g, k)."""
    c = grid["c6"]
    return [(sc, q, sg, k) for sc in c["sigma_c"] for q in c["q_hi"] for sg in c["sigma_g"] for k in c["k"]]


# --------------------------------------------------------------------------------------- Espindola


def espindola_terms(f: np.ndarray, labels: np.ndarray) -> tuple[float, float, int]:
    """(V, I, n_seg) of a labelling of f (H, W, D). I is NaN when n_seg < 2. Section 6.2."""
    f = np.asarray(f, dtype=np.float64)
    if f.ndim == 2:
        f = f[..., None]
    H, W, D = f.shape
    uniq, inv = np.unique(np.asarray(labels), return_inverse=True)
    n = len(uniq)
    inv = inv.reshape(H, W)
    flat = inv.ravel()
    cnt = np.bincount(flat, minlength=n).astype(np.float64)
    total = cnt.sum()
    centred = f - f.reshape(-1, D).mean(axis=0)  # variance is shift invariant; this removes cancellation
    s1 = np.empty((n, D))
    s2 = np.empty((n, D))
    for d in range(D):
        x = centred[..., d].ravel()
        s1[:, d] = np.bincount(flat, weights=x, minlength=n)
        s2[:, d] = np.bincount(flat, weights=x * x, minlength=n)
    within = np.maximum(s2 - s1 * s1 / cnt[:, None], 0.0).sum(axis=0) / total  # per dim: sum_s n_s var_s / sum n
    V = float(within.mean())
    if n < 2:
        return V, float("nan"), n
    a = np.concatenate([inv[:, :-1].ravel(), inv[:-1, :].ravel()])
    b = np.concatenate([inv[:, 1:].ravel(), inv[1:, :].ravel()])
    diff = a != b
    lo, hi = np.minimum(a[diff], b[diff]), np.maximum(a[diff], b[diff])
    pairs = np.unique(lo.astype(np.int64) * n + hi)
    ea, eb = pairs // n, pairs % n
    Wsum = 2.0 * len(pairs)
    mu = s1 / cnt[:, None]
    z = mu - mu.mean(axis=0)
    den = (z * z).sum(axis=0)
    num = 2.0 * (z[ea] * z[eb]).sum(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        i_d = np.where(den == 0.0, 0.0, (n / Wsum) * num / np.where(den == 0.0, 1.0, den)) if Wsum > 0 else np.zeros(D)
    return V, float(i_d.mean()), n


def espindola_select(V: np.ndarray, I: np.ndarray, nseg: np.ndarray) -> np.ndarray:
    """Mean F per g over chips. Arrays (chips, G). A cell with n_seg < 2 is degenerate: F = 0, out of min/max."""
    V = np.asarray(V, dtype=np.float64)
    I = np.asarray(I, dtype=np.float64)
    ok = np.asarray(nseg) >= 2
    F = np.zeros(V.shape, dtype=np.float64)
    for c in range(V.shape[0]):
        m = ok[c]
        if not m.any():
            continue
        v, i = V[c, m], I[c, m]
        fv = np.zeros_like(v) if v.max() == v.min() else (v.max() - v) / (v.max() - v.min())
        fi = np.zeros_like(i) if i.max() == i.min() else (i.max() - i) / (i.max() - i.min())
        F[c, m] = fv + fi
    return F.mean(axis=0)


def vi_pair(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sum(variation_of_information(a, b, ignore_labels=())))


def vi_stability_row(labels: Sequence[np.ndarray]) -> np.ndarray:
    """One chip: for each interior index i = 1..T-2, sum VI(L[i-1], L[i+1]). Length T - 2."""
    return np.array([vi_pair(labels[i - 1], labels[i + 1]) for i in range(1, len(labels) - 1)])


def vi_pick(mean_vi: np.ndarray) -> int:
    """Interior tau index (1..T-2) with the smallest mean VI; ties go to the larger tau."""
    mean_vi = np.asarray(mean_vi, dtype=np.float64)
    best = np.flatnonzero(mean_vi == mean_vi.min())
    return int(best[-1]) + 1


def vi_fallback(label_sets: list[list[np.ndarray]]) -> int:
    """[chip][tau] -> interior tau index with the smallest mean (over chips) of the VI sum. Ties: larger tau."""
    rows = np.stack([vi_stability_row(ls) for ls in label_sets])
    return vi_pick(rows.mean(axis=0))


# --------------------------------------------------------------------------------------- ties, edges


def argmax_with_ties(score, median_count, tiebreak_keys) -> int:
    """Index of the chosen g (Section 6.1). Tie set: round(score, 4) == round(max, 4). Then the smaller
    median count; then ``tiebreak_keys`` in order, **smaller key wins** (pass -N for 'N descending')."""
    score = np.asarray(score, dtype=np.float64)
    r = np.round(score, TIE_DECIMALS)
    cand = np.flatnonzero(r == np.round(np.nanmax(score), TIE_DECIMALS))
    keys = [np.asarray(median_count, dtype=np.float64)] + [np.asarray(k, dtype=np.float64) for k in tiebreak_keys]
    for k in keys:
        if len(cand) == 1:
            break
        kk = k[cand]
        cand = cand[kk == kk.min()]
    return int(cand[0])


def tie_set(score, tol_decimals: int = TIE_DECIMALS) -> list[int]:
    score = np.asarray(score, dtype=np.float64)
    return [int(i) for i in np.flatnonzero(np.round(score, tol_decimals) == np.round(np.nanmax(score), tol_decimals))]


def edge_flags(grid: dict, chosen: dict) -> dict[str, bool]:
    """Per axis: True if the chosen value is the first or last grid value. Month is categorical: never flagged."""
    out = {}
    for axis, val in chosen.items():
        if axis == "month":
            out[axis] = False
            continue
        vals = list(grid[axis])
        idx = int(np.argmin(np.abs(np.asarray(vals, dtype=np.float64) - float(val))))
        out[axis] = idx in (0, len(vals) - 1)
    return out


# --------------------------------------------------------------------------------------- hashing


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def code_hash(root: Path, relpaths: list[str], overrides: dict[str, Path] | None = None) -> tuple[str, dict[str, str]]:
    """(code_sha256, {relpath: file sha256}). code_sha256 = sha256 over the sorted relpaths of
    ``path_bytes + b"\\0" + file_bytes + b"\\0"``. ``overrides`` maps a relpath to the file that is
    actually read (the dry run keeps its own copies of the configs)."""
    root = Path(root)
    overrides = overrides or {}
    h = hashlib.sha256()
    files = {}
    for rel in sorted(relpaths):
        data = Path(overrides.get(rel, root / rel)).read_bytes()
        h.update(rel.encode() + b"\0" + data + b"\0")
        files[rel] = hashlib.sha256(data).hexdigest()
    return h.hexdigest(), files


CFG_FILES = ("grids-full.json", "grids-full-ext.json", "chipsets.json")


def code_relpaths(root: Path, ext: bool = True) -> list[str]:
    """Section 10.5 `code_files`: every src/fieldseg/*.py (protocol.py included), every scripts/*.py,
    configs/grids.json, grids-full.json, grids-full-ext.json, chipsets.json, requirements.txt and
    requirements.lock, as relative POSIX paths (no __pycache__)."""
    root = Path(root)
    rel = [p.relative_to(root).as_posix() for p in sorted((root / "src" / "fieldseg").glob("*.py"))]
    rel += [p.relative_to(root).as_posix() for p in sorted((root / "scripts").glob("*.py"))]
    rel += ["configs/grids.json", "configs/grids-full.json", "configs/chipsets.json", "requirements.txt",
            "requirements.lock"]
    if ext:
        rel.append("configs/grids-full-ext.json")
    return sorted(rel)


# --------------------------------------------------------------------------------------- freeze pins
# Section 2.4 and 10.5. The freeze pins what the numbers depend on beyond our own code: the interpreter
# and library versions, the manifest CSV, and the derived files that later stages read.

RUNTIME_PACKAGES = ("numpy", "scipy", "scikit-image", "scikit-learn", "joblib", "networkx", "h5py", "h5netcdf",
                    "tifffile", "imagecodecs", "xarray", "pandas", "threadpoolctl", "matplotlib")
DERIVED_NAMES = ("cost.json", "span.json", "lf_selection.json", "selection_pass1.json", "extension.json",
                 "extension_runs.jsonl", "selection.json")
MANIFEST_RELPATH = "data/raw/ai4boundaries/ai4boundaries_ftp_urls_sentinel2_split.csv"
SPEC_RELPATH = "docs/design/build-spec-full.md"


def runtime_versions() -> dict[str, str]:
    """Interpreter and library versions the methods depend on."""
    import platform
    from importlib import metadata

    out = {"python": platform.python_version()}
    for pkg in RUNTIME_PACKAGES:
        out[pkg] = metadata.version(pkg)
    return out


def runtime_mismatches(pinned: dict | None, current: dict | None = None) -> list[str]:
    """Human-readable differences between a frozen runtime block and the running interpreter."""
    if not pinned:
        return ["frozen.json has no runtime block"]
    current = runtime_versions() if current is None else current
    return [f"{k}: frozen {pinned.get(k)!r} != running {current.get(k)!r}"
            for k in sorted(set(pinned) | set(current)) if pinned.get(k) != current.get(k)]


def _norm(name: str) -> str:
    import re
    return re.sub(r"[-_.]+", "-", name).lower()


def lock_mismatches(lock_path: Path) -> list[str]:
    """Every ``name==version`` line of requirements.lock against ``importlib.metadata.version`` in the running
    interpreter, and every installed distribution the lock does not list (PEP 503 names)."""
    from importlib import metadata

    want = {}
    for line in Path(lock_path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "==" in line:
            n, v = line.split("==", 1)
            want[_norm(n)] = v.strip()
    bad = []
    for n, v in sorted(want.items()):
        try:
            have = metadata.version(n)
        except metadata.PackageNotFoundError:
            bad.append(f"{n}: locked {v}, not installed")
            continue
        if have != v:
            bad.append(f"{n}: locked {v}, installed {have}")
    installed = {_norm(d.metadata["Name"]) for d in metadata.distributions() if d.metadata["Name"]}
    bad += [f"{n}: installed but not in requirements.lock" for n in sorted(installed - set(want))]
    return bad


# --------------------------------------------------------------------------------------- arm registry
@dataclass(frozen=True)
class ArmSpec:
    name: str
    tier: int
    kind: str  # tuned | lf | fixed | derived
    axes: tuple[str, ...]
    tie_keys: tuple[tuple[str, str], ...]  # after the smaller median n_pred_total: (axis, "asc" | "desc"); smaller key wins
    span_axis: str | None


_TA_TIES = (("N", "desc"), ("tau", "desc"), ("m0", "desc"))
_C6_TIES = (("k", "desc"), ("sigma_c", "desc"), ("sigma_g", "desc"), ("q_hi", "desc"))
ARMS: dict[str, ArmSpec] = {a.name: a for a in (
    ArmSpec("A6", 1, "tuned", ("N", "m0", "tau"), _TA_TIES, "tau"),
    ArmSpec("A1", 1, "tuned", ("month", "N", "m0", "tau"), _TA_TIES + (("month", "asc"),), "tau"),
    ArmSpec("Amean", 1, "tuned", ("N", "m0", "tau"), _TA_TIES, "tau"),
    ArmSpec("C6", 1, "tuned", ("sigma_c", "q_hi", "sigma_g", "k"), _C6_TIES, "k"),
    ArmSpec("E1", 3, "tuned", ("month", "sigma_c", "q_hi", "sigma_g", "k"), _C6_TIES + (("month", "asc"),), "k"),
    ArmSpec("B", 3, "tuned", ("sigma_g", "k"), (("k", "desc"), ("sigma_g", "desc")), "k"),
    ArmSpec("KM", 2, "tuned", ("k", "a"), (("a", "asc"), ("k", "asc")), "k"),
    ArmSpec("GMM", 2, "tuned", ("k", "a"), (("a", "asc"), ("k", "asc")), "k"),
    ArmSpec("A6-LF", 1, "lf", ("N", "m0", "tau"), (), None),
    ArmSpec("C6-LF-Esp", 1, "lf", ("sigma_c", "q_hi", "sigma_g", "k"), (), None),
    ArmSpec("KM-LF", 2, "lf", ("k",), (), None),
    ArmSpec("GMM-LF", 2, "lf", ("k",), (), None),
    ArmSpec("C6-LF", 1, "fixed", (), (), None),
    ArmSpec("FG", 1, "derived", (), (), None),
    ArmSpec("FS", 1, "derived", (), (), None),
    ArmSpec("SKW", 2, "derived", (), (), None),
    ArmSpec("A6@base", 1, "derived", (), (), None),
    ArmSpec("C6@base", 1, "derived", (), (), None),
    ArmSpec("KM@base", 2, "derived", (), (), None),
    ArmSpec("GMM@base", 2, "derived", (), (), None),
)}
TUNED = tuple(a for a, s in ARMS.items() if s.kind == "tuned")
FAMILY = {"A6": "trackA", "A1": "trackA", "Amean": "trackA", "C6": "c6", "E1": "c6", "B": "b", "KM": "cluster",
          "GMM": "cluster"}
LF_OF = {"A6": "A6-LF", "C6": "C6-LF-Esp", "KM": "KM-LF", "GMM": "GMM-LF"}
LF_ARMS = tuple(LF_OF.values())
# arms the sweep runs on the 14 LF-only chips (image-only criteria)
LF_ONLY_RUN = ("A6", "C6", "KM", "GMM")
ARM_FILE_OVERRIDE: dict[str, str] = {}
SWEEP_ARM_FILE = {a: a for a in TUNED}
LF_FILE = {"A6-LF": "A6LF", "C6-LF-Esp": "C6LFEsp", "KM-LF": "KMLF", "GMM-LF": "GMMLF"}
METRIC_SECONDS = 0.0031  # counts-only metrics per labelling (Section 11.1 b)
NEW_BOUNDED = "bounded"


def arm_file(arm: str) -> str:
    """File-system name of an arm ('A6-LF' -> 'A6LF', 'KM@base' -> 'KM_at_base')."""
    return arm.replace("-", "").replace("@", "_at_")


def arm_axes(arm: str, grids: dict) -> dict[str, list]:
    """The arm's base axis values in axis order, from ``grids-full.json`` (``grids['grid']``)."""
    g = grids["grid"]
    fam = g[FAMILY[arm]]
    out = {}
    for ax in ARMS[arm].axes:
        out[ax] = list(g["month"]) if ax == "month" else list(fam[ax])
    return out


def enumerate_grid(arm: str, grid: dict) -> list[tuple]:
    """Value tuples of the arm's configurations, C order over ``grid`` (axis -> values), outermost axis first."""
    import itertools
    return list(itertools.product(*[list(grid[a]) for a in ARMS[arm].axes]))


def index_grid(lens) -> list[tuple[int, ...]]:
    import itertools
    return list(itertools.product(*[range(n) for n in lens]))


def load_chipsets(root: Path, path: Path | None = None) -> dict:
    p = Path(path) if path else Path(root) / "configs" / "chipsets.json"
    return json.loads(p.read_text())


def build_grids_full(base: dict, arms: Sequence[str]) -> dict:
    """The content of ``grids-full.json`` (Section 10.4 values evaluated here, once, as floats). ``base`` is
    ``configs/grids.json``. ``arms`` = the arms of the tiers that pass G2."""
    import math

    g = base["grid"]
    fk = [float(x) for x in g["c6"]["k"]]
    ext_k = {"low": [float(2.0 ** (i / 2)) for i in (-16, -15)], "high": [float(2.0 ** (i / 2)) for i in (7, 8)]}
    ext_sg = {"low": [0.5], "high": [4.0]}
    ext = {
        "trackA": {"N": {"low": [750], "high": [12000]},
                   "m0": {"low": [float(0.05 / math.sqrt(10))], "high": [float(0.5 * math.sqrt(10))]},
                   "tau": {"low": [float(10.0 ** (-4 + j / 6)) for j in range(0, 6)],
                           "high": [float(10.0 ** (3 + j / 6)) for j in range(1, 7)]}},
        "c6": {"sigma_c": {"low": [0.5], "high": [4.0]}, "q_hi": {"low": [0.80], "high": None},
               "sigma_g": ext_sg, "k": ext_k},
        "b": {"sigma_g": ext_sg, "k": ext_k},
        "cluster": {"k": {"low": None, "high": [13, 14]}, "a": {"low": None, "high": [100]}},
    }
    tiers = {"1": ["A6", "A1", "Amean", "C6", "C6-LF", "A6-LF", "C6-LF-Esp", "FG", "FS"],
             "2": ["KM", "GMM", "KM-LF", "GMM-LF", "SKW"], "3": ["B", "E1"]}
    built = [a for a in arms]
    return {
        "version": 2, "spec": SPEC_RELPATH, "arms": built, "tiers": {t: [a for a in v if a in built] for t, v in tiers.items()},
        "grid": {"trackA": {"N": list(g["N"]), "m0": list(g["m0"]), "tau": list(g["tau"])}, "month": list(g["month"]),
                 "c6": {"sigma_c": list(g["c6"]["sigma_c"]), "q_hi": list(g["c6"]["q_hi"]),
                        "sigma_g": list(g["c6"]["sigma_g"]), "k": fk},
                 "b": {"sigma_g": list(g["c6"]["sigma_g"]), "k": fk},
                 "cluster": {"k": list(range(2, 13)), "a": [1, 4, 9, 16, 25, 49]}},
        "extension": ext,
        "criteria": {"A6-LF": "espindola F over A6 base grid, mean over LF chips; vi-stability edge fallback on tau",
                     "C6-LF-Esp": "espindola F over C6 base grid; vi-stability edge fallback on k",
                     "KM-LF": "silhouette (5000 fixed pixels, cluster assignments), k at a = 1, chips non-NaN at every k",
                     "GMM-LF": "summed BIC over 65536 pixels, k at a = 1",
                     "C6-LF": "fixed constants sigma_c 1.0, q_hi 0.90, sigma_g 2.0, k 1.0"},
        "cost": {"cap_minutes": 240.0, "extension_cap_minutes": 120.0, "pool_speedup": 3.4, "n_scored": 255,
                 "n_lf_only": 14, "metric_seconds_per_labelling": METRIC_SECONDS, "probe_chips": 6},
        "seeds": {"bootstrap": 20261201, "block": 20261202, "silhouette": 20261201, "pca": 20261201,
                  "examples": 20261201, "B": 10000},
    }


# --------------------------------------------------------------------------------------- selection
def _flat_keys(counts, arm: str):
    spec = ARMS[arm]
    shapes = [counts.sizes[a] for a in spec.axes]
    grids = np.meshgrid(*[np.asarray(counts.coords[a].values, dtype=np.float64) for a in spec.axes], indexing="ij")
    flat = {a: g.ravel() for a, g in zip(spec.axes, grids)}
    return shapes, flat


def select_arm(counts, arm: str, masked: bool = True) -> dict:
    """Validation selection (Section 10.1). ``counts``: DataArray (chip, *axes, count), int64, no NaN.

    Returns chosen (axis -> value), index (per-axis positions), flat_index, F1 (float64 vector over the C-order
    flattened configurations), median n_pred_total, tie set, plateau (within 0.01 of the maximum), edges (axis ->
    "low" | "high" | None; month never) and the span (max and min median count). Coordinates are indexed by
    position, never by float equality.
    """
    from . import xlayer  # lazy: xlayer pulls in aggregate and metrics; the label-free script must not

    spec = ARMS[arm]
    summed = counts.sum("chip", skipna=False)
    f1 = xlayer.pooled_f1(summed, masked=masked).values
    med = counts.sel(count="n_pred_total").median("chip", skipna=False).values
    shapes, flat = _flat_keys(counts, arm)
    f1f, medf = np.asarray(f1, dtype=np.float64).ravel(), np.asarray(med, dtype=np.float64).ravel()
    keys = [(-flat[a] if d == "desc" else flat[a]) for a, d in spec.tie_keys]
    flat_idx = argmax_with_ties(f1f, medf, keys)
    index = tuple(int(i) for i in np.unravel_index(flat_idx, shapes))
    chosen = {}
    for ax, i in zip(spec.axes, index):
        v = counts.coords[ax].values[i]
        chosen[ax] = int(v) if np.issubdtype(v.dtype, np.integer) else float(v)
    edges = {}
    for ax, i, n in zip(spec.axes, index, shapes):
        edges[ax] = None if ax == "month" else ("low" if i == 0 else ("high" if i == n - 1 else None))
        if n == 1 and ax != "month":
            edges[ax] = "low"
    mx = float(np.nanmax(f1f))
    return {"axes": list(spec.axes), "chosen": chosen, "index": list(index), "flat_index": int(flat_idx),
            "F1": f1f, "F1_chosen": float(f1f[flat_idx]), "median_n_pred_total": medf,
            "ties": tie_set(f1f), "plateau": [int(i) for i in np.flatnonzero(f1f >= mx - PLATEAU_WIDTH)],
            "edges": edges, "span": {"max_median": float(medf.max()), "min_median": float(medf.min())}}


def span_check(median_counts) -> dict:
    """Section 10.3. ``median_counts``: DataArray over the arm's axes. Pass iff some configuration has a median
    count >= 1000 and some has one <= 10."""
    v = np.asarray(median_counts.values if hasattr(median_counts, "values") else median_counts, dtype=np.float64)
    mx, mn = float(v.max()), float(v.min())
    return {"max_median": mx, "min_median": mn, "reaches_1000": bool(mx >= 1000), "reaches_10": bool(mn <= 10),
            "pass": bool(mx >= 1000 and mn <= 10)}


# --------------------------------------------------------------------------------------- cost rule
CORE_GROUP, CUT_ORDER = "core", ("E1", "B", "GMM", "KM")  # GMM = GMM + GMM-LF; KM = KM + KM-LF
GROUP_ARMS = {"core": ("A6", "A1", "Amean", "C6", "C6-LF", "A6-LF", "C6-LF-Esp", "FG", "FS"),
              "E1": ("E1",), "B": ("B",), "GMM": ("GMM", "GMM-LF"), "KM": ("KM", "KM-LF")}


def cost_plan(proj_min: dict, core_without_n6000_min: float, cap: float = 240.0) -> dict:
    """Section 11.3 cost rule, label-blind. ``proj_min``: projected minutes per group ('core' = Tier 1,
    'E1', 'B', 'GMM' = GMM with GMM-LF, 'KM' = KM with KM-LF). Removes whole groups in the order E1, B, GMM, KM
    until the total is <= cap. If Tier 1 alone is still over, drops N = 6000 (``core_without_n6000_min`` is
    then the new core). If it is still over, halts ('escalate')."""
    cur = {g: float(v) for g, v in proj_min.items()}
    total = lambda: float(sum(cur.values()))  # noqa: E731
    removals, totals, core_cut = [], [], None
    for g in CUT_ORDER:
        if total() <= cap:
            break
        if g in cur:
            del cur[g]
            removals.append(g)
            totals.append(total())
    if total() > cap:
        cur["core"] = float(core_without_n6000_min)
        removals.append("N 6000")
        totals.append(total())
        core_cut = "N = 6000 dropped (cost rule)"
    halt = total() > cap
    return {"arms_run": [g for g in ("core", "E1", "B", "GMM", "KM") if g in cur], "removals": removals,
            "totals": totals, "core_cut": core_cut, "final_total": total(), "halt": halt,
            "message": "escalate to the lead reviewer: Tier 1 alone projects over the cap even without N = 6000" if halt else ""}


# --------------------------------------------------------------------------------------- the extension
_BOUNDED_FLAG = "edge-limited (bounded axis {})"


def _finalize_plan(arm: str, base_axes: dict, new: dict, triggers: list, flags: list) -> dict:
    """Effective axes (sorted ascending), positions of the base and the new values in them, counts."""
    eff, base_pos, new_pos = {}, {}, {}
    for ax, vals in base_axes.items():
        extra = list(new.get(ax, {}).get("low", [])) + list(new.get(ax, {}).get("high", []))
        tagged = [(v, "b", i) for i, v in enumerate(vals)] + [(v, "n", j) for j, v in enumerate(extra)]
        tagged.sort(key=lambda t: t[0])
        sv = [t[0] for t in tagged]
        if len(set(sv)) != len(sv):
            raise ValueError(f"{arm}.{ax}: duplicate value in the effective grid")
        eff[ax] = sv
        bp, npos = [None] * len(vals), []
        for pos, t in enumerate(tagged):
            if t[1] == "b":
                bp[t[2]] = pos
            else:
                npos.append(pos)
        base_pos[ax], new_pos[ax] = bp, npos
    n_base = int(np.prod([len(v) for v in base_axes.values()]))
    n_eff = int(np.prod([len(v) for v in eff.values()]))
    return {"arm": arm, "triggers": triggers, "new": new, "axes_base": base_axes, "axes_eff": eff,
            "base_pos": base_pos, "new_pos": new_pos, "n_base": n_base, "n_eff": n_eff, "n_new": n_eff - n_base,
            "flags": flags}


def extension_plan(arm: str, grid: dict, pass1: dict, span: dict, ext_table: dict, n6000_cut: bool) -> dict:
    """Section 10.4 triggers and values for one tuned arm. ``grid``: axis -> base values. ``pass1``: {'chosen':
    {axis: value}} (the pass-1 argmax). ``span``: {'max_median', 'min_median'} over the base grid. ``ext_table``:
    ``grids-full.json['extension'][family]``. Each (axis, side) is triggered at most once and receives exactly the
    table's values; a bounded side only gets a flag. Month is categorical and never extended."""
    spec = ARMS[arm]
    chosen = pass1["chosen"]
    trig: dict[tuple[str, str], str] = {}
    flags: list[str] = []
    trackA = FAMILY[arm] == "trackA"
    for ax in spec.axes:
        if ax == "month":
            continue
        vals = list(grid[ax])
        if ax == "N" and n6000_cut:
            continue  # N is never extended once the cost rule removed 6000
        pos = [i for i, v in enumerate(vals) if v == chosen[ax]]
        if len(pos) != 1:
            pos = [int(np.argmin(np.abs(np.asarray(vals, dtype=np.float64) - float(chosen[ax]))))]
        i = pos[0]
        if i == 0:
            trig[(ax, "low")] = "edge"
        if i == len(vals) - 1:
            trig[(ax, "high")] = "edge"
    sax = spec.span_axis
    if sax:
        low_fail, high_fail = span["max_median"] < 1000, span["min_median"] > 10
        if FAMILY[arm] == "cluster":
            if low_fail:
                trig.setdefault((sax, "high"), "span")
            if high_fail:
                flags.append("span-limited (no k reaches <= 10 segments)")
        else:
            if low_fail:
                trig.setdefault((sax, "low"), "span")
            if high_fail:
                trig.setdefault((sax, "high"), "span")
    new, triggers = {}, []
    for (ax, side), why in sorted(trig.items(), key=lambda t: (spec.axes.index(t[0][0]), t[0][1])):
        vals = ext_table[ax].get(side)
        if vals is None:
            flags.append(_BOUNDED_FLAG.format(ax))
            triggers.append({"axis": ax, "side": side, "reason": why, "values": None, "bounded": True})
            continue
        new.setdefault(ax, {})[side] = list(vals)
        triggers.append({"axis": ax, "side": side, "reason": why, "values": list(vals), "bounded": False})
    if n6000_cut and trackA:
        flags.append("N cut by cost rule")
        if arm in ("A1", "Amean"):
            flags.append("control grid cut by cost rule")
    return _finalize_plan(arm, {a: list(v) for a, v in grid.items()}, new, triggers, flags)


def _drop(plan: dict, what: dict | None, reason: str) -> dict:
    """Plan without some extension values. ``what``: None = everything, else {axis: sides or None for both}."""
    new = {}
    for ax, sides in plan["new"].items():
        keep = {}
        for side, vals in sides.items():
            gone = what is None or (ax in what and (what[ax] is None or side in what[ax]))
            if not gone:
                keep[side] = vals
        if keep:
            new[ax] = keep
    if new == plan["new"]:
        return plan
    out = _finalize_plan(plan["arm"], plan["axes_base"], new, plan["triggers"], list(plan["flags"]))
    out["flags"].append(f"extension cut by cost rule ({reason})")
    out["cuts"] = list(plan.get("cuts", [])) + [reason]
    return out


def _seconds_for(plan: dict, t: dict, plans: dict) -> float:
    arm, tm = plan["arm"], t
    n_new = plan["n_new"]
    sc = tm.get("t_score", METRIC_SECONDS)
    if n_new == 0:
        return 0.0
    fam = FAMILY[arm]
    if fam == "trackA":
        nf = len(plan["axes_base"]["month"]) if arm == "A1" else 1
        eff, base = plan["axes_eff"], plan["axes_base"]
        if plan["new"].get("tau"):
            logs = [(n, m) for n in eff["N"] for m in eff["m0"]]
        else:
            logs = [(n, m) for n in eff["N"] for m in eff["m0"] if not (n in base["N"] and m in base["m0"])]
        return nf * sum(tm["t_log"][log_key(n, m)] for n, m in logs) + sc * n_new
    if fam in ("c6", "b"):
        return (tm["t_cfg"][arm] + sc) * n_new
    newk = plan["new"].get("k", {})
    ks = list(newk.get("low", [])) + list(newk.get("high", []))
    n_a = len(plan["axes_eff"]["a"])
    n_pairs = n_new  # every new (k, a) pair is one mmu_merge series step
    secs = sum(tm["t_fit"][arm][k] for k in ks) + tm["t_mmu"] * n_pairs + sc * n_new
    if arm == "GMM":
        km_have = set(plans["KM"]["new"].get("k", {}).get("high", [])) if "KM" in plans else set()
        secs += sum(tm["t_fit"]["KM"][k] for k in ks if k not in km_have)
    return secs


def log_key(n, m0) -> str:
    return f"{int(n)}|{float(m0)!r}"


def project_extension(plans: dict, timings: dict, n_scored: int = 255, speedup: float = 3.4) -> float:
    """Minutes on the pool: n_scored * sum of serial seconds per scored chip / speedup / 60."""
    total = sum(_seconds_for(p, timings, plans) for p in plans.values())
    return n_scored * total / speedup / 60.0


def extension_cost_plan(plans: dict, timings: dict, cap_min: float = 120.0, n_scored: int = 255,
                        speedup: float = 3.4) -> dict:
    """Section 10.4 cost cap by the formula and the fixed cut order; never halts. ``timings``: {'t_log':
    {log_key(N, m0): s}, 't_cfg': {arm: s}, 't_fit': {'KM': {k: s}, 'GMM': {k: s}}, 't_mmu': s, 't_score': 0.0031}.
    Steps are applied one at a time until the projection is <= cap_min; step 10 (A6's remaining extension) is
    run whatever its projection."""
    cur = dict(plans)
    proj = lambda: project_extension(cur, timings, n_scored, speedup)  # noqa: E731
    out = {"initial_min": proj(), "steps": [], "cap_min": cap_min}
    trackA = [a for a in ("A6", "A1", "Amean") if a in cur]
    steps = [
        ("1 E1's extension", lambda: {"E1": _drop(cur["E1"], None, "E1 extension")} if "E1" in cur else {}),
        ("2 B's extension", lambda: {"B": _drop(cur["B"], None, "B extension")} if "B" in cur else {}),
        ("3 KM's and GMM's extensions", lambda: {a: _drop(cur[a], None, f"{a} extension") for a in ("KM", "GMM") if a in cur}),
        ("4 N = 12000 from every Track A arm", lambda: {a: _drop(cur[a], {"N": ["high"]}, "N 12000") for a in trackA}),
        ("5 m0 extension values from every Track A arm", lambda: {a: _drop(cur[a], {"m0": None}, "m0 extension") for a in trackA}),
        ("6 C6's sigma_g extension", lambda: {"C6": _drop(cur["C6"], {"sigma_g": None}, "sigma_g extension")} if "C6" in cur else {}),
        ("7 C6's q_hi extension", lambda: {"C6": _drop(cur["C6"], {"q_hi": None}, "q_hi extension")} if "C6" in cur else {}),
        ("8 C6's sigma_c extension", lambda: {"C6": _drop(cur["C6"], {"sigma_c": None}, "sigma_c extension")} if "C6" in cur else {}),
        ("9 the extension of every arm except A6", lambda: {a: _drop(p, None, f"{a} extension") for a, p in cur.items() if a != "A6"}),
    ]
    for name, fn in steps:
        if proj() <= cap_min:
            break
        before = proj()
        cur.update(fn())
        out["steps"].append({"step": name, "projection_min": proj(), "before_min": before})
    if proj() > cap_min:
        out["steps"].append({"step": "10 A6's remaining extension is run, whatever its projection",
                             "projection_min": proj(), "before_min": proj()})
    out["final_min"], out["plans"] = proj(), cur
    return out


# --------------------------------------------------------------------------------------- labellings
class ChipData:
    """One chip's NDVI stack and its cached features and k-means fits (one process, one chip)."""

    def __init__(self, stack: np.ndarray):
        self.stack = np.asarray(stack, dtype=np.float64)
        self.shape = tuple(self.stack.shape[1:])
        self._f: dict = {}
        self.km: dict[int, np.ndarray] = {}
        self.km_s: dict[int, float] = {}

    def f(self, kind, month=None) -> np.ndarray:
        from . import features as F
        key = (kind, month)
        if key not in self._f:
            if kind == "six":
                self._f[key] = F.feature(self.stack, range(6))
            elif kind == "mean":
                self._f[key] = F.feature_mean(self.stack)
            else:
                self._f[key] = F.feature(self.stack, [int(month)])
        return self._f[key]


def _sel(want, idx):
    return True if want is None else bool(want(idx))


def labelings(arm: str, axes: dict, data: ChipData, want=None, timing: dict | None = None):
    """Yield (index tuple into ``axes``, int32 labels) for every wanted configuration of a Track A, C6, E1 or B
    arm, in C order over the arm's axes. ``want(index tuple) -> bool`` selects configurations; shared work (a
    superpixel merge log, an edge-vote surface) is done only for groups that have a wanted configuration.
    KM and GMM use ``cluster_labelings``. Timings are added to ``timing``."""
    import time
    from . import cews, track_a, trackb

    tm = timing if timing is not None else {}
    fam = FAMILY[arm]
    shape = data.shape
    if fam == "trackA":
        months = axes["month"] if arm == "A1" else [None]
        for mi, mo in enumerate(months):
            f = data.f("six") if arm == "A6" else (data.f("mean") if arm == "Amean" else data.f("month", mo))
            flat0 = float(f.max() - f.min()) == 0.0
            for ni, N in enumerate(axes["N"]):
                for mj, m0 in enumerate(axes["m0"]):
                    pre = (mi,) if arm == "A1" else ()
                    ti = [j for j in range(len(axes["tau"])) if _sel(want, pre + (ni, mj, j))]
                    if not ti:
                        continue
                    t0 = time.perf_counter()
                    if flat0:
                        rs = [np.ones(shape, dtype=np.int32) for _ in ti]
                    else:
                        log = track_a.merge_log(f, track_a.superpixels(f, N, m0))
                        rs = track_a.replay(log, [axes["tau"][j] for j in ti])
                    tm[f"log:{arm}:{log_key(N, m0)}"] = tm.get(f"log:{arm}:{log_key(N, m0)}", 0.0) + time.perf_counter() - t0
                    for j, r in zip(ti, rs):
                        yield pre + (ni, mj, j), r
        return
    if fam == "c6":
        months = axes["month"] if arm == "E1" else [None]
        for mi, mo in enumerate(months):
            stk = data.stack[[int(mo)]] if arm == "E1" else data.stack
            for a, sc in enumerate(axes["sigma_c"]):
                for b, q in enumerate(axes["q_hi"]):
                    for c, sg in enumerate(axes["sigma_g"]):
                        pre = ((mi,) if arm == "E1" else ()) + (a, b, c)
                        ks = [j for j in range(len(axes["k"])) if _sel(want, pre + (j,))]
                        if not ks:
                            continue
                        t0 = time.perf_counter()
                        Gs = cews.c6_surface(stk, sc, q, sg)
                        tm[f"seg:{arm}"] = tm.get(f"seg:{arm}", 0.0) + time.perf_counter() - t0
                        for j in ks:
                            t0 = time.perf_counter()
                            r = cews.c6_from_surface(Gs, axes["k"][j], shape=shape)
                            tm[f"seg:{arm}"] += time.perf_counter() - t0
                            tm[f"seg_n:{arm}"] = tm.get(f"seg_n:{arm}", 0) + 1
                            yield pre + (j,), r
        return
    if fam == "b":
        f = data.f("six")
        for c, sg in enumerate(axes["sigma_g"]):
            ks = [j for j in range(len(axes["k"])) if _sel(want, (c, j))]
            if not ks:
                continue
            t0 = time.perf_counter()
            Gs = trackb.b_surface(f, sg)
            tm["seg:B"] = tm.get("seg:B", 0.0) + time.perf_counter() - t0
            for j in ks:
                t0 = time.perf_counter()
                r = cews.c6_from_surface(Gs, axes["k"][j], shape=shape)
                tm["seg:B"] += time.perf_counter() - t0
                tm["seg_n:B"] = tm.get("seg_n:B", 0) + 1
                yield (c, j), r
        return
    raise ValueError(f"labelings: {arm} is not a segmentation arm")


def km_map(data: ChipData, k: int, timing: dict | None = None) -> np.ndarray:
    """KM cluster map at k, fitted once per chip and cached on ``data``."""
    import time
    from . import skarms
    k = int(k)
    if k not in data.km:
        t0 = time.perf_counter()
        data.km[k] = skarms.kmeans_clusters(data.f("six"), k)
        data.km_s[k] = time.perf_counter() - t0
        if timing is not None:
            timing[f"fit:KM:{k}"] = data.km_s[k]
    return data.km[k]


def cluster_labelings(arm: str, axes: dict, data: ChipData, want=None, timing: dict | None = None, side: dict | None = None):
    """Yield ((k index, a index), labels) for KM or GMM, wanted configurations only. ``side``, when given, receives
    the image-only label-free criteria: side['sil'][k] (KM, silhouette of the cluster map in feature space) and
    side['bic'][k], side['conv'][k] (GMM)."""
    import time
    from . import skarms
    tm = timing if timing is not None else {}
    f = data.f("six")
    for ki, k in enumerate(axes["k"]):
        ai = [j for j in range(len(axes["a"])) if _sel(want, (ki, j))]
        if not ai:
            continue
        C = km_map(data, k, tm)
        if arm == "KM":
            if side is not None:
                t0 = time.perf_counter()
                side.setdefault("sil", {})[int(k)] = skarms.silhouette_fixed(f, C)
                tm[f"sil:KM:{int(k)}"] = time.perf_counter() - t0
        else:
            t0 = time.perf_counter()
            C, bic, conv = skarms.gmm_clusters(f, k, C)
            tm[f"fit:GMM:{int(k)}"] = time.perf_counter() - t0
            if side is not None:
                side.setdefault("bic", {})[int(k)] = bic
                side.setdefault("conv", {})[int(k)] = conv
        L0 = skarms.cluster_components(C)
        t0 = time.perf_counter()
        rs = skarms.mmu_series(L0, [axes["a"][j] for j in ai])
        tm[f"mmu:{arm}:{int(k)}"] = time.perf_counter() - t0
        for j, r in zip(ai, rs):
            yield (ki, j), r


def base_axes(arm: str, grids: dict, n6000_cut: bool = False) -> dict[str, list]:
    """Base axes of an arm after the cost rule: Track A arms lose N = 6000 when the rule cut it."""
    ax = arm_axes(arm, grids)
    if n6000_cut and FAMILY.get(arm) == "trackA":
        ax["N"] = [n for n in ax["N"] if n != 6000]
    return ax


def lf_base_axes(lf_arm: str, grids: dict, n6000_cut: bool = False) -> dict[str, list]:
    """Search space of a label-free row: A6-LF = A6's base grid, C6-LF-Esp = C6's, KM-LF / GMM-LF = k at a = 1."""
    x = {"A6-LF": "A6", "C6-LF-Esp": "C6", "KM-LF": "KM", "GMM-LF": "GMM"}[lf_arm]
    ax = base_axes(x, grids, n6000_cut)
    if x in ("KM", "GMM"):
        ax = {"k": ax["k"]}
    return ax


# --------------------------------------------------------------------------------------- sweep-file key (10.5b)
KEY_FILES = ["src/fieldseg/" + n + ".py" for n in ("io", "manifest", "features", "track_a", "cews", "trackb",
                                                    "skarms", "metrics", "select")]
KEY_FILES += ["scripts/sweep_val.py", "configs/grids-full.json", "configs/chipsets.json"]


def make_key_fn(root: Path, cfg: Path, grids_sha: str, arms_run: Sequence[str], ext: bool = False):
    """(key(file_id), code_sha256) with key = sha256(grids_sha256 | arms_run | file_id | code_sha256(KEY_FILES)).
    The extension sweep adds ``configs/grids-full-ext.json``. protocol.py is deliberately not a key file."""
    rel = list(KEY_FILES) + (["configs/grids-full-ext.json"] if ext else [])
    ov = {f"configs/{n}": Path(cfg) / n for n in CFG_FILES}
    code_sha = code_hash(Path(root), rel, ov)[0]

    def key(fid: str) -> str:
        return hashlib.sha256(f"{grids_sha}|{sorted(arms_run)}|{fid}|{code_sha}{'|ext' if ext else ''}".encode()).hexdigest()

    return key, code_sha
