"""Fig. 6 Punjab panel (unscored illustration).
Usage: python -I -B fig6_punjab.py <nc_file> <A6_npz> <C6_npz> <out_dir>
Month rule: the month with the fewest zero pixels in B2,B3,B4, ties to the earliest."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import numpy as np, xarray as xr
from skimage.segmentation import find_boundaries
from matplotlib.patches import Rectangle

nc, a6p, c6p, out = sys.argv[1:5]
style()
d = xr.open_dataset(nc)
months = ["Mar", "Apr", "May", "Jun", "Jul", "Aug"]
zeros = [sum(int((d[b].values[t] == 0).sum()) for b in ("B2", "B3", "B4")) for t in range(6)]
t0 = int(np.argmin(zeros))  # argmin returns the earliest on ties
rgb = np.stack([d[b].values[t0] for b in ("B4", "B3", "B2")], -1) / 10000.0
rgb = np.clip(rgb / 0.3, 0, 1) ** (1 / 1.4)   # fixed stretch
ndvi = d["NDVI"].values
a6 = np.load(a6p)["labels"]; c6 = np.load(c6p)["labels"]

def overlay(lab):
    o = rgb.copy(); b = find_boundaries(lab, mode="inner"); o[b] = [1, 0, 0]; return o

W, H = 193, 92  # mm
fig = plt.figure(figsize=(W * MM, H * MM))
sq = 43.5; gap = (W - 4 * sq) / 3.0
row1_y = H - sq - 5.5
def axat(x_mm, y_mm, s):
    a = fig.add_axes([x_mm / W, y_mm / H, s / W, s / H]); a.set_xticks([]); a.set_yticks([]); return a
titles = [f"a  True colour, {months[t0]} 2019", "c  A6 segment boundaries", "d  C6 baseline boundaries"]
imgs = [rgb, overlay(a6), overlay(c6)]
for i in range(3):
    a = axat(i * (sq + gap), row1_y, sq)
    a.imshow(imgs[i], interpolation="nearest"); a.set_title(titles[i], fontsize=9.5, loc="left", pad=2)
    for s in a.spines.values(): s.set_color(NAVY)
# scale bar 2.56 km = full width of panel a
a = fig.axes[0]
a.plot([6, 250], [248, 248], color="white", lw=2.2, solid_capstyle="butt")
a.text(128, 241, "2.56 km", color="white", ha="center", va="bottom", fontsize=9, fontweight="bold")
# panel b label sits over the NDVI strip; zoom panel (4th slot): fixed centre window, 40 x 40 px
r0, c0, n = 108, 108, 40
z = rgb[r0:r0 + n, c0:c0 + n]
az = axat(3 * (sq + gap), row1_y, sq)
az.imshow(z, interpolation="nearest"); az.set_title("zoom: killa and 100 m", fontsize=9.5, loc="left", pad=2)
for s in az.spines.values(): s.set_color(NAVY)
az.add_patch(Rectangle((2.5, 2.5), 6, 7, fill=False, ec="yellow", lw=1.6))
az.text(10.5, 6, "1 killa ≈ 6 × 7 px\n(0.405 ha)", color="yellow", fontsize=8, va="center", ha="left", fontweight="bold", bbox=dict(fc="#00000099", ec="none", pad=1.2))
az.plot([2.5, 12.5], [n - 4, n - 4], color="white", lw=2.2, solid_capstyle="butt")
az.text(14, n - 4, "100 m", color="white", fontsize=8.5, va="center", ha="left", fontweight="bold", bbox=dict(fc="#00000099", ec="none", pad=1.2))
# NDVI strip
fig.text(0.0, (row1_y - 4.0) / H, "b  NDVI, Mar to Aug 2019, tile PK_11", fontsize=9.5, ha="left", va="top")
s2 = 31.0; g2 = (W - 6 * s2) / 5.0
for t in range(6):
    a = axat(t * (s2 + g2), 5.0, s2)
    a.imshow(ndvi[t], cmap="RdYlGn", vmin=0.0, vmax=0.9, interpolation="nearest")
    a.set_xlabel(months[t], fontsize=9, labelpad=1)
    for s in a.spines.values(): s.set_color(NAVY)
fig.savefig(os.path.join(out, "fig6-punjab.png"), dpi=300)
fig.savefig(os.path.join(out, "fig6-punjab.svg"))
print("zero counts per month", zeros, "month chosen", months[t0], "labels A6", len(np.unique(a6)), "C6", len(np.unique(c6)))
