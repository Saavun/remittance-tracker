"""Draw the charts in charts/ from data/quotes.csv."""
import csv
from datetime import date, datetime, timedelta
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

ROOT = Path(__file__).parent
AMOUNT = 500
BG, INK, MUTED, GRID, GREEN, SAND = "#f7f5ef", "#161a17", "#6d726c", "#e3e0d6", "#1f6f54", "#d9a35b"
COLORS = {"wise": "#1f6f54", "remitly": "#3457c9", "western-union": "#b8860b", "xoom": "#7b4bb3",
          "world-remit": "#c2497a", "ofx": "#3d8ea6", "wells-fargo": "#b4432f"}

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
    "axes.edgecolor": GRID, "font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
})


def load():
    with (ROOT / "data" / "quotes.csv").open(newline="") as f:
        return list(csv.DictReader(f))


def fresh(r):
    """A quote older than 36 hours at collection time is stale."""
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    return datetime.strptime(r["collected_at"], fmt) - datetime.strptime(r["quoted_at"], fmt) <= timedelta(hours=36)


def title(ax, head, sub):
    ax.set_title(head, loc="left", fontsize=17, fontweight="bold", pad=30)
    ax.text(0, 1.03, sub, transform=ax.transAxes, color=MUTED, fontsize=11)


def cost_today(rows):
    day = max(r["date"] for r in rows)
    today = sorted((r for r in rows if r["date"] == day and int(r["amount_usd"]) == AMOUNT),
                   key=lambda r: float(r["total_cost_usd"]), reverse=True)
    names = [r["provider_name"] + ("" if fresh(r) else " (old quote)") for r in today]
    fee = [float(r["fee_cost_usd"]) for r in today]
    fx = [float(r["fx_cost_usd"]) for r in today]
    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.barh(names, fee, color=SAND, label="Fee")
    ax.barh(names, fx, left=fee, color=GREEN, label="Hidden in the exchange rate")
    top = max(a + b for a, b in zip(fee, fx))
    for i, (a, b) in enumerate(zip(fee, fx)):
        ax.text(a + b + top * 0.012, i, f"${a + b:,.2f}", va="center", fontsize=11)
    ax.set_xlim(0, top * 1.12)
    ax.tick_params(length=0)
    ax.spines["left"].set_visible(False)
    ax.legend(frameon=False, loc="upper right")
    title(ax, f"What it really costs to send ${AMOUNT}", f"US to India, {date.fromisoformat(day):%b %-d, %Y}")
    fig.tight_layout()
    fig.savefig(ROOT / "charts" / "cost_today.png", dpi=160)
    plt.close(fig)


def cost_over_time(rows):
    days = sorted({r["date"] for r in rows})
    fig, ax = plt.subplots(figsize=(10, 5.4))
    for key, color in COLORS.items():
        pts = [r for r in rows if r["provider"] == key and int(r["amount_usd"]) == AMOUNT and fresh(r)]
        if pts:
            ax.plot([date.fromisoformat(r["date"]) for r in pts], [float(r["total_cost_usd"]) for r in pts],
                    color=color, marker="o", markersize=4, linewidth=2, label=pts[0]["provider_name"])
    if len(days) < 8:
        first = date.fromisoformat(days[0])
        ax.set_xlim(first - timedelta(days=1), first + timedelta(days=7))
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=4, maxticks=8))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %-d"))
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", color=GRID)
    ax.tick_params(length=0)
    ax.legend(frameon=False, loc="center left", bbox_to_anchor=(1, 0.5))
    count = f"{len(days)} day" + ("s" if len(days) != 1 else "")
    title(ax, f"Real cost of sending ${AMOUNT}, day by day", f"US dollars. {count} collected so far.")
    fig.tight_layout()
    fig.savefig(ROOT / "charts" / "cost_over_time.png", dpi=160)
    plt.close(fig)


def fee_and_margin(rows):
    fig, axes = plt.subplots(2, 1, figsize=(10, 7.5), sharex=True)
    days = sorted({r["date"] for r in rows})
    for key, color in COLORS.items():
        pts = [r for r in rows if r["provider"] == key and int(r["amount_usd"]) == AMOUNT and fresh(r)]
        if not pts:
            continue
        x = [date.fromisoformat(r["date"]) for r in pts]
        axes[0].plot(x, [float(r["fee_usd"]) for r in pts], color=color, marker="o", markersize=4, label=pts[0]["provider_name"])
        axes[1].plot(x, [(1 - float(r["rate"]) / float(r["mid_rate"])) * 100 for r in pts], color=color, marker="o", markersize=4)
    for ax, name in zip(axes, ["Fee (US dollars)", "Hidden margin (%)"]):
        ax.set_title(name, loc="left", fontweight="bold")
        ax.set_ylim(bottom=-0.2)
        ax.grid(axis="y", color=GRID)
        ax.tick_params(length=0)
    if len(days) < 8:
        first = date.fromisoformat(days[0])
        axes[1].set_xlim(first - timedelta(days=1), first + timedelta(days=7))
    axes[1].xaxis.set_major_locator(mdates.AutoDateLocator(minticks=4, maxticks=8))
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%b %-d"))
    axes[0].legend(frameon=False, loc="center left", bbox_to_anchor=(1, 0))
    fig.tight_layout()
    fig.savefig(ROOT / "charts" / "fee_and_margin.png", dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    data = load()
    (ROOT / "charts").mkdir(exist_ok=True)
    cost_today(data)
    cost_over_time(data)
    fee_and_margin(data)
    print("charts updated")
