"""Tests for BasketAnalytics — key concept tests only."""

import pandas as pd
import pytest

from src.analytics import BasketAnalytics
from src.cleaner import DataCleaner
from src.database import DatabaseManager
from src.repository import BasketRepository

ROWS = [
    ["1808", "21-07-2015", "whole milk"],
    ["1808", "21-07-2015", "whole milk"],   # duplicate → quantity 2
    ["1808", "21-07-2015", "yogurt"],
    ["1808", "03-08-2015", "soda"],
    ["2552", "05-01-2015", "whole milk"],
]


@pytest.fixture
def analytics():
    db = DatabaseManager(":memory:")
    db.create_schema("sql/schema.sql")
    clean, _ = DataCleaner().clean(
        pd.DataFrame(ROWS, columns=["Member_number", "Date", "itemDescription"])
    )
    repo = BasketRepository(db)
    repo.load_cleaned(clean)
    return BasketAnalytics(db)


def test_totals_returns_correct_counts(analytics):
    """totals() must return the four expected keys with accurate counts."""
    t = analytics.totals()
    assert set(t.keys()) == {"records", "unique_members", "unique_items", "baskets"}
    assert t["unique_members"] == 2
    assert t["unique_items"] == 3   # whole milk, yogurt, soda
    assert t["baskets"] == 3


def test_item_frequency_sorted_descending(analytics):
    """item_frequency() returns items ranked by purchase count, highest first."""
    df = analytics.item_frequency()
    assert df.iloc[0]["item_name"] == "whole milk"
    assert list(df["frequency"]) == sorted(df["frequency"], reverse=True)


def test_common_pairs_includes_known_pair(analytics):
    """common_pairs() finds pairs that co-occur in the same basket."""
    df = analytics.common_pairs(top_k=10)
    assert not df.empty
    pairs = set(map(frozenset, zip(df["item_a"], df["item_b"])))
    assert frozenset({"whole milk", "yogurt"}) in pairs


def test_basket_size_distribution_has_correct_sizes(analytics):
    """basket_size_distribution() returns distinct_items values present in data."""
    df = analytics.basket_size_distribution()
    # basket 1808|2015-07-21 has 2 distinct items; others have 1
    assert set(df["distinct_items"]) >= {1, 2}


def test_also_bought_excludes_seed_item(analytics):
    """also_bought() must never return the queried item itself."""
    df = analytics.also_bought("whole milk")
    assert "whole milk" not in df["item_name"].values


def test_year_filter_narrows_results(analytics):
    """Filtering by year returns fewer (or equal) records than unfiltered."""
    total = analytics.totals()["records"]
    filtered = analytics.totals(year=2015)["records"]
    assert filtered <= total
