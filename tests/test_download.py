"""download.py with a scripted fake network. No real network or data."""

import collections
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import download as dl  # noqa: E402
from fieldseg import manifest  # noqa: E402
from conftest import good_mask_raw, url_image, url_mask  # noqa: E402

Usage = collections.namedtuple("Usage", "total used free")
BIG = 10**12


@pytest.fixture
def bodies(tmp_path, make_nc, make_tif, monkeypatch):
    """Valid image and mask bodies; EXPECTED_IMAGE_BYTES is set to the synthetic image size."""
    nc = make_nc(tmp_path / "_proto.nc").read_bytes()
    tif = make_tif(tmp_path / "_proto.tif", good_mask_raw()).read_bytes()
    (tmp_path / "_proto.nc").unlink()
    (tmp_path / "_proto.tif").unlink()
    monkeypatch.setattr(dl, "EXPECTED_IMAGE_BYTES", len(nc))
    return nc, tif


def rec(fid="FR_1", split="val"):
    return manifest.ChipRecord(fid, fid[:2], split, url_image(fid), url_mask(fid))


def script_ok(net, bodies, fids):
    for fid in fids:
        net.scripts[url_image(fid)] = [(200, bodies[0])]
        net.scripts[url_mask(fid)] = [(200, bodies[1])]


@pytest.fixture
def root(tmp_path):
    return tmp_path / "ai4b"


@pytest.fixture(autouse=True)
def plenty_of_disk(monkeypatch):
    monkeypatch.setattr(dl.shutil, "disk_usage", lambda p: Usage(BIG, 0, BIG))


def run(records, root, net, **kw):
    sleeps = kw.pop("sleeps", [])
    kw.setdefault("min_free_bytes", 1)
    return dl.download_chips(records, root, session_factory=net.session_factory, sleep=sleeps.append, **kw)


def image_path(root, fid="FR_1"):
    return root / "images" / fid[:2] / f"{fid}_S2_10m_256.nc"


def mask_path(root, fid="FR_1"):
    return root / "masks" / fid[:2] / f"{fid}_S2label_10m_256.tif"


def test_happy_path_and_report_counts(root, fake_net, bodies):
    fids = ["FR_1", "FR_2", "FR_3"]
    script_ok(fake_net, bodies, fids)
    rep = run([rec(f) for f in fids], root, fake_net, workers=2)
    assert rep.n_selected == 3 and rep.n_downloaded == 6 and rep.n_failed == 0 and not rep.aborted
    assert rep.bytes_downloaded == 3 * (len(bodies[0]) + len(bodies[1]))
    assert rep.n_already_present + rep.n_downloaded + rep.n_failed + rep.n_skipped_aborted == 2 * rep.n_selected
    assert image_path(root, "FR_2").read_bytes() == bodies[0] and mask_path(root, "FR_2").exists()
    assert not list(root.rglob("*.part"))
    assert set(rep.image_qc) == set(fids)  # imagery QC only; no mask statistics anywhere
    assert set(rep.image_qc["FR_1"]) == {"nan_count", "zero_count"}
    for key in ("started_utc", "finished_utc", "free_bytes_start", "free_bytes_end", "abort_reason", "failures", "workers"):
        assert hasattr(rep, key)


def test_worker_limits(root, fake_net):
    for bad in (0, 5, -1):
        with pytest.raises(ValueError):
            run([rec()], root, fake_net, workers=bad)
    assert fake_net.calls == []


def test_at_most_four_in_flight(root, fake_net, bodies):
    fake_net.delay = 0.02
    fids = [f"FR_{i}" for i in range(1, 9)]
    script_ok(fake_net, bodies, fids)
    run([rec(f) for f in fids], root, fake_net, workers=4)
    assert 1 <= fake_net.max_in_flight <= 4


def test_resume_206_appends(root, fake_net, bodies):
    nc, tif = bodies
    part = image_path(root).with_name(image_path(root).name + ".part")
    part.parent.mkdir(parents=True)
    part.write_bytes(nc[:1000])
    fake_net.scripts[url_image("FR_1")] = [(206, nc[1000:])]
    fake_net.scripts[url_mask("FR_1")] = [(200, tif)]
    rep = run([rec()], root, fake_net, workers=1)
    assert fake_net.calls[0][1] == {"Range": "bytes=1000-"}
    assert image_path(root).read_bytes() == nc and rep.n_failed == 0


def test_resume_200_truncates(root, fake_net, bodies):
    nc, tif = bodies
    part = image_path(root).with_name(image_path(root).name + ".part")
    part.parent.mkdir(parents=True)
    part.write_bytes(b"garbage" * 100)
    fake_net.scripts[url_image("FR_1")] = [(200, nc)]
    fake_net.scripts[url_mask("FR_1")] = [(200, tif)]
    rep = run([rec()], root, fake_net, workers=1)
    assert "Range" in fake_net.calls[0][1]
    assert image_path(root).read_bytes() == nc and rep.n_failed == 0


def test_416_restarts_once(root, fake_net, bodies):
    nc, tif = bodies
    part = image_path(root).with_name(image_path(root).name + ".part")
    part.parent.mkdir(parents=True)
    part.write_bytes(b"x" * 50)
    fake_net.scripts[url_image("FR_1")] = [(416, b""), (200, nc)]
    fake_net.scripts[url_mask("FR_1")] = [(200, tif)]
    rep = run([rec()], root, fake_net, workers=1)
    image_calls = [c for c in fake_net.calls if c[0] == url_image("FR_1")]
    assert len(image_calls) == 2 and "Range" in image_calls[0][1] and "Range" not in image_calls[1][1]
    assert rep.n_failed == 0 and image_path(root).read_bytes() == nc


def test_416_twice_is_a_failure_not_a_loop(root, fake_net, bodies):
    part = image_path(root).with_name(image_path(root).name + ".part")
    part.parent.mkdir(parents=True)
    part.write_bytes(b"x" * 50)
    fake_net.scripts[url_image("FR_1")] = [(416, b"")]
    fake_net.scripts[url_mask("FR_1")] = [(200, bodies[1])]
    rep = run([rec()], root, fake_net, workers=1)
    assert rep.n_failed == 1 and rep.failures[0]["http_status"] == 416


def test_503_then_200_after_one_backoff(root, fake_net, bodies):
    fake_net.scripts[url_image("FR_1")] = [(503, b""), (200, bodies[0])]
    fake_net.scripts[url_mask("FR_1")] = [(200, bodies[1])]
    sleeps = []
    rep = run([rec()], root, fake_net, workers=1, sleeps=sleeps)
    assert rep.n_failed == 0 and len(sleeps) == 1
    assert 2 * 0.8 <= sleeps[0] <= 2 * 1.2


def test_backoff_follows_schedule_and_is_capped(root, fake_net, bodies):
    fake_net.scripts[url_image("FR_1")] = [(500, b"")] * 8 + [(200, bodies[0])]
    fake_net.scripts[url_mask("FR_1")] = [(200, bodies[1])]
    sleeps = []
    rep = run([rec()], root, fake_net, workers=1, sleeps=sleeps, max_attempts=8)
    assert rep.n_failed == 1 and len(sleeps) == 7  # no sleep after the last attempt
    for k, s in enumerate(sleeps, start=1):
        assert min(60, 2**k) * 0.8 <= s <= min(60, 2**k) * 1.2
    assert rep.failures[0]["attempts"] == 8 and rep.failures[0]["http_status"] == 500


def test_404_is_not_retried(root, fake_net, bodies):
    fake_net.scripts[url_image("FR_1")] = [(404, b"")]
    fake_net.scripts[url_mask("FR_1")] = [(200, bodies[1])]
    sleeps = []
    rep = run([rec()], root, fake_net, workers=1, sleeps=sleeps)
    assert sleeps == [] and len([c for c in fake_net.calls if c[0] == url_image("FR_1")]) == 1
    assert rep.n_failed == 1 and rep.failures[0]["http_status"] == 404 and rep.failures[0]["kind"] == "image"
    assert rep.n_downloaded == 1  # the mask still came down


def test_connection_error_is_retried(root, fake_net, bodies):
    import requests

    fake_net.scripts[url_image("FR_1")] = [requests.ConnectionError("boom"), (200, bodies[0])]
    fake_net.scripts[url_mask("FR_1")] = [(200, bodies[1])]
    sleeps = []
    rep = run([rec()], root, fake_net, workers=1, sleeps=sleeps)
    assert rep.n_failed == 0 and len(sleeps) == 1


def test_verification_failure_deletes_part_and_retries(root, fake_net, bodies):
    fake_net.scripts[url_image("FR_1")] = [(200, b"not an hdf5 file" * 10), (200, bodies[0])]
    fake_net.scripts[url_mask("FR_1")] = [(200, bodies[1])]
    sleeps = []
    rep = run([rec()], root, fake_net, workers=1, sleeps=sleeps)
    assert rep.n_failed == 0 and len(sleeps) == 1
    assert image_path(root).read_bytes() == bodies[0] and not list(root.rglob("*.part"))
    # the retry started from scratch (no Range header)
    assert all("Range" not in c[1] for c in fake_net.calls)


def test_wrong_size_image_fails_verification(root, fake_net, bodies, monkeypatch):
    monkeypatch.setattr(dl, "EXPECTED_IMAGE_BYTES", len(bodies[0]) + 1)
    fake_net.scripts[url_image("FR_1")] = [(200, bodies[0])]
    fake_net.scripts[url_mask("FR_1")] = [(200, bodies[1])]
    rep = run([rec()], root, fake_net, workers=1, max_attempts=2)
    assert rep.n_failed == 1 and not image_path(root).exists()


def test_existing_valid_files_are_skipped(root, fake_net, bodies):
    for p, b in ((image_path(root), bodies[0]), (mask_path(root), bodies[1])):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    rep = run([rec()], root, fake_net, workers=1)
    assert fake_net.calls == [] and rep.n_already_present == 2 and rep.n_downloaded == 0
    assert "FR_1" in rep.image_qc


def test_existing_corrupt_file_is_redownloaded(root, fake_net, bodies):
    image_path(root).parent.mkdir(parents=True)
    image_path(root).write_bytes(b"corrupt")
    script_ok(fake_net, bodies, ["FR_1"])
    rep = run([rec()], root, fake_net, workers=1)
    assert rep.n_downloaded == 2 and image_path(root).read_bytes() == bodies[0]


def test_disk_guard_aborts_before_any_request(root, fake_net, bodies, monkeypatch):
    monkeypatch.setattr(dl.shutil, "disk_usage", lambda p: Usage(BIG, 0, 100 * 10**6))
    script_ok(fake_net, bodies, ["FR_1"])
    rep = run([rec()], root, fake_net, workers=1, min_free_bytes=95 * 10**6)  # projected < guard
    assert fake_net.calls == [] and rep.aborted and rep.abort_reason and rep.n_skipped_aborted == 2


def test_disk_guard_aborts_mid_run(root, fake_net, bodies, monkeypatch):
    calls = {"n": 0}

    def usage(p):
        calls["n"] += 1
        return Usage(BIG, 0, BIG if calls["n"] <= 2 else 0)  # start + first file fine, then full

    monkeypatch.setattr(dl.shutil, "disk_usage", usage)
    fids = ["FR_1", "FR_2"]
    script_ok(fake_net, bodies, fids)
    rep = run([rec(f) for f in fids], root, fake_net, workers=1, min_free_bytes=1000)
    assert rep.aborted and rep.abort_reason
    assert rep.n_downloaded == 1 and rep.n_skipped_aborted == 3
    assert rep.n_already_present + rep.n_downloaded + rep.n_failed + rep.n_skipped_aborted == 4


def test_verify_mask_is_label_blind(tmp_path, make_tif):
    import numpy as np

    empty = make_tif(tmp_path / "e.tif", np.zeros((256, 256, 4), np.float32), tags=False)
    assert dl.verify_mask(empty) is None  # returns nothing: no emptiness, no counts
    with pytest.raises(dl.VerifyError):
        dl.verify_mask(make_tif(tmp_path / "bad.tif", np.zeros((10, 10, 4), np.float32), tags=False))


def test_verify_image_qc(tmp_path, make_nc, monkeypatch):
    def edit(b2, b3, b4, b8):
        b8[0, 0, 0] = 0.0

    p = make_nc(tmp_path / "a.nc", edit=edit)
    monkeypatch.setattr(dl, "EXPECTED_IMAGE_BYTES", p.stat().st_size)
    qc = dl.verify_image(p)
    assert qc["zero_count"]["B8"] == 1 and qc["nan_count"]["B2"] == 0


def test_verify_image_size_is_exact_or_on_the_allow_list(tmp_path, make_nc, monkeypatch):
    p = make_nc(tmp_path / "a.nc")
    size = p.stat().st_size
    monkeypatch.setattr(dl, "KNOWN_ODD_IMAGE_BYTES", frozenset({size + 1410}))
    monkeypatch.setattr(dl, "EXPECTED_IMAGE_BYTES", size)
    dl.verify_image(p)                                    # exact size passes
    monkeypatch.setattr(dl, "EXPECTED_IMAGE_BYTES", size - 1410)
    monkeypatch.setattr(dl, "KNOWN_ODD_IMAGE_BYTES", frozenset({size}))
    dl.verify_image(p)                                    # known odd size passes
    monkeypatch.setattr(dl, "KNOWN_ODD_IMAGE_BYTES", frozenset())
    with pytest.raises(dl.VerifyError):                   # larger than expected but not listed: refused (was accepted)
        dl.verify_image(p)
    monkeypatch.setattr(dl, "EXPECTED_IMAGE_BYTES", size + 1)
    with pytest.raises(dl.VerifyError):                   # smaller than expected: refused
        dl.verify_image(p)


def test_known_odd_sizes_match_findings_10():
    assert dl.EXPECTED_IMAGE_BYTES == 7_883_905
    assert dl.KNOWN_ODD_IMAGE_BYTES == {7_885_315, 7_883_210}


# ---- CLI


def write_manifest_for_cli(root, write_manifest, rows, monkeypatch):
    src = write_manifest(rows)
    dest = root / "data" / "raw" / "ai4boundaries"
    dest.mkdir(parents=True)
    (dest / manifest.MANIFEST_FILENAME).write_bytes(src.read_bytes())
    original = manifest.load_manifest
    monkeypatch.setattr(manifest, "load_manifest", lambda p, **kw: original(p, strict_counts=False))
    return dest


def test_cli_requires_split(tmp_path):
    assert dl.main(["--root", str(tmp_path), "--country", "FR"]) == 2


def test_cli_refuses_test_split_without_allow(tmp_path, write_manifest, monkeypatch):
    write_manifest_for_cli(tmp_path, write_manifest, [("FR_1", "test")], monkeypatch)
    assert dl.main(["--root", str(tmp_path), "--country", "FR", "--split", "test"]) == 2
    assert not (tmp_path / "docs" / "test-split-access.log").exists()
    assert not (tmp_path / "data" / "raw" / "ai4boundaries" / "images").exists()


def test_cli_missing_manifest_is_exit_2(tmp_path):
    assert dl.main(["--root", str(tmp_path), "--country", "FR", "--split", "val"]) == 2


def test_cli_success_and_report(tmp_path, write_manifest, bodies, monkeypatch):
    dest = write_manifest_for_cli(tmp_path, write_manifest, [("FR_1", "val")], monkeypatch)
    for p, b in ((image_path(dest), bodies[0]), (mask_path(dest), bodies[1])):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
    assert dl.main(["--root", str(tmp_path), "--country", "FR", "--split", "val", "--workers", "1"]) == 0
    reports = list((tmp_path / "results" / "phase0").glob("download_report_FR_val_*.json"))
    assert len(reports) == 1
    data = json.loads(reports[0].read_text())
    assert data["country"] == "FR" and data["split"] == "val" and data["n_already_present"] == 2
    assert len(data["manifest_sha256"]) == 64


def test_cli_disk_abort_is_exit_3(tmp_path, write_manifest, monkeypatch):
    write_manifest_for_cli(tmp_path, write_manifest, [("FR_1", "val")], monkeypatch)
    monkeypatch.setattr(dl.shutil, "disk_usage", lambda p: Usage(BIG, 0, 1000))
    assert dl.main(["--root", str(tmp_path), "--country", "FR", "--split", "val"]) == 3


def test_report_never_overwrites(tmp_path):
    rep = dl.DownloadReport()
    out = tmp_path / "r.json"
    rep.to_json(out)
    with pytest.raises(FileExistsError):
        rep.to_json(out)
