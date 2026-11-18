# CLAUDE.md — WM9QF-15 Supermarket Basket Analytics System

Individual coursework, WM9QF-15 Programming for Artificial Intelligence (Warwick WMG), 70% weighting.
Build a Python app: load → clean → store (SQL) → query → analyse → data structure + algorithm → Streamlit UI.
Full spec: `docs/HANDOFF.md` (read it before starting a task). Brief: `PAI WM9QF-15 Individual - Coursework Brief and Front Sheet PGT.docx`.

## Deadlines
- Target submission **Sat 5 Dec 2026**. Official deadline Mon 14 Dec 2026, 12:00 UK (Tabula).
- Code freeze Tue 1 Dec. Report (max 2,800 words) written 2–4 Dec.

## Fixed decisions (do not change without asking)
- Python 3.11, OOP, one class per responsibility. Code in `src/`, entry point `app.py`.
- Database: **SQLite** (`basket.db`), star schema in `sql/schema.sql`. Use `sqlite3` + pandas.
- UI: **Streamlit**, deployed to Streamlit Community Cloud. Theme: consulting-report style (navy `#051c2c`, accent `#2251ff`, cyan `#00a9f4`, serif headings).
- Data structure: item **co-occurrence graph** (adjacency dict of weighted edges) + **heapq** top-k; BFS for related items. Write the graph class ourselves; NetworkX only optional.
- LLM chart explanations: `LLMProvider` abstract class → `TyphoonProvider` (cloud, OpenAI-compatible, `https://api.opentyphoon.ai/v1`), `OllamaProvider` (local dev), `TemplateProvider` (fallback). Send only aggregated numbers.
- Forecast: monthly basket counts, `Forecaster` abstract → Holt linear trend (statsmodels) + 3-month moving average baseline.
- Only the 3 source columns are used (`Member_number`, `Date`, `itemDescription`). Derived fields only. No price/revenue/category.

## Rules
- Only `BasketRepository` writes SQL. `app.py` / pages never contain SQL or analytics logic.
- Every SQL uses `?` parameters. Every connection runs `PRAGMA foreign_keys = ON`.
- Use `@st.cache_resource` for the DB connection (`check_same_thread=False`) and `@st.cache_data` for query results / LLM text.
- Settings live in `config.yaml`; secrets (Typhoon key) in `.streamlit/secrets.toml` — **never commit it** (keep in `.gitignore`).
- Type hints + docstrings on every class and public method. pytest tests in `tests/`, using SQLite `:memory:`.
- Never edit or overwrite `Supermarket_dataset_PAI.csv`. Cleaned output goes to `data/processed/`.
- The student must disclose AI use (brief: AI Collaboration level). Keep changes explainable; add short comments on design choices.

## Commands
```bash
python3 -m venv .venv && source .venv/bin/activate   # use ONE venv (.venv); .venv-1 is unused
pip install -r requirements.txt
streamlit run app.py
pytest -q
```
