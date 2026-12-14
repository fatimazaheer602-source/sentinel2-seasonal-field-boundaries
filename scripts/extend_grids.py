"""The one logged grid extension (build-spec-full.md Section 10.4). A declared label touch (R23): the edge trigger
reads validation F1 (through selection_pass1.json) and the span trigger reads counts over the scored set.

Reads <out>/selection_pass1.json, <out>/cost.json (extension timings), the per-chip timings of the base sweep and
grids-full.json. Writes <cfg>/grids-full-ext.json, appends one line to <out>/extension_runs.jsonl (fsynced before the
rename) and writes <out>/extension.json. Exits 2 if extension_runs.jsonl already has any line. It always writes
grids-full-ext.json, even when no trigger fires. `--complete` only renames a leftover .tmp whose hash is on the line.
Run: python -I -B scripts/extend_grids.py --grids-sha256 HEX [--cfg-root D --out-root D --worklog F]
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from fieldseg import protocol, select as S  # noqa: E402


def base_timings(P, scored, key) -> dict:
    """Mean over the scored-chip npz of the first sweep: Track A merge-log seconds per (N, m0) (A6), mean
    per-configuration segmentation seconds per C6 / E1 / B, KM and GMM fit seconds per k. Never sweep_timing.json."""
    acc: dict[str, list] = {}
    for arm in S.TUNED:
        d = P.out / "sweep" / S.SWEEP_ARM_FILE[arm]
        for fid in scored:
            p = d / f"{fid}.npz"
            if not p.exists():
                continue
            with np.load(p) as z:
                if str(z["key"]) != key(fid):
                    raise SystemExit(f"REFUSED: {p} was not produced by the final code (key differs)")
                tm = json.loads(str(z["timing_json"]))
            for k, v in tm.items():
                acc.setdefault(f"{arm}/{k}", []).append(v)
    mean = {k: float(np.mean(v)) for k, v in acc.items()}
    t_log = {k.split(":", 2)[2]: v for k, v in mean.items() if k.startswith("A6/log:A6:")}
    t_cfg = {a: mean[f"{a}/seg:{a}"] / mean[f"{a}/seg_n:{a}"] for a in ("C6", "E1", "B") if mean.get(f"{a}/seg_n:{a}")}
    t_fit = {a: {k.split(":")[-1]: v for k, v in mean.items() if k.startswith(f"{a}/fit:{a}:")} for a in ("KM", "GMM")}
    return {"t_log": t_log, "t_cfg": t_cfg, "t_fit": t_fit}


def merged_timings(base: dict, cost: dict) -> dict:
    ex = cost["extension_timings"]
    t_log = dict(ex["t_log"])
    t_log.update(base["t_log"])  # base values come from the sweep, new values from the probe
    t_fit = {a: {**ex["t_fit"].get(a, {}), **base["t_fit"].get(a, {})} for a in ("KM", "GMM")}
    t_fit = {a: {int(float(k)): v for k, v in d.items()} for a, d in t_fit.items()}
    return {"t_log": t_log, "t_cfg": {**cost.get("t_cfg", {}), **base["t_cfg"]}, "t_fit": t_fit,
            "t_mmu": ex["t_mmu"], "t_score": S.METRIC_SECONDS}


def worst_case(grids, arms, n6000_cut):
    """Every triggerable (arm, axis, side) fired at once (bounded sides excluded; N excluded when cut)."""
    plans = {}
    for arm in arms:
        base = S.base_axes(arm, grids, n6000_cut)
        tab = grids["extension"][S.FAMILY[arm]]
        new, flags = {}, []
        for ax in S.ARMS[arm].axes:
            if ax == "month" or (ax == "N" and n6000_cut):
                continue
            for side in ("low", "high"):
                v = tab[ax].get(side)
                if v is not None:
                    new.setdefault(ax, {})[side] = list(v)
        plans[arm] = S._finalize_plan(arm, base, new, [], flags)
    return plans


def main() -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--grids-sha256", required=True)
    ap.add_argument("--complete", action="store_true")
    args = ap.parse_args()
    P = protocol.paths_from(args)
    runs = P.out / "extension_runs.jsonl"
    tmp = P.cfg / "grids-full-ext.json.tmp"
    final = P.cfg / "grids-full-ext.json"
    lines = [ln for ln in runs.read_text().splitlines() if ln.strip()] if runs.exists() else []
    if args.complete:
        if len(lines) != 1 or not tmp.exists():
            print("REFUSED: --complete needs exactly one extension_runs.jsonl line and a .tmp file", file=sys.stderr)
            return 2
        if S.sha256_file(tmp) != json.loads(lines[0])["grids_ext_sha256"]:
            print("REFUSED: the .tmp does not match the recorded hash", file=sys.stderr)
            return 2
        os.replace(tmp, final)
        print(f"completed {final}; sha256 {S.sha256_file(final)}")
        return 0
    if lines:
        print(f"REFUSED: {runs} already has {len(lines)} line(s): the extension runs once", file=sys.stderr)
        return 2
    protocol.require_touch(P.root, "R23")
    gpath = P.cfg / "grids-full.json"
    gsha = S.sha256_file(gpath)
    if gsha != args.grids_sha256:
        print("REFUSED: grids-full.json sha256 mismatch", file=sys.stderr)
        return 2
    grids = json.loads(gpath.read_text())
    cost = json.loads((P.out / "cost.json").read_text())
    pass1 = json.loads((P.out / "selection_pass1.json").read_text())
    if pass1["grids_sha256"] != gsha:
        print("REFUSED: selection_pass1.json was made against a different grids-full.json", file=sys.stderr)
        return 2
    cs = S.load_chipsets(P.root, P.cfg / "chipsets.json")
    cut = bool(cost["n6000_cut"])
    arms_run = cost["arms_run"]
    key, _ = S.make_key_fn(P.root, P.cfg, gsha, arms_run, False)
    plans, trig_log = {}, {}
    for arm in S.TUNED:
        if arm not in arms_run:
            continue
        p1 = pass1["arms"][arm]
        plan = S.extension_plan(arm, S.base_axes(arm, grids, cut), {"chosen": p1["chosen"]}, p1["span"],
                                grids["extension"][S.FAMILY[arm]], cut)
        plans[arm] = plan
        trig_log[arm] = {"pass1_argmax": p1["chosen"], "span": p1["span"], "triggers": plan["triggers"]}
    timings = merged_timings(base_timings(P, cs["scored"]["ids"], key), cost)
    wc_plans = worst_case(grids, [a for a in S.TUNED if a in arms_run], cut)
    wc = S.extension_cost_plan(wc_plans, timings, grids["cost"]["extension_cap_minutes"], grids["cost"]["n_scored"],
                               grids["cost"]["pool_speedup"])
    ecp = S.extension_cost_plan(plans, timings, grids["cost"]["extension_cap_minutes"], grids["cost"]["n_scored"],
                                grids["cost"]["pool_speedup"])
    final_plans = ecp["plans"]
    doc = {"version": 2, "grids_sha256": gsha, "n6000_cut": cut,
           "arms": {a: final_plans[a] for a in sorted(final_plans)}}
    P.cfg.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps(doc, indent=1, sort_keys=True))
    h = S.sha256_file(tmp)
    line = json.dumps({"utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "grids_ext_sha256": h,
                       "triggers": trig_log}, sort_keys=True)
    P.out.mkdir(parents=True, exist_ok=True)
    with open(runs, "a") as fh:
        fh.write(line + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, final)
    ext_doc = {"grids_ext_sha256": h, "triggers": trig_log,
               "projected_minutes": {"before_cuts": ecp["initial_min"], "after_cuts": ecp["final_min"],
                                     "cap_min": ecp["cap_min"], "cut_steps": ecp["steps"]},
               "worst_case_minutes": {"all_triggers_fired": wc["initial_min"], "after_cut_order": wc["final_min"],
                                      "cut_steps": wc["steps"]},
               "n_new_configs": {a: p["n_new"] for a, p in final_plans.items()},
               "n_effective_configs": {a: p["n_eff"] for a, p in final_plans.items()},
               "flags": {a: p["flags"] for a, p in final_plans.items()}, "timings_used": {
                   "t_cfg": timings["t_cfg"], "t_mmu": timings["t_mmu"]}}
    (P.out / "extension.json").write_text(json.dumps(ext_doc, indent=1, sort_keys=True))
    print(f"EXTENSION grids-full-ext.json sha256={h}")
    print("projected extension minutes:", round(ecp["initial_min"], 1), "->", round(ecp["final_min"], 1),
          "(cap", ecp["cap_min"], ") worst case", round(wc["initial_min"], 1), "->", round(wc["final_min"], 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
