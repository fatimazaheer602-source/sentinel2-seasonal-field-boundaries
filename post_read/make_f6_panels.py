"""F6 test panels for test read 1. Post-read, reporting only: reads the stored read-1 reference rasters, the stored
frozen predictions and the test chip images; opens no mask and runs no prediction. Lives outside scripts/ and
src/fieldseg/ so the frozen code hash is untouched.
Run: .venv/bin/python -I -B post_read/make_f6_panels.py [--root R] [--out-dir D]
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import json
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["hatch.linewidth"] = 0.35
import numpy as np  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from fieldseg import io, metrics, report  # noqa: E402

ARMS = ("A6", "A1", "C6", "KM", "B")  # same frozen arms as the validation F6 (display name = frozen arm name)
CAPTION = ("QUALITATIVE, not a result. Test read 1, F6 panels: 4 chips drawn by seed 20261201 (not chosen by eye). "
           "Drawn after read 1 by post_read/make_f6_panels.py from the read's stored reference rasters (test labels); "
           "no mask file was opened.")
NOTE = ("Frozen methods only (configs/frozen_v3.json); A1 is the single month selected on validation (July). "
        "White: reference parcel boundaries; red: predicted boundaries; grey hatched: outside the declared reference "
        "extent. A predicted segment lying mostly there is 'void': not counted under masked scoring, counted as a "
        "false positive under unmasked scoring. Reference parcels touching the frame are drawn but not scored. "
        "Background: July true colour. Large French parcels validate the pipeline; they do not settle the fragmented case.")


def chips_from_tables(root: Path) -> list[str]:
    t = json.loads((root / "results" / "test" / "read_1" / "tables.json").read_text())
    return [str(x) for x in t["f6_panels"]["chips"]]


def _rgb(chip, month=4):
    r = np.moveaxis(chip.refl[month][[2, 1, 0]].astype(float), 0, -1)
    lo, hi = np.percentile(r, [2, 98])
    return np.clip((r - lo) / max(hi - lo, 1e-9), 0, 1)


def _draw(ax, rgb, extent, layers, title):
    ax.imshow(rgb)
    void = np.zeros(extent.shape + (4,))
    void[~extent] = (0.55, 0.55, 0.55, 0.55)
    ax.imshow(void, interpolation="nearest")
    if (~extent).any():
        cs = ax.contourf((~extent).astype(float), levels=[0.5, 1.5], colors="none", hatches=["////"],
                         extent=(-0.5, 255.5, -0.5, 255.5), origin="upper")
        for c in cs.collections if hasattr(cs, "collections") else [cs]:
            c.set_edgecolor((0.85, 0.85, 0.85, 0.55)), c.set_linewidth(0)
    for L, col in layers:
        b = metrics.boundary_raster(L)
        ov = np.zeros(b.shape + (4,))
        ov[b] = (*col, 1.0)
        ax.imshow(ov, interpolation="nearest")
    ax.set_xticks([]), ax.set_yticks([])
    ax.set_title(title, fontsize=7)


def _row(axs, fid, root, pred_dir, ref_dir):
    chip = io.load_chip(root / "data" / "raw" / "ai4boundaries" / "images" / fid[:2] / f"{fid}_S2_10m_256.nc")
    with np.load(ref_dir / f"{fid}.npz") as z:
        extent, fidr = z["extent"].astype(bool), z["field_id"]
    R = np.where(extent, fidr, 0)
    rgb = _rgb(chip)
    _draw(axs[0], rgb, extent, [(R, (1, 1, 1))], f"{fid} reference")
    for ax, a in zip(axs[1:], ARMS):
        _draw(ax, rgb, extent, [(R, (1, 1, 1)), (report._load_pred(pred_dir, a, fid), (1, 0, 0))], a)


def _finish(fig, path, cap):
    width = max(40, int(fig.get_figwidth() * 19))
    fig.text(0.01, -0.01, textwrap.fill(cap, width) + "\n" + textwrap.fill(NOTE, width) + "\n" +
             textwrap.fill(report.C1, width), fontsize=6, ha="left", va="top")
    fig.legend(handles=[Patch(facecolor="0.55", alpha=0.55, hatch="////", label="outside declared reference extent")],
               loc="upper right", fontsize=6, frameon=False)
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args(argv)
    root = Path(args.root)
    out = Path(args.out_dir) if args.out_dir else root / "results" / "test" / "read_1" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    pred_dir = root / "results" / "test" / "predictions"
    ref_dir = root / "results" / "test" / "read_1" / "ref_rasters"
    chips = chips_from_tables(root)
    n = len(ARMS) + 1
    for fid in chips:
        fig, axs = plt.subplots(1, n, figsize=(2.6 * n, 2.9), squeeze=False)
        _row(axs[0], fid, root, pred_dir, ref_dir)
        _finish(fig, out / f"f6-test-{fid}.png", f"{CAPTION} Chip {fid}.")
    fig, axs = plt.subplots(len(chips), n, figsize=(2.6 * n, 2.6 * len(chips)), squeeze=False)
    for r, fid in enumerate(chips):
        _row(axs[r], fid, root, pred_dir, ref_dir)
    _finish(fig, out / "f6-test-panels.png", CAPTION)
    print("wrote", sorted(p.name for p in out.glob("f6-test-*.png")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
