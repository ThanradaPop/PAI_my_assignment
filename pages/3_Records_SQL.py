"""SQL Explorer page — parameterised read-only queries with example library."""

import streamlit as st

from src.config import AppConfig
from src.database import DatabaseManager
from src.pipeline import DataPipeline
from src.repository import BasketRepository

st.set_page_config(page_title="SQL Explorer", page_icon="🗄️", layout="wide")

with st.sidebar:
    st.title("🛒 Basket Analytics")
    st.divider()
    st.page_link("app.py", label="Home", icon="🏠")
    st.page_link("pages/2_Analytics.py", label="Analytics", icon="📊")
    st.page_link("pages/3_Records_SQL.py", label="SQL Explorer", icon="🗄️")
    st.page_link("pages/4_CRUD.py", label="CRUD", icon="✏️")
    st.page_link("pages/5_Algorithm.py", label="Algorithm", icon="🔗")
    st.page_link("pages/6_Export.py", label="Export", icon="📥")


@st.cache_resource
def get_db():
    cfg = AppConfig.from_yaml("config.yaml")
    db, _ = DataPipeline(cfg).ensure_database()
    return db


db = get_db()

st.title("🗄️ SQL Explorer")
st.caption("SELECT queries only. Tables: fact_basket_item · dim_member · dim_item · dim_date · dim_basket")

# ── example queries ───────────────────────────────────────────────────────────

EXAMPLES = {
    "Top 10 items by quantity": (
        "SELECT i.item_name, SUM(f.quantity) AS qty\n"
        "FROM   fact_basket_item f\n"
        "JOIN   dim_item i ON i.item_id = f.item_id\n"
        "GROUP  BY i.item_name\n"
        "ORDER  BY qty DESC\n"
        "LIMIT  10"
    ),
    "Monthly basket counts": (
        "SELECT d.year || '-' || printf('%02d', d.month) AS month,\n"
        "       COUNT(DISTINCT b.basket_id) AS baskets\n"
        "FROM   fact_basket_item f\n"
        "JOIN   dim_date   d ON d.date_id   = f.date_id\n"
        "JOIN   dim_basket b ON b.basket_id = f.basket_id\n"
        "GROUP  BY month\n"
        "ORDER  BY month"
    ),
    "Basket size distribution": (
        "SELECT distinct_items, COUNT(*) AS baskets\n"
        "FROM   dim_basket\n"
        "GROUP  BY distinct_items\n"
        "ORDER  BY distinct_items"
    ),
    "Top 10 most active members": (
        "SELECT m.member_number, SUM(f.quantity) AS total_qty\n"
        "FROM   fact_basket_item f\n"
        "JOIN   dim_member m ON m.member_id = f.member_id\n"
        "GROUP  BY m.member_number\n"
        "ORDER  BY total_qty DESC\n"
        "LIMIT  10"
    ),
    "Top 15 item pairs (co-occurrence)": (
        "SELECT ia.item_name AS item_a, ib.item_name AS item_b,\n"
        "       COUNT(*) AS pair_count\n"
        "FROM   fact_basket_item fa\n"
        "JOIN   fact_basket_item fb\n"
        "         ON fa.basket_id = fb.basket_id AND fa.item_id < fb.item_id\n"
        "JOIN   dim_item ia ON ia.item_id = fa.item_id\n"
        "JOIN   dim_item ib ON ib.item_id = fb.item_id\n"
        "GROUP  BY fa.item_id, fb.item_id\n"
        "ORDER  BY pair_count DESC\n"
        "LIMIT  15"
    ),
    "Member 1808 purchase history": (
        "SELECT d.full_date, i.item_name, f.quantity\n"
        "FROM   fact_basket_item f\n"
        "JOIN   dim_member m ON m.member_id = f.member_id\n"
        "JOIN   dim_date   d ON d.date_id   = f.date_id\n"
        "JOIN   dim_item   i ON i.item_id   = f.item_id\n"
        "WHERE  m.member_number = 1808\n"
        "ORDER  BY d.full_date"
    ),
}

example = st.selectbox("Load example query", ["— custom —"] + list(EXAMPLES))
default = EXAMPLES.get(example, EXAMPLES["Top 10 items by quantity"])

user_sql = st.text_area("SQL", value=default, height=150, key="sql_input")
row_limit = st.number_input("Row limit", min_value=10, max_value=10000, value=500, step=100)

if st.button("Run", type="primary"):
    sql = user_sql.strip()
    if not sql.upper().startswith("SELECT"):
        st.error("Only SELECT queries are allowed.")
    else:
        try:
            sql_clean = sql.rstrip(";")
            # Only add row limit if query doesn't already have one
            if "LIMIT" not in sql_clean.upper():
                sql_clean = f"{sql_clean} LIMIT {int(row_limit)}"
            result = db.query(sql_clean)
            st.dataframe(result, use_container_width=True, height=450)
            st.caption(f"{len(result):,} rows | limit {row_limit:,}")
        except Exception as e:
            st.error(f"Query error: {e}")
