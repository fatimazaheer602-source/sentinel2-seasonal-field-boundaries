"""manifest.py: parsing, validation, guarded selection."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fieldseg import manifest  # noqa: E402
from conftest import HEADER, csv_row, url_image, url_mask  # noqa: E402

ROWS = [("FR_1", "val"), ("FR_2", "train"), ("AT_3", "val"), ("FR_4", "val"), ("FR_5", "test"), ("FR_6", "NA")]
GOOD_REASON = "pre-registered final test evaluation"


def load(write_manifest, rows=ROWS):
    return manifest.load_manifest(write_manifest(rows), strict_counts=False)


# ---- load_manifest


def test_header_mismatch_raises(write_manifest):
    with pytest.raises(manifest.ManifestError):
        manifest.load_manifest(write_manifest(ROWS, header="file_id,split,a,b"), strict_counts=False)
    with pytest.raises(manifest.ManifestError):  # extra column (e.g. label-derived counts) is refused too
        manifest.load_manifest(write_manifest([], header=HEADER + ",pixels"), strict_counts=False)


@pytest.mark.parametrize("bad", ["fr_1", "FR_", "FR_1234567", "XX_1", "FR-1", "FR_1\n"])
def test_bad_file_id_raises(write_manifest, bad):
    line = f'"{bad}",val,{url_mask("FR_1")},{url_image("FR_1")}'
    with pytest.raises(manifest.ManifestError):
        manifest.load_manifest(write_manifest([], extra_lines=(line,)), strict_counts=False)


@pytest.mark.parametrize(
    "mask,image",
    [
        (url_mask("FR_1").replace("jeodpp.jrc", "evil.example"), url_image("FR_1")),
        (url_mask("FR_1"), url_image("FR_1").replace("/images/", "/other/")),
        (url_mask("FR_1"), url_image("FR_2")),  # wrong ID
        (url_mask("AT_1"), url_image("FR_1")),  # wrong country directory
        (url_mask("FR_1").replace("https", "http"), url_image("FR_1")),
        (url_mask("FR_1") + "?x=1", url_image("FR_1")),
    ],
)
def test_bad_url_raises(write_manifest, mask, image):
    with pytest.raises(manifest.ManifestError):
        manifest.load_manifest(write_manifest([], extra_lines=(f"FR_1,val,{mask},{image}",)), strict_counts=False)


def test_duplicate_ids_raise(write_manifest):
    with pytest.raises(manifest.ManifestError):
        load(write_manifest, [("FR_1", "val"), ("FR_1", "train")])


def test_bad_split_raises(write_manifest):
    with pytest.raises(manifest.ManifestError):
        load(write_manifest, [("FR_1", "validation")])


def test_NA_is_a_string(write_manifest):
    recs = load(write_manifest)
    assert [r.split for r in recs if r.file_id == "FR_6"] == ["NA"]
    assert recs[0].country == "FR" and recs[0].mask_url == url_mask("FR_1")


def test_strict_counts_reject_synthetic_file(write_manifest):
    with pytest.raises(manifest.ManifestError):
        manifest.load_manifest(write_manifest(ROWS))  # strict by default


# ---- select


def test_select_requires_split_and_country(write_manifest):
    recs = load(write_manifest)
    with pytest.raises(TypeError):
        manifest.select(recs, country="FR")
    with pytest.raises(TypeError):
        manifest.select(recs, split="val")
    with pytest.raises(TypeError):
        manifest.select(recs)


def test_select_rejects_na_and_unknown(write_manifest):
    recs = load(write_manifest)
    with pytest.raises(ValueError):
        manifest.select(recs, country="FR", split="NA")
    with pytest.raises(ValueError):
        manifest.select(recs, country="XX", split="val")
    with pytest.raises(ValueError):
        manifest.select(recs, country="FR", split="val", limit=0)


def test_select_keeps_csv_order_and_limit(write_manifest):
    recs = load(write_manifest)
    assert [r.file_id for r in manifest.select(recs, country="FR", split="val")] == ["FR_1", "FR_4"]
    assert [r.file_id for r in manifest.select(recs, country="FR", split="val", limit=1)] == ["FR_1"]


def test_test_split_refused_in_every_way(write_manifest, tmp_path):
    recs = load(write_manifest)
    log = tmp_path / "access.log"
    refused = manifest.TestSplitAccessError
    with pytest.raises(refused):
        manifest.select(recs, country="FR", split="test")
    with pytest.raises(refused):
        manifest.select(recs, country="FR", split="test", allow_test=True, access_log=log)  # no reason
    with pytest.raises(refused):
        manifest.select(recs, country="FR", split="test", allow_test=True, reason="too short", access_log=log)
    with pytest.raises(refused):
        manifest.select(recs, country="FR", split="test", allow_test=True, reason=GOOD_REASON)  # no log
    with pytest.raises(refused):
        manifest.select(recs, country="FR", split="test", reason=GOOD_REASON, access_log=log)  # no flag
    with pytest.raises(refused):
        manifest.select(recs, country="FR", split="test", allow_test=1, reason=GOOD_REASON, access_log=log)
    assert not log.exists()  # a refusal logs nothing


def test_test_split_allowed_appends_one_line(write_manifest, tmp_path):
    recs = load(write_manifest)
    log = tmp_path / "access.log"
    out = manifest.select(
        recs, country="FR", split="test", allow_test=True, reason=GOOD_REASON + "\twith\ttabs", access_log=log, limit=3
    )
    assert [r.file_id for r in out] == ["FR_5"]
    lines = log.read_text().splitlines()
    assert len(lines) == 1
    fields = lines[0].split("\t")
    assert len(fields) == 7
    assert fields[1:5] == ["FR", "test", "1", "3"]
    assert fields[0].endswith("+00:00")
    assert fields[6] == GOOD_REASON + " with tabs"
    manifest.select(recs, country="FR", split="test", allow_test=True, reason=GOOD_REASON, access_log=log)
    assert len(log.read_text().splitlines()) == 2  # appended, not overwritten


def test_unwritable_log_returns_nothing(write_manifest, tmp_path):
    recs = load(write_manifest)
    with pytest.raises(OSError):
        manifest.select(
            recs, country="FR", split="test", allow_test=True, reason=GOOD_REASON,
            access_log=tmp_path / "missing_dir" / "access.log",
        )


@pytest.mark.parametrize("bad_id", sorted(manifest.EXCLUDED_FILE_IDS))
def test_excluded_ids_never_come_back(write_manifest, bad_id):
    rows = [("FR_1", "val"), (bad_id, "val"), ("FR_9", "val")]
    recs = load(write_manifest, rows)
    got = [r.file_id for r in manifest.select(recs, country="FR", split="val")]
    assert got == ["FR_1", "FR_9"]
    # exclusion happens before limit: limit=2 still yields two usable chips
    assert [r.file_id for r in manifest.select(recs, country="FR", split="val", limit=2)] == ["FR_1", "FR_9"]


def test_excluded_ids_dropped_in_test_split_too(write_manifest, tmp_path):
    recs = load(write_manifest, [("FR_52612", "test"), ("FR_7", "test")])
    out = manifest.select(recs, country="FR", split="test", allow_test=True, reason=GOOD_REASON, access_log=tmp_path / "l")
    assert [r.file_id for r in out] == ["FR_7"]


def test_exclusion_set_is_the_documented_one():
    assert manifest.EXCLUDED_FILE_IDS == {"FR_52612", "FR_10130", "FR_39382", "SI_1696"}


# ---- fetch_manifest


def test_fetch_manifest_validates_and_is_atomic(tmp_path, fake_net):
    # a synthetic body fails the strict count check, so no final file is created and .part is removed
    body = ("\n".join([HEADER, csv_row("FR_1", "val")]) + "\n").encode()
    fake_net.scripts[manifest.OFFICIAL_MANIFEST_URL] = [(200, body)]
    with pytest.raises(manifest.ManifestError):
        manifest.fetch_manifest(tmp_path, session=fake_net.session_factory())
    assert list(tmp_path.iterdir()) == []
