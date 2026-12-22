"""Charts for the unit-economics section (M2).

Reads the tables written by run_pipeline.py (outputs/unit_economics/*.csv) and saves
SVG figures to report/figures/. Run after run_pipeline.py:
    python src/charts_unit_economics.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "unit_economics"
FIG = ROOT / "report" / "figures"

# palette: reference categorical slots 1-2, neutral grays for costs and text
BLUE, ORANGE = "#257de0", "#f47230"
COST_GRAY, TEXT, TEXT2, GRID = "#b8b8b8", "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "none",
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.spines.top": False, "axes.spines.right": False,
})


def waterfall(ax, title, steps):
    """steps: list of (label, value, kind) with kind in {'total', 'cost'}."""
    running, x = 0.0, 0
    for label, value, kind in steps:
        if kind == "total":
            bottom, height, color = 0, value, BLUE
            running = value
        else:
            bottom, height, color = running + value, -value, COST_GRAY
            running += value
        ax.bar(x, height, bottom=bottom, color=color, width=0.62, edgecolor="white", linewidth=2)
        top, low = max(bottom, bottom + height), min(bottom, bottom + height)
        if abs(value) >= 0.5:  # no label for a zero step
            txt = f"{value:+.0f}" if kind == "cost" else f"{value:.0f}"
            if kind == "total" and value < 0:  # negative result: label under the bar
                ax.text(x, low - 3, txt, ha="center", va="top", color=TEXT, fontsize=9)
            else:
                ax.text(x, top + 3, txt, ha="center", va="bottom", color=TEXT, fontsize=9)
        x += 1
    ax.axhline(0, color=TEXT2, linewidth=1)
    ax.set_xticks(range(len(steps)), [s[0] for s in steps], fontsize=8.5)
    ax.set_title(title, loc="left", color=TEXT, fontsize=11)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    band = pd.read_csv(TABLES / "econ_by_band_per_order.csv").set_index("hour_band")
    night, day = band.loc["1 Night (00-04)"], band.loc["All day (06-24)"]

    # 1) margin build-up per order, night vs day (two small waterfalls, same y-scale)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, row, title in [(axes[0], day, "Day order (06-24): +Rs %.0f" % day.cm_per_order),
                           (axes[1], night, "Night order (00-04): Rs %.0f" % night.cm_per_order)]:
        waterfall(ax, title, [
            ("Net\nrevenue", row.net_revenue_per_order, "total"),
            ("Rider", -row.rider_cost_per_order, "cost"),
            ("Packaging", -row.packaging_per_order, "cost"),
            ("Night\nstore", -row.store_cost_per_order, "cost"),
            ("Contribution\nmargin", row.cm_per_order, "total"),
        ])
    axes[0].set_ylabel("Rs per delivered order")
    axes[0].set_ylim(-45, 155)
    fig.suptitle("Night orders lose Rs 24 each; the night store cost is what tips them negative",
                 x=0.01, ha="left", color=TEXT, fontsize=12, fontweight="bold")
    fig.text(0.01, 0.005, "Post-launch, 28 Sep - 22 Nov 2026. Net revenue = 22% x (GMV - refund - discount) + delivery fee.",
             color=TEXT2, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(FIG / "m2_margin_buildup.svg", metadata={"Date": None})
    plt.close(fig)

    # 2) night CM per order by city and experiment group
    cg = pd.read_csv(TABLES / "econ_night_city_group.csv")
    p = cg.pivot(index="city", columns="experiment_group", values="cm_per_order")
    p = p.loc[["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]]
    fig, ax = plt.subplots(figsize=(8, 4))
    w = 0.36
    for i, (grp, color, name) in enumerate([("control", BLUE, "Control (pays Rs 25 night fee)"),
                                            ("free_delivery", ORANGE, "Free delivery (Rs 0)")]):
        xs = [k + (i - 0.5) * (w + 0.04) for k in range(len(p))]
        ax.bar(xs, p[grp], width=w, color=color, label=name, edgecolor="white", linewidth=2)
        for x, v in zip(xs, p[grp]):
            ax.text(x, v + (2 if v >= 0 else -2), f"{v:+.0f}", ha="center",
                    va="bottom" if v >= 0 else "top", color=TEXT, fontsize=9)
    ax.axhline(0, color=TEXT2, linewidth=1)
    ax.set_xticks(range(len(p)), p.index)
    ax.set_ylabel("Night contribution margin, Rs per order")
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_ylim(-75, 18)
    ax.legend(frameon=False, loc="lower left")
    ax.set_title("Only Bengaluru and Mumbai nights break even, and only when the Rs 25 fee is charged",
                 loc="left", color=TEXT, fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "m2_night_cm_city_group.svg", metadata={"Date": None})
    plt.close(fig)

    # 3) orders per store-night vs break-even
    city = pd.read_csv(TABLES / "econ_by_city.csv")
    city = city[city.period == "Night (00-04)"].set_index("city").loc[["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]]
    be = pd.read_csv(TABLES / "night_breakeven.csv").set_index("experiment_group")
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(range(len(city)), city.orders_per_store_night, width=0.55, color=BLUE, edgecolor="white", linewidth=2)
    for x, v in enumerate(city.orders_per_store_night):
        ax.text(x, v + 1, f"{v:.0f}", ha="center", va="bottom", color=TEXT, fontsize=9)
    for key, label in [("control", "break-even if Rs 25 fee charged"),
                       ("all", "break-even at today's fee mix"),
                       ("free_delivery", "break-even if delivery is free")]:
        y = be.loc[key, "breakeven_orders_per_store_night"]
        ax.axhline(y, color=TEXT2, linewidth=1.2, linestyle=(0, (4, 3)))
        ax.text(len(city) - 0.55, y + 1, f"{label}: {y:.0f}", ha="right", va="bottom", color=TEXT2, fontsize=8.5)
    ax.set_xticks(range(len(city)), city.index)
    ax.set_ylabel("Delivered orders per store per night")
    ax.set_ylim(0, 75)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title("No city reaches today's break-even (50); Gurugram and Hyderabad are at half", loc="left", color=TEXT, fontsize=11)
    fig.tight_layout()
    fig.savefig(FIG / "m2_breakeven_city.svg", metadata={"Date": None})
    plt.close(fig)

    print("saved:", sorted(p.name for p in FIG.glob("m2_*.svg")))


if __name__ == "__main__":
    main()
