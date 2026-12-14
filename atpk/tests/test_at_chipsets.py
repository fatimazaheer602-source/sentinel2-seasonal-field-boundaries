"""AT-T1 (French inputs reproduce configs/chipsets.json), AT-T1b (the Austrian path, synthetic), AT-T2 (grids), and the
two chip-set stages on a tmp root. AT-T1 reads French validation IMAGES and results/phase0/mask_preflight_v2.json only;
no mask file is opened."""

import hashlib
import json
import shutil

import pytest

from fieldseg import io, manifest as M, select as S
from atpk import at_chipsets as CS
from atpk import at_grids as G
from atpk import common as C
from atpk.tests.conftest import ROOT, WKT_OTHER, img_of, write_chip, write_mask

FR_IMAGES = ROOT / "data/raw/ai4boundaries/images/FR"
FR_CSV = ROOT / "data/raw/ai4boundaries" / M.MANIFEST_FILENAME
FR_PREFLIGHT = ROOT / S.PREFLIGHT_RELPATH
FR_CHIPSETS = ROOT / "configs/chipsets.json"


# ----------------------------------------------------------------------------- AT-T1
@pytest.mark.skipif(not (FR_IMAGES.exists() and FR_CSV.exists() and FR_PREFLIGHT.exists()),
                    reason="French validation images or the preflight are not on this machine")
def test_at_t1_reproduces_the_french_chipsets_byte_for_byte():
    recs = M.load_manifest(FR_CSV)
    ids = [r.file_id for r in M.select(recs, country="FR", split="val")]
    assert len(ids) == 281
    pre = json.loads(FR_PREFLIGHT.read_text())
    doc = CS.build(ids, lambda f: FR_IMAGES / f"{f}_S2_10m_256.nc", pre, S.PREFLIGHT_RELPATH, S.SCORED_EXCLUDE)
    assert doc.pop("load_guard_exclusions") == {}                       # the one extra key, empty on the French data
    text = CS.render(doc)
    want = FR_CHIPSETS.read_text()
    assert text == want
    assert hashlib.sha256(text.encode()).hexdigest() == hashlib.sha256(want.encode()).hexdigest()
    assert hashlib.sha256(text.encode()).hexdigest().startswith("fcda3478")
    assert (doc["lf"]["n"], doc["scored"]["n"], doc["lf_only"]["n"]) == (269, 255, 14)


# ----------------------------------------------------------------------------- AT-T1b
def build_world(tmp_path):
    imgs, msks = tmp_path / "images", tmp_path / "masks"
    for fid, kw in (("AT_0001", {}), ("AT_0002", {}), ("AT_0003", {"dead_pixel": True}), ("AT_0004", {"bad_time": True}),
                    ("AT_0005", {}), ("AT_0006", {})):
        write_chip(imgs / f"{fid}_S2_10m_256.nc", **kw)
    for fid, kind in (("AT_0001", "ok"), ("AT_0002", "empty"), ("AT_0005", "m6"), ("AT_0006", "misaligned")):
        write_mask(msks / f"{fid}_S2label_10m_256.tif", kind)
    return imgs, msks


def test_at_t1b_austrian_path_on_synthetic_chips(tmp_path):
    imgs, msks = build_world(tmp_path)
    # the synthetic masks are valid or fail exactly the guard they are meant to fail
    assert io.is_empty(io.load_mask(msks / "AT_0002_S2label_10m_256.tif"))
    with pytest.raises(io.MaskIntegrityError) as e:
        io.load_mask(msks / "AT_0005_S2label_10m_256.tif")
    assert e.value.code == "M6"
    ids = [f"AT_000{i}" for i in range(1, 7)]
    scan = CS.scan_images(ids, img_of(imgs))
    assert list(scan["chip_rule_exclusions"]) == ["AT_0003"]
    assert list(scan["load_guard_exclusions"]) == ["AT_0004"] and "time axis" in scan["load_guard_exclusions"]["AT_0004"]
    lf = [i for i in ids if i not in ("AT_0003", "AT_0004")]
    pre = CS.preflight_masks(lf, img_of(imgs), lambda f: msks / f"{f}_S2label_10m_256.tif")
    rows = {r["file_id"]: r for r in pre["per_chip"]}
    assert rows["AT_0001"]["mask"] == rows["AT_0001"]["alignment"] == "pass" and not rows["AT_0001"]["empty"]
    assert rows["AT_0002"]["empty"] is True
    assert rows["AT_0005"]["mask"] == "FAIL" and rows["AT_0005"]["code"] == "M6"
    assert rows["AT_0006"]["alignment"] == "FAIL" and rows["AT_0006"]["code"] == "ALIGN"
    assert pre["failed_file_ids"] == ["AT_0005", "AT_0006"] and pre["n_empty"] == 1
    doc = CS.assemble(scan, pre, "results/at/val/mask_preflight_at.json")
    assert doc["lf"]["ids"] == lf and doc["scored"]["ids"] == ["AT_0001"]
    assert doc["lf_only"]["ids"] == ["AT_0002", "AT_0005", "AT_0006"]
    assert doc["empty_lf"] == ["AT_0002"] and doc["guard_failed"] == ["AT_0005", "AT_0006"]
    assert doc["chip_rule_exclusions"] == scan["chip_rule_exclusions"]
    assert "AT_0004" in doc["load_guard_exclusions"] and "AT_0004" not in doc["lf"]["ids"]
    assert set(doc["centres"]) == set(lf)
    assert doc["lf"]["sha256"] == S.ids_sha256(lf)
    assert list(doc)[-1] == "load_guard_exclusions"                      # French key order, the extra key last


def test_a_crs_other_than_epsg3035_halts_stage_one(tmp_path):
    d = tmp_path / "images"
    write_chip(d / "AT_0001_S2_10m_256.nc")
    write_chip(d / "AT_0002_S2_10m_256.nc", wkt=WKT_OTHER)
    with pytest.raises(C.CrsMismatch):
        CS.scan_images(["AT_0001", "AT_0002"], img_of(d))
    CS.scan_images(["AT_0001", "AT_0002"], img_of(d), check_crs=False)   # the French T1 path may skip the check


def test_french_halt_on_unexpected_chip_rule_exclusions(tmp_path):
    imgs, _ = build_world(tmp_path)
    pre = {"per_chip": []}
    with pytest.raises(SystemExit):
        CS.build(["AT_0001", "AT_0003"], img_of(imgs), pre, "x", expected_excluded=[])


# ----------------------------------------------------------------------------- the two stages on a tmp root
def prereg(root):
    P = C.AtPaths(root)
    P.design.write_text("design v1")
    adr = P.decisions / "0014-test-adr.md"
    adr.write_text("adr v1")
    P.worklog.write_text(f"{C.PREREG_PREFIX}{C.sha256_path(P.design)} adr0014 sha256={C.sha256_path(adr)}\n")


def place(root, imgs, msks):
    """Copy the synthetic world into the real layout of a tmp root."""
    P = C.AtPaths(root)
    for f in imgs.glob("*.nc"):
        dst = P.img(f.name[:7])
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, dst)
    for f in msks.glob("*.tif"):
        dst = P.msk(f.name[:7])
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, dst)


def test_stage1_and_stage2_on_a_tmp_root(fake_root):
    P = C.AtPaths(fake_root)
    imgs, msks = build_world(fake_root.parent)
    place(fake_root, imgs, tmp_empty := fake_root.parent / "no_masks")      # images only: the masks arrive in stage 2
    tmp_empty.mkdir(exist_ok=True)
    ids = [f"AT_000{i}" for i in range(1, 7)]
    fc = CS.run_stage1(fake_root, ids)
    assert fc["n_lf"] == 4 and fc["exclusion_rate"] == pytest.approx(2 / 6) and fc["report_to_fatimah_before_stage_e"] is True
    with pytest.raises(FileExistsError):                                # stage 1 never overwrites its output
        CS._write_new(P.stage1, "x")
    with pytest.raises(C.AtRefusal):                                    # no R38 row yet
        CS.run_stage2(fake_root)
    (fake_root / "configs" / "label_touch.json").write_text(json.dumps([{"id": "R38"}]))
    with pytest.raises(C.AtRefusal):                                    # no PREREG line
        CS.run_stage2(fake_root)
    prereg(fake_root)
    assert not P.amend_lock.exists()
    place(fake_root, tmp_empty, msks)
    with pytest.raises(C.AtRefusal, match="lock is missing|amendment_lock"):     # masks without a lock: refused (R-S1)
        CS.run_stage2(fake_root)
    for f in P.masks_at.glob("*"):
        f.unlink()
    doc = CS.run_stage2(fake_root, downloader=lambda r, i: place(r, tmp_empty, msks))   # the lock comes before the masks
    assert P.amend_lock.exists()                                        # review FIX 1: written by stage 2 before the masks
    assert doc["scored"]["ids"] == ["AT_0001"]
    pre = json.loads(P.preflight_at.read_text())
    assert pre[C.PREFLIGHT_DESIGN_KEY] == C.sha256_path(P.design) and pre[C.PREFLIGHT_ADR_KEY] == C.sha256_path(P.adr0014())
    assert json.loads(P.chipsets_at.read_text()) == doc
    fcj = json.loads(P.format_check.read_text())
    assert fcj["stage2"]["n_scored"] == 1 and set(fcj["stage2"]["mask_failures"]) == {"AT_0005", "AT_0006"}
    with pytest.raises(C.AtRefusal):                                    # never overwritten
        CS.run_stage2(fake_root)
    P.design.write_text("design v2")                                    # the lock now holds
    from atpk import at_protocol as AP
    assert AP.check_prereg(fake_root)


def test_stage1_refuses_when_images_are_missing(fake_root):
    with pytest.raises(C.AtRefusal):
        CS.run_stage1(fake_root, ["AT_0001"])


# ----------------------------------------------------------------------------- AT-T2
BASE = ROOT / "configs/grids-full.json"


def test_at_t2_grids_differ_only_in_arms_and_cost_counts():
    base = json.loads(BASE.read_text())
    out = G.build_at_grids(base, 276, 15)
    assert G.diff_paths(base, out) == ["cost.n_lf_only", "cost.n_scored"] and out["arms"] == base["arms"]
    sub = G.build_at_grids(base, 276, 15, ["E1", "A6", "KM"])
    assert sorted(G.diff_paths(base, sub)) == ["arms", "cost.n_lf_only", "cost.n_scored"]
    assert sub["arms"] == ["A6", "KM", "E1"]                           # French order kept
    assert out["cost"]["n_scored"] == 276 and out["cost"]["n_lf_only"] == 15
    assert base["cost"]["n_scored"] == 255                             # the French dict is not mutated
    with pytest.raises(C.AtRefusal):
        G.build_at_grids(base, 276, 15, ["A6", "NOPE"])


def test_diff_paths_sees_any_other_change():
    a = {"x": {"y": 1, "z": [1, 2]}, "arms": ["a"]}
    assert G.diff_paths(a, {"x": {"y": 2, "z": [1, 2]}, "arms": ["a"]}) == ["x.y"]
    assert G.diff_paths(a, {"x": {"y": 1, "z": [1, 3]}, "arms": ["a"]}) == ["x.z"]
    assert G.diff_paths(a, {"x": {"y": 1}, "arms": ["a"]}) == ["x.z"]


def test_write_at_grids_never_overwrites_and_needs_the_chip_sets(fake_root):
    P = C.AtPaths(fake_root)
    shutil.copy(BASE, P.grids_base)
    with pytest.raises(C.AtRefusal):
        G.write_at_grids(fake_root)                                    # no configs/at/chipsets.json yet
    P.chipsets_at.write_text(json.dumps({"scored": {"n": 276}, "lf_only": {"n": 15}}))
    path, sha = G.write_at_grids(fake_root)
    out = json.loads(path.read_text())
    assert out["cost"]["n_scored"] == 276 and sha == C.sha256_path(path)
    assert G.diff_paths(json.loads(BASE.read_text()), out) == ["cost.n_lf_only", "cost.n_scored"]
    with pytest.raises(C.AtRefusal):
        G.write_at_grids(fake_root)
