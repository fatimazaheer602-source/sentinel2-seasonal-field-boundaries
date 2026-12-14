"""The pre-registered Austrian test computations (design extension-AT-PK-design.md, Section 6).

Every post-read statement is produced here from per-chip tuple tables, through the rules and the
outcome table of Section 6.7. Nothing is left to judgement.

Layout
- pure functions on "contrast data": ``{comp_no: {"point": float, "reps": ndarray}}`` for the four
  computations of Section 6.1 (1 masked/tile, 2 unmasked/tile, 3 masked/block, 4 unmasked/block);
- ``contrast_from_boots`` / ``build_contrasts`` build that data from the per-chip tuple tables
  with the frozen helpers (``report.Boot``, ``aggregate``);
- ``analyse`` turns contrast data into outcomes and the fixed sentences;
- ``descriptive`` writes the Section 6.4 rows and sentences;
- ``main`` is a thin entry: paths in as arguments, ``tables.json`` and ``tables.md`` out.

This module reads no label and no score by itself: the entry reads only the tuple files whose
paths it is given.

Entry inputs (``main``)
- ``--tuples-T DIR`` (transfer freeze) and ``--tuples-L DIR`` (local freeze): ``<arm_file>.npz`` per
  arm, the ``report.write_tuples`` layout (``chips`` plus the tuple keys), where ``arm_file`` is
  ``select.arm_file`` (``A6-LF`` -> ``A6LF.npz``, ``C6@base`` -> ``C6_at_base.npz``).
- ``--tuples-X DIR`` (``predictions/X/``, design 2.3 step 2; required iff ``a6px`` is "approved"):
  ``A6px.npz`` = A6-px with the Austrian-selected tau (A6-px^L), ``C6x.npz`` = C6x^L and
  ``A6px_at_T.npz`` = A6-px with the French tau (A6-px^T). The design fixes the directory but not
  the file names inside it; these names are this module's choice (reported as an open point).
- ``--frozen-T`` / ``--frozen-L``: the two freeze JSON files (budget notes, ``params`` equality).
- ``--centres``: JSON ``{chip_id: [cx, cy]}``.
- ``--extra extra.json``: ONE file with exactly these keys (missing or extra keys refuse; no
  number is defaulted):

  =========================  ==============  ================================================
  key                        type            design line
  =========================  ==============  ================================================
  month_L                    str             6.7 slot <M> (month selected on Austrian val)
  a6px                       "approved"      6.3 (Decision 7 is approved; "rejected" is refused)
  probe_drop_seconds         number | null   2.6, 6.7 X-DROP; number = the worklog holds the
                                             "A6-px dropped (probe guard)" line (m = 6);
                                             null = no such line (m = 9). m = 6 only through the drop line.
  lf_country                 {"T": "French"|  6.5 item 3 (label-free caption per freeze)
                              "Austrian",
                              "L": same}
  fr_a6_read1_f1_masked      number          6.4 transfer drop (the one French number)
  at_val_a6_L_f1_masked      number          6.4 val-test drop (L only; a selection number)
  exposure                   {"within_gap_2560m": int,   6.4 exposure
                              "adjacent_0m": int}
  exclusions                 {"empty": [str], "guard_failed": [str],   6.4 exclusions, by name
                              "chip_rule": [str]}
  =========================  ==============  ================================================

  The AT test A6^T and A6^L masked F1 are computed from the tuples, not supplied.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_ROOT), str(_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

from fieldseg import aggregate as A  # noqa: E402
from fieldseg import contrasts as C  # noqa: E402
from atpk import common as K  # noqa: E402
from fieldseg import report as R  # noqa: E402

B_REPLICATES = 10000  # design 6.1; aggregate.boot_indices default
TILE_SEED = 20261201  # design 6.1; aggregate.boot_indices default
BLOCK_SEED = A.BLOCK_SEED  # 20261202, design 6.1
ALPHA = 0.05

COMPS = (1, 2, 3, 4)
COMP_NAMES = {1: "masked, tile bootstrap", 2: "unmasked, tile bootstrap",
              3: "masked, block bootstrap", 4: "unmasked, block bootstrap"}
COMP_METRIC = {1: "F1_masked", 2: "F1_unmasked", 3: "F1_masked", 4: "F1_unmasked"}
COMP_KIND = {1: "tile", 2: "tile", 3: "block", 4: "block"}
GROUPS = {"masked": (1, 3), "unmasked": (2, 4), "tile": (1, 2), "block": (3, 4)}

# Scales, best first (design 6.2, 6.3).
SCALE_PRIMARY = ("SUPPORTED", "NULL", "REVERSED")
SCALE_BASELINE = ("BEATS", "INDISTINGUISHABLE", "LOSES")
SCALE_X9 = ("IMPROVES", "INDISTINGUISHABLE", "WORSE")
SCALE_READING = ("R1", "R2", "R3", "R5", "R4")
MIDDLE = {"primary": "NULL", "baseline": "INDISTINGUISHABLE", "x9": "INDISTINGUISHABLE", "reading": "R5"}

# S-AT family, design 6.3. (id, arm a, arm b, freeze)
FAMILY = (
    ("S1", "A6", "Amean", "T"), ("S2", "Amean", "A1", "T"), ("S3", "A6", "C6", "T"),
    ("S4", "A6", "Amean", "L"), ("S5", "Amean", "A1", "L"), ("S6", "A6", "C6", "L"),
    ("S7", "A6-px", "C6", "L"), ("S8", "A6-px", "C6x", "L"), ("S9", "A6-px", "A6", "L"),
)
FREEZE_MEMBERS = {"T": {"a6_amean": "S1", "amean_a1": "S2", "a6_c6": "S3"},
                  "L": {"a6_amean": "S4", "amean_a1": "S5", "a6_c6": "S6"}}

# Fixed texts ---------------------------------------------------------------------------------
F_TEXT = {"T": "parameters frozen on French validation",
          "L": "parameters selected on Austrian validation by the French selection rules"}
A6PX_NAME = "A6-px (pixel-level Ward, designed after the French test read)"
C6_PHRASE = "C6, the CEWS-inspired re-implementation used as baseline"
C6_SHORT = "the CEWS-inspired baseline C6"
C6X_PHRASE = "C6x, the CEWS-inspired baseline with its matched extra grid step"
BOUNDARY_CLAUSE = "(the CI endpoint meets 0 at the bootstrap's resolution)"
HOLM_CAPTION_AT = ("Holm is applied separately in each of the four computations, masked and unmasked, tile and "
                   "block bootstrap. In the French read, Holm was applied to tile-bootstrap computations only, per "
                   "mask; the Austrian procedure is stricter and the two are not the same procedure.")  # design 6.3 (N6)
C1_EXTRA = ("No Austrian separability gate was run. C1 is a French validation measurement, printed for context, "
            "not as an Austrian fact.")  # design 6.5 item 1
GSAA_CAPTION = ("Austrian parcels are farmer declarations (GSAA) in an EU landscape. Like the French ones, they "
                "validate the pipeline; they do not settle the fragmented or smallholder case.")  # 6.5 item 2
C6LF_CAPTION_AT = ("C6-LF: fixed constants set before any score (σ_c 1.0, the scikit-image default; q_hi 0.90 and "
                   "σ_g 2.0, a priori; k = 1, a priori); not validated for this imagery.")  # 6.5 item 3
MARKER_FOOTNOTE = ("Markers from scikit-image h_minima (minima of depth >= h, plus every global-minimum plateau). This is "
                   "the library's behaviour; a textbook (Soille) h-minima would merge separate zero plateaus. C6 is used "
                   "exactly as frozen.")  # 6.5 item 6
MARKER_ARMS = frozenset({"C6", "C6@base", "E1", "B", "C6-LF", "C6-LF-Esp", "C6x"})
GMM_FOOTNOTE = ("GMM uses reg_covar = 1e-6, fixed before any score. Because the features are divided by sqrt(6), this "
                "variance floor is six times larger relative to the data than on raw NDVI. Measured on French validation "
                "chips (gap audit G5), two separate effects: that scaling choice, with reg_covar fixed, moved 0.4–4.2% of "
                "pixels between GMM clusters; lowering reg_covar from 1e-6 to 1e-8 moved 0.5–5.6% of pixels. Neither was "
                "measured on Austrian chips.")  # 6.5 item 7
GMM_ARMS = frozenset({"GMM", "GMM-LF"})
DESCRIPTIVE_CAPTION = "descriptive, no multiplicity correction"
TRANSFER_DROP_CAPTION = "different chips; not a paired contrast; no CI on the difference"
FR_A6_READ1_F1_MASKED = 0.2840  # design 6.4: the one French number quoted (masked, read 1)
LT_ARMS = ("A6", "A1", "Amean", "C6", "C6-LF", "A6-LF", "C6-LF-Esp", "KM", "KM-LF", "GMM", "GMM-LF", "B", "E1", "SKW")
A6_C6_SENTENCE = C.A6_C6_SENTENCE

# Section 2.6 / Appendix B: no output line may start with a French prefix or an AT ledger prefix.
FORBIDDEN_PREFIXES = ("EXTENSION", "FROZEN", "GO test-read", "PREDICTIONS test") + tuple(K.FRENCH_PREFIXES) + tuple(K.WORKLOG_AT_PREFIXES)


# ============================================================================= numbers and small helpers
def _f(x) -> str:
    x = float(x)
    return "nan" if np.isnan(x) else f"{x:.4f}"


def k_label(m: int) -> str:
    """'<100(1 - 0.05/m)>% CI' (design 6.3): 99.17% CI for m = 6, 99.44% CI for m = 9."""
    return f"{100.0 * (1.0 - ALPHA / m):.2f}% CI"


def family_size(a6px_approved: bool, probe_dropped: bool = False) -> int:
    """Design 6.3 (B1): 9 if Decision 7 approved A6-px unless the probe-guard drop line exists, else 6."""
    return 9 if (a6px_approved and not probe_dropped) else 6


def family(m: int) -> tuple:
    if m not in (6, 9):
        raise ValueError(f"family size must be 6 or 9, got {m}")
    return FAMILY[:m]


def comp_stats(point: float, reps, m: int) -> dict:
    """Section 6.1 machinery for one contrast in one computation. Percentiles over the non-NaN
    replicates ``ok``; an all-NaN contrast is 'undefined' with NaN CIs and NaN p."""
    reps = np.asarray(reps, dtype=np.float64)
    ok = reps[~np.isnan(reps)]
    nan2 = (float("nan"), float("nan"))
    if ok.size == 0:
        c95 = c975 = ck = nan2
    else:
        c95 = tuple(float(x) for x in np.percentile(ok, [2.5, 97.5], method="linear"))
        c975 = tuple(float(x) for x in np.percentile(ok, [1.25, 98.75], method="linear"))
        ck = tuple(float(x) for x in np.percentile(ok, C._holm_percentiles(m), method="linear"))
    return {"point": float(point), "ci95": c95, "ci975": c975, "ciK": ck,
            "p_raw": A.boot_p(reps), "undefined": bool(ok.size == 0), "n_ok": int(ok.size)}


def _excludes(ci) -> bool:
    return bool(ci[0] > 0 or ci[1] < 0)


def aggregate_outcomes(per_comp: dict, scale: tuple) -> dict:
    """Section 6.1 aggregation. ``scale`` is ordered best first; 'least favourable' is the worst."""
    def worst(cs):
        return max((per_comp[c] for c in cs), key=scale.index)
    declared = worst(COMPS)
    out = {"per_comp": dict(per_comp), "declared": declared,
           "masked": worst(GROUPS["masked"]), "unmasked": worst(GROUPS["unmasked"]),
           "tile": worst(GROUPS["tile"]), "block": worst(GROUPS["block"])}
    out["quoted"] = min(c for c in COMPS if per_comp[c] == declared)
    out["q_mask"] = out["masked"] != out["unmasked"]
    out["q_boot"] = out["tile"] != out["block"]
    return out


def qualifier_sentences(agg: dict) -> list[str]:
    """Q-MASK and Q-BOOT (design 6.1), capitalised and closed with a full stop."""
    q = []
    if agg["q_mask"]:
        q.append(f"This outcome depends on the evaluation mask (masked: {agg['masked']}; unmasked: {agg['unmasked']}).")
    if agg["q_boot"]:
        q.append(f"This outcome depends on the bootstrap (tile: {agg['tile']}; block: {agg['block']}).")
    return q


def undefined_notes(comps) -> list[str]:
    return [f"computation {COMP_NAMES[c]} undefined: every replicate was NaN." for c in sorted(set(comps))]


def _finish(core: str, agg: dict | None, undefined=()) -> str:
    parts = [core] + (qualifier_sentences(agg) if agg else []) + undefined_notes(undefined)
    return " ".join(parts)


def _boundary(ci, decided_excludes: bool) -> str:
    """Fixed clause when a printed CI's relation to 0 disagrees with the Holm decision (design 6.1)."""
    if any(np.isnan(ci)):
        return ""
    return " " + BOUNDARY_CLAUSE if _excludes(ci) != decided_excludes else ""


# ============================================================================= building contrast data
def tile_boot(table: dict, idx) -> "R.Boot":
    return R.Boot(table, idx)


def contrast_from_boots(tile_a, tile_b, block_a, block_b) -> dict:
    """{comp: {point, reps}} for Delta = metric(a) - metric(b); tile Boots for 1-2, block Boots for 3-4."""
    out = {}
    for c in COMPS:
        a, b = (tile_a, tile_b) if COMP_KIND[c] == "tile" else (block_a, block_b)
        mt = COMP_METRIC[c]
        out[c] = {"point": float(A.pooled(a.t, mt) - A.pooled(b.t, mt)), "reps": a.rep(mt) - b.rep(mt)}
    return out


def build_boots(tables: dict, idx, clusters, cidx, block_arms=None) -> dict:
    """{arm: (tile Boot, block Boot or None)}; block Boots only for ``block_arms`` (default all)."""
    out = {}
    for arm, tab in tables.items():
        tb = R.Boot(tab, idx)
        bb = R.Boot(A.cluster_table(tab, clusters), cidx) if (block_arms is None or arm in block_arms) else None
        out[arm] = (tb, bb)
    return out


def build_contrasts(boots_T: dict, boots_L: dict, m: int) -> dict:
    """Contrast data for H-T, H-L and the S-AT family members of size ``m``."""
    def cd(bs_a, a, bs_b, b):
        return contrast_from_boots(bs_a[a][0], bs_b[b][0], bs_a[a][1], bs_b[b][1])
    out = {"H-T": cd(boots_T, "A6", boots_T, "A1"), "H-L": cd(boots_L, "A6", boots_L, "A1")}
    for sid, a, b, f in family(m):
        bs = boots_T if f == "T" else boots_L
        out[sid] = cd(bs, a, bs, b)
    return out


# ============================================================================= the analysis
def _m_text(freeze: str, month_L: str) -> str:
    if freeze == "T":
        return "the single month selected on French validation (July)"
    return f"the single month selected on Austrian validation ({month_L})"


def primary_outcome(st: dict) -> str:
    """Section 6.2 per computation, on the 97.5% CI. Undefined: the middle value (NULL)."""
    if st["undefined"]:
        return "NULL"
    lo, hi = st["ci975"]
    return "SUPPORTED" if lo > 0 else ("REVERSED" if hi < 0 else "NULL")


def primary_sentence(freeze: str, agg: dict, stats: dict, n: int, month_L: str) -> tuple[str, str]:
    q = agg["quoted"]
    s = stats[q]
    x, (a, b) = _f(s["point"]), (_f(s["ci975"][0]), _f(s["ci975"][1]))
    F, M, c = F_TEXT[freeze], _m_text(freeze, month_L), COMP_NAMES[q]
    tail = f"ΔF1 = {x}, 97.5% CI [{a}, {b}]"
    d = agg["declared"]
    if d == "SUPPORTED":
        core = f"On Austrian test chips, with {F}, six NDVI dates delineated fields better than {M}: {tail} ({c}, n = {n} chips)."
    elif d == "NULL":
        core = (f"On Austrian test chips, with {F}, six monthly NDVI composites did not measurably improve "
                f"delineation over {M} ({tail}; {c}, n = {n} chips).")
    else:
        core = (f"On Austrian test chips, with {F}, {M} delineated fields better than six monthly NDVI composites "
                f"({tail}; {c}, n = {n} chips).")
    sid = f"P-{freeze}-{d[0]}"  # S, N, R
    return sid, core


def _excl_dir(adj_p: float, point: float) -> int:
    if not (adj_p < ALPHA):
        return 0
    return 1 if point > 0 else (-1 if point < 0 else 0)


def reading_row(dir_a6_amean: int, dir_amean_a1: int, primary_declared: str) -> str:
    """Section 6.3 reading table for one computation. R4 is checked first (B5.5)."""
    if primary_declared in ("NULL", "REVERSED") and dir_a6_amean == 0 and dir_amean_a1 == 0:
        return "R4"
    if dir_a6_amean > 0 and dir_amean_a1 > 0:
        return "R1"
    if dir_a6_amean > 0 and dir_amean_a1 == 0:
        return "R2"
    if dir_amean_a1 > 0 and dir_a6_amean == 0:
        return "R3"
    return "R5"


def baseline_outcome(direction: int, undefined: bool) -> str:
    if undefined:
        return MIDDLE["baseline"]
    return "BEATS" if direction > 0 else ("LOSES" if direction < 0 else "INDISTINGUISHABLE")


def x9_outcome(direction: int, undefined: bool) -> str:
    if undefined:
        return MIDDLE["x9"]
    return "IMPROVES" if direction > 0 else ("WORSE" if direction < 0 else "INDISTINGUISHABLE")


def _reading_sentence(freeze, agg, stats_a, stats_b, adj_a, adj_b, m, n) -> tuple[str, str]:
    q = agg["quoted"]
    sa, sb = stats_a[q], stats_b[q]
    K = k_label(m)
    slots = (f"A6 − Amean ΔF1 = {_f(sa['point'])} [{_f(sa['ciK'][0])}, {_f(sa['ciK'][1])}]; "
             f"Amean − A1 ΔF1 = {_f(sb['point'])} [{_f(sb['ciK'][0])}, {_f(sb['ciK'][1])}]; "
             f"{K}s, {COMP_NAMES[q]}; Holm over {m} contrasts")
    # boundary clause: either printed K CI disagreeing with its Holm decision
    bd = ""
    if (not sa["undefined"] and _boundary(sa["ciK"], bool(adj_a[q] < ALPHA))) or \
       (not sb["undefined"] and _boundary(sb["ciK"], bool(adj_b[q] < ALPHA))):
        bd = " " + BOUNDARY_CLAUSE
    F = F_TEXT[freeze]
    row = agg["declared"]
    lead = {"R1": "temporal trajectory information helps beyond averaging",
            "R2": "not resolved; A6 beats the average of the six months, and the average against one month is indistinguishable",
            "R3": "consistent with noise averaging (Waldner's consensus effect); trajectory information was not shown",
            "R5": f"not resolved at n = {n}",
            "R4": "no temporal gain was detected at 10 m for this track; this is absence of evidence, not evidence of equality"}[row]
    return f"RD-{freeze}-{row[1]}", f"Reading for {F}: {lead} ({slots}){bd}."


def _baseline_sentences(sid_prefix, freeze_text, subject, opp_phrase, opp_short, agg, stats, adj, m, *, kind):
    """B-x / X7 / X8 (kind='B') and X9 (kind='X9'); returns (id, core)."""
    d = agg["declared"]
    q = agg["quoted"]
    s = stats[q]
    K = k_label(m)
    if d in ("BEATS", "IMPROVES"):
        s1, s2 = stats[1], stats[2]
        pmax = max(adj[c] for c in COMPS)
        bd = ""
        if (_boundary(s1["ci95"], True) or _boundary(s2["ci95"], True)):
            bd = " " + BOUNDARY_CLAUSE
        stat = (f"masked ΔF1 = {_f(s1['point'])} [{_f(s1['ci95'][0])}, {_f(s1['ci95'][1])}]; "
                f"unmasked {_f(s2['point'])} [{_f(s2['ci95'][0])}, {_f(s2['ci95'][1])}]; 95% tile-bootstrap CIs")
        if kind == "B":
            return f"{sid_prefix}-BEATS", (f"On Austrian test chips, with {freeze_text}, {subject} delineated fields better "
                                           f"than {opp_phrase}, in all four computations after Holm correction over {m} "
                                           f"contrasts ({stat}; adjusted p ≤ {_f(pmax)}){bd}.")
        return f"{sid_prefix}-IMP", (f"On Austrian test chips, {A6PX_NAME} delineated fields better than A6 with parameters "
                                     f"selected on Austrian validation, in all four computations after Holm correction over "
                                     f"{m} contrasts ({stat}){bd}.")
    if d == "INDISTINGUISHABLE":
        bd = _boundary(s["ciK"], False) if not s["undefined"] else ""
        stat = f"{COMP_NAMES[q]}: ΔF1 = {_f(s['point'])}, {K} [{_f(s['ciK'][0])}, {_f(s['ciK'][1])}]; adjusted p = {_f(adj[q])}"
        if kind == "B":
            return f"{sid_prefix}-IND", (f"On Austrian test chips, with {freeze_text}, {subject} and {opp_short} were not "
                                         f"distinguishable after Holm correction over {m} contrasts ({stat}){bd}. "
                                         f"This does not mean they are equal.")
        return f"{sid_prefix}-IND", (f"On Austrian test chips, A6-px and A6 (parameters selected on Austrian validation) were "
                                     f"not distinguishable after Holm correction over {m} contrasts ({stat}){bd}. "
                                     f"This does not mean they are equal.")
    # LOSES / WORSE
    bd = _boundary(s["ci95"], True)
    stat = f"{COMP_NAMES[q]}: ΔF1 = {_f(s['point'])}, 95% CI [{_f(s['ci95'][0])}, {_f(s['ci95'][1])}]; adjusted p = {_f(adj[q])}"
    if kind == "B":
        return f"{sid_prefix}-LOSES", (f"On Austrian test chips, with {freeze_text}, {opp_short} outperformed the designated "
                                       f"method {subject} ({stat}){bd}.")
    return f"{sid_prefix}-WORSE", (f"On Austrian test chips, A6 with parameters selected on Austrian validation delineated "
                                   f"fields better than A6-px ({stat}){bd}.")


def marker_footnote_needed(arms) -> bool:
    return bool(MARKER_ARMS & set(arms))


def b_note_sentence(freeze: str, budget_note_text: str) -> str:
    """B-x-NOTE: the design-work sentence, the budget note (without a duplicate of that sentence),
    the CEWS sentence and the marker footnote."""
    bn = budget_note_text.replace(A6_C6_SENTENCE, "").strip()
    parts = [A6_C6_SENTENCE]
    if bn:
        parts.append(bn)
    parts += ["C6 is a re-implementation inspired by CEWS, not CEWS itself.", MARKER_FOOTNOTE]
    return " ".join(parts)


def x_note_sentence(key: str, budget_note_text: str) -> str:
    """X7-NOTE / X8-NOTE (design 7.2, 6.5 item 6): the budget note naming the configuration counts of A6-px and of the
    opponent, the CEWS sentence, and the marker footnote (C6 and C6x both use the h-minima markers)."""
    opp = "C6x" if key == "X8" else "C6"
    parts = [budget_note_text.strip(), f"{opp} is a re-implementation inspired by CEWS, not CEWS itself.", MARKER_FOOTNOTE]
    return " ".join(p for p in parts if p)


def analyse(cdata: dict, *, m: int, n: int, month_L: str, budget_notes: dict | None = None) -> dict:
    """All declared outcomes and the fixed sentences of Section 6.7 for the declared items.

    ``cdata``: {"H-T", "H-L", "S1".."S<m>"} each {comp: {point, reps}}.
    ``budget_notes``: optional {"T": text, "L": text} for B-x-NOTE (contrasts.budget_note of A6, C6) and, for m = 9,
    {"X7": text, "X8": text} (contrasts.budget_note of A6-px against C6 and against C6x: the 7.2 budget note).
    """
    fam = family(m)
    need = ["H-T", "H-L"] + [f[0] for f in fam]
    missing = [k for k in need if k not in cdata]
    if missing:
        raise KeyError(f"contrast data missing: {missing}")
    stats = {k: {c: comp_stats(cdata[k][c]["point"], cdata[k][c]["reps"], m) for c in COMPS} for k in need}
    # Holm, in each computation separately over the m raw p (an undefined p stays NaN; m counts it)
    adj = {sid: {} for sid, *_ in fam}
    for c in COMPS:
        a = A.holm([stats[sid][c]["p_raw"] for sid, *_ in fam])
        for (sid, *_), v in zip(fam, a):
            adj[sid][c] = float(v)
    direction = {sid: {c: _excl_dir(adj[sid][c], stats[sid][c]["point"]) for c in COMPS} for sid, *_ in fam}

    out: dict = {"m": m, "n": n, "stats": stats, "adj_p": adj, "direction": direction, "items": {}}
    sents: list[dict] = []

    def add(sid, text, group):
        sents.append({"id": sid, "text": text, "group": group})

    # primaries ---------------------------------------------------------------------------------
    prim = {}
    for f in ("T", "L"):
        st = stats[f"H-{f}"]
        agg = aggregate_outcomes({c: primary_outcome(st[c]) for c in COMPS}, SCALE_PRIMARY)
        und = [c for c in COMPS if st[c]["undefined"]]
        sid, core = primary_sentence(f, agg, st, n, month_L)
        prim[f] = agg
        out["items"][f"H-{f}"] = agg
        add(sid, _finish(core, agg, und), f"P-{f}")
    # baseline (A6 - C6) ------------------------------------------------------------------------
    bsent = {}
    for f in ("T", "L"):
        sid = FREEZE_MEMBERS[f]["a6_c6"]
        agg = aggregate_outcomes({c: baseline_outcome(direction[sid][c], stats[sid][c]["undefined"]) for c in COMPS},
                                 SCALE_BASELINE)
        und = [c for c in COMPS if stats[sid][c]["undefined"]]
        bid, core = _baseline_sentences(f"B-{f}", F_TEXT[f], "A6", C6_PHRASE, C6_SHORT, agg, stats[sid], adj[sid], m, kind="B")
        out["items"][f"B-{f}"] = agg
        add(bid, _finish(core, agg, und), f"B-{f}")
        if budget_notes and f in budget_notes:
            add(f"B-{f}-NOTE", b_note_sentence(f, budget_notes[f]), f"B-{f}")
        bsent[f] = bid
    # reading ------------------------------------------------------------------------------------
    for f in ("T", "L"):
        s1, s2 = FREEZE_MEMBERS[f]["a6_amean"], FREEZE_MEMBERS[f]["amean_a1"]
        per = {}
        for c in COMPS:
            if stats[s1][c]["undefined"] or stats[s2][c]["undefined"]:
                per[c] = MIDDLE["reading"]
            else:
                per[c] = reading_row(direction[s1][c], direction[s2][c], prim[f]["declared"])
        agg = aggregate_outcomes(per, SCALE_READING)
        und = [c for c in COMPS if stats[s1][c]["undefined"] or stats[s2][c]["undefined"]]
        rid, core = _reading_sentence(f, agg, stats[s1], stats[s2], adj[s1], adj[s2], m, n)
        text = _finish(core, agg, und)
        out["items"][f"RD-{f}"] = agg
        add(rid, text, f"RD-{f}")
        if agg["declared"] == "R4" and prim[f]["declared"] == "REVERSED":
            pid = f"H-{f}"
            sid_p, core_p = primary_sentence(f, prim[f], stats[pid], n, month_L)
            und_p = [c for c in COMPS if stats[pid][c]["undefined"]]
            add(sid_p, _finish(core_p, prim[f], und_p), f"RD-{f}")
    # A6-px items (m = 9 only) ------------------------------------------------------------------
    if m == 9:
        xb = {}
        for key, sid, opp_phrase, opp_short in (("X7", "S7", C6_PHRASE, C6_SHORT), ("X8", "S8", C6X_PHRASE, C6X_PHRASE)):
            agg = aggregate_outcomes({c: baseline_outcome(direction[sid][c], stats[sid][c]["undefined"]) for c in COMPS},
                                     SCALE_BASELINE)
            und = [c for c in COMPS if stats[sid][c]["undefined"]]
            bid, core = _baseline_sentences(key, F_TEXT["L"], A6PX_NAME, opp_phrase, opp_short, agg, stats[sid], adj[sid], m,
                                            kind="B")
            out["items"][key] = agg
            xb[key] = agg["declared"]
            add(bid, _finish(core, agg, und), key)
            if budget_notes and key in budget_notes:
                add(f"{key}-NOTE", x_note_sentence(key, budget_notes[key]), key)
        if xb["X7"] == "BEATS" and xb["X8"] == "BEATS":
            add("X78-BEATS", "A6-px beat both baselines on Austrian test chips. A6-px is a variant designed after the "
                "French test read showed C6 ahead on masked F1; this Austrian read is its first test.", "X78")
        sid = "S9"
        agg = aggregate_outcomes({c: x9_outcome(direction[sid][c], stats[sid][c]["undefined"]) for c in COMPS}, SCALE_X9)
        und = [c for c in COMPS if stats[sid][c]["undefined"]]
        bid, core = _baseline_sentences("X9", F_TEXT["L"], "A6-px", "A6", "A6", agg, stats[sid], adj[sid], m, kind="X9")
        out["items"]["X9"] = agg
        add(bid, _finish(core, agg, und), "X9")
    out["sentences"] = sents
    return out


# ============================================================================= descriptive rows (6.4)
def lt_sentences(arm: str, same_params: bool, rows: dict | None) -> list[dict]:
    """D-LT / D-LT-SAME for X^L - X^T. ``rows``: {1: [point, lo, hi], 2: [...]} 95% paired CI."""
    if same_params:
        return [{"id": "D-LT-SAME", "arm": arm, "caption": DESCRIPTIVE_CAPTION,
                 "text": f"{arm}: same parameters selected on both sides; identical predictions."}]
    out = []
    for c in (1, 2):
        p, lo, hi = rows[c]
        out.append({"id": "D-LT", "arm": arm, "comp": c, "caption": DESCRIPTIVE_CAPTION,
                    "text": f"Local re-selection on Austrian validation changed F1({arm}) by {_f(p)} [{_f(lo)}, {_f(hi)}] "
                            f"(95% paired CI, descriptive; {COMP_NAMES[c]})."})
    return out


def px_sentences(kind: str, rows: dict) -> list[dict]:
    """D-PX-T (A6-px^T - A6^T) and D-PX-LT (A6-px^L - A6-px^T), computations 1 and 2."""
    lead = {"D-PX-T": "A6-px with parameters frozen on French validation minus A6 with parameters frozen on French validation",
            "D-PX-LT": "A6-px with parameters selected on Austrian validation minus A6-px with parameters frozen on French validation"}[kind]
    out = []
    for c in (1, 2):
        p, lo, hi = rows[c]
        out.append({"id": kind, "comp": c, "caption": DESCRIPTIVE_CAPTION,
                    "text": f"{lead} was {_f(p)} [{_f(lo)}, {_f(hi)}] (95% paired CI, descriptive, no multiplicity "
                            f"correction; {COMP_NAMES[c]})."})
    return out


def x_drop_sentence(seconds_per_chip: float) -> str:
    return (f"A6-px was dropped before any score existed, by the pre-registered probe-time guard "
            f"({seconds_per_chip:g} s per chip > 30 s); it was not tested.")


def transfer_drop_text(at_a6_t_f1_masked: float, fr_a6_f1_masked: float = FR_A6_READ1_F1_MASKED) -> str:
    return (f"Transfer drop: French test A6 F1 {_f(fr_a6_f1_masked)} (masked, read 1) beside Austrian test A6^T "
            f"{_f(at_a6_t_f1_masked)} ({TRANSFER_DROP_CAPTION}).")


def val_test_drop_text(at_val_a6_l: float, at_test_a6_l: float) -> str:
    """Local freeze only; there is no T row (design 2.1, 6.4). The validation figure is a selection number."""
    return (f"Val–test drop (local freeze only): Austrian validation A6^L F1 {_f(at_val_a6_l)} (selection number) beside "
            f"Austrian test A6^L {_f(at_test_a6_l)}.")


def exposure_text(n_within_gap: int, n_adjacent_0m: int) -> str:
    return (f"Exposure: {n_within_gap} Austrian test chips lie within 2,560 m (gap) of an Austrian validation chip; "
            f"{n_adjacent_0m} at 0 m.")


def exclusions_text(empty, guard_failed, chip_rule) -> str:
    def j(x):
        return ", ".join(sorted(x)) if x else "none"
    return f"Exclusions: empty: {j(empty)}; guard-failed: {j(guard_failed)}; chip rule: {j(chip_rule)}."


# ============================================================================= captions (6.5)
def title(freeze: str, n: int) -> str:
    base = f"Austria test split ({n} chips): results of the single Austrian read; "
    return base + ("transfer (parameters frozen on French validation)" if freeze == "T"
                   else "local (parameters selected on Austrian validation)")


def lf_caption(freeze: str, arm: str, country: str) -> str:
    if country not in ("French", "Austrian"):
        raise ValueError(f"label-free country must be French or Austrian, got {country!r}")
    return f"{arm}: {R.LF_CAPTION} Label-free selection in this freeze ran on {country} validation images."


def captions(freeze: str, n: int, arms_shown, *, s_at: bool = False, lf_country: dict | None = None) -> list[str]:
    arms = set(arms_shown)
    out = [R.C1 + " " + C1_EXTRA, GSAA_CAPTION]
    for a in sorted(x for x in arms if x.endswith("-LF") or x == "C6-LF-Esp"):
        if a == "C6-LF":
            out.append(C6LF_CAPTION_AT)
        else:
            if not lf_country or freeze not in lf_country:
                raise ValueError(f"lf_country[{freeze!r}] is required to caption {a}")
            out.append(lf_caption(freeze, a, lf_country[freeze]))
    out.append(title(freeze, n))
    if s_at:
        out.append(HOLM_CAPTION_AT)
    if marker_footnote_needed(arms):
        out.append(MARKER_FOOTNOTE)
    if GMM_ARMS & arms:
        out.append(GMM_FOOTNOTE)
    return out


def assert_no_forbidden_prefix(lines) -> None:
    for ln in lines:
        for p in FORBIDDEN_PREFIXES:
            if str(ln).startswith(p):
                raise ValueError(f"output line starts with forbidden prefix {p!r}: {ln[:60]!r}")


# ============================================================================= print order (6.7)
FIRST_SCREEN_ORDER = ("P-T", "P-L", "B-T", "B-L", "RD-T", "RD-L", "X7", "X8", "X78", "X9", "X-DROP")


def first_screen(sentences: list[dict]) -> list[dict]:
    """P-T, P-L; B-T and B-L adjacent with their notes; RD-T, RD-L; X items. Stable inside a group."""
    rank = {g: i for i, g in enumerate(FIRST_SCREEN_ORDER)}
    return sorted(sentences, key=lambda s: rank.get(s["group"], len(rank)))


# ============================================================================= entry
def _arm_file(arm: str) -> str:
    from fieldseg import select as S
    return S.arm_file(arm)


def read_tuple_dir(d: Path, arms) -> tuple[dict, list]:
    """{arm: table} and the chip id list from ``<d>/<arm_file>.npz`` (report.write_tuples layout)."""
    tabs, chips = {}, None
    for a in arms:
        p = Path(d) / f"{_arm_file(a)}.npz"
        if not p.exists():
            continue
        with np.load(p) as z:
            ids = [str(c) for c in z["chips"]]
            if chips is None:
                chips = ids
            elif ids != chips:
                raise ValueError(f"{p}: chip order differs from the other arms")
            tabs[a] = {k: z[k] for k in z.files if k != "chips"}
    return tabs, chips


def _lfl_caption(frozen: dict, a: str, b: str) -> str:
    """Section 6.4 captions of the 'what the labels bought' rows (names and flags only)."""
    from fieldseg import select as S
    lf = S.LF_OF
    if a in lf and b == lf[a]:
        return "includes the label-triggered extension" + (" and the label-selected a" if a in ("KM", "GMM") else "")
    if a.endswith("@base") and lf.get(a[:-5]) == b:
        cap = "like-for-like: both sides searched the same configurations, one with labels and one without"
        flags = frozen.get("arms", {}).get(a, {}).get("flags", [])
        if isinstance(flags, list) and any(str(x).startswith("choice unchanged") for x in flags):
            cap += "; choice unchanged by the extension"
        return cap
    return ""


def _params_equal(fa: dict, fb: dict, arm: str) -> bool:
    ea, eb = fa["arms"].get(arm), fb["arms"].get(arm)
    return json.dumps(ea["params"], sort_keys=True) == json.dumps(eb["params"], sort_keys=True)


def _tuples_equal(ta: dict, tb: dict) -> bool:
    """Bitwise equality of two per-chip tuple tables (same keys, same shapes, same bytes; NaN equals NaN)."""
    if set(ta) != set(tb):
        return False
    for k in ta:
        a, b = np.asarray(ta[k]), np.asarray(tb[k])
        if a.shape != b.shape or a.dtype != b.dtype or a.tobytes() != b.tobytes():
            return False
    return True


def descriptive(tabs_T: dict, tabs_L: dict, frozen_T: dict, frozen_L: dict, idx, m: int) -> dict:
    """Section 6.4 rows from tile bootstrap (computations 1 and 2)."""
    out = {"per_freeze": {}, "lt": [], "px": [], "sentences": []}
    for f, tabs, fz in (("T", tabs_T, frozen_T), ("L", tabs_L, frozen_L)):
        pairs = C.descriptive_pairs(set(tabs))
        rows = C.descriptive_rows(tabs, idx, pairs)
        for r in rows:
            r["budget_note"] = C.budget_note(fz, r["a"], r["b"])
            r["caption"] = DESCRIPTIVE_CAPTION
            r["row_caption"] = _lfl_caption(fz, r["a"], r["b"])
            if (r["a"], r["b"]) in (("A6", "FG"), ("A6", "FS")):
                kind = "regular grid" if r["b"] == "FG" else "unmerged SLIC"
                r["floor_wording"] = [f"A6 did not beat a {kind} floor with the same segment count ({mode})."
                                      for mode in ("masked", "unmasked") if r[mode]["lo"] <= 0]
        out["per_freeze"][f] = rows
    for x in LT_ARMS:
        if x in tabs_T and x in tabs_L and x in frozen_T["arms"] and x in frozen_L["arms"]:
            if _params_equal(frozen_T, frozen_L, x) and _tuples_equal(tabs_T[x], tabs_L[x]):
                out["sentences"] += lt_sentences(x, True, None)
            else:
                r = C.descriptive_rows({"L": tabs_L[x], "T": tabs_T[x]}, idx, [("L", "T")])[0]
                rows = {1: [r["masked"]["point"], r["masked"]["lo"], r["masked"]["hi"]],
                        2: [r["unmasked"]["point"], r["unmasked"]["lo"], r["unmasked"]["hi"]]}
                out["lt"].append({"arm": x, **r})
                out["sentences"] += lt_sentences(x, False, rows)
            if x.endswith("-LF") or x == "C6-LF-Esp":
                for sd in out["sentences"]:
                    if sd.get("arm") == x:
                        sd["row_caption"] = "what label-free re-selection on Austrian images bought"
    if m == 9:
        for kind, (a, b) in (("D-PX-T", (("T", "A6-px"), ("T", "A6"))), ("D-PX-LT", (("L", "A6-px"), ("T", "A6-px")))):
            ta = (tabs_T if a[0] == "T" else tabs_L)[a[1]]
            tb = (tabs_T if b[0] == "T" else tabs_L)[b[1]]
            r = C.descriptive_rows({"a": ta, "b": tb}, idx, [("a", "b")])[0]
            rows = {1: [r["masked"]["point"], r["masked"]["lo"], r["masked"]["hi"]],
                    2: [r["unmasked"]["point"], r["unmasked"]["lo"], r["unmasked"]["hi"]]}
            out["px"].append({"id": kind, **r})
            out["sentences"] += px_sentences(kind, rows)
    return out


def run(tabs_T: dict, tabs_L: dict, ids: list, centres: dict, frozen_T: dict, frozen_L: dict, *, month_L: str,
        a6px_approved: bool, probe_dropped: bool = False, probe_seconds: float | None = None,
        B: int = B_REPLICATES, frozen_X: dict | None = None) -> dict:
    """Everything of Section 6 from per-chip tuple tables (sorted scored AT test ids ``ids``)."""
    ids = list(ids)
    if ids != sorted(ids):
        raise ValueError("chip ids must be sorted")
    n = len(ids)
    m = family_size(a6px_approved, probe_dropped)
    idx = A.boot_indices(n, B=B, seed=TILE_SEED)
    clusters = A.block_clusters(ids, [centres[i][0] for i in ids], [centres[i][1] for i in ids])
    cidx = A.block_indices(len(clusters), B=B, seed=BLOCK_SEED)
    need = {"A6", "A1", "Amean", "C6", "A6-px", "C6x"}
    boots_T = build_boots({a: t for a, t in tabs_T.items() if a in need}, idx, clusters, cidx)
    boots_L = build_boots({a: t for a, t in tabs_L.items() if a in need}, idx, clusters, cidx)
    cdata = build_contrasts(boots_T, boots_L, m)
    notes = {"T": C.budget_note(frozen_T, "A6", "C6"), "L": C.budget_note(frozen_L, "A6", "C6")}
    if m == 9 and frozen_X is not None:  # ``main`` always passes it; the rehearsal (at_read) runs without X notes
        if not {"A6-px", "C6x"} <= set(frozen_X.get("arms", {})):
            raise ValueError("the A6-px freeze must hold the arms A6-px and C6x (X7/X8 budget notes)")
        comb = {"arms": {**frozen_L["arms"], **frozen_X["arms"]}}
        notes["X7"] = C.budget_note(comb, "A6-px", "C6")
        notes["X8"] = C.budget_note(comb, "A6-px", "C6x")
    res = analyse(cdata, m=m, n=n, month_L=month_L, budget_notes=notes)
    desc = descriptive(tabs_T, tabs_L, frozen_T, frozen_L, idx, m)
    res["descriptive"] = desc
    if m == 6 and a6px_approved and probe_dropped and probe_seconds is not None:
        res["sentences"].append({"id": "X-DROP", "text": x_drop_sentence(probe_seconds), "group": "X-DROP"})
    res["n_clusters"] = len(clusters)
    res["largest_cluster"] = max(len(c) for c in clusters)
    res["sentences"] = first_screen(res["sentences"]) + [dict(s, group="descriptive") for s in desc["sentences"]]
    assert_no_forbidden_prefix([s["text"] for s in res["sentences"]])
    return res


EXTRA_KEYS = ("month_L", "a6px", "probe_drop_seconds", "lf_country", "fr_a6_read1_f1_masked",
              "at_val_a6_L_f1_masked", "exposure", "exclusions")


def validate_extra(x) -> dict:
    """Exact-key validation of extra.json (schema in the module docstring). Refuses, never defaults."""
    if not isinstance(x, dict):
        raise ValueError("extra.json must be a JSON object")
    missing, extra = sorted(set(EXTRA_KEYS) - set(x)), sorted(set(x) - set(EXTRA_KEYS))
    if missing or extra:
        raise ValueError(f"extra.json keys: missing {missing}, unexpected {extra}")

    def num(k):
        v = x[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v:
            raise ValueError(f"extra.json: {k} must be a number")

    if not isinstance(x["month_L"], str) or not x["month_L"].strip():
        raise ValueError("extra.json: month_L must be a non-empty string")
    if x["a6px"] != "approved":
        raise ValueError("extra.json: a6px must be 'approved' (Decision 7 is approved; m = 6 only through the "
                         "probe-guard drop line, i.e. probe_drop_seconds)")
    if x["probe_drop_seconds"] is not None:
        num("probe_drop_seconds")
    lc = x["lf_country"]
    if not (isinstance(lc, dict) and set(lc) == {"T", "L"} and all(v in ("French", "Austrian") for v in lc.values())):
        raise ValueError("extra.json: lf_country must be {'T': 'French'|'Austrian', 'L': 'French'|'Austrian'}")
    num("fr_a6_read1_f1_masked")
    num("at_val_a6_L_f1_masked")
    ex = x["exposure"]
    if not (isinstance(ex, dict) and set(ex) == {"within_gap_2560m", "adjacent_0m"}
            and all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in ex.values())):
        raise ValueError("extra.json: exposure must be {'within_gap_2560m': int, 'adjacent_0m': int}")
    xc = x["exclusions"]
    if not (isinstance(xc, dict) and set(xc) == {"empty", "guard_failed", "chip_rule"}
            and all(isinstance(v, list) and all(isinstance(i, str) for i in v) for v in xc.values())):
        raise ValueError("extra.json: exclusions must be {'empty': [..], 'guard_failed': [..], 'chip_rule': [..]} of ids")
    return x


def extra_rows(extra: dict, tabs_T: dict, tabs_L: dict) -> list[dict]:
    """Transfer drop, val-test drop, exposure and exclusions (design 6.4)."""
    return [
        {"id": "D-TRANSFER", "text": transfer_drop_text(A.pooled(tabs_T["A6"], "F1_masked"), extra["fr_a6_read1_f1_masked"])},
        {"id": "D-VALTEST", "text": val_test_drop_text(extra["at_val_a6_L_f1_masked"], A.pooled(tabs_L["A6"], "F1_masked"))},
        {"id": "D-EXPOSURE", "text": exposure_text(extra["exposure"]["within_gap_2560m"], extra["exposure"]["adjacent_0m"])},
        {"id": "D-EXCLUSIONS", "text": exclusions_text(extra["exclusions"]["empty"], extra["exclusions"]["guard_failed"],
                                                       extra["exclusions"]["chip_rule"])},
    ]


def _ci(ci) -> str:
    return f"[{_f(ci[0])}, {_f(ci[1])}]"


def _decision(direction: int, undefined: bool) -> str:
    if undefined:
        return "undefined"
    return {1: "first arm better", -1: "second arm better", 0: "not distinguished"}[direction]


def _table_captions(n: int, arms, holm: bool) -> list[str]:
    """Design 6.5 items 1, 2, 4, 5, 6 under a table that mixes both freezes (so both titles)."""
    out = [R.C1 + " " + C1_EXTRA, GSAA_CAPTION, title("T", n), title("L", n)]
    if holm:
        out.append(HOLM_CAPTION_AT)
    if marker_footnote_needed(set(arms)):
        out.append(MARKER_FOOTNOTE)
    return out


def render_sat_tables(res: dict, n: int | None = None) -> list[str]:
    """Markdown lines of the tables of design 6.2 and 6.3, every number from ``res`` (``analyse`` output):

    1. per primary (H-T, H-L) and computation: Δ, 97.5% CI, 95% CI beside it, the per-computation verdict;
    2. the S-AT table: per contrast and computation Δ, 95% CI, the 1 - 0.05/m CI, raw p, Holm-adjusted p, decision,
       with the N6 caption directly under it;
    3. the per-computation outcome of every declared item (primaries, baselines, the four reading rows, X items).
    """
    m, stats, adj, direction, items = res["m"], res["stats"], res["adj_p"], res["direction"], res["items"]
    kl = k_label(m)
    out = ["## Primary hypotheses: 97.5% CI with the 95% CI beside it (design 6.2)", "",
           "| freeze | computation | ΔF1 | 97.5% CI | 95% CI | verdict |", "|---|---|---|---|---|---|"]
    for f in ("T", "L"):
        st = stats[f"H-{f}"]
        for c in COMPS:
            s = st[c]
            out.append(f"| {f} | {COMP_NAMES[c]} | {_f(s['point'])} | {_ci(s['ci975'])} | {_ci(s['ci95'])} | "
                       f"{items[f'H-{f}']['per_comp'][c]} |")
    if n is not None:
        out += [""] + [f"> {c}" for c in _table_captions(n, {"A6", "A1"}, False)]
    out += ["", f"## S-AT table (Holm over {m} contrasts, in each computation)", "",
            f"| id | contrast | computation | ΔF1 | 95% CI | {kl} | raw p | Holm-adjusted p | decision |",
            "|---|---|---|---|---|---|---|---|---|"]
    for sid, a, b, f in family(m):
        for c in COMPS:
            s = stats[sid][c]
            out.append(f"| {sid} | {a} − {b} ({f}) | {COMP_NAMES[c]} | {_f(s['point'])} | {_ci(s['ci95'])} | "
                       f"{_ci(s['ciK'])} | {_f(s['p_raw'])} | {_f(adj[sid][c])} | "
                       f"{_decision(direction[sid][c], s['undefined'])} |")
    if n is None:
        out += ["", f"> {HOLM_CAPTION_AT}"]
    else:
        fam_arms = {x for _, a, b, _ in family(m) for x in (a, b)}
        out += [""] + [f"> {c}" for c in _table_captions(n, fam_arms, True)]
    out += ["",
            "## Per-computation outcomes of every declared item (design 6.2, 6.3)", "",
            "| item | " + " | ".join(COMP_NAMES[c] for c in COMPS) + " | declared |", "|---|---|---|---|---|---|"]
    for key, agg in items.items():
        out.append(f"| {key} | " + " | ".join(str(agg["per_comp"][c]) for c in COMPS) + f" | {agg['declared']} |")
    return out


def json_clean(o):
    """NaN and infinities become null; numpy values become Python values; dict keys become strings."""
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return json_clean(o.tolist())
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def render_markdown(res: dict, n: int, arms_by_freeze: dict, lf_country: dict) -> str:
    """tables.md: generated sentences, S-AT caption, then per-freeze descriptive tables with their captions."""
    md = ["# Austria test read: generated sentences (design Section 6.7)", ""]
    md += [f"- **{s['id']}**: {s['text']}" for s in res["sentences"] if s["group"] != "descriptive"]
    md += [""] + render_sat_tables(res, n) + [""]
    md += ["## Descriptive rows (" + DESCRIPTIVE_CAPTION + ")", ""]
    for s in res["sentences"]:
        if s["group"] == "descriptive":
            extra = f" [{s['row_caption']}]" if s.get("row_caption") else ""
            md.append(f"- **{s['id']}**: {s['text']}{extra}")
    lt_arms = {s["arm"] for s in res["sentences"] if s["group"] == "descriptive" and s.get("arm")}
    if marker_footnote_needed(lt_arms):
        md += ["", f"> {MARKER_FOOTNOTE}"]
    if GMM_ARMS & lt_arms:
        md += ["", f"> {GMM_FOOTNOTE}"]
    for f in ("T", "L"):
        shown = arms_by_freeze[f]
        md += ["", f"## Field-level table, freeze {f}", ""]
        for r in res["descriptive"]["per_freeze"][f]:
            line = (f"- {r['a']} − {r['b']}: masked ΔF1 {_f(r['masked']['point'])} [{_f(r['masked']['lo'])}, "
                    f"{_f(r['masked']['hi'])}]; unmasked {_f(r['unmasked']['point'])} [{_f(r['unmasked']['lo'])}, "
                    f"{_f(r['unmasked']['hi'])}] (95% paired CI; {DESCRIPTIVE_CAPTION}). {r['budget_note']}")
            if r.get("row_caption"):
                line += f" [{r['row_caption']}]"
            line += "".join(" " + w for w in r.get("floor_wording", []))
            md.append(line)
        md += [""] + [f"> {c}" for c in captions(f, n, shown, lf_country=lf_country)]
    md += [""] + [f"- **{r['id']}**: {r['text']}" for r in res["extra_rows"]]
    text = "\n".join(md) + "\n"
    assert_no_forbidden_prefix(text.splitlines())
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Austrian test tables (design Section 6); reads only the paths given.")
    ap.add_argument("--tuples-T", required=True, type=Path, help="dir of <arm_file>.npz tuple files, transfer freeze")
    ap.add_argument("--tuples-L", required=True, type=Path, help="dir of <arm_file>.npz tuple files, local freeze")
    ap.add_argument("--tuples-X", type=Path, default=None,
                    help="predictions/X tuple dir: A6px.npz, C6x.npz, A6px_at_T.npz (required iff a6px is approved)")
    ap.add_argument("--frozen-T", required=True, type=Path)
    ap.add_argument("--frozen-L", required=True, type=Path)
    ap.add_argument("--frozen-X", type=Path, default=None,
                    help="the A6-px freeze (budget notes of X7/X8); default: a6px_frozen.json beside --frozen-L")
    ap.add_argument("--centres", required=True, type=Path, help="JSON {chip_id: [cx, cy]} (metres)")
    ap.add_argument("--extra", required=True, type=Path, help="extra.json (schema in the module docstring)")
    ap.add_argument("--out-dir", required=True, type=Path)
    a = ap.parse_args(argv)
    try:
        extra = validate_extra(json.loads(a.extra.read_text()))
    except (ValueError, OSError) as e:
        raise SystemExit(f"refused: {e}")
    frozen_T, frozen_L = (json.loads(p.read_text()) for p in (a.frozen_T, a.frozen_L))
    arms = sorted(set(frozen_T["arms"]) | set(frozen_L["arms"]) | {"A1", "Amean"}
                  | {f"{x}@base" for x in ("A6", "C6", "KM", "GMM")})
    tabs_T, ids_T = read_tuple_dir(a.tuples_T, arms)
    tabs_L, ids_L = read_tuple_dir(a.tuples_L, arms)
    approved = extra["a6px"] == "approved"
    dropped = extra["probe_drop_seconds"] is not None
    if approved and not dropped:
        if a.tuples_X is None:
            raise SystemExit("refused: --tuples-X is required when a6px is approved and not dropped")
        tx, ids_X = read_tuple_dir(a.tuples_X, ["A6-px", "C6x", "A6-px@T"])
        missing = {"A6-px", "C6x", "A6-px@T"} - set(tx)
        if missing:
            raise SystemExit(f"refused: --tuples-X lacks {sorted(missing)}")
        if ids_X != ids_L:
            raise SystemExit("refused: X tuples were scored on a different chip list")
        tabs_L["A6-px"], tabs_L["C6x"], tabs_T["A6-px"] = tx["A6-px"], tx["C6x"], tx["A6-px@T"]
    if ids_T != ids_L:
        raise SystemExit("refused: the two freezes were scored on different chip lists")
    for need in ("A6", "A1", "Amean", "C6"):
        if need not in tabs_T or need not in tabs_L:
            raise SystemExit(f"refused: tuples for {need} missing in a freeze directory")
    centres = json.loads(a.centres.read_text())
    frozen_X = None
    if approved and not dropped:
        fx = a.frozen_X or (a.frozen_L.parent / "a6px_frozen.json")
        if not fx.exists():
            raise SystemExit(f"refused: the A6-px freeze {fx} is needed for the X7/X8 budget notes")
        frozen_X = json.loads(fx.read_text())
    res = run(tabs_T, tabs_L, ids_T, centres, frozen_T, frozen_L, month_L=extra["month_L"], a6px_approved=approved,
              probe_dropped=dropped, probe_seconds=extra["probe_drop_seconds"], frozen_X=frozen_X)
    res["extra_rows"] = extra_rows(extra, tabs_T, tabs_L)
    assert_no_forbidden_prefix([r["text"] for r in res["extra_rows"]])
    a.out_dir.mkdir(parents=True, exist_ok=True)
    (a.out_dir / "tables.json").write_text(json.dumps(json_clean(res), indent=1, sort_keys=True) + "\n")
    arms_by_freeze = {"T": sorted(tabs_T), "L": sorted(tabs_L)}
    (a.out_dir / "tables.md").write_text(render_markdown(res, len(ids_T), arms_by_freeze, extra["lf_country"]))
    return 0


def cli(argv=None) -> int:
    """The command-line entry (``__main__`` only). ``main`` stays guard-free because ``at_read`` calls it in-process after
    its started line; here, in a fresh process, the standard sequence runs first: UNSEALED marker, ``entry_guard``
    (verify_frozen, PREREG lock, AP7) and the audit hook. ``--root R`` is consumed here."""
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--root", default=str(_ROOT))
    known, rest = ap.parse_known_args(argv)
    root = Path(known.root)
    try:
        K.require_not_unsealed(root)
        from atpk import at_protocol as AP
        AP.entry_guard(root)
        K.install_standard_hook(root)
    except K.protocol.ProtocolError as exc:
        return K.refuse_exit(exc)
    return main(rest)


if __name__ == "__main__":
    raise SystemExit(cli())
