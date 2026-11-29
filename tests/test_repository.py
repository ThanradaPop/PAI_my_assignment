"""Tests for BasketRepository using seeded in-memory DB — key behaviours only."""

import pandas as pd
import pytest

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
def repo():
    db = DatabaseManager(":memory:")
    db.create_schema("sql/schema.sql")
    clean, _ = DataCleaner().clean(
        pd.DataFrame(ROWS, columns=["Member_number", "Date", "itemDescription"])
    )
    r = BasketRepository(db)
    r.load_cleaned(clean)
    yield r
    db.close()


def test_load_star_schema_counts(repo):
    """load_cleaned populates all five tables in the star schema."""
    assert repo.count("dim_member") == 2
    assert repo.count("dim_item") == 3
    assert repo.count("dim_basket") == 3
    assert repo.count("fact_basket_item") == 4   # duplicate merged into qty


def test_search_by_member_returns_all_items(repo):
    """search_by_member returns every item the member has bought."""
    rows = repo.search_by_member(1808)
    assert set(rows["item_name"]) == {"whole milk", "yogurt", "soda"}


def test_top_items_ranks_by_quantity(repo):
    """top_items returns items ordered by purchase count descending."""
    top = repo.top_items(1)
    assert top.iloc[0]["item_name"] == "whole milk"


def test_update_quantity_persists(repo):
    """update_quantity changes the stored value and refreshes basket_size."""
    rows_affected = repo.update_quantity("1808|2015-07-21", "yogurt", 5)
    assert rows_affected == 1
    basket_size = repo._db.conn.execute(
        "SELECT basket_size FROM dim_basket WHERE basket_key = '1808|2015-07-21'"
    ).fetchone()[0]
    assert basket_size == 7   # whole_milk(2) + yogurt(5)


def test_delete_basket_cascades_to_facts(repo):
    """Deleting a basket removes its fact rows via ON DELETE CASCADE."""
    repo.delete_basket("1808|2015-07-21")
    assert repo.count("fact_basket_item") == 2   # only soda + milk from other baskets remain
    orphans = repo._db.conn.execute(
        "SELECT COUNT(*) FROM fact_basket_item "
        "WHERE basket_id NOT IN (SELECT basket_id FROM dim_basket)"
    ).fetchone()[0]
    assert orphans == 0


def test_count_rejects_unknown_table(repo):
    """count() with an unrecognised table name raises ValueError (SQL injection guard)."""
    with pytest.raises(ValueError):
        repo.count("users; DROP TABLE dim_item")
