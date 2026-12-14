"""Fragmented-field stress set screening (build-spec-full.md Section 3.4, Tier 4). Row R24: reads SI TRAIN masks.
Slovenia train chips are never test chips and are never used for selection.

  --phase screen --batch 1|2   masks only (download.py --kind masks first). Batch 1 = the first 10 SI train rows of the
                               manifest in file order, batch 2 = rows 11-20. Each chip is screened with the io.load_mask
                               guards M1-M6; kept iff non-empty and >= 20 reference parcels that do not touch the frame.
                               Writes <stress>/screen_batch<k>.json (each chip's outcome).
  --phase finalize             after the images of the qualifying chips are downloaded: chip rule and check_alignment
                               (a failure excludes the chip and is logged); the stress set = the survivors in manifest
                               order, at most 20; the figure chip = smallest median non-frame parcel area (ties: lowest
                               file_id). Writes <stress>/stress_set.json.
There are at most two batches; after that, escalate to the lead reviewer.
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

from fieldseg import features as F, io, manifest as M, protocol  # noqa: E402

MIN_PARCELS = 20


def screen_chip(mask_path: Path) -> dict:
    try:
        mask = io.load_mask(mask_path)
    except io.MaskIntegrityError as exc:
        return {"outcome": f"excluded: guard {exc.code}", "detail": str(exc)}
    if io.is_empty(mask):
        return {"outcome": "excluded: empty mask"}
    tab = [t for t in io.field_table(mask) if not t.touches_frame]
    if len(tab) < MIN_PARCELS:
        return {"outcome": f"excluded: {len(tab)} non-frame parcels (< {MIN_PARCELS})", "n_nonframe_parcels": len(tab)}
    return {"outcome": "qualifies", "n_nonframe_parcels": len(tab), "median_area_px": float(np.median([t.n_pixels for t in tab]))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--phase", choices=("screen", "finalize"), required=True)
    ap.add_argument("--batch", type=int, choices=(1, 2), default=1)
    ap.add_argument("--stress-root", default=None)
    args = ap.parse_args(argv)
    P = protocol.paths_from(args)
    protocol.require_touch(P.root, "R24")
    sr = Path(args.stress_root) if args.stress_root else P.root / "results" / "stress"
    recs = M.load_manifest(P.data / M.MANIFEST_FILENAME)
    rows = M.select(recs, country="SI", split="train", limit=20)
    batches = {1: rows[:10], 2: rows[10:20]}
    sr.mkdir(parents=True, exist_ok=True)
    if args.phase == "screen":
        out = sr / f"screen_batch{args.batch}.json"
        if out.exists():
            print(f"REFUSED: {out} exists", file=sys.stderr)
            return 2
        res = {}
        for r in batches[args.batch]:
            p = P.msk(r.file_id)
            res[r.file_id] = screen_chip(p) if p.exists() else {"outcome": "excluded: mask not downloaded"}
        out.write_text(json.dumps({"batch": args.batch, "chips": res}, indent=1))
        n = sum(1 for v in res.values() if v["outcome"] == "qualifies")
        print(f"batch {args.batch}: {n} of {len(res)} qualify:", [k for k, v in res.items() if v["outcome"] == "qualifies"])
        return 0
    out = sr / "stress_set.json"
    if out.exists():
        print(f"REFUSED: {out} exists", file=sys.stderr)
        return 2
    screen, order = {}, [r.file_id for r in rows]
    for b in (1, 2):
        p = sr / f"screen_batch{b}.json"
        if p.exists():
            screen.update(json.loads(p.read_text())["chips"])
    qual = [f for f in order if screen.get(f, {}).get("outcome") == "qualifies"]
    final, log = [], {}
    for fid in qual:
        try:
            chip = io.load_chip(P.img(fid))
            nbad = F.unusable_pixel_count(chip)
            if nbad:
                log[fid] = f"excluded: chip rule, {nbad} pixel(s) with no valid month"
                continue
            io.check_alignment(chip, io.load_mask(P.msk(fid)))
        except Exception as exc:
            log[fid] = f"excluded: {type(exc).__name__}: {exc}"
            continue
        final.append(fid)
    final = final[:20]
    if not final:
        print("no chip qualifies: escalate to the lead reviewer (at most two batches)", file=sys.stderr)
        return 2
    fig = min(final, key=lambda f: (screen[f]["median_area_px"], f))
    out.write_text(json.dumps({"stress_chips": final, "figure_chip": fig, "screening": screen, "finalize_exclusions": log,
                               "figure_chip_rule": "smallest median area of non-frame parcels; ties to the lowest file_id"}, indent=1))
    print(f"stress set: {len(final)} chips, figure chip {fig}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
