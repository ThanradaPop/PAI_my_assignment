"""DataPipeline: facade that wires load → clean → store."""

from pathlib import Path

from src.cleaner import CleaningReport, DataCleaner
from src.config import AppConfig
from src.database import DatabaseManager
from src.loader import DataLoader
from src.repository import BasketRepository


class DataPipeline:
    """One-stop entry point for the import flow."""

    def __init__(self, config: AppConfig) -> None:
        self._config = config

    def ensure_database(self) -> tuple[DatabaseManager, CleaningReport | None]:
        """Open (or create) the DB. If empty, run the full import and return a report."""
        db = DatabaseManager(self._config.db_path)
        db.create_schema(self._config.schema_path)
        repo = BasketRepository(db)
        if repo.count("fact_basket_item") == 0:
            report = self._import(repo)
            return db, report
        return db, None

    def run_from_file(self, csv_path: str | Path) -> tuple[DatabaseManager, CleaningReport]:
        """Full import from an explicit CSV path (used by the file-uploader in the UI)."""
        db = DatabaseManager(self._config.db_path)
        db.create_schema(self._config.schema_path)
        repo = BasketRepository(db)
        # Drop existing data so we can reload
        db.conn.executescript(
            "DELETE FROM fact_basket_item; DELETE FROM dim_basket; "
            "DELETE FROM dim_member; DELETE FROM dim_item; DELETE FROM dim_date;"
        )
        loader = DataLoader(csv_path)
        raw = loader.load()
        cleaner = DataCleaner()
        df, report = cleaner.clean(raw)
        repo.load_cleaned(df)
        return db, report

    def _import(self, repo: BasketRepository) -> CleaningReport:
        loader = DataLoader(self._config.raw_csv)
        raw = loader.load()
        cleaner = DataCleaner()
        df, report = cleaner.clean(raw)
        repo.load_cleaned(df)
        return report
