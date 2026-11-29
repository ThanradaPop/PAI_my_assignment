"""Filterable analytics dashboard — Plotly interactive charts."""

import networkx as nx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.analytics import BasketAnalytics
from src.config import AppConfig
from src.forecast import make_forecaster
from src.pipeline import DataPipeline

st.set_page_config(page_title="Analytics Report", page_icon="📊", layout="wide")

st.markdown("""
<style>
[data-testid="stSidebar"]        { display: none !important; }
[data-testid="collapsedControl"] { display: none !important; }
</style>""", unsafe_allow_html=True)

# ── colour palette ────────────────────────────────────────────────────────────

NAVY  = "#051C2C"
BLUE  = "#2251FF"
TEAL  = "#0F9D8A"
AMBER = "#E07B00"
GREY  = "#B3B9BF"
LIGHT = "#E6E8EA"
MUTED = "#5E6A75"
RED   = "#C0392B"


def _layout(**extra) -> dict:
    """Base Plotly layout — white background, light grid, navy font."""
    base = dict(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Inter, Arial, sans-serif", size=13, color=NAVY),
        margin=dict(l=20, r=20, t=50, b=30),
        xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=MUTED)),
        yaxis=dict(showgrid=True, gridcolor=LIGHT, zeroline=False, tickfont=dict(color=MUTED)),
        hoverlabel=dict(bgcolor="white", font_size=13),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    base.update(extra)
    return base


def section_badge(label: str, color: str) -> None:
    st.markdown(f"""
<div style="display:inline-block;background:{color};color:white;
     padding:0.3rem 1.1rem;border-radius:6px;font-weight:700;
     font-size:1rem;margin:1.4rem 0 0.6rem 0;letter-spacing:0.02em">
  ★ {label}
</div>""", unsafe_allow_html=True)


# ── shared resource ───────────────────────────────────────────────────────────

@st.cache_resource
def get_analytics() -> tuple[BasketAnalytics, AppConfig]:
    cfg = AppConfig.from_yaml("config.yaml")
    db, _ = DataPipeline(cfg).ensure_database()
    return BasketAnalytics(db), cfg


analytics, cfg = get_analytics()

# ── header + back ─────────────────────────────────────────────────────────────

col_title, col_back = st.columns([6, 1])
with col_title:
    st.markdown(f"""
<h1 style="font-size:1.6rem;font-weight:800;color:{NAVY};margin-bottom:0">
  📊 Analytics Dashboard
</h1>""", unsafe_allow_html=True)
with col_back:
    st.page_link("app.py", label="← Back")

# ── filter bar ────────────────────────────────────────────────────────────────

with st.expander("🔽 Filters", expanded=False):
    f1, f2, f3 = st.columns([3, 1, 1])
    date_range = f1.date_input("Date range", value=[], key="rpt_date")
    start = str(date_range[0]) if len(date_range) > 0 else None
    end   = str(date_range[1]) if len(date_range) > 1 else None
    year  = f2.selectbox("Year",  [None, 2014, 2015],
                         format_func=lambda x: "All" if x is None else str(x), key="rpt_year")
    month = f3.selectbox("Month", [None] + list(range(1, 13)),
                         format_func=lambda x: "All" if x is None else str(x), key="rpt_month")

F  = dict(start_date=start, end_date=end, year=year, month=month)
_f = tuple(sorted(F.items()))

# ── KPI row ───────────────────────────────────────────────────────────────────

@st.cache_data
def get_totals(f: tuple) -> dict:
    return analytics.totals(**dict(f))

@st.cache_data
def get_avg_basket(f: tuple) -> float:
    df = analytics.basket_size_distribution(**dict(f))
    if df.empty:
        return 0.0
    return float((df["distinct_items"] * df["basket_count"]).sum() / df["basket_count"].sum())


totals  = get_totals(_f)
avg_bsz = get_avg_basket(_f)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Transactions", f"{totals['records']:,}")
k2.metric("Members",      f"{totals['unique_members']:,}")
k3.metric("Items",        f"{totals['unique_items']:,}")
k4.metric("Baskets",      f"{totals['baskets']:,}")
k5.metric("Avg basket",   f"{avg_bsz:.1f} items")

st.divider()

# ═════════════════════════════════════════════════════════════════════════════
# ★ Purchasing Behavior
# ═════════════════════════════════════════════════════════════════════════════

section_badge("Purchasing Behavior", NAVY)

@st.cache_data
def get_sizes(f: tuple) -> pd.DataFrame:
    return analytics.basket_size_distribution(**dict(f))

@st.cache_data
def get_monthly(f: tuple) -> pd.DataFrame:
    return analytics.basket_activity_over_time("month", **dict(f))

@st.cache_data
def get_dow(f: tuple) -> pd.DataFrame:
    return analytics.day_of_week_activity(**dict(f))


size_df = get_sizes(_f)
time_df = get_monthly(_f)
dow_df  = get_dow(_f)

pb1, pb2 = st.columns(2)

# Basket size distribution
with pb1:
    if not size_df.empty:
        mode_size = int(size_df.loc[size_df["basket_count"].idxmax(), "distinct_items"])
        colors = [BLUE if s == mode_size else GREY for s in size_df["distinct_items"]]
        fig = go.Figure(go.Bar(
            x=size_df["distinct_items"],
            y=size_df["basket_count"],
            marker_color=colors,
            text=size_df["basket_count"].apply(lambda v: f"{v:,}"),
            textposition="outside",
            hovertemplate="<b>%{x} item(s)</b><br>%{y:,} baskets<extra></extra>",
        ))
        fig.update_layout(
            **_layout(title=dict(text=f"Most baskets have <b>{mode_size}</b> distinct item(s)", font_size=14)),
            xaxis_title="Items per basket",
        )
        fig.update_yaxes(showticklabels=False)
        st.plotly_chart(fig, width="stretch", key="chart_size")

# Day-of-week activity
with pb2:
    if not dow_df.empty:
        peak = dow_df.loc[dow_df["baskets"].idxmax(), "day_of_week"]
        colors_d = [BLUE if d == peak else GREY for d in dow_df["day_of_week"]]
        fig = go.Figure(go.Bar(
            x=dow_df["day_of_week"],
            y=dow_df["baskets"],
            marker_color=colors_d,
            text=dow_df["baskets"].apply(lambda v: f"{v:,}"),
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>%{y:,} baskets<extra></extra>",
        ))
        fig.update_layout(
            **_layout(title=dict(text=f"<b>{peak}</b> is the busiest shopping day", font_size=14)),
            xaxis_title="Day of week",
        )
        fig.update_yaxes(showticklabels=False)
        st.plotly_chart(fig, width="stretch", key="chart_dow")

# Monthly trend — full width
if not time_df.empty:
    time_df["year"]      = time_df["period"].str[:4].astype(int)
    time_df["month_num"] = time_df["period"].str[5:].astype(int)
    months_abbr = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
    monthly = time_df.pivot_table(index="month_num", columns="year", values="baskets", aggfunc="sum")

    year_colors = {2014: GREY, 2015: BLUE}
    fig = go.Figure()
    for yr in sorted(monthly.columns):
        col    = year_colors.get(yr, MUTED)
        series = monthly[yr].reindex(range(1, 13))
        fig.add_trace(go.Scatter(
            x=[months_abbr[m - 1] for m in series.index],
            y=series.values,
            mode="lines+markers",
            name=str(yr),
            line=dict(color=col, width=3),
            marker=dict(size=7),
            hovertemplate=f"<b>{yr}</b>  %{{x}}: %{{y:,}} baskets<extra></extra>",
        ))

    if 2014 in monthly.columns and 2015 in monthly.columns:
        chg   = (monthly[2015].mean() / monthly[2014].mean() - 1) * 100
        title = f"Monthly baskets {'fell' if chg < 0 else 'rose'} <b>{abs(chg):.0f}%</b> in 2015 vs 2014"
    else:
        title = "Monthly basket activity"

    fig.update_layout(
        **_layout(title=dict(text=title, font_size=14),
                  xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=MUTED),
                             categoryorder="array",
                             categoryarray=months_abbr)),
        yaxis_title="Baskets",
    )
    st.plotly_chart(fig, width="stretch", key="chart_monthly")

st.divider()

# ═════════════════════════════════════════════════════════════════════════════
# ★ Item Popularity
# ═════════════════════════════════════════════════════════════════════════════

section_badge("Item Popularity", BLUE)

@st.cache_data
def get_items(f: tuple) -> pd.DataFrame:
    return analytics.item_frequency(**dict(f))


item_df = get_items(_f)

if not item_df.empty:
    top_n = st.slider("Show top N items", 5, 30, 15, key="rpt_topn")
    top   = item_df.head(top_n).copy()
    top["pct"] = (top["frequency"] / item_df["frequency"].sum() * 100).round(1)
    top   = top.iloc[::-1]  # reverse so largest bar is at top

    colors_i = [BLUE if n == "whole milk" else "#7BA7E8" for n in top["item_name"]]
    fig = go.Figure(go.Bar(
        x=top["frequency"],
        y=top["item_name"],
        orientation="h",
        marker_color=colors_i,
        text=top.apply(lambda r: f"{r['frequency']:,}  ({r['pct']}%)", axis=1),
        textposition="outside",
        hovertemplate="<b>%{y}</b><br>%{x:,} purchases<extra></extra>",
    ))
    fig.update_layout(
        **_layout(title=dict(text=f"Top {top_n} items by purchase frequency", font_size=14),
                  xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=MUTED)),
                  yaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=NAVY, size=12)),
                  height=max(350, top_n * 28)),
    )
    fig.update_xaxes(showticklabels=False)
    st.plotly_chart(fig, width="stretch", key="chart_items")

st.divider()

# ═════════════════════════════════════════════════════════════════════════════
# ★ Repeat Purchase & Basket Pattern
# ═════════════════════════════════════════════════════════════════════════════

section_badge("Repeat Purchase & Basket Pattern", TEAL)

@st.cache_data
def get_members(f: tuple) -> pd.DataFrame:
    return analytics.member_activity(**dict(f))


member_df = get_members(_f)

if not member_df.empty:
    rp1, rp2 = st.columns(2)

    # Top members
    with rp1:
        top10m = member_df.head(10).copy()
        avg    = member_df["total_purchases"].mean()
        top10m = top10m.iloc[::-1]
        colors_m = [TEAL if v == top10m["total_purchases"].max() else "#7ED9CB"
                    for v in top10m["total_purchases"]]
        fig = go.Figure(go.Bar(
            x=top10m["total_purchases"],
            y=[f"#{int(m)}" for m in top10m["member_number"]],
            orientation="h",
            marker_color=colors_m,
            text=top10m["total_purchases"].astype(int).astype(str),
            textposition="outside",
            hovertemplate="Member <b>%{y}</b><br>%{x} purchases<extra></extra>",
        ))
        fig.add_vline(x=avg, line_dash="dot", line_color=NAVY, opacity=0.5,
                      annotation_text=f"Avg {avg:.0f}", annotation_position="top right")
        fig.update_layout(
            **_layout(title=dict(text="Top 10 members by purchases", font_size=14),
                      xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=MUTED)),
                      yaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=NAVY)),
                      height=360),
        )
        fig.update_xaxes(showticklabels=False)
        st.plotly_chart(fig, width="stretch", key="chart_members")

    # Shopping trips
    with rp2:
        trips = member_df["baskets"].value_counts().sort_index()
        share = (trips / trips.sum() * 100).round(1)
        colors_t = [TEAL if k in [2, 3, 4] else GREY for k in share.index]
        fig = go.Figure(go.Bar(
            x=share.index,
            y=share.values,
            marker_color=colors_t,
            text=share.values.astype(str) + "%",
            textposition="outside",
            hovertemplate="<b>%{x} trip(s)</b><br>%{y:.1f}% of members<extra></extra>",
        ))
        fig.update_layout(
            **_layout(title=dict(text="Shopping trips per member (% of members)", font_size=14),
                      xaxis_title="Trips", height=360),
        )
        fig.update_yaxes(showticklabels=False)
        st.plotly_chart(fig, width="stretch", key="chart_trips")

# Forecast
st.markdown(f"<p style='color:{MUTED};font-size:0.9rem;margin-top:0.5rem'>Monthly basket forecast (Holt linear trend)</p>",
            unsafe_allow_html=True)
if st.button("📈 Show basket forecast", key="rpt_show_fc"):
    @st.cache_data
    def get_fc_series(f: tuple) -> pd.Series:
        df = analytics.monthly_basket_counts(**dict(f))
        return df.set_index("period")["baskets"].astype(float)

    series = get_fc_series(_f)
    if len(series) >= 6:
        horizon    = st.slider("Forecast horizon (months)", 1, 6, int(cfg.forecast_horizon), key="rpt_horizon")
        forecaster = make_forecaster(cfg.forecast_method)
        fc, lo, hi = forecaster.fit_predict(series, horizon)
        mape       = forecaster.backtest_mape(series)

        hist_x = list(series.index)
        hist_y = series.values.tolist()
        fc_x   = [hist_x[-1]] + list(fc.index)
        fc_y   = [hist_y[-1]] + fc.values.tolist()
        lo_y   = [hist_y[-1]] + lo.values.tolist()
        hi_y   = [hist_y[-1]] + hi.values.tolist()

        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist_x, y=hist_y, mode="lines+markers",
                                 name="Historical", line=dict(color=NAVY, width=2.5),
                                 marker=dict(size=5)))
        fig.add_trace(go.Scatter(x=fc_x, y=fc_y, mode="lines+markers",
                                 name="Forecast", line=dict(color=TEAL, width=2.5, dash="dash"),
                                 marker=dict(size=7)))
        fig.add_trace(go.Scatter(x=fc_x + fc_x[::-1],
                                 y=hi_y + lo_y[::-1],
                                 fill="toself", fillcolor="rgba(15,157,138,0.12)",
                                 line=dict(color="rgba(0,0,0,0)"),
                                 name="80% interval", showlegend=True))
        mape_str = f"{mape:.1f}%" if str(mape) != "nan" else "N/A"
        fig.update_layout(
            **_layout(title=dict(
                text=f"Forecast: <b>{int(fc.iloc[0]):,}</b> baskets next month — MAPE {mape_str}",
                font_size=14)),
            yaxis_title="Baskets",
        )
        step = max(1, len(hist_x + list(fc.index)) // 12)
        all_x = hist_x + list(fc.index)
        fig.update_xaxes(tickvals=all_x[::step], ticktext=all_x[::step],
                         tickangle=45)
        st.plotly_chart(fig, width="stretch", key="chart_forecast")
    else:
        st.info("Need at least 6 months of data to build a forecast.")

st.divider()

# ═════════════════════════════════════════════════════════════════════════════
# ★ Relationship Between Items
# ═════════════════════════════════════════════════════════════════════════════

section_badge("Relationship Between Items", AMBER)

@st.cache_data
def get_pairs(f: tuple, k: int) -> pd.DataFrame:
    return analytics.common_pairs(top_k=k, **dict(f))

@st.cache_data
def get_items_list(f: tuple) -> list[str]:
    return analytics.item_frequency(**dict(f))["item_name"].tolist()


top_k = st.slider("Top pairs to display", 5, 25, 15, key="rpt_pairs")
pairs_df  = get_pairs(_f, top_k)
items_all = get_items_list(_f)

ri1, ri2 = st.columns(2)

with ri1:
    st.markdown(f"<p style='color:{MUTED};font-size:0.9rem;margin-bottom:0.3rem'>Common item pairs — by support %</p>", unsafe_allow_html=True)
    if not pairs_df.empty:
        d = pairs_df.head(top_k).copy()
        d["pair"] = d["item_a"] + " + " + d["item_b"]
        d["pct"]  = (d["support"] * 100).round(2)
        d = d.iloc[::-1]
        shades = [
            f"rgba(224,123,0,{0.4 + 0.6 * i / max(len(d) - 1, 1)})"
            for i in range(len(d))
        ]
        fig = go.Figure(go.Bar(
            x=d["pct"],
            y=d["pair"],
            orientation="h",
            marker_color=shades,
            text=d["pct"].apply(lambda v: f"{v:.2f}%"),
            textposition="outside",
            hovertemplate="<b>%{y}</b><br>Support: %{x:.2f}%<extra></extra>",
        ))
        fig.update_layout(
            **_layout(title=dict(text=f"Top {top_k} item pairs by co-occurrence", font_size=14),
                      xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=MUTED)),
                      yaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=NAVY, size=11)),
                      height=max(350, top_k * 32)),
        )
        fig.update_xaxes(showticklabels=False)
        st.plotly_chart(fig, width="stretch", key="chart_pairs")
    else:
        st.info("Not enough data for pair analysis.")

with ri2:
    selected = st.selectbox("Also-bought: select item", items_all, key="rpt_also")
    st.markdown(f"<p style='color:{MUTED};font-size:0.9rem;margin-bottom:0.3rem'>What people also buy with <b>{selected}</b></p>",
                unsafe_allow_html=True)

    @st.cache_data
    def get_also(item: str, f: tuple) -> pd.DataFrame:
        return analytics.also_bought(item, **dict(f))

    also_df = get_also(selected, _f)
    if not also_df.empty:
        d = also_df.head(10).copy()
        d["pct"] = (d["share"] * 100).round(1)
        d = d.iloc[::-1]
        shades2 = [
            f"rgba(224,123,0,{0.35 + 0.65 * i / max(len(d) - 1, 1)})"
            for i in range(len(d))
        ]
        fig = go.Figure(go.Bar(
            x=d["pct"],
            y=d["item_name"],
            orientation="h",
            marker_color=shades2,
            text=d["pct"].apply(lambda v: f"{v:.1f}%"),
            textposition="outside",
            hovertemplate="<b>%{y}</b><br>%{x:.1f}% of baskets<extra></extra>",
        ))
        fig.update_layout(
            **_layout(title=dict(text=f"Customers who bought '{selected}' also bought…", font_size=14),
                      xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=MUTED)),
                      yaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=NAVY, size=11)),
                      height=max(350, 10 * 32)),
        )
        fig.update_xaxes(showticklabels=False)
        st.plotly_chart(fig, width="stretch", key="chart_also")
    else:
        st.info("No co-purchase data for this item.")

# ── NetworkX co-occurrence network ────────────────────────────────────────────

st.markdown(
    f"<p style='color:{MUTED};font-size:0.9rem;margin-top:1.2rem;margin-bottom:0.3rem'>"
    "Item co-occurrence network — node size ∝ purchase frequency, "
    "edge thickness ∝ support</p>",
    unsafe_allow_html=True,
)

@st.cache_data
def get_pairs_network(f: tuple, k: int) -> pd.DataFrame:
    return analytics.common_pairs(top_k=k, **dict(f))


if not item_df.empty:
    net_k = st.slider("Pairs in network", 20, 150, 60, key="rpt_net_k")
    net_df = get_pairs_network(_f, net_k)

    # Build NetworkX graph with 3-D spring layout
    G = nx.Graph()
    freq_map = dict(zip(item_df["item_name"], item_df["frequency"]))
    for _, row in net_df.iterrows():
        G.add_edge(row["item_a"], row["item_b"], weight=float(row["support"]))
    for node in G.nodes():
        G.nodes[node]["freq"] = freq_map.get(node, 1)

    import math, numpy as np

    # Shell layout: hub at centre, neighbours in concentric spheres by BFS distance
    hub = max(G.nodes(), key=lambda n: G.degree(n))
    dist_map = nx.single_source_shortest_path_length(G, hub)
    shells: dict[int, list] = {}
    for node, d in dist_map.items():
        shells.setdefault(d, []).append(node)

    pos3: dict = {}
    golden = (1 + 5 ** 0.5) / 2  # golden ratio for Fibonacci sphere
    for level, shell_nodes in shells.items():
        r = 0.0 if level == 0 else 1.0 * level
        n = len(shell_nodes)
        for i, node in enumerate(shell_nodes):
            if n == 1:
                phi, theta = math.pi / 2, 0.0
            else:
                phi   = math.acos(1 - 2 * (i + 0.5) / n)
                theta = 2 * math.pi * golden * i
            pos3[node] = np.array([
                r * math.sin(phi) * math.cos(theta),
                r * math.sin(phi) * math.sin(theta),
                r * math.cos(phi),
            ])

    # Edge traces (3-D lines)
    max_w = max(d["weight"] for _, _, d in G.edges(data=True))
    edge_x, edge_y, edge_z = [], [], []
    for u, v, _ in G.edges(data=True):
        x0, y0, z0 = pos3[u][0], pos3[u][1], pos3[u][2]
        x1, y1, z1 = pos3[v][0], pos3[v][1], pos3[v][2]
        edge_x += [x0, x1, None]
        edge_y += [y0, y1, None]
        edge_z += [z0, z1, None]

    edge_trace = go.Scatter3d(
        x=edge_x, y=edge_y, z=edge_z,
        mode="lines",
        line=dict(color=GREY, width=1.5),
        hoverinfo="none",
        showlegend=False,
    )

    # Node trace (3-D scatter)
    node_x, node_y, node_z, node_text, node_size, node_color = [], [], [], [], [], []
    max_freq = max(d["freq"] for _, d in G.nodes(data=True))
    for node, data in G.nodes(data=True):
        x, y, z = pos3[node][0], pos3[node][1], pos3[node][2]
        node_x.append(x); node_y.append(y); node_z.append(z)
        node_text.append(f"<b>{node}</b><br>frequency: {data['freq']:,}")
        node_size.append(6 + 20 * data["freq"] / max_freq)
        node_color.append(data["freq"])

    node_trace = go.Scatter3d(
        x=node_x, y=node_y, z=node_z,
        mode="markers+text",
        text=[n if G.nodes[n]["freq"] / max_freq > 0.25 else "" for n in G.nodes()],
        textposition="top center",
        textfont=dict(size=9, color=NAVY),
        hovertext=node_text,
        hoverinfo="text",
        marker=dict(
            size=node_size,
            color=node_color,
            colorscale=[[0, GREY], [0.5, "#7BA7E8"], [1, BLUE]],
            showscale=True,
            colorbar=dict(title="Frequency", thickness=12, len=0.5, x=1.02),
            line=dict(color="white", width=0.8),
            opacity=0.9,
        ),
        showlegend=False,
    )

    axis_style = dict(showgrid=False, zeroline=False, showticklabels=False,
                      showbackground=False, showspikes=False)
    fig_net = go.Figure(data=[edge_trace, node_trace])
    fig_net.update_layout(
        title=dict(text=f"Co-occurrence network — top {net_k} pairs (3-D, drag to rotate)",
                   font=dict(size=14, color=NAVY, family="Inter, Arial, sans-serif")),
        paper_bgcolor="white",
        height=620,
        margin=dict(l=0, r=0, t=50, b=0),
        scene=dict(xaxis=axis_style, yaxis=axis_style, zaxis=axis_style,
                   bgcolor="white",
                   camera=dict(
                       eye=dict(x=0.1, y=0.1, z=2.5),
                       up=dict(x=0, y=1, z=0),
                   ),
                   aspectmode="cube"),
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    st.plotly_chart(fig_net, width="stretch", key="chart_network")
    if net_df.empty:
        st.info("Not enough pair data to build a network.")
