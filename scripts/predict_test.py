"""Predict, from images only (build-spec-full.md Section 12.2), and the validation rehearsal of the same code path.

  test:          python -I -B scripts/predict_test.py --frozen configs/frozen.json --expect-frozen-sha256 H
                 refuses (exit 2) unless protocol.test_preconditions(root, "test") is empty; checks that no FR test
                 mask is on disk (by name, never opened); loads images with the io.load_chip guards, applies the chip
                 rule, runs frozen_run.segment_frozen for every frozen arm. Prints h_pred.
  rehearsal:     --rehearse-val [--ids A,B] writes <out>/predictions for the LF ids of frozen.json (default: all of
                 them) through the same predict_split; refuses an id outside frozen.json's lf_chips. Needs only P3.
                 It never calls manifest.select for the test split and never lists the test split.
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

from fieldseg import frozen_run, manifest as M, protocol, select as S  # noqa: E402


ALLOW_LENIENT_MANIFEST = False  # tests set it in-process; the command line can never (the flag is only for synthetic manifests)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--frozen", default=None)
    ap.add_argument("--expect-frozen-sha256", default=None)
    ap.add_argument("--rehearse-val", action="store_true")
    ap.add_argument("--ids", default=None)
    ap.add_argument("--rehearsal-root", default=None, help="default results/rehearsal")
    ap.add_argument("--test-root", default=None, help="default results/test")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--lenient-manifest", action="store_true", help="synthetic manifests in tests")
    args = ap.parse_args(argv)
    P = protocol.paths_from(args)
    fpath = Path(args.frozen) if args.frozen else P.cfg / "frozen.json"
    mode = "rehearsal" if args.rehearse_val else "test"
    unmet = protocol.test_preconditions(P.root, mode, frozen_path=fpath, cfg=P.cfg, out=P.out,
                                        worklog=P.worklog)
    if mode == "test" and not args.expect_frozen_sha256:
        unmet = [*unmet, "--expect-frozen-sha256 is required for the test read (Section 12.2)"]
    if args.lenient_manifest and not (args.rehearse_val or ALLOW_LENIENT_MANIFEST):
        unmet = [*unmet, "--lenient-manifest is for synthetic manifests: refused outside --rehearse-val"]
    if unmet:
        print("REFUSED: " + " | ".join(unmet), file=sys.stderr)
        return 2
    if args.expect_frozen_sha256 and S.sha256_file(fpath) != args.expect_frozen_sha256:
        print("REFUSED: frozen.json sha256 differs from --expect-frozen-sha256", file=sys.stderr)
        return 2
    frozen = json.loads(fpath.read_text())
    if args.rehearse_val:
        out = Path(args.rehearsal_root) if args.rehearsal_root else P.root / "results" / "rehearsal"
        lf = list(frozen["lf_chips"]["ids"])
        ids = args.ids.split(",") if args.ids else lf
        outside = [i for i in ids if i not in set(lf)]
        if outside:
            print(f"REFUSED: ids outside frozen.json's lf_chips: {outside}", file=sys.stderr)
            return 2
        h = frozen_run.predict_split([(i, P.img(i)) for i in ids], out / "predictions", frozen, args.workers)
        print(f"rehearsal predictions: {len(ids)} chips; h_pred={h}")
        return 0
    # ---- test: only reached when P1-P5 hold
    data = P.data
    recs = M.load_manifest(data / M.MANIFEST_FILENAME, strict_counts=not args.lenient_manifest)
    chosen = M.select(recs, country="FR", split="test", allow_test=True, reason="frozen-arm prediction from images only (Section 12.2)",
                      access_log=P.root / "docs" / "test-split-access.log")
    ids = [r.file_id for r in chosen]
    mask_dir = data / "masks" / "FR"
    present = sorted(f"{i}" for i in ids if mask_dir.exists() and (mask_dir / f"{i}_S2label_10m_256.tif").exists())
    if present:
        print(f"REFUSED: {len(present)} FR test mask(s) are already on disk (first: {present[0]}); prediction is from images only",
              file=sys.stderr)
        return 2
    out = (Path(args.test_root) if args.test_root else P.root / "results" / "test") / "predictions"
    h = frozen_run.predict_split([(i, P.img(i)) for i in ids], out, frozen, args.workers)
    print(f"test predictions: {len(ids)} chips; h_pred={h}")
    print(f"worklog line to write: PREDICTIONS test h_pred={h}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
