"""Fig. 3 worked Ward merges as NDVI curves. Usage: python -I -B fig3_ward.py <values.json> <out_dir>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import datetime as dt
import matplotlib.dates as mdates

vals = json.load(open(sys.argv[1])); out = sys.argv[2]
style()
im = vals["d"]["intermediates"]
dates = [dt.date.fromisoformat(s) for s in vals["a"]["inputs"]["dates"]]
fig, axs = plt.subplots(1, 2, figsize=(193 * MM, 85 * MM), sharey=True)
panels = [
    ("merge_prev", "Merge 2502 applied: Δ = 0.996434 < τ = 1"),
    ("merge_stop", "Merge 2503 stops the replay: Δ = 1.0137 ≥ τ"),
]
for ax, (k, title) in zip(axs, panels):
    m = im[k]
    ax.plot(dates, m["ndvi_a"], "-o", color=NAVY, lw=2, ms=5, label=f"region a, n = {int(m['n_a'])}")
    ax.plot(dates, m["ndvi_b"], "-o", color=TEAL, lw=2, ms=5, label=f"region b, n = {int(m['n_b'])}")
    ax.set_title(title, fontsize=12)
    ax.set_ylim(0.40, 0.85)
    ax.set_xticks(dates)
    ax.set_xticklabels(["Mar", "Apr", "May", "Jun", "Jul", "Aug"], fontsize=11)
    ax.tick_params(axis="y", labelsize=11)
    ax.legend(fontsize=11, frameon=False, loc="best")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
axs[0].set_ylabel("mean NDVI of region", fontsize=12)
fig.tight_layout()
for k in ("merge_prev", "merge_stop"):
    print(k, min(min(im[k]["ndvi_a"]), min(im[k]["ndvi_b"])), max(max(im[k]["ndvi_a"]), max(im[k]["ndvi_b"])), im[k]["delta"])
fig.savefig(os.path.join(out, "fig3-ward-merges.png"), dpi=300)
fig.savefig(os.path.join(out, "fig3-ward-merges.svg"))
