"""VisualisationService: all matplotlib figures for the Streamlit pages."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

NAVY = "#051c2c"
ACCENT = "#2251ff"
CYAN = "#00a9f4"


def _style(ax: plt.Axes, title: str = "") -> None:
    ax.set_facecolor("white")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if title:
        ax.set_title(title, fontsize=11, fontweight="bold", color=NAVY, pad=8)


class VisualisationService:
    """Creates matplotlib Figure objects. No Streamlit imports here."""

    # ── 01 items ─────────────────────────────────────────────────────────────

    def item_frequency_chart(self, df: pd.DataFrame, top_n: int = 20) -> plt.Figure:
        """Side-by-side subplots: top-N most / least frequent (% of records)."""
        total = df["frequency"].sum() or 1
        df = df.copy()
        df["pct"] = df["frequency"] / total * 100
        top = df.head(top_n)
        bot = df.tail(top_n).sort_values("pct")

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))
        ax1.barh(top["item_name"], top["pct"], color=ACCENT)
        ax1.set_xlabel("% of records")
        _style(ax1, f"Top {top_n} items")

        ax2.barh(bot["item_name"], bot["pct"], color=CYAN)
        ax2.set_xlabel("% of records")
        _style(ax2, f"Bottom {top_n} items")

        fig.tight_layout()
        return fig

    # ── 02 members ───────────────────────────────────────────────────────────

    def member_purchases_chart(self, df: pd.DataFrame) -> plt.Figure:
        """Histogram of purchases per member."""
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.hist(df["total_purchases"], bins=30, color=ACCENT, edgecolor="white")
        ax.set_xlabel("Purchases per member")
        ax.set_ylabel("Members")
        _style(ax, "Purchase distribution across members")
        fig.tight_layout()
        return fig

    def top_members_chart(self, df: pd.DataFrame, top_n: int = 15) -> plt.Figure:
        """Bar chart of most active members."""
        d = df.head(top_n)
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.barh(d["member_number"].astype(str), d["total_purchases"], color=NAVY)
        ax.set_xlabel("Total purchases")
        _style(ax, f"Top {top_n} most active members")
        fig.tight_layout()
        return fig

    # ── 03 activity ──────────────────────────────────────────────────────────

    def basket_activity_chart(self, df: pd.DataFrame, granularity: str = "month") -> plt.Figure:
        """Line chart of basket counts over time."""
        fig, ax = plt.subplots(figsize=(12, 4))
        x = range(len(df))
        ax.plot(x, df["baskets"], color=ACCENT, linewidth=1.5)
        step = max(1, len(df) // 12)
        ax.set_xticks(list(x)[::step])
        ax.set_xticklabels(df["period"].iloc[::step].tolist(), rotation=45, ha="right", fontsize=8)
        ax.set_ylabel("Baskets")
        _style(ax, f"Basket activity ({granularity})")
        fig.tight_layout()
        return fig

    def day_of_week_chart(self, df: pd.DataFrame) -> plt.Figure:
        """Bar chart by day of week."""
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar(df["day_of_week"], df["baskets"], color=NAVY)
        ax.set_xlabel("Day of week")
        ax.set_ylabel("Baskets")
        plt.xticks(rotation=30, ha="right")
        _style(ax, "Basket activity by day of week")
        fig.tight_layout()
        return fig

    def forecast_chart(
        self,
        historical: pd.Series,
        forecast: pd.Series,
        lower: pd.Series,
        upper: pd.Series,
    ) -> plt.Figure:
        """Historical + forecast + 80% interval."""
        fig, ax = plt.subplots(figsize=(12, 4))
        h = len(historical)
        ax.plot(range(h), historical.values, color=NAVY, linewidth=1.5, label="Historical")
        fc_x = range(h - 1, h + len(forecast))
        ax.plot(
            fc_x,
            [historical.iloc[-1]] + list(forecast.values),
            color=ACCENT, linestyle="--", label="Forecast",
        )
        ax.fill_between(
            range(h, h + len(forecast)),
            lower.values, upper.values,
            alpha=0.2, color=ACCENT, label="80% interval",
        )
        all_labels = list(historical.index) + list(forecast.index)
        step = max(1, len(all_labels) // 12)
        ax.set_xticks(range(0, len(all_labels), step))
        ax.set_xticklabels(all_labels[::step], rotation=45, ha="right", fontsize=8)
        ax.set_ylabel("Baskets")
        ax.legend(fontsize=9)
        _style(ax, "Monthly basket forecast")
        fig.tight_layout()
        return fig

    # ── 04 basket size ───────────────────────────────────────────────────────

    def basket_size_chart(self, df: pd.DataFrame) -> plt.Figure:
        """Bar chart of basket size distribution."""
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.bar(df["distinct_items"], df["basket_count"], color=CYAN, edgecolor="white")
        ax.set_xlabel("Distinct items in basket")
        ax.set_ylabel("Baskets")
        _style(ax, "Basket size distribution")
        fig.tight_layout()
        return fig

    # ── 05 pairs ─────────────────────────────────────────────────────────────

    def pairs_chart(self, df: pd.DataFrame, top_n: int = 15) -> plt.Figure:
        """Horizontal bar chart of top co-occurring pairs by support."""
        d = df.head(top_n).copy()
        d["pair"] = d["item_a"] + " + " + d["item_b"]
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.barh(d["pair"], d["support"] * 100, color=ACCENT)
        ax.set_xlabel("Support (%)")
        _style(ax, f"Top {top_n} item pairs")
        fig.tight_layout()
        return fig

    # ── 06 also-bought ───────────────────────────────────────────────────────

    def also_bought_chart(self, df: pd.DataFrame, item_name: str, top_n: int = 15) -> plt.Figure:
        """Share of baskets containing item_name that also contain each other item."""
        d = df.head(top_n)
        fig, ax = plt.subplots(figsize=(10, 5))
        ax.barh(d["item_name"], d["share"] * 100, color=CYAN)
        ax.set_xlabel("Share of baskets with selected item (%)")
        _style(ax, f"Customers who bought '{item_name}' also bought")
        fig.tight_layout()
        return fig
