"""D12: download.py --kind images|masks|both; the test split is refused without the preconditions."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import test_download as TD  # noqa: E402
from test_download import bodies, plenty_of_disk, rec, root, run, script_ok  # noqa: E402,F401
from fieldseg import download as dl  # noqa: E402


def test_D12_kind_images_fetches_images_only(root, fake_net, bodies):
    script_ok(fake_net, bodies, ["FR_1", "FR_2"])
    rep = run([rec("FR_1"), rec("FR_2")], root, fake_net, kind="images")
    assert rep.n_downloaded == 2 and rep.n_failed == 0
    assert TD.image_path(root, "FR_1").exists() and not (root / "masks").exists()
    assert all("masks" not in c[0] for c in fake_net.calls)


def test_D12_kind_masks_fetches_masks_only(root, fake_net, bodies):
    script_ok(fake_net, bodies, ["FR_1"])
    rep = run([rec("FR_1")], root, fake_net, kind="masks")
    assert rep.n_downloaded == 1 and TD.mask_path(root).exists() and not (root / "images").exists()
    assert all("images" not in c[0] for c in fake_net.calls)


def test_D12_kind_default_is_both_and_bad_kind_is_refused(root, fake_net, bodies):
    script_ok(fake_net, bodies, ["FR_1"])
    assert run([rec("FR_1")], root, fake_net).n_downloaded == 2
    with pytest.raises(ValueError):
        run([rec("FR_1")], root, fake_net, kind="everything")


def test_D12_cli_kind_flag_and_test_split_refused_without_preconditions(tmp_path, write_manifest, monkeypatch):
    TD.write_manifest_for_cli(tmp_path, write_manifest, [("FR_1", "test")], monkeypatch)
    # test split with --allow-test but P1-P5 unmet (no worklog, no freeze): exit 2 before anything is listed or fetched
    rc = dl.main(["--root", str(tmp_path), "--country", "FR", "--split", "test", "--allow-test", "--reason",
                  "a reason of more than twenty characters", "--kind", "images"])
    assert rc == 2
    assert not (tmp_path / "docs" / "test-split-access.log").exists()
    assert not (tmp_path / "data" / "raw" / "ai4boundaries" / "images").exists()
