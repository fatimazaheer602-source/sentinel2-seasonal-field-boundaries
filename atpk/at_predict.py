"""Austrian predictions from images only (design 2.3 step 2) and the validation rehearsal of the same code path (5.6).

    test:       .venv/bin/python -I -B atpk/at_predict.py [--workers N] [--root R]
                needs AP1-AP7; reads results/at/test/test_ids.json (written by at_download.py); refuses if any AT test mask
                or .part exists (by name); writes results/at/test/predictions/{T,L,X}/, freezes.json, structure.json and
                the top-level MANIFEST.sha256; prints h_pred and the worklog line to write.
    rehearsal:  .venv/bin/python -I -B atpk/at_predict.py --rehearse-val --path L|T [--ids A,B]
                L: the AT freeze on the AT validation LF chips; T: frozen_v3 on the French validation LF chips (row R44).
                Output: results/at/rehearsal/<path>/predictions (L also writes X/ when configs/at/a6px_frozen.json exists).

A6-px (the X directory) is produced by ``atpk/a6px.py`` (another package). This module calls exactly:

    a6px.predict_X(stack, frozen_x) -> {"A6-px", "A6-px@T", "C6x"}        one chip, int32 (256, 256), labels >= 1
    a6px.write_x_labels(root, fid, labels)                               predictions/X/<arm_file>/<fid>.npz   (test run)
    a6px.write_x_chips_json(root, predicted, centres, exclusions)        predictions/X/chips.json             (test run)

``stack`` is ``features.ndvi_stack(chip)`` (6, 256, 256); ``frozen_x`` is the parsed configs/at/a6px_frozen.json. a6px's
writers refuse every place but the test ``predictions/X``, so the rehearsal (results/at/rehearsal/L/predictions/X) writes the
identical layout through ``write_x_local``. No label is read.
"""

from __future__ import annotations

import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parents[1]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

from fieldseg import aggregate as A, features as F, frozen_run, io, select as S  # noqa: E402
from atpk import at_protocol as AP  # noqa: E402
from atpk import common as C  # noqa: E402


# ----------------------------------------------------------------------------- the A6-px hook (a6px.py is another package)
def get_predict_x():
    from atpk import a6px
    return a6px.predict_X


# ----------------------------------------------------------------------------- screening and writing
def prescreen(chips) -> tuple[list, dict]:
    """Image-only screen of ``[(fid, path)]``: load guards, the EPSG:3035 check and the chip rule. Returns the chips that
    pass and ``{fid: reason}`` for the others (excluded and logged, identically for every arm and freeze)."""
    ok, excl = [], {}
    for fid, path in sorted(chips, key=lambda t: t[0]):
        try:
            chip = io.load_chip(Path(path))
        except Exception as exc:
            excl[fid] = f"load guard: {type(exc).__name__}: {exc}"
            continue
        try:
            C.check_epsg3035(chip)
        except C.CrsMismatch as exc:
            excl[fid] = f"crs: {exc}"
            continue
        n_bad = F.unusable_pixel_count(chip)
        if n_bad > 0:
            excl[fid] = f"chip rule: {n_bad} pixel(s) with no valid month"
            continue
        ok.append((fid, Path(path)))
    return ok, excl


def merge_exclusions(out_dir: Path, pre_excl: dict) -> None:
    """Add the pre-screen exclusions to ``chips.json`` and rewrite the per-directory manifest."""
    out_dir = Path(out_dir)
    p = out_dir / "chips.json"
    info = json.loads(p.read_text())
    info["exclusions"] = {**info.get("exclusions", {}), **pre_excl}
    p.write_text(json.dumps(info, indent=1, sort_keys=True))
    frozen_run.write_manifest(out_dir)


def predict_freeze(chips, out_dir: Path, frozen: dict, pre_excl: dict, *, workers: int = 6) -> None:
    """One freeze through the frozen ``predict_split`` (the same call as predict_test.py), then the exclusions."""
    frozen_run.predict_split(chips, out_dir, frozen, workers)
    merge_exclusions(out_dir, pre_excl)


#: The L rehearsal on Austrian validation chips predicts and scores only the local entry of the A6-px freeze (design 5.6):
#: A6-px@T is the French tau on Austrian chips, which is never computed there (design 2.1).
REHEARSAL_X_ARMS = ("A6-px", "C6x")


def predict_x_local(stack, frozen_x: dict) -> dict:
    """A6-px (Austrian tau) and C6x on one chip, with no A6-px@T. Same functions as ``a6px.predict_X``."""
    from atpk import a6px
    arms = frozen_x["arms"]
    missing = [a for a in REHEARSAL_X_ARMS if a not in arms]
    if missing:
        raise KeyError(f"frozen X lacks arms {missing}")
    (lab,) = a6px.segment_a6px_many(stack, [arms[a6px.ARM_A6PX]["params"]["tau"]])
    return {a6px.ARM_A6PX: lab, a6px.ARM_C6X: a6px.segment_c6x(stack, arms[a6px.ARM_C6X]["params"])}


def get_predict_x_local():
    return predict_x_local


def check_x_labels(labs: dict, arms=C.X_ARMS) -> None:
    if set(labs) != set(arms):
        raise C.AtRefusal(f"predict_X returned arms {sorted(labs)}, expected {sorted(arms)}")
    for arm, L in labs.items():
        if L.dtype != np.int32 or L.shape != (256, 256) or L.min() < 1:
            raise C.AtRefusal(f"predict_X: {arm} is not an int32 (256, 256) label raster with labels >= 1")


def write_x_local(out_dir: Path, fid: str, labs: dict) -> None:
    """The a6px.write_x_labels layout under an arbitrary directory (the rehearsal's)."""
    for arm, L in labs.items():
        frozen_run._save_npz(Path(out_dir) / S.arm_file(arm) / f"{fid}.npz", labels=np.asarray(L, dtype=np.int32))


def predict_x(chips, out_dir: Path, a6px_frozen: dict, pre_excl: dict, *, root: Path | None = None, predict=None,
              arms=C.X_ARMS) -> None:
    """A6-px, C6x and A6-px^T into ``out_dir`` in the ``predict_split`` layout (serial; chips.json has ``predicted``,
    ``centres``, ``exclusions``, ``arms``). With ``root`` (the test run, ``out_dir`` = predictions/X) the files are written
    by ``a6px.write_x_labels`` / ``write_x_chips_json``; without it (rehearsal) by ``write_x_local``.
    ``predict`` defaults to ``a6px.predict_X``."""
    pred = predict or get_predict_x()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    predicted, centres = [], {}
    for fid, path in sorted(chips, key=lambda t: t[0]):
        chip = io.load_chip(Path(path))
        labs = pred(F.ndvi_stack(chip), a6px_frozen)
        check_x_labels(labs, arms)
        if root is not None:
            from atpk import a6px
            a6px.write_x_labels(root, fid, labs)
        else:
            write_x_local(out_dir, fid, labs)
        predicted.append(fid)
        centres[fid] = [float(chip.x.mean()), float(chip.y.mean())]
    if root is not None:
        from atpk import a6px
        a6px.write_x_chips_json(root, predicted, centres, dict(pre_excl))
    else:
        info = {"predicted": predicted, "centres": centres, "exclusions": dict(pre_excl), "arms": sorted(arms)}
        (out_dir / "chips.json").write_text(json.dumps(info, indent=1, sort_keys=True))
    frozen_run.write_manifest(out_dir)


def structure_doc(predicted, centres) -> dict:
    """Block-bootstrap cluster structure of the predicted set (image-only centres; review N1)."""
    ids = sorted(predicted)
    clusters = A.block_clusters(ids, [centres[i][0] for i in ids], [centres[i][1] for i in ids])
    return {"n_chips": len(ids), "n_clusters": len(clusters), "largest_cluster": max((len(c) for c in clusters), default=0),
            "cluster_sizes": sorted((len(c) for c in clusters), reverse=True)}


def freezes_doc(root: Path) -> dict:
    """predictions/freezes.json: the hashes of the freeze files it loaded and of the pins (design 2.3 step 2, B3)."""
    P = C.AtPaths(root)
    return {"T": C.sha256_path(P.freeze_t), "L": C.sha256_path(P.freeze_l),
            "X": C.sha256_path(P.freeze_x) if P.freeze_x.exists() else None, "atpk_pins": C.sha256_path(P.pins)}


# ----------------------------------------------------------------------------- the test run
def test_ids_checked(root: Path) -> list[str]:
    """The ids of results/at/test/test_ids.json; every one must start with AT_ (id guard, design 2.4)."""
    P = C.AtPaths(root)
    try:
        ids = json.loads(P.test_ids.read_text())["ids"]
    except (OSError, ValueError, KeyError):
        raise C.AtRefusal("results/at/test/test_ids.json is missing or unreadable: run at_download.py --split test first") from None
    bad = [i for i in ids if not str(i).startswith("AT_")]
    if bad:
        raise C.AtRefusal(f"non-Austrian ids in test_ids.json: {bad[:3]}")
    try:
        n_logged = AP.at_download_select_n(P.access_log.read_text(encoding="utf-8"))
    except OSError:
        n_logged = None
    if n_logged is not None and n_logged != len(ids):
        raise C.AtRefusal(f"test_ids.json holds {len(ids)} ids but the access-log select line of at_download.py "
                          f"selected {n_logged} (review NIT 1)")
    return sorted(ids)


def refuse_if_mask_files_exist(root: Path, ids) -> None:
    """By name only (``os.path.exists``): nothing is opened or listed (design 2.3 step 2)."""
    P = C.AtPaths(root)
    for fid in ids:
        for p in (P.msk(fid), Path(str(P.msk(fid)) + ".part")):
            if os.path.exists(p):
                raise C.AtRefusal(f"an Austrian test mask exists before the read: {p.name}; prediction is from images only")


def run_test(root: Path, *, workers: int = 6, preconditions=None) -> str:
    """Predict T, L (and X) for the Austrian test ids and write the top-level manifest. Returns h_pred."""
    root = Path(root)
    P = C.AtPaths(root)
    (preconditions or AP.require_test_preconditions)(root)
    if P.predictions_dir.exists() and any(P.predictions_dir.iterdir()):
        raise C.AtRefusal("results/at/test/predictions exists and is not empty (never overwritten)")
    ids = test_ids_checked(root)
    refuse_if_mask_files_exist(root, ids)
    frozen_T, frozen_L = (json.loads(f.read_text()) for f in (P.freeze_t, P.freeze_l))
    x_frozen = json.loads(P.freeze_x.read_text()) if P.freeze_x.exists() else None
    chips, pre_excl = prescreen([(i, P.img(i)) for i in ids])
    out = P.predictions_dir
    predict_freeze(chips, out / "T", frozen_T, pre_excl, workers=workers)
    predict_freeze(chips, out / "L", frozen_L, pre_excl, workers=workers)
    if x_frozen is not None:
        predict_x(chips, out / "X", x_frozen, pre_excl, root=root)
    info = json.loads((out / "T" / "chips.json").read_text())
    (out / "freezes.json").write_text(json.dumps(freezes_doc(root), indent=1, sort_keys=True))
    (out / "structure.json").write_text(json.dumps(structure_doc(info["predicted"], info["centres"]), indent=1,
                                                   sort_keys=True))
    return frozen_run.write_manifest(out)


# ----------------------------------------------------------------------------- the rehearsal
def rehearsal_inputs(root: Path, path: str, ids=None):
    """(freeze path, chipsets path, ids, output dir) of a rehearsal path. L: AT freeze on AT validation; T: frozen_v3 on
    French validation. Refuses frozen_v3 with an Austrian chip set, and any id outside the path's LF list."""
    P = C.AtPaths(root)
    if path not in ("L", "T"):
        raise C.AtRefusal("--path must be L or T")
    fz, cs = (P.freeze_l, P.chipsets_at) if path == "L" else (P.freeze_t, P.chipsets_fr)
    C.refuse_frozen_v3_on_at_val(fz, cs, root)
    if not cs.exists() or not fz.exists():
        raise C.AtRefusal(f"{path} rehearsal needs {fz.name} and {cs.name}")
    lf = list(json.loads(cs.read_text())["lf"]["ids"])
    want = sorted(ids) if ids else sorted(lf)
    outside = [i for i in want if i not in set(lf)]
    if outside:
        raise C.AtRefusal(f"ids outside the LF list of {cs.name}: {outside[:3]}")
    return fz, cs, want, P.rehearsal_dir / path


def run_rehearsal(root: Path, path: str, *, ids=None, workers: int = 6) -> str:
    root = Path(root)
    P = C.AtPaths(root)
    C.require_row(root, C.ROW_EVAL)
    fz, cs, want, base = rehearsal_inputs(root, path, ids)
    out = base / "predictions"
    if out.exists() and any(out.iterdir()):
        raise C.AtRefusal(f"{out} exists and is not empty (never overwritten)")
    chips, excl = prescreen([(i, P.img(i)) for i in want])
    if excl:
        raise C.AtRefusal(f"LF chips excluded at prediction: {dict(list(excl.items())[:3])}")
    frozen = json.loads(fz.read_text())
    predict_freeze(chips, out, frozen, {}, workers=workers)
    if path == "L" and P.freeze_x.exists():
        predict_x(chips, out / "X", json.loads(P.freeze_x.read_text()), {}, predict=get_predict_x_local(),
                  arms=REHEARSAL_X_ARMS)
    return frozen_run.write_manifest(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--rehearse-val", action="store_true")
    ap.add_argument("--path", choices=("L", "T"), default=None)
    ap.add_argument("--ids", default=None)
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        if a.rehearse_val and not a.path:
            raise C.AtRefusal("--rehearse-val needs --path L or T")
        if a.path and not a.rehearse_val:
            raise C.AtRefusal("--path is for --rehearse-val only")
        AP.entry_guard(root)
        P = C.AtPaths(root)
        if a.rehearse_val:
            ids_val = json.loads(P.chipsets_at.read_text())["lf"]["ids"] if P.chipsets_at.exists() else []
            C.install_standard_hook(root, at_val_ids=ids_val)
            h = run_rehearsal(root, a.path, ids=a.ids.split(",") if a.ids else None, workers=a.workers)
            print(f"rehearsal predictions ({a.path}): h_pred={h}")
            return 0
        C.install_standard_hook(root)
        h = run_test(root, workers=a.workers)
        print(f"test predictions: h_pred={h}")
        print("worklog line to write (verbatim, nothing after the hash):")
        print(f"{C.PRED_PREFIX}{h}")
        return 0
    except C.protocol.ProtocolError as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
