"""Part A results JSON: copies a fixed list of paths from the two tables.json files already written.
Never reads extra_rows, sentences, descriptive, or any item other than the two declared outcomes. Nothing is recomputed."""
import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vizdata.common import rnd, sha256_file, write_json  # noqa: E402

GROUPS = [
    ("Main", ["A6", "A1", "Amean", "C6", "B", "E1", "SKW", "KM", "GMM"]),
    ("Settings chosen without labels", ["A6-LF", "C6-LF-Esp", "C6-LF", "KM-LF", "GMM-LF"]),
    ("Floors", ["FG", "FS"]),
    ("Same grid as the label-free variant", ["A6@base", "C6@base", "KM@base", "GMM@base"]),
]
LABELS = {"A6": "A6 (our method)", "A1": "A1 (the single month selected on validation (July))",
          "C6": "C6 (CEWS-inspired re-implementation)"}
HIGHLIGHT = ["A6", "A1", "C6"]
BINS = ["XS", "S", "M", "L"]
RECALL_ARMS = ["A6", "A1", "C6", "Amean", "B"]
H1_FR = ["tile_masked", "block_masked", "tile_unmasked", "block_unmasked"]
AT_COMP = {"1": "tile_masked", "3": "block_masked", "2": "tile_unmasked", "4": "block_unmasked"}
# Counts already printed in section 3.2 of the page: split size, then the stages down to the scored tiles.


def ci3(v):
    return [v[0], v[1], v[2]]


def extract(fr, at, at_summary, src_sha=None):
    """fr / at / at_summary are the parsed JSON files. Returns the results.json dict."""
    t1 = fr["T1"]
    arms = {}
    for _, names in GROUPS:
        for a in names:
            r = t1["arms"][a]
            arms[a] = {"masked": ci3(r["F1_masked"]), "unmasked": ci3(r["F1_unmasked"]), "TP": r["TP"],
                       "flags": t1["meta"]["labels"].get(a, a)}
    t5 = fr["T5"]
    recall = {a: {b: ci3(t5["arms"][a]["recall_" + b]) for b in BINS} for a in RECALL_ARMS}
    h = fr["h1_four"]
    h1_fr = {k: {"point": h[k]["point"], "lo": h[k]["lo"], "hi": h[k]["hi"], "outcome": h[k]["outcome"]} for k in H1_FR}
    at_out = {}
    for tag, key in (("T", "H-T"), ("L", "H-L")):
        st = at["stats"][key]
        at_out[tag] = {name: {"point": st[c]["point"], "lo": st[c]["ci975"][0], "hi": st[c]["ci975"][1],
                              "outcome": at["items"][key]["declared"]} for c, name in AT_COMP.items()}
    ex = fr["test_exclusions"]
    n_fr = int(t1["meta"]["n_chips"])
    n_empty, n_guard = int(ex["n_empty"]), len(ex["guard_failed"])
    n_rule = len(ex["chip_rule_and_load_exclusions"])
    at_scored, at_empty = int(at_summary["n_scored"]), int(at_summary["n_empty"])
    at_rule = len(at_summary["chip_rule_and_load_exclusions"])
    out = {
        "schema": 1, "src_sha256": src_sha or {},
        "labels": LABELS, "highlight": HIGHLIGHT, "groups": [{"title": t, "arms": a} for t, a in GROUPS],
        "fr": {"n_tiles": n_fr, "n_parcels": int(t1["meta"]["n_scored_reference_parcels"]), "arms": arms,
               "recall": recall, "n_b": t5["n_b"], "h1": h1_fr},
        "at": {"n_tiles": int(at["n"]), "h1": at_out},
        "funnel": [
            {"key": "fr_test", "title": "France test split", "stages": [
                {"label": "In the split", "n": 299, "drops": [["opened during early exploration, set aside", 299 - 296]]},
                {"label": "Available to score", "n": 296,
                 "drops": [["no declared parcels", n_empty], ["failed a reference-mask check", n_guard],
                           ["removed by the image-only tile rule", 296 - n_fr - n_empty - n_guard]]},
                {"label": "Scored", "n": n_fr, "drops": []}]},
            {"key": "fr_val", "title": "France validation split", "stages": [
                {"label": "In the split", "n": 281, "drops": [["removed by the image-only tile rule", 281 - 269]]},
                {"label": "After the tile rule", "n": 269, "drops": [["no declared parcels or not scorable", 269 - 255]]},
                {"label": "Used to choose settings", "n": 255, "drops": []}]},
            {"key": "at_test", "title": "Austria test split", "stages": [
                {"label": "In the split", "n": at_scored + at_empty + at_rule,
                 "drops": [["no declared parcels", at_empty], ["removed by the image-only tile rule", at_rule]]},
                {"label": "Scored", "n": at_scored, "drops": []}]},
        ],
    }
    return rnd(out, 4)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    pf, pa, ps = (root / "results/test/read_1/tables.json", root / "results/at/test/read_2/tables.json",
                  root / "results/at/test/read_2/summary.json")
    res = extract(json.loads(pf.read_text()), json.loads(pa.read_text()), json.loads(ps.read_text()),
                  {"fr": sha256_file(pf), "at": sha256_file(pa), "at_summary": sha256_file(ps)})
    write_json(Path(a.out) / "results.json", res)
    print("wrote", Path(a.out) / "results.json")


if __name__ == "__main__":
    main()
