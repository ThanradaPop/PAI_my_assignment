"""SQLite connection and schema setup."""
import sqlite3
from pathlib import Path

import pandas as pd


class DatabaseManager:
    """Owns the SQLite connection. Knows nothing about baskets or items."""

    def __init__(self, db_path: str | Path = "basket.db"):
        self._path = str(db_path)
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.execute("PRAGMA foreign_keys = ON")

    @property
    def conn(self) -> sqlite3.Connection:
        """The open connection, for the repository to run SQL on."""
        return self._conn

    def create_schema(self, schema_path: str | Path) -> None:
        """Run every CREATE TABLE / CREATE INDEX in the schema file."""
        self._conn.executescript(Path(schema_path).read_text())

    def table_names(self) -> list[str]:
        """Names of all tables, sorted."""
        rows = self._conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        ).fetchall()
        return [name for (name,) in rows]

    def query(self, sql: str, params: tuple = ()) -> pd.DataFrame:
        """Run a SELECT and return the rows as a DataFrame."""
        return pd.read_sql_query(sql, self._conn, params=params)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "DatabaseManager":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()