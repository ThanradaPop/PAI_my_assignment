"""Tests for CooccurrenceGraph — key concept tests only."""

import pytest

from src.algorithms import CooccurrenceGraph


@pytest.fixture
def g():
    graph = CooccurrenceGraph()
    graph.build({
        "b1": ["milk", "bread", "eggs"],
        "b2": ["milk", "bread"],
        "b3": ["milk", "butter"],
    })
    return graph


def test_build_accumulates_edge_weights(g):
    """milk-bread appear together in b1 and b2 → weight == 2."""
    assert g.neighbours("milk")["bread"] == 2


def test_edge_count_undirected(g):
    """Each undirected pair is counted once: milk-bread, milk-eggs, milk-butter, bread-eggs = 4."""
    assert g.edge_count() == 4


def test_top_k_pairs_respects_k(g):
    """top_k_pairs(k) returns at most k pairs."""
    pairs = g.top_k_pairs(3)
    assert len(pairs) == 3


def test_top_k_neighbours_sorted_by_weight(g):
    """top_k_neighbours returns neighbours in descending weight order; bread is highest for milk."""
    nbrs = g.top_k_neighbours("milk", k=3)
    assert nbrs[0] == ("bread", 2)
    weights = [w for _, w in nbrs]
    assert weights == sorted(weights, reverse=True)


def test_related_items_bfs_depth_1(g):
    """related_items(depth=1) returns only direct neighbours."""
    result = g.related_items("bread", depth=1)
    assert set(result) == {"milk", "eggs"}


def test_related_items_bfs_depth_2_includes_second_hop(g):
    """related_items(depth=2) from bread reaches butter via milk."""
    result = g.related_items("bread", depth=2)
    assert "butter" in result


def test_related_items_unknown_node_returns_empty(g):
    """Querying a node not in the graph returns []."""
    assert g.related_items("nonexistent") == []


def test_build_clears_previous_state():
    """Calling build() twice replaces the previous graph."""
    g2 = CooccurrenceGraph()
    g2.build({"b1": ["a", "b"]})
    g2.build({"b2": ["c", "d"]})
    assert "a" not in g2.nodes()
    assert "c" in g2.nodes()
