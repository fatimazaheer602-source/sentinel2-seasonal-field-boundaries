"""Test helpers: write a chip .nc in the real layout, and fake read_1 artefacts for the test-split export."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import h5py
import numpy as np

from fieldexport import synthetic
from fieldseg import io, metrics


def write_nc(chip: io.Chip, path: Path) -> Path:
    """The layout `io.load_chip` reads (same as tests/conftest.make_nc, kept separate: tests/ is not ours)."""
    refl = np.asarray(chip.refl)
    with h5py.File(path, "w") as f:
        for k, name in enumerate(io.BANDS):
            f.create_dataset(name, data=refl[:, k].astype(np.float32))
        f.create_dataset("NDVI", data=np.asarray(chip.ndvi_shipped, dtype=np.float32))
        f.create_dataset("time", data=np.asarray(io.TIME_OFFSETS, dtype=np.int64))
        f.create_dataset("x", data=np.asarray(chip.x, dtype=np.float64))
        f.create_dataset("y", data=np.asarray(chip.y, dtype=np.float64))
        sr = f.create_dataset("spatial_ref", data=np.int32(0))
        sr.attrs["spatial_ref"] = chip.crs_wkt.encode()
    return Path(path)


def sha256_lines(directory: Path, rels: list[str]) -> str:
    return "".join(f"{hashlib.sha256((directory / r).read_bytes()).hexdigest()}  {r}\n" for r in rels)


def make_read1(tmp: Path) -> dict:
    """Fake results/test/read_1 + predictions + images for SYN_0001 (arm A6). Returns the paths."""
    s = synthetic.sample_chips()["SYN_0001"]
    read, preds, images = tmp / "read_1", tmp / "predictions", tmp / "images"
    for d in (read / "tuples", read / "ref_rasters", read / "object_tables" / "A6", preds / "A6", images):
        d.mkdir(parents=True, exist_ok=True)
    t = metrics.score_chip(s["pred"], s["extent"], s["field_id"])
    np.savez(read / "tuples" / "A6.npz", chips=np.array(["SYN_0001"]), **{k: np.array([v]) for k, v in t.items()})
    np.savez(read / "ref_rasters" / "SYN_0001.npz", extent=s["extent"], field_id=s["field_id"])
    refs, pr = metrics.object_tables(s["pred"], s["extent"], s["field_id"])
    (read / "object_tables" / "A6" / "SYN_0001.json").write_text(json.dumps({"refs": refs, "preds": pr}))
    rels = sorted(str(p.relative_to(read)) for p in read.rglob("*") if p.is_file())
    (read / "MANIFEST.sha256").write_text(sha256_lines(read, rels))
    np.savez(preds / "A6" / "SYN_0001.npz", labels=s["pred"].astype(np.int32))
    (preds / "MANIFEST.sha256").write_text(sha256_lines(preds, ["A6/SYN_0001.npz"]))
    write_nc(s["chip"], images / "SYN_0001_S2_10m_256.nc")
    frozen = tmp / "frozen.json"
    frozen.write_text("{}")
    return {"read": read, "preds": preds, "images": images, "frozen": frozen}
