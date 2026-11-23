import pandas as pd
import pytest

from src.cleaner import DataCleaner
from src.database import DatabaseManager
from src.repository import BasketRepository

ROWS = [
    ["1808", "21-07-2015", "whole milk"],
    ["1808", "21-07-2015", "whole milk"],
    ["1808", "21-07-2015", "yogurt"],
    ["1808", "03-08-2015", "soda"],
    ["2552", "05-01-2015", "whole milk"],
]


@pytest.fixture
def repo():
    db = DatabaseManager(":memory:")
    db.create_schema("sql/schema.sql")
    clean, _ = DataCleaner().clean(pd.DataFrame(ROWS, columns=["Member_number", "Date", "itemDescription"]))
    r = BasketRepository(db)
    r.load_cleaned(clean)
    yield r
    db.close()


def test_load_counts(repo):
    assert repo.count("dim_member") == 2
    assert repo.count("dim_item") == 3
    assert repo.count("dim_basket") == 3
    assert repo.count("fact_basket_item") == 4


def test_basket_size_includes_quantity(repo):
    size = repo._db.conn.execute("SELECT basket_size, distinct_items FROM dim_basket WHERE basket_key = '1808|2015-07-21'").fetchone()
    assert size == (3, 2)


def test_search_by_member(repo):
    rows = repo.search_by_member(1808)
    assert len(rows) == 3
    assert set(rows["item_name"]) == {"whole milk", "yogurt", "soda"}


def test_search_by_item(repo):
    assert len(repo.search_by_item("whole milk")) == 2


def test_search_by_date_range(repo):
    rows = repo.search_by_date_range("2015-07-01", "2015-07-31")
    assert list(rows["full_date"].unique()) == ["2015-07-21"]


def test_search_unknown_member_returns_empty(repo):
    assert repo.search_by_member(9999).empty


def test_update_quantity(repo):
    assert repo.update_quantity("1808|2015-07-21", "yogurt", 5) == 1
    size = repo._db.conn.execute("SELECT basket_size FROM dim_basket WHERE basket_key = '1808|2015-07-21'").fetchone()[0]
    assert size == 7


def test_update_rejects_zero(repo):
    with pytest.raises(ValueError):
        repo.update_quantity("1808|2015-07-21", "yogurt", 0)


def test_delete_basket_cascades(repo):
    assert repo.delete_basket("1808|2015-07-21") == 1
    assert repo.count("fact_basket_item") == 2
    orphans = repo._db.conn.execute(
        "SELECT COUNT(*) FROM fact_basket_item WHERE basket_id NOT IN (SELECT basket_id FROM dim_basket)").fetchone()[0]
    assert orphans == 0


def test_delete_missing_basket_returns_zero(repo):
    assert repo.delete_basket("nope") == 0


def test_top_items(repo):
    top = repo.top_items(1)
    assert top.iloc[0].tolist() == ["whole milk", 3]


def test_count_rejects_unknown_table(repo):
    with pytest.raises(ValueError):
        repo.count("users; DROP TABLE dim_item")

def test_add_record_new_basket(repo):
    from datetime import date
    repo.add_record(9001, date(2015, 12, 24), "soda", 2)
    rows = repo.get_basket("9001|2015-12-24")
    assert rows[["item_name", "quantity"]].values.tolist() == [["soda", 2]]
    assert repo.count("dim_member") == 3


def test_add_record_existing_item_adds_quantity(repo):
    from datetime import date
    repo.add_record(1808, date(2015, 7, 21), "yogurt", 1)
    rows = repo.get_basket("1808|2015-07-21").set_index("item_name")
    assert rows.loc["yogurt", "quantity"] == 2


def test_add_record_new_item_creates_dimension(repo):
    from datetime import date
    repo.add_record(1808, date(2015, 7, 21), "coffee")
    assert repo.count("dim_item") == 4


def test_delete_item_from_basket(repo):
    assert repo.delete_item_from_basket("1808|2015-07-21", "yogurt") == 1
    size = repo._db.conn.execute("SELECT basket_size FROM dim_basket WHERE basket_key = '1808|2015-07-21'").fetchone()[0]
    assert size == 2