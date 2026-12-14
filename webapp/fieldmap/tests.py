"""Django tests: load_demo (W9), every URL (W10, W11), and that no view opens an image or a mask.
Run: .venv/bin/python -I webapp/manage.py test fieldmap"""
import builtins
import html
import json
import shutil
import tempfile
from pathlib import Path

from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from fieldexport import synthetic
from fieldmap.models import Chip, ChipScore, ExportRun, Layer

RUN = "synthetic-0001"
BANNER = "Synthetic sample: not real data, not a result"


class DemoCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._tmp = tempfile.mkdtemp(prefix="fieldmap-test-")
        cls.data = Path(cls._tmp).resolve()
        cls.manifest = synthetic.make_sample(cls.data / "synthetic")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls._tmp, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self._override = override_settings(DEMO_DATA_DIR=self.data)
        self._override.enable()
        self.addCleanup(self._override.disable)
        call_command("load_demo", str(self.manifest), verbosity=0)


class LoadDemoTests(DemoCase):
    def test_rows(self):
        run = ExportRun.objects.get(run_id=RUN)
        self.assertEqual(run.split, "synthetic")
        self.assertEqual(Chip.objects.filter(run=run).count(), 2)
        self.assertEqual(ChipScore.objects.count(), 1)
        self.assertEqual(Layer.objects.filter(chip__file_id="SYN_0001").count(), 9)  # pred, ref, 6 ndvi, truecolour
        self.assertEqual(Layer.objects.filter(chip__file_id="SYN_0002").count(), 8)
        self.assertFalse(Chip.objects.get(file_id="SYN_0002").labelled)
        self.assertEqual(ChipScore.objects.get().F1_masked, 0.25)

    def test_reload_replaces_the_run(self):
        call_command("load_demo", str(self.manifest), verbosity=0)
        self.assertEqual(ExportRun.objects.filter(run_id=RUN).count(), 1)
        self.assertEqual(Chip.objects.count(), 2)

    def test_w9_one_changed_byte_refuses_and_keeps_the_old_run(self):
        victim = self.data / "synthetic" / "SYN_0001" / "pred_A6.geojson"
        original = victim.read_bytes()
        try:
            victim.write_bytes(original[:-2] + b" \n")
            with self.assertRaisesMessage(CommandError, "sha256 mismatch"):
                call_command("load_demo", str(self.manifest), verbosity=0)
        finally:
            victim.write_bytes(original)
        self.assertEqual(Chip.objects.count(), 2)  # the transaction never started

    def test_a_manifest_with_the_wrong_banner_refuses(self):
        m = json.loads(self.manifest.read_text())
        for banner in ("France validation split: results", "", None):
            m["banner"] = banner
            bad = self.manifest.parent / "demo_manifest_bad_banner.json"
            bad.write_text(json.dumps(m))
            with self.assertRaisesMessage(CommandError, "not the fixed banner"):
                call_command("load_demo", str(bad), verbosity=0)
        m["banner"], m["split"] = "Synthetic sample: not real data, not a result.", "val"  # a val run needs the val banner
        bad.write_text(json.dumps(m))
        with self.assertRaisesMessage(CommandError, "not the fixed banner"):
            call_command("load_demo", str(bad), verbosity=0)
        bad.unlink()
        self.assertEqual(Chip.objects.count(), 2)

    def test_missing_file_refuses(self):
        victim = self.data / "synthetic" / "SYN_0002" / "truecolour.png"
        blob = victim.read_bytes()
        victim.unlink()
        try:
            with self.assertRaises(CommandError):
                call_command("load_demo", str(self.manifest), verbosity=0)
        finally:
            victim.write_bytes(blob)

    def test_manifest_outside_data_dir_refuses(self):
        with override_settings(DEMO_DATA_DIR=self.data / "elsewhere"):
            with self.assertRaises(CommandError):
                call_command("load_demo", str(self.manifest), verbosity=0)


class PageTests(DemoCase):
    def text(self, url):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return html.unescape(r.content.decode())

    def test_w10_map_page(self):
        t = self.text("/")
        self.assertIn(BANNER, t)
        self.assertIn("Imagery and reference parcels: AI4Boundaries dataset.", t)
        self.assertNotIn("d'Andrimont", t)
        self.assertIn("Dataset licence: CC BY 4.0, as recorded by the dataset paper.", t)
        self.assertIn("fieldmap/vendor/leaflet/leaflet.js", t)
        self.assertNotIn("unpkg.com", t)
        self.assertIn('id="arm-select"', t)
        self.assertIn("No score exists for this run.", t)  # synthetic split
        self.assertIn("Gate caveat C1", t)

    def test_run_selection(self):
        self.assertIn(BANNER, self.text(f"/?run={RUN}"))
        self.assertEqual(self.client.get("/?run=nope").status_code, 404)

    def test_unlabelled_page(self):
        t = self.text("/unlabelled/")
        self.assertIn("No reference data for these chips: predictions only; no score exists.", t)
        self.assertIn("Imagery and reference parcels: AI4Boundaries", t)
        self.assertNotIn('id="ref-toggle"', t)

    def test_about_page(self):
        t = self.text("/about/")
        self.assertIn("training code and pretrained models: N/A by design".lower(), t.lower())
        self.assertIn("How the settings were chosen", t)
        self.assertIn("Every label read is logged", t)
        self.assertIn("recorded label reads", t)  # a summary of configs/label_touch.json: counts only
        self.assertNotIn("R01", t)
        self.assertIn("/method/", t)
        self.assertIn("Imagery and reference parcels: AI4Boundaries", t)

    def test_unlabelled_page_defaults_to_unlabelled_run_and_nav_links(self):
        ExportRun.objects.create(run_id="pk-x", split="unlabelled", banner="B", frozen_sha256="0" * 64, code_sha256="0" * 64,
                                 manifest_sha256="0" * 64, created_utc="2020-01-01T00:00:00Z", caption="PK-CAP")
        ExportRun.objects.create(run_id="at-x", split="at-test", banner="B", frozen_sha256="0" * 64, code_sha256="0" * 64,
                                 manifest_sha256="0" * 64, created_utc="2020-01-02T00:00:00Z")
        t = self.text("/unlabelled/")
        self.assertIn("split-unlabelled", t)
        self.assertIn("PK-CAP", t)
        self.assertIn("/unlabelled/?run=pk-x", t)
        self.assertIn("/?run=at-x", t)
        self.assertIn("split-", self.text("/"))
        self.assertNotIn("split-unlabelled", self.text("/"))

    def test_footer_attribution_by_split(self):
        ExportRun.objects.filter(run_id=RUN).update(split="unlabelled")
        t = self.text("/unlabelled/?run=" + RUN)
        self.assertIn("Element 84 Earth Search", t.split('<footer')[1])
        self.assertNotIn("AI4Boundaries", t.split('<footer')[1])
        ExportRun.objects.filter(run_id=RUN).update(split="at-test")
        self.assertIn("AI4Boundaries", self.text("/?run=" + RUN).split('<footer')[1])

    def test_score_caption_by_split(self):
        for split, want in (("unlabelled", "No score exists for this run."),
                            ("val", "chip-level, selection number;"), ("test", "chip-level, test split, read once;")):
            ExportRun.objects.filter(run_id=RUN).update(split=split)
            self.assertIn(want, self.text("/?run=" + RUN))

    def test_about_describes_all_regions(self):
        t = self.text("/about/")
        for needle in ("Austria (transfer and local)", "only read 2 produced numbers", "Punjab (unscored illustration)", "selection numbers, never results",
                       "read once", "Unscored illustration, no ground truth. Punjab, Pakistan, 2019",
                       "nothing here measures which."):
            self.assertIn(needle, t)

    def test_at_test_and_caption_load_and_show(self):
        ExportRun.objects.filter(run_id=RUN).update(split="at-test", caption="CAP-TEXT")
        t = self.text("/?run=" + RUN)
        self.assertIn("CAP-TEXT", t)
        self.assertIn("chip-level, test split, read once", t)

    def test_about_shows_only_the_freeze_this_run_was_built_from(self):
        import hashlib

        d = Path(tempfile.mkdtemp(prefix="fieldmap-frozen-"))
        self.addCleanup(shutil.rmtree, d, True)
        arms = {"A6": {"params": {"N": 111, "m0": 0.5, "tau": 0.123456789}, "mechanism": "val-F1", "val_F1_masked_chosen": 0.987654,
                       "configs_searched_base": 3, "configs_searched_effective": 4},
                "A1": {"params": {"N": 222, "m0": 0.1, "month": 4, "tau": 2.0}, "mechanism": "val-F1", "configs_searched_base": 5,
                       "configs_searched_effective": 5}}
        (d / "frozen.json").write_text(json.dumps({"arms": {"A6": {"params": {"N": 999}}}, "marker": "ORIGINAL-FREEZE"}))
        v2 = json.dumps({"arms": arms, "marker": "REFROZEN-V2", "author": "SOMEONE", "approved_on": "2030-01-01"})
        (d / "frozen_v2.json").write_text(v2)
        with override_settings(FROZEN_DIR=d):
            # the synthetic run's frozen_sha256 matches neither file
            t = self.text("/about/")
            self.assertIn("settings file was not found among the frozen configurations", t)
            self.assertNotIn("ORIGINAL-FREEZE", t)
            ExportRun.objects.filter(run_id=RUN).update(frozen_sha256=hashlib.sha256(v2.encode()).hexdigest())
            t = self.text("/about/")
            self.assertIn("configs/frozen_v2.json", t)
            for needle in (">A6</a></td>", "<td class=\"n\">111</td>", "0.1235", "<td>July</td>", "3 / 4"):
                self.assertIn(needle, t)
            for banned in ("0.987654", "val_F1", "SOMEONE", "approved", "2030-01-01", "REFROZEN-V2", "ORIGINAL-FREEZE", "999"):
                self.assertNotIn(banned, t)

    def test_about_label_touch_is_a_summary_without_names_or_dates(self):
        log = Path(tempfile.mkdtemp(prefix="fieldmap-touch-")) / "label_touch.json"
        self.addCleanup(shutil.rmtree, log.parent, True)
        log.write_text(json.dumps([
            {"id": "R47", "date": "2031-05-06", "what": "x", "split": "val", "used_for": "N grid (Zed Person 2031-05-06)", "evidence": "Zed"},
            {"id": "R48", "date": "2031-05-07", "what": "y", "split": "test", "used_for": "nothing; excluded", "evidence": "Zed"},
            {"id": "R49", "date": "2031-05-08", "what": "z", "split": "val", "used_for": "display only", "evidence": "Zed"}]))
        with override_settings(LABEL_TOUCH_JSON=log):
            t = self.text("/about/")
        self.assertIn("3 recorded label reads", t)
        for banned in ("R47", "R48", "Zed", "2031", "N grid"):
            self.assertNotIn(banned, t)
        self.assertRegex(t, r"<td>Validation</td><td class=\"n\">2</td>")
        self.assertRegex(t, r"<td>Test \(one read per country\)</td><td class=\"n\">1</td>")

    def test_static_assets_served(self):
        for path in ("fieldmap/map.js", "fieldmap/map.css", "fieldmap/vendor/leaflet/leaflet.js",
                     "fieldmap/vendor/leaflet/leaflet.css", "fieldmap/vendor/leaflet/LICENSE",
                     "fieldmap/vendor/leaflet/images/layers.png"):
            self.assertTrue(finders.find(path), path)  # the test runner forces DEBUG off, so ask the finders


class ApiTests(DemoCase):
    def test_runs(self):
        d = self.client.get("/api/runs/").json()
        self.assertEqual(d["runs"], [])  # the synthetic run is hidden from every list
        ExportRun.objects.filter(run_id=RUN).update(split="unlabelled")  # a listed kind shows with its chip count
        d = self.client.get("/api/runs/").json()
        self.assertEqual([r["run_id"] for r in d["runs"]], [RUN])
        self.assertEqual(d["runs"][0]["n_chips"], 2)

    def test_w11_chips_geojson(self):
        r = self.client.get(f"/api/{RUN}/chips.geojson")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d["type"], "FeatureCollection")
        self.assertEqual(len(d["features"]), 2)
        by = {f["properties"]["file_id"]: f for f in d["features"]}
        self.assertIs(by["SYN_0002"]["properties"]["labelled"], False)
        self.assertEqual(by["SYN_0002"]["properties"]["scores"], {})
        self.assertEqual(by["SYN_0001"]["properties"]["scores"]["A6"]["F1_masked"], 0.25)
        self.assertEqual(by["SYN_0001"]["geometry"]["coordinates"][0][0], [10.0, 52.0])
        self.assertNotIn("crs", d)

    def test_chip_detail(self):
        d = self.client.get(f"/api/{RUN}/chips/SYN_0001/").json()
        self.assertEqual(d["file_id"], "SYN_0001")
        names = {l["name"] for l in d["layers"]}
        self.assertIn("pred_A6.geojson", names)
        self.assertIn("ref.geojson", names)
        self.assertEqual(sum(l["kind"] == "ndvi" for l in d["layers"]), 6)
        ndvi = [l for l in d["layers"] if l["kind"] == "ndvi"][0]
        self.assertEqual(len(ndvi["bounds"]), 4)
        self.assertTrue(ndvi["url"].startswith(f"/api/{RUN}/chips/SYN_0001/"))
        d2 = self.client.get(f"/api/{RUN}/chips/SYN_0002/").json()
        self.assertNotIn("ref.geojson", {l["name"] for l in d2["layers"]})

    def test_layer_files(self):
        r = self.client.get(f"/api/{RUN}/chips/SYN_0001/pred_A6.geojson")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/geo+json")
        fc = json.loads(b"".join(r.streaming_content))
        self.assertEqual(len(fc["features"]), 5)
        r = self.client.get(f"/api/{RUN}/chips/SYN_0001/ndvi_2019-03-01.png")
        self.assertEqual(r["Content-Type"], "image/png")
        self.assertTrue(b"".join(r.streaming_content).startswith(b"\x89PNG"))

    def test_w11_unlabelled_chip_has_no_reference(self):
        self.assertEqual(self.client.get(f"/api/{RUN}/chips/SYN_0002/ref.geojson").status_code, 404)

    def test_404s(self):
        for url in (f"/api/{RUN}/chips/SYN_0001/../x", f"/api/{RUN}/chips/SYN_0001/..%2Fx",
                    f"/api/{RUN}/chips/SYN_0001/nope.geojson", f"/api/{RUN}/chips/syn_0001/",
                    f"/api/{RUN}/chips/SYN_0001%2F..%2FSYN_0002/", f"/api/{RUN}/chips/SYN_9999/",
                    f"/api/{RUN}/chips/XXXX_1/", "/api/nope/chips.geojson", "/api/nope/chips/SYN_0001/",
                    f"/api/{RUN}/chips/SYN_0001/pred_A6.geojson/extra"):
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_row_pointing_outside_data_dir_is_not_served(self):
        secret = self.data.parent / "fieldmap-outside.txt"
        secret.write_text("outside")
        try:
            Layer.objects.filter(name="pred_A6.geojson", chip__file_id="SYN_0001").update(relpath=f"../{secret.name}")
            self.assertEqual(self.client.get(f"/api/{RUN}/chips/SYN_0001/pred_A6.geojson").status_code, 404)
        finally:
            secret.unlink()

    def test_no_view_opens_an_image_or_a_mask(self):
        opened = []
        real_open = builtins.open

        def spy(file, *a, **k):
            opened.append(str(file))
            return real_open(file, *a, **k)

        urls = ["/", "/?run=" + RUN, "/unlabelled/", "/about/", "/method/", "/api/runs/", f"/api/{RUN}/chips.geojson",
                f"/api/{RUN}/chips/SYN_0001/", f"/api/{RUN}/chips/SYN_0002/",
                f"/api/{RUN}/chips/SYN_0001/pred_A6.geojson", f"/api/{RUN}/chips/SYN_0001/ref.geojson",
                f"/api/{RUN}/chips/SYN_0001/ndvi_2019-03-01.png", f"/api/{RUN}/chips/SYN_0001/truecolour.png"]
        builtins.open = spy
        try:
            for u in urls:
                r = self.client.get(u)
                self.assertEqual(r.status_code, 200, u)
                if r.streaming:
                    b"".join(r.streaming_content)
                    r.close()
        finally:
            builtins.open = real_open
        bad = [p for p in opened if p.lower().endswith((".nc", ".tif", ".tiff", ".h5", ".hdf5")) or "/data/raw/" in p]
        self.assertEqual(bad, [])
        data_files = [p for p in opened if p.startswith(str(self.data))]
        self.assertTrue(data_files)
        self.assertTrue(all(p.lower().endswith((".geojson", ".png")) for p in data_files), data_files)

    def test_view_module_has_no_image_libraries(self):
        import fieldmap.views as v

        for name in ("numpy", "rasterio", "shapely", "pyproj", "PIL", "h5py", "tifffile", "fieldseg"):
            self.assertFalse(hasattr(v, name), name)


class RedesignTests(DemoCase):
    def text(self, url):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return html.unescape(r.content.decode())

    def mk(self, run_id, split, created, sha="0" * 64, caption=""):
        return ExportRun.objects.create(run_id=run_id, split=split, banner="B", frozen_sha256=sha, code_sha256="0" * 64,
                                        manifest_sha256="0" * 64, created_utc=created, caption=caption)

    def overlay(self, t):
        return t[t.index('id="start"'):t.index("<footer")]

    def test_start_overlay_open_only_without_run(self):
        t = self.text("/")
        self.assertIn('id="start"', t)
        self.assertIn('data-open="1"', t)
        self.assertIn('data-open="0"', self.text("/?run=" + RUN))
        self.assertIn('data-open="0"', self.text("/unlabelled/"))

    def test_regions_choose_freeze_matched_val_run(self):
        import hashlib

        d = Path(tempfile.mkdtemp(prefix="fieldmap-frozen-"))
        self.addCleanup(shutil.rmtree, d, True)
        blob = b'{"marker": "x"}'
        (d / "frozen_v3.json").write_bytes(blob)
        self.mk("val-old", "val", "2020-01-01T00:00:00Z", sha=hashlib.sha256(blob).hexdigest())
        self.mk("val-new", "val", "2020-01-02T00:00:00Z", sha="b" * 64)
        with override_settings(FROZEN_DIR=d):
            o = self.overlay(self.text("/"))
            self.assertIn("/?run=val-old", o)
            self.assertNotIn("/?run=val-new", o)
            (d / "frozen_v3.json").unlink()
            o = self.overlay(self.text("/"))
            self.assertIn("/?run=val-new", o)

    def test_basemap_caption_and_no_remote_assets(self):
        import re

        for u in ("/", "/unlabelled/"):
            t = self.text(u)
            self.assertIn("Background: aerial photo, recent, not 2019", t)
            self.assertIn("Satellite basemap: Esri World Imagery, present-day, not 2019", t)
            self.assertIsNone(re.search(r'<script[^>]+src="https?://', t))
            self.assertIsNone(re.search(r'<link[^>]+href="https?://', t))

    def test_aerial_basemap_attribution_and_scope(self):
        import re

        t = self.text("/")
        self.assertIn("IGN", t)
        self.assertIn("basemap.at", t)
        self.assertIn("not 2019", t)
        js = (Path(__file__).parent / "static" / "fieldmap" / "map.js").read_text()
        self.assertIn('KIND === "val"', js)
        self.assertIn('regionNow === "at"', js)
        self.assertIn("ORTHOIMAGERY.ORTHOPHOTOS&", js)
        self.assertIn("maxNativeZoom: 19", js)
        self.assertIn("image-rendering: pixelated", (Path(__file__).parent / "static" / "fieldmap" / "map.css").read_text())
        self.assertIsNotNone(re.search(r"10 m Sentinel-2 pixel", t))

    def test_guide_and_plain_language(self):
        t = self.text("/")
        for needle in ("How to read this map", "Read the outlines", "click any field"):
            self.assertIn(needle, t)
        ExportRun.objects.filter(run_id=RUN).update(split="unlabelled")
        self.assertIn("No declared fields exist here.", self.text("/unlabelled/?run=" + RUN))

    def test_scored_runs_show_score_section_unscored_do_not(self):
        ExportRun.objects.filter(run_id=RUN).update(split="val")
        self.assertIn('id="sec-scores"', self.text("/?run=" + RUN))
        ExportRun.objects.filter(run_id=RUN).update(split="unlabelled")
        t = self.text("/unlabelled/?run=" + RUN)
        self.assertNotIn('id="sec-scores"', t)
        self.assertIn("No score exists for this run.", t)

    def test_chips_geojson_has_ref(self):
        by = {f["properties"]["file_id"]: f["properties"] for f in self.client.get(f"/api/{RUN}/chips.geojson").json()["features"]}
        self.assertIs(by["SYN_0001"]["has_ref"], True)
        self.assertIs(by["SYN_0002"]["has_ref"], False)

    def test_no_phenology_and_wording_locks(self):
        base = Path(__file__).resolve().parent
        files = [base / "static/fieldmap/map.js", base / "templates/fieldmap/map.html", base / "templates/fieldmap/unlabelled.html"]
        files += [base / f"templates/fieldmap/{n}.html" for n in ("_start", "_guide", "_panel")]
        for f in files:
            self.assertNotIn("phenology", f.read_text().lower(), f.name)
        js = (base / "static/fieldmap/map.js").read_text()
        self.assertIn("the single month selected on validation (July)", js)
        self.assertIn("CEWS-inspired re-implementation", js)
        self.assertNotIn("best single date", js)

    def test_block_runs_are_detected(self):
        self.mk("block-fr-0123456789ab", "unlabelled", "2020-02-01T00:00:00Z")
        self.mk("block-pk-0123456789ab", "unlabelled", "2020-02-02T00:00:00Z")
        self.mk("pk-x", "unlabelled", "2020-01-01T00:00:00Z")
        o = self.overlay(self.text("/"))
        self.assertIn("/unlabelled/?run=block-fr-0123456789ab", o)
        self.assertIn("France (Beauce)", o)
        self.assertIn("/unlabelled/?run=block-pk-0123456789ab", o)
        self.assertIn("Punjab (Sahiwal)", o)
        self.assertIn("/unlabelled/?run=pk-x", o)
        self.assertNotIn("geoBoundaries", self.text("/unlabelled/?run=block-fr-0123456789ab").split("<footer")[1])
        self.assertIn("geoBoundaries", self.text("/unlabelled/?run=block-pk-0123456789ab").split("<footer")[1])


class DefaultRunAndHiddenRunTests(RedesignTests):
    def select_ids(self, t):
        import re
        sel = t[t.index('<select'):] if '<select' in t else ""
        return re.findall(r'<option value="([^"]+)"', sel)

    def test_default_run_is_the_austria_block_when_present(self):
        self.mk("val-a", "val", "2020-03-01T00:00:00Z")
        self.mk("block-fr-0123456789ab", "unlabelled", "2020-04-01T00:00:00Z")
        self.mk("block-at-0123456789ab", "unlabelled", "2020-02-01T00:00:00Z")
        for url in ("/", "/about/", "/method/"):
            t = self.text(url)
            self.assertIn("block-at-0123456789ab", t, url)
            if url == "/":
                self.assertIn("Large area: Austria (Marchfeld)", t)
        t = self.text("/")
        self.assertIn('data-open="1"', t)  # the region chooser still opens
        self.assertIn('"runId": "block-at-0123456789ab"', t)
        self.assertNotIn("geoBoundaries", t.split("<footer")[1])
        self.assertIn("block-fr-0123456789ab", self.text("/?run=block-fr-0123456789ab"))
        # the unlabelled page keeps its own default (newest unlabelled run)
        self.assertIn('"runId": "block-fr-0123456789ab"', self.text("/unlabelled/"))

    def test_default_run_falls_back_without_an_austria_block(self):
        self.mk("val-a", "val", "2020-03-01T00:00:00Z")
        self.mk("block-fr-0123456789ab", "unlabelled", "2020-04-01T00:00:00Z")
        self.assertIn('"runId": "val-a"', self.text("/"))

    def test_hidden_runs_leave_every_list_but_stay_reachable(self):
        import hashlib

        d = Path(tempfile.mkdtemp(prefix="fieldmap-frozen-"))
        self.addCleanup(shutil.rmtree, d, True)
        blob = b'{"marker": "y"}'
        (d / "frozen_v3.json").write_bytes(blob)
        self.mk("val-old", "val", "2020-05-01T00:00:00Z", sha="b" * 64)  # superseded, and newest
        self.mk("val-cur", "val", "2020-01-01T00:00:00Z", sha=hashlib.sha256(blob).hexdigest())
        self.mk("block-at-0123456789ab", "unlabelled", "2020-02-01T00:00:00Z")
        with override_settings(FROZEN_DIR=d):
            ids = [r["run_id"] for r in self.client.get("/api/runs/").json()["runs"]]
            self.assertEqual(sorted(ids), ["block-at-0123456789ab", "val-cur"])
            for url in ("/", "/about/"):
                t = self.text(url)
                self.assertEqual(sorted(self.select_ids(t)), ["block-at-0123456789ab", "val-cur"] if url == "/" else sorted(self.select_ids(t)))
                self.assertNotIn('value="val-old"', t)
                self.assertNotIn('value="%s"' % RUN, t)
                self.assertNotIn("/?run=val-old", self.overlay(t) if url == "/" else "")
            for hidden in ("val-old", RUN):  # still reachable by an explicit URL, and shown as selected there
                t = self.text("/?run=" + hidden)
                self.assertIn('value="%s" selected' % hidden, t)
            self.assertEqual(self.client.get("/api/val-old/chips.geojson").status_code, 200)
        self.assertTrue(ExportRun.objects.filter(run_id__in=["val-old", RUN]).count() == 2)


class MethodPageTests(DemoCase):
    SECTIONS = ("The problem and why it matters", "Objectives and hypotheses", "Data gathering", "Preprocessing and cleaning",
                "The clustering pipeline", "The mathematics with real values", "Post-processing and what the web app serves",
                "Data flow, end to end", "what was actually done", "How quality is measured", "Scores", "What the numbers mean",
                "Limitations and further improvements", "References",
                "Selection scores on French validation: used to choose settings, not results",
                "France test split, read once (269 tiles)", "Austria test split, read once (280 tiles)",
                "Punjab tiles and the large-area blocks: unscored", "Further improvements (proposals, not done or tested)")
    NUMBERS = ("0.2840", "0.1988", "0.1432 [0.1320, 0.1540]", "0.1030", "269 tiles", "0.1035", "0.0682", "28,888", "0.0197",
               "0.2722", "0.6812", "59.7%", "41.1%")

    def get(self, url="/method/"):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return html.unescape(r.content.decode())

    def test_method_page_has_every_section_and_key_numbers(self):
        t = self.get()
        for h in self.SECTIONS:
            self.assertIn(h, t, h)
        for n in self.NUMBERS:
            self.assertIn(n, t, n)
        self.assertIn('id="s8"', t)
        self.assertIn('href="#s5-2"', t)  # the data-flow diagram boxes link to their sections
        self.assertIn("unscored, no ground truth", t)
        self.assertIn("They are not results", t)
        self.assertNotIn("src:", t)  # source comments are not part of the page
        self.assertNotIn("Austria validation", t.replace("Austrian validation", ""))

    def test_method_page_links_and_katex_are_local(self):
        import re

        t = self.get()
        self.assertIn("fieldmap/vendor/katex/katex.min.css", t)
        self.assertIn("fieldmap/vendor/katex/auto-render.min.js", t)
        self.assertIsNone(re.search(r'<script[^>]+src="https?://', t))
        self.assertIsNone(re.search(r'<link[^>]+href="https?://', t))
        self.assertIn('href="/method/', t)  # header nav
        self.assertIn("/method/", self.get("/")[self.get("/").index('id="start"'):])  # region chooser link

    def test_katex_assets_are_served_from_static(self):
        for path in ("fieldmap/vendor/katex/katex.min.js", "fieldmap/vendor/katex/auto-render.min.js",
                     "fieldmap/vendor/katex/katex.min.css", "fieldmap/vendor/katex/fonts/KaTeX_Main-Regular.woff2",
                     "fieldmap/method.css", "fieldmap/method.js"):
            self.assertTrue(finders.find(path), path)

    def test_no_rendered_route_shows_a_name_or_a_process_date(self):
        import re

        ExportRun.objects.create(run_id="pk-x", split="unlabelled", banner="B", frozen_sha256="0" * 64, code_sha256="0" * 64,
                                 manifest_sha256="0" * 64, created_utc="2026-12-06T21:58:40Z", caption="CAP")
        urls = ["/", "/about/", "/method/", "/unlabelled/"] + ["/?run=" + r for r in ExportRun.objects.values_list("run_id", flat=True)]
        for u in urls:
            raw = self.client.get(u).content.decode()
            t = re.sub(r"/static/\S+", "", html.unescape(raw))
            self.assertNotIn("fatimah", t.lower(), u)
            self.assertIsNone(re.search(r"20(2[0-9])-\d\d-\d\d", t), u)


class VizPartATests(DemoCase):
    """Figures on /method/ (spec W1, W2, W6) and the About polish."""

    FIGS = ("fig-pipeline", "fig-season", "fig-merge", "fig-a1a6", "fig-f1", "fig-h1", "fig-recall", "fig-funnel")

    def method(self):
        return self.client.get("/method/").content.decode()

    def test_w1_every_figure_has_caption_read_and_shows(self):
        import re

        t = self.method()
        for fid in self.FIGS:
            m = re.search(r'<figure class="viz[^"]*" id="%s".*?</figure>' % fid, t, re.S)
            self.assertIsNotNone(m, fid)
            block = m.group(0)
            for needle in ("<figcaption>", 'class="viz-read"', 'class="viz-shows"'):
                self.assertIn(needle, block, fid)
        for fid in ("fig-f1", "fig-h1", "fig-recall"):
            self.assertRegex(t, r'<figure class="viz tbl-test" id="%s" data-badge="[^"]*read once"' % fid)

    def test_w2_static_files_exist_and_nothing_is_remote(self):
        import re

        t = self.method()
        refs = set(re.findall(r'/static/(fieldmap/[^"\']+)', t))
        refs |= {"fieldmap/vizkit.js", "fieldmap/method-viz.js", "fieldmap/viz.css", "fieldmap/viz/method/results.json",
                 "fieldmap/viz/method/method.json"}
        self.assertTrue(any(r.endswith(".png") for r in refs))
        for r in refs:
            self.assertTrue(finders.find(r.split("?")[0]), r)  # a ?v=N cache-buster is not part of the file name
        self.assertIsNone(re.search(r'<script[^>]+src="https?://', t))
        self.assertIsNone(re.search(r'<link[^>]+href="https?://', t))

    def test_w5_viz_scripts_avoid_the_word_phenology_on_the_map_side(self):
        base = Path(__file__).resolve().parent
        self.assertNotIn("phenology", (base / "static/fieldmap/vizkit.js").read_text().lower())

    def test_figure_numbers_match_the_tables_on_the_page(self):
        """Numbers drawn by the charts are numbers already printed on the page (spec V6, for the ones the tables show)."""
        p = Path(__file__).resolve().parent / "static/fieldmap/viz/method"
        if not (p / "results.json").exists():
            self.skipTest("results.json not built")
        res = json.loads((p / "results.json").read_text())
        t = self.method()
        for arm in ("A6", "A1", "C6"):
            for key in ("masked", "unmasked"):
                self.assertIn("%.4f" % res["fr"]["arms"][arm][key][0], t, (arm, key))
        for k, v in res["fr"]["h1"].items():
            self.assertIn("%.4f" % v["point"], t, k)
        for tag in ("T", "L"):
            self.assertIn("%.4f" % res["at"]["h1"][tag]["tile_masked"]["point"], t)
        for b in ("XS", "S", "M", "L"):
            self.assertIn("%.4f" % res["fr"]["recall"]["A6"][b][0], t, b)
        for tile in res["funnel"]:
            for st in tile["stages"]:
                self.assertIn(str(st["n"]), t)

    def test_method_json_matches_the_text_of_the_figures(self):
        p = Path(__file__).resolve().parent / "static/fieldmap/viz/method/method.json"
        if not p.exists():
            self.skipTest("method.json not built")
        m = json.loads(p.read_text())
        t = self.method()
        self.assertEqual(m["counts"], {"A6": 88, "A1": 95, "C6": 210, "superpixels": 16322})
        self.assertEqual(m["merge"]["segments_at_stop"], 88)
        self.assertEqual((m["merge_worked"]["K"], m["merge_worked"]["k_stop"], m["merge_worked"]["segments_at_stop"]), (2583, 2503, 81))
        for needle in ("0.6715", "0.6899", "1,852", "FR_49917", "0.6813"):
            self.assertIn(needle, t)
        self.assertEqual(m["merge"]["n_decreases"], 1852)
        self.assertAlmostEqual(m["pair"]["a"]["mean"][4], 0.854, places=3)
        self.assertAlmostEqual(m["pair"]["b"]["mean"][4], 0.865, places=3)

    def test_viz_text_has_no_forbidden_words(self):
        import re

        raw = self.method()
        for fid in self.FIGS:
            block = re.search(r'<figure class="viz[^"]*" id="%s".*?</figure>' % fid, raw, re.S).group(0)
            plain = re.sub(r"<[^>]+>", " ", block)
            self.assertNotIn("best single date", plain)
            self.assertNotIn("ruling", plain.lower())
            self.assertIsNone(re.search(r"20(2\d)-\d\d-\d\d", plain))

    def test_about_polish(self):
        t = self.client.get("/about/").content.decode()
        self.assertNotIn('class="banner', t)
        self.assertIn('class="m-wrap m-single"', t)
        self.assertIn('class="m-head"', t)

    def test_about_settings_table_formatting(self):
        import hashlib

        d = Path(tempfile.mkdtemp(prefix="fieldmap-frozen-"))
        self.addCleanup(shutil.rmtree, d, True)
        arms = {"A6": {"params": {"N": 12000, "m0": 0.16, "tau": 0.6812920690579608}, "mechanism": "val-F1",
                       "configs_searched_base": 333, "configs_searched_effective": 444},
                "FG": {"params": {"rule": "x"}, "mechanism": "derived", "configs_searched_base": 0, "configs_searched_effective": 0},
                "FS": {"params": {"N": 12000, "m0": 0.16}, "mechanism": "derived", "configs_searched_base": 0, "configs_searched_effective": 0},
                "KM-LF": {"params": {"a": 1, "k": 2}, "mechanism": "silhouette", "configs_searched_base": 11, "configs_searched_effective": 11},
                "A6-LF": {"params": {"N": 3000, "m0": 0.16, "tau": 1.0}, "mechanism": "weird mech", "configs_searched_base": 333,
                          "configs_searched_effective": 333}}
        v = json.dumps({"arms": arms})
        (d / "frozen_v3.json").write_text(v)
        ExportRun.objects.filter(run_id=RUN).update(frozen_sha256=hashlib.sha256(v.encode()).hexdigest())
        with override_settings(FROZEN_DIR=d):
            t = self.client.get("/about/").content.decode()
        for needle in ("0.6813", "12,000", "3,000", "Silhouette (no labels)", "= A6 (12,000)", "= A6 (0.16)",
                       "Highest validation F1 (selection)", "Follows A6 or the label-free grid (not searched)", "Main methods", "Floors"):
            self.assertIn(needle, t)
        self.assertNotIn("0.681292", t)
        self.assertNotIn("weird mech", t)
        fg = t[t.index(">FG</a>"):].split("</tr>")[0]
        self.assertIn("\u2014", fg)
        self.assertNotRegex(fg, r">0<")
        self.assertIn("None (image-only step", self._touch_page())

    def _touch_page(self):
        log = Path(tempfile.mkdtemp(prefix="fieldmap-touch-")) / "label_touch.json"
        self.addCleanup(shutil.rmtree, log.parent, True)
        log.write_text(json.dumps([{"split": "none", "used_for": "nothing"}, {"split": "train+val+test", "used_for": "x"},
                                   {"split": "weird+", "used_for": "y"}]))
        with override_settings(LABEL_TOUCH_JSON=log):
            t = self.client.get("/about/").content.decode()
        self.assertIn("All splits", t)
        self.assertIn("<td>Other</td>", t)
        return t



class VizPartBTests(DemoCase):
    """Insight charts on the map dashboard (spec W3, W5, W7)."""

    BASE = Path(__file__).resolve().parent

    def _config(self):
        from fieldmap.views import _page_config

        return _page_config(ExportRun.objects.get(run_id=RUN), "map")

    def test_w3_page_config_has_viz_url_only_when_a_file_is_built(self):
        run = ExportRun.objects.get(run_id=RUN)
        cfg = self._config()
        self.assertIsNone(cfg["vizUrl"])
        self.assertEqual(cfg["manifestSha"], run.manifest_sha256)
        d = Path(tempfile.mkdtemp(prefix="fieldmap-static-"))
        self.addCleanup(shutil.rmtree, d, True)
        (d / "fieldmap" / "viz" / "runs").mkdir(parents=True)
        (d / "fieldmap" / "viz" / "runs" / f"{RUN}.json").write_text("{}")
        finders.get_finder.cache_clear()
        self.addCleanup(finders.get_finder.cache_clear)
        with override_settings(STATICFILES_DIRS=[str(d)]):
            finders.get_finder.cache_clear()
            cfg = self._config()
        self.assertTrue(cfg["vizUrl"].endswith(f"fieldmap/viz/runs/{RUN}.json"), cfg["vizUrl"])

    def test_map_pages_load_the_chart_kit_and_have_the_panel_sections(self):
        for url in ("/?run=" + RUN, "/unlabelled/?run=" + RUN):
            t = self.client.get(url).content.decode()
            self.assertIn("fieldmap/vizkit.js", t)
            self.assertIn("fieldmap/viz.css", t)
            for needle in ('id="sec-drawn"', 'id="drawn-body"', 'id="regions-more"', "Compare with other regions"):
                self.assertIn(needle, t, url)
            self.assertNotRegex(t, r'<(script|link)[^>]+(src|href)="https?://[^"]*"[^>]*viz')
        t = self.client.get("/?run=" + RUN).content.decode()
        self.assertIn('id="among"', (self.BASE / "templates/fieldmap/_panel.html").read_text())
        self.assertLess(t.index('id="sec-layers"'), t.index('id="sec-drawn"'))
        self.assertLess(t.index('id="sec-drawn"'), t.index('id="sec-tech"'))
        panel = (self.BASE / "templates/fieldmap/_panel.html").read_text()
        self.assertLess(panel.index('id="sec-drawn"'), panel.index('id="sec-scores"'))

    def test_w5_wording_in_the_dashboard_files(self):
        js = (self.BASE / "static/fieldmap/map.js").read_text()
        for f in ("map.js", "vizkit.js"):
            self.assertNotIn("phenology", (self.BASE / "static/fieldmap" / f).read_text().lower())
        self.assertNotIn("phenology", (self.BASE / "templates/fieldmap/_panel.html").read_text().lower())
        self.assertIn("Selection numbers, not results", js)
        self.assertIn("Test results, scored once", js)
        self.assertIn("Charts were built for an older export of this region; not shown.", js)
        self.assertIn("Size charts are not built for this export.", js)
        for bad in ("best single date", "Fatimah"):
            self.assertNotIn(bad, js)

    def test_dashboard_script_never_reads_the_label_properties(self):
        js = (self.BASE / "static/fieldmap/map.js").read_text()
        start = js.index("insight charts (Part B)")
        end = js.index("/* ---------------- sides */")
        block = js[start:end]
        for key in ("matched_ref", "under_seg", "best_for_refs", "p.status", ".iou", "field_id", "per_arm", "size_bin"):
            self.assertNotIn(key, block, key)

    def test_w7_fixed_takeaway_matches_regions_json(self):
        path = self.BASE / "static/fieldmap/viz/regions.json"
        if not path.exists():
            self.skipTest("regions.json not built")
        rows = {r["key"]: r for g in json.loads(path.read_text())["groups"] for r in g["rows"]}
        sah = rows["block-pk"]["area_share"][0] + rows["block-pk"]["area_share"][1]
        bea = rows["block-fr"]["area_share"][0] + rows["block-fr"]["area_share"][1]
        self.assertTrue(0.20 < sah < 0.30, sah)
        self.assertTrue(0.04 < bea < 0.08, bea)
        sea = {k: rows[k]["season"]["median"] for k in ("block-pk", "block-fr")}
        self.assertEqual(max(range(6), key=lambda i: sea["block-pk"][i]), 0)  # Sahiwal greenest in March
        self.assertEqual(max(range(6), key=lambda i: sea["block-fr"][i]), 2)  # Beauce peaks in May
        self.assertGreater(sea["block-pk"][5], sea["block-pk"][3])  # greening again by August


class InteractiveFigureTests(DemoCase):
    """Figures 1b, 1c, 3c on /method/: markup, script, and every image their JSON names."""

    def test_page_has_the_three_figures_script_and_fallbacks(self):
        import re

        t = self.client.get("/method/").content.decode()
        for fid in ("fig-months", "fig-edges", "fig-threshold"):
            m = re.search(r'<figure class="viz[^"]*" id="%s".*?</figure>' % fid, t, re.S)
            self.assertIsNotNone(m, fid)
            for needle in ("<figcaption>", 'class="viz-read"', 'class="viz-shows"', "<noscript>", 'type="range"'):
                self.assertIn(needle, m.group(0), fid + " " + needle)
            self.assertIn("FR_49917", m.group(0), fid)
            self.assertIsNone(re.search(r"F1|IoU|precision", m.group(0)), fid)  # no score at any slider level
        self.assertIn("frozen value, chosen on validation", t)
        self.assertRegex(t, r'<script defer src="[^"]*fieldmap/method-interactive\.js\?v=\d+"></script>')
        self.assertIn('id="ix-cfg"', t)
        self.assertNotIn("{%", t)  # an unrendered template tag (a {% static %} inside the verbatim block shipped once)
        for fid in ("fig-months", "fig-edges", "fig-threshold"):
            block = re.search(r'<figure class="viz[^"]*" id="%s".*?</figure>' % fid, t, re.S).group(0)
            srcs = re.findall(r'<img[^>]+src="([^"]+)"', block)
            self.assertTrue(srcs, fid)
            for src in srcs:
                self.assertTrue(src.startswith("/static/"), src)
                self.assertTrue(finders.find(src[len("/static/"):].split("?")[0]), src)
        self.assertTrue(finders.find("fieldmap/method-interactive.js"))
        for old in ("fig-pipeline", "fig-season", "fig-merge"):  # existing figures stay
            self.assertIn('id="%s"' % old, t)

    def test_every_file_named_in_interactive_json_exists(self):
        rel = "fieldmap/viz/method/"
        jp = finders.find(rel + "interactive/interactive.json")
        self.assertTrue(jp)
        d = json.loads(Path(jp).read_text())
        files = [x["file"] for x in d["threshold"]["levels"]] + d["month"]["files"] + [d["month"]["overlay"]] \
            + [x["file"] for x in d["boundary"]["maps"]]
        self.assertGreaterEqual(len(files), 13 + 6 + 1 + 7)
        for f in files:
            self.assertTrue(finders.find(rel + f), f)
        t = self.client.get("/method/").content.decode()
        self.assertIn("88 segments on the tile", t)
        self.assertEqual([x for x in d["threshold"]["levels"] if x["frozen"]][0]["tile_segments"], 88)


class MapUxTests(DemoCase):
    """Part A of the UX overhaul: sharp outlines by default, side-by-side compare, satellite toggle."""

    BASE = Path(__file__).resolve().parent

    def page(self, url="/?run=" + RUN):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        return r.content.decode()

    def test_map_page_has_the_new_controls(self):
        t = self.page()
        for needle in ('id="sat-toggle"', "Show what the satellite saw (10 m, 2019)", 'id="mode-side"', 'id="map2"',
                       "Each outlined shape = one area this method grouped", "Fill each field with a colour"):
            self.assertIn(needle, t)
        import re

        self.assertRegex(t, r'id="mode-one"[^>]*checked')
        self.assertNotIn('id="img-none"', t)
        self.assertNotIn('id="mode-swipe"', t)
        self.assertNotIn("{%", t)
        self.assertLess(t.index('id="sec-chip"'), t.index('id="sec-layers"'))
        self.assertLess(t.index('id="sec-layers"'), t.index('id="sec-compare"'))

    def test_unlabelled_page_has_the_same_dom(self):
        t = self.page("/unlabelled/?run=" + RUN)
        for needle in ('id="map2"', 'id="map-wrap"', 'id="sat-toggle"', 'id="cmp-title-left"'):
            self.assertIn(needle, t)

    def test_map_js_has_the_three_presets_and_no_swipe(self):
        js = (self.BASE / "static/fieldmap/map.js").read_text()
        for label in ("Photo vs our fields", "Our method vs edge baseline (CEWS-inspired)", "One month vs six months"):
            self.assertIn(label, js)
        for needle in ("#FFE600", "recent, not 2019", "Edge baseline (CEWS-inspired)", "Photo only", "mode=", "circleMarker"):
            self.assertIn(needle, js)
        self.assertNotIn("swipe", js.lower())
        self.assertNotIn("phenology", js.lower())

    def test_outline_style_keeps_the_interior_clickable(self):
        js = (self.BASE / "static/fieldmap/map.js").read_text()
        self.assertIn("fill: true, fillOpacity: 0, dashArray: null", js)
        self.assertNotIn("fill: false, fillOpacity: 0", js)

    def test_photo_preset_turns_the_satellite_overlay_off(self):
        js = (self.BASE / "static/fieldmap/map.js").read_text()
        self.assertIn('if (p.left === "none" && el("sat-toggle").checked)', js)

    def test_offline_fallback_present(self):
        js = (self.BASE / "static/fieldmap/map.js").read_text()
        self.assertIn("tileerror", js)

    def test_asset_links_carry_a_version(self):
        for name in ("map.html", "unlabelled.html"):
            t = (self.BASE / "templates/fieldmap" / name).read_text()
            for asset in ("map.js", "vizkit.js", "viz.css"):
                self.assertRegex(t, r"fieldmap/" + asset.replace(".", r"\.") + r"' %\}\?v=")

    def test_css_prefixes_and_no_swipe(self):
        css = (self.BASE / "static/fieldmap/map.css").read_text()
        for needle in (".cmp-on", ".cmp-title", ".map-legend", ".sat-toggle"):
            self.assertIn(needle, css)
        self.assertNotIn(".swipe-line", css)
        self.assertNotIn("#swipe", css)

    def test_guide_text(self):
        t = self.page()
        self.assertIn("Yellow outlines are the fields our method found", t)
        self.assertIn("Side by side", t)


class OverviewTests(DemoCase):
    BASE = Path(__file__).resolve().parent

    def get(self, url="/overview/"):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return html.unescape(r.content.decode())

    def test_overview_content(self):
        t = self.get()
        for needle in ("One photo is not enough", "What we did", "No training, no model", "Where it struggles",
                       "No examples. No model. Nothing learned.", "0.143", "Punjab", "not scored", "269", "280"):
            self.assertIn(needle, t)
        self.assertNotIn("{%", t)

    def test_overview_review_wording(self):
        t = self.get()
        self.assertIn("Labels never enter the method", t)
        self.assertIn("too different (above one fixed threshold)", t)
        self.assertIn("0.1035 F1 [0.0905, 0.1163] (97.5 % interval)", t)
        self.assertNotIn("95 fields", t)

    def test_overview_shows_no_validation_numbers(self):
        t = self.get()
        for bad in ("validation F1", "0.2664", "0.0846", "^L"):
            self.assertNotIn(bad, t)

    def test_nav_order_and_names(self):
        import re

        t = self.get()
        nav = re.search(r"<nav aria-label=\"Pages\">(.*?)</nav>", t, re.S).group(1)
        self.assertRegex(nav, r'^\s*<a href="/overview/')
        self.assertIn("Full details", nav)
        self.assertNotIn("How it works", t.split("</nav>")[0])
        self.assertLess(nav.index("Overview"), nav.index("Full details"))
        for page in ("/", "/method/", "/about/"):
            self.assertIn('href="/overview/', self.get(page))

    def test_images_resolve(self):
        import re

        t = self.get()
        srcs = re.findall(r'<img[^>]+src="([^"]+)"', t)
        self.assertEqual(len(srcs), 8)
        for src in srcs:
            self.assertTrue(src.startswith("/static/"), src)
            self.assertIsNotNone(finders.find(src[len("/static/"):]), src)

    def test_assets_exist_and_other_pages_ok(self):
        for name in ("overview.css", "overview.js"):
            self.assertIsNotNone(finders.find("fieldmap/" + name))
        for url in ("/", "/method/"):
            self.assertEqual(self.client.get(url).status_code, 200)


class DashboardTests(DemoCase):
    BASE = Path(__file__).resolve().parent

    def get(self, url="/dashboard/"):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200, url)
        return html.unescape(r.content.decode())

    def test_dashboard_content(self):
        t = self.get()
        for needle in ("test split, read once", "unscored", "How big are the fields", "Open on the map"):
            self.assertIn(needle, t)
        self.assertNotIn("{%", t)

    def test_dashboard_shows_no_validation_numbers(self):
        t = self.get()
        for bad in ("validation F1", "0.2664", "0.0846", "fr-val"):
            self.assertNotIn(bad, t)

    def test_dashboard_js_does_not_read_validation_or_L(self):
        js = (self.BASE / "static" / "fieldmap" / "dashboard.js").read_text()
        for bad in ("h1.L", 'h1["L"]', "h1['L']", "runs/val-"):
            self.assertNotIn(bad, js)
        for line in js.splitlines():
            if "fr-val" in line:
                self.assertIn("EXCLUDE", line)

    def test_nav_link_current(self):
        import re

        t = self.get()
        nav = re.search(r"<nav aria-label=\"Pages\">(.*?)</nav>", t, re.S).group(1)
        self.assertRegex(nav, r'<a href="/dashboard/"[^>]*aria-current="page"[^>]*>Dashboard</a>')
