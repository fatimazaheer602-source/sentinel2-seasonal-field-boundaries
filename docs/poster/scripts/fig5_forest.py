"""Fig. 5 forest plot of pre-registered test contrasts.
Usage: python -I -B fig5_forest.py <fr_tables.json> <at_tables.json> <out_dir>
Reads only the fields the spec names; computes nothing except plotting."""
import sys, os, json, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

fr = json.load(open(sys.argv[1])); at = json.load(open(sys.argv[2])); out = sys.argv[3]
style()
h = fr["h1_four"]; hm = fr["holm"]["rows"]
def tri(d): return (d["point"], d["lo"], d["hi"])
# each entry: (label, masked(point,lo,hi), unmasked, right text, group id)
A = [
    ("H1: A6 − A1, tile", tri(h["tile_masked"]), tri(h["tile_unmasked"]), "SUPPORTED", "H1"),
    ("H1: A6 − A1, block", tri(h["block_masked"]), tri(h["block_unmasked"]), "SUPPORTED", "H1"),
    ("A6 − Amean, tile", tri(hm[0]["masked"]), tri(hm[0]["unmasked"]), "excludes 0 after Holm, both", "s1"),
    ("Amean − A1, tile", tri(hm[1]["masked"]), tri(hm[1]["unmasked"]), "masked: indistinguishable; unmasked: A1 higher", "s2"),
    ("A6 − C6†, tile", tri(hm[2]["masked"]), tri(hm[2]["unmasked"]), "masked: C6 higher; unmasked: A6 higher", "s3"),
]
st = at["stats"]; it = at["items"]
def tri_at(i, c, field):
    d = st[i][c]; return (d["point"], d[field][0], d[field][1])
S = [
    ("H-T", "H-T: A6 − A1 (T)", "ci975", it["H-T"]["declared"]),
    ("H-L", "H-L: A6 − A1 (L, April)", "ci975", it["H-L"]["declared"]),
    ("S1", "A6 − Amean (T)", "ciK", "reading RD-T: not resolved"),
    ("S2", "Amean − A1 (T)", "ciK", "reading RD-T: not resolved"),
    ("S3", "A6 − C6† (T)", "ciK", "%s (masked); unmasked BEATS" % it["B-T"]["declared"]),
    ("S4", "A6 − Amean (L)", "ciK", "reading RD-L: not resolved"),
    ("S5", "Amean − A1 (L)", "ciK", "reading RD-L: not resolved"),
    ("S6", "A6 − C6† (L)", "ciK", "%s (masked); unmasked BEATS" % it["B-L"]["declared"]),
    ("S7", "A6-px − C6† (L)", "ciK", "%s (tile: BEATS; block: INDISTINGUISHABLE)" % it["X7"]["declared"]),
    ("S8", "A6-px − C6x† (L)", "ciK", "%s (masked); unmasked BEATS" % it["X8"]["declared"]),
    ("S9", "A6-px − A6 (L)", "ciK", it["X9"]["declared"]),
]
B = []
for iid, lab, fld, txt in S:
    B.append((lab + ", tile", tri_at(iid, "1", fld), tri_at(iid, "2", fld), txt, iid))
    B.append((lab + ", block", tri_at(iid, "3", fld), tri_at(iid, "4", fld), txt, iid))

allv = [v for rows in (A, B) for r in rows for t in (r[1], r[2]) for v in t[1:]]
xlo, xhi = min(allv) - 0.01, max(allv) + 0.01

# vertical layout: list of items from top
layout = []  # (kind, payload)
layout.append(("head", "France test (n = 269) — 95% CIs"))
for _k, r in enumerate(A):
    layout.append(("row", r))
    if _k >= 2:
        layout.append(("gap", None))
layout.append(("note", "Reading for A6, Amean, A1: not resolved at n = 269."))
layout.append(("head", "Austria test (n = 280) — H rows 97.5% CIs, S rows 99.44% CIs"))
layout += [("row", r) for r in B]

W, H = 193, 150
fig = plt.figure(figsize=(W * MM, H * MM))
L, R = 0.31, 0.64   # axes left / right edge (fraction)
ax = fig.add_axes([L, 0.10, R - L, 0.89])
n = len(layout)
ax.set_ylim(n, 0); ax.set_xlim(xlo, xhi)
ax.axvline(0, color="#555555", ls="--", lw=1)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.set_yticks([])
ax.tick_params(axis="x", labelsize=9.5)
ax.set_xlabel("ΔF1 (first arm minus second), object F1 at IoU > 0.5", fontsize=10)
tr = ax.get_yaxis_transform()
groups = {}
for i, (kind, p) in enumerate(layout):
    y = i + 0.5
    if kind == "gap":
        continue
    if kind == "head":
        from matplotlib.patches import Rectangle
        ax.add_patch(Rectangle((-L/(R-L), i+0.05), 1/(R-L), 0.9, transform=tr, fc=GREY, ec="none", clip_on=False, zorder=0))
        ax.text(-(L) / (R - L) + 0.01, y, p, transform=tr, fontsize=10.5, fontweight="bold", color=NAVY, va="center", ha="left")
    elif kind == "note":
        ax.text(-(L) / (R - L) + 0.01, y, p, transform=tr, fontsize=9.5, color="#333333", va="center", ha="left", style="italic")
    else:
        lab, m, u, txt, gid = p
        ax.text(-0.02, y, lab, transform=tr, fontsize=9.5, va="center", ha="right")
        for (pt, lo, hi), dy, fill, col in ((m, -0.18, True, NAVY), (u, 0.18, False, TEAL)):
            ax.plot([lo, hi], [y + dy] * 2, color=col, lw=1.5, solid_capstyle="butt")
            ax.plot([pt], [y + dy], "o", ms=5, mfc=col if fill else "white", mec=col, mew=1.6, zorder=3)
        groups.setdefault(gid, []).append((i, txt))
for gid, g in groups.items():
    yc = (g[0][0] + g[-1][0]) / 2 + 0.5
    ax.text(1.03, yc, "\n".join(textwrap.wrap(g[0][1], 38)), transform=tr, fontsize=9, va="center", ha="left")
# legend
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([], [], marker="o", color=NAVY, ls="-", mfc=NAVY, label="masked"),
                   Line2D([], [], marker="o", color=TEAL, ls="-", mfc="white", label="unmasked")],
          loc="center right", ncol=2, fontsize=10.5, frameon=False, columnspacing=1.0, handlelength=1.6, bbox_to_anchor=(1.02, 1 - ([i for i,(k,_) in enumerate(layout) if k=="head"][0] + 0.5) / n), bbox_transform=ax.transAxes)
fig.savefig(os.path.join(out, "fig5-forest.png"), dpi=300)
fig.savefig(os.path.join(out, "fig5-forest.svg"))
print("n rows", n, "xrange", xlo, xhi)
