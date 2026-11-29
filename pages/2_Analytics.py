"""Analytics page — EDA-inspired charts rendered from live database data."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

from src.analytics import BasketAnalytics
from src.config import AppConfig
from src.forecast import make_forecaster
from src.pipeline import DataPipeline

st.set_page_config(page_title="Analytics", page_icon="📊", layout="wide")

# ── McKinsey palette (same as EDA notebook) ───────────────────────────────────
NAVY  = "#051C2C"
BLUE  = "#2251FF"
GREY  = "#B3B9BF"
LIGHT = "#E6E8EA"
MUTED = "#5E6A75"
SOURCE = "Source: Supermarket basket dataset — 38,765 transactions, Jan 2014–Dec 2015"

plt.rcParams.update({
    "font.family": ["Arial", "Helvetica Neue", "DejaVu Sans"],
    "font.size": 11,
    "axes.edgecolor": GREY,
    "axes.labelcolor": MUTED,
    "xtick.color": MUTED,
    "ytick.color": NAVY,
})


def frame(fig: plt.Figure, ax: plt.Axes, title: str, subtitle: str = "") -> None:
    """Action title + subtitle at top-left, source at bottom-left (McKinsey style)."""
    fig.text(0.02, 0.97, title, ha="left", va="top", fontsize=14, fontweight="bold", color=NAVY)
    if subtitle:
        fig.text(0.02, 0.89, subtitle, ha="left", va="top", fontsize=10, color=MUTED)
    fig.text(0.02, 0.02, SOURCE, ha="left", va="bottom", fontsize=8, color=MUTED)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


# ── database (cached for the app lifetime) ────────────────────────────────────

@st.cache_resource
def get_analytics() -> tuple[BasketAnalytics, AppConfig]:
    cfg = AppConfig.from_yaml("config.yaml")
    db, _ = DataPipeline(cfg).ensure_database()
    return BasketAnalytics(db), cfg


analytics, cfg = get_analytics()

# ── sidebar filters ───────────────────────────────────────────────────────────

with st.sidebar:
    st.title("📊 Analytics")
    st.divider()
    st.subheader("Filters")
    date_range = st.date_input("Date range", value=[], key="date_range")
    start = str(date_range[0]) if len(date_range) > 0 else None
    end   = str(date_range[1]) if len(date_range) > 1 else None
    year  = st.selectbox("Year",  [None, 2014, 2015], format_func=lambda x: "All" if x is None else str(x))
    month = st.selectbox("Month", [None] + list(range(1, 13)), format_func=lambda x: "All" if x is None else str(x))

# shared kwargs passed to every analytics call
F = dict(start_date=start, end_date=end, year=year, month=month)

# ── KPI row ───────────────────────────────────────────────────────────────────

@st.cache_data
def get_totals(_f: tuple) -> dict:
    return analytics.totals(**dict(_f))


st.title("📊 Analytics")
totals = get_totals(tuple(sorted(F.items())))

c1, c2, c3, c4 = st.columns(4)
c1.metric("Records",  f"{totals['records']:,}")
c2.metric("Members",  f"{totals['unique_members']:,}")
c3.metric("Items",    f"{totals['unique_items']:,}")
c4.metric("Baskets",  f"{totals['baskets']:,}")

st.divider()

# ── 01 Top items ──────────────────────────────────────────────────────────────

st.subheader("01 — Most popular items")

@st.cache_data
def get_items(_f: tuple) -> pd.DataFrame:
    return analytics.item_frequency(**dict(_f))


item_df = get_items(tuple(sorted(F.items())))

if not item_df.empty:
    top10 = item_df.head(10).iloc[::-1]           # reverse so longest bar is at top
    pct   = top10["frequency"] / item_df["frequency"].sum() * 100

    fig, ax = plt.subplots(figsize=(10, 5.5))
    fig.subplots_adjust(left=0.22, right=0.93, top=0.80, bottom=0.10)
    colors = [BLUE if name == "whole milk" else GREY for name in top10["item_name"]]
    ax.barh(top10["item_name"], top10["frequency"], color=colors, height=0.65)
    for i, (v, p) in enumerate(zip(top10["frequency"], pct)):
        ax.text(v + 15, i, f"{v:,}  ({p:.1f}%)", va="center", fontsize=10, color=NAVY)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, top10["frequency"].max() * 1.25)
    top_item = top10.iloc[-1]
    top_pct  = pct.iloc[-1]
    frame(fig, ax,
          f"'{top_item['item_name']}' is the #1 product, bought {top_item['frequency']:,} times ({top_pct:.1f}% of all purchases)",
          "Items sold — top 10 of 167 products (count and share of all purchases)")
    st.pyplot(fig)
    plt.close(fig)
else:
    st.info("No items match the current filters.")

st.divider()

# ── 02 Monthly trend ──────────────────────────────────────────────────────────

st.subheader("02 — Monthly basket activity")

@st.cache_data
def get_monthly(_f: tuple) -> pd.DataFrame:
    return analytics.basket_activity_over_time("month", **dict(_f))


time_df = get_monthly(tuple(sorted(F.items())))

if not time_df.empty:
    time_df["year"]  = time_df["period"].str[:4].astype(int)
    time_df["month_num"] = time_df["period"].str[5:].astype(int)
    monthly = time_df.pivot_table(index="month_num", columns="year", values="baskets", aggfunc="sum")
    months_abbr = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    fig, ax = plt.subplots(figsize=(10, 5.5))
    fig.subplots_adjust(left=0.07, right=0.88, top=0.80, bottom=0.14)

    year_colors = {2014: GREY, 2015: BLUE}
    for yr in sorted(monthly.columns):
        col = year_colors.get(yr, MUTED)
        series = monthly[yr].reindex(range(1, 13))
        ax.plot(series.index, series.values, color=col, linewidth=2.4,
                marker="o", markersize=5, label=str(yr))
        last_val = series.dropna().iloc[-1]
        last_idx = series.dropna().index[-1]
        ax.text(last_idx + 0.2, last_val, str(yr), va="center", fontsize=11,
                color=col, fontweight="bold")

    ax.set_xticks(range(1, 13), months_abbr)
    ax.tick_params(axis="x", length=0)
    ax.set_yticks([0, 200, 400, 600])
    ax.tick_params(axis="y", length=0, labelcolor=MUTED)
    ax.grid(axis="y", color=LIGHT, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines["bottom"].set_color(LIGHT)

    if 2014 in monthly.columns and 2015 in monthly.columns:
        avg14 = monthly[2014].mean()
        avg15 = monthly[2015].mean()
        chg   = (avg15 / avg14 - 1) * 100
        title = f"Monthly baskets {'fell' if chg < 0 else 'rose'} {abs(chg):.0f}% in 2015 vs 2014"
    else:
        title = "Monthly basket activity"

    frame(fig, ax, title, "Number of baskets per month")
    st.pyplot(fig)
    plt.close(fig)
else:
    st.info("No time data for the current filters.")

st.divider()

# ── 03 Member activity ────────────────────────────────────────────────────────

st.subheader("03 — Member activity")

@st.cache_data
def get_members(_f: tuple) -> pd.DataFrame:
    return analytics.member_activity(**dict(_f))


member_df = get_members(tuple(sorted(F.items())))

if not member_df.empty:
    col_left, col_right = st.columns(2)

    # 3a — Top 10 members (barh)
    with col_left:
        top10m = member_df.head(10).iloc[::-1]
        avg    = member_df["total_purchases"].mean()

        fig, ax = plt.subplots(figsize=(8, 5))
        fig.subplots_adjust(left=0.14, right=0.95, top=0.80, bottom=0.10)
        colors = [BLUE if v == top10m["total_purchases"].max() else GREY
                  for v in top10m["total_purchases"]]
        ax.barh([f"#{int(m)}" for m in top10m["member_number"]],
                top10m["total_purchases"], color=colors, height=0.65)
        for i, v in enumerate(top10m["total_purchases"]):
            ax.text(v + 0.5, i, str(int(v)), va="center", fontsize=10, color=NAVY,
                    fontweight="bold" if v == top10m["total_purchases"].max() else "normal")
        ax.axvline(avg, color=NAVY, linewidth=1, linestyle=(0, (3, 3)))
        ax.text(avg + 0.3, len(top10m) - 0.4, f"Avg: {avg:.1f}", fontsize=9, color=NAVY)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.set_xlim(0, top10m["total_purchases"].max() * 1.25)
        frame(fig, ax,
              f"Top member bought {int(top10m['total_purchases'].max())} items — {top10m['total_purchases'].max() / avg:.1f}× average",
              "Items purchased, top 10 members")
        st.pyplot(fig)
        plt.close(fig)

    # 3b — Shopping trips distribution (bar)
    with col_right:
        trips = member_df["baskets"].value_counts().sort_index()
        share = trips / trips.sum() * 100

        fig, ax = plt.subplots(figsize=(8, 5))
        fig.subplots_adjust(left=0.05, right=0.97, top=0.80, bottom=0.16)
        core = share.index.isin([2, 3, 4])
        ax.bar(share.index, share.values,
               color=[BLUE if c else GREY for c in core], width=0.7)
        for k, s in share.items():
            ax.text(k, s + 0.5, f"{s:.0f}%" if s >= 1 else "<1%",
                    ha="center", fontsize=9, color=NAVY)
        ax.set_xticks(share.index)
        ax.set_yticks([])
        ax.set_xlabel("Shopping trips per member")
        ax.tick_params(axis="x", length=0)
        core_total = share[core].sum() if core.any() else 0
        frame(fig, ax,
              f"Most members shop only 2–4 times ({core_total:.0f}% of members)",
              "Share of members by number of shopping trips, %")
        st.pyplot(fig)
        plt.close(fig)
else:
    st.info("No member data for the current filters.")

st.divider()

# ── 04 Basket size distribution ───────────────────────────────────────────────

st.subheader("04 — Basket size distribution")

@st.cache_data
def get_sizes(_f: tuple) -> pd.DataFrame:
    return analytics.basket_size_distribution(**dict(_f))


size_df = get_sizes(tuple(sorted(F.items())))

if not size_df.empty:
    fig, ax = plt.subplots(figsize=(10, 4.5))
    fig.subplots_adjust(left=0.05, right=0.97, top=0.80, bottom=0.14)
    mode_size = int(size_df.loc[size_df["basket_count"].idxmax(), "distinct_items"])
    colors = [BLUE if s == mode_size else GREY for s in size_df["distinct_items"]]
    ax.bar(size_df["distinct_items"], size_df["basket_count"], color=colors, width=0.75)
    for _, row in size_df.iterrows():
        ax.text(row["distinct_items"], row["basket_count"] + 20,
                f"{int(row['basket_count']):,}", ha="center", fontsize=9, color=NAVY)
    ax.set_xlabel("Distinct items in basket")
    ax.set_yticks([])
    ax.tick_params(axis="x", length=0)
    ax.spines["bottom"].set_color(LIGHT)
    mean_size = float((size_df["distinct_items"] * size_df["basket_count"]).sum() /
                      size_df["basket_count"].sum())
    frame(fig, ax,
          f"Most baskets contain {mode_size} item(s); average basket size is {mean_size:.1f} items",
          "Number of baskets by size (distinct items in basket)")
    st.pyplot(fig)
    plt.close(fig)
else:
    st.info("No data for the current filters.")

st.divider()

# ── 05 Item associations ──────────────────────────────────────────────────────

st.subheader("05 — Item associations")
col_a, col_b = st.columns([1, 1])

with col_a:
    top_k = st.slider("Top pairs", 5, 25, 15, key="top_pairs")

@st.cache_data
def get_pairs(_f: tuple, k: int) -> pd.DataFrame:
    return analytics.common_pairs(top_k=k, **dict(_f))

@st.cache_data
def get_items_list(_f: tuple) -> list[str]:
    return analytics.item_frequency(**dict(_f))["item_name"].tolist()


pairs_df = get_pairs(tuple(sorted(F.items())), top_k)
items_list = get_items_list(tuple(sorted(F.items())))

left, right = st.columns(2)

with left:
    st.caption("Common item pairs (by support %)")
    if not pairs_df.empty:
        d = pairs_df.head(top_k).copy()
        d["pair"] = d["item_a"] + " + " + d["item_b"]

        fig, ax = plt.subplots(figsize=(8, 5.5))
        fig.subplots_adjust(left=0.35, right=0.95, top=0.80, bottom=0.10)
        ax.barh(d["pair"], d["support"] * 100, color=BLUE, height=0.65)
        for i, v in enumerate(d["support"] * 100):
            ax.text(v + 0.02, i, f"{v:.2f}%", va="center", fontsize=9, color=NAVY)
        ax.set_xlabel("Support (%)")
        ax.tick_params(axis="y", length=0)
        ax.set_xticks([])
        top_pair = d.iloc[-1]
        frame(fig, ax,
              f"Top pair: {top_pair['item_a']} + {top_pair['item_b']}",
              f"Item pairs by share of baskets containing both items (top {top_k})")
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("Not enough data for pair analysis.")

with right:
    selected = st.selectbox("Also-bought: select item", items_list, key="also_item")

    @st.cache_data
    def get_also(_item: str, _f: tuple) -> pd.DataFrame:
        return analytics.also_bought(_item, **dict(_f))

    also_df = get_also(selected, tuple(sorted(F.items())))
    st.caption(f"What people buy with '{selected}'")
    if not also_df.empty:
        d = also_df.head(10).iloc[::-1]
        fig, ax = plt.subplots(figsize=(8, 5.5))
        fig.subplots_adjust(left=0.3, right=0.95, top=0.80, bottom=0.10)
        ax.barh(d["item_name"], d["share"] * 100, color=BLUE, height=0.65)
        for i, v in enumerate(d["share"] * 100):
            ax.text(v + 0.3, i, f"{v:.1f}%", va="center", fontsize=9, color=NAVY)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.set_xlim(0, d["share"].max() * 100 * 1.3)
        frame(fig, ax,
              f"Customers who bought '{selected}' also bought…",
              "Share of baskets containing both items")
        st.pyplot(fig)
        plt.close(fig)
    else:
        st.info("No co-purchase data for this item.")

st.divider()

# ── 06 Forecast ───────────────────────────────────────────────────────────────

st.subheader("06 — Basket forecast")

@st.cache_data
def get_forecast_series(_f: tuple) -> pd.Series:
    df = analytics.monthly_basket_counts(**dict(_f))
    return df.set_index("period")["baskets"].astype(float)


series = get_forecast_series(tuple(sorted(F.items())))

if len(series) >= 6:
    horizon = st.slider("Forecast horizon (months)", 1, 6, int(cfg.forecast_horizon))
    forecaster = make_forecaster(cfg.forecast_method)
    fc, lo, hi = forecaster.fit_predict(series, horizon)
    mape = forecaster.backtest_mape(series)

    fig, ax = plt.subplots(figsize=(10, 5))
    fig.subplots_adjust(left=0.07, right=0.98, top=0.80, bottom=0.14)
    h = len(series)
    ax.plot(range(h), series.values, color=NAVY, linewidth=2, label="Historical")
    fc_x = range(h - 1, h + len(fc))
    ax.plot(fc_x, [series.iloc[-1]] + list(fc.values),
            color=BLUE, linestyle="--", linewidth=2, label="Forecast")
    ax.fill_between(range(h, h + len(fc)), lo.values, hi.values,
                    alpha=0.15, color=BLUE, label="80% interval")
    all_labels = list(series.index) + list(fc.index)
    step = max(1, len(all_labels) // 12)
    ax.set_xticks(range(0, len(all_labels), step))
    ax.set_xticklabels(all_labels[::step], rotation=45, ha="right", fontsize=9)
    ax.set_yticks([0, 200, 400, 600])
    ax.tick_params(axis="y", length=0, labelcolor=MUTED)
    ax.grid(axis="y", color=LIGHT, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(fontsize=9, frameon=False)
    mape_str = f"{mape:.1f}%" if str(mape) != "nan" else "N/A"
    frame(fig, ax,
          f"Forecast: {int(fc.iloc[0]):,} baskets next month (back-test MAPE: {mape_str})",
          f"Monthly basket counts + {horizon}-month forecast using {cfg.forecast_method}")
    st.pyplot(fig)
    plt.close(fig)
else:
    st.info("Need at least 6 months of data to build a forecast.")
