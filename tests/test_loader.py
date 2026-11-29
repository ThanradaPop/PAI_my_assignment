"""Tests for DataLoader — key behaviours only."""

import textwrap
import pytest

from src.errors import InvalidFileError, MissingColumnError
from src.loader import DataLoader, REQUIRED_COLUMNS


def _write_csv(tmp_path, content: str) -> str:
    p = tmp_path / "test.csv"
    p.write_text(textwrap.dedent(content))
    return str(p)


def test_load_returns_required_columns(tmp_path):
    """Loaded DataFrame has exactly the three required columns."""
    path = _write_csv(tmp_path, """\
        Member_number,Date,itemDescription
        1001,01-01-2014,whole milk
        """)
    df = DataLoader(path).load()
    assert list(df.columns) == REQUIRED_COLUMNS


def test_missing_column_raises(tmp_path):
    """A CSV missing 'itemDescription' raises MissingColumnError."""
    path = _write_csv(tmp_path, """\
        Member_number,Date
        1001,01-01-2014
        """)
    with pytest.raises(MissingColumnError) as exc:
        DataLoader(path).load()
    assert "itemDescription" in exc.value.missing


def test_file_not_found_raises(tmp_path):
    """Non-existent file raises InvalidFileError."""
    with pytest.raises(InvalidFileError):
        DataLoader(tmp_path / "nonexistent.csv").load()
