"""Charts for the README, drawn from the output tables."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .config import OUT_DIR, ROOT

IMG = ROOT / "images"
TEXT, MUTED, GRID, BLUE, ORANGE, GREEN = "#191919", "#666666", "#e5e5e5", "#257de0", "#f47230", "#00b894"
LABEL = {"naive": "Repeat last week", "last_year": "Same week last year", "average_4": "Four-week average", "smoothing": "Exponential smoothing",
         "ml_mean": "ML model (in use)", "ml_median": "ML model, median"}


def style(ax, grid="y"):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.grid(axis=grid, color=GRID, linewidth=.8)
    ax.set_axisbelow(True)


def title(fig, main, sub):
    fig.text(.02, .965, main, fontsize=12.5, fontweight="bold", color=TEXT, va="top")
    fig.text(.02, .905, sub, fontsize=9.5, color=MUTED, va="top")


def methods():
    d = pd.read_csv(OUT_DIR / "kpi_method.csv").query("period == 'test'").sort_values("wmape", ascending=False)
    fig, axes = plt.subplots(1, 2, figsize=(9, 4), sharey=True)
    for ax, c, t, f in ((axes[0], "wmape", "Error (WMAPE), lower is better", "{:.1%}"), (axes[1], "bias", "Bias, closer to zero is better", "{:+.1%}")):
        v = d[c] * 100
        ax.barh([LABEL[m] for m in d.method], v, height=.55, color=[BLUE if m == "ml_mean" else "#b8c4d0" for m in d.method])
        pad = (max(v.max(), 0) - min(v.min(), 0)) * .02
        for y, (x, r) in enumerate(zip(v, d[c])):
            ax.text(x + (pad if x >= 0 else -pad), y, f.format(r), va="center", ha="left" if x >= 0 else "right", color=TEXT, fontsize=9.5)
        span = max(v.max(), 0) - min(v.min(), 0)
        ax.set_xlim(min(v.min(), 0) - (.3 * span if v.min() < 0 else 0), max(v.max(), 0) + .2 * span)
        style(ax, "x")
        ax.set_xticks([])
        ax.axvline(0, color=MUTED, linewidth=1)
        ax.set_title(t, fontsize=10, color=TEXT, loc="left")
    b = d.set_index("method").bias
    title(fig, "The model with the smallest error also under-forecasts the most" if d.method.iloc[-1] == "ml_median" == b.idxmin() else "Forecast error and bias by method",
          f"Last 52 weeks, 1 to 4 weeks ahead. The model in use gives up a little error for much less bias ({b['ml_mean']:+.1%} against {b['ml_median']:+.1%})")
    fig.subplots_adjust(top=.76, bottom=.06, left=.2, right=.98, wspace=.12)
    fig.savefig(IMG / "methods.png", dpi=150)


def stock():
    d, s = pd.read_csv(OUT_DIR / "stock_curve.csv"), pd.read_csv(OUT_DIR / "stock_at_fill_rate.csv").query("fill_rate == .95").set_index("method")
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for m, c in (("naive", ORANGE), ("average_4", GREEN), ("ml_mean", BLUE)):
        g = d[d.method == m]
        ax.plot(g.fill_rate * 100, g.stock_value / 1000, color=c, linewidth=2, marker="o", markersize=4, label=LABEL[m])
    ax.axvline(95, color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
    ax.set_xlabel("Fill rate: percent of units wanted that were on the shelf", color=MUTED, fontsize=9.5)
    ax.set_ylabel("Average stock, $ thousand at shelf price", color=MUTED, fontsize=9)
    style(ax)
    ax.legend(frameon=False, fontsize=9, labelcolor=TEXT, loc="upper left")
    cut = 1 - s.stock_value["ml_mean"] / s.stock_value["naive"]
    title(fig, f"For a 95% fill rate, the ML forecast needs {cut:.0%} less stock than repeating last week", "Simulated: same items, same 52 weeks, one week between order and delivery")
    fig.subplots_adjust(top=.84, bottom=.12, left=.1, right=.98)
    fig.savefig(IMG / "stock.png", dpi=150)


def exceptions():
    e, r = pd.read_csv(OUT_DIR / "exception_share.csv").sum(), pd.read_csv(OUT_DIR / "exception_reasons.csv").sort_values("error_value")
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.barh(r.reason, r.error_value / 1000, height=.55, color=BLUE)
    for y, (v, n) in enumerate(zip(r.error_value / 1000, r["items"])):
        ax.text(v + r.error_value.max() / 1000 * .01, y, f"${v:,.0f}k  ({n:,} items)", va="center", color=TEXT, fontsize=9.5)
    ax.set_xlim(0, r.error_value.max() / 1000 * 1.25)
    style(ax, "x")
    ax.set_xticks([])
    title(fig, f"{e.listed / e.series:.0%} of the items hold {e.listed_value / e.error_value:.0%} of the cost of forecast errors", "Value of forecast errors on the exception list, by likely reason. 13 reviews of 4 weeks")
    fig.subplots_adjust(top=.8, bottom=.05, left=.2, right=.98)
    fig.savefig(IMG / "exceptions.png", dpi=150)


if __name__ == "__main__":
    IMG.mkdir(exist_ok=True)
    methods(); stock(); exceptions()
