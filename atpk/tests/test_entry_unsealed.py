"""AT-T3b, second half (review FIX 2): with ``results/test/read_1/UNSEALED`` present, every atpk entry point that
test_at_common does not already cover refuses with exit 2 and says UNSEALED. Without the marker, the same calls refuse for
another reason (nothing is set up on the tmp root). The hook cannot be installed in this process (conftest)."""

import pytest

from atpk import a6px, at_predict, at_read, fr_coverage, pk_predict, pk_tiles
from atpk import at_tables
from atpk import common as C


def _cases(root):
    r = ["--root", str(root)]
    return [
        ("at_predict test", at_predict.main, r),
        ("at_predict rehearse L", at_predict.main, ["--rehearse-val", "--path", "L"] + r),
        ("at_read read", at_read.main, ["--predictions-sha256", "a" * 64] + r),
        ("at_read rehearse T", at_read.main, ["--rehearse-val", "--path", "T", "--predictions-sha256", "a" * 64] + r),
        ("at_read finalize", at_read.main, ["--rehearse-val", "--finalize"] + r),
        ("a6px probe", a6px.main, ["probe"] + r),
        ("a6px select-fr", a6px.main, ["select-fr"] + r),
        ("a6px select-at", a6px.main, ["select-at"] + r),
        ("a6px freeze", a6px.main, ["freeze"] + r),
        ("fr_coverage", fr_coverage.main, ["--outline", "x.geojson", "--out-dir", "o"] + r),
        ("pk_tiles write-rule", pk_tiles.main, ["write-rule", "--boundaries", "b.geojson"] + r),
        ("pk_tiles pilot", pk_tiles.main, ["pilot"] + r),
        ("pk_tiles full", pk_tiles.main, ["full"] + r),
        ("pk_predict", pk_predict.main, r),
    ]


@pytest.fixture
def marker(fake_root):
    m = fake_root / "results/test/read_1/UNSEALED"
    m.parent.mkdir(parents=True)
    m.write_text("{}")
    return m


def test_every_remaining_entry_point_refuses_while_unsealed(fake_root, marker, capsys):
    for name, fn, args in _cases(fake_root):
        capsys.readouterr()
        assert fn(args) == 2, name
        assert "UNSEALED" in capsys.readouterr().err, name


def test_without_the_marker_the_same_calls_refuse_for_another_reason(fake_root, capsys):
    for name, fn, args in _cases(fake_root):
        capsys.readouterr()
        assert fn(args) == 2, name
        assert "UNSEALED" not in capsys.readouterr().err, name


def test_at_tables_cli_refuses_while_unsealed(fake_root, marker, capsys):
    assert at_tables.cli(["--root", str(fake_root)]) == 2
    assert "UNSEALED" in capsys.readouterr().err


def test_the_marker_check_is_the_first_thing_each_main_does(fake_root, marker, monkeypatch, capsys):
    """Nothing else runs first: entry_guard (verify_frozen, PREREG, AP7) is never reached while unsealed."""
    from atpk import at_protocol as AP

    def boom(*a, **k):
        raise AssertionError("entry_guard reached while the UNSEALED marker exists")

    monkeypatch.setattr(AP, "entry_guard", boom)
    for name, fn, args in _cases(fake_root):
        assert fn(args) == 2, name
    assert C.AtPaths(fake_root).unseal_marker == marker
