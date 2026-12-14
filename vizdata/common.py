"""Shared helpers. The only way vizdata reads a prediction feature is pred_props (an allow-list)."""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

PRED_KEYS = ("chip_id", "arm", "label", "area_px", "area_ha", "touches_frame", "ndvi_mean")
CLASSES = ["XS", "S", "M", "L", "edge"]
CLASS_PX = [50, 200, 1000]
VIRIDIS = ["#440154", "#472d7b", "#3b528b", "#2c728e", "#21918c", "#28ae80", "#5ec962", "#addc30", "#fde725"]
PALETTE = ["#338CED", "#E76624", "#00A888", "#D28E05", "#E24D8B", "#9887EF", "#EB6263", "#00A6C8"]
MONTHS = ["Mar", "Apr", "May", "Jun", "Jul", "Aug"]


def add_paths(root):
    """-I drops the current directory from sys.path: add the project root and src explicitly."""
    root = Path(root).resolve()
    for p in (root, root / "src"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    return root


def pred_props(feature):
    """The seven image-derived properties of a prediction feature. Nothing else is ever read."""
    props = feature.get("properties") or {}
    return {k: props.get(k) for k in PRED_KEYS}


def rnd(x, nd=4):
    """Round numbers (recursively) to nd decimals; numpy values become plain Python."""
    if isinstance(x, dict):
        return {k: rnd(v, nd) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rnd(v, nd) for v in x]
    if hasattr(x, "tolist"):
        return rnd(x.tolist(), nd)
    if isinstance(x, bool):
        return x
    if isinstance(x, float):
        return None if x != x else round(x, nd)
    return x


def size_class(area_px, touches_frame):
    """Index into CLASSES: 4 (edge) for segments cut by the tile edge, else by area in pixels."""
    if touches_frame:
        return 4
    if area_px < CLASS_PX[0]:
        return 0
    if area_px < CLASS_PX[1]:
        return 1
    if area_px < CLASS_PX[2]:
        return 2
    return 3


def open_ro(db_path):
    """Read-only sqlite connection."""
    return sqlite3.connect("file:" + str(Path(db_path).resolve()) + "?mode=ro", uri=True)


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fnv1a(s):
    """32-bit FNV-1a over UTF-16 code units, as map.js does (ASCII here)."""
    h = 0x811C9DC5
    for ch in s:
        h ^= ord(ch)
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def viridis_rgb(t):
    """Piecewise-linear 9-stop viridis, t in 0..1 (array-friendly), as map.js."""
    import numpy as np
    stops = np.array([hex_rgb(c) for c in VIRIDIS], dtype=float)
    t = np.clip(np.asarray(t, dtype=float), 0, 1) * (len(VIRIDIS) - 1)
    i = np.minimum(len(VIRIDIS) - 2, np.floor(t).astype(int))
    f = (t - i)[..., None]
    return (stops[i] * (1 - f) + stops[i + 1] * f)


def write_png(path, rgb):
    """Write an (H, W, 3|4) uint8 array as PNG, no figure chrome."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.image as mpimg
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    mpimg.imsave(str(path), rgb)


def write_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
