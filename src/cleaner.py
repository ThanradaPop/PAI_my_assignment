# •	Check for missing values, duplicate records, inconsistent item names, and invalid dates.
# •	Convert the Date column into an appropriate date format.

from dataclasses import dataclass

import pandas as pd

DATE_FORMAT = "%d-%m-%Y"


@dataclass
class CleaningReport:
    """What the cleaner changed, for the Home page and the report."""
    rows_read: int
    rows_dropped_missing: int
    rows_dropped_date: int
    items_standardised: int  
    duplicates_merged: int


class DataCleaner:
    """Turns raw CSV rows into clean basket rows. Does not read files or touch the database."""

    @staticmethod
    def normalise_item(name: str) -> str:
        """'  Whole   Milk ' -> 'whole milk'."""
        return " ".join(str(name).split()).lower()

    def clean(self, raw: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]:
        """Run every rule in order and return the clean rows plus a report."""
        rows_read = len(raw)
        df, dropped_missing = self._drop_missing(raw)
        df, dropped_date = self._parse_dates(df)
        df["item"] = df["itemDescription"].map(self.normalise_item)
        standardised = int((df["item"] != df["itemDescription"]).sum())     # ← item standardised
        df, merged = self._merge_duplicates(df)
        df["basket_key"] = df["Member_number"].astype(str) + "|" + df["Date"].dt.strftime("%Y-%m-%d") #basket identifier creation
        report = CleaningReport(rows_read, dropped_missing, dropped_date, standardised, merged)   # ← items standardised
        return df, report

    def _drop_missing(self, df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
        """Drop rows where any field is NaN or an empty string."""
        empty = df.isna() | (df.astype(str).apply(lambda col: col.str.strip()) == "")
        bad = empty.any(axis=1)
        return df[~bad].copy(), int(bad.sum())

    def _parse_dates(self, df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
        """Parse dd-mm-yyyy; rows that fail (e.g. 31-02-2015) are dropped."""
        df["Date"] = pd.to_datetime(df["Date"], format=DATE_FORMAT, errors="coerce")
        bad = df["Date"].isna()
        return df[~bad].copy(), int(bad.sum())

    def _merge_duplicates(self, df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
        """Same member + date + item counts once, with quantity = number of rows."""
        merged = (df.groupby(["Member_number", "Date", "item"])
                    .size()
                    .rename("quantity")
                    .reset_index())
        return merged, len(df) - len(merged)
