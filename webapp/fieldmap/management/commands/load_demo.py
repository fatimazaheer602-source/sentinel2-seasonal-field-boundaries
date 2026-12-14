"""Index one export in the database: `python -I webapp/manage.py load_demo <path/to/demo_manifest.json>`.

Verifies the sha256 of every listed file and refuses on any mismatch. Replaces the run with the same run_id
inside one transaction. Files stay where the export wrote them; the manifest must sit inside
settings.DEMO_DATA_DIR so that layer rows can hold paths relative to it.
"""
import hashlib
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from fieldexport.banners import BANNERS
from fieldmap.models import Chip, ChipScore, ExportRun, Layer

INT_SCORES = ("TP", "FP_masked", "FP_unmasked", "FN", "n_pred_total", "n_ref_scored")
FLOAT_SCORES = ("F1_masked", "F1_unmasked", "P_masked", "R", "OS", "US", "BF_2")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class Command(BaseCommand):
    help = "Verify and index an export (demo_manifest.json)."

    def add_arguments(self, parser):
        parser.add_argument("manifest")

    def handle(self, *args, **opts):
        mpath = Path(opts["manifest"]).resolve()
        if not mpath.is_file():
            raise CommandError(f"{mpath} does not exist")
        base = Path(settings.DEMO_DATA_DIR).resolve()
        if not mpath.parent.is_relative_to(base):
            raise CommandError(f"{mpath} is outside DEMO_DATA_DIR ({base}); set FIELDMAP_DATA_DIR")
        raw = mpath.read_bytes()
        m = json.loads(raw)
        if m.get("split") not in BANNERS or m.get("banner") != BANNERS[m["split"]]:
            raise CommandError(f"banner of run {m.get('run_id')!r} is not the fixed banner for split {m.get('split')!r}; refusing to load")
        rows = []
        for chip in m["chips"]:
            for lay in chip["layers"]:
                f = (mpath.parent / chip["file_id"] / lay["name"]).resolve()
                if not f.is_relative_to(mpath.parent) or not f.is_file():
                    raise CommandError(f"{chip['file_id']}/{lay['name']}: file missing or outside the export")
                if _sha256(f) != lay["sha256"]:
                    raise CommandError(f"{chip['file_id']}/{lay['name']}: sha256 mismatch, refusing to load")
                rows.append((chip["file_id"], lay["name"], f.relative_to(base).as_posix()))
        relpaths = {(a, b): c for a, b, c in rows}
        with transaction.atomic():
            ExportRun.objects.filter(run_id=m["run_id"]).delete()
            run = ExportRun.objects.create(
                run_id=m["run_id"], split=m["split"], banner=m["banner"], frozen_sha256=m["frozen_sha256"],
                code_sha256=m["code_sha256"], manifest_sha256=hashlib.sha256(raw).hexdigest(),
                created_utc=m["created_utc"], caption=m.get("caption") or "")
            n_layers = 0
            for c in m["chips"]:
                w, s, e, n = c["bbox_wgs84"]
                chip = Chip.objects.create(
                    run=run, file_id=c["file_id"], country=c["country"], labelled=c["labelled"], scored=c["scored"],
                    note=c.get("note", ""), west=w, south=s, east=e, north=n, footprint=json.dumps(c["footprint"]))
                Layer.objects.bulk_create([
                    Layer(chip=chip, name=l["name"], kind=l["kind"], arm=l.get("arm"), month=l.get("month"),
                          relpath=relpaths[(c["file_id"], l["name"])], sha256=l["sha256"],
                          n_features=l.get("n_features"), bounds=json.dumps(l["bounds"]) if l.get("bounds") else "")
                    for l in c["layers"]])
                n_layers += len(c["layers"])
                ChipScore.objects.bulk_create([
                    ChipScore(chip=chip, arm=arm, **{k: sc.get(k) for k in FLOAT_SCORES},
                              **{k: int(sc[k]) for k in INT_SCORES})
                    for arm, sc in c.get("scores", {}).items()])
        if opts.get("verbosity", 1) > 0:
            self.stdout.write(f"loaded {run.run_id}: {len(m['chips'])} chips, {n_layers} layers")
