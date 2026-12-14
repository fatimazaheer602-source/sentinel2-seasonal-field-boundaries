"""Fig. 2 workflow schematic (no data). Usage: python -I -B fig2_workflow.py <out_dir>"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import textwrap

out = sys.argv[1]
style()
W, H = 193, 150  # mm
fig = plt.figure(figsize=(W * MM, H * MM))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

boxes = [
    "Sentinel-2 monthly composites, 1 Mar – 1 Aug 2019 (AI4Boundaries chip, 256 × 256 px, 10 m)",
    "NDVI_t = (B8 − B4)/(B8 + B4), t = 1…6 → x(p) ∈ ℝ⁶, divided by √6",
    "SLIC superpixels: k-means on (row, column, x) in a ±2S window (N, m₀)",
    "Region adjacency graph; edge weight = Ward increment Δ(a, b)",
    "Merge the cheapest pair until one region is left; log every merge",
    "Replay the log to the first merge with Δ ≥ τ → field segments",
    "Score once on test: object F1 (IoU > 0.5), boundary F1 (d = 2 px), paired bootstrap CIs",
]
boxes[1] = "NDVI_t = (B8 − B4)/(B8 + B4), t = 1…6 → x(p) ∈ ℝ⁶, divided by √6"
bw, bh = 88, 17
gap = (H - 7 * bh) / 6.0
bx = (W - bw) / 2
ys = []
for i, t in enumerate(boxes):
    y = H - (i + 1) * bh - i * gap
    ys.append(y)
    ax.add_patch(FancyBboxPatch((bx, y), bw, bh, boxstyle="round,pad=0,rounding_size=1.5", fc=NAVY, ec=NAVY))
    ax.text(bx + bw / 2, y + bh / 2, "\n".join(textwrap.wrap(t, 41)), color="white", ha="center", va="center", fontsize=10.5, linespacing=1.15)
    if i:
        ax.add_patch(FancyArrowPatch((bx + bw / 2, ys[i - 1]), (bx + bw / 2, y + bh), arrowstyle="-|>", mutation_scale=14, color=TEAL, lw=2.2, shrinkA=0, shrinkB=0))

def side(x, y, w, h, text, wrap):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5", fc=GREY, ec=NAVY, ls="--", lw=1.3))
    ax.text(x + w / 2, y + h / 2, "\n".join(textwrap.wrap(text, wrap)), color=NAVY, ha="center", va="center", fontsize=10.5, linespacing=1.15)

# right of boxes 3-6 (indices 2..5)
top = ys[2] + bh; bot = ys[5]
rx = bx + bw + 5
rw = W - rx - 1.5
hh = 50
side(rx, (top + bot) / 2 - hh / 2, rw, hh,
     "Selection of (N, m₀, τ): object F1 on 255 French validation chips → freeze. Label-free variant: Espindola score (A6-LF).", 21)
# connector from side box to the chain
ax.plot([rx, bx + bw], [(top + bot) / 2, (top + bot) / 2], color=NAVY, ls="--", lw=1.1)
# left of box 2
lw_ = bx - 5 - 1
side(1, ys[1] + bh / 2 - 24, lw_, 48,
     "Comparators: A1 (one month), Amean (six-month mean), KM / GMM (per pixel), C6 (edge votes + watershed), SKW, floors FG / FS.", 21)
ax.plot([1 + lw_, bx], [ys[1] + bh / 2, ys[1] + bh / 2], color=NAVY, ls="--", lw=1.1)

fig.savefig(os.path.join(out, "fig2-workflow.png"), dpi=300)
fig.savefig(os.path.join(out, "fig2-workflow.svg"))
