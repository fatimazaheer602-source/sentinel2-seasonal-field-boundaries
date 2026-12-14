"""Display export of one block for the Django demo (unscored, no label). A thin driver over the frozen exporter.

    .venv/bin/python -I -B mosaic/export_block.py --region PK|FR|AT

Imports ``export_chip`` and the helpers of webapp/fieldexport/build_crs.py (unedited; CRS taken from each chip's crs_wkt).
build_crs.build() itself is not used because it hard-codes the Punjab paths and the Punjab caption; this driver applies the
same preconditions with the block's own caption and run id. Output: data/processed/demo/mosaic-<region>/demo_manifest.json
(then ``webapp/manage.py load_demo <that file>``).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from mosaic import common as MC  # noqa: E402

sys.path.insert(0, str(MC.ROOT / "webapp"))
import numpy as np  # noqa: E402

from atpk import common as C  # noqa: E402
from fieldexport import build_crs as BC  # noqa: E402
from fieldexport.banners import BANNERS  # noqa: E402
from fieldseg import io, select as _select  # noqa: E402


def check_preconditions(root: Path, region: str, pred: Path, out: Path) -> dict:
    try:
        C.require_not_unsealed(root)
    except C.AtRefusal as exc:
        raise BC.Refusal(str(exc)) from None
    BC.verify_hash_manifest(pred)
    info = json.loads((pred / "run_info.json").read_text(encoding="utf-8"))
    listed = json.loads((pred / "chips.json").read_text(encoding="utf-8"))["predicted"]
    sha_v3 = BC.sha256_file(C.AtPaths(root).freeze_t)
    for key, want in (("split", BC.SPLIT), ("status", "none"), ("banner", BANNERS[BC.SPLIT]), ("caption", MC.caption(region)),
                      ("run_id", MC.run_id(region, sha_v3)), ("frozen_v3_sha256", sha_v3)):
        if info.get(key) != want:
            raise BC.Refusal(f"run_info.json: {key} is not the fixed value")
    if sorted(listed) != sorted(info.get("chips", [])):
        raise BC.Refusal("run_info.json and chips.json differ on the chip list (a chip was excluded: see chips.json exclusions)")
    if Path(out).exists() and any(Path(out).iterdir()):
        raise BC.Refusal(f"{out} exists and is not empty (never overwritten)")
    return info


def build(root: Path, region: str, out: Path | None = None) -> Path:
    root = Path(root)
    P = MC.Paths(region, root)
    out = Path(out) if out else P.export
    info = check_preconditions(root, region, P.predictions, out)
    if MC.credits(region) != info.get("attribution"):
        raise BC.Refusal("run_info.json: attribution is not the fixed credit line")
    block = json.loads(P.block_json.read_text(encoding="utf-8"))
    pos = {c["name"]: c for c in block["chips"]}
    out.mkdir(parents=True, exist_ok=True)
    arms = list(info["arms_shown"])
    chips = []
    for name in sorted(info["chips"]):
        chip = io.load_chip(P.chip_path(name))
        layers = {}
        for arm in arms:
            with np.load(P.predictions / _select.arm_file(arm) / f"{name}.npz", allow_pickle=False) as z:
                layers[arm] = z["labels"].astype(np.int32)
        entry = BC.export_chip(name, chip, layers, out)
        c = pos[name]
        entry["note"] = (f"Block chip row {c['r'] + 1}, column {c['c'] + 1} of a contiguous 4 x 4 block "
                         f"({block['region_name']}, tile {block['tile']}, EPSG:{block['epsg']}).")
        chips.append(entry)
    if BC._dir_bytes(out) > BC.SIZE_LIMIT_BYTES:
        raise BC.Refusal("export over 300 MB; nothing cut silently, escalate")
    doc = {"run_id": info["run_id"], "split": BC.SPLIT, "banner": BANNERS[BC.SPLIT], "frozen_sha256": info["frozen_v3_sha256"],
           "code_sha256": BC.code_sha256(root), "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "arms": sorted(arms), "chips": chips, "caption": info["caption"], "attribution": MC.credits(region), "sources": MC.credits(region),
           "source_crs": f"from each chip's crs_wkt (EPSG:{block['epsg']} expected)", "status": "none",
           "tile_rule_sha256": info.get("tile_rule_sha256"),
           "predictions_manifest_sha256": BC.sha256_file(P.predictions / "MANIFEST.sha256"),
           "code_sha256_scope": "sha256 over src/fieldseg/*.py and webapp/fieldexport/*.py"}
    p = out / "demo_manifest.json"
    p.write_text(json.dumps(doc, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--region", required=True, choices=sorted(MC.REGIONS))
    ap.add_argument("--root", default=str(MC.ROOT))
    a = ap.parse_args(argv)
    try:
        import threadpoolctl

        threadpoolctl.threadpool_limits(1)
        p = build(Path(a.root), a.region)
    except BC.Refusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
