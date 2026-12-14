"""Frozen validation evaluation (build-spec-full.md Sections 9, 12.4, 13.1). Every number is a VALIDATION SELECTION
number, never a result. Works predict-then-score: predictions of every frozen arm for all LF chips, then scoring of the
scored chips from the stored predictions, then the tables. Row R25 (opens validation masks).

Verifies the freeze (every code file, config, runtime version, the single extension, the derived files) first.
Run: python -I -B scripts/evaluate_val.py [--frozen PATH] [--cfg-root D --out-root D --worklog F] [--workers 6]
Writes <out>/predictions/ (+ MANIFEST.sha256), tuples/<arm>.npz, boot_idx.npy, block_cidx.npy, per_parcel.npz,
tables.json, tables.md.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from fieldseg import features as F, frozen_run, io, protocol, report, select as S  # noqa: E402


def guarded_mask_loader(P):
    """Mask through io.load_mask and check_alignment against the chip image: the one loader authority."""
    def load(fid):
        chip = io.load_chip(P.img(fid))
        mask = io.load_mask(P.msk(fid))
        io.check_alignment(chip, mask)
        return mask
    return load


def image_loader(P):
    return lambda fid: F.ndvi_stack(io.load_chip(P.img(fid)))


def k_curves(P, frozen) -> dict | None:
    sel = json.loads((P.out / "selection.json").read_text())["arms"]
    lf = json.loads((P.out / "lf_selection.json").read_text())["arms"]
    out = {}
    for arm in ("KM", "GMM"):
        if arm not in sel:
            continue
        s = sel[arm]
        ks, a_vals = s["effective_axes"]["k"], s["effective_axes"]["a"]
        f1 = np.array(s["F1"]).reshape(len(ks), len(a_vals))
        d = {"k": ks, "a": a_vals, "F1_masked": f1.tolist(), "chosen": s["chosen"],
             "label_free_k": lf.get(f"{arm}-LF", {}).get("params", {}).get("k")}
        if arm == "KM" and "KM-LF" in lf:
            d.update({"silhouette_k": list(range(2, 2 + len(lf["KM-LF"]["mean_silhouette"]))),
                      "mean_silhouette": lf["KM-LF"]["mean_silhouette"], "n_chips_dropped_nan": lf["KM-LF"]["n_chips_dropped_nan"]})
        if arm == "GMM" and "GMM-LF" in lf:
            d.update({"summed_bic": lf["GMM-LF"]["summed_bic"], "n_not_converged_per_k": lf["GMM-LF"]["n_not_converged_per_k"]})
        out[arm] = d
    return out or None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--frozen", default=None)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args(argv)
    P = protocol.paths_from(args)
    fpath = Path(args.frozen) if args.frozen else P.cfg / "frozen.json"
    protocol.require_touch(P.root, "R25")
    try:
        frozen = frozen_run.verify_frozen(P.root, fpath, P.out, cfg=P.cfg, worklog=P.worklog)
    except protocol.ProtocolError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    cs = S.load_chipsets(P.root, P.cfg / "chipsets.json")
    lf, scored, empty = cs["lf"]["ids"], cs["scored"]["ids"], cs["empty_lf"]
    if S.ids_sha256(scored) != frozen["scored_val_chips"]["sha256"] or S.ids_sha256(lf) != frozen["lf_chips"]["sha256"]:
        print("REFUSED: chip lists differ from the freeze", file=sys.stderr)
        return 2
    pred_dir = P.out / "predictions"
    t0 = time.time()
    if (pred_dir / "MANIFEST.sha256").exists():
        import hashlib
        h_pred = hashlib.sha256((pred_dir / "MANIFEST.sha256").read_bytes()).hexdigest()
        frozen_run.check_manifest(pred_dir, h_pred)
        print("reusing verified predictions", h_pred)
    else:
        h_pred = frozen_run.predict_split([(f, P.img(f)) for f in lf], pred_dir, frozen, args.workers)
    info = json.loads((pred_dir / "chips.json").read_text())
    if info["exclusions"]:
        print(f"REFUSED: LF chips excluded at prediction: {info['exclusions']}", file=sys.stderr)
        return 2
    t_pred = time.time() - t0
    load = guarded_mask_loader(P)
    ev = report.evaluate_split(pred_dir, scored, empty, cs["centres"], load, image_loader(P), frozen)
    tuples, per_parcel, idx, block, extras = ev["tuples"], ev["per_parcel"], ev["idx"], ev["block"], ev["extras"]
    report.write_tuples(P.out / "tuples", tuples, scored)
    np.savez_compressed(P.out / "per_parcel.npz", **per_parcel)
    np.save(P.out / "boot_idx.npy", idx.astype(np.int16))
    np.save(P.out / "block_cidx.npy", block["cidx"])
    sel = json.loads((P.out / "selection.json").read_text())
    extras["unmasked_objective"] = {a: v["unmasked_objective"] for a, v in sel["arms"].items()}
    extras["spearman"] = sel["spearman"]
    kc = k_curves(P, frozen)
    if kc:
        extras["k_curves"] = kc
    extras["base_axes"] = report.base_axes_for(P.cfg, frozen)
    tables = report.build_tables(tuples, per_parcel, idx, block, frozen, "val", False, extras)
    report.dump_json(tables, P.out / "tables.json")
    (P.out / "tables.md").write_text(report.render_markdown(tables))
    (P.out / "evaluate_val_run.json").write_text(json.dumps({"h_pred": h_pred, "predict_seconds": t_pred,
                                                            "total_seconds": time.time() - t0}, indent=1))
    print(f"wrote tables.json ({len(tables)} items), tables.md; predictions h_pred {h_pred}; {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
