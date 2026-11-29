"""Supermarket Basket Data Management and AI-Ready Analytics System — single-page entry point."""

import subprocess
import sys
from datetime import date

import pandas as pd
import streamlit as st

import plotly.graph_objects as _go  # pre-warms plotly for Report page

from src.analytics import BasketAnalytics
from src.config import AppConfig
from src.database import DatabaseManager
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


# ── header ────────────────────────────────────────────────────────────────────

st.markdown("""
<h1 style="font-size:1.75rem;font-weight:800;color:#051C2C;margin-bottom:0.1rem">
  🛒 Supermarket Basket Data Management &amp; AI-Ready Analytics System
</h1>
<p style="color:#5E6A75;margin:0 0 0.5rem 0;font-size:0.95rem">
  WM9QF-15 · Warwick WMG
</p>""", unsafe_allow_html=True)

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

    with crud_add:
        with st.form("add_form"):
            a1, a2, a3, a4 = st.columns([2, 2, 3, 1])
            member_no     = a1.number_input("Member number", min_value=1000, max_value=9999, value=1808, step=1)
            purchase_date = a2.date_input("Date", value=date(2015, 1, 1))
            item_name     = a3.text_input("Item name (exact, lowercase)")
            quantity      = a4.number_input("Qty", min_value=1, value=1, step=1)
            submitted     = st.form_submit_button("Add record", type="primary")
        if submitted:
            if not item_name.strip():
                st.error("Item name cannot be empty.")
            else:
                try:
                    repo.add_record(int(member_no), purchase_date, item_name.strip().lower(), int(quantity))
                    get_all_records.clear()
                    st.success(f"Added: member {int(member_no)} · '{item_name.strip().lower()}' × {int(quantity)} · {purchase_date}")
                except Exception as e:
                    st.error(f"Error: {e}")

    with crud_view:
        v1, v2 = st.columns([3, 1])
        basket_key_v = v1.text_input("Basket key (Member_number|YYYY-MM-DD)", placeholder="1808|2015-01-15", key="bk_view")
        v2.markdown("<br>", unsafe_allow_html=True)
        if v2.button("Load", type="primary", key="btn_load"):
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
        del_mode = st.radio("Delete", ["Whole basket", "One item from basket"], horizontal=True, label_visibility="collapsed")
        with st.form("delete_form"):
            d1, d2 = st.columns([3, 3])
            basket_key_d = d1.text_input("Basket key", placeholder="1808|2015-01-15")
            item_d = d2.selectbox("Item to remove", items_list) if del_mode == "One item from basket" else None
            confirmed  = st.checkbox("I understand this action is irreversible")
            submitted_d = st.form_submit_button("Delete", type="primary")
        if submitted_d:
            if not confirmed:
                st.error("Please tick the confirmation checkbox.")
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
    fc1, fc2, fc3 = st.columns([3, 2, 1])
    search    = fc1.text_input("Search item",   placeholder="e.g. whole milk",   label_visibility="collapsed")
    member_in = fc2.text_input("Member number", placeholder="e.g. 1808",         label_visibility="collapsed")
    limit_sel = fc3.selectbox("Rows", [500, 1000, 2000], label_visibility="collapsed")

    df_rec = get_all_records(2000)
    if search:
        df_rec = df_rec[df_rec["item_name"].str.contains(search, case=False, na=False)]
    if member_in.strip():
        try:
            df_rec = df_rec[df_rec["member_number"] == int(member_in.strip())]
        except ValueError:
            st.warning("Member number must be an integer.")
    df_rec = df_rec.head(limit_sel)

    st.dataframe(df_rec, width="stretch", height=480)
    st.caption(f"Showing {len(df_rec):,} records")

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
# DASHBOARD — link to Report page
# ═════════════════════════════════════════════════════════════════════════════

with tab_dash:
    st.markdown("""
    <div style="text-align:center;padding:3rem 0 2rem 0">
      <div style="font-size:4rem">📊</div>
      <h2 style="color:#051C2C;font-size:1.6rem">Analytics Dashboard</h2>
      <p style="color:#5E6A75;font-size:1rem;max-width:520px;margin:0 auto 1.5rem auto">
        Filterable KPI dashboard covering purchasing behavior,
        item popularity, basket patterns, and item relationships.
      </p>
    </div>""", unsafe_allow_html=True)

    _, btn_col, _ = st.columns([2, 2, 2])
    with btn_col:
        st.page_link("pages/Report.py", label="Open Analytics Dashboard →", icon="📊")


# ═════════════════════════════════════════════════════════════════════════════
# DOCUMENTATION
# ═════════════════════════════════════════════════════════════════════════════

with tab_docs:
    st.caption("WM9QF-15 Programming for Artificial Intelligence · Warwick WMG")

    doc_tabs = st.tabs([
        "🏗️ Architecture", "⭐ Star Schema", "🔄 Data Flow",
        "🧪 Test Evidence", "📐 Methodology", "🧮 Algorithms", "🏛️ OOP Design",
    ])

    with doc_tabs[0]:
        st.header("System Architecture")
        st.markdown("The system follows a **layered architecture** with strict separation of concerns.")
        st.graphviz_chart("""
digraph Architecture {
    rankdir=TB
    node [shape=box style=filled fontname="Helvetica" fontsize=11]
    edge [fontsize=10]
    subgraph cluster_ui {
        label="Presentation Layer  (Streamlit)"
        style=filled fillcolor="#e8f0fe"
        Home       [label="app.py\\nHome · CRUD · Dashboard"  fillcolor="#c5d8ff"]
        Report     [label="pages/Report.py\\nAnalytics Dashboard" fillcolor="#c5d8ff"]
        SQL        [label="pages/3_Records_SQL.py"             fillcolor="#c5d8ff"]
        Algo       [label="pages/5_Algorithm.py"              fillcolor="#c5d8ff"]
        Export     [label="pages/6_Export.py"                 fillcolor="#c5d8ff"]
    }
    subgraph cluster_service {
        label="Service Layer  (src/)"
        style=filled fillcolor="#e8fce8"
        Pipeline   [label="DataPipeline\\n(facade)"    fillcolor="#b7f0b7"]
        Analytics2 [label="BasketAnalytics"            fillcolor="#b7f0b7"]
        Algo2      [label="CooccurrenceGraph"          fillcolor="#b7f0b7"]
        Forecast   [label="Forecaster"                 fillcolor="#b7f0b7"]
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
    Home -> Pipeline; Home -> Repo; Home -> Analytics2
    Report -> Analytics2
    SQL -> DBMgr; Algo -> Algo2; Export -> Analytics2
    Pipeline -> Loader -> CSV
    Pipeline -> Cleaner; Pipeline -> Repo
    Analytics2 -> DBMgr; Repo -> DBMgr; DBMgr -> SQLite
    Forecast -> Analytics2
}
""")
        st.markdown("""
| Decision | Rationale |
|---|---|
| SQLite (not MySQL) | Zero-install, file-portable, runs on Streamlit Cloud |
| `BasketRepository` owns all SQL | Pages never contain SQL — single responsibility |
| `DataPipeline` as facade | Hides load→clean→store wiring from the UI |
| `@st.cache_resource` for DB | One connection shared across all reruns |
| `@st.cache_data` for query results | Avoid re-querying on every widget interaction |
| Abstract base classes | Open/closed principle — swap providers without changing callers |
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
""")
