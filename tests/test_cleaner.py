"""Tests for DataCleaner — key behaviours only."""

import pandas as pd
import pytest

from src.cleaner import CleaningReport, DataCleaner
from src.loader import DataLoader

COLUMNS = ["Member_number", "Date", "itemDescription"]


def raw(rows):
    return pd.DataFrame(rows, columns=COLUMNS)


@pytest.fixture
def cleaner():
    return DataCleaner()


# ── item normalisation ────────────────────────────────────────────────────────

@pytest.mark.parametrize("given, expected", [
    ("Whole Milk",      "whole milk"),
    ("cream cheese ",  "cream cheese"),
    ("  roll products ", "roll products"),
])
def test_normalise_item(given, expected):
    assert DataCleaner.normalise_item(given) == expected


# ── missing values ────────────────────────────────────────────────────────────

def test_missing_values_dropped(cleaner):
    """Rows with blank member or blank item are dropped."""
    rows = [["", "01-02-2015", "soda"],       # blank member
            ["1", "01-02-2015", None],          # null item
            ["1", "01-02-2015", "milk"]]        # valid
    df, report = cleaner.clean(raw(rows))
    assert len(df) == 1
    assert report.rows_dropped_missing == 2


# ── date parsing ──────────────────────────────────────────────────────────────

def test_invalid_date_dropped(cleaner):
    """Rows with un-parseable or impossible dates are dropped."""
    df, report = cleaner.clean(raw([
        ["1", "31-02-2015", "soda"],    # impossible date
        ["1", "2015-01-05", "soda"],    # wrong format
        ["1", "01-02-2015", "milk"],    # valid
    ]))
    assert len(df) == 1
    assert report.rows_dropped_date == 2


def test_date_parsed_as_day_first(cleaner):
    """'05-01-2015' should be Jan 5, not May 1."""
    df, _ = cleaner.clean(raw([["1", "05-01-2015", "soda"]]))
    assert df["Date"].iloc[0] == pd.Timestamp(2015, 1, 5)


# ── duplicate merging ─────────────────────────────────────────────────────────

def test_exact_duplicates_merged_into_quantity(cleaner):
    """Three identical rows collapse to one row with quantity 3."""
    df, report = cleaner.clean(raw([["1", "01-02-2015", "soda"]] * 3))
    assert len(df) == 1
    assert df["quantity"].iloc[0] == 3
    assert report.duplicates_merged == 2


def test_case_variants_also_merged(cleaner):
    """'Soda' and 'soda ' normalise to the same item and are merged."""
    df, _ = cleaner.clean(raw([
        ["1", "01-02-2015", "soda"],
        ["1", "01-02-2015", "Soda "],
    ]))
    assert len(df) == 1


# ── basket key + report accounting ───────────────────────────────────────────

def test_basket_key_format(cleaner):
    df, _ = cleaner.clean(raw([["1808", "21-07-2015", "yogurt"]]))
    assert df["basket_key"].iloc[0] == "1808|2015-07-21"


def test_report_rows_add_up(cleaner):
    """rows_read − dropped_missing − dropped_date − duplicates_merged = len(df)."""
    rows = [
        ["1",  "01-02-2015", "soda"],
        ["1",  "01-02-2015", "soda"],    # duplicate of above
        ["",   "01-02-2015", "milk"],    # blank member
        ["2",  "31-02-2015", "milk"],    # bad date
        ["3",  "03-02-2015", "milk"],    # valid
    ]
    df, r = cleaner.clean(raw(rows))
    assert (r.rows_read - r.rows_dropped_missing - r.rows_dropped_date
            - r.duplicates_merged) == len(df)
