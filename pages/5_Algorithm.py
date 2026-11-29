"""Algorithm page — co-occurrence graph, top-k pairs, BFS related items."""

import pandas as pd
import streamlit as st

from src.algorithms import CooccurrenceGraph
from src.config import AppConfig
from src.database import DatabaseManager
from src.pipeline import DataPipeline
from src.repository import BasketRepository

st.set_page_config(page_title="Algorithm", page_icon="🔗", layout="wide")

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
    return db, BasketRepository(db), cfg


db, repo, cfg = get_db()


@st.cache_data
def build_graph(_db) -> CooccurrenceGraph:
    """Load baskets from DB and build the co-occurrence graph."""
    sql = """
        SELECT b.basket_key, i.item_name
        FROM   fact_basket_item f
        JOIN   dim_basket b ON b.basket_id = f.basket_id
        JOIN   dim_item   i ON i.item_id   = f.item_id
    """
    rows = _db.query(sql)
    baskets: dict[str, list[str]] = {}
    for _, row in rows.iterrows():
        baskets.setdefault(row["basket_key"], []).append(row["item_name"])
    g = CooccurrenceGraph()
    g.build(baskets)
    return g


st.title("🔗 Co-occurrence Graph")

with st.spinner("Building graph…"):
    graph = build_graph(db)

n_nodes = len(graph.nodes())
n_edges = graph.edge_count()

k1, k2, k3 = st.columns(3)
k1.metric("Nodes (items)", f"{n_nodes:,}")
k2.metric("Edges (pairs)", f"{n_edges:,}")
k3.metric("Algorithm", "Adjacency dict + heapq + BFS")

st.divider()

# ── top-k pairs ───────────────────────────────────────────────────────────────

st.subheader("Top-K global pairs")
st.caption("Uses heapq.nlargest — O(E log k)")
top_k = st.slider("K", min_value=5, max_value=50, value=10, key="topk_global")

pairs = graph.top_k_pairs(top_k)
pairs_df = pd.DataFrame(pairs, columns=["item_a", "item_b", "co_baskets"])
pairs_df.index = pairs_df.index + 1
st.dataframe(pairs_df, use_container_width=True)

st.divider()

# ── neighbours for one item ───────────────────────────────────────────────────

st.subheader("Top-K neighbours for a selected item")
st.caption("Uses heapq.nlargest — O(d log k) where d = degree")

items = sorted(graph.nodes())
selected = st.selectbox("Item", items, key="nbr_item")
top_n = st.slider("K neighbours", 5, 30, 10, key="topk_nbr")

nbrs = graph.top_k_neighbours(selected, top_n)
nbr_df = pd.DataFrame(nbrs, columns=["neighbour", "co_baskets"])
nbr_df.index = nbr_df.index + 1
st.dataframe(nbr_df, use_container_width=True)

st.divider()

# ── BFS related items ─────────────────────────────────────────────────────────

st.subheader("Related items (BFS)")
st.caption("O(V + E) — explores neighbours up to the given depth")

bfs_item = st.selectbox("Seed item", items, key="bfs_item")
depth = st.radio("Depth", [1, 2, 3], index=1, horizontal=True)

related = graph.related_items(bfs_item, int(depth))
st.write(f"**{len(related)}** items reachable from *{bfs_item}* at depth {depth}:")

if related:
    # Show with weights at depth 1 for context
    weight_map = dict(graph.top_k_neighbours(bfs_item, k=len(graph.nodes())))
    related_df = pd.DataFrame(
        [{"item": r, "direct_weight": weight_map.get(r, "-")} for r in related]
    )
    st.dataframe(related_df, use_container_width=True)
else:
    st.info("No related items found.")

st.divider()

# ── complexity notes ──────────────────────────────────────────────────────────

with st.expander("Complexity summary"):
    st.markdown("""
| Operation | Complexity | Implementation |
|---|---|---|
| Graph build | O(Σ b²) | Nested loop over basket items |
| top_k_neighbours | O(d log k) | `heapq.nlargest` on neighbour dict |
| top_k_pairs | O(E log k) | `heapq.nlargest` over all edges |
| related_items (BFS) | O(V + E) | `collections.deque` BFS |

Where b = items per basket, d = degree of node, E = edges, V = nodes.
    """)
