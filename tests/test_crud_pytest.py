"""pytest CRUD tests for BasketRepository — Create / Read / Update / Delete.

Uses an in-memory SQLite database; no browser or running server required.
"""

from datetime import date
import pytest

from src.database import DatabaseManager
from src.repository import BasketRepository


@pytest.fixture
def repo():
    """Fresh in-memory DB with schema loaded for each test."""
    db = DatabaseManager(":memory:")
    db.create_schema("sql/schema.sql")
    return BasketRepository(db)


@pytest.fixture
def seeded_repo(repo):
    """Repo with one known record: member 1001, 2015-03-10, 'milk', qty 2."""
    repo.add_record(1001, date(2015, 3, 10), "milk", quantity=2)
    return repo


# ── Create ────────────────────────────────────────────────────────────────────

def test_add_record_creates_row_and_dimensions(repo):
    """add_record inserts the fact row and all required dimension rows."""
    repo.add_record(1001, date(2015, 3, 10), "milk")
    assert repo.count("fact_basket_item") == 1
    assert repo.count("dim_member") == 1
    assert repo.count("dim_basket") == 1


def test_add_duplicate_accumulates_quantity(repo):
    """Adding the same item to the same basket twice sums quantities."""
    repo.add_record(1001, date(2015, 3, 10), "milk", quantity=2)
    repo.add_record(1001, date(2015, 3, 10), "milk", quantity=3)
    df = repo.get_basket("1001|2015-03-10")
    assert df.loc[df["item_name"] == "milk", "quantity"].iloc[0] == 5


def test_add_invalid_quantity_raises(repo):
    """quantity ≤ 0 must raise ValueError — not silently insert a bad row."""
    with pytest.raises(ValueError):
        repo.add_record(1001, date(2015, 3, 10), "milk", quantity=0)


# ── Read ──────────────────────────────────────────────────────────────────────

def test_get_basket_returns_correct_data(seeded_repo):
    """get_basket returns the item and quantity stored for that basket key."""
    df = seeded_repo.get_basket("1001|2015-03-10")
    assert len(df) == 1
    assert df.iloc[0]["item_name"] == "milk"
    assert df.iloc[0]["quantity"] == 2


def test_get_basket_nonexistent_returns_empty(repo):
    """get_basket for an unknown key returns an empty DataFrame, not an error."""
    assert repo.get_basket("9999|2000-01-01").empty


# ── Update ────────────────────────────────────────────────────────────────────

def test_update_quantity_changes_value(seeded_repo):
    """update_quantity replaces the stored quantity and returns 1 row affected."""
    rows = seeded_repo.update_quantity("1001|2015-03-10", "milk", 7)
    assert rows == 1
    assert seeded_repo.get_basket("1001|2015-03-10").iloc[0]["quantity"] == 7


def test_update_missing_basket_affects_zero_rows(repo):
    """Updating a basket that doesn't exist returns 0 — no crash."""
    assert repo.update_quantity("9999|2000-01-01", "milk", 5) == 0


# ── Delete ────────────────────────────────────────────────────────────────────

def test_delete_basket_removes_all_items(seeded_repo):
    """delete_basket removes the basket and cascades to its fact rows."""
    seeded_repo.delete_basket("1001|2015-03-10")
    assert seeded_repo.count("fact_basket_item") == 0


def test_delete_item_removes_only_that_item(repo):
    """delete_item_from_basket removes one item, leaving the rest intact."""
    repo.add_record(1001, date(2015, 3, 10), "milk")
    repo.add_record(1001, date(2015, 3, 10), "bread")
    repo.delete_item_from_basket("1001|2015-03-10", "milk")
    df = repo.get_basket("1001|2015-03-10")
    assert len(df) == 1
    assert df.iloc[0]["item_name"] == "bread"
