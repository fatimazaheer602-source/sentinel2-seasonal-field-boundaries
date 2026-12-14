"""Frozen A6 / C6 (frozen_v3, every arm as for Punjab) on each chip of one block, unscored.

    .venv/bin/python -I -B mosaic/predict_block.py --region PK|FR|AT [--workers 4]

Same entry guards and the same ``frozen_run.predict_split`` as atpk/pk_predict.py; N is not rescaled. Chips that fail the
chip rule (a pixel with no valid month) are excluded by predict_split and listed in chips.json. Output:
results/mosaic/<REGION>/predictions/ (<arm file>/<chip>.npz, chips.json, run_info.json, MANIFEST.sha256).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from mosaic import common as MC  # noqa: E402

from atpk import common as C  # noqa: E402
from atpk import pk_stac as ST  # noqa: E402


def run_predict(root: Path, region: str, *, verify=None, predict_fn=None, workers: int = 4) -> str:
    from fieldseg import frozen_run

    root = Path(root)
    P, Pa = MC.Paths(region, root), C.AtPaths(root)
    if P.predictions.exists() and any(P.predictions.iterdir()):
        raise C.AtRefusal(f"{P.predictions} exists and is not empty (never overwritten)")
    block = json.loads(P.block_json.read_text(encoding="utf-8"))
    if block.get("status") != "built":
        raise C.AtRefusal(f"{P.block_json}: block not built")
    (verify or frozen_run.verify_frozen)(root, Pa.freeze_t)
    chips = []
    for ch in block["chips"]:
        p = P.chip_path(ch["name"])
        if not p.exists():
            raise C.AtRefusal(f"{p} is missing")
        chips.append((ch["name"], p))
    frozen_sha = C.sha256_path(Pa.freeze_t)
    frozen = json.loads(Pa.freeze_t.read_text())
    P.predictions.mkdir(parents=True, exist_ok=True)
    info = {"run_id": MC.run_id(region, frozen_sha), "split": "unlabelled", "status": "none",
            "frozen_v3_sha256": frozen_sha, "arms_shown": ["A6", "C6"], "chips": [n for n, _ in chips],
            "crs": f"EPSG:{block['epsg']}", "caption": MC.caption(region),
            "banner": "Unscored illustration: no ground truth exists for these tiles. Parameters frozen on France; not a result.",
            "attribution": MC.credits(region), "run_id_rule": "block-<region>-<first 12 hex of sha256 of configs/frozen_v3.json>", "tile_rule_sha256": MC.sha256_file(P.rule),
            "block_json_sha256": MC.sha256_file(P.block_json)}
    (P.predictions / "run_info.json").write_text(json.dumps(info, indent=1, sort_keys=True), encoding="utf-8")
    return (predict_fn or frozen_run.predict_split)(chips, P.predictions, frozen, workers)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--region", required=True, choices=sorted(MC.REGIONS))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--root", default=str(MC.ROOT))
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        from atpk import at_protocol as AP
        AP.entry_guard(root)
        C.install_standard_hook(root)
        h = run_predict(root, a.region, workers=a.workers)
        print(f"{a.region} mosaic predictions: h_pred={h}")
        return 0
    except C.protocol.ProtocolError as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
