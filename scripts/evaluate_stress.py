"""Stress row (build-spec-full.md Section 9.6, Tier 4). Row R27: reads SI train masks. Runs every frozen arm, with
FRENCH-frozen parameters and no re-selection, on the stress set pinned in the freeze, and writes one row group titled
"out-of-distribution, fragmented, Slovenian train chips, French-frozen, never used for selection": masked and unmasked
object F1, OS, US, BF at 2 px and per-bin recall, each with a tile-bootstrap CI over the stress chips
(default_rng(20261201).integers(0, n, size=(10000, n)), saved at <stress>/boot_idx.npy), and the chip count.
Run: python -I -B scripts/evaluate_stress.py [--frozen F] [--cfg-root D --out-root D --worklog F] [--stress-root D]
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from fieldseg import aggregate as A, frozen_run, metrics, protocol, report, select as S  # noqa: E402

TITLE = "out-of-distribution, fragmented, Slovenian train chips, French-frozen, never used for selection"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--frozen", default=None)
    ap.add_argument("--stress-root", default=None)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args(argv)
    P = protocol.paths_from(args)
    sr = Path(args.stress_root) if args.stress_root else P.root / "results" / "stress"
    protocol.require_touch(P.root, "R27")
    fpath = Path(args.frozen) if args.frozen else P.cfg / "frozen.json"
    try:
        frozen = frozen_run.verify_frozen(P.root, fpath, P.out, cfg=P.cfg, worklog=P.worklog)
    except protocol.ProtocolError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    if not frozen.get("stress_chips"):
        print("REFUSED: the freeze pins no stress set (T-c: the stress row is not done)", file=sys.stderr)
        return 2
    ids = frozen["stress_chips"]["ids"]
    if S.ids_sha256(ids) != frozen["stress_chips"]["sha256"]:
        print("REFUSED: stress chip list differs from the freeze", file=sys.stderr)
        return 2
    pred_dir = sr / "predictions"
    frozen_run.predict_split([(i, P.img(i)) for i in ids], pred_dir, frozen, args.workers)
    load = report.make_mask_loader(P)
    tuples, per_parcel = report.score_predictions(pred_dir, ids, load, frozen)
    n = len(ids)
    idx = np.random.default_rng(20261201).integers(0, n, size=(10000, n))
    np.save(sr / "boot_idx.npy", idx.astype(np.int16))
    arms = report.arms_of(frozen)
    rows = {}
    for a in arms:
        b = report.Boot(tuples[a], idx)
        rows[a] = {m: b.ci(m) for m in ("F1_masked", "F1_unmasked", "OS", "US", "BF_2", "recall_XS", "recall_S", "recall_M", "recall_L")}
    out = {"title": TITLE, "n_chips": n, "chips": ids, "arms": rows,
           "note": "parameters frozen on France; out-of-distribution; scores in this table; IoU > 0.5 strict"}
    report.dump_json(out, sr / "tables.json")
    md = [f"# {TITLE}", "", f"{n} chips. Parameters frozen on France; out-of-distribution.", "",
          "| Arm | F1 masked | F1 unmasked | OS (0 = perfect) | US (0 = perfect) | BF d=2 | recall XS | S | M | L |", "|---|---|---|---|---|---|---|---|---|---|"]
    for a, r in rows.items():
        md.append(f"| {a} | " + " | ".join(report._cell(r[m]) for m in ("F1_masked", "F1_unmasked", "OS", "US", "BF_2", "recall_XS", "recall_S", "recall_M", "recall_L")) + " |")
    (sr / "tables.md").write_text("\n".join(md) + "\n")
    np.savez_compressed(sr / "per_parcel.npz", **per_parcel)
    print(f"stress row: {n} chips, {len(arms)} arms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
