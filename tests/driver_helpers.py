"""A synthetic project root for the DRIVER integration tests (no real data, no network).

``make_project(root)`` copies src/, scripts/ and the pinned files, writes 4 synthetic chips (3 with a mask, 1 with an
empty mask), tiny grids, the chip sets, and returns the paths. ``run(root, script, *args)`` runs a script of that root
with the project venv's interpreter under -I -B and returns the CompletedProcess. Everything lives under ``root``.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import h5py
import numpy as np
import tifffile

REAL = Path(__file__).resolve().parents[1]
IDS = ["FR_1001", "FR_1002", "FR_1003", "FR_1004"]  # FR_1004 has an empty mask
WKT = 'PROJCS["ETRS89 / LAEA Europe",AUTHORITY["EPSG","3035"]]'
X0, Y0 = 4362234.5, 2709663.5


def write_chip(path: Path, seed: int, x0=X0, y0=Y0) -> None:
    rng = np.random.default_rng(seed)
    shape = (6, 256, 256)
    b2 = np.full(shape, 500.0, np.float32)
    b3 = np.full(shape, 700.0, np.float32)
    b4 = np.full(shape, 1000.0, np.float32)
    b8 = np.zeros(shape, np.float32)
    t = np.arange(6, dtype=np.float32)[:, None, None]
    rows = np.arange(256)[None, :, None]
    cols = np.arange(256)[None, None, :]
    b8 = np.full(shape, 3500, np.float32)
    traj = (2500 + 450 * t, 5000 - 450 * t, 2800 + 0 * t + 700 * (t % 2))  # three different crops
    for k in range(3):
        c0 = 40 + 30 * k
        inside = (rows >= 40) & (rows < 200) & (cols >= c0) & (cols < c0 + 30)
        b8 = np.where(inside, traj[k], b8).astype(np.float32)
    b8 += rng.normal(0, 60, shape).astype(np.float32)
    with np.errstate(invalid="ignore", divide="ignore"):
        ndvi = ((b8 - b4) / (b8 + b4)).astype(np.float32)
    with h5py.File(path, "w") as f:
        for name, arr in (("B2", b2), ("B3", b3), ("B4", b4), ("B8", b8), ("NDVI", ndvi)):
            f.create_dataset(name, data=arr)
        f.create_dataset("time", data=np.asarray((0, 31, 61, 92, 122, 153), dtype=np.int64))
        f.create_dataset("x", data=x0 + 10.0 * np.arange(256))
        f.create_dataset("y", data=y0 - 10.0 * np.arange(256))
        sr = f.create_dataset("spatial_ref", data=np.int32(0))
        sr.attrs["spatial_ref"] = WKT.encode()


def write_mask(path: Path, raw: np.ndarray, x0=X0, y0=Y0, tags=True) -> None:
    extratags = []
    if tags:
        extratags = [(33550, "d", 3, (10.0, 10.0, 0.0), True), (33922, "d", 6, (0.0, 0.0, 0.0, x0 - 5.0, y0 + 5.0, 0.0), True)]
    tifffile.imwrite(str(path), raw, photometric="minisblack", planarconfig="contig", extratags=extratags)


def good_raw(ids=(3, 7, 11)) -> np.ndarray:
    raw = np.zeros((256, 256, 4), np.float32)
    raw[..., 3] = -10000.0
    width = 30
    for k, fid in enumerate(ids):
        c0 = 40 + k * width
        raw[40:200, c0:c0 + width, 0] = 1.0
        raw[40:200, c0:c0 + width, 3] = float(fid)
    yy, xx = np.mgrid[0:256, 0:256]
    ext = raw[..., 0] == 1.0
    p = np.pad(ext, 1)
    inner = ext & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:])
    raw[..., 1] = inner.astype(np.float32)
    # distance band: 0 outside, in [0.05, 1] inside
    from scipy import ndimage as ndi
    d = ndi.distance_transform_edt(ext)
    raw[..., 2] = np.where(ext, np.clip(d / 10.0, 0.05, 1.0), 0.0).astype(np.float32)
    return raw


def tiny_grids(arms) -> dict:
    sys.path.insert(0, str(REAL / "src"))
    from fieldseg import select as S

    base = {"grid": {"N": [20, 40, 80], "m0": [0.05, 0.5], "tau": [0.01, 0.1, 1.0, 10.0], "month": [0, 1, 2, 3, 4, 5],
                     "c6": {"sigma_c": [1.0, 2.0], "q_hi": [0.85, 0.95], "sigma_g": [1.0, 2.0], "k": [0.5, 1.0, 2.0]}}}
    g = S.build_grids_full(base, arms)
    g["grid"]["cluster"] = {"k": [2, 3, 4], "a": [1, 4, 9]}
    g["extension"]["trackA"]["N"] = {"low": [10], "high": [160]}
    g["extension"]["trackA"]["tau"] = {"low": [0.001, 0.003], "high": [100.0, 1000.0]}
    g["extension"]["c6"]["k"] = {"low": [0.25], "high": [4.0]}
    g["extension"]["b"]["k"] = {"low": [0.25], "high": [4.0]}
    g["extension"]["cluster"] = {"k": {"low": None, "high": [5]}, "a": {"low": None, "high": [16]}}
    g["cost"]["probe_chips"] = 2
    g["cost"]["n_scored"], g["cost"]["n_lf_only"] = 3, 1
    return g


def make_project(root: Path, arms, *, ids=IDS) -> Path:
    root = Path(root)
    for sub in ("src", "scripts"):
        shutil.copytree(REAL / sub, root / sub, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for f in ("requirements.txt", "requirements.lock"):
        shutil.copy(REAL / f, root / f)
    (root / "docs" / "design").mkdir(parents=True)
    shutil.copy(REAL / "docs" / "design" / "build-spec-full.md", root / "docs" / "design" / "build-spec-full.md")
    (root / "docs" / "worklog.md").write_text("# Worklog\n")
    (root / "configs").mkdir()
    for f in ("grids.json", "label_touch.json"):
        shutil.copy(REAL / "configs" / f, root / "configs" / f)
    data = root / "data" / "raw" / "ai4boundaries"
    (data / "images" / "FR").mkdir(parents=True)
    (data / "masks" / "FR").mkdir(parents=True)
    (data / "ai4boundaries_ftp_urls_sentinel2_split.csv").write_text("file_id,split\n")
    for i, fid in enumerate(ids):
        write_chip(data / "images" / "FR" / f"{fid}_S2_10m_256.nc", seed=i)
        raw = np.zeros((256, 256, 4), np.float32) if fid == "FR_1004" else good_raw()
        write_mask(data / "masks" / "FR" / f"{fid}_S2label_10m_256.tif", raw, tags=fid != "FR_1004")
    (root / "results" / "phase0").mkdir(parents=True)
    (root / "results" / "phase0" / "mask_preflight_v2.json").write_text(json.dumps(
        {"per_chip": [{"file_id": f, "empty": f == "FR_1004"} for f in ids]}))
    g = tiny_grids(arms)
    (root / "configs" / "grids-full.json").write_text(json.dumps(g, indent=1))
    sys.path.insert(0, str(root / "scripts"))
    sys.path.insert(0, str(root / "src"))
    import importlib
    import chipsets as CS  # the copy under the fake root

    cs = CS.build(list(ids), lambda f: data / "images" / "FR" / f"{f}_S2_10m_256.nc", root / "results" / "phase0" / "mask_preflight_v2.json")
    (root / "configs" / "chipsets.json").write_text(json.dumps(cs, indent=1))
    sys.path.remove(str(root / "scripts"))
    sys.path.remove(str(root / "src"))
    for m in [m for m in sys.modules if m == "chipsets"]:
        del sys.modules[m]
    return root


def run(root: Path, script: str, *args: str, check=False, timeout=1200):
    cmd = [sys.executable, "-I", "-B", str(Path(root) / "scripts" / script), *args]
    r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=timeout,
                       env={"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "PATH": "/usr/bin:/bin"})
    if check and r.returncode != 0:
        raise AssertionError(f"{script} {args} exited {r.returncode}\nSTDOUT:\n{r.stdout[-3000:]}\nSTDERR:\n{r.stderr[-3000:]}")
    return r


def sha(path: Path) -> str:
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fake_worklog_extension(root: Path) -> str:
    h = sha(root / "configs" / "grids-full-ext.json")
    with open(root / "docs" / "worklog.md", "a") as fh:
        fh.write(f"EXTENSION grids-full-ext.json sha256={h}\n")
    return h


# ----------------------------------------------------------------------------- one full synthetic pipeline per session
import atexit
import tempfile

_PIPE: dict = {}
ALL_ARMS = ["A6", "A1", "Amean", "C6", "C6-LF", "A6-LF", "C6-LF-Esp", "FG", "FS", "KM", "GMM", "KM-LF", "GMM-LF", "SKW", "B", "E1"]


def get_pipeline() -> Path:
    """Build once per session: probe, sweep, label-free selection, pass 1, the extension (worklog line included), the
    extension sweep, final selection and freeze, validation evaluation, rehearsal predict + score + check. Tests copy the
    tree (``copy_pipeline``) before changing anything."""
    if "root" in _PIPE:
        return _PIPE["root"]
    tmp = Path(tempfile.mkdtemp(prefix="drvpipe_"))
    atexit.register(shutil.rmtree, tmp, True)
    root = make_project(tmp / "proj", ALL_ARMS)
    g = sha(root / "configs" / "grids-full.json")
    run(root, "sweep_val.py", "--probe", "--grids-sha256", g, check=True)
    run(root, "sweep_val.py", "--grids-sha256", g, "--workers", "2", check=True)
    run(root, "select_lf.py", "--grids-sha256", g, "--workers", "2", check=True)
    run(root, "select_params.py", "--grids-sha256", g, "--pass1", check=True)
    run(root, "extend_grids.py", "--grids-sha256", g, check=True)
    h = fake_worklog_extension(root)
    run(root, "sweep_val.py", "--grids-sha256", g, "--extension", "--grids-ext-sha256", h, "--workers", "2", check=True)
    run(root, "select_params.py", "--grids-sha256", g, "--grids-ext-sha256", h, check=True)
    run(root, "evaluate_val.py", "--workers", "2", check=True)
    run(root, "predict_test.py", "--rehearse-val", "--workers", "2", check=True)
    hp = sha(root / "results" / "rehearsal" / "predictions" / "MANIFEST.sha256")
    run(root, "evaluate_test.py", "--rehearse-val", "--predictions-sha256", hp, check=True)
    run(root, "check_rehearsal.py", check=True)
    _PIPE.update({"root": root, "g": g, "h_ext": h, "h_pred": hp})
    return root


def copy_pipeline(dst: Path) -> Path:
    root = get_pipeline()
    shutil.copytree(root, dst, symlinks=True)
    return Path(dst)
