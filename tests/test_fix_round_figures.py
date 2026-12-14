"""M2 (the French val-stress.png must survive --stress) and M4 (the Slovenian stress figure of Section 9.6).
Synthetic inputs in a temporary directory; no real data."""
import importlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from fieldseg import aggregate as A, io, metrics, protocol, report  # noqa: E402
import driver_helpers as H  # noqa: E402

CAPTION = "parameters frozen on France; out-of-distribution; scores in the stress table"


@pytest.fixture(scope="module")
def pipe():
    return H.get_pipeline()


def _mf():
    sys.modules.pop("make_figures", None)
    return importlib.import_module("make_figures")


def _stress_inputs(root: Path, tmp: Path):
    """A stress root whose 'stress chips' are the three synthetic chips; per_parcel is fabricated so that the figure rule
    (>= 20 non-frame parcels in a chip) selects chip 0."""
    sr = tmp / "stress"
    sr.mkdir()
    shutil.copytree(root / "results/val-full/predictions", sr / "predictions")
    ids = ["FR_1001", "FR_1002", "FR_1003"]
    (sr / "stress_set.json").write_text(json.dumps({"stress_chips": ids, "figure_chip": "FR_1001"}))
    n = 25
    np.savez(sr / "per_parcel.npz", chip=np.zeros(n, np.int64), area_px=np.arange(1, n + 1, dtype=np.int64) * 10,
             frame=np.zeros(n, bool), field_id=np.arange(1, n + 1))
    return sr


def test_M2_stress_mode_never_overwrites_or_removes_val_stress_png(pipe, tmp_path):
    mf = _mf()
    root = H.copy_pipeline(tmp_path / "proj")
    sr = _stress_inputs(root, tmp_path)
    fr = tmp_path / "figs"
    fr.mkdir()
    (fr / "val-stress.png").write_bytes(b"FRENCH-FIGURE-SENTINEL")
    assert mf.main(["--root", str(root), "--stress", "--stress-root", str(sr), "--fig-root", str(fr)]) == 0
    assert (fr / "val-stress.png").read_bytes() == b"FRENCH-FIGURE-SENTINEL"
    assert (fr / "stress-si.png").stat().st_size > 1000


def _capture(mf, monkeypatch):
    seen = {}

    def fake_save(fig, path, cap):
        seen["name"], seen["cap"] = Path(path).name, cap
        seen["axes"] = list(fig.axes)
        seen["titles"] = [ax.get_title() for ax in fig.axes]
        seen["texts"] = [t.get_text() for ax in fig.axes for t in ax.texts] + [t.get_text() for t in fig.texts]
        seen["n_images"] = sum(1 for ax in fig.axes if ax.images)
        mf.plt.close(fig)

    monkeypatch.setattr(mf, "save", fake_save)
    return seen


def test_M4_stress_figure_caption_panels_qualitative_and_count_ratio(pipe, tmp_path, monkeypatch):
    mf = _mf()
    seen = _capture(mf, monkeypatch)
    root = H.copy_pipeline(tmp_path / "proj")
    sr = _stress_inputs(root, tmp_path)
    fr = tmp_path / "figs"
    assert mf.main(["--root", str(root), "--stress", "--stress-root", str(sr), "--fig-root", str(fr)]) == 0
    assert seen["name"] == "stress-si.png"
    cap = seen["cap"]
    assert CAPTION in cap
    for bad in ("France validation", "selection numbers", "French parcels", "validation labels", "not the smallholder", "fixed rule that reads"):
        assert bad not in cap, bad
    titles = " | ".join(seen["titles"]).lower()
    assert "true colour" in titles and "ndvi" in titles and "frozen a6 alone" in titles
    assert seen["n_images"] >= 4  # true colour, NDVI, A6 alone, A6 over the reference
    assert any("qualitative" in x.lower() for x in seen["texts"] + seen["titles"])
    # the count ratio is the table's definition: (TP + FP_masked) / (TP + FN) of frozen A6 on the chip
    P = protocol.Paths.make(root)
    mask = report.make_mask_loader(P)("FR_1001")
    L6 = report._load_pred(sr / "predictions", "A6", "FR_1001")
    row = A.stack_tuples([metrics.score_chip(L6, mask.extent, mask.field_id)])
    want = float(A.METRICS["count_ratio"](row))
    assert any(f"{want:.2f}" in x and "count ratio" in x.lower() for x in seen["texts"]), (want, seen["texts"])
    naive = len(np.unique(L6[L6 > 0])) / 25
    assert abs(naive - want) > 0.005  # the fabricated per_parcel makes the old (all segments / non-frame refs) value differ


def test_M4_the_french_val_figure_keeps_its_own_caption_and_file(pipe, tmp_path, monkeypatch):
    mf = _mf()
    seen = _capture(mf, monkeypatch)
    root = H.copy_pipeline(tmp_path / "proj")
    P = protocol.Paths.make(root)
    cs = json.loads((root / "configs/chipsets.json").read_text())
    ids = ["FR_1001", "FR_1002", "FR_1003"]
    n = 25
    pp = {"chip": np.zeros(n, np.int64), "area_px": np.arange(1, n + 1, dtype=np.int64) * 10, "frame": np.zeros(n, bool)}
    frozen = json.loads((root / "configs/frozen.json").read_text())
    assert mf.fig_stress(P, pp, ids, frozen, root / "results/val-full/predictions", report.make_mask_loader(P), "CAP", tmp_path)
    assert seen["name"] == "val-stress.png" and "France validation chip" in seen["cap"]
