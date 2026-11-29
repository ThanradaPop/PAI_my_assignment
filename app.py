"""Supermarket Basket Data Management and AI-Ready Analytics System — single-page entry point."""

import subprocess
import sys
from datetime import date

import pandas as pd
import streamlit as st

import networkx as nx
import plotly.graph_objects as go

from src.analytics import BasketAnalytics
from src.config import AppConfig
from src.database import DatabaseManager
from src.exporter import ReportExporter
from src.forecast import make_forecaster  # pre-warms statsmodels for Report page
from src.pipeline import DataPipeline
from src.repository import BasketRepository

# ── page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Supermarket Basket System",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
[data-testid="stSidebar"]       { display: none !important; }
[data-testid="collapsedControl"]{ display: none !important; }

/* ── Tab navigation styling ─────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    background-color: #EEF0F3;
    padding: 5px 6px;
    border-radius: 12px;
    gap: 4px;
}
.stTabs [data-baseweb="tab"] {
    height: 44px;
    padding: 0 24px;
    border-radius: 9px;
    font-size: 0.95rem;
    font-weight: 600;
    letter-spacing: 0.01em;
    color: #5E6A75;
    background-color: transparent;
    border: none !important;
    transition: background 0.15s, color 0.15s;
}
.stTabs [data-baseweb="tab"]:hover {
    background-color: rgba(5,28,44,0.09);
    color: #051C2C;
}
.stTabs [aria-selected="true"][data-baseweb="tab"] {
    background-color: #051C2C !important;
    color: white !important;
    box-shadow: 0 2px 8px rgba(5,28,44,0.18);
}
.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] {
    display: none;
}
</style>""", unsafe_allow_html=True)

# ── shared resources ──────────────────────────────────────────────────────────

@st.cache_resource
def get_resources() -> tuple[DatabaseManager, BasketRepository, BasketAnalytics, AppConfig]:
    cfg = AppConfig.from_yaml("config.yaml")
    db, _ = DataPipeline(cfg).ensure_database()
    return db, BasketRepository(db), BasketAnalytics(db), cfg


db, repo, analytics, cfg = get_resources()


@st.cache_data
def get_all_records(limit: int = 2000) -> pd.DataFrame:
    return analytics.all_records(limit)


@st.cache_data
def all_items(_r: BasketRepository) -> list[str]:
    return _r.top_items(k=500)["item_name"].tolist()


@st.cache_data
def row_counts(_repo: BasketRepository) -> dict[str, int]:
    tables = ["dim_member", "dim_item", "dim_date", "dim_basket", "fact_basket_item"]
    return {t: _repo.count(t) for t in tables}


@st.cache_data
def run_pytest() -> tuple[str, int]:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-v", "--tb=short", "--no-header"],
        capture_output=True, text=True, cwd="."
    )
    return result.stdout + result.stderr, result.returncode


# ── dashboard colour palette + helpers ───────────────────────────────────────

NAVY  = "#051C2C"
BLUE  = "#2251FF"
TEAL  = "#0F9D8A"
AMBER = "#E07B00"
GREY  = "#B3B9BF"
LIGHT = "#E6E8EA"
MUTED = "#5E6A75"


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


# ── header ────────────────────────────────────────────────────────────────────

st.markdown("""
<h1 style="font-size:1.75rem;font-weight:800;color:#051C2C;margin-bottom:0.5rem">
  🛒 Supermarket Basket Data Management &amp; AI-Ready Analytics System
</h1>""", unsafe_allow_html=True)

# ── tabs ──────────────────────────────────────────────────────────────────────

tab_home, tab_dash, tab_docs = st.tabs(
    ["🏠 Home", "📊 Dashboard", "📄 Documentation"]
)

# ═════════════════════════════════════════════════════════════════════════════
# HOME — CRUD cards + data table
# ═════════════════════════════════════════════════════════════════════════════

with tab_home:
    counts = row_counts(repo)
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Transactions", f"{counts['fact_basket_item']:,}")
    k2.metric("Baskets",      f"{counts['dim_basket']:,}")
    k3.metric("Members",      f"{counts['dim_member']:,}")
    k4.metric("Items",        f"{counts['dim_item']:,}")
    k5.metric("Dates",        f"{counts['dim_date']:,}")

    st.divider()

    # ── CRUD section ──────────────────────────────────────────────────────────
    st.markdown("#### ✏️ Manage Records")
    items_list = all_items(repo)

    crud_add, crud_view, crud_update, crud_delete = st.tabs(
        ["➕ Add", "🔍 View basket", "✏️ Update", "🗑️ Delete"]
    )

    def _valid_basket_key(key: str) -> tuple[bool, str]:
        """Validate basket key format NNNN|YYYY-MM-DD with date ≤ today."""
        import re
        if not re.fullmatch(r"\d{4}\|\d{4}-\d{2}-\d{2}", key.strip()):
            return False, "Basket key must be in format `1808|2015-01-15` (4-digit member number)."
        try:
            d = date.fromisoformat(key.strip().split("|")[1])
        except ValueError:
            return False, "Date part is not a valid date."
        if d > date.today():
            return False, f"Date cannot be in the future (today is {date.today()})."
        return True, ""

    with crud_add:
        with st.form("add_form"):
            a1, a2, a3, a4 = st.columns([2, 2, 3, 1])
            member_no     = a1.number_input("Member number (1000–9999)", min_value=1000, max_value=9999, value=1808, step=1)
            purchase_date = a2.date_input("Date (≤ today)", value=date(2015, 1, 1), max_value=date.today())
            item_name     = a3.text_input("Item name (exact, lowercase)")
            quantity      = a4.number_input("Qty", min_value=1, value=1, step=1)
            submitted     = st.form_submit_button("Add record", type="primary")
        if submitted:
            errors = []
            if not (1000 <= int(member_no) <= 9999):
                errors.append("Member number must be a 4-digit number (1000–9999).")
            if purchase_date > date.today():
                errors.append(f"Date cannot be in the future (today is {date.today()}).")
            if not item_name.strip():
                errors.append("Item name cannot be empty.")
            if errors:
                for e in errors:
                    st.error(e)
            else:
                try:
                    repo.add_record(int(member_no), purchase_date, item_name.strip().lower(), int(quantity))
                    get_all_records.clear()
                    st.success(f"Added: member {int(member_no)} · '{item_name.strip().lower()}' × {int(quantity)} · {purchase_date}")
                except Exception as e:
                    st.error(f"Error: {e}")

    with crud_view:
        v1, v2 = st.columns([3, 1], vertical_alignment="bottom")
        basket_key_v = v1.text_input("Basket key (Member_number|YYYY-MM-DD)", placeholder="1808|2015-01-15", key="bk_view")
        if v2.button("Load", type="primary", key="btn_load", width="stretch"):
            ok, msg = _valid_basket_key(basket_key_v)
            if not ok:
                st.error(msg)
            else:
                df_basket = repo.get_basket(basket_key_v.strip())
                if df_basket.empty:
                    st.warning("Basket not found.")
                else:
                    st.dataframe(df_basket, width="stretch")
                    st.caption(f"{len(df_basket)} item(s) · total qty {df_basket['quantity'].sum()}")

    with crud_update:
        with st.form("update_form"):
            u1, u2, u3 = st.columns([3, 3, 1])
            basket_key_u = u1.text_input("Basket key", placeholder="1808|2015-01-15")
            item_u       = u2.selectbox("Item", items_list)
            new_qty      = u3.number_input("New qty", min_value=1, value=1, step=1)
            submitted_u  = st.form_submit_button("Update", type="primary")
        if submitted_u:
            ok, msg = _valid_basket_key(basket_key_u)
            if not ok:
                st.error(msg)
            else:
                try:
                    rows = repo.update_quantity(basket_key_u.strip(), item_u, int(new_qty))
                    if rows:
                        get_all_records.clear()
                        st.success(f"Updated '{item_u}' in basket {basket_key_u} → qty {int(new_qty)}")
                    else:
                        st.warning("No matching record found.")
                except Exception as e:
                    st.error(f"Error: {e}")

    with crud_delete:
        del_mode = st.segmented_control(
            "Delete mode", ["Whole basket", "One item from basket"],
            default="Whole basket", key="del_mode_ctrl", label_visibility="collapsed",
        )
        with st.form("delete_form"):
            d1, d2 = st.columns([3, 3])
            basket_key_d = d1.text_input("Basket key", placeholder="1808|2015-01-15")
            if del_mode == "One item from basket":
                item_d = d2.selectbox("Item to remove", items_list)
            else:
                item_d = None
            confirmed  = st.checkbox("I understand this action is irreversible")
            submitted_d = st.form_submit_button("Delete", type="primary")
        if submitted_d:
            if not confirmed:
                st.error("Please tick the confirmation checkbox.")
            else:
                ok, msg = _valid_basket_key(basket_key_d)
                if not ok:
                    st.error(msg)
                else:
                    try:
                        if del_mode == "Whole basket":
                            rows = repo.delete_basket(basket_key_d.strip())
                            msg  = f"Deleted basket '{basket_key_d}' ({rows} row(s) affected)."
                        else:
                            rows = repo.delete_item_from_basket(basket_key_d.strip(), item_d)
                            msg  = f"Removed '{item_d}' from basket '{basket_key_d}' ({rows} row(s))."
                        if rows:
                            get_all_records.clear()
                            st.success(msg)
                        else:
                            st.warning("No matching record found.")
                    except Exception as e:
                        st.error(f"Error: {e}")

    st.divider()

    # ── data table ────────────────────────────────────────────────────────────
    st.markdown("#### 📋 Transaction Records — newest first")
    fc1, fc2, fc3 = st.columns([3, 2, 1], vertical_alignment="bottom")
    search    = fc1.text_input("Search by item name", placeholder="e.g. whole milk")
    member_in = fc2.text_input("Filter by member number", placeholder="e.g. 1808")
    limit_sel = fc3.selectbox("Max rows", [500, 1000, 2000])

    df_rec = get_all_records(2000)
    if search:
        df_rec = df_rec[df_rec["item_name"].str.contains(search, case=False, na=False)]
    if member_in.strip():
        raw = member_in.strip()
        if not raw.isdigit() or not (1000 <= int(raw) <= 9999):
            st.warning("Member number must be a 4-digit number (1000–9999).")
        else:
            df_rec = df_rec[df_rec["member_number"] == int(raw)]
    df_rec = df_rec.head(limit_sel)

    st.dataframe(df_rec, width="stretch", height=480)
    st.caption(f"Showing {len(df_rec):,} records")

    # ── Export transaction records ─────────────────────────────────────────────
    if not df_rec.empty:
        import io as _io
        ex_c1, ex_c2, ex_c3, ex_c4 = st.columns(4)

        ex_c1.download_button(
            "📥 CSV",
            data=df_rec.to_csv(index=False).encode("utf-8"),
            file_name="transactions.csv",
            mime="text/csv",
            width="stretch",
            key="home_dl_csv",
        )
        _xl_buf = _io.BytesIO()
        with __import__("pandas").ExcelWriter(_xl_buf, engine="openpyxl") as _w:
            df_rec.to_excel(_w, index=False, sheet_name="Transactions")
        ex_c2.download_button(
            "📥 Excel",
            data=_xl_buf.getvalue(),
            file_name="transactions.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
            key="home_dl_excel",
        )
        _pq_buf = _io.BytesIO()
        df_rec.to_parquet(_pq_buf, index=False)
        ex_c3.download_button(
            "📥 Parquet",
            data=_pq_buf.getvalue(),
            file_name="transactions.parquet",
            mime="application/octet-stream",
            width="stretch",
            key="home_dl_parquet",
        )
        ex_c4.download_button(
            "📥 JSON",
            data=df_rec.to_json(orient="records", date_format="iso").encode("utf-8"),
            file_name="transactions.json",
            mime="application/json",
            width="stretch",
            key="home_dl_json",
        )

    with st.expander("📂 Re-import from CSV (optional)", expanded=False):
        uploaded = st.file_uploader("CSV with Member_number, Date, itemDescription", type="csv")
        if uploaded and st.button("Run import"):
            import tempfile
            with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
                tmp.write(uploaded.read()); tmp_path = tmp.name
            with st.spinner("Importing…"):
                _, report = DataPipeline(cfg).run_from_file(tmp_path)
            get_resources.clear(); get_all_records.clear(); row_counts.clear()
            st.success(
                f"Import complete — {report.rows_read:,} rows read, "
                f"{report.rows_dropped_missing} dropped (missing), "
                f"{report.rows_dropped_date} dropped (bad date), "
                f"{report.duplicates_merged} duplicates merged."
            )
            st.rerun()


# ═════════════════════════════════════════════════════════════════════════════
# DASHBOARD — inline analytics
# ═════════════════════════════════════════════════════════════════════════════

with tab_dash:
    _exporter   = ReportExporter()
    _pdf_secs: list[dict] = []          # collected for PDF export

    def _sec_dl(key: str, dfs: dict[str, pd.DataFrame]) -> None:
        """Render small CSV + Excel download buttons for one dashboard section."""
        _c1, _c2, _ = st.columns([1, 1, 10])
        primary_df = next(iter(dfs.values()))
        _c1.download_button(
            "⬇ CSV", data=_exporter.csv_bytes(primary_df),
            file_name=f"{key}.csv", mime="text/csv",
            key=f"dl_{key}_csv", width="stretch",
        )
        _c2.download_button(
            "⬇ Excel", data=_exporter.excel_bytes(dfs),
            file_name=f"{key}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key=f"dl_{key}_xl", width="stretch",
        )

    # ── filter bar ────────────────────────────────────────────────────────────
    @st.cache_data
    def _all_items() -> list:
        return analytics.item_frequency()["item_name"].tolist()

    _month_names = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

    with st.container(border=True):
        f1, f2, f3 = st.columns([3, 1, 1])
        date_range = f1.date_input("Date range", value=[], key="rpt_date")
        start = str(date_range[0]) if len(date_range) > 0 else None
        end   = str(date_range[1]) if len(date_range) > 1 else None
        year  = f2.selectbox("Year", [None, 2014, 2015],
                             format_func=lambda x: "All" if x is None else str(x), key="rpt_year")
        month = f3.selectbox("Month", [None] + list(range(1, 13)),
                             format_func=lambda x: "All" if x is None else _month_names[x - 1],
                             key="rpt_month")

        f4, f5 = st.columns([1, 2])
        member_raw = f4.text_input("Member ID", placeholder="e.g. 1808", key="rpt_member")
        item_sel   = f5.selectbox("Item", [None] + _all_items(),
                                  format_func=lambda x: "All" if x is None else x,
                                  key="rpt_item")

    member_number = int(member_raw.strip()) if member_raw.strip().isdigit() else None
    item_filter   = item_sel

    F  = dict(start_date=start, end_date=end, year=year, month=month,
              member_number=member_number, item=item_filter)
    _f = tuple(sorted(F.items()))

    # active filter indicator
    _active = []
    if start or end:
        _active.append(f"Date: {start or '…'} → {end or '…'}")
    if year:
        _active.append(f"Year: {year}")
    if month:
        _active.append(f"Month: {_month_names[month - 1]}")
    if member_number:
        _active.append(f"Member: #{member_number}")
    if item_filter:
        _active.append(f"Item: {item_filter}")
    if _active:
        st.info("Filtered — " + " · ".join(_active))

    # ── KPI row ───────────────────────────────────────────────────────────────

    @st.cache_data
    def _dash_totals(f: tuple) -> dict:
        return analytics.totals(**dict(f))

    @st.cache_data
    def _dash_avg_basket(f: tuple) -> float:
        df = analytics.basket_size_distribution(**dict(f))
        if df.empty:
            return 0.0
        return float((df["distinct_items"] * df["basket_count"]).sum() / df["basket_count"].sum())

    totals  = _dash_totals(_f)
    avg_bsz = _dash_avg_basket(_f)

    with st.container(border=True):
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Transactions", f"{totals['records']:,}")
        k2.metric("Members",      f"{totals['unique_members']:,}")
        k3.metric("Items",        f"{totals['unique_items']:,}")
        k4.metric("Baskets",      f"{totals['baskets']:,}")
        k5.metric("Avg basket",   f"{round(avg_bsz)} items")

    # ═════════════════════════════════════════════════════════════════════════
    # ★ Purchasing Behavior
    # ═════════════════════════════════════════════════════════════════════════

    section_badge("Purchasing Behavior", NAVY)

    @st.cache_data
    def _dash_sizes(f: tuple) -> pd.DataFrame:
        return analytics.basket_size_distribution(**dict(f))

    @st.cache_data
    def _dash_monthly(f: tuple) -> pd.DataFrame:
        return analytics.basket_activity_over_time("month", **dict(f))

    @st.cache_data
    def _dash_dow(f: tuple) -> pd.DataFrame:
        return analytics.day_of_week_activity(**dict(f))

    size_df  = _dash_sizes(_f)
    time_df  = _dash_monthly(_f)
    dow_df   = _dash_dow(_f)
    fig_sz   = None
    fig_trend = None
    fig_dow   = None

    # ── Original charts: basket size + monthly trend ──────────────────────────
    with st.container(border=True):
        pb1, pb2 = st.columns(2)

        with pb1:
            if not size_df.empty:
                mode_size = int(size_df.loc[size_df["basket_count"].idxmax(), "distinct_items"])
                colors_s  = [BLUE if s == mode_size else GREY for s in size_df["distinct_items"]]
                fig_sz = go.Figure(go.Bar(
                    x=size_df["distinct_items"],
                    y=size_df["basket_count"],
                    marker_color=colors_s,
                    text=size_df["basket_count"].apply(lambda v: f"{v:,}"),
                    textposition="outside",
                    hovertemplate="<b>%{x} item(s)</b><br>%{y:,} baskets<extra></extra>",
                ))
                fig_sz.update_layout(
                    **_layout(title=dict(text="Basket size distribution", font_size=14)),
                    xaxis_title="Distinct items per basket",
                    height=340,
                )
                fig_sz.update_yaxes(showticklabels=False)
                st.plotly_chart(fig_sz, width="stretch", key="dash_size")

        with pb2:
            if not time_df.empty:
                mo_full = time_df.copy()
                mo_full["year"]      = mo_full["period"].str[:4].astype(int)
                mo_full["month_num"] = mo_full["period"].str[5:].astype(int)
                months_abbr_full = ["Jan","Feb","Mar","Apr","May","Jun",
                                    "Jul","Aug","Sep","Oct","Nov","Dec"]
                monthly_full = mo_full.pivot_table(index="month_num", columns="year",
                                                   values="baskets", aggfunc="sum")
                year_colors_full = {2014: GREY, 2015: BLUE}
                fig_trend = go.Figure()
                for yr in sorted(monthly_full.columns):
                    series = monthly_full[yr].reindex(range(1, 13))
                    fig_trend.add_trace(go.Scatter(
                        x=[months_abbr_full[m - 1] for m in series.index],
                        y=series.values,
                        mode="lines+markers",
                        name=str(yr),
                        line=dict(color=year_colors_full.get(yr, MUTED), width=2.5),
                        marker=dict(size=6),
                        hovertemplate=f"<b>{yr}</b>  %{{x}}: %{{y:,}} baskets<extra></extra>",
                    ))
                fig_trend.update_layout(
                    **_layout(title=dict(text="Monthly basket trend", font_size=14),
                              xaxis=dict(showgrid=False, zeroline=False,
                                         tickfont=dict(color=MUTED),
                                         categoryorder="array",
                                         categoryarray=months_abbr_full)),
                    yaxis_title="Baskets",
                    height=340,
                )
                st.plotly_chart(fig_trend, width="stretch", key="dash_trend")

    # ── Breakdown charts: yearly / daily ─────────────────────────────────────
    with st.container(border=True):
        pb_yr, pb_day = st.columns([1, 2])

        # ── Yearly breakdown ──────────────────────────────────────────────────
        with pb_yr:
            if not time_df.empty:
                yr_df  = time_df.copy()
                yr_df["year"] = yr_df["period"].str[:4]
                yr_agg = yr_df.groupby("year")["baskets"].sum().reset_index()
                fig_yr = go.Figure(go.Bar(
                    x=yr_agg["year"],
                    y=yr_agg["baskets"],
                    marker_color=[GREY, BLUE][: len(yr_agg)],
                    text=yr_agg["baskets"].apply(lambda v: f"{v:,}"),
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="<b>%{x}</b><br>%{y:,} baskets<extra></extra>",
                ))
                fig_yr.update_layout(
                    **_layout(title=dict(text="Basket count by year", font_size=14)),
                    height=340,
                )
                fig_yr.update_yaxes(showticklabels=False)
                st.plotly_chart(fig_yr, width="stretch", key="dash_yearly")

        # ── Daily (day-of-week) breakdown ─────────────────────────────────────
        with pb_day:
            if not dow_df.empty:
                fig_dow = go.Figure(go.Bar(
                    x=dow_df["day_of_week"],
                    y=dow_df["baskets"],
                    marker_color=BLUE,
                    text=dow_df["baskets"].apply(lambda v: f"{v:,}"),
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="<b>%{x}</b><br>%{y:,} baskets<extra></extra>",
                ))
                fig_dow.update_layout(
                    **_layout(title=dict(text="Basket count by day of week", font_size=14)),
                    height=340,
                )
                fig_dow.update_yaxes(showticklabels=False)
                st.plotly_chart(fig_dow, width="stretch", key="dash_dow")
                _pdf_secs.append({"title": "Basket Count by Day of Week", "fig": fig_dow, "df": dow_df})

    _pdf_secs.append({"title": "Monthly Basket Trend", "fig": fig_trend if not time_df.empty else None, "df": time_df})
    _pdf_secs.append({"title": "Basket Size Distribution", "fig": fig_sz if not size_df.empty else None, "df": size_df})

    # ── Forecast ───────────────────────────────────────────────────────────────
    with st.container(border=True):
        @st.cache_data
        def _dash_fc_series(f: tuple) -> pd.Series:
            df = analytics.monthly_basket_counts(**dict(f))
            return df.set_index("period")["baskets"].astype(float)

        series = _dash_fc_series(_f)
        if len(series) >= 6:
            horizon    = st.slider("Forecast horizon (months)", 1, 6, int(cfg.forecast_horizon), key="dash_horizon")
            forecaster = make_forecaster(cfg.forecast_method)
            fc, lo, hi = forecaster.fit_predict(series, horizon)
            mape       = forecaster.backtest_mape(series)

            hist_x = list(series.index)
            hist_y = series.values.tolist()
            fc_x   = [hist_x[-1]] + list(fc.index)
            fc_y   = [hist_y[-1]] + fc.values.tolist()
            lo_y   = [hist_y[-1]] + lo.values.tolist()
            hi_y   = [hist_y[-1]] + hi.values.tolist()

            fig_fc = go.Figure()
            fig_fc.add_trace(go.Scatter(x=hist_x, y=hist_y, mode="lines+markers",
                                        name="Historical", line=dict(color=NAVY, width=2.5),
                                        marker=dict(size=5)))
            fig_fc.add_trace(go.Scatter(x=fc_x, y=fc_y, mode="lines+markers",
                                        name="Forecast", line=dict(color=TEAL, width=2.5, dash="dash"),
                                        marker=dict(size=7)))
            fig_fc.add_trace(go.Scatter(x=fc_x + fc_x[::-1],
                                        y=hi_y + lo_y[::-1],
                                        fill="toself", fillcolor="rgba(15,157,138,0.12)",
                                        line=dict(color="rgba(0,0,0,0)"),
                                        name="80% interval", showlegend=True))
            mape_str = f"{mape:.1f}%" if str(mape) != "nan" else "N/A"
            fig_fc.update_layout(
                **_layout(title=dict(
                    text=f"Monthly basket forecast (Holt linear trend) — MAPE {mape_str}",
                    font_size=14)),
                yaxis_title="Baskets",
            )
            step = max(1, len(hist_x + list(fc.index)) // 12)
            all_x = hist_x + list(fc.index)
            fig_fc.update_xaxes(tickvals=all_x[::step], ticktext=all_x[::step], tickangle=45)
            st.plotly_chart(fig_fc, width="stretch", key="dash_forecast")
            _pdf_secs.append({"title": "Monthly Basket Forecast (Holt)", "fig": fig_fc, "df": fc.reset_index().rename(columns={"index": "period", 0: "forecast"})})
        else:
            st.info("Need at least 6 months of data to build a forecast.")

    _sec_dl("purchasing_behavior", {
        "Basket Size":    size_df,
        "Monthly Trend":  time_df,
        "Day of Week":    dow_df,
    })

    # ═════════════════════════════════════════════════════════════════════════
    # ★ Item Popularity
    # ═════════════════════════════════════════════════════════════════════════

    section_badge("Item Popularity", BLUE)

    @st.cache_data
    def _dash_items(f: tuple) -> pd.DataFrame:
        return analytics.item_frequency(**dict(f))

    item_df = _dash_items(_f)
    fig     = None   # top-N items figure (used for PDF)
    top     = pd.DataFrame()

    if not item_df.empty:
        top_n = 15
        bot_n = 15

        with st.container(border=True):
            # ── Row 1: Top N (left) | Bottom N (right) ────────────────────────
            ip1, ip2 = st.columns(2)
            chart_h = max(380, top_n * 28)

            with ip1:
                top = item_df.head(top_n).copy()
                top["pct"] = (top["frequency"] / item_df["frequency"].sum() * 100).round(1)
                top = top.iloc[::-1]
                colors_i = [BLUE if n == "whole milk" else "#7BA7E8" for n in top["item_name"]]
                fig = go.Figure(go.Bar(
                    x=top["frequency"],
                    y=top["item_name"],
                    orientation="h",
                    marker_color=colors_i,
                    text=top.apply(lambda r: f"{r['frequency']:,}  ({r['pct']}%)", axis=1),
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="<b>%{y}</b><br>%{x:,} purchases<extra></extra>",
                ))
                fig.update_layout(
                    **_layout(title=dict(text=f"Top {top_n} most purchased", font_size=14),
                              xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=MUTED)),
                              yaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=NAVY, size=12)),
                              height=chart_h),
                )
                fig.update_layout(margin=dict(r=160))
                fig.update_xaxes(showticklabels=False)
                st.plotly_chart(fig, width="stretch", key="dash_items")

            with ip2:
                bot   = item_df.tail(bot_n).copy()
                bot["pct"] = (bot["frequency"] / item_df["frequency"].sum() * 100).round(2)
                bot   = bot.iloc[::-1]
                colors_b = [AMBER if n == bot["item_name"].iloc[0] else "#F5C97A"
                            for n in bot["item_name"]]
                fig_bot = go.Figure(go.Bar(
                    x=bot["frequency"],
                    y=bot["item_name"],
                    orientation="h",
                    marker_color=colors_b,
                    text=bot.apply(lambda r: f"{r['frequency']:,}  ({r['pct']}%)", axis=1),
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="<b>%{y}</b><br>%{x:,} purchases<extra></extra>",
                ))
                fig_bot.update_layout(
                    **_layout(title=dict(text=f"Bottom {bot_n} least purchased", font_size=14),
                              xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=MUTED)),
                              yaxis=dict(showgrid=False, zeroline=False, tickfont=dict(color=NAVY, size=12)),
                              height=chart_h),
                )
                fig_bot.update_layout(margin=dict(r=160))
                fig_bot.update_xaxes(showticklabels=False)
                st.plotly_chart(fig_bot, width="stretch", key="dash_items_bot")

            # ── Row 2: Treemap full width ──────────────────────────────────────
            fig_tm = go.Figure(go.Treemap(
                labels=item_df["item_name"].tolist(),
                parents=[""] * len(item_df),
                values=item_df["frequency"].tolist(),
                texttemplate="<b>%{label}</b><br>%{value:,}",
                hovertemplate="<b>%{label}</b><br>%{value:,} purchases<extra></extra>",
                marker=dict(
                    colors=item_df["frequency"].tolist(),
                    colorscale=[[0, "#D6E4FF"], [1, BLUE]],
                    showscale=False,
                ),
                textfont=dict(size=11),
                root_color="white",
            ))
            fig_tm.update_layout(
                title=dict(text="All items — tile area ∝ purchase frequency",
                           font=dict(size=14, color=NAVY, family="Inter, Arial, sans-serif")),
                paper_bgcolor="white",
                margin=dict(l=5, r=5, t=40, b=5),
                height=460,
            )
            st.plotly_chart(fig_tm, width="stretch", key="dash_treemap")
            _pdf_secs.append({"title": "Item Popularity — All Items Treemap", "fig": fig_tm, "df": item_df[["item_name", "frequency"]].head(30)})

    _pdf_secs.append({"title": f"Top {top_n} Most Purchased Items", "fig": fig, "df": top.iloc[::-1][["item_name", "frequency", "pct"]]})
    _sec_dl("item_popularity", {
        f"Top {top_n} Items":    item_df.head(top_n),
        f"Bottom {bot_n} Items": item_df.tail(bot_n),
        "All Items":             item_df,
    })

    # ═════════════════════════════════════════════════════════════════════════
    # ★ Repeat Purchase & Basket Pattern
    # ═════════════════════════════════════════════════════════════════════════

    section_badge("Repeat Purchase & Basket Pattern", TEAL)

    @st.cache_data
    def _dash_members(f: tuple) -> pd.DataFrame:
        return analytics.member_activity(**dict(f))

    member_df = _dash_members(_f)
    fig_top50 = None

    with st.container(border=True):
        if not member_df.empty:
            # ── Row 1: Top 50 most active members — person-icon grid (10×5) ──
            top50m  = member_df.head(20).copy().reset_index(drop=True)
            n       = len(top50m)
            cols_n  = 5
            max_p   = float(top50m["total_purchases"].max())
            min_p   = float(top50m["total_purchases"].min())

            xs = [float(i % cols_n)        for i in range(n)]
            ys = [3.0 - float(i // cols_n) * 2.4 for i in range(n)]
            emoji_sizes = [
                int(20 + 14 * (float(r["total_purchases"]) - min_p) / max(max_p - min_p, 1))
                for _, r in top50m.iterrows()
            ]
            # badge colour: gold top-3, teal 4-10, grey rest
            badge_colors = [
                "#F5A623" if i < 3 else (TEAL if i < 10 else GREY)
                for i in range(n)
            ]

            fig_top50 = go.Figure()
            # invisible markers for hover tooltips
            fig_top50.add_trace(go.Scatter(
                x=xs, y=ys, mode="markers",
                marker=dict(size=[max(s + 10, 36) for s in emoji_sizes], color="rgba(0,0,0,0)"),
                hovertemplate=[
                    f"<b>#{int(r['member_number'])}</b><br>"
                    f"Rank {i+1}  ·  {int(r['total_purchases']):,} purchases<extra></extra>"
                    for i, (_, r) in enumerate(top50m.iterrows())
                ],
                showlegend=False,
            ))
            for i, (_, row) in enumerate(top50m.iterrows()):
                # person emoji
                fig_top50.add_annotation(
                    x=xs[i], y=ys[i], text="👤", showarrow=False,
                    font=dict(size=emoji_sizes[i]),
                )
                # rank badge (top-left)
                fig_top50.add_annotation(
                    x=xs[i] - 0.28, y=ys[i] + 0.52,
                    text=f"<b>{i+1}</b>", showarrow=False,
                    font=dict(size=7, color="white"),
                    bgcolor=badge_colors[i], borderpad=2,
                    bordercolor="white", borderwidth=1,
                )
                # member id + count below
                fig_top50.add_annotation(
                    x=xs[i], y=ys[i] - 0.68,
                    text=f"<b>#{int(row['member_number'])}</b><br>{int(row['total_purchases'])}",
                    showarrow=False,
                    font=dict(size=8, color=NAVY, family="Inter, Arial, sans-serif"),
                    align="center",
                )

            fig_top50.update_layout(
                title=dict(text="Top 20 most active members",
                           font=dict(size=14, color=NAVY, family="Inter, Arial, sans-serif")),
                paper_bgcolor="white", plot_bgcolor="white",
                xaxis=dict(visible=False, range=[-0.8, cols_n - 0.2]),
                yaxis=dict(visible=False, range=[ys[-1] - 1.5, ys[0] + 1.2]),
                height=680,
                margin=dict(l=10, r=10, t=40, b=10),
            )
            st.plotly_chart(fig_top50, width="stretch", key="dash_members_top50")

            # ── Row 2: Purchases-per-member histogram + avg line ───────────────
            avg_p = float(member_df["total_purchases"].mean())
            fig_hist = go.Figure()
            fig_hist.add_trace(go.Histogram(
                x=member_df["total_purchases"],
                nbinsx=40,
                marker=dict(
                    color=TEAL,
                    line=dict(color="white", width=1.2),
                ),
                opacity=0.9,
                hovertemplate="Purchases: %{x}<br>Members: %{y}<extra></extra>",
                name="Members",
            ))
            fig_hist.add_vline(
                x=avg_p,
                line_dash="dash",
                line_color=AMBER,
                line_width=2.5,
                annotation_text=f"Avg {avg_p:.0f}",
                annotation_position="top right",
                annotation_font=dict(color=AMBER, size=12),
            )
            fig_hist.update_layout(
                **_layout(title=dict(text="Number of purchases per member", font_size=14)),
                xaxis_title="Total purchases",
                yaxis_title="Members",
                height=380,
                showlegend=False,
            )
            st.plotly_chart(fig_hist, width="stretch", key="dash_purchases_dist")

            # ── Row 3: Shopping trips distribution (% of members by trip count) ─
            trip_counts = member_df["baskets"].value_counts().sort_index()
            trip_counts = trip_counts[trip_counts.index <= 20]
            total_m = len(member_df)
            trip_pct = (trip_counts / total_m * 100).round(1)
            trip_df  = pd.DataFrame({
                "trips": trip_counts.index.tolist(),
                "pct":   trip_pct.values.tolist(),
                "count": trip_counts.values.tolist(),
            })
            # highlight bars in the top third of % values (peak range)
            thresh = trip_df["pct"].nlargest(max(1, len(trip_df) // 3)).min()
            trip_colors = [BLUE if p >= thresh else GREY for p in trip_df["pct"]]
            fig_trips = go.Figure(go.Bar(
                x=trip_df["trips"],
                y=trip_df["pct"],
                marker=dict(color=trip_colors, line=dict(color="white", width=1)),
                text=trip_df["pct"].apply(lambda v: f"{v:.0f}%"),
                textposition="outside",
                cliponaxis=False,
                hovertemplate="<b>%{x} trip(s)</b><br>%{y:.1f}% of members<extra></extra>",
            ))
            fig_trips.update_layout(
                **_layout(
                    title=dict(text="Share of members by number of shopping trips", font_size=14),
                    xaxis=dict(showgrid=False, zeroline=False, dtick=1, tickfont=dict(color=MUTED)),
                ),
                xaxis_title="Shopping trips per member",
                yaxis_title="% of members",
                height=360,
                showlegend=False,
            )
            st.plotly_chart(fig_trips, width="stretch", key="dash_trips_dist")


    _pdf_secs.append({"title": "Top 20 Most Active Members", "fig": fig_top50, "df": member_df.head(20)[["member_number", "total_purchases", "baskets"]]})
    _sec_dl("member_activity", {
        "Top 20 Members": member_df.head(20),
        "All Members":    member_df,
    })

    # ═════════════════════════════════════════════════════════════════════════
    # ★ Relationship Between Items
    # ═════════════════════════════════════════════════════════════════════════

    section_badge("Relationship Between Items", AMBER)

    @st.cache_data
    def _dash_pairs(f: tuple, k: int) -> pd.DataFrame:
        return analytics.common_pairs(top_k=k, **dict(f))

    @st.cache_data
    def _dash_items_list(f: tuple) -> list[str]:
        return analytics.item_frequency(**dict(f))["item_name"].tolist()

    top_k     = st.slider("Top pairs to display", 5, 25, 15, key="dash_pairs_k")
    pairs_df  = _dash_pairs(_f, top_k)
    items_all = _dash_items_list(_f)

    with st.container(border=True):
        ri1, ri2 = st.columns(2)

        with ri1:
            st.markdown(f"<p style='color:{MUTED};font-size:0.9rem;margin-bottom:0.3rem'>Common item pairs — by support %</p>",
                        unsafe_allow_html=True)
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
                st.plotly_chart(fig, width="stretch", key="dash_pairs_chart")
            else:
                st.info("Not enough data for pair analysis.")

        with ri2:
            selected = st.selectbox("Also-bought: select item", items_all, key="dash_also")
            st.markdown(f"<p style='color:{MUTED};font-size:0.9rem;margin-bottom:0.3rem'>What people also buy with <b>{selected}</b></p>",
                        unsafe_allow_html=True)

            @st.cache_data
            def _dash_also(item: str, f: tuple) -> pd.DataFrame:
                return analytics.also_bought(item, **dict(f))

            also_df = _dash_also(selected, _f)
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
                st.plotly_chart(fig, width="stretch", key="dash_also_chart")
            else:
                st.info("No co-purchase data for this item.")

    # ── NetworkX co-occurrence network ────────────────────────────────────────

    @st.cache_data
    def _dash_pairs_network(f: tuple, k: int) -> pd.DataFrame:
        return analytics.common_pairs(top_k=k, **dict(f))

    if not item_df.empty:
        with st.container(border=True):
            net_k  = st.slider("Pairs in network", 20, 150, 60, key="dash_net_k")
            net_df = _dash_pairs_network(_f, net_k)

            G = nx.Graph()
            freq_map = dict(zip(item_df["item_name"], item_df["frequency"]))
            for _, row in net_df.iterrows():
                G.add_edge(row["item_a"], row["item_b"], weight=float(row["support"]))
            for node in G.nodes():
                G.nodes[node]["freq"] = freq_map.get(node, 1)

            import math
            import numpy as np

            hub      = max(G.nodes(), key=lambda n: G.degree(n))
            dist_map = nx.single_source_shortest_path_length(G, hub)
            shells: dict[int, list] = {}
            for node, d in dist_map.items():
                shells.setdefault(d, []).append(node)

            pos3: dict = {}
            golden = (1 + 5 ** 0.5) / 2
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
                           bgcolor="#F5F7FA",
                           camera=dict(
                               eye=dict(x=1.2, y=1.2, z=0.8),
                               up=dict(x=0, y=1, z=0),
                           ),
                           aspectmode="cube"),
                hoverlabel=dict(bgcolor="white", font_size=12),
            )
            st.plotly_chart(fig_net, width="stretch", key="dash_network")
            if net_df.empty:
                st.info("Not enough pair data to build a network.")

    _pdf_secs.append({"title": "Common Item Pairs", "fig": None, "df": analytics.common_pairs(top_k=50, **dict(_f))})
    _sec_dl("relationships", {
        "Common Pairs":  analytics.common_pairs(top_k=200, **dict(_f)),
        "Also Bought":   analytics.also_bought(selected, **dict(_f)) if "selected" in dir() and selected else pd.DataFrame(),
    })

    # ═════════════════════════════════════════════════════════════════════════
    # ★ Export
    # ═════════════════════════════════════════════════════════════════════════

    section_badge("Export", NAVY)

    with st.container(border=True):
        st.markdown("##### Export dashboard to PDF")
        st.caption("Renders all charts and data tables into a single PDF report.")
        if st.button("🖨 Generate PDF report", key="btn_gen_pdf"):
            with st.spinner("Rendering charts — this may take 20–30 seconds…"):
                try:
                    _pdf_data = _exporter.dashboard_pdf_bytes(
                        _pdf_secs, title="Basket Analytics Dashboard"
                    )
                    st.session_state["_dash_pdf"] = _pdf_data
                except Exception as _pdf_err:
                    st.error(f"PDF generation failed: {_pdf_err}")

        if "_dash_pdf" in st.session_state:
            st.download_button(
                "⬇ Download PDF",
                data=st.session_state["_dash_pdf"],
                file_name=f"dashboard_{date.today()}.pdf",
                mime="application/pdf",
                key="dl_dash_pdf",
                type="primary",
            )

    st.markdown("##### Export individual datasets")
    with st.container(border=True):
        ex1, ex2, ex3, ex4, ex5 = st.columns(5)
        ex1.download_button(
            "📥 Item frequency",
            data=_exporter.csv_bytes(analytics.item_frequency(**dict(_f))),
            file_name="item_frequency.csv", mime="text/csv",
            width="stretch", key="dl_items",
        )
        ex2.download_button(
            "📥 Member activity",
            data=_exporter.csv_bytes(analytics.member_activity(**dict(_f))),
            file_name="member_activity.csv", mime="text/csv",
            width="stretch", key="dl_members",
        )
        ex3.download_button(
            "📥 Item pairs",
            data=_exporter.csv_bytes(analytics.common_pairs(top_k=200, **dict(_f))),
            file_name="item_pairs.csv", mime="text/csv",
            width="stretch", key="dl_pairs",
        )
        ex4.download_button(
            "📥 Monthly activity",
            data=_exporter.csv_bytes(analytics.basket_activity_over_time("month", **dict(_f))),
            file_name="monthly_activity.csv", mime="text/csv",
            width="stretch", key="dl_activity",
        )
        ex5.download_button(
            "📥 Full report (Excel)",
            data=_exporter.excel_bytes({
                "Item Frequency":   analytics.item_frequency(**dict(_f)),
                "Member Activity":  analytics.member_activity(**dict(_f)),
                "Common Pairs":     analytics.common_pairs(top_k=200, **dict(_f)),
                "Monthly Activity": analytics.basket_activity_over_time("month", **dict(_f)),
            }),
            file_name="basket_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch", key="dl_excel",
        )


# ═════════════════════════════════════════════════════════════════════════════
# DOCUMENTATION
# ═════════════════════════════════════════════════════════════════════════════

with tab_docs:
    doc_tabs = st.tabs([
        "🏗️ Architecture", "⭐ Star Schema", "🔄 Data Flow",
        "🧪 Test Evidence", "📐 Methodology", "🧮 Algorithms", "🏛️ OOP Design",
    ])

    with doc_tabs[0]:
        st.header("System Architecture")
        st.markdown("The system follows a **layered architecture** with strict separation of concerns. All UI lives in a single `app.py` file, structured as three top-level tabs.")
        st.graphviz_chart("""
digraph Architecture {
    rankdir=TB
    node [shape=box style=filled fontname="Helvetica" fontsize=11]
    edge [fontsize=10]
    subgraph cluster_ui {
        label="Presentation Layer  (app.py — 3 tabs)"
        style=filled fillcolor="#e8f0fe"
        TabHome [label="🏠 Home\\nCRUD · Export"             fillcolor="#c5d8ff"]
        TabDash [label="📊 Dashboard\\nKPIs · Charts · PDF"  fillcolor="#c5d8ff"]
        TabDocs [label="📄 Documentation\\nArch · Tests"     fillcolor="#c5d8ff"]
    }
    subgraph cluster_service {
        label="Service Layer  (src/)"
        style=filled fillcolor="#e8fce8"
        Pipeline   [label="DataPipeline\\n(facade)"    fillcolor="#b7f0b7"]
        Analytics2 [label="BasketAnalytics"            fillcolor="#b7f0b7"]
        Algo2      [label="CooccurrenceGraph"          fillcolor="#b7f0b7"]
        Forecast   [label="Forecaster"                 fillcolor="#b7f0b7"]
        Exporter   [label="ReportExporter"             fillcolor="#b7f0b7"]
    }
    subgraph cluster_data {
        label="Data Layer  (src/)"
        style=filled fillcolor="#fff8e1"
        Loader  [label="DataLoader"       fillcolor="#ffe9a0"]
        Cleaner [label="DataCleaner"      fillcolor="#ffe9a0"]
        Repo    [label="BasketRepository" fillcolor="#ffe9a0"]
        DBMgr   [label="DatabaseManager"  fillcolor="#ffe9a0"]
    }
    subgraph cluster_storage {
        label="Storage"
        style=filled fillcolor="#fce8e8"
        SQLite [label="basket.db\\n(SQLite)" fillcolor="#ffb7b7" shape=cylinder]
        CSV    [label="Supermarket_dataset_PAI.csv" fillcolor="#ffb7b7" shape=note]
    }
    TabHome -> Pipeline; TabHome -> Repo; TabHome -> Exporter
    TabDash -> Analytics2; TabDash -> Algo2; TabDash -> Forecast; TabDash -> Exporter
    TabDocs -> DBMgr
    Pipeline -> Loader -> CSV
    Pipeline -> Cleaner; Pipeline -> Repo
    Analytics2 -> DBMgr; Repo -> DBMgr; DBMgr -> SQLite
    Forecast -> Analytics2
}
""")
        st.markdown("""
| Decision | Rationale |
|---|---|
| Single-page app (`app.py`) | All features in one file — no routing complexity, easier to deploy |
| SQLite (not MySQL) | Zero-install, file-portable, runs on Streamlit Cloud |
| `BasketRepository` owns all SQL | UI tabs never contain SQL — single responsibility |
| `DataPipeline` as facade | Hides load→clean→store wiring from the UI |
| `@st.cache_resource` for DB | One connection shared across all reruns |
| `@st.cache_data` for query results | Avoid re-querying on every widget interaction |
| Abstract base classes | Open/closed principle — swap providers without changing callers |
| `ReportExporter` for all output | Centralises CSV, Excel, Parquet, JSON and PDF generation |
""")

    with doc_tabs[1]:
        st.header("Star Schema (SQLite)")
        st.markdown("Grain of `fact_basket_item`: **one item in one basket**. `quantity` = merged duplicate rows.")
        st.graphviz_chart("""
digraph StarSchema {
    rankdir=LR
    node [shape=record fontname="Courier" fontsize=10]
    fact [label="{fact_basket_item|basket_item_id PK\\lbasket_id FK → CASCADE\\lmember_id FK\\litem_id FK\\ldate_id FK\\lquantity CHECK > 0\\lUNIQUE(basket_id, item_id)\\l}" fillcolor="#fff0c0" style=filled]
    dim_basket [label="{dim_basket|basket_id PK\\lbasket_key UNIQUE\\lbasket_size\\ldistinct_items\\l}" fillcolor="#c8e6ff" style=filled]
    dim_member [label="{dim_member|member_id PK\\lmember_number UNIQUE\\lfirst_purchase\\llast_purchase\\l}" fillcolor="#c8e6ff" style=filled]
    dim_item   [label="{dim_item|item_id PK\\litem_name UNIQUE\\loriginal_name\\l}" fillcolor="#c8e6ff" style=filled]
    dim_date   [label="{dim_date|date_id PK (YYYYMMDD)\\lfull_date UNIQUE\\lday_of_week\\lis_weekend\\lweek · month · year\\l}" fillcolor="#c8e6ff" style=filled]
    dim_basket -> fact [taillabel="1" headlabel="N"]
    dim_member -> fact [taillabel="1" headlabel="N"]
    dim_item   -> fact [taillabel="1" headlabel="N"]
    dim_date   -> fact [taillabel="1" headlabel="N"]
}
""")
        st.markdown("""
**Integrity rules**
- `ON DELETE CASCADE` — deleting a basket removes all its fact rows automatically
- `UNIQUE(basket_id, item_id)` — prevents duplicate item rows in one basket
- `PRAGMA foreign_keys = ON` — enforced on every connection
- `basket_size` / `distinct_items` — recalculated by `_refresh_basket_sizes()` after every write
""")
        st.subheader("Live row counts")
        counts2 = row_counts(repo)
        st.dataframe(
            pd.DataFrame({"Table": list(counts2.keys()), "Rows": list(counts2.values())}),
            hide_index=True,
        )

    with doc_tabs[2]:
        st.header("Data Flow — Pipeline")
        st.graphviz_chart("""
digraph Pipeline {
    rankdir=LR
    node [shape=box fontname="Helvetica" fontsize=11 style=filled]
    CSV   [label="CSV File\\n38,765 rows"   fillcolor="#ffe9a0" shape=note]
    Load  [label="DataLoader\\n• validate 3 columns\\n• read as str" fillcolor="#c5d8ff"]
    Clean [label="DataCleaner\\n• drop missing\\n• parse dd-mm-yyyy\\n• normalise names\\n• merge duplicates\\n• build basket_key" fillcolor="#c5d8ff"]
    Store [label="BasketRepository\\n• dim_member · dim_item\\n• dim_date · dim_basket\\n• fact_basket_item" fillcolor="#c5d8ff"]
    DB    [label="basket.db\\n38,006 fact rows" fillcolor="#ffb7b7" shape=cylinder]
    Anal  [label="BasketAnalytics\\n9 query methods" fillcolor="#b7f0b7"]
    Algo  [label="CooccurrenceGraph\\nbuild O(Σb²)\\ntop_k O(E log k)\\nBFS O(V+E)" fillcolor="#b7f0b7"]
    UI    [label="Streamlit UI" fillcolor="#e8fce8"]
    CSV -> Load -> Clean -> Store -> DB
    DB -> Anal -> UI
    DB -> Algo -> UI
}
""")
        st.markdown("""
| Cleaning step | Rule | Why |
|---|---|---|
| Drop missing | Any empty / NaN field | Unusable for analysis |
| Parse date | `dd-mm-yyyy` strict | Dataset format confirmed in EDA |
| Normalise names | strip + collapse spaces + lower | `'cream cheese '` ≠ `'cream cheese'` |
| Merge duplicates | member + date + item → quantity | Preserves purchasing signal |
| Basket key | `member_number\\|YYYY-MM-DD` | Unique, human-readable, sortable |

**EDA findings**

| Finding | Value |
|---|---|
| Total rows | 38,765 |
| Exact duplicates merged | 759 |
| Fact rows after merge | 38,006 |
| Items with trailing space | `cream cheese ` (358), `roll products ` (82) |
| Distinct items | 167 (graph nodes) |
| Distinct baskets | 14,963 |
| Members | 3,898 (IDs 1000–5000) |
| Date range | 2014-01-01 → 2015-12-30 |
""")

    with doc_tabs[3]:
        st.header("Test Evidence")
        if st.button("▶ Run pytest", type="primary"):
            with st.spinner("Running pytest…"):
                output, code = run_pytest()
            if code == 0:
                st.success("All tests passed ✅")
            else:
                st.error(f"Some tests failed (exit code {code})")
            lines = output.splitlines()
            test_rows = []
            for line in lines:
                if " PASSED" in line or " FAILED" in line:
                    status = "✅ PASSED" if " PASSED" in line else "❌ FAILED"
                    module = line.split("::")[0].replace("tests/", "") if "::" in line else ""
                    name   = line.split("::")[1].split(" ")[0] if "::" in line else line
                    test_rows.append({"Module": module, "Test": name, "Result": status})
            if test_rows:
                df_tests = pd.DataFrame(test_rows)
                passed = (df_tests["Result"] == "✅ PASSED").sum()
                c1, c2, c3 = st.columns(3)
                c1.metric("Total", len(df_tests)); c2.metric("Passed", passed); c3.metric("Failed", len(df_tests)-passed)
                st.dataframe(df_tests, hide_index=True, height=500)
            with st.expander("Full pytest output"):
                st.code(output, language="text")
        else:
            st.info("Click '▶ Run pytest' to execute the test suite.")
        st.markdown("""
| Test file | Module | Tests | What they verify |
|---|---|---|---|
| `test_loader.py` | `src/loader.py` | 6 | Column validation, missing columns, file-not-found, real CSV shape |
| `test_cleaner.py` | `src/cleaner.py` | 15 | Normalisation, missing drop, invalid date drop, duplicate merge, basket key |
| `test_repository.py` | `src/repository.py` | 16 | Insert, search, update, delete cascade, `add_record` upsert, SQL injection guard |
""")

    with doc_tabs[4]:
        st.header("Methodology")
        st.subheader("1. Research and planning")
        st.markdown("""
- Reviewed coursework brief (§1–§6) for all required outputs
- Conducted EDA on `Supermarket_dataset_PAI.csv` (38,765 rows, 3 columns) in `EDA_preprocessing.ipynb`
- Designed star schema to support all required queries without self-joins (except pair analysis)
- Selected SQLite for portability and Streamlit Cloud compatibility
""")
        st.subheader("2. OOP design principles")
        st.markdown("""
| Principle | Application |
|---|---|
| **Single responsibility** | `DataLoader` only reads; `DataCleaner` only cleans; `BasketRepository` only writes SQL |
| **Open/closed** | `Forecaster` is an ABC — new providers add a subclass, not a switch |
| **Dependency inversion** | `BasketAnalytics` depends on `DatabaseManager`, not on SQLite directly |
| **Composition** | `DataPipeline` composes `DataLoader`, `DataCleaner`, `BasketRepository` |
| **Encapsulation** | `_adj` dict in `CooccurrenceGraph` is private; callers use public methods only |
""")
        st.subheader("3. Duplicate handling")
        st.markdown("""
Duplicates are **merged** (not dropped) because the same member buying the same item on the same
day could be multiple units or a data entry error. Both interpretations preserve purchasing signal
better than a silent drop. The `quantity` column holds the merged count.
""")

    with doc_tabs[5]:
        st.header("Algorithm — Co-occurrence Graph")
        st.subheader("Data structure")
        st.code("""_adj: dict[str, dict[str, int]]
# _adj[item_a][item_b] = number of baskets containing both items""", language="python")
        st.markdown("Nested adjacency dict gives O(1) neighbour lookup and O(1) edge-weight access.")
        st.subheader("Complexity")
        st.markdown("""
| Operation | Complexity | Implementation |
|---|---|---|
| `build` | O(Σ b²) | Nested loop per basket; b = items per basket |
| `top_k_neighbours` | O(d log k) | `heapq.nlargest` on neighbour dict; d = degree |
| `top_k_pairs` | O(E log k) | `heapq.nlargest` over all E edges |
| `related_items` (BFS) | O(V + E) | `collections.deque` BFS |
""")
        st.subheader("Why BFS and not DFS?")
        st.markdown("""BFS guarantees items are returned in **order of distance from the seed** (nearest neighbours first).
Depth-limited recommendations are predictable: depth=1 = direct co-purchasers, depth=2 = second-order.""")
        st.subheader("Live graph statistics")

        @st.cache_data
        def _graph_stats(_db):
            from src.algorithms import CooccurrenceGraph
            rows = _db.query("""
                SELECT b.basket_key, i.item_name
                FROM   fact_basket_item f
                JOIN   dim_basket b ON b.basket_id = f.basket_id
                JOIN   dim_item   i ON i.item_id   = f.item_id
            """)
            baskets: dict[str, list[str]] = {}
            for _, row in rows.iterrows():
                baskets.setdefault(row["basket_key"], []).append(row["item_name"])
            g = CooccurrenceGraph(); g.build(baskets)
            return len(g.nodes()), g.edge_count(), g.top_k_pairs(5)

        if st.button("▶ Compute graph statistics", key="btn_graph"):
            with st.spinner("Building graph…"):
                n_nodes, n_edges, top5 = _graph_stats(db)
            c1, c2 = st.columns(2)
            c1.metric("Nodes (items)", f"{n_nodes:,}"); c2.metric("Edges (pairs)", f"{n_edges:,}")
            st.dataframe(pd.DataFrame(top5, columns=["Item A", "Item B", "Co-baskets"]), hide_index=True)
        else:
            st.info("Click '▶ Compute graph statistics' to build the co-occurrence graph.")

    with doc_tabs[6]:
        st.header("OOP Class Hierarchy")
        st.graphviz_chart("""
digraph OOP {
    rankdir=TB
    node [shape=box fontname="Helvetica" fontsize=11 style=filled]
    subgraph cluster_pipeline {
        label="Pipeline" style=filled fillcolor="#fffde7"
        DataLoader [fillcolor="#fff9c4"]; DataCleaner [fillcolor="#fff9c4"]
        DataPipeline [fillcolor="#fff9c4"]; CleaningReport [fillcolor="#fff9c4" shape=note]
    }
    subgraph cluster_db {
        label="Data access" style=filled fillcolor="#e3f2fd"
        DatabaseManager [fillcolor="#bbdefb"]; BasketRepository [fillcolor="#bbdefb"]
    }
    subgraph cluster_analytics {
        label="Analytics" style=filled fillcolor="#e8f5e9"
        BasketAnalytics [fillcolor="#c8e6c9"]
    }
    subgraph cluster_algo {
        label="Algorithm" style=filled fillcolor="#fce4ec"
        CooccurrenceGraph [fillcolor="#f8bbd0"]
    }
    subgraph cluster_forecast {
        label="Forecast hierarchy" style=filled fillcolor="#ede7f6"
        Forecaster_ABC [label="Forecaster (ABC)" fillcolor="#d1c4e9"]
        HoltForecaster [fillcolor="#d1c4e9"]
        MAForecaster   [label="MovingAverageForecaster" fillcolor="#d1c4e9"]
        Forecaster_ABC -> HoltForecaster; Forecaster_ABC -> MAForecaster
    }
    subgraph cluster_export {
        label="Export" style=filled fillcolor="#f3e5f5"
        ReportExporter [fillcolor="#e1bee7"]
    }
    DataPipeline -> DataLoader; DataPipeline -> DataCleaner; DataPipeline -> BasketRepository
    DataCleaner -> CleaningReport; BasketRepository -> DatabaseManager; BasketAnalytics -> DatabaseManager
}
""")
        st.markdown("""
| Class | Responsibility |
|---|---|
| `AppConfig` | Load + hold all settings from `config.yaml` |
| `DataLoader` | Read CSV; validate required columns |
| `DataCleaner` | Apply all 5 cleaning rules; return `CleaningReport` |
| `DatabaseManager` | Own the SQLite connection; expose `query()` and `create_schema()` |
| `BasketRepository` | All SQL reads and writes (CRUD + summaries) |
| `DataPipeline` | Facade: load → clean → store + `ensure_database()` |
| `BasketAnalytics` | 9 analytical query methods (read-only) |
| `CooccurrenceGraph` | Build + query the item co-occurrence graph |
| `Forecaster` (ABC) | Contract for monthly basket forecasters |
| `HoltForecaster` | Holt double exponential smoothing via statsmodels |
| `MovingAverageForecaster` | 3-month moving-average baseline |
| `ReportExporter` | Generate CSV, Excel, Parquet, JSON and PDF dashboard exports |
""")
