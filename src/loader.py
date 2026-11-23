"""DataLoader: reads the raw CSV and validates column presence."""

from pathlib import Path
import pandas as pd
from src.errors import InvalidFileError, MissingColumnError
REQUIRED_COLUMNS: list[str] = ["Member_number", "Date", "itemDescription"]

class DataLoader:
    """Loads the raw supermarket CSV and returns only the three source columns.

    Parameters
    ----------
    file_path:
        Path to the CSV file (``data/raw/Supermarket_dataset_PAI.csv`` by default).
    encoding:
        File encoding; defaults to ``utf-8``.
    """

    def __init__(self, file_path: str | Path, encoding: str = "utf-8") -> None:
        self.file_path = Path(file_path)
        self.encoding = encoding

    def load(self) -> pd.DataFrame:
        """Read the CSV, validate columns, and return a DataFrame with the three
        source columns in their original dtypes (all strings at this stage).

        Returns
        -------
        pd.DataFrame
            Columns: ``Member_number``, ``Date``, ``itemDescription``.

        Raises
        ------
        InvalidFileError
            If the file does not exist or cannot be parsed as CSV.
        MissingColumnError
            If any required column is absent.
        """
        if not self.file_path.exists():
            raise InvalidFileError(f"File not found: {self.file_path}")

        try:
            df = pd.read_csv(self.file_path, encoding=self.encoding, dtype=str)
        except Exception as exc:
            raise InvalidFileError(f"Could not read {self.file_path}: {exc}") from exc

        missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
        if missing:
            raise MissingColumnError(missing)

        return df[REQUIRED_COLUMNS].copy()
