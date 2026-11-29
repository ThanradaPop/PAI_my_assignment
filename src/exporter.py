"""ReportExporter: CSV, Excel, Parquet, JSON, chart-PNG, and dashboard-PDF downloads."""

import io
import os
import tempfile
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


class ReportExporter:
    """Serialises data and charts to various formats; returns bytes for Streamlit download buttons."""

    def __init__(self, export_dir: str | Path = "exports") -> None:
        self._dir = Path(export_dir)
        self._dir.mkdir(parents=True, exist_ok=True)

    # ── File-based helpers ────────────────────────────────────────────────────

    def to_csv(self, df: pd.DataFrame, name: str = "data") -> Path:
        """Save df to a timestamped CSV file. Returns the path."""
        path = self._dir / f"{name}_{datetime.now():%Y%m%d_%H%M%S}.csv"
        df.to_csv(path, index=False)
        return path

    def to_excel(self, sheets: dict[str, pd.DataFrame], name: str = "report") -> Path:
        """Save multiple DataFrames as named sheets in one Excel workbook."""
        path = self._dir / f"{name}_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            for sheet_name, df in sheets.items():
                df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
        return path

    # ── Bytes helpers for st.download_button ─────────────────────────────────

    def csv_bytes(self, df: pd.DataFrame) -> bytes:
        """Return CSV as bytes."""
        return df.to_csv(index=False).encode("utf-8")

    def excel_bytes(self, sheets: dict[str, pd.DataFrame]) -> bytes:
        """Return Excel workbook as bytes (one sheet per DataFrame)."""
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            for sheet_name, df in sheets.items():
                df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
        return buf.getvalue()

    def parquet_bytes(self, df: pd.DataFrame) -> bytes:
        """Return Parquet as bytes (requires pyarrow)."""
        buf = io.BytesIO()
        df.to_parquet(buf, index=False)
        return buf.getvalue()

    def json_bytes(self, df: pd.DataFrame) -> bytes:
        """Return JSON (records orientation) as bytes."""
        return df.to_json(orient="records", date_format="iso").encode("utf-8")

    def figure_bytes(self, fig: plt.Figure, dpi: int = 150) -> bytes:
        """Return a matplotlib figure as PNG bytes."""
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=dpi, bbox_inches="tight")
        buf.seek(0)
        return buf.read()

    def plotly_png_bytes(self, fig, width: int = 1100, height: int = 420) -> bytes:
        """Return a Plotly figure as PNG bytes (requires kaleido)."""
        return fig.to_image(format="png", width=width, height=height, scale=1.5)

    # ── Dashboard PDF ─────────────────────────────────────────────────────────

    def dashboard_pdf_bytes(
        self,
        sections: list[dict],
        title: str = "Basket Analytics Dashboard",
    ) -> bytes:
        """
        Build a multi-page A4-landscape PDF report.

        Each entry in *sections* is a dict with optional keys:
            title  : str            — section heading
            fig    : go.Figure      — Plotly chart (rendered via kaleido)
            df     : pd.DataFrame   — data table (top 25 rows shown)

        Returns the PDF as bytes suitable for st.download_button.
        """
        from fpdf import FPDF  # fpdf2

        NAVY_RGB   = (5, 28, 44)
        HEADER_RGB = (200, 215, 230)
        ALT_RGB    = (245, 247, 250)

        pdf = FPDF(orientation="L", unit="mm", format="A4")
        pdf.set_auto_page_break(auto=True, margin=12)

        # ── Cover page ────────────────────────────────────────────────────────
        pdf.add_page()
        pdf.set_fill_color(*NAVY_RGB)
        pdf.rect(0, 0, 297, 210, "F")
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 26)
        pdf.ln(60)
        pdf.cell(0, 16, title, align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 12)
        pdf.cell(0, 10, f"Generated  {datetime.now():%d %B %Y  —  %H:%M}", align="C")

        # ── Content pages ─────────────────────────────────────────────────────
        for section in sections:
            pdf.add_page()
            pdf.set_text_color(0, 0, 0)

            # Section header bar
            pdf.set_fill_color(*NAVY_RGB)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", 13)
            pdf.cell(0, 9, f"  {section.get('title', '')}", fill=True,
                     new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(0, 0, 0)
            pdf.ln(3)

            fig = section.get("fig")
            df  = section.get("df")

            # Chart
            if fig is not None:
                try:
                    img_bytes = self.plotly_png_bytes(fig, width=1200, height=400)
                    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                        tmp.write(img_bytes)
                        tmp_path = tmp.name
                    pdf.image(tmp_path, w=265)
                    os.unlink(tmp_path)
                    pdf.ln(3)
                except Exception:
                    pdf.set_font("Helvetica", "I", 9)
                    pdf.cell(0, 6, "(Chart image unavailable — install kaleido)",
                             new_x="LMARGIN", new_y="NEXT")
                    pdf.ln(2)

            # Data table (top 25 rows)
            if df is not None and not df.empty:
                cols = list(df.columns)
                col_w = min(265 / max(len(cols), 1), 55)

                pdf.set_fill_color(*HEADER_RGB)
                pdf.set_font("Helvetica", "B", 7)
                for c in cols:
                    pdf.cell(col_w, 5, str(c)[:22], border=1, fill=True)
                pdf.ln()

                pdf.set_font("Helvetica", "", 6)
                for i, (_, row) in enumerate(df.head(25).iterrows()):
                    fill = i % 2 == 0
                    if fill:
                        pdf.set_fill_color(*ALT_RGB)
                    for val in row:
                        pdf.cell(col_w, 4, str(val)[:22], border=1, fill=fill)
                    pdf.ln()

        return bytes(pdf.output())
