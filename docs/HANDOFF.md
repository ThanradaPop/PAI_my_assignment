# HANDOFF — implementation spec

Written 18 Nov 2026 from the planning chat. Visual references (owner-only links, open in the browser):
- Project whiteboard (schema, architecture, UI mockups): https://claude.ai/artifact/Rtrs95t8MHZEJzt2DJFV6x
- OOP study notes: https://claude.ai/artifact/EDDEv7svJVnJBaZFwDssiC
- Gantt plan: https://claude.ai/artifact/XNYuNehQqH5cTHGbaUaj6A

Note: the whiteboard still says MySQL in two places (architecture, tech stack). The decision is now **SQLite**.

---

## 1. Dataset facts (EDA on `Supermarket_dataset_PAI.csv`, 18 Nov)

| Fact | Value |
|---|---|
| Rows / columns | 38,765 / 3 (`Member_number`, `Date`, `itemDescription`) |
| Members | 3,898 (ids 1000–5000) |
| Items | 167 |
| Baskets (member + date) | 14,963 |
| Date range | 2014-01-01 → 2015-12-30, 728 distinct dates, all `dd-mm-yyyy` |
| Missing values / invalid dates | 0 / 0 |
| Exact duplicate rows | 759 (max 4 repeats; whole milk 139) |
| Fact rows after merging duplicates | 38,006 |
| Item names with trailing space | `'cream cheese '` (358 rows), `'roll products '` (82) |
| Item names with capitals | `UHT-milk` (323), `Instant food products` (60) |
| Baskets with 1 distinct item | 205 (all from duplicate rows) |
| Mean distinct items per basket | 2.54 (2 items = 10,012 baskets, 67%) |
| Purchases per member | mean 9.94, median 9, min 2, max 36 (member 3180) |
| Monthly baskets | 2014 avg 665, 2015 avg 582 (≈ −12.5%); min Dec 2015 = 539 |
| Co-occurrence graph | 167 nodes, 6,260 edges |
| Top pair | other vegetables + whole milk = 222 baskets (1.5%) |

The code must still handle missing values, invalid dates and bad columns (the brief asks for them, and tests should cover them), even though this file has none.

## 2. Cleaning rules (`DataCleaner`)
1. Validate required columns → raise `MissingColumnError`.
2. Drop rows with any empty field; count them.
3. Parse `Date` with format `%d-%m-%Y`, `errors="coerce"`; drop NaT; count them.
4. Normalise item names: strip, collapse inner spaces, lower-case (`" ".join(s.split()).lower()`); keep the raw spelling in `dim_item.original_name`.
5. Duplicates: rows identical on member + date + normalised item are **merged** and counted in `quantity` (they may be repeat units or entry errors; counting keeps every purchase). Rule name configurable in `config.yaml` (`duplicates: merge | drop`).
6. `basket_key = f"{member}|{date:%Y-%m-%d}"`.
7. Return a `CleaningReport` dataclass (rows_read, rows_dropped_missing, rows_dropped_date, duplicates_merged, items_before, items_after, baskets).

Expected on the real file: 38,765 read, 0 dropped, 759 merged, 38,006 fact rows, 167 items, 14,963 baskets.

## 3. Database (`sql/schema.sql`, SQLite)
Star schema: `fact_basket_item` (grain = one item in one basket, measure `quantity`) + `dim_member`, `dim_item`, `dim_date`, `dim_basket`.
- `dim_basket` = "transactions", `fact_basket_item` = "basket_items" (brief's suggested names).
- FKs with `ON DELETE CASCADE` from fact → basket; `UNIQUE(basket_id, item_id)`; indexes on fact member_id, item_id, date_id.
- After insert, update `dim_basket.basket_size` (sum quantity) and `distinct_items`.
- On Streamlit Cloud the file system resets: if `basket.db` is missing, rebuild it from the CSV at startup (`DataPipeline.ensure_database()`).
- `sql/queries.sql` has example queries (tested on SQLite).

## 4. Project layout
```
PAI_my_assignment/
├── app.py                      # Streamlit entry (Home page)
├── pages/                      # 2_Analytics.py, 3_Records_SQL.py, 4_CRUD.py, 5_Algorithm.py, 6_Export.py
├── config.yaml
├── requirements.txt
├── README.md
├── .streamlit/config.toml      # theme
├── .streamlit/secrets.toml     # NOT committed
├── sql/schema.sql · sql/queries.sql
├── src/
│   ├── config.py               # AppConfig.from_yaml
│   ├── errors.py               # MissingColumnError, ...
│   ├── logger.py               # ActivityLogger (logging → logs/activity.log)
│   ├── loader.py               # DataLoader
│   ├── cleaner.py              # DataCleaner, CleaningReport
│   ├── database.py             # DatabaseManager (context manager)
│   ├── repository.py           # BasketRepository (CRUD, search, summaries)
│   ├── pipeline.py             # DataPipeline (facade: load → clean → store)
│   ├── analytics.py            # BasketAnalytics + Filters dataclass
│   ├── algorithms.py           # CooccurrenceGraph, top_k (heapq), related_items (BFS)
│   ├── forecast.py             # Forecaster (ABC), HoltForecaster, MovingAverageForecaster
│   ├── llm.py                  # LLMProvider (ABC), Typhoon/Ollama/Template, make_provider
│   ├── visualisation.py        # VisualisationService (matplotlib figures)
│   └── exporter.py             # ReportExporter (CSV, Excel via openpyxl)
├── tests/                      # test_loader, test_cleaner, test_repository, test_analytics, test_algorithms
├── data/processed/             # cleaned CSV export
├── exports/ · logs/
└── docs/HANDOFF.md
```
Starter code for loader/cleaner/database/repository/LLM classes is in the OOP study notes (section 7); it ran on the real CSV and gave 38,006 rows / 759 merged.

## 5. Analytics required by brief §4 (`BasketAnalytics`)
Each returns a DataFrame and accepts a `Filters` object (at least 3 criteria; we offer 7: date range, member number, item, min basket size, year, month, min item frequency).
- totals: records, unique members, unique items, baskets
- most and least frequently purchased items (UI: side-by-side subplots normalised to % of records, each panel its own axis)
- most active members + purchases-per-member distribution
- daily / weekly / monthly basket activity (+ day of week)
- basket size distribution (distinct items and units)
- common item pairs (support = pair baskets / all baskets)
- "customers who bought X also bought" (share of baskets containing X)

## 6. Data structure + algorithm (brief §5, `algorithms.py`)
- `CooccurrenceGraph`: `dict[str, dict[str, int]]` adjacency; edge weight = baskets with both items. Build O(Σ b²) over baskets of size b.
- `top_k_neighbours(item, k)` with `heapq.nlargest` → O(d log k).
- `top_k_pairs(k)` over all edges with a heap.
- `related_items(item, depth=2)` BFS → O(V + E).
- Document Big-O in docstrings; the report needs it.

## 7. Streamlit pages (match the whiteboard mockups)
- **Home**: 6-step pipeline (Import, Clean & validate, Store, Retrieve with SQL, Analyse, Algorithm); file uploader + column check; raw data table with issue flags (Raw/Cleaned toggle, search, "only rows with issues"); cleaning report; table row counts; read-only SQL box (SELECT only); graph summary + top-k.
- **Analytics**: KPI row, coverage checklist, sections 01–06 (items, members, activity + forecast, size, pairs, also-bought), each with an AI explanation panel and a source line. No word "exhibit".
- **CRUD**: add / update / delete basket records via repository (refresh basket_size after changes).
- **Export**: filtered CSV, Excel report, chart PNGs.
- Sidebar: navigation + filters + "AI explanations" toggle + DB status.

## 8. LLM explanations (`llm.py`)
- Facts dict built from the chart's own numbers → prompt: "Use only the numbers in FACTS. 3–4 sentences, < 90 words, end with one practical suggestion."
- `temperature=0.2`; reject the reply if it contains a number not in FACTS → template text.
- Provider from `config.yaml` (`llm.provider: typhoon | ollama | template`); Typhoon key from `st.secrets["TYPHOON_API_KEY"]`. Model on free Typhoon API (verify in their docs): `typhoon-v2.5-30b-a3b-instruct`. Rate limit ~200 req/min; cache per chart + filter.
- Any exception → `TemplateProvider`. The app must work with no key.

## 9. Forecast (`forecast.py`)
Monthly basket counts → predict 1–6 months; 80% interval; back-test on the last 6 months and report MAPE. Real data shows a 2015 decline — the explanation text must say so.

## 10. Machine learning (optional, not final — decide by 25 Nov)
Recommended order: (1) FP-Growth association rules with `mlxtend` (min_support ≈ 0.001–0.005, show support/confidence/lift); (2) item-based CF (cosine) or item2vec; (3) baseline next-basket test: per-member repeat frequency vs popularity, last basket per member as test set, Recall@10. Deep NBR (TIFU-KNN, SAFERec) and LLM recommenders (GrocLM, T-REX) are for the report's future-work section only.

## 11. Tests (pytest)
- loader: missing column raises; good file loads 3 columns
- cleaner: trailing space + capitals merge; invalid date dropped; duplicates merged into quantity; report counts
- repository (`:memory:`): insert, search by member/date range, update quantity, delete basket cascades (0 orphans)
- analytics: totals on a tiny fixture; filters reduce rows
- algorithms: graph weights on a 3-basket fixture; top-k order; BFS depth

## 12. Milestones (from the Gantt)
M1 clean data 21 Nov · M2 DB + CRUD 24 Nov · M3 analytics + algorithm 27 Nov · M4 feature-complete 30 Nov · M5 code freeze 1 Dec · M6 report draft 3 Dec · submit 5 Dec.

## 13. Report hooks to keep evidence for
Screenshots of every page, example SQL + outputs (re-run `sql/queries.sql` on the real DB), test output, bugs fixed, AI-use notes (what was generated, what was checked and changed).
