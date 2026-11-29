"""McKinsey-style chart options for the basket report.
Style: an 'action title' that states the insight, one highlight colour, everything else grey,
direct labels instead of axes/gridlines, and a source line."""
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path

CSV = "data/raw/Supermarket_dataset_PAI.csv"   # run from the project folder
OUT = Path("exports")
OUT.mkdir(exist_ok=True)

NAVY, BLUE, GREY, LIGHT, INK, MUTED = "#051C2C", "#2251FF", "#B3B9BF", "#E6E8EA", "#051C2C", "#5E6A75"
plt.rcParams.update({
    "font.family": ["Arial", "Helvetica Neue", "Inter", "DejaVu Sans"],
    "font.size": 11, "axes.edgecolor": GREY, "axes.labelcolor": MUTED,
    "xtick.color": MUTED, "ytick.color": INK,
})
SOURCE = "Source: Supermarket basket dataset, 38,765 transactions, Jan 2014–Dec 2015"

# ---------- data ----------
df = pd.read_csv(CSV)
df["Date"] = pd.to_datetime(df["Date"], format="%d-%m-%Y")
df["item"] = df["itemDescription"].apply(lambda n: " ".join(str(n).split()).lower())
df = df.groupby(["Member_number", "Date", "item"]).size().rename("quantity").reset_index()
df["basket_key"] = df["Member_number"].astype(str) + "|" + df["Date"].dt.strftime("%Y-%m-%d")


def frame(fig, ax, title, subtitle):
    """Action title + subtitle at top-left, source at bottom-left, no chart junk."""
    fig.text(0.02, 0.97, title, ha="left", va="top", fontsize=16, fontweight="bold", color=INK)
    fig.text(0.02, 0.885, subtitle, ha="left", va="top", fontsize=11, color=MUTED)
    fig.text(0.02, 0.02, SOURCE, ha="left", va="bottom", fontsize=8.5, color=MUTED)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)


# ---------- A: top members, horizontal bars ----------
per_member = df.groupby("Member_number")["quantity"].sum()
top = per_member.sort_values(ascending=False).head(10)[::-1]
mean = per_member.mean()
fig, ax = plt.subplots(figsize=(10, 6))
fig.subplots_adjust(left=0.12, right=0.95, top=0.80, bottom=0.10)
colors = [BLUE if v == top.max() else GREY for v in top.values]
ax.barh([f"#{m}" for m in top.index], top.values, color=colors, height=0.62)
for i, v in enumerate(top.values):
    ax.text(v + 0.4, i, f"{v}", va="center", fontsize=11, color=INK, fontweight="bold" if v == top.max() else "normal")
ax.axvline(mean, color=NAVY, linewidth=1, linestyle=(0, (3, 3)))
ax.text(mean + 0.3, len(top) - 0.45, f"Average member: {mean:.1f}", fontsize=9.5, color=NAVY, va="bottom")
ax.set_xticks([]); ax.spines["bottom"].set_visible(False)
ax.tick_params(axis="y", length=0)
frame(fig, ax, f"The top member bought {top.max()} items, {top.max() / mean:.1f}× the average member",
      "Items bought per member, top 10 of 3,898 members")
fig.savefig(OUT / "A_top_members.png", dpi=300)

# ---------- B: distribution of shopping trips ----------
trips = df.groupby("Member_number")["basket_key"].nunique().value_counts().sort_index()
share = trips / trips.sum() * 100
fig, ax = plt.subplots(figsize=(10, 6))
fig.subplots_adjust(left=0.05, right=0.97, top=0.80, bottom=0.14)
core = share.index.isin([2, 3, 4])
ax.bar(share.index, share.values, color=[BLUE if c else GREY for c in core], width=0.68)
for k, s in share.items():
    ax.text(k, s + 0.5, f"{s:.0f}%" if s >= 1 else "<1%", ha="center", fontsize=10, color=INK)
ax.set_xticks(share.index); ax.set_yticks([])
ax.set_xlabel("Shopping trips per member (2014–2015)")
ax.tick_params(axis="x", length=0)
frame(fig, ax, f"Most members shop only 2–4 times over two years ({share[core].sum():.0f}% of members)",
      "Share of members by number of shopping trips, %")
fig.savefig(OUT / "B_trips_distribution.png", dpi=300)

# ---------- C: top items with share of all items ----------
items = df.groupby("item")["quantity"].sum().sort_values(ascending=False)
top_items = items.head(10)[::-1]
pct = top_items / items.sum() * 100
fig, ax = plt.subplots(figsize=(10, 6))
fig.subplots_adjust(left=0.2, right=0.93, top=0.80, bottom=0.10)
ax.barh(top_items.index, top_items.values, color=[BLUE if i == "whole milk" else GREY for i in top_items.index], height=0.62)
for i, (v, p) in enumerate(zip(top_items.values, pct.values)):
    ax.text(v + 25, i, f"{v:,}  ({p:.1f}%)", va="center", fontsize=10.5, color=INK)
ax.set_xticks([]); ax.spines["bottom"].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.set_xlim(0, top_items.max() * 1.22)
frame(fig, ax, f"Whole milk is the most purchased item, {pct['whole milk']:.1f}% of everything sold",
      "Items sold, top 10 of 167 products (count and share of all items)")
fig.savefig(OUT / "C_top_items.png", dpi=300)

# ---------- D: monthly baskets, 2014 vs 2015 ----------
m = df.drop_duplicates("basket_key").assign(year=lambda d: d["Date"].dt.year, month=lambda d: d["Date"].dt.month)
monthly = m.groupby(["year", "month"]).size().unstack(0)
avg = monthly.mean()
fig, ax = plt.subplots(figsize=(10, 6))
fig.subplots_adjust(left=0.07, right=0.88, top=0.80, bottom=0.12)
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ax.plot(monthly.index, monthly[2014], color=GREY, linewidth=2.2, marker="o", markersize=5)
ax.plot(monthly.index, monthly[2015], color=BLUE, linewidth=2.6, marker="o", markersize=5)
ax.text(12.25, monthly[2014].iloc[-1], "2014", va="center", fontsize=11, color=MUTED, fontweight="bold")
ax.text(12.25, monthly[2015].iloc[-1], "2015", va="center", fontsize=11, color=BLUE, fontweight="bold")
ax.set_xticks(range(1, 13), months); ax.tick_params(axis="x", length=0)
ax.set_yticks([]); ax.spines["bottom"].set_color(LIGHT)
for yr, col in ((2014, MUTED), (2015, BLUE)):
    ax.axhline(avg[yr], color=col, linewidth=0.8, linestyle=(0, (2, 3)))
ax.set_ylim(0, monthly.max().max() * 1.15)          # zero baseline: honest size of the drop
ax.set_yticks([0, 200, 400, 600]); ax.tick_params(axis="y", length=0, labelcolor=MUTED)
ax.grid(axis="y", color=LIGHT, linewidth=0.8); ax.set_axisbelow(True)
ax.text(0.55, avg[2014] + 12, f"2014 avg {avg[2014]:.0f}", fontsize=9, color=MUTED, va="bottom")
ax.text(0.55, avg[2015] - 12, f"2015 avg {avg[2015]:.0f}", fontsize=9, color=BLUE, va="top")
drop = (avg[2015] / avg[2014] - 1) * 100
frame(fig, ax, f"Monthly baskets fell {abs(drop):.0f}% in 2015 compared with 2014",
      "Number of baskets per month")
fig.savefig(OUT / "D_monthly_baskets.png", dpi=300)
print("Saved 4 charts to", OUT)
