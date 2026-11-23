-- Supermarket Basket Analytics System: Phase 1 star schema (SQLite)
-- Source columns: Member_number, Date, itemDescription
-- Star Schema
--                  dim_date
--                     │
-- dim_member ── fact_basket_item ── dim_item
--                     │
--                 dim_basket
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS dim_member (
    member_id       INTEGER PRIMARY KEY,
    member_number   INTEGER NOT NULL UNIQUE,
    first_purchase  DATE,
    last_purchase   DATE
);

CREATE TABLE IF NOT EXISTS dim_item (
    item_id         INTEGER PRIMARY KEY,
    item_name       TEXT NOT NULL UNIQUE,      -- standardised: trimmed, lower case
    original_name   TEXT                       -- spelling as found in the CSV
);

CREATE TABLE IF NOT EXISTS dim_date (
    date_id         INTEGER PRIMARY KEY,       -- YYYYMMDD
    full_date       DATE NOT NULL UNIQUE,      -- ISO YYYY-MM-DD
    day_of_week     TEXT NOT NULL,
    is_weekend      INTEGER NOT NULL CHECK (is_weekend IN (0, 1)),
    week            INTEGER NOT NULL,
    month           INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    year            INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_basket (
    basket_id       INTEGER PRIMARY KEY,
    basket_key      TEXT NOT NULL UNIQUE,      -- Member_number|YYYY-MM-DD
    basket_size     INTEGER NOT NULL DEFAULT 0,  -- total units (sum of quantity)
    distinct_items  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS fact_basket_item (
    basket_item_id  INTEGER PRIMARY KEY,
    basket_id       INTEGER NOT NULL REFERENCES dim_basket(basket_id) ON DELETE CASCADE,
    member_id       INTEGER NOT NULL REFERENCES dim_member(member_id),
    item_id         INTEGER NOT NULL REFERENCES dim_item(item_id),
    date_id         INTEGER NOT NULL REFERENCES dim_date(date_id),
    quantity        INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),  -- repeated member+date+item rows
    UNIQUE (basket_id, item_id)
);

CREATE INDEX IF NOT EXISTS idx_fact_member ON fact_basket_item(member_id);
CREATE INDEX IF NOT EXISTS idx_fact_item   ON fact_basket_item(item_id);
CREATE INDEX IF NOT EXISTS idx_fact_date   ON fact_basket_item(date_id);