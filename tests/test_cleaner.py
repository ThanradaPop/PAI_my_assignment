"""Tests for DataCleaner: one behaviour per test."""
from pathlib import Path

import pandas as pd
import pytest

from src.cleaner import CleaningReport, DataCleaner
from src.loader import DataLoader

COLUMNS = ["Member_number", "Date", "itemDescription"]


def raw(rows):
    """Build a tiny raw DataFrame shaped like the CSV."""
    return pd.DataFrame(rows, columns=COLUMNS)


@pytest.fixture
def cleaner():
    return DataCleaner()


# ---------- normalise_item ----------
@pytest.mark.parametrize("given, expected", [
    ("whole milk", "whole milk"),
    ("Whole Milk", "whole milk"),
    ("cream cheese ", "cream cheese"),
    ("  roll   products ", "roll products"),
    ("UHT-milk", "uht-milk"),
])
def test_normalise_item(given, expected):
    assert DataCleaner.normalise_item(given) == expected


# ---------- missing values ----------
def test_empty_string_member_dropped(cleaner):
    df, report = cleaner.clean(raw([["", "01-02-2015", "soda"], ["1", "01-02-2015", "soda"]]))
    assert len(df) == 1
    assert report.rows_dropped_missing == 1


def test_nan_item_dropped(cleaner):
    df, report = cleaner.clean(raw([["1", "01-02-2015", None], ["1", "01-02-2015", "soda"]]))
    assert len(df) == 1
    assert report.rows_dropped_missing == 1


def test_whitespace_only_counts_as_missing(cleaner):
    _, report = cleaner.clean(raw([["1", "01-02-2015", "   "]]))
    assert report.rows_dropped_missing == 1


# ---------- dates ----------
def test_date_is_day_first(cleaner):
    df, _ = cleaner.clean(raw([["1", "05-01-2015", "soda"]]))
    assert df["Date"].iloc[0] == pd.Timestamp(2015, 1, 5)


@pytest.mark.parametrize("bad_date", ["31-02-2015", "2015-01-05", "hello", "13-13-2015"])
def test_invalid_date_dropped(cleaner, bad_date):
    df, report = cleaner.clean(raw([["1", bad_date, "soda"], ["1", "01-02-2015", "soda"]]))
    assert len(df) == 1
    assert report.rows_dropped_date == 1


def test_date_column_is_datetime(cleaner):
    df, _ = cleaner.clean(raw([["1", "01-02-2015", "soda"]]))
    assert pd.api.types.is_datetime64_any_dtype(df["Date"])


# ---------- duplicates ----------
def test_exact_duplicates_merged_into_quantity(cleaner):
    df, report = cleaner.clean(raw([["1", "01-02-2015", "soda"]] * 3))
    assert len(df) == 1
    assert df["quantity"].iloc[0] == 3
    assert report.duplicates_merged == 2


def test_duplicates_found_after_name_normalising(cleaner):
    df, report = cleaner.clean(raw([["1", "01-02-2015", "soda"], ["1", "01-02-2015", "Soda "]]))
    assert len(df) == 1
    assert report.duplicates_merged == 1


def test_same_item_different_day_not_merged(cleaner):
    df, report = cleaner.clean(raw([["1", "01-02-2015", "soda"], ["1", "02-02-2015", "soda"]]))
    assert len(df) == 2
    assert report.duplicates_merged == 0


def test_same_item_different_member_not_merged(cleaner):
    df, _ = cleaner.clean(raw([["1", "01-02-2015", "soda"], ["2", "01-02-2015", "soda"]]))
    assert len(df) == 2


# ---------- basket key + report ----------
def test_basket_key_format(cleaner):
    df, _ = cleaner.clean(raw([["1808", "21-07-2015", "yogurt"]]))
    assert df["basket_key"].iloc[0] == "1808|2015-07-21"


def test_report_adds_up(cleaner):
    rows = [["1", "01-02-2015", "soda"], ["1", "01-02-2015", "soda"],
            ["", "01-02-2015", "milk"], ["2", "31-02-2015", "milk"], ["3", "03-02-2015", "milk"]]
    df, report = cleaner.clean(raw(rows))
    assert report == CleaningReport(rows_read=5, rows_dropped_missing=1, rows_dropped_date=1, duplicates_merged=1)
    assert report.rows_read - report.rows_dropped_missing - report.rows_dropped_date - report.duplicates_merged == len(df)


def test_input_is_not_changed(cleaner):
    original = raw([["1", "01-02-2015", "Soda "]])
    copy = original.copy()
    cleaner.clean(original)
    pd.testing.assert_frame_equal(original, copy)


# ---------- edge cases ----------
def test_header_only_file(cleaner):
    df, report = cleaner.clean(raw([]))
    assert len(df) == 0
    assert report.rows_read == 0


def test_all_rows_invalid(cleaner):
    df, report = cleaner.clean(raw([["1", "31-02-2015", "soda"], ["", "01-02-2015", "milk"]]))
    assert len(df) == 0
    assert report.rows_dropped_missing + report.rows_dropped_date == 2


# ---------- integration with the real file ----------
REAL_CSV = Path(__file__).resolve().parents[1] / "data" / "raw" / "Supermarket_dataset_PAI.csv"


@pytest.mark.skipif(not REAL_CSV.exists(), reason="real CSV not present")
def test_real_dataset_numbers(cleaner):
    df, report = cleaner.clean(DataLoader(REAL_CSV).load())
    assert len(df) == 38006
    assert report.duplicates_merged == 759
    assert df["item"].nunique() == 167
    assert df["basket_key"].nunique() == 14963