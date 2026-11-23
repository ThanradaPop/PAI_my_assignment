# insert cleaned data into the star schema
# CRUD operations for each dimension and fact table

import pandas as pd
from datetime import date
from src.database import DatabaseManager

TABLES = ("dim_member", "dim_item", "dim_date", "dim_basket", "fact_basket_item")


class BasketRepository:
    """CRUD operations for the star schema tables."""

    def __init__(self, db: DatabaseManager):
        self._db = db

    # ---------- create: load the cleaned data ----------
    def load_cleaned(self, df: pd.DataFrame) -> None:
        """Insert the cleaned data: dimensions first, then facts, in one transaction."""
        conn = self._db.conn
        with conn:
            # 1) dim_member: one row per member
            members = (df.groupby("Member_number")["Date"]
                         .agg(first_purchase="min", last_purchase="max")
                         .reset_index()
                         .rename(columns={"Member_number": "member_number"}))
            members["member_number"] = members["member_number"].astype(int)
            for col in ["first_purchase", "last_purchase"]:
                members[col] = members[col].dt.strftime("%Y-%m-%d")
            members.to_sql("dim_member", conn, if_exists="append", index=False)

            # 2) dim_item: one row per item
            items = pd.DataFrame({"item_name": df["item"].unique()})
            items["original_name"] = items["item_name"]
            items.to_sql("dim_item", conn, if_exists="append", index=False)

            # 3) dim_date: one row per day
            d = pd.Series(df["Date"].unique())
            dates = pd.DataFrame({
                "date_id": d.dt.strftime("%Y%m%d").astype(int),
                "full_date": d.dt.strftime("%Y-%m-%d"),
                "day_of_week": d.dt.day_name(),
                "is_weekend": (d.dt.day_of_week >= 5).astype(int),
                "week": d.dt.isocalendar().week.astype(int),
                "month": d.dt.month,
                "year": d.dt.year,
            })
            dates.to_sql("dim_date", conn, if_exists="append", index=False)

            # 4) dim_basket: one row per basket
            pd.DataFrame({"basket_key": df["basket_key"].unique()}).to_sql(
                "dim_basket", conn, if_exists="append", index=False)

            # 5) read back the ids SQLite made, merge them in, insert the facts
            m = pd.read_sql("SELECT member_id, member_number FROM dim_member", conn)
            i = pd.read_sql("SELECT item_id, item_name FROM dim_item", conn)
            b = pd.read_sql("SELECT basket_id, basket_key FROM dim_basket", conn)
            fact = (df.assign(member_number=df["Member_number"].astype(int),
                              date_id=df["Date"].dt.strftime("%Y%m%d").astype(int))
                      .merge(m, on="member_number")
                      .merge(i, left_on="item", right_on="item_name")
                      .merge(b, on="basket_key"))
            fact[["basket_id", "member_id", "item_id", "date_id", "quantity"]].to_sql(
                "fact_basket_item", conn, if_exists="append", index=False)

            self._refresh_basket_sizes()

    def _refresh_basket_sizes(self) -> None:
        """Recalculate basket_size and distinct_items from the fact table."""
        self._db.conn.execute("""
            UPDATE dim_basket SET
              basket_size    = (SELECT COALESCE(SUM(quantity), 0) FROM fact_basket_item f
                                WHERE f.basket_id = dim_basket.basket_id),
              distinct_items = (SELECT COUNT(*) FROM fact_basket_item f
                                WHERE f.basket_id = dim_basket.basket_id)
        """)

    def count(self, table_name: str) -> int:
        """Return the number of rows in a table (name checked against a whitelist)."""
        if table_name not in TABLES:
            raise ValueError(f"Unknown table: {table_name}")
        return self._db.conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]

    # ---------- read ----------
    def search_by_member(self, member_number: int) -> pd.DataFrame:
        """Return all items purchased by a member."""
        sql = """
            SELECT d.full_date, i.item_name, f.quantity
            FROM fact_basket_item f
            JOIN dim_member m ON m.member_id = f.member_id
            JOIN dim_date   d ON d.date_id   = f.date_id
            JOIN dim_item   i ON i.item_id   = f.item_id
            WHERE m.member_number = ?
            ORDER BY d.full_date, i.item_name
        """
        return self._db.query(sql, (int(member_number),))

    def search_by_item(self, item_name: str) -> pd.DataFrame:
        """Return all baskets containing an item."""
        sql = """
            SELECT d.full_date, m.member_number, f.quantity
            FROM fact_basket_item f
            JOIN dim_member m ON m.member_id = f.member_id
            JOIN dim_date   d ON d.date_id   = f.date_id
            JOIN dim_item   i ON i.item_id   = f.item_id
            WHERE i.item_name = ?
            ORDER BY d.full_date
        """
        return self._db.query(sql, (item_name,))

    def search_by_date_range(self, start_date: str, end_date: str) -> pd.DataFrame:
        """Return every item bought between two dates (YYYY-MM-DD, inclusive)."""
        sql = """
            SELECT d.full_date, m.member_number, i.item_name, f.quantity
            FROM fact_basket_item f
            JOIN dim_member m ON m.member_id = f.member_id
            JOIN dim_date   d ON d.date_id   = f.date_id
            JOIN dim_item   i ON i.item_id   = f.item_id
            WHERE d.full_date BETWEEN ? AND ?
            ORDER BY d.full_date
        """
        return self._db.query(sql, (start_date, end_date))

    # ---------- update ----------
    def update_quantity(self, basket_key: str, item_name: str, new_quantity: int) -> int:
        """Update the quantity of an item in a basket. Returns number of rows updated."""
        if new_quantity <= 0:
            raise ValueError("quantity must be positive")
        sql = """
            UPDATE fact_basket_item
            SET quantity = ?
            WHERE basket_id = (SELECT basket_id FROM dim_basket WHERE basket_key = ?)
              AND item_id   = (SELECT item_id   FROM dim_item   WHERE item_name  = ?)
        """
        with self._db.conn:
            cursor = self._db.conn.execute(sql, (int(new_quantity), basket_key, item_name))
            self._refresh_basket_sizes()
        return cursor.rowcount

    # ---------- delete ----------
    def delete_basket(self, basket_key: str) -> int:
        """Delete a basket; its items go with it (ON DELETE CASCADE)."""
        with self._db.conn:
            cursor = self._db.conn.execute("DELETE FROM dim_basket WHERE basket_key = ?", (basket_key,))
        return cursor.rowcount

    def delete_item_from_basket(self, basket_key: str, item_name: str) -> int:
        """Remove one item from a basket. Returns number of rows deleted."""
        sql = """
            DELETE FROM fact_basket_item
            WHERE basket_id = (SELECT basket_id FROM dim_basket WHERE basket_key = ?)
              AND item_id   = (SELECT item_id   FROM dim_item   WHERE item_name  = ?)
        """
        with self._db.conn:
            cursor = self._db.conn.execute(sql, (basket_key, item_name))
            self._refresh_basket_sizes()
        return cursor.rowcount

    # ---------- read one basket ----------
    def get_basket(self, basket_key: str) -> pd.DataFrame:
        """All items in one basket."""
        sql = """
            SELECT i.item_name, f.quantity
            FROM fact_basket_item f
            JOIN dim_basket b ON b.basket_id = f.basket_id
            JOIN dim_item   i ON i.item_id   = f.item_id
            WHERE b.basket_key = ?
            ORDER BY i.item_name
        """
        return self._db.query(sql, (basket_key,))

    # ---------- create one record ----------
    def add_record(self, member_number: int, day: date, item_name: str, quantity: int = 1) -> None:
        """Add one purchase. New member/item/date/basket rows are created if needed;
        if the item is already in that basket, its quantity goes up."""
        if quantity <= 0:
            raise ValueError("quantity must be positive")
        ts = pd.Timestamp(day)
        full_date = ts.strftime("%Y-%m-%d")
        date_id = int(ts.strftime("%Y%m%d"))
        basket_key = f"{int(member_number)}|{full_date}"
        conn = self._db.conn
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO dim_member (member_number, first_purchase, last_purchase) VALUES (?, ?, ?)",
                (int(member_number), full_date, full_date))
            conn.execute(
                "UPDATE dim_member SET first_purchase = MIN(first_purchase, ?), last_purchase = MAX(last_purchase, ?) "
                "WHERE member_number = ?", (full_date, full_date, int(member_number)))
            conn.execute("INSERT OR IGNORE INTO dim_item (item_name, original_name) VALUES (?, ?)",
                         (item_name, item_name))
            conn.execute(
                "INSERT OR IGNORE INTO dim_date VALUES (?, ?, ?, ?, ?, ?, ?)",
                (date_id, full_date, ts.day_name(), int(ts.day_of_week >= 5),
                 int(ts.isocalendar()[1]), ts.month, ts.year))
            conn.execute("INSERT OR IGNORE INTO dim_basket (basket_key) VALUES (?)", (basket_key,))
            conn.execute("""
                INSERT INTO fact_basket_item (basket_id, member_id, item_id, date_id, quantity)
                VALUES ((SELECT basket_id FROM dim_basket WHERE basket_key = ?),
                        (SELECT member_id FROM dim_member WHERE member_number = ?),
                        (SELECT item_id   FROM dim_item   WHERE item_name = ?),
                        ?, ?)
                ON CONFLICT (basket_id, item_id) DO UPDATE SET quantity = quantity + excluded.quantity
            """, (basket_key, int(member_number), item_name, date_id, int(quantity)))
            self._refresh_basket_sizes()

    # ---------- summary ----------
    def top_items(self, k: int = 10) -> pd.DataFrame:
        """The k most purchased items, counting quantity."""
        sql = """
            SELECT i.item_name, SUM(f.quantity) AS times_bought
            FROM fact_basket_item f
            JOIN dim_item i ON i.item_id = f.item_id
            GROUP BY i.item_name
            ORDER BY times_bought DESC, i.item_name
            LIMIT ?
        """
        return self._db.query(sql, (int(k),))