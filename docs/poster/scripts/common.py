"""Shared poster palette and matplotlib style (poster figures)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

NAVY = "#1B2A4A"
TEAL = "#1F7A7A"
PURPLE = "#5B3F8C"
GREY = "#F2F4F7"
MM = 1 / 25.4


def style():
    plt.rcParams.update({
        "font.family": ["Liberation Sans", "DejaVu Sans"],
        "font.size": 12,
        "axes.unicode_minus": True,
        "svg.fonttype": "none",
    })
