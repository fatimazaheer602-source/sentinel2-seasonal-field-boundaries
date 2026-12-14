"""Views. They read the database and serve files the database lists; they import only Django and the
standard library (test W12) and never open an image or a mask (no numpy, rasterio, shapely or pyproj)."""
import hashlib
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.urls import reverse

from .models import Chip, ExportRun, Layer

FILE_ID_RE = re.compile(r"^[A-Z]{2,3}_[0-9]{1,6}$")
SCORE_FIELDS = ("F1_masked", "F1_unmasked", "P_masked", "R", "OS", "US", "BF_2", "TP", "FP_masked",
                "FP_unmasked", "FN", "n_pred_total", "n_ref_scored")
UNLABELLED_BANNER = "No reference data for these chips: predictions only; no score exists."
DEFAULT_ARM = "A6"
DEFAULT_ARM_FALLBACKS = ("A6", "A6^T")  # Austria arms carry a ^T / ^L suffix
CONTENT_TYPES = {".geojson": "application/geo+json", ".png": "image/png"}
REGION_KEYS = ("fr", "at", "pk", "blocks")
FRANCE_FREEZE_FILE = "frozen_v3.json"  # the France validation card shows the val run built from this freeze
BLOCK_LABELS = {"pk": "Punjab (Sahiwal)", "fr": "France (Beauce)", "at": "Austria (Marchfeld)"}


# ----------------------------------------------------------------------------- regions (demo-ui-redesign section 5)


def _is_block(run):
    """Large-area block runs: run_id "block-<region>-<12hex>", region in pk|fr|at."""
    return run.run_id.startswith("block-")


def _block_region(run):
    """The <region> part of a block run_id ("block-fr-1a2b3c4d5e6f" -> "fr"), or "" if malformed."""
    parts = run.run_id.split("-")
    return parts[1] if len(parts) >= 3 else ""


def _block_label(run):
    return BLOCK_LABELS.get(_block_region(run), run.run_id)


def _country(run):
    c = run.chips.values_list("country", flat=True).first()
    return c or ""


def _run_url(run):
    name = "unlabelled" if run.split == "unlabelled" else "map"
    return reverse(name) + "?run=" + run.run_id


def _run_kind(run):
    if run is None:
        return "synthetic"
    if run.split == "unlabelled":
        return "block" if _is_block(run) else "unlabelled"
    return run.split if run.split in ("val", "test", "at-test") else "synthetic"


def _newest(qs):
    return qs.order_by("-created_utc", "-id").first()


def _entry(run, label):
    with_pred = Layer.objects.filter(chip__run=run, kind="pred").values("chip_id")
    first = (Layer.objects.filter(chip__run=run, kind="truecolour", chip_id__in=with_pred).select_related("chip")
             .order_by("chip__file_id").first()
             or Layer.objects.filter(chip__run=run, kind="truecolour").select_related("chip").order_by("chip__file_id").first())
    thumb = reverse("chip-layer", args=[run.run_id, first.chip.file_id, first.name]) if first else None
    return {"label": label, "url": _run_url(run), "run_id": run.run_id, "n_tiles": run.chips.count(),
            "n_layers": run.chips.filter(layers__kind="pred").distinct().count(), "thumb": thumb,
            "thumb_id": first.chip.file_id if first else None}


def _france_val_run():
    vals = ExportRun.objects.filter(split="val")
    try:
        sha = hashlib.sha256((Path(settings.FROZEN_DIR) / FRANCE_FREEZE_FILE).read_bytes()).hexdigest()
    except OSError:
        sha = None
    if sha:
        hit = _newest(vals.filter(frozen_sha256=sha))
        if hit:
            return hit
    return _newest(vals)


def _regions():
    fr_entries = []
    test = _newest(ExportRun.objects.filter(split="test"))
    if test:
        fr_entries.append(_entry(test, "Open test tiles (results, read once)"))
    val = _france_val_run()
    if val:
        fr_entries.append(_entry(val, "Open validation tiles (selection numbers, not results)"))
    at = _newest(ExportRun.objects.filter(split="at-test"))
    at_entries = [_entry(at, "Open Austria test tiles (results, read once)")] if at else []
    pk = next((r for r in ExportRun.objects.filter(split="unlabelled").order_by("-created_utc", "-id")
               if not _is_block(r)), None)
    pk_entries = [_entry(pk, "Open Punjab tiles (unscored)")] if pk else []
    newest_block = {}
    for r in ExportRun.objects.filter(split="unlabelled").order_by("-created_utc", "-id"):
        if _is_block(r):
            newest_block.setdefault(_block_region(r), r)
    block_entries = [_entry(newest_block[k], "Open " + _block_label(newest_block[k]))
                     for k in ("pk", "fr", "at") if k in newest_block]
    others = [r for k, r in newest_block.items() if k not in ("pk", "fr", "at")]
    block_entries += [_entry(r, "Open " + _block_label(r)) for r in others]
    spec = [
        ("fr", "France", fr_entries, True, "Validation and test tiles"),
        ("at", "Austria", at_entries, True, "Test tiles"),
        ("pk", "Punjab", pk_entries, False, "Unscored tiles"),
        ("blocks", "Large areas (10 km blocks)", block_entries, False, "Unscored areas"),
    ]
    return [{"key": k, "title": t, "outlines": o, "kind": kind, "entries": e, "available": bool(e)}
            for k, t, e, o, kind in spec]


def _region_of(run):
    if run is None:
        return "", "No export loaded"
    kind = _run_kind(run)
    if kind == "val":
        return "fr", "France, validation tiles"
    if kind == "test":
        return "fr", "France, test tiles"
    if kind == "at-test":
        return "at", "Austria, test tiles"
    if kind == "unlabelled":
        return "pk", "Punjab, unscored tiles"
    if kind == "block":
        return "blocks", "Large area: " + _block_label(run)
    return "", "Synthetic sample"


def _footer_keys(run):
    source = "s2-earth-search" if run is not None and run.split == "unlabelled" else "ai4b"
    districts = run is None or not _is_block(run) or _block_region(run) == "pk"
    return source, districts


def _run_or_404(run_id):
    try:
        return ExportRun.objects.get(run_id=run_id)
    except ExportRun.DoesNotExist:
        raise Http404("no such run")


def _chip_or_404(run_id, file_id):
    if not FILE_ID_RE.match(file_id):
        raise Http404("bad chip id")
    run = _run_or_404(run_id)
    try:
        return run, Chip.objects.get(run=run, file_id=file_id)
    except Chip.DoesNotExist:
        raise Http404("no such chip")


def _selected_run(request, mode=None):
    """`?run=<run_id>`, else (unlabelled page) the newest unlabelled run, else the newest Austria block run, else the newest validation run, else the
    newest run of any split."""
    wanted = request.GET.get("run")
    if wanted:
        return _run_or_404(wanted)
    runs = ExportRun.objects.order_by("-created_utc", "-id")
    if mode == "unlabelled" and runs.filter(split="unlabelled").exists():
        return runs.filter(split="unlabelled").first()
    if mode != "unlabelled":
        at_block = next((r for r in runs.filter(split="unlabelled") if _is_block(r) and _block_region(r) == "at"), None)
        if at_block:
            return at_block
    return runs.filter(split="val").first() or runs.first()


def _visible_runs(selected=None):
    """Runs offered in every list: synthetic runs and superseded France validation runs are hidden (they stay in the
    database and stay reachable by ?run=<id>). The currently selected run is always kept so the select shows it."""
    keep = _france_val_run()
    out = []
    for r in ExportRun.objects.order_by("-created_utc", "-id"):
        kind = _run_kind(r)
        hidden = kind == "synthetic" or (kind == "val" and (keep is None or r.pk != keep.pk))
        if not hidden or (selected is not None and r.pk == selected.pk):
            out.append(r)
    return out


def _arms(run):
    return sorted(set(Layer.objects.filter(chip__run=run, kind="pred").values_list("arm", flat=True)))


def _static_if_built(name):
    """The static URL of a built chart file, or None. finders.find checks that the file exists; nothing is opened here."""
    return static(name) if finders.find(name) else None


def _page_config(run, mode):
    arms = _arms(run) if run else []
    kind = _run_kind(run) if run else "synthetic"
    key, crumb = _region_of(run)
    return {
        "runKind": kind, "regionKey": key, "crumb": crumb,
        "scoreKind": "selection" if kind == "val" else ("test" if kind in ("test", "at-test") else None),
        "scoreCaption": _score_caption(run),
        "mode": mode,
        "runId": run.run_id if run else None,
        "manifestSha": run.manifest_sha256 if run else None,
        "vizUrl": _static_if_built(f"fieldmap/viz/runs/{run.run_id}.json") if run else None,
        "regionsUrl": _static_if_built("fieldmap/viz/regions.json") if run else None,
        "banner": UNLABELLED_BANNER if mode == "unlabelled" else (run.banner if run else ""),
        "arms": arms,
        "defaultArm": next((a for a in DEFAULT_ARM_FALLBACKS if a in arms), arms[0] if arms else None),
        "chipsUrl": reverse("chips-geojson", args=[run.run_id]) if run else None,
        "chipUrlTemplate": reverse("chip-detail", args=[run.run_id, "AA_0"]).replace("AA_0", "{id}") if run else None,
        "layerUrlTemplate": (reverse("chip-layer", args=[run.run_id, "AA_0", "LAYER"])
                             .replace("AA_0", "{id}").replace("LAYER", "{name}")) if run else None,
    }


def _score_caption(run):
    split = run.split if run is not None else None
    if split in ("test", "at-test"):
        kind = "test split, read once"
    elif split == "val":
        kind = "selection number"
    else:
        return "No score exists for this run."
    return f"chip-level, {kind}; F1 1 = perfect, OS and US 0 = perfect"


def _and_join(items):
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _chrome(run):
    """Context shared by every page: region cards, header crumb, footer keys."""
    key, crumb = _region_of(run)
    source, districts = _footer_keys(run)
    regions = _regions()
    return {"regions": regions, "region_key": key, "crumb": crumb, "run_kind": _run_kind(run) if run else "synthetic",
            "block_region": _block_region(run) if run is not None and _is_block(run) else "",
            "footer_source": source, "footer_districts": districts,
            "nav_regions": [r for r in regions if r["available"]],
            "block_labels": _and_join([e["label"][5:] for e in regions[3]["entries"]])}


def _page(request, template, mode):
    run = _selected_run(request, mode)
    ctx = {
        "run": run, "runs": _visible_runs(run), "mode": mode,
        "banner": UNLABELLED_BANNER if mode == "unlabelled" else (run.banner if run else "No export loaded."),
        "config": _page_config(run, mode), "score_caption": _score_caption(run),
        "scored_run": bool(run and run.split in ("val", "test", "at-test")),
        "show_start": "run" not in request.GET and mode == "map",
        "is_labelled_kind": bool(run and run.split not in ("unlabelled",)),
    }
    ctx.update(_chrome(run))
    return render(request, template, ctx)


def map_view(request):
    return _page(request, "fieldmap/map.html", "map")


def unlabelled_view(request):
    return _page(request, "fieldmap/unlabelled.html", "unlabelled")


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _freeze_of(run):
    """The freeze file of this run: the configs/frozen*.json whose sha256 equals run.frozen_sha256, else None (a refrozen
    v2 or the synthetic run never shows a freeze that does not match)."""
    if run is None:
        return None
    for path in sorted(Path(settings.FROZEN_DIR).glob("frozen*.json")):
        try:
            if hashlib.sha256(path.read_bytes()).hexdigest() == run.frozen_sha256:
                return path.name, _read_json(path)
        except OSError:
            continue
    return None


MONTHS = ("March", "April", "May", "June", "July", "August")  # the six monthly composites, index 0..5
SETTING_KEYS = ("N", "m0", "tau", "month")
SAFE_SPLIT_RE = re.compile(r"^[a-z+]{1,20}$")


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fmt(v):
    return f"{v:.6g}" if isinstance(v, float) else str(v)


def _fmt4(v):
    """Settings for display: four significant figures for floats, a thousands separator for integers."""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float):
        return "{:.4g}".format(v) if v != int(v) or abs(v) < 1000 else "{:,}".format(int(v))
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


# Arms in display order, grouped like Figure 5 of the method page; the one-line description follows the table in section 5.4.
ARM_GROUPS = (
    ("Main methods", ("A6", "A1", "Amean", "C6", "B", "E1", "SKW", "KM", "GMM")),
    ("Settings chosen without labels", ("A6-LF", "C6-LF-Esp", "C6-LF", "KM-LF", "GMM-LF")),
    ("Floors", ("FG", "FS")),
    ("Same grid as the label-free variant", ("A6@base", "C6@base", "KM@base", "GMM@base")),
)
ARM_WHAT = {
    "A6": "SLIC + neighbour-only Ward on six NDVI dates (our method)",
    "A1": "the same on the single month selected on validation (July)",
    "Amean": "the same on the six-month mean NDVI (one value per pixel)",
    "C6": "CEWS-inspired re-implementation: edge votes, then watershed",
    "B": "boundary-first: a map of how different each pixel is from its neighbours, then watershed",
    "E1": "C6's machinery on one date",
    "SKW": "scikit-learn's connectivity-constrained Ward on A6's superpixels, stopped at A6's segment count",
    "KM": "per-pixel k-means on the six NDVI values, then connected pieces",
    "GMM": "per-pixel Gaussian mixture on the six NDVI values, then connected pieces",
    "A6-LF": "A6, with settings chosen by the Espindola score (no labels)",
    "C6-LF-Esp": "C6 with settings chosen by the Espindola score (no labels)",
    "C6-LF": "C6 with fixed constants (no labels)",
    "KM-LF": "KM with k chosen by the silhouette score (no labels)",
    "GMM-LF": "GMM with k chosen by BIC (no labels)",
    "FG": "regular grid floor, A6's segment count",
    "FS": "floor: A6's superpixels with no merging",
    "A6@base": "A6's grid-searched setting, searched over the label-free variant's grid",
    "C6@base": "C6's grid-searched setting, searched over the label-free variant's grid",
    "KM@base": "KM's grid-searched setting, searched over the label-free variant's grid",
    "GMM@base": "GMM's grid-searched setting, searched over the label-free variant's grid",
}
MECHANISM_LABELS = {
    "val-F1": "Highest validation F1 (selection)",
    "espindola": "Espindola score (no labels)",
    "silhouette": "Silhouette (no labels)",
    "bic": "BIC (no labels)",
    "derived": "Follows A6 or the label-free grid (not searched)",
    "fixed": "Fixed constants (no search)",
}
FOLLOWS_A6 = ("FS", "SKW")  # N and m0 are A6's, not chosen
SPLIT_LABELS = {
    "val": "Validation",
    "test": "Test (one read per country)",
    "train": "Training (Slovenian stress tiles only)",
    "train+val+test": "All splits (field-size statistics known before the grids were fixed)",
    "none": "None (image-only step, logged for completeness)",
}
DASH = "\u2014"


def _param_rows(frozen):
    """Rows of the settings table, grouped: {"header": title} rows and arm rows (arm, what, N, m0, tau, month, other, mechanism,
    searched). Only these fields are read: no validation score, no author/approval/notes/date key ever reaches the page."""
    arms = frozen.get("arms") if isinstance(frozen, dict) else None
    if not isinstance(arms, dict):
        return []
    listed = {a for _, names in ARM_GROUPS for a in names}
    groups = [(t, [a for a in names if a in arms]) for t, names in ARM_GROUPS]
    extra = sorted(a for a in arms if a not in listed)
    if extra:
        groups.append(("Other", extra))
    a6p = arms.get("A6", {}).get("params") if isinstance(arms.get("A6"), dict) else {}
    a6p = a6p if isinstance(a6p, dict) else {}
    rows = []
    for title, names in groups:
        if not names:
            continue
        rows.append({"header": title})
        for arm in names:
            a = arms[arm]
            if not isinstance(a, dict):
                continue
            p = a.get("params") if isinstance(a.get("params"), dict) else {}
            month = p.get("month")
            month_txt = MONTHS[month] if isinstance(month, int) and 0 <= month < len(MONTHS) else DASH
            other = ", ".join(f"{k} = {_fmt4(v)}" for k, v in sorted(p.items()) if k not in SETTING_KEYS and _num(v)) or DASH
            base, eff = a.get("configs_searched_base"), a.get("configs_searched_effective")
            mech = str(a.get("mechanism", ""))
            searched = DASH
            if _num(base) and _num(eff) and (base or eff) and mech not in ("derived", "fixed"):
                searched = f"{base:,}" if base == eff else f"{base:,} / {eff:,}"
            cells = {}
            for k in ("N", "m0", "tau"):
                cells[k] = _fmt4(p[k]) if _num(p.get(k)) else DASH
            if arm in FOLLOWS_A6:
                cells["N"] = "= A6 (" + (_fmt4(a6p["N"]) if _num(a6p.get("N")) else DASH) + ")"
                cells["m0"] = "= A6 (" + (_fmt4(a6p["m0"]) if _num(a6p.get("m0")) else DASH) + ")"
            rows.append({
                "arm": str(arm), "what": ARM_WHAT.get(str(arm), DASH), "N": cells["N"], "m0": cells["m0"], "tau": cells["tau"],
                "month": month_txt, "other": other,
                "mechanism": MECHANISM_LABELS.get(mech, DASH) if re.fullmatch(r"[A-Za-z0-9 _-]{1,30}", mech) else DASH,
                "searched": searched})
    return rows


def _touch_summary(touch):
    """Counts only: label reads in total, by split and by purpose. No id, date, evidence or free text is passed on."""
    if not isinstance(touch, list):
        return None
    rows = [r for r in touch if isinstance(r, dict)]
    if not rows:
        return None
    by_split = {}
    by_purpose = {"chose": 0, "none": 0}
    for r in rows:
        sp = str(r.get("split", ""))
        sp = SPLIT_LABELS.get(sp, "Other") if SAFE_SPLIT_RE.match(sp) else "Other"
        by_split[sp] = by_split.get(sp, 0) + 1
        used = str(r.get("used_for", "")).strip().lower()
        no_choice = used.startswith(("nothing", "no parameter")) or "only" in used
        by_purpose["none" if no_choice else "chose"] += 1
    return {"total": len(rows), "by_split": sorted(by_split.items(), key=lambda kv: (-kv[1], kv[0])),
            "chose": by_purpose["chose"], "none": by_purpose["none"]}


def about_view(request):
    run = _selected_run(request)
    found = _freeze_of(run)
    frozen = found[1] if found else None
    ctx = _chrome(run)
    ctx.update({
        "run": run, "runs": _visible_runs(run), "mode": "about",
        "is_austria": bool(run and run.run_id.startswith("at-")),
        "banner": run.banner if run else "No export loaded.",
        "param_rows": _param_rows(frozen) if frozen is not None else [],
        "frozen_name": found[0] if found else None,
        "touch": _touch_summary(_read_json(settings.LABEL_TOUCH_JSON)),
    })
    return render(request, "fieldmap/about.html", ctx)


def method_view(request):
    """The "How it works" page: static text and tables, nothing read from the database but the header context."""
    run = _selected_run(request)
    ctx = _chrome(run)
    ctx.update({"run": run, "mode": "method", "banner": ""})
    return render(request, "fieldmap/method.html", ctx)


def overview_view(request):
    """Short overview: concept, what we did, no-training, results, limits. Static text; numbers from results.json."""
    run = _selected_run(request)
    ctx = _chrome(run)
    ctx.update({"run": run, "mode": "overview", "banner": ""})
    return render(request, "fieldmap/overview.html", ctx)


def dashboard_view(request):
    """Dashboard: headline numbers, test scores, H1, field sizes, links into the map. Numbers come from static JSON in the browser."""
    run = _selected_run(request)
    ctx = _chrome(run)
    ctx.update({"run": run, "mode": "dashboard", "banner": ""})
    return render(request, "fieldmap/dashboard.html", ctx)


# ----------------------------------------------------------------------------- API


def runs_api(request):
    return JsonResponse({"runs": [
        {"run_id": r.run_id, "split": r.split, "banner": r.banner,
         "frozen_sha256": r.frozen_sha256, "code_sha256": r.code_sha256, "manifest_sha256": r.manifest_sha256,
         "n_chips": r.chips.count()} for r in _visible_runs()]})


def _scores_of(chip):
    return {s.arm: {k: getattr(s, k) for k in SCORE_FIELDS} for s in chip.scores.all()}


def chips_geojson(request, run_id):
    run = _run_or_404(run_id)
    feats = []
    for c in run.chips.prefetch_related("scores", "layers").order_by("file_id"):
        feats.append({
            "type": "Feature", "geometry": json.loads(c.footprint),
            "properties": {"file_id": c.file_id, "labelled": c.labelled, "scored": c.scored, "note": c.note,
                           "has_layers": any(layer.kind == "pred" for layer in c.layers.all()),
                           "has_ref": any(layer.kind == "ref" for layer in c.layers.all()),
                           "bbox": [c.west, c.south, c.east, c.north], "scores": _scores_of(c)},
        })
    return JsonResponse({"type": "FeatureCollection", "features": feats}, content_type="application/geo+json")


def chip_detail(request, run_id, file_id):
    run, chip = _chip_or_404(run_id, file_id)
    layers = []
    for layer in chip.layers.order_by("kind", "arm", "month", "name"):
        layers.append({
            "name": layer.name, "kind": layer.kind, "arm": layer.arm, "month": layer.month,
            "n_features": layer.n_features, "bounds": json.loads(layer.bounds) if layer.bounds else None,
            "url": reverse("chip-layer", args=[run.run_id, chip.file_id, layer.name]),
        })
    return JsonResponse({
        "run_id": run.run_id, "split": run.split, "banner": run.banner, "file_id": chip.file_id,
        "country": chip.country, "labelled": chip.labelled, "scored": chip.scored, "note": chip.note,
        "bbox": [chip.west, chip.south, chip.east, chip.north], "scores": _scores_of(chip), "layers": layers,
    })


def chip_layer(request, run_id, file_id, layer_name):
    run, chip = _chip_or_404(run_id, file_id)
    try:
        layer = Layer.objects.get(chip=chip, name=layer_name)  # only files the database lists
    except Layer.DoesNotExist:
        raise Http404("no such layer")
    base = Path(settings.DEMO_DATA_DIR).resolve()
    path = (base / layer.relpath).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise Http404("file outside the data directory or missing")
    ctype = CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(open(path, "rb"), content_type=ctype)
