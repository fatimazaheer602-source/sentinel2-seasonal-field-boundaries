"""Tests for the worked maths. Run:
"<root>/.venv/bin/python" -I -B -m pytest -p no:cacheprovider "<root>/worked_maths/test_compute.py"

The full computation runs in a subprocess: the label-free guards of compute.py are process-wide and irreversible,
so they must never be installed in the pytest process.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import pytest  # noqa: E402

import compute  # noqa: E402
import render  # noqa: E402
import slic_ref  # noqa: E402
import ward_ref  # noqa: E402

STORED_JSON = ROOT / "docs" / "worked-maths" / "values.json"
STORED_MD = ROOT / "docs" / "worked-maths" / "worked-maths.md"


def _walk(a, b, path, bad, tol=1e-12):
    if path == "meta.generated":
        return
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            bad.append(f"{path}: keys differ")
            return
        for k in a:
            _walk(a[k], b[k], f"{path}.{k}" if path else k, bad, tol)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            bad.append(f"{path}: length {len(a)} vs {len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _walk(x, y, f"{path}[{i}]", bad, tol)
    elif isinstance(a, bool) or isinstance(b, bool) or isinstance(a, str) or isinstance(b, str) or a is None or b is None:
        if a != b:
            bad.append(f"{path}: {a!r} vs {b!r}")
    elif isinstance(a, int) and isinstance(b, int):
        if a != b:
            bad.append(f"{path}: {a} vs {b}")
    else:
        if not math.isclose(float(a), float(b), rel_tol=tol, abs_tol=1e-300):
            bad.append(f"{path}: {a!r} vs {b!r}")


@pytest.fixture(scope="module")
def recomputed(tmp_path_factory):
    d = tmp_path_factory.mktemp("wm")
    oj, om = d / "values.json", d / "worked-maths.md"
    r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "compute.py"), "--out-json", str(oj), "--out-md", str(om)],
                       capture_output=True, text=True, timeout=3600)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(oj.read_text()), om.read_text()


def test_every_cross_check_passes(recomputed):
    V, _ = recomputed
    n = 0
    for k in compute.SEC_ORDER:
        for c in V[k].get("crosschecks", []):
            n += 1
            assert c["pass"], c["name"]
    assert n >= 90
    assert V["all_pass"] is True


def test_recomputed_equals_stored_values(recomputed):
    V, _ = recomputed
    stored = json.loads(STORED_JSON.read_text())
    bad = []
    _walk(stored, V, "", bad)
    assert not bad, bad[:10]


def test_markdown_renderer_reproduces_stored_file():
    stored = json.loads(STORED_JSON.read_text())
    assert render.render(stored) == STORED_MD.read_text(encoding="utf-8")


def test_markdown_is_well_formed_and_recomputed_markdown_matches(recomputed):
    V, md = recomputed
    assert render.check_latex(STORED_MD.read_text(encoding="utf-8")) == []
    assert md == STORED_MD.read_text(encoding="utf-8")
    import re
    assert not re.search(r"(?i)\bF1\b\s*(=|is)\s*\$?[0-9]", md)   # no label-derived score is printed
    assert "$nan$" not in md.lower()


def test_chip_rule_and_notice():
    stored = json.loads(STORED_JSON.read_text())
    assert stored["meta"]["chip_id"] == "FR_69573"
    assert "selection numbers" in STORED_MD.read_text(encoding="utf-8").split("\n\n")[1]


# ------------------------------------------------------------------------------------------ unit checks
def test_slic_ref_matches_skimage_on_random_image():
    from skimage.segmentation import slic
    f = np.random.default_rng(7).random((40, 40, 6))
    r = float(f.max() - f.min())
    comp = 0.5 / r
    ref = slic_ref.slic_ref(f, 36, comp, 2)
    got = slic(f, n_segments=36, compactness=comp, sigma=0, max_num_iter=2, convert2lab=False,
               enforce_connectivity=False, start_label=1, channel_axis=-1)
    assert np.array_equal(ref["labels"][1], got)


def test_ward_ref_matches_merge_log_on_small_image():
    from fieldseg import track_a
    rng = np.random.default_rng(3)
    f = np.cumsum(np.cumsum(rng.random((30, 30, 6)), axis=0), axis=1) / 100.0
    S = track_a.superpixels(f, 25, 0.3)
    log = track_a.merge_log(f, S)
    rs = ward_ref.replay_state(f, S, log.src, log.dst)
    assert np.allclose(rs["weight"], log.weight, rtol=1e-9, atol=0)
    assert np.array_equal(rs["root_src"], log.src) and np.array_equal(rs["root_dst"], log.dst)


@pytest.mark.parametrize("k", [2, 3, 5])
def test_bic_parameter_count(k):
    from sklearn.mixture import GaussianMixture
    X = np.random.default_rng(1).random((300, 6))
    gm = GaussianMixture(n_components=k, covariance_type="full", random_state=0).fit(X)
    assert gm._n_parameters() == 28 * k - 1


def test_hand_ndvi_with_gaps_matches_pipeline():
    from fieldseg import features, io
    rng = np.random.default_rng(5)
    refl = rng.uniform(300.0, 3000.0, size=(6, 4, 3, 3)).astype(np.float32)
    refl[2, 3, 0, 0] = 0.0                 # one interior gap
    refl[0, 2, 1, 1] = 0.0                 # gap at the start
    refl[5, 3, 1, 1] = 0.0                 # gap at the end
    refl[1, 2, 2, 2] = np.nan; refl[2, 2, 2, 2] = 0.0   # two consecutive gaps
    chip = io.Chip(file_id="SYN", refl=refl, ndvi_shipped=np.zeros((6, 3, 3), np.float32),
                   x=np.arange(3.0), y=np.arange(3.0), crs_wkt="")
    stack = features.ndvi_stack(chip)
    offs = [float(t) for t in io.TIME_OFFSETS]
    for r in range(3):
        for c in range(3):
            h = compute.hand_ndvi_series(refl[:, :, r, c], offs)
            assert np.allclose(h["ndvi"], stack[:, r, c], rtol=0, atol=1e-12), (r, c)


def test_g_pair_matches_object_tables_on_synthetic_chip():
    from fieldseg import metrics
    n = 24
    field = np.zeros((n, n), np.int32)
    field[4:12, 4:12] = 2
    field[14:22, 2:10] = 3
    field[0:3, 15:24] = 4                   # touches the frame: excluded
    extent = field > 0
    L = np.ones((n, n), np.int32)
    L[3:12, 4:13] = 5                       # overlaps field 2 mostly
    L[14:22, 2:6] = 6                       # covers half of field 3
    L[14:22, 6:10] = 7
    p1 = 5 * n + 5                          # inside field 2
    g = compute.g_pair(L, extent, field, p1)
    refs, _ = metrics.object_tables(L, extent, field)
    row = next(q for q in refs if q["field_id"] == g["r_id"])
    assert g["r_id"] == 2 and g["p1_inside"]
    assert math.isclose(g["iou"], row["iou_best"], rel_tol=1e-12)
    assert g["match"] == (row["status"] == "TP")
    assert (g["iou"] > 0.5) == g["match"]
    g2 = compute.g_pair(L, extent, field, 0)   # P1 in no field: smallest non-frame id
    assert g2["r_id"] == 2 and not g2["p1_inside"]


def test_section_g_default_is_not_computed():
    assert compute.sec_g(None, False)["computed"] is False


# ------------------------------------------------------------------------------------------ printed equations recompute
import re  # noqa: E402
from decimal import Decimal  # noqa: E402

_NUM = r"(\(?-?[0-9.]+(?:\\times 10\^\{-?[0-9]+\})?\)?)"


def _parse(s):
    """A printed LaTeX number (optionally parenthesised) to a Decimal, keeping its printed precision."""
    s = s.strip("()")
    m = re.fullmatch(r"(-?[0-9.]+)(?:\\times 10\^\{(-?[0-9]+)\})?", s)
    assert m, s
    return Decimal(m.group(1) + ("e" + m.group(2) if m.group(2) else ""))


def _same(printed, value):
    """True iff `value`, rounded to the last digit of the printed number `printed`, equals it."""
    d = _parse(printed)
    q = Decimal(1).scaleb(d.as_tuple().exponent)
    return Decimal(repr(float(value))).quantize(q) == d


def _eqs(md):
    return re.findall(r"\$\$(.+?)\$\$", md, flags=re.S)


def test_printed_equations_recompute_from_printed_operands():
    md = STORED_MD.read_text(encoding="utf-8")
    eqs = _eqs(md)
    n_checked = {"lnp": 0, "bic": 0, "wcss": 0, "sil": 0, "delta": 0, "dist": 0}
    for e in eqs:
        # ln p(x) = m + ln(S) = V
        m = re.search(r"\\ln p\(x\)=" + _NUM + r"\+\\ln\(" + _NUM + r"\)=" + _NUM + r"$", e)
        if m:
            mm, ss, vv = (_parse(g) for g in m.groups())
            assert _same(m.group(3), float(mm) + math.log(float(ss))), e
            n_checked["lnp"] += 1
        # BIC = -2(L) + p * ln n = B
        m = re.search(r"k=(\d+):\\ \\mathrm\{BIC\}=-2\(" + _NUM + r"\)\+(\d+)\\cdot" + _NUM + r"=" + _NUM + r"$", e)
        if m:
            k, L, p, ln_n, B = m.groups()
            assert int(p) == 28 * int(k) - 1
            assert _same(B, -2.0 * float(_parse(L)) + int(p) * float(_parse(ln_n))), e
            n_checked["bic"] += 1
        # WCSS(a u b) - WCSS(a) - WCSS(b) = X - Y - Z = W
        m = re.search(r"\\mathrm\{WCSS\}\(b\)=" + _NUM + "-" + _NUM + "-" + _NUM + "=" + _NUM + r"$", e)
        if m:
            X, Y, Z, W = (float(_parse(g)) for g in m.groups())
            assert _same(m.group(4), X - Y - Z), e
            n_checked["wcss"] += 1
        # Ward increment: na*nb/(na+nb)*d2 = delta
        m = re.search(r"\\Delta=\\frac\{" + _NUM + r"\\cdot " + _NUM + r"\}\{" + _NUM + r"\+" + _NUM + r"\}\\cdot " + _NUM + "=" + _NUM + r"$", e)
        if m:
            na, nb, na2, nb2, d2, de_ = (float(_parse(g)) for g in m.groups())
            assert na == na2 and nb == nb2
            assert _same(m.group(6), na * nb / (na + nb) * d2), e
            n_checked["delta"] += 1
        # silhouette s = (b - a) / max(a, b) = s
        m = re.search(r"b=" + _NUM + r",\\qquad s=\\frac\{" + _NUM + "-" + _NUM + r"\}\{\\max\(" + _NUM + "," + _NUM + r"\)\}=" + _NUM + r"$", e)
        if m:
            b0, b1, a1, a2, b2, s = (float(_parse(g)) for g in m.groups())
            assert b0 == b1 == b2 and a1 == a2
            assert _same(m.group(6), (b1 - a1) / max(a1, b1)), e
            n_checked["sil"] += 1
        # k-means distance expanded into six squared terms
        m = re.match(r"\\lVert x-c_\d\\rVert\^2=\\sum.*?=((?:\(.*?\)\^2 \+ ){5}\(.*?\)\^2)=(.+?)=" + _NUM + r"$", e)
        if m:
            sq = re.findall(r"\(" + r"(-?[0-9.]+(?:\\times 10\^\{-?[0-9]+\})?)-\(?(-?[0-9.]+(?:\\times 10\^\{-?[0-9]+\})?)\)?\)\^2", m.group(1))
            assert len(sq) == 6
            terms = [float(_parse(a)) - float(_parse(b)) for a, b in sq]
            printed_terms = [t.strip() for t in m.group(2).split(" + ")]
            assert len(printed_terms) == 6
            for t, pt in zip(terms, printed_terms):
                assert _same(pt, t * t), (pt, t * t)
            assert _same(m.group(3), sum(float(_parse(pt)) for pt in printed_terms)), e
            n_checked["dist"] += 1
    assert n_checked["lnp"] == 1 and n_checked["bic"] == 3 and n_checked["wcss"] == 2
    assert n_checked["sil"] == 1 and n_checked["delta"] == 2 and n_checked["dist"] == 2, n_checked


def test_printed_ll_and_bic_decimals_and_k11_k12_differ():
    md = STORED_MD.read_text(encoding="utf-8")
    m = re.search(r"Summed BIC: (.+?)\. The minimum", md)
    vals = re.findall(r"k=(\d+): \$(-?[0-9]+\.[0-9]{2})\$", m.group(1))
    assert len(vals) >= 10
    d = {int(k): v for k, v in vals}
    assert d[11] != d[12]
    stored = json.loads(STORED_JSON.read_text())
    for t in stored["e_bic"]["intermediates"]["table"]:
        row = re.search(rf"\| {t['k']} \| \$(-?[0-9.]+)\$ \| {t['p']} \| \$([0-9.]+)\$ \| \$(-?[0-9.]+)\$ \| \$(-?[0-9.]+)\$ \|", md)
        assert row, t["k"]
        L, pn_, m2, B = (Decimal(g) for g in row.groups())
        assert [x.as_tuple().exponent for x in (L, pn_, m2, B)] == [-3, -2, -2, -2]
        assert _same(str(m2), -2.0 * float(L))                       # -2 ln L from the printed ln L
        assert abs(float(B) - (float(m2) + float(pn_))) <= 0.0101    # BIC from the printed terms, to one unit of the last digit
        assert _same(str(pn_), t["p"] * 11.090354888959125)


def test_crosscheck_roles_and_wording():
    stored = json.loads(STORED_JSON.read_text())
    md = STORED_MD.read_text(encoding="utf-8")
    roles = [c["role"] for k in compute.SEC_ORDER for c in stored[k].get("crosschecks", [])]
    assert set(roles) <= {"anchor", "identity", "reimpl"}
    assert roles.count("anchor") > 50 and roles.count("identity") > 10 and roles.count("reimpl") > 5
    for k in compute.SEC_ORDER:
        for c in stored[k].get("crosschecks", []):
            assert c["name"] != "b: ten iterations ran (a label change at every iteration)"
    # identity and reimplementation checks never claim a "pipeline value"
    for line in md.splitlines():
        if line.startswith("**identity check:**") or line.startswith("**reimplementation check:**"):
            assert "pipeline value" not in line, line
    assert "uses the same Ward formula" not in md
    assert "each superpixel counts as one point" in md
    assert "(if applied)" not in md
    assert md.split("\n\n")[1].startswith("**Notice.** The worked steps below use one chip of the validation split (FR_69573)")
