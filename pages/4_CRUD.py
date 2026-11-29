"""CRUD page — add, update, delete basket records."""

from datetime import date

import streamlit as st

from src.config import AppConfig
from src.database import DatabaseManager
from src.pipeline import DataPipeline
from src.repository import BasketRepository

st.set_page_config(page_title="CRUD", page_icon="✏️", layout="wide")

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
def get_repo():
    cfg = AppConfig.from_yaml("config.yaml")
    db, _ = DataPipeline(cfg).ensure_database()
    return BasketRepository(db)


repo = get_repo()


@st.cache_data
def all_items(_r):
    df = _r.top_items(k=500)
    return df["item_name"].tolist()


st.title("✏️ CRUD — Basket Records")

tab_add, tab_update, tab_delete, tab_view = st.tabs(
    ["➕ Add record", "✏️ Update quantity", "🗑️ Delete", "🔍 View basket"]
)

# ── ADD ───────────────────────────────────────────────────────────────────────

with tab_add:
    st.subheader("Add a purchase record")
    with st.form("add_form"):
        member_no = st.number_input("Member number", min_value=1000, max_value=9999, value=1808, step=1)
        purchase_date = st.date_input("Date", value=date(2015, 1, 1))
        item_name = st.text_input("Item name (exact, lowercase)")
        quantity = st.number_input("Quantity", min_value=1, value=1, step=1)
        submitted = st.form_submit_button("Add", type="primary")

    if submitted:
        if not item_name.strip():
            st.error("Item name cannot be empty.")
        else:
            try:
                repo.add_record(int(member_no), purchase_date, item_name.strip().lower(), int(quantity))
                all_items.clear()
                st.success(
                    f"Added: member {member_no} bought '{item_name.strip().lower()}' "
                    f"× {quantity} on {purchase_date}."
                )
            except Exception as e:
                st.error(f"Error: {e}")

# ── UPDATE ────────────────────────────────────────────────────────────────────

with tab_update:
    st.subheader("Update quantity in a basket")
    with st.form("update_form"):
        basket_key_u = st.text_input("Basket key (Member_number|YYYY-MM-DD)", placeholder="1808|2015-01-15")
        item_u = st.selectbox("Item", all_items(repo), key="item_u")
        new_qty = st.number_input("New quantity", min_value=1, value=1, step=1)
        submitted_u = st.form_submit_button("Update", type="primary")

    if submitted_u:
        try:
            rows = repo.update_quantity(basket_key_u.strip(), item_u, int(new_qty))
            if rows:
                st.success(f"Updated {rows} row(s) — basket {basket_key_u}, item '{item_u}' → qty {new_qty}.")
            else:
                st.warning("No matching record found. Check basket key and item name.")
        except ValueError as e:
            st.error(str(e))
        except Exception as e:
            st.error(f"Error: {e}")

# ── DELETE ────────────────────────────────────────────────────────────────────

with tab_delete:
    st.subheader("Delete records")
    del_mode = st.radio("Delete", ["Whole basket", "One item from basket"], horizontal=True)

    with st.form("delete_form"):
        basket_key_d = st.text_input("Basket key", placeholder="1808|2015-01-15", key="bk_del")
        item_d = None
        if del_mode == "One item from basket":
            item_d = st.selectbox("Item to remove", all_items(repo), key="item_d")
        confirmed = st.checkbox("I understand this action is irreversible")
        submitted_d = st.form_submit_button("Delete", type="primary")

    if submitted_d:
        if not confirmed:
            st.error("Please tick the confirmation checkbox.")
        else:
            try:
                if del_mode == "Whole basket":
                    rows = repo.delete_basket(basket_key_d.strip())
                    msg = f"Deleted basket '{basket_key_d}' ({rows} row(s) affected)."
                else:
                    rows = repo.delete_item_from_basket(basket_key_d.strip(), item_d)
                    msg = f"Removed '{item_d}' from basket '{basket_key_d}' ({rows} row(s))."
                st.success(msg) if rows else st.warning("No matching record found.")
            except Exception as e:
                st.error(f"Error: {e}")

# ── VIEW ──────────────────────────────────────────────────────────────────────

with tab_view:
    st.subheader("View a basket")
    basket_key_v = st.text_input("Basket key", placeholder="1808|2015-01-15", key="bk_view")
    if st.button("Load"):
        df = repo.get_basket(basket_key_v.strip())
        if df.empty:
            st.warning("Basket not found.")
        else:
            st.dataframe(df, use_container_width=True)
            st.caption(f"{len(df)} item(s), total qty {df['quantity'].sum()}")
