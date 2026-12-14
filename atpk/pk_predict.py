"""Punjab segmentation (design Section 9.7): the France-frozen configuration on the six Punjab chips, unscored.

    .venv/bin/python -I -B atpk/pk_predict.py [--root R] [--workers N]

``verify_frozen(frozen_v3)`` runs first (through ``at_protocol.entry_guard`` in ``main`` and again in ``run_predict``).
Segmentation is ``frozen_run.predict_split`` (every arm of frozen_v3, A6, C6 and the derived ones; the export shows A6 and C6; no choice between freezes).
Output: ``results/pk/predictions/<arm file>/<PK_xx>.npz`` (key ``labels``, int32 (256, 256)), ``chips.json``,
``run_info.json`` and ``MANIFEST.sha256``. No mask, no metric, no score.

Reading layout for the web export (design 9.10): the chip files give the CRS (``crs_wkt``, EPSG:32643) and the pixel
grid; the label rasters are on that grid, row 0 = north.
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

from atpk import common as C  # noqa: E402
from atpk import pk_stac as ST  # noqa: E402
from atpk import pk_tiles as T  # noqa: E402

CAPTION = (
    "Unscored illustration, no ground truth. Punjab, Pakistan, 2019: six monthly Sentinel-2 composites built for this "
    "demo by an approximation of the AI4Boundaries recipe. Segments from A6 (and the baseline C6) with parameters "
    "frozen on French validation; nothing was tuned here and no score exists. The local survey unit, the killa "
    "(0.405 ha, about 40 pixels), is below the parcel size the method resolved in France (2% of parcels under 0.5 ha "
    "recalled, France test) and in the Slovenian stress chips (1%). The merge threshold's scale on these composites is "
    "not validated. Segments may group several fields or split one; nothing here measures which."
)
BANNER = ("Unscored illustration: no ground truth exists for these tiles. Parameters frozen on France; not a result.")
N_TILES = 6


def accepted_chips(root: Path) -> list[tuple[str, Path]]:
    """[(name, path)] of the accepted tiles of results/pk/tiles.json; every file must exist."""
    P = T.PkPaths(root)
    if not P.tiles_json.exists():
        raise C.AtRefusal("results/pk/tiles.json is missing: the tile run has not happened")
    rows = [r for r in json.loads(P.tiles_json.read_text())["candidates"] if r["outcome"] == "accepted"]
    names = sorted(r["name"] for r in rows)
    if len(names) != N_TILES:
        raise C.AtRefusal(f"{len(names)} accepted tiles in tiles.json, expected {N_TILES}")
    out = []
    for n in names:
        p = P.chip_path(n)
        if not p.exists():
            raise C.AtRefusal(f"{p} is missing")
        out.append((n, p))
    return out


def run_predict(root: Path, *, verify=None, predict_fn=None, workers: int = 6) -> str:
    """Predict the six chips with frozen_v3. ``verify`` and ``predict_fn`` default to the frozen code (tests inject)."""
    from fieldseg import frozen_run

    root = Path(root)
    P, Pa = T.PkPaths(root), C.AtPaths(root)
    out = P.predictions
    if out.exists() and any(out.iterdir()):
        raise C.AtRefusal("results/pk/predictions exists and is not empty (never overwritten)")
    (verify or frozen_run.verify_frozen)(root, Pa.freeze_t)
    chips = accepted_chips(root)
    frozen_sha = C.sha256_path(Pa.freeze_t)
    frozen = json.loads(Pa.freeze_t.read_text())
    out.mkdir(parents=True, exist_ok=True)
    info = {"run_id": f"pk-unscored-{frozen_sha[:12]}", "split": "unlabelled", "status": "none",
            "frozen_v3_sha256": frozen_sha, "arms_shown": ["A6", "C6"], "chips": [n for n, _ in chips],
            "crs": "EPSG:32643", "caption": CAPTION, "banner": BANNER, "attribution": ST.ATTRIBUTION,
            "tile_rule_sha256": T.sha256_file(P.rule) if P.rule.exists() else None}
    (out / "run_info.json").write_text(json.dumps(info, indent=1, sort_keys=True), encoding="utf-8")
    return (predict_fn or frozen_run.predict_split)(chips, out, frozen, workers)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=str(_ROOT))
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        C.require_not_unsealed(root)
        from atpk import at_protocol as AP
        AP.entry_guard(root)
        C.install_standard_hook(root)
        h = run_predict(root, workers=a.workers)
        print(f"PK predictions: h_pred={h}")
        return 0
    except C.protocol.ProtocolError as exc:
        return C.refuse_exit(exc)


if __name__ == "__main__":
    sys.exit(main())
