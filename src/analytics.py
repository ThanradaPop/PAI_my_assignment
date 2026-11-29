"""BasketAnalytics — read-only queries on the star schema (v2).

Concept: every method accepts optional filter parameters and returns a
DataFrame. SQL uses ? placeholders (never f-string with user input).
"""

from typing import Optional
import pandas as pd
from src.database import DatabaseManager


class BasketAnalytics:
    """Read-only analytical queries. Never writes to the database."""

    def __init__(self, db: DatabaseManager) -> None:
        self._db = db

    # ── helpers ───────────────────────────────────────────────────────────────

    def _where(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        year: Optional[int] = None,
        month: Optional[int] = None,
        member_number: Optional[int] = None,
        item: Optional[str] = None,
        min_basket_size: Optional[int] = None,
    ) -> tuple[str, list]:
        """Build a WHERE clause from optional filters.
        Returns (clause_string, params_list) so callers just append to their SQL.
        """
        conditions, params = [], []
        if start_date:
            conditions.append("d.full_date >= ?"); params.append(start_date)
        if end_date:
            conditions.append("d.full_date <= ?"); params.append(end_date)
        if year:
            conditions.append("d.year = ?"); params.append(year)
        if month:
            conditions.append("d.month = ?"); params.append(month)
        if member_number:
            conditions.append("m.member_number = ?"); params.append(member_number)
        if item:
            conditions.append("i.item_name = ?"); params.append(item)
        if min_basket_size:
            conditions.append("b.basket_size >= ?"); params.append(min_basket_size)
        clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        return clause, params

    # ── analytics methods ─────────────────────────────────────────────────────

    def totals(self, **filters) -> dict:
        """KPI counts: records, unique members, unique items, baskets."""
        where, params = self._where(**filters)
        row = self._db.conn.execute(f"""
            SELECT COUNT(*),
                   COUNT(DISTINCT m.member_number),
                   COUNT(DISTINCT i.item_name),
                   COUNT(DISTINCT b.basket_key)
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            {where}
        """, params).fetchone()
        return dict(zip(["records", "unique_members", "unique_items", "baskets"], row))

    def item_frequency(self, min_freq: int = 1, **filters) -> pd.DataFrame:
        """Items ranked by purchase frequency (most popular first)."""
        where, params = self._where(**filters)
        return self._db.query(f"""
            SELECT i.item_name, SUM(f.quantity) AS frequency
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            {where}
            GROUP  BY i.item_name
            HAVING frequency >= ?
            ORDER  BY frequency DESC
        """, params + [min_freq])

    def member_activity(self, **filters) -> pd.DataFrame:
        """Total purchases and basket count per member."""
        where, params = self._where(**filters)
        return self._db.query(f"""
            SELECT m.member_number,
                   SUM(f.quantity)             AS total_purchases,
                   COUNT(DISTINCT b.basket_id) AS baskets
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            {where}
            GROUP  BY m.member_number
            ORDER  BY total_purchases DESC
        """, params)

    def basket_activity_over_time(self, granularity: str = "month", **filters) -> pd.DataFrame:
        """Basket counts grouped by day / week / month."""
        where, params = self._where(**filters)
        # Build the period expression based on granularity
        if granularity == "day":
            period = "d.full_date"
        elif granularity == "week":
            period = "d.year || '-W' || printf('%02d', d.week)"
        else:
            period = "d.year || '-' || printf('%02d', d.month)"
        return self._db.query(f"""
            SELECT {period} AS period,
                   COUNT(DISTINCT b.basket_id) AS baskets
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            {where}
            GROUP  BY period
            ORDER  BY period
        """, params)

    def basket_size_distribution(self, **filters) -> pd.DataFrame:
        """How many baskets have 1 item, 2 items, 3 items, etc."""
        where, params = self._where(**filters)
        return self._db.query(f"""
            SELECT b.distinct_items, COUNT(*) AS basket_count
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            {where}
            GROUP  BY b.distinct_items
            ORDER  BY b.distinct_items
        """, params)

    def common_pairs(self, top_k: int = 20, **filters) -> pd.DataFrame:
        """Item pairs that appear together in the most baskets.
        Self-join with item_id < item_id avoids counting each pair twice.
        Support = pair_baskets / total_baskets_in_filter.
        """
        where, params = self._where(**filters)

        # Count baskets in the filtered set (denominator for support)
        total = self._db.conn.execute(f"""
            SELECT COUNT(DISTINCT b.basket_id)
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            {where}
        """, params).fetchone()[0]

        if total == 0:
            return pd.DataFrame(columns=["item_a", "item_b", "pair_count", "support"])

        # Find filtered basket IDs, then count pairs within them
        basket_subquery = f"""
            SELECT DISTINCT b.basket_id
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            {where}
        """
        return self._db.query(f"""
            SELECT ia.item_name AS item_a,
                   ib.item_name AS item_b,
                   COUNT(*)     AS pair_count,
                   ROUND(COUNT(*) * 1.0 / {total}, 4) AS support
            FROM   fact_basket_item fa
            JOIN   fact_basket_item fb
                     ON fa.basket_id = fb.basket_id
                    AND fa.item_id < fb.item_id
            JOIN   dim_item ia ON ia.item_id = fa.item_id
            JOIN   dim_item ib ON ib.item_id = fb.item_id
            WHERE  fa.basket_id IN ({basket_subquery})
            GROUP  BY fa.item_id, fb.item_id
            ORDER  BY pair_count DESC
            LIMIT  ?
        """, params + params + [top_k])

    def also_bought(self, item_name: str, **filters) -> pd.DataFrame:
        """Of all baskets containing item_name, what else did they buy?
        Share = baskets_with_both / baskets_with_item_name.
        """
        where, params = self._where(**filters)
        and_rest = ("AND " + where[6:]) if where else ""

        # Baskets that contain the selected item
        item_baskets = f"""
            SELECT DISTINCT f.basket_id
            FROM   fact_basket_item f
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            WHERE  i.item_name = ? {and_rest}
        """
        item_params = [item_name] + params

        total = self._db.conn.execute(
            f"SELECT COUNT(*) FROM ({item_baskets})", item_params
        ).fetchone()[0]

        if total == 0:
            return pd.DataFrame(columns=["item_name", "also_bought_count", "share"])

        return self._db.query(f"""
            SELECT i2.item_name,
                   COUNT(*)  AS also_bought_count,
                   ROUND(COUNT(*) * 1.0 / {total}, 4) AS share
            FROM   fact_basket_item f
            JOIN   dim_item i2 ON i2.item_id = f.item_id
            WHERE  f.basket_id IN ({item_baskets})
              AND  i2.item_name != ?
            GROUP  BY i2.item_name
            ORDER  BY also_bought_count DESC
        """, item_params + [item_name])

    def monthly_basket_counts(self, **filters) -> pd.DataFrame:
        """Monthly time-series used by the forecaster."""
        return self.basket_activity_over_time("month", **filters)

    def all_records(self, limit: int = 2000) -> pd.DataFrame:
        """All basket records newest → oldest, for the Home data table."""
        return self._db.query("""
            SELECT d.full_date     AS date,
                   m.member_number,
                   b.basket_key,
                   i.item_name,
                   f.quantity
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            ORDER  BY d.full_date DESC, m.member_number, i.item_name
            LIMIT  ?
        """, [int(limit)])

    def day_of_week_activity(self, **filters) -> pd.DataFrame:
        """Basket counts by day of week, ordered Mon→Sun."""
        where, params = self._where(**filters)
        df = self._db.query(f"""
            SELECT d.day_of_week, COUNT(DISTINCT b.basket_id) AS baskets
            FROM   fact_basket_item f
            JOIN   dim_member m ON m.member_id = f.member_id
            JOIN   dim_date   d ON d.date_id   = f.date_id
            JOIN   dim_item   i ON i.item_id   = f.item_id
            JOIN   dim_basket b ON b.basket_id = f.basket_id
            {where}
            GROUP  BY d.day_of_week
        """, params)
        day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        df["day_of_week"] = pd.Categorical(df["day_of_week"], categories=day_order, ordered=True)
        return df.sort_values("day_of_week").reset_index(drop=True)
