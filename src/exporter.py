"""ReportExporter: CSV, Excel, and chart-PNG downloads."""

import io
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


class ReportExporter:
    """Writes files to exports/ and returns bytes for Streamlit download buttons."""

    def __init__(self, export_dir: str | Path = "exports") -> None:
        self._dir = Path(export_dir)
        self._dir.mkdir(parents=True, exist_ok=True)

    def to_csv(self, df: pd.DataFrame, name: str = "data") -> Path:
        """Save df to a timestamped CSV file. Returns the path."""
        path = self._dir / f"{name}_{datetime.now():%Y%m%d_%H%M%S}.csv"
        df.to_csv(path, index=False)
        return path

    def to_excel(
        self, sheets: dict[str, pd.DataFrame], name: str = "report"
    ) -> Path:
        """Save multiple DataFrames as named sheets in one Excel workbook."""
        path = self._dir / f"{name}_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            for sheet_name, df in sheets.items():
                df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
        return path

    def csv_bytes(self, df: pd.DataFrame) -> bytes:
        """Return CSV as bytes for st.download_button."""
        return df.to_csv(index=False).encode("utf-8")

    def excel_bytes(self, sheets: dict[str, pd.DataFrame]) -> bytes:
        """Return Excel workbook as bytes for st.download_button."""
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            for sheet_name, df in sheets.items():
                df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
        return buf.getvalue()

    def figure_bytes(self, fig: plt.Figure, dpi: int = 150) -> bytes:
        """Return a matplotlib figure as PNG bytes."""
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
        buf.seek(0)
        return buf.read()
