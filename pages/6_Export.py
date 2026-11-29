"""Export page — download filtered CSV, Excel report, and chart PNGs."""

import streamlit as st

from src.analytics import BasketAnalytics
from src.config import AppConfig
from src.exporter import ReportExporter
from src.pipeline import DataPipeline
from src.visualisation import VisualisationService

st.set_page_config(page_title="Export", page_icon="📥", layout="wide")


@st.cache_resource
def get_resources():
    cfg = AppConfig.from_yaml("config.yaml")
    db, _ = DataPipeline(cfg).ensure_database()
    return db


db = get_resources()
analytics = BasketAnalytics(db)
vis = VisualisationService()
exporter = ReportExporter()

st.title("📥 Export")

# ── filter panel ──────────────────────────────────────────────────────────────

with st.expander("Filters (optional)", expanded=False):
    c1, c2, c3 = st.columns(3)
    with c1:
        yr    = st.selectbox("Year",  [None, 2014, 2015], format_func=lambda x: "All" if x is None else str(x))
        mo    = st.selectbox("Month", [None] + list(range(1, 13)), format_func=lambda x: "All" if x is None else str(x))
    with c2:
        dr    = st.date_input("Date range", value=[], key="export_dr")
        start = str(dr[0]) if len(dr) > 0 else None
        end   = str(dr[1]) if len(dr) > 1 else None
    with c3:
        mb = st.number_input("Min basket size", min_value=1, value=1, step=1)
        mb = int(mb) if mb > 1 else None

# shared filter kwargs
F = dict(start_date=start, end_date=end, year=yr, month=mo, min_basket_size=mb)

st.divider()

# ── CSV exports ───────────────────────────────────────────────────────────────

st.subheader("CSV downloads")

item_df   = analytics.item_frequency(**F)
member_df = analytics.member_activity(**F)
pairs_df  = analytics.common_pairs(top_k=50, **F)

col1, col2, col3 = st.columns(3)

with col1:
    st.write("**Item frequency**")
    st.download_button("Download CSV", data=exporter.csv_bytes(item_df),
                       file_name="item_frequency.csv", mime="text/csv")

with col2:
    st.write("**Member activity**")
    st.download_button("Download CSV", data=exporter.csv_bytes(member_df),
                       file_name="member_activity.csv", mime="text/csv")

with col3:
    st.write("**Common pairs**")
    st.download_button("Download CSV", data=exporter.csv_bytes(pairs_df),
                       file_name="common_pairs.csv", mime="text/csv")

st.divider()

# ── Excel report ──────────────────────────────────────────────────────────────

st.subheader("Full Excel report")
st.caption("All analytics sheets in one workbook.")

if st.button("Generate Excel report", type="primary"):
    with st.spinner("Building workbook…"):
        sheets = {
            "Items":           analytics.item_frequency(**F),
            "Members":         analytics.member_activity(**F),
            "Monthly activity": analytics.basket_activity_over_time("month", **F),
            "Basket sizes":    analytics.basket_size_distribution(**F),
            "Pairs":           analytics.common_pairs(top_k=50, **F),
        }
        xlsx = exporter.excel_bytes(sheets)
    st.download_button(
        "Download Excel", data=xlsx,
        file_name="basket_analytics_report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

st.divider()

# ── chart PNGs ────────────────────────────────────────────────────────────────

st.subheader("Chart downloads (PNG)")

chart_col1, chart_col2 = st.columns(2)

with chart_col1:
    if not item_df.empty:
        fig_items = vis.item_frequency_chart(item_df)
        st.pyplot(fig_items)
        st.download_button(
            "Download item frequency chart",
            data=exporter.figure_bytes(fig_items),
            file_name="item_frequency.png", mime="image/png",
        )

with chart_col2:
    pairs_chart_df = analytics.common_pairs(top_k=15, **F)
    if not pairs_chart_df.empty:
        fig_pairs = vis.pairs_chart(pairs_chart_df)
        st.pyplot(fig_pairs)
        st.download_button(
            "Download pairs chart",
            data=exporter.figure_bytes(fig_pairs),
            file_name="common_pairs.png", mime="image/png",
        )
