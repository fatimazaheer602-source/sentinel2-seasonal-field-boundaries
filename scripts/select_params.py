"""Selection and the freeze (build-spec-full.md Sections 10.1, 10.3, 10.5, 10.5a). Every number is a validation
SELECTION number. Reads sweep counts (scored chips, mask-derived: row R21), the label-free rows from
lf_selection.json (made by select_lf.py), and the extension. frozen.json is never overwritten.

  --pass1                      selection on the base grids only -> <out>/selection_pass1.json (input of extend_grids.py)
  (default)                    final selection on the effective grids -> selection.json, span.json, frozen.json
  --refreeze --frozen OLD      10.5a: copy params / params_base / mechanism from OLD (byte-identical check), recompute
                               code_files and the other pins, write frozen_v2.json. Loads no sweep npz or .nc file.
Run: python -I -B scripts/select_params.py --grids-sha256 HEX [--pass1 | --grids-ext-sha256 HEX] [--frozen-path P]
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import xarray as xr  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

from fieldseg import frozen_run, protocol, select as S, xlayer  # noqa: E402


def _check_keys(P, arm, ids, key, sub="sweep"):
    for fid in ids:
        p = P.out / sub / S.SWEEP_ARM_FILE[arm] / f"{fid}.npz"
        with np.load(p) as z:
            if str(z["key"]) != key(fid):
                raise SystemExit(f"REFUSED: {p} was not produced by the final code (key differs)")


def load_base(P, arm, ids, key):
    _check_keys(P, arm, ids, key)
    with xr.open_dataset(P.out / "sweep" / f"{arm}.nc", engine="h5netcdf") as ds:
        da = ds["counts"].load()
    if [str(c) for c in da.coords["chip"].values] != list(ids):
        raise SystemExit(f"REFUSED: {arm}.nc chips differ from chipsets.json")
    return da


def load_effective(P, arm, plan, ids, base_da, key_ext):
    """The arm's counts on its effective grid: the base part and the extension part placed by integer position."""
    if plan is None or plan["n_new"] == 0:
        return base_da
    _check_keys(P, arm, ids, key_ext, "sweep_ext")
    names = list(S.ARMS[arm].axes)  # JSON files are written with sorted keys: the axis order comes from the registry
    ax_b = {n: plan["axes_base"][n] for n in names}
    ax_e = {n: plan["axes_eff"][n] for n in names}
    bp = plan["base_pos"]
    base_idx = [tuple(bp[a][i] for a, i in zip(names, ix)) for ix in S.index_grid([len(ax_b[a]) for a in names])]
    n_chips = len(ids)
    base_counts = base_da.values.reshape(n_chips, len(base_idx), 5)
    rows, idxs = [], None
    for fid in ids:
        with np.load(P.out / "sweep_ext" / S.SWEEP_ARM_FILE[arm] / f"{fid}.npz") as z:
            rows.append(z["counts"])
            ix = [tuple(int(v) for v in r) for r in z["index"]]
            if idxs is None:
                idxs = ix
            elif idxs != ix:
                raise SystemExit(f"REFUSED: {arm} extension index lists differ between chips")
    return xlayer.assemble_effective([(base_counts, base_idx), (np.stack(rows), idxs)], ids, ax_e)


def sel_to_json(sel: dict, with_f1=True) -> dict:
    d = {k: v for k, v in sel.items() if k not in ("F1", "median_n_pred_total")}
    if with_f1:
        d["F1"] = [float(x) for x in sel["F1"]]
        d["median_n_pred_total"] = [float(x) for x in sel["median_n_pred_total"]]
    return d


def params_base_of(arm, base_da):
    """The labelled argmax over exactly X-LF's search space (Section 9.4)."""
    if arm in ("KM", "GMM"):
        sub = base_da.isel(a=[0])
        assert int(sub.coords["a"].values[0]) == 1
        return S.select_arm(sub, arm)["chosen"]
    return S.select_arm(base_da, arm)["chosen"]


def edge_flags_final(arm, sel, plan_axes_eff, ext_table, n6000_cut):
    flags = []
    for ax, side in sel["edges"].items():
        if side is None or ax == "month" or (ax == "N" and n6000_cut):
            continue
        tab = ext_table.get(ax, {})
        bounded = tab.get(side) is None if tab else False
        flags.append(f"edge-limited (bounded axis {ax})" if bounded else f"edge-limited ({ax})")
    return flags


def main() -> int:
    ap = argparse.ArgumentParser()
    protocol.add_path_args(ap)
    ap.add_argument("--grids-sha256", required=True)
    ap.add_argument("--grids-ext-sha256", default=None)
    ap.add_argument("--pass1", action="store_true")
    ap.add_argument("--refreeze", action="store_true")
    ap.add_argument("--frozen", default=None, help="--refreeze: the freeze to copy from")
    ap.add_argument("--reason", default=None)
    ap.add_argument("--frozen-path", default=None)
    ap.add_argument("--stress-set", default=None)
    args = ap.parse_args()
    P = protocol.paths_from(args)
    gpath = P.cfg / "grids-full.json"
    gsha = S.sha256_file(gpath)
    if gsha != args.grids_sha256:
        print("REFUSED: grids-full.json sha256 mismatch", file=sys.stderr)
        return 2
    if args.refreeze:
        return refreeze(P, args)
    protocol.require_touch(P.root, "R21")
    grids = json.loads(gpath.read_text())
    cost = json.loads((P.out / "cost.json").read_text())
    cs = S.load_chipsets(P.root, P.cfg / "chipsets.json")
    ids = cs["scored"]["ids"]
    arms_run, cut = cost["arms_run"], bool(cost["n6000_cut"])
    key, _ = S.make_key_fn(P.root, P.cfg, gsha, arms_run, False)
    tuned = [a for a in S.TUNED if a in arms_run]
    base = {a: load_base(P, a, ids, key) for a in tuned}

    if args.pass1:
        out = P.out / "selection_pass1.json"
        if out.exists():
            print(f"REFUSED: {out} exists (never overwritten)", file=sys.stderr)
            return 2
        arms = {}
        for a in tuned:
            sel = S.select_arm(base[a], a)
            arms[a] = {**sel_to_json(sel, with_f1=False), "span": S.span_check(base[a].sel(count="n_pred_total").median("chip", skipna=False)),
                       "n_configs": int(len(sel["F1"]))}
            if a in ("A6", "C6", "KM", "GMM"):
                arms[a]["params_base"] = params_base_of(a, base[a])
        out.write_text(json.dumps({"grids_sha256": gsha, "scored_sha256": S.ids_sha256(ids), "arms": arms}, indent=1))
        for a, r in arms.items():
            print(a, json.dumps(r["chosen"]), f"F1 {r['F1_chosen']:.4f}", "edges", {k: v for k, v in r["edges"].items() if v},
                  "span pass" if r["span"]["pass"] else "span FAIL")
        return 0

    # ----------------------------------------------------------------------------- final selection + freeze
    frozen_path = Path(args.frozen_path) if args.frozen_path else P.cfg / "frozen.json"
    for p in (frozen_path, P.out / "selection.json", P.out / "span.json"):
        if p.exists():
            print(f"REFUSED: {p} exists (never overwritten)", file=sys.stderr)
            return 2
    try:
        protocol.check_single_extension(P.root, None, cfg=P.cfg, out=P.out, worklog=P.worklog)
    except protocol.ProtocolError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    esha = S.sha256_file(P.cfg / "grids-full-ext.json")
    if args.grids_ext_sha256 != esha:
        print("REFUSED: --grids-ext-sha256 does not match grids-full-ext.json", file=sys.stderr)
        return 2
    ext = json.loads((P.cfg / "grids-full-ext.json").read_text())
    key_ext, _ = S.make_key_fn(P.root, P.cfg, gsha, arms_run, True)
    lfsel = json.loads((P.out / "lf_selection.json").read_text())
    pass1 = json.loads((P.out / "selection_pass1.json").read_text())
    eff, selection, spans, entries = {}, {}, {}, {}
    for a in tuned:
        plan = ext["arms"].get(a)
        eff[a] = load_effective(P, a, plan, ids, base[a], key_ext)
        sel = S.select_arm(eff[a], a)
        selu = S.select_arm(eff[a], a, masked=False)
        span_eff = S.span_check(eff[a].sel(count="n_pred_total").median("chip", skipna=False))
        spans[a] = {"base": pass1["arms"][a]["span"], "effective": span_eff}
        spec = S.ARMS[a]
        flags = list(plan["flags"]) if plan else []
        flags += edge_flags_final(a, sel, plan["axes_eff"] if plan else None, grids["extension"][S.FAMILY[a]], cut)
        if not span_eff["pass"]:
            if S.FAMILY[a] == "cluster" and not span_eff["reaches_10"]:
                if not any(f.startswith("span-limited") for f in flags):
                    flags.append("span-limited (no k reaches <= 10 segments)")
            else:
                flags.append("span-limited")
        edge_lim = any(f.startswith("edge-limited") for f in flags)
        cutflag = any("cut by cost rule" in f for f in flags)
        if a in ("A1", "Amean", "E1") and (edge_lim or cutflag):
            flags.append("control under-searched")
        if a == "C6" and (edge_lim or cutflag):
            flags.append("baseline under-searched")
        flags = list(dict.fromkeys(flags))
        selection[a] = {**sel_to_json(sel), "effective_axes": {k: list(v) for k, v in (plan["axes_eff"] if plan else {x: list(base[a].coords[x].values) for x in spec.axes}).items()},
                        "unmasked_objective": {"chosen": selu["chosen"], "F1_unmasked": selu["F1_chosen"]},
                        "span": spans[a], "flags": flags}
        n_eff = int(len(sel["F1"]))
        entries[a] = {"params": sel["chosen"], "mechanism": "val-F1", "configs_searched_base": int(np.prod([len(v) for v in S.base_axes(a, grids, cut).values()])),
                      "configs_searched_effective": n_eff, "free_axes": list(spec.axes), "flags": flags,
                      "val_F1_masked_chosen": sel["F1_chosen"], "tier": spec.tier,
                      "extension": plan["triggers"] if plan else []}
        if a in ("A6", "C6", "KM", "GMM"):
            pb = pass1["arms"][a]["params_base"]
            entries[a]["params_base"] = pb if a in ("A6", "C6") else {**pb}
    # selection of the unmasked objective needs the masked F1 at the unmasked argmax; report both
    for a in tuned:
        selu = selection[a]["unmasked_objective"]
        ax_names = S.ARMS[a].axes
        pos = [int(np.argmin(np.abs(np.asarray(eff[a].coords[n].values, dtype=float) - float(selu["chosen"][n])))) for n in ax_names]
        summed = eff[a].sum("chip", skipna=False)
        selu["F1_masked_at_unmasked_argmax"] = float(xlayer.pooled_f1(summed, masked=True).values[tuple(pos)])
    # label-free rows
    lfarms = lfsel["arms"]
    spearman = {}
    for lf, x in ((v, k) for k, v in S.LF_OF.items()):
        if lf not in lfarms:
            continue
        r = lfarms[lf]
        space = S.lf_base_axes(lf, grids, cut)
        bd = base[x]
        if x in ("KM", "GMM"):
            bd = bd.isel(a=[0])
        selb = S.select_arm(bd, x)
        f1b = selb["F1"]
        if lf == "A6-LF":
            enum = S.enumerate_grid("A6", space)
            idx = enum.index((r["params"]["N"], r["params"]["m0"], r["params"]["tau"]))
            crit = np.array(r["mean_F"])
        elif lf == "C6-LF-Esp":
            enum = S.enumerate_grid("C6", space)
            idx = enum.index((r["params"]["sigma_c"], r["params"]["q_hi"], r["params"]["sigma_g"], r["params"]["k"]))
            crit = np.array(r["mean_F"])
        else:
            idx = int(r["index"])
            crit = np.array(r["mean_silhouette"] if lf == "KM-LF" else [-v for v in r["summed_bic"]])
        rho = spearmanr(crit, f1b)
        spearman[lf] = {"rho": float(rho.correlation), "p": float(rho.pvalue), "n_configs": int(len(f1b)),
                        "criterion": {"KM-LF": "mean silhouette", "GMM-LF": "minus summed BIC"}.get(lf, "mean Espindola F")}
        flags = []
        if r.get("edge"):
            flags.append(f"edge-limited (k)")
        if cut and lf in ("A6-LF",):
            flags.append("N cut by cost rule")
        entries[lf] = {"params": r["params"], "mechanism": r["mechanism"],
                       "configs_searched_base": int(len(f1b)), "configs_searched_effective": int(len(f1b)),
                       "free_axes": list(space), "flags": flags, "val_F1_masked_chosen": float(f1b[idx]),
                       "tier": S.ARMS[lf].tier}
    # fixed and derived rows
    if "C6" in tuned:
        entries["C6-LF"] = {"params": {"sigma_c": 1.0, "q_hi": 0.90, "sigma_g": 2.0, "k": 1.0}, "mechanism": "fixed",
                            "configs_searched_base": 0, "configs_searched_effective": 0, "free_axes": [], "flags": [], "tier": 1}
    p6 = entries["A6"]["params"]
    for nm, pr in (("FG", {"rule": "square blocks, side from frozen A6's per-chip segment count"}),
                   ("FS", {"N": p6["N"], "m0": p6["m0"]}), ("SKW", {"N": p6["N"], "m0": p6["m0"], "n_clusters": "frozen A6's per-chip segment count"})):
        if nm in grids["arms"]:
            entries[nm] = {"params": pr, "mechanism": "derived", "configs_searched_base": 0, "configs_searched_effective": 0,
                           "free_axes": [], "flags": [], "tier": S.ARMS[nm].tier}
    for x in ("A6", "C6", "KM", "GMM"):
        if x in tuned:
            lf = S.LF_OF[x]
            if lf not in entries:
                continue
            e = entries[x]
            pb = e["params_base"]
            same = all(pb.get(k) == e["params"].get(k) for k in pb) and (x in ("A6", "C6") or e["params"].get("a") == 1)
            entries[f"{x}@base"] = {"params": pb if x in ("A6", "C6") else {**pb}, "mechanism": "derived",
                                    "configs_searched_base": entries[lf]["configs_searched_base"],
                                    "configs_searched_effective": entries[lf]["configs_searched_base"],
                                    "free_axes": entries[lf]["free_axes"], "flags": ["choice unchanged by the extension"] if same else [],
                                    "tier": S.ARMS[f"{x}@base"].tier}
    # write the selection files before they are pinned
    sel_doc = {"grids_sha256": gsha, "grids_ext_sha256": esha, "arms": selection, "spearman": spearman,
               "scored_sha256": S.ids_sha256(ids)}
    (P.out / "selection.json").write_text(json.dumps(sel_doc, indent=1))
    (P.out / "span.json").write_text(json.dumps(spans, indent=1))
    pins = frozen_run.build_pins(P.root, P.cfg, P.out, P.worklog)
    stress = None
    sp = Path(args.stress_set) if args.stress_set else None
    if sp and sp.exists():
        sj = json.loads(sp.read_text())
        sid = sj["stress_chips"]
        stress = {"n": len(sid), "sha256": S.ids_sha256(sid), "ids": sid}
    built = {a for a in entries}
    tiers = {}
    for a, e in entries.items():
        tiers.setdefault(str(e["tier"]), []).append(a)
    not_built = {a: "cut by the cost rule" for a in grids["arms"] if a not in built and a not in ("KM-LF", "GMM-LF")}
    not_built.update({a: "cut by the cost rule" for a in ("KM-LF", "GMM-LF") if a in grids["arms"] and a not in built})
    if stress is None:
        not_built["stress row (Tier 4)"] = "stress_set.json was not written before the freeze (T-c)"
    scored_blk = {"n": len(ids), "sha256": S.ids_sha256(ids), "ids": ids}
    lf_blk = {"n": cs["lf"]["n"], "sha256": cs["lf"]["sha256"], "ids": cs["lf"]["ids"]}
    frozen = {**pins, "arms_in_build": {k: sorted(v) for k, v in sorted(tiers.items())}, "arms_not_built": not_built,
              "arms": entries, "scored_val_chips": scored_blk, "lf_chips": lf_blk, "stress_chips": stress,
              "cost_rule": {"removals": cost["removals"], "n6000_cut": cut}}
    frozen_path.parent.mkdir(parents=True, exist_ok=True)
    frozen_path.write_text(json.dumps(frozen, indent=1, sort_keys=True))
    print("frozen:", frozen_path)
    print("code_sha256:", pins["code_sha256"])
    print("frozen sha256:", S.sha256_file(frozen_path))
    for a in sorted(entries):
        print(a, json.dumps(entries[a]["params"]), entries[a]["mechanism"], entries[a]["flags"])
    return 0


# 10.5a: after the freeze only these files may change (frozen_run.py holds segment_frozen, which is forbidden, so it is
# not on the list at all).
EVAL_CODE_10_5A = frozenset(f"src/fieldseg/{m}.py" for m in ("metrics", "aggregate", "strata", "contrasts", "report", "protocol")) | \
    frozenset(f"scripts/{m}.py" for m in ("evaluate_val", "make_figures", "evaluate_test", "predict_test", "check_rehearsal",
                                           "evaluate_stress"))


def forbidden_code_changes(old_files: dict, new_files: dict) -> list[str]:
    """Relpaths whose hash changed (or that were added or removed) between two code_files blocks and that are not on the
    10.5a evaluation-code list."""
    changed = {k for k in set(old_files) | set(new_files) if old_files.get(k) != new_files.get(k)}
    return sorted(changed - EVAL_CODE_10_5A)


def refreeze(P, args) -> int:
    """10.5a: copy params / params_base / mechanism from the old freeze (byte-identical), recompute code_files and
    check the other pins. Loads no sweep npz or .nc file (the derived files are only compared by their recorded
    hashes)."""
    if not args.frozen or not args.reason:
        print("REFUSED: --refreeze needs --frozen OLD and --reason TEXT (also record it in the worklog)", file=sys.stderr)
        return 2
    new_path = Path(args.frozen_path) if args.frozen_path else P.cfg / "frozen_v2.json"
    if new_path.exists():
        print(f"REFUSED: {new_path} exists", file=sys.stderr)
        return 2
    old = json.loads(Path(args.frozen).read_text())
    ov = frozen_run.code_overrides(P.root, P.cfg)
    code_sha, files = S.code_hash(P.root, S.code_relpaths(P.root), ov)
    new = json.loads(json.dumps(old))
    bad = []
    for k, path in (("grids_sha256", P.cfg / "grids-full.json"), ("grids_ext_sha256", P.cfg / "grids-full-ext.json"),
                    ("chipsets_sha256", P.cfg / "chipsets.json"), ("cost_sha256", P.out / "cost.json"),
                    ("extension_sha256", P.out / "extension.json"), ("requirements_lock_sha256", P.root / "requirements.lock")):
        if S.sha256_file(path) != old[k]:
            bad.append(k)
    for k, v in old["derived_files"].items():
        p = P.out / k
        if k != "sweep/LF" and (not p.exists() or S.sha256_file(p) != v):
            bad.append(f"derived {k}")
    if frozen_run.sweep_lf_sha(P.out) != old["derived_files"].get("sweep/LF"):
        bad.append("derived sweep/LF")
    if bad:
        print(f"REFUSED: pins changed since the freeze: {bad}", file=sys.stderr)
        return 2
    forbidden = forbidden_code_changes(old.get("code_files", {}), files)
    if forbidden:
        print("REFUSED: 10.5a allows a change only to evaluation or protocol code; changed outside that list: "
              f"{forbidden}", file=sys.stderr)
        return 2
    new["code_files"], new["code_sha256"] = files, code_sha
    new["refrozen_from"] = {"sha256": S.sha256_file(Path(args.frozen)), "reason": args.reason}
    if files.get("src/fieldseg/metrics.py") != old["code_files"].get("src/fieldseg/metrics.py"):
        new["selection_metric_code"] = f"pre-fix metrics.py, sha256 {old['code_files'].get('src/fieldseg/metrics.py')}"
    new_path.write_text(json.dumps(new, indent=1, sort_keys=True))
    written = json.loads(new_path.read_text())
    for arm, e in old["arms"].items():
        for k in ("params", "params_base", "mechanism"):
            if k in e and json.dumps(written["arms"][arm].get(k), sort_keys=True) != json.dumps(e[k], sort_keys=True):
                new_path.unlink()
                print("REFUSED: parameter copy differs", file=sys.stderr)
                return 2
    print("refrozen:", new_path, "sha256", S.sha256_file(new_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
