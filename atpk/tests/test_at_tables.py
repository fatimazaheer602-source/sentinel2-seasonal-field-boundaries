"""AT-T5, AT-T5b, AT-T6, AT-T7 (design Section 3.3) for atpk/at_tables.py.

Self-contained: puts <root>/src and <root> on sys.path itself. Every expected number is worked out
here independently (closed form or a small explicit loop), never by calling at_tables.

Replicate fixture: reps_i = mu + w * (i - 500) / 1000 for i = 0..1000 (1001 values). A linear
percentile q of that sequence sits at index 10 * q, so its value is mu + w * (10 q - 500) / 1000.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

_ROOT = Path(__file__).resolve().parents[2]
for _p in (str(_ROOT / "src"), str(_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from atpk import at_tables as T  # noqa: E402

N = 7


def f4(x):
    return f"{x:.4f}"


def pct(mu, w, q):
    return mu + w * (10.0 * q - 500.0) / 1000.0


def reps(mu, w=1.0):
    return np.array([mu + w * (i - 500) / 1000.0 for i in range(1001)])


def comp(mu, w=1.0):
    return {"point": float(mu), "reps": reps(mu, w)}


def nan_comp():
    return {"point": 0.1, "reps": np.full(50, np.nan)}


STRONG, NULL, NEG = 0.6, 0.0, -0.6
M6 = ["S1", "S2", "S3", "S4", "S5", "S6"]
M9 = M6 + ["S7", "S8", "S9"]


def build(spec=None, m=6, hT=NULL, hL=NULL):
    """cdata: every member null unless spec says otherwise. A spec value is a mu (all four
    computations), a list of four (mu or None for all-NaN), or a ready comps dict."""
    spec = spec or {}
    names = ["H-T", "H-L"] + (M6 if m == 6 else M9)
    base = {"H-T": hT, "H-L": hL}
    out = {}
    for k in names:
        v = spec.get(k, base.get(k, NULL))
        if isinstance(v, dict):
            out[k] = v
        elif isinstance(v, (list, tuple)):
            out[k] = {c: (nan_comp() if x is None else comp(x)) for c, x in zip((1, 2, 3, 4), v)}
        else:
            out[k] = {c: comp(v) for c in (1, 2, 3, 4)}
    return out


def go(spec=None, m=6, hT=NULL, hL=NULL, month="August"):
    return T.analyse(build(spec, m, hT, hL), m=m, n=N, month_L=month)


def sent(res, sid, repeated=False):
    hits = [s["text"] for s in res["sentences"] if s["id"] == sid]
    assert len(hits) == (2 if repeated else 1), (sid, [s["id"] for s in res["sentences"]])
    assert len(set(hits)) == 1
    return hits[0]


def ids(res):
    return [s["id"] for s in res["sentences"]]


FT = "parameters frozen on French validation"
FL = "parameters selected on Austrian validation by the French selection rules"
MT = "the single month selected on French validation (July)"
ML = "the single month selected on Austrian validation (August)"

# ------------------------------------------------------------------ AT-T5: CIs, p, Holm


def test_ci_over_non_nan_replicates_closed_form():
    r = np.concatenate([np.arange(1001.0) - 20.0, np.full(100, np.nan)])
    s = T.comp_stats(480.0, r, 6)
    assert s["n_ok"] == 1001 and not s["undefined"]
    assert s["ci975"] == pytest.approx((12.5 - 20.0, 987.5 - 20.0))
    assert s["ci95"] == pytest.approx((25.0 - 20.0, 975.0 - 20.0))
    q = 100 * 0.025 / 6
    assert s["ciK"] == pytest.approx((10 * q - 20.0, 10 * (100 - q) - 20.0))
    q9 = 100 * 0.025 / 9
    assert T.comp_stats(1.0, r, 9)["ciK"] == pytest.approx((10 * q9 - 20.0, 10 * (100 - q9) - 20.0))


def test_raw_p_explicit_count():
    r = np.arange(1001.0) - 20.0
    le = sum(1 for v in r if v <= 0)
    ge = sum(1 for v in r if v >= 0)
    assert (le, ge) == (21, 981)
    assert T.comp_stats(1.0, r, 6)["p_raw"] == pytest.approx(min(1.0, 2 * min(le, ge) / 1001))


def test_ci95_excludes_zero_but_ci975_does_not_primary_is_null():
    r = np.arange(1001.0) - 20.0  # 95% lo = 5 > 0; 97.5% lo = -7.5 < 0
    comps = {c: {"point": 480.0, "reps": r} for c in (1, 2, 3, 4)}
    res = go({"H-T": comps})
    assert res["stats"]["H-T"][1]["ci95"][0] == pytest.approx(5.0)
    assert res["stats"]["H-T"][1]["ci975"][0] == pytest.approx(-7.5)
    assert res["items"]["H-T"]["declared"] == "NULL"
    assert res["items"]["H-T"]["per_comp"] == {1: "NULL", 2: "NULL", 3: "NULL", 4: "NULL"}
    assert sent(res, "P-T-N") == (
        f"On Austrian test chips, with {FT}, six monthly NDVI composites did not measurably improve delineation over {MT} "
        f"(ΔF1 = 480.0000, 97.5% CI [-7.5000, 967.5000]; masked, tile bootstrap, n = {N} chips).")


def k_reps(k):
    """2000 replicates arange(2000) - (k - 1): exactly k values <= 0, so raw p = 2k/2000 = k/1000."""
    return np.arange(2000.0) - (k - 1)


def family_with_p(ks, m=6):
    spec = {}
    for name, k in zip(M6, ks):
        spec[name] = {c: {"point": 1.0, "reps": k_reps(k)} for c in (1, 2, 3, 4)} if k is not None else \
            {c: {"point": 1.0, "reps": np.full(10, np.nan)} for c in (1, 2, 3, 4)}
    return spec


def hand_holm(p, m):
    order = sorted((i for i, x in enumerate(p) if x == x), key=lambda i: p[i])
    out = [float("nan")] * len(p)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (m - rank) * p[i]))
        out[i] = run
    return out


def test_holm_six_hand_worked_every_computation():
    res = go(family_with_p([1, 10, 20, 30, 40, 500]))
    raw = [0.001, 0.01, 0.02, 0.03, 0.04, 0.5]
    want = [0.006, 0.05, 0.08, 0.09, 0.09, 0.5]  # worked by hand
    assert hand_holm(raw, 6) == pytest.approx(want)
    for c in (1, 2, 3, 4):
        got = [res["adj_p"][s][c] for s in M6]
        assert [res["stats"][s][c]["p_raw"] for s in M6] == pytest.approx(raw)
        assert got == pytest.approx(want)
    # excludes 0 after Holm iff adjusted p < 0.05: 0.05 itself does not
    assert [res["direction"][s][1] for s in M6] == [1, 0, 0, 0, 0, 0]


def test_holm_nine_hand_worked():
    ks = [1, 10, 20, 30, 40, 500, 5, 15, 25]
    spec = family_with_p(ks[:6])
    for name, k in zip(["S7", "S8", "S9"], ks[6:]):
        spec[name] = {c: {"point": 1.0, "reps": k_reps(k)} for c in (1, 2, 3, 4)}
    res = go(spec, m=9)
    raw = [k / 1000 for k in ks]
    # sorted p: .001 .005 .01 .015 .02 .025 .03 .04 .5 with multipliers 9..1, then the running max:
    # .009 .040 .07 .09 .10 (5*.02) .10 (4*.025) .10 (max with 3*.03=.09) .10 (2*.04=.08) .5
    sp = [0.001, 0.005, 0.01, 0.015, 0.02, 0.025, 0.03, 0.04, 0.5]
    hand = [0.009, 0.040, 0.07, 0.09, 0.10, 0.10, 0.10, 0.10, 0.5]
    exp = {name: hand[sp.index(p)] for name, p in zip(M9, raw)}
    for c in (1, 2, 3, 4):
        for name in M9:
            assert res["adj_p"][name][c] == pytest.approx(exp[name])


def test_all_nan_contrast_p_stays_nan_m_counts_it_outcome_undefined():
    spec = family_with_p([1, 10, 20, 30, None, 500])
    res = go(spec)
    for c in (1, 2, 3, 4):
        assert np.isnan(res["stats"]["S5"][c]["p_raw"]) and np.isnan(res["adj_p"]["S5"][c])
        got = [res["adj_p"][s][c] for s in ["S1", "S2", "S3", "S4", "S6"]]
        # m = 6 still: multipliers 6, 5, 4, 3 and 2 for the five defined p
        assert got == pytest.approx([0.006, 0.05, 0.08, 0.09, 1.0])
        assert res["stats"]["S5"][c]["undefined"]
    # S5 is Amean - A1 for L: reading is R5 in every computation, with the fixed notes
    assert res["items"]["RD-L"]["per_comp"] == {1: "R5", 2: "R5", 3: "R5", 4: "R5"}
    text = sent(res, "RD-L-5")
    for c, name in T.COMP_NAMES.items():
        assert f"computation {name} undefined: every replicate was NaN." in text


def test_undefined_primary_is_null_and_noted():
    res = go({"H-T": [STRONG, None, STRONG, STRONG]})
    assert res["items"]["H-T"]["per_comp"] == {1: "SUPPORTED", 2: "NULL", 3: "SUPPORTED", 4: "SUPPORTED"}
    assert res["items"]["H-T"]["declared"] == "NULL" and res["items"]["H-T"]["quoted"] == 2
    t = sent(res, "P-T-N")
    assert "ΔF1 = 0.1000, 97.5% CI [nan, nan]; unmasked, tile bootstrap, n = 7 chips" in t
    assert "computation unmasked, tile bootstrap undefined: every replicate was NaN." in t


def test_family_size_rule():
    assert T.family_size(True, False) == 9
    assert T.family_size(True, True) == 6
    assert T.family_size(False, False) == 6
    assert T.k_label(6) == "99.17% CI" and T.k_label(9) == "99.44% CI"
    with pytest.raises(ValueError):
        T.family(7)


# ------------------------------------------------------------------ AT-T5b: every row of Section 6.7

LO975, HI975 = f4(pct(STRONG, 1, 1.25)), f4(pct(STRONG, 1, 98.75))  # 0.1125, 1.0875
assert (LO975, HI975) == ("0.1125", "1.0875")


@pytest.mark.parametrize("f,key", [("T", "H-T"), ("L", "H-L")])
def test_primary_sentences_s_n_r(f, key):
    F = FT if f == "T" else FL
    M = MT if f == "T" else ML
    tail = f"ΔF1 = 0.6000, 97.5% CI [0.1125, 1.0875]"
    kw = {"hT" if f == "T" else "hL": STRONG}
    assert sent(go(**kw), f"P-{f}-S") == (
        f"On Austrian test chips, with {F}, six NDVI dates delineated fields better than {M}: {tail} (masked, tile bootstrap, n = {N} chips).")
    assert sent(go(), f"P-{f}-N") == (
        f"On Austrian test chips, with {F}, six monthly NDVI composites did not measurably improve delineation over {M} "
        f"(ΔF1 = 0.0000, 97.5% CI [-0.4875, 0.4875]; masked, tile bootstrap, n = {N} chips).")
    kw = {"hT" if f == "T" else "hL": NEG}
    assert sent(go(**kw), f"P-{f}-R", repeated=True) == (  # R4 + REVERSED prints it again
        f"On Austrian test chips, with {F}, {M} delineated fields better than six monthly NDVI composites "
        f"(ΔF1 = -0.6000, 97.5% CI [-1.0875, -0.1125]; masked, tile bootstrap, n = {N} chips).")


def test_primary_aggregation_qualifiers_and_quoted_computation():
    # masked SUPPORTED (1, 3), unmasked NULL (2, 4): declared NULL, quoted = computation 2
    res = go({"H-T": [STRONG, NULL, STRONG, NULL]})
    a = res["items"]["H-T"]
    assert (a["declared"], a["quoted"]) == ("NULL", 2)
    assert a["masked"] == "SUPPORTED" and a["unmasked"] == "NULL"
    assert a["tile"] == "NULL" and a["block"] == "NULL"
    t = sent(res, "P-T-N")
    assert t.endswith("This outcome depends on the evaluation mask (masked: SUPPORTED; unmasked: NULL).")
    assert "unmasked, tile bootstrap, n = 7 chips" in t and "Q" not in t.split("(")[0]
    assert "depends on the bootstrap" not in t
    # tile SUPPORTED (1, 2), block NULL (3, 4): Q-BOOT only
    t2 = sent(go({"H-L": [STRONG, STRONG, NULL, NULL]}), "P-L-N")
    assert t2.endswith("This outcome depends on the bootstrap (tile: SUPPORTED; block: NULL).")
    assert "evaluation mask" not in t2
    # both: 1 SUPPORTED, 2 NULL, 3 NULL, 4 NULL -> masked: NULL (3), unmasked NULL: no Q-MASK; make 1,4 differ
    t3 = sent(go({"H-L": [STRONG, STRONG, NULL, STRONG]}), "P-L-N")
    assert t3.endswith("This outcome depends on the evaluation mask (masked: NULL; unmasked: SUPPORTED). "
                       "This outcome depends on the bootstrap (tile: SUPPORTED; block: NULL).")
    # REVERSED anywhere makes it REVERSED, quoted from the lowest-numbered REVERSED
    res4 = go({"H-T": [STRONG, NULL, NEG, NEG]})
    assert res4["items"]["H-T"]["declared"] == "REVERSED" and res4["items"]["H-T"]["quoted"] == 3
    assert "masked, block bootstrap, n = 7 chips" in sent(res4, "P-T-R", repeated=True)


def test_no_primary_sentence_is_qualified_by_secondary_metric():
    for hv in (STRONG, NULL, NEG):
        for t in [s["text"] for s in go({"S1": STRONG}, hT=hv)["sentences"] if s["id"].startswith("P-")]:
            assert not any(w in t.lower() for w in (" however", " but ", "although"))


K6 = ("0.1042", "1.0958")  # 0.6 +/- 0.495833...
KN6 = ("-0.4958", "0.4958")


def slots(x1, k1, x2, k2, comp_name="masked, tile bootstrap", m=6, K="99.17% CIs"):
    return (f"(A6 − Amean ΔF1 = {x1} [{k1[0]}, {k1[1]}]; Amean − A1 ΔF1 = {x2} [{k2[0]}, {k2[1]}]; "
            f"{K}, {comp_name}; Holm over {m} contrasts)")


@pytest.mark.parametrize("f,s1,s2", [("T", "S1", "S2"), ("L", "S4", "S5")])
def test_reading_rows_r1_to_r5(f, s1, s2):
    F = FT if f == "T" else FL
    kw = {"hT" if f == "T" else "hL": STRONG}  # primary SUPPORTED: R4 impossible
    r1 = sent(go({s1: STRONG, s2: STRONG}, **kw), f"RD-{f}-1")
    assert r1 == f"Reading for {F}: temporal trajectory information helps beyond averaging {slots('0.6000', K6, '0.6000', K6)}."
    r2 = sent(go({s1: STRONG}, **kw), f"RD-{f}-2")
    assert r2 == (f"Reading for {F}: not resolved; A6 beats the average of the six months, and the average against one "
                  f"month is indistinguishable {slots('0.6000', K6, '0.0000', KN6)}.")
    r3 = sent(go({s2: STRONG}, **kw), f"RD-{f}-3")
    assert r3 == (f"Reading for {F}: consistent with noise averaging (Waldner's consensus effect); trajectory information "
                  f"was not shown {slots('0.0000', KN6, '0.6000', K6)}.")
    # A6 significantly below Amean: matches none of R1-R3, and R4 needs both to not exclude 0 -> R5
    r5 = sent(go({s1: NEG}, **kw), f"RD-{f}-5")
    assert r5 == f"Reading for {F}: not resolved at n = {N} {slots('-0.6000', ('-1.0958', '-0.1042'), '0.0000', KN6)}."
    # primary SUPPORTED and both null: not R4 -> R5
    assert f"RD-{f}-5" in ids(go(**kw))


@pytest.mark.parametrize("f", ["T", "L"])
def test_reading_r4_and_reversed_primary_repeats_p_sentence(f):
    F = FT if f == "T" else FL
    M = MT if f == "T" else ML
    kw = {"hT" if f == "T" else "hL": NULL}
    res = go(**kw)
    assert sent(res, f"RD-{f}-4") == (
        f"Reading for {F}: no temporal gain was detected at 10 m for this track; this is absence of evidence, not "
        f"evidence of equality {slots('0.0000', KN6, '0.0000', KN6)}.")
    assert f"P-{f}-R" not in ids(res)
    kw = {"hT" if f == "T" else "hL": NEG}
    res = go(**kw)
    seq = ids(res)
    assert seq[seq.index(f"RD-{f}-4") + 1] == f"P-{f}-R" and seq.count(f"P-{f}-R") == 2  # printed again directly after the reading
    assert [s["text"] for s in res["sentences"] if s["id"] == f"P-{f}-R"][0].startswith(
        f"On Austrian test chips, with {F}, {M} delineated fields better")


def test_reading_declared_is_lowest_ranked_over_four_computations():
    # R1 in 1 and 2 (A6>Amean>A1), R3 in 3, R2 in 4 -> declared R3 (scale R1>R2>R3>R5>R4)
    spec = {"S1": [STRONG, STRONG, NULL, STRONG], "S2": [STRONG, STRONG, STRONG, NULL]}
    res = go(spec, hT=STRONG)
    a = res["items"]["RD-T"]
    assert a["per_comp"] == {1: "R1", 2: "R1", 3: "R3", 4: "R2"}
    assert a["declared"] == "R3" and a["quoted"] == 3
    # masked = worst of 1, 3 = R3; unmasked = worst of 2, 4 = R2; tile R1; block R3
    assert (a["masked"], a["unmasked"], a["tile"], a["block"]) == ("R3", "R2", "R1", "R3")
    t = sent(res, "RD-T-3")
    assert "masked, block bootstrap; Holm over 6 contrasts)." in t
    assert t.endswith("This outcome depends on the evaluation mask (masked: R3; unmasked: R2). "
                      "This outcome depends on the bootstrap (tile: R1; block: R3).")
    # R4 is checked first: a computation matching R4 is R4 although R5 also matches; R4 is the lowest
    res = go({"S1": [STRONG, NULL, NULL, NULL], "S2": [STRONG, NULL, NULL, NULL]}, hT=NULL)
    a = res["items"]["RD-T"]
    assert a["per_comp"] == {1: "R1", 2: "R4", 3: "R4", 4: "R4"} and a["declared"] == "R4"


def test_reading_row_function_scale_cases():
    rr = T.reading_row
    assert rr(1, 1, "SUPPORTED") == "R1" and rr(1, 1, "NULL") == "R1"
    assert rr(1, 0, "SUPPORTED") == "R2" and rr(0, 1, "NULL") == "R3"
    assert rr(0, 0, "SUPPORTED") == "R5" and rr(0, 0, "NULL") == "R4" and rr(0, 0, "REVERSED") == "R4"
    assert rr(-1, 0, "NULL") == "R5" and rr(1, -1, "SUPPORTED") == "R5" and rr(-1, -1, "NULL") == "R5"
    assert T.SCALE_READING == ("R1", "R2", "R3", "R5", "R4")


A95 = ("0.1250", "1.0750")  # 0.6 +/- 0.475
A95N = ("-1.0750", "-0.1250")


def beats_text(f, subj="A6", opp=T.C6_PHRASE, m=6):
    F = FT if f == "T" else FL
    return (f"On Austrian test chips, with {F}, {subj} delineated fields better than {opp}, in all four computations after "
            f"Holm correction over {m} contrasts (masked ΔF1 = 0.6000 [{A95[0]}, {A95[1]}]; unmasked 0.6000 [{A95[0]}, {A95[1]}]; "
            f"95% tile-bootstrap CIs; adjusted p ≤ 0.0000).")


@pytest.mark.parametrize("f,sid", [("T", "S3"), ("L", "S6")])
def test_baseline_beats_ind_loses(f, sid):
    F = FT if f == "T" else FL
    assert sent(go({sid: STRONG}), f"B-{f}-BEATS") == beats_text(f)
    assert sent(go({sid: NULL}), f"B-{f}-IND") == (
        f"On Austrian test chips, with {F}, A6 and the CEWS-inspired baseline C6 were not distinguishable after Holm "
        f"correction over 6 contrasts (masked, tile bootstrap: ΔF1 = 0.0000, 99.17% CI [-0.4958, 0.4958]; adjusted p = 1.0000). "
        f"This does not mean they are equal.")
    assert sent(go({sid: NEG}), f"B-{f}-LOSES") == (
        f"On Austrian test chips, with {F}, the CEWS-inspired baseline C6 outperformed the designated method A6 "
        f"(masked, tile bootstrap: ΔF1 = -0.6000, 95% CI [{A95N[0]}, {A95N[1]}]; adjusted p = 0.0000).")


def test_baseline_claim_rule_mixed_cases_at_t6():
    # BEATS needs all four; LOSES needs any one; otherwise INDISTINGUISHABLE
    cases = [
        ([STRONG] * 4, "BEATS", 1),
        ([STRONG, STRONG, NULL, STRONG], "INDISTINGUISHABLE", 3),
        ([STRONG, STRONG, STRONG, NEG], "LOSES", 4),
        ([NULL, NULL, NULL, NULL], "INDISTINGUISHABLE", 1),
        ([NEG, STRONG, STRONG, STRONG], "LOSES", 1),
        ([STRONG, NULL, NEG, STRONG], "LOSES", 3),
    ]
    for comps, want, quoted in cases:
        a = go({"S3": comps})["items"]["B-T"]
        assert (a["declared"], a["quoted"]) == (want, quoted), comps
    res = go({"S3": [STRONG, STRONG, NULL, STRONG]})
    t = sent(res, "B-T-IND")
    assert "(masked, block bootstrap: ΔF1 = 0.0000, 99.17% CI [-0.4958, 0.4958]; adjusted p = 1.0000)." in t
    assert t.endswith("This outcome depends on the evaluation mask (masked: INDISTINGUISHABLE; unmasked: BEATS). "
                      "This outcome depends on the bootstrap (tile: BEATS; block: INDISTINGUISHABLE).")
    # BEATS uses the largest adjusted p over four computations
    assert "adjusted p ≤ 0.0000" in sent(go({"S3": STRONG}), "B-T-BEATS")


def test_baseline_beats_p_is_largest_adjusted_over_four():
    spec = {"S3": {c: {"point": 1.0, "reps": k_reps(k)} for c, k in zip((1, 2, 3, 4), (1, 1, 5, 2))}}
    res = go(spec)  # other members null (p = 1) so S3 has the smallest p: adj = 6 * p
    raw = [2 * k / 2000 for k in (1, 1, 5, 2)]
    assert [res["adj_p"]["S3"][c] for c in (1, 2, 3, 4)] == pytest.approx([6 * p for p in raw])
    assert res["items"]["B-T"]["declared"] == "BEATS"
    assert f"adjusted p ≤ {f4(6 * max(raw))})" in sent(res, "B-T-BEATS")


def test_baseline_note_sentence_and_pairing():
    budget = f"A6: 10 configs over 2 free axes (a, b); C6: 4 configs over 1 free axes (x). {T.A6_C6_SENTENCE}"
    res = T.analyse(build({"S3": STRONG}), m=6, n=N, month_L="August", budget_notes={"T": budget, "L": "C6: 4 configs."})
    t = sent(res, "B-T-NOTE")
    assert t.startswith("A6 also got design work that C6 did not (the m0/r compactness scaling and the sqrt(D) feature divisor).")
    assert t.count("A6 also got design work") == 1
    assert "A6: 10 configs over 2 free axes (a, b); C6: 4 configs over 1 free axes (x)." in t
    assert "C6 is a re-implementation inspired by CEWS, not CEWS itself." in t
    assert t.endswith(T.MARKER_FOOTNOTE) and t.startswith("A6 also")
    seq = ids(res)
    i = [k for k, v in enumerate(seq) if v.startswith("B-")]
    # print order: B-T, its note, B-L, its note (the other freeze's sentence is beside it)
    assert [seq[k] for k in i] == ["B-T-BEATS", "B-T-NOTE", "B-L-IND", "B-L-NOTE"]


def test_x_rows_for_m9():
    C6X = T.C6X_PHRASE
    px = T.A6PX_NAME
    res = go({"S7": STRONG, "S8": STRONG}, m=9)
    assert sent(res, "X7-BEATS") == beats_text("L", subj=px, opp=T.C6_PHRASE, m=9)
    assert sent(res, "X8-BEATS") == beats_text("L", subj=px, opp=C6X, m=9)
    assert sent(res, "X78-BEATS") == ("A6-px beat both baselines on Austrian test chips. A6-px is a variant designed after "
                                      "the French test read showed C6 ahead on masked F1; this Austrian read is its first test.")
    # only one of the two beats: nothing for the combination
    assert "X78-BEATS" not in ids(go({"S7": STRONG}, m=9))
    ind = sent(go({}, m=9), "X7-IND")
    assert ind == (f"On Austrian test chips, with {FL}, {px} and the CEWS-inspired baseline C6 were not distinguishable after "
                   f"Holm correction over 9 contrasts (masked, tile bootstrap: ΔF1 = 0.0000, 99.44% CI [-0.4972, 0.4972]; "
                   f"adjusted p = 1.0000). This does not mean they are equal.")
    assert sent(go({"S8": NEG}, m=9), "X8-LOSES") == (
        f"On Austrian test chips, with {FL}, {C6X} outperformed the designated method {px} "
        f"(masked, tile bootstrap: ΔF1 = -0.6000, 95% CI [-1.0750, -0.1250]; adjusted p = 0.0000).")
    # contrast 9
    imp = sent(go({"S9": STRONG}, m=9), "X9-IMP")
    assert imp == (f"On Austrian test chips, {px} delineated fields better than A6 with parameters selected on Austrian "
                   f"validation, in all four computations after Holm correction over 9 contrasts (masked ΔF1 = 0.6000 "
                   f"[0.1250, 1.0750]; unmasked 0.6000 [0.1250, 1.0750]; 95% tile-bootstrap CIs).")
    assert sent(go({}, m=9), "X9-IND") == (
        "On Austrian test chips, A6-px and A6 (parameters selected on Austrian validation) were not distinguishable after "
        "Holm correction over 9 contrasts (masked, tile bootstrap: ΔF1 = 0.0000, 99.44% CI [-0.4972, 0.4972]; adjusted p = 1.0000). "
        "This does not mean they are equal.")
    assert sent(go({"S9": NEG}, m=9), "X9-WORSE") == (
        "On Austrian test chips, A6 with parameters selected on Austrian validation delineated fields better than A6-px "
        "(masked, tile bootstrap: ΔF1 = -0.6000, 95% CI [-1.0750, -0.1250]; adjusted p = 0.0000).")
    # IMPROVES needs all four; WORSE needs any one
    assert go({"S9": [STRONG] * 3 + [NULL]}, m=9)["items"]["X9"]["declared"] == "INDISTINGUISHABLE"
    assert go({"S9": [STRONG] * 3 + [NEG]}, m=9)["items"]["X9"]["declared"] == "WORSE"
    # m = 6: no X sentence at all
    assert not [i for i in ids(go()) if i.startswith("X")]


def test_undefined_computation_baseline_sentence_and_notes():
    res = go({"S3": [STRONG, None, STRONG, STRONG]})
    a = res["items"]["B-T"]
    assert a["per_comp"][2] == "INDISTINGUISHABLE" and a["declared"] == "INDISTINGUISHABLE" and a["quoted"] == 2
    t = sent(res, "B-T-IND")
    assert "(unmasked, tile bootstrap: ΔF1 = 0.1000, 99.17% CI [nan, nan]; adjusted p = nan)." in t
    assert t.endswith("computation unmasked, tile bootstrap undefined: every replicate was NaN.")
    assert "depends on the evaluation mask (masked: BEATS; unmasked: INDISTINGUISHABLE)" in t
    assert "depends on the bootstrap (tile: INDISTINGUISHABLE; block: BEATS)" in t


def test_boundary_clause_function():
    assert T._boundary((-0.1, 0.2), True) == " " + T.BOUNDARY_CLAUSE
    assert T._boundary((0.1, 0.2), False) == " " + T.BOUNDARY_CLAUSE
    assert T._boundary((0.1, 0.2), True) == "" and T._boundary((-0.1, 0.2), False) == ""
    assert T.BOUNDARY_CLAUSE == "(the CI endpoint meets 0 at the bootstrap's resolution)"


def test_descriptive_sentences_and_fixed_rows():
    assert T.x_drop_sentence(41.5) == ("A6-px was dropped before any score existed, by the pre-registered probe-time guard "
                                       "(41.5 s per chip > 30 s); it was not tested.")
    same = T.lt_sentences("C6-LF", True, None)
    assert [s["text"] for s in same] == ["C6-LF: same parameters selected on both sides; identical predictions."]
    lt = T.lt_sentences("A6", False, {1: [0.02, -0.01, 0.05], 2: [0.03, 0.0, 0.06]})
    assert [s["text"] for s in lt] == [
        "Local re-selection on Austrian validation changed F1(A6) by 0.0200 [-0.0100, 0.0500] (95% paired CI, descriptive; masked, tile bootstrap).",
        "Local re-selection on Austrian validation changed F1(A6) by 0.0300 [0.0000, 0.0600] (95% paired CI, descriptive; unmasked, tile bootstrap)."]
    assert all(s["caption"] == "descriptive, no multiplicity correction" for s in lt + same)
    px = T.px_sentences("D-PX-T", {1: [0.01, -0.02, 0.04], 2: [0.0, -0.03, 0.03]})
    assert px[0]["text"] == ("A6-px with parameters frozen on French validation minus A6 with parameters frozen on French "
                             "validation was 0.0100 [-0.0200, 0.0400] (95% paired CI, descriptive, no multiplicity correction; "
                             "masked, tile bootstrap).")
    px = T.px_sentences("D-PX-LT", {1: [0.01, -0.02, 0.04], 2: [0.0, -0.03, 0.03]})
    assert px[1]["text"] == ("A6-px with parameters selected on Austrian validation minus A6-px with parameters frozen on "
                             "French validation was 0.0000 [-0.0300, 0.0300] (95% paired CI, descriptive, no multiplicity "
                             "correction; unmasked, tile bootstrap).")
    for s in lt + px:
        low = s["text"].lower()
        assert not any(w in low for w in ("improved", "helped", "hurt", "did not matter"))
    assert "different chips; not a paired contrast; no CI on the difference" in T.transfer_drop_text(0.25)
    assert "0.2840" in T.transfer_drop_text(0.25)


def test_captions():
    cap = T.captions("T", 42, {"A6", "C6", "GMM", "C6-LF"}, s_at=True)
    joined = "\n".join(cap)
    assert T.R.C1 in joined and "No Austrian separability gate was run." in joined
    assert "Austria test split (42 chips): results of the single Austrian read; transfer (parameters frozen on French validation)" in cap
    assert T.C6LF_CAPTION_AT in cap and T.MARKER_FOOTNOTE in cap and T.GMM_FOOTNOTE in cap and T.HOLM_CAPTION_AT in cap
    assert "c6_lf_note" not in joined and "Watkins" not in joined
    local = T.title("L", 5)
    assert local.endswith("local (parameters selected on Austrian validation)")
    assert T.MARKER_FOOTNOTE not in "\n".join(T.captions("L", 5, {"A6", "A1"}))
    assert T.GMM_FOOTNOTE not in "\n".join(T.captions("L", 5, {"A6", "A1"}))


def test_no_forbidden_prefix():
    res = go({"S3": STRONG, "S7": STRONG}, m=9, hT=STRONG)
    T.assert_no_forbidden_prefix([s["text"] for s in res["sentences"]])
    for bad in ("EXTENSION grids", "FROZEN x", "GO test-read (Fatimah", "PREDICTIONS test h", T.K.REVIEW_PREFIX):
        with pytest.raises(ValueError):
            T.assert_no_forbidden_prefix(["fine", bad])


def test_first_screen_order():
    res = go({"S3": STRONG, "S7": STRONG, "S8": STRONG}, m=9, hT=NEG)
    order = [s["group"] for s in res["sentences"]]
    first = [g for g in order if g != "descriptive"]
    assert first.index("P-T") < first.index("P-L") < first.index("B-T") < first.index("B-L") < first.index("RD-T")
    assert first.index("RD-L") < first.index("X7") < first.index("X8") < first.index("X78") < first.index("X9")


# ------------------------------------------------------------------ end to end on tiny synthetic tuples


def tuples(rng, n, tp_mu):
    tp = rng.integers(max(1, tp_mu - 3), tp_mu + 4, n).astype(float)
    fp = rng.integers(2, 9, n).astype(float)
    fn = rng.integers(2, 9, n).astype(float)
    return {"TP": tp, "FP_masked": fp, "FP_unmasked": fp + 2.0, "FN": fn}


def f1(tp, fp, fn):
    return 2 * tp / (2 * tp + fp + fn)


def own_delta_ci(ta, tb, key_fp, idx, level):
    reps = []
    for row in idx:
        a = f1(ta["TP"][row].sum(), ta[key_fp][row].sum(), ta["FN"][row].sum())
        b = f1(tb["TP"][row].sum(), tb[key_fp][row].sum(), tb["FN"][row].sum())
        reps.append(a - b)
    return np.percentile(np.array(reps), level, method="linear")


def test_end_to_end_run_matches_independent_bootstrap(tmp_path):
    rng = np.random.default_rng(5)
    n = 9
    ids_ = [f"AT_{i:03d}" for i in range(n)]
    centres = {c: [100000.0 + 50000.0 * i, 200000.0] for i, c in enumerate(ids_)}  # all far apart: one chip per cluster
    arms = {"A6": 12, "A1": 8, "Amean": 10, "C6": 9}
    tabs_T = {a: tuples(rng, n, mu) for a, mu in arms.items()}
    tabs_L = {a: tuples(rng, n, mu) for a, mu in arms.items()}
    for a in ("A1", "Amean", "C6"):  # same parameters AND bitwise-equal tuples: D-LT-SAME (FIX 5)
        tabs_L[a] = {k: v.copy() for k, v in tabs_T[a].items()}
    frozen = {"arms": {a: {"params": {"k": 1}, "free_axes": ["a"], "configs_searched_effective": 3,
                           "configs_searched_base": 3, "flags": []} for a in arms}}
    frozenL = json.loads(json.dumps(frozen))
    frozenL["arms"]["A6"]["params"] = {"k": 2}  # different parameters; the rest identical
    B = 400
    res = T.run(tabs_T, tabs_L, ids_, centres, frozen, frozenL, month_L="August", a6px_approved=False, B=B)
    assert res["n_clusters"] == n and res["m"] == 6
    idx = np.random.default_rng(20261201).integers(0, n, size=(B, n))
    cidx = np.random.default_rng(20261202).integers(0, n, size=(B, n))
    s = res["stats"]["H-T"]
    pt = f1(tabs_T["A6"]["TP"].sum(), tabs_T["A6"]["FP_masked"].sum(), tabs_T["A6"]["FN"].sum()) - \
        f1(tabs_T["A1"]["TP"].sum(), tabs_T["A1"]["FP_masked"].sum(), tabs_T["A1"]["FN"].sum())
    assert s[1]["point"] == pytest.approx(pt)
    assert s[1]["ci975"] == pytest.approx(tuple(own_delta_ci(tabs_T["A6"], tabs_T["A1"], "FP_masked", idx, [1.25, 98.75])))
    assert s[2]["ci95"] == pytest.approx(tuple(own_delta_ci(tabs_T["A6"], tabs_T["A1"], "FP_unmasked", idx, [2.5, 97.5])))
    # one chip per cluster: the block bootstrap is the chip bootstrap with the block seed
    assert s[3]["ci975"] == pytest.approx(tuple(own_delta_ci(tabs_T["A6"], tabs_T["A1"], "FP_masked", cidx, [1.25, 98.75])))
    # descriptive: A6 parameters differ (D-LT with a CI), the others are identical (D-LT-SAME)
    d = {(x["id"], x["arm"]) for x in res["descriptive"]["sentences"]}
    assert ("D-LT", "A6") in d and ("D-LT-SAME", "A1") in d and ("D-LT-SAME", "C6") in d and ("D-LT", "A1") not in d
    lt = [x for x in res["descriptive"]["sentences"] if x["id"] == "D-LT" and x["comp"] == 1][0]["text"]
    pt_lt = f1(tabs_L["A6"]["TP"].sum(), tabs_L["A6"]["FP_masked"].sum(), tabs_L["A6"]["FN"].sum()) - \
        f1(tabs_T["A6"]["TP"].sum(), tabs_T["A6"]["FP_masked"].sum(), tabs_T["A6"]["FN"].sum())
    lo, hi = own_delta_ci_two(tabs_L["A6"], tabs_T["A6"], idx)
    assert lt == (f"Local re-selection on Austrian validation changed F1(A6) by {f4(pt_lt)} [{f4(lo)}, {f4(hi)}] "
                  f"(95% paired CI, descriptive; masked, tile bootstrap).")
    assert not [x for x in ids(res) if x.startswith("X")]


def own_delta_ci_two(ta, tb, idx):
    reps = []
    for row in idx:
        a = f1(ta["TP"][row].sum(), ta["FP_masked"][row].sum(), ta["FN"][row].sum())
        b = f1(tb["TP"][row].sum(), tb["FP_masked"][row].sum(), tb["FN"][row].sum())
        reps.append(a - b)
    return tuple(np.percentile(np.array(reps), [2.5, 97.5], method="linear"))


ALL_ARMS = ["A6", "A1", "Amean", "C6", "A6-LF", "C6-LF", "C6-LF-Esp", "GMM", "GMM-LF", "A6@base", "C6@base", "FG"]
EXTRA = {"month_L": "August", "a6px": "approved", "probe_drop_seconds": 41.5,
         "lf_country": {"T": "French", "L": "Austrian"}, "fr_a6_read1_f1_masked": 0.284,
         "at_val_a6_L_f1_masked": 0.31, "exposure": {"within_gap_2560m": 3, "adjacent_0m": 1},
         "exclusions": {"empty": ["AT_900"], "guard_failed": [], "chip_rule": ["AT_901"]}}


def make_inputs(tmp_path, extra, with_x=False, B=50):
    rng = np.random.default_rng(7)
    n = 6
    ids_ = [f"AT_{i:03d}" for i in range(n)]
    arms = ALL_ARMS + (["A6-px", "C6x"] if with_x else [])
    base = {a: tuples(rng, n, 6 + k) for k, a in enumerate(ALL_ARMS)}
    for side in ("T", "L"):
        d = tmp_path / f"tup{side}"
        d.mkdir(exist_ok=True)
        for k, a in enumerate(ALL_ARMS):
            np.savez(d / f"{T._arm_file(a)}.npz", chips=np.array(ids_), **base[a])
    if with_x:
        d = tmp_path / "tupX"
        d.mkdir(exist_ok=True)
        for k, a in enumerate(["A6-px", "C6x", "A6-px@T"]):
            np.savez(d / f"{T._arm_file(a)}.npz", chips=np.array(ids_), **tuples(rng, n, 9 + k))
    entry = lambda k: {"params": {"k": 1}, "free_axes": ["a"], "configs_searched_effective": 3,
                       "configs_searched_base": 3, "flags": []}
    fz = {"arms": {a: entry(a) for a in ALL_ARMS if not a.endswith("@base")}}
    fzL = json.loads(json.dumps(fz))
    fzL["arms"]["A6"]["params"] = {"k": 2}
    fzL["arms"]["GMM"]["params"] = {"k": 2}
    fzL["arms"]["A6-LF"]["params"] = {"k": 2}
    if with_x:
        fx = {"arms": {"A6-px": {"params": {"tau": 0.2}, "free_axes": ["tau"], "configs_searched_base": 37,
                                 "configs_searched_effective": 43, "flags": []},
                       "C6x": {"params": {"k": 1}, "free_axes": ["sigma_c", "q_hi", "sigma_g", "k"],
                               "configs_searched_base": 1680, "configs_searched_effective": 1680, "flags": []}}}
        (tmp_path / "a6px_frozen.json").write_text(json.dumps(fx))
    (tmp_path / "fzT.json").write_text(json.dumps(fz))
    (tmp_path / "fzL.json").write_text(json.dumps(fzL))
    (tmp_path / "c.json").write_text(json.dumps({c: [1e5 + 1e5 * i, 2e5] for i, c in enumerate(ids_)}))
    (tmp_path / "extra.json").write_text(json.dumps(extra))
    args = ["--tuples-T", str(tmp_path / "tupT"), "--tuples-L", str(tmp_path / "tupL"),
            "--frozen-T", str(tmp_path / "fzT.json"), "--frozen-L", str(tmp_path / "fzL.json"),
            "--centres", str(tmp_path / "c.json"), "--extra", str(tmp_path / "extra.json"),
            "--out-dir", str(tmp_path / "out")]
    if with_x:
        args += ["--tuples-X", str(tmp_path / "tupX")]
    return args


@pytest.fixture
def small_b(monkeypatch):
    monkeypatch.setattr(T.run, "__kwdefaults__", {**T.run.__kwdefaults__, "B": 60})


def test_main_end_to_end_m6_has_every_row_and_caption(tmp_path, small_b):
    assert T.main(make_inputs(tmp_path, EXTRA)) == 0
    md = (tmp_path / "out" / "tables.md").read_text()
    for needle in ("P-T-", "P-L-", "RD-T-", "RD-L-", "B-T-", "B-L-", "D-LT-SAME", "D-LT**",
                   "Transfer drop: French test A6 F1 0.2840", "different chips; not a paired contrast",
                   "Val–test drop (local freeze only)", "0.3100 (selection number)",
                   "Exposure: 3 Austrian test chips lie within 2,560 m", "1 at 0 m",
                   "Exclusions: empty: AT_900; guard-failed: none; chip rule: AT_901.",
                   "what label-free re-selection on Austrian images bought",
                   "like-for-like: both sides searched the same configurations",
                   "includes the label-triggered extension",
                   "A6 did not beat a regular grid floor",
                   T.MARKER_FOOTNOTE, T.GMM_FOOTNOTE, T.C6LF_CAPTION_AT, T.HOLM_CAPTION_AT, T.R.C1,
                   "Austria test split (6 chips): results of the single Austrian read; transfer",
                   "local (parameters selected on Austrian validation)",
                   "Label-free selection in this freeze ran on French validation images.",
                   "Label-free selection in this freeze ran on Austrian validation images."):
        assert needle in md, needle
    assert "X7-" not in md and "D-PX" not in md
    js = json.loads((tmp_path / "out" / "tables.json").read_text())
    assert js["m"] == 6 and [r["id"] for r in js["extra_rows"]][0] == "D-TRANSFER"


def test_main_end_to_end_m9_has_px_rows(tmp_path, small_b):
    ex = dict(EXTRA, probe_drop_seconds=None)
    assert T.main(make_inputs(tmp_path, ex, with_x=True)) == 0
    md = (tmp_path / "out" / "tables.md").read_text()
    for needle in ("X7-", "X8-", "X9-", "D-PX-T", "D-PX-LT", "Holm correction over 9 contrasts", "C6x"):
        assert needle in md, needle


def test_main_x_drop_m6_with_probe_line(tmp_path, small_b):
    ex = dict(EXTRA)
    assert T.main(make_inputs(tmp_path, ex)) == 0
    md = (tmp_path / "out" / "tables.md").read_text()
    assert "X-DROP" in md and "(41.5 s per chip > 30 s)" in md and "X7-" not in md and "contrasts" in md


def test_main_refuses_missing_and_extra_keys(tmp_path):
    bad = {k: v for k, v in EXTRA.items() if k != "exposure"}
    with pytest.raises(SystemExit, match="missing \\['exposure'\\]"):
        T.main(make_inputs(tmp_path, bad))
    with pytest.raises(SystemExit, match="unexpected \\['surprise'\\]"):
        T.main(make_inputs(tmp_path, dict(EXTRA, surprise=1)))
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("patch", [
    {"fr_a6_read1_f1_masked": None}, {"a6px": "maybe"}, {"a6px": "rejected"},
    {"lf_country": {"T": "French"}}, {"exposure": {"within_gap_2560m": 1, "adjacent_0m": -1}},
    {"exclusions": {"empty": "AT_1", "guard_failed": [], "chip_rule": []}}, {"month_L": ""}])
def test_validate_extra_refuses_bad_values(patch):
    with pytest.raises(ValueError):
        T.validate_extra(dict(EXTRA, **patch))
    assert T.validate_extra(dict(EXTRA)) == EXTRA


def test_main_m9_requires_x_dir(tmp_path, small_b):
    args = make_inputs(tmp_path, dict(EXTRA, probe_drop_seconds=None), with_x=True)
    i = args.index("--tuples-X")
    with pytest.raises(SystemExit, match="tuples-X"):
        T.main(args[:i] + args[i + 2:])


def test_lf_caption_requires_country():
    with pytest.raises(ValueError):
        T.captions("T", 3, {"A6-LF"})
    assert "ran on Austrian validation images" in "\n".join(T.captions("L", 3, {"A6-LF"}, lf_country={"L": "Austrian"}))


# ------------------------------------------------------------------ B2: the S-AT table and the primaries' CIs
def test_b2_sat_tables_hold_every_cell_from_comp_stats():
    res = go({"S1": STRONG, "S3": [STRONG, NULL, NEG, None]}, m=6)
    text = "\n".join(T.render_sat_tables(res))
    assert "| id | contrast | computation | ΔF1 | 95% CI | 99.17% CI | raw p | Holm-adjusted p | decision |" in text
    for sid, a, b, f in T.family(6):
        for c in T.COMPS:
            s = res["stats"][sid][c]
            row = (f"| {sid} | {a} − {b} ({f}) | {T.COMP_NAMES[c]} | {f4(s['point'])} | "
                   f"[{T._f(s['ci95'][0])}, {T._f(s['ci95'][1])}] | [{T._f(s['ciK'][0])}, {T._f(s['ciK'][1])}] | "
                   f"{T._f(s['p_raw'])} | {T._f(res['adj_p'][sid][c])} | ")
            assert row in text, row
    assert "undefined |" in text and "first arm better" in text and "second arm better" in text
    # the N6 caption sits directly under the S-AT table
    lines = T.render_sat_tables(res)
    i = lines.index(f"> {T.HOLM_CAPTION_AT}")
    assert lines[i - 1] == "" and lines[i - 2].startswith("| S6 ")
    # primaries: 97.5% and 95% CI side by side, all four computations, the per-computation verdicts
    for f in ("T", "L"):
        for c in T.COMPS:
            s = res["stats"][f"H-{f}"][c]
            assert (f"| {f} | {T.COMP_NAMES[c]} | {f4(s['point'])} | [{T._f(s['ci975'][0])}, {T._f(s['ci975'][1])}] | "
                    f"[{T._f(s['ci95'][0])}, {T._f(s['ci95'][1])}] | {res['items'][f'H-{f}']['per_comp'][c]} |") in text
    # per-computation outcome rows of every declared item, readings included
    for key in ("H-T", "H-L", "B-T", "B-L", "RD-T", "RD-L"):
        agg = res["items"][key]
        assert f"| {key} | " + " | ".join(str(agg["per_comp"][c]) for c in T.COMPS) + f" | {agg['declared']} |" in text


def test_b2_m9_table_has_nine_contrasts_and_k_label():
    text = "\n".join(T.render_sat_tables(go({}, m=9)))
    import re
    assert "99.44% CI" in text and "| S9 | A6-px − A6 (L) |" in text
    assert len(re.findall(r"^\| S\d \|", text, flags=re.M)) == 36
    assert "| X7 |" in text and "| X9 |" in text


def test_b2_main_keeps_stats_in_tables_json_and_renders_the_table(tmp_path, small_b):
    assert T.main(make_inputs(tmp_path, EXTRA)) == 0
    js = json.loads((tmp_path / "out" / "tables.json").read_text())
    s = js["stats"]["S3"]["1"]
    assert set(s) >= {"point", "ci95", "ci975", "ciK", "p_raw"} and len(s["ciK"]) == 2
    assert js["adj_p"]["S3"]["1"] is not None and "NaN" not in (tmp_path / "out" / "tables.json").read_text()
    md = (tmp_path / "out" / "tables.md").read_text()
    assert "S-AT table (Holm over 6 contrasts" in md and "| S6 | A6 − C6 (L) |" in md
    assert "Primary hypotheses: 97.5% CI with the 95% CI beside it" in md
    assert md.endswith("\n")  # NIT 8


def test_json_clean_nan_to_null():
    assert T.json_clean({"a": float("nan"), 1: (np.float64(2.0), np.int64(3)), "b": np.array([1.0, np.nan])}) == {
        "a": None, "1": [2.0, 3], "b": [1.0, None]}


# ------------------------------------------------------------------ FIX 4: X7/X8 notes
def test_fix4_x7_x8_notes_have_marker_footnote_and_both_budget_counts(tmp_path, small_b):
    ex = dict(EXTRA, probe_drop_seconds=None)
    assert T.main(make_inputs(tmp_path, ex, with_x=True)) == 0
    js = json.loads((tmp_path / "out" / "tables.json").read_text())
    notes = {x["id"]: x["text"] for x in js["sentences"] if x["id"].endswith("-NOTE")}
    for key, opp in (("X7-NOTE", "C6"), ("X8-NOTE", "C6x")):
        t = notes[key]
        assert T.MARKER_FOOTNOTE in t
        assert "A6-px: 43 configs over 1 free axes (tau)" in t
        assert (f"{opp}: 1680 configs" in t) if opp == "C6x" else ("C6: 3 configs" in t)
    ids_ = [x["id"] for x in js["sentences"]]
    assert ids_.index("X7-NOTE") == ids_.index([i for i in ids_ if i.startswith("X7-") and i != "X7-NOTE"][0]) + 1


def test_fix4_main_needs_the_a6px_freeze_when_approved(tmp_path, small_b):
    args = make_inputs(tmp_path, dict(EXTRA, probe_drop_seconds=None), with_x=True)
    (tmp_path / "a6px_frozen.json").unlink()
    with pytest.raises(SystemExit, match="A6-px freeze"):
        T.main(args)


# ------------------------------------------------------------------ FIX 5: D-LT-SAME needs bitwise-equal tuples
def test_fix5_same_params_but_different_tuples_fall_through_to_d_lt():
    rng = np.random.default_rng(1)
    n, idx = 6, np.random.default_rng(2).integers(0, 6, size=(50, 6))
    ta = {"A1": tuples(rng, n, 8)}
    fz = {"arms": {"A1": {"params": {"k": 1}, "free_axes": ["a"], "configs_searched_effective": 3,
                          "configs_searched_base": 3, "flags": []}}}
    same = T.descriptive(ta, {"A1": {k: v.copy() for k, v in ta["A1"].items()}}, fz, fz, idx, 6)
    assert [x["id"] for x in same["sentences"]] == ["D-LT-SAME"]
    other = {k: v.copy() for k, v in ta["A1"].items()}
    other["TP"] = other["TP"].copy()
    other["TP"][0] += 1
    diff = T.descriptive(ta, {"A1": other}, fz, fz, idx, 6)
    assert [x["id"] for x in diff["sentences"]] == ["D-LT", "D-LT"]
    assert T._tuples_equal(ta["A1"], ta["A1"]) and not T._tuples_equal(ta["A1"], other)


# ------------------------------------------------------------------ FIX 2: cli
def test_fix2_cli_refuses_while_unsealed_and_main_stays_guard_free(tmp_path):
    root = tmp_path / "proj root"
    marker = root / "results" / "test" / "read_1" / "UNSEALED"
    marker.parent.mkdir(parents=True)
    marker.write_text("x")
    assert T.cli(["--root", str(root), "--tuples-T", "x"]) == 2
    import inspect
    assert "entry_guard" not in inspect.getsource(T.main) and "require_not_unsealed" not in inspect.getsource(T.main)
    assert 'raise SystemExit(cli())' in Path(T.__file__).read_text()


def test_rs2_rejected_is_refused_and_m6_only_through_the_drop_seconds():
    with pytest.raises(ValueError, match="'approved'"):
        T.validate_extra(dict(EXTRA, a6px="rejected", probe_drop_seconds=None))
    with pytest.raises(ValueError):
        T.validate_extra(dict(EXTRA, a6px="rejected", probe_drop_seconds=41.5))
    assert T.validate_extra(dict(EXTRA))["probe_drop_seconds"] == 41.5
    assert T.validate_extra(dict(EXTRA, probe_drop_seconds=None))["a6px"] == "approved"


# ------------------------------------------------------------------ E6 S2: design 6.5 captions in tables.md
def test_e6_s2_captions_under_primary_and_sat_tables_and_footnotes_in_descriptive_block(tmp_path, small_b):
    assert T.main(make_inputs(tmp_path, EXTRA)) == 0
    md = (tmp_path / "out" / "tables.md").read_text()
    i_sat, i_desc, i_field = (md.index(h) for h in ("## S-AT table", "## Descriptive rows", "## Field-level table, freeze T"))
    prim = md[md.index("## Primary hypotheses"):i_sat]
    sat = md[i_sat:md.index("## Per-computation outcomes")]
    desc = md[i_desc:i_field]
    c1 = T.R.C1 + " " + T.C1_EXTRA
    for block in (prim, sat):
        for needle in (c1, T.GSAA_CAPTION, T.title("T", 6), T.title("L", 6)):
            assert needle in block, needle
    assert T.HOLM_CAPTION_AT in sat and T.HOLM_CAPTION_AT not in prim
    assert T.MARKER_FOOTNOTE in sat and T.MARKER_FOOTNOTE not in prim      # S3, S6 show C6; A6 vs A1 does not
    assert T.MARKER_FOOTNOTE in desc and T.GMM_FOOTNOTE in desc
    assert "D-LT" in desc


def test_e6_s2_tables_json_is_byte_identical_to_the_pre_change_code(tmp_path, small_b):
    import hashlib
    assert T.main(make_inputs(tmp_path, EXTRA)) == 0
    h6 = hashlib.sha256((tmp_path / "out" / "tables.json").read_bytes()).hexdigest()
    t9 = tmp_path / "m9"
    t9.mkdir()
    assert T.main(make_inputs(t9, dict(EXTRA, probe_drop_seconds=None), with_x=True)) == 0
    h9 = hashlib.sha256((t9 / "out" / "tables.json").read_bytes()).hexdigest()
    # hashes computed from the code as it stood before the S2 wording change
    assert h6 == "84214bded986bb94e64ee2a4a426ab96a122c6f756552919c58b0578747581cc"
    assert h9 == "be4e5747dcd37bbd3488c04fc1d707fd95b14a41b2f8b4b36df94e391ecce7e1"
