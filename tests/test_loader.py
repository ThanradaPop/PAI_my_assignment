"""Tests for DataLoader."""

import io
import textwrap

import pandas as pd
import pytest

from src.errors import InvalidFileError, MissingColumnError
from src.loader import DataLoader, REQUIRED_COLUMNS


def _write_csv(tmp_path, content: str) -> str:
    p = tmp_path / "test.csv"
    p.write_text(textwrap.dedent(content))
    return str(p)


def test_load_returns_three_columns(tmp_path):
    path = _write_csv(
        tmp_path,
        """\
        Member_number,Date,itemDescription
        1001,01-01-2014,whole milk
        1002,02-01-2014,yogurt
        """,
    )
    df = DataLoader(path).load()
    assert list(df.columns) == REQUIRED_COLUMNS
    assert len(df) == 2


def test_load_strips_extra_columns(tmp_path):
    path = _write_csv(
        tmp_path,
        """\
        Member_number,Date,itemDescription,extra_col
        1001,01-01-2014,whole milk,ignore
        """,
    )
    df = DataLoader(path).load()
    assert "extra_col" not in df.columns


def test_missing_column_raises(tmp_path):
    path = _write_csv(
        tmp_path,
        """\
        Member_number,Date
        1001,01-01-2014
        """,
    )
    with pytest.raises(MissingColumnError) as exc_info:
        DataLoader(path).load()
    assert "itemDescription" in exc_info.value.missing


def test_all_columns_missing_raises(tmp_path):
    path = _write_csv(tmp_path, "col_a,col_b\n1,2\n")
    with pytest.raises(MissingColumnError) as exc_info:
        DataLoader(path).load()
    assert set(exc_info.value.missing) == set(REQUIRED_COLUMNS)


def test_file_not_found_raises(tmp_path):
    with pytest.raises(InvalidFileError):
        DataLoader(tmp_path / "nonexistent.csv").load()


def test_real_csv_shape():
    """Smoke-test on the actual dataset — skipped if file is absent."""
    path = "data/raw/Supermarket_dataset_PAI.csv"
    pytest.importorskip("pandas")  # always available, keeps skip logic simple
    try:
        df = DataLoader(path).load()
    except InvalidFileError:
        pytest.skip("Real CSV not present")
    assert df.shape == (38765, 3)
    assert list(df.columns) == REQUIRED_COLUMNS
