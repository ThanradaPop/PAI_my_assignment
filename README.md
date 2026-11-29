# Supermarket Basket Data Management and AI-Ready Analytics System

WM9QF-15 Programming for Artificial Intelligence — Individual Coursework (70%)

## Overview

A Python/Streamlit application that loads, cleans, stores, queries, analyses, and visualises supermarket basket transaction data. The system uses an SQLite star-schema database, an item co-occurrence graph algorithm, and a Holt linear-trend forecaster to deliver an interactive analytics dashboard.

---

## Requirements

- Python 3.11+
- pip

---

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/Thanrada2024/PAI_my_assignment.git
cd PAI_my_assignment

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt
```

---

## Configuration

Copy the secrets template and add your Typhoon API key (optional — the app falls back to template responses without it):

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
# then edit .streamlit/secrets.toml and set TYPHOON_API_KEY
```

Settings such as database path, export directory, and forecast horizon live in `config.yaml`.

---

## Running the App

```bash
streamlit run app.py
```

The app opens at `http://localhost:8501`. On first run, import the dataset via the **Home → Re-import from CSV** expander to populate the database.

---

## Running Tests

```bash
pytest -q
```

51 tests cover DataLoader, DataCleaner, BasketRepository (CRUD), BasketAnalytics, CooccurrenceGraph, and Forecasters, all using an in-memory SQLite database.

---

## Project Structure

```
├── app.py                  # Streamlit entry point
├── config.yaml             # App settings
├── basket.db               # SQLite database (auto-created)
├── sql/
│   └── schema.sql          # Star-schema DDL + indexes
├── src/
│   ├── loader.py           # DataLoader — CSV ingestion
│   ├── cleaner.py          # DataCleaner — validation & transformation
│   ├── database.py         # DatabaseManager — connection & schema
│   ├── repository.py       # BasketRepository — all SQL CRUD
│   ├── analytics.py        # BasketAnalytics — query-based insights
│   ├── algorithms.py       # CooccurrenceGraph — graph + BFS + heap
│   ├── forecast.py         # Forecaster — Holt & moving-average
│   ├── exporter.py         # ReportExporter — CSV / Excel / PNG
│   ├── logger.py           # ActivityLogger — file-based logging
│   ├── pipeline.py         # DataPipeline — orchestrates load→clean→store
│   ├── visualisation.py    # VisualisationService — chart helpers
│   ├── llm.py              # LLMProvider — chart explanations (Typhoon/Ollama)
│   └── config.py           # AppConfig — reads config.yaml
├── pages/
│   └── Report.py           # Standalone report page
├── tests/                  # pytest test suite
├── data/
│   ├── raw/                # Original CSV (never modified)
│   └── processed/          # Cleaned output
└── exports/                # CSV / Excel downloads
```

---

## Key Features

| Feature | Location |
|---|---|
| Data import & cleaning | Home tab → Re-import from CSV |
| CRUD (Add / View / Update / Delete) | Home tab → Manage Records |
| Analytics dashboard with filters | Dashboard tab |
| Item co-occurrence graph + BFS | Dashboard → Relationship Between Items |
| 3D network visualisation | Dashboard → Relationship Between Items |
| Basket forecast (Holt trend) | Dashboard → Repeat Purchase section |
| Export to CSV / Excel | Dashboard → Export section |
| Unit tests | `pytest -q` |

---

## Dataset

`data/raw/Supermarket_dataset_PAI.csv` — 38,765 rows, three columns: `Member_number`, `Date`, `itemDescription`. The file is never modified; cleaned output is written to `data/processed/`.

---

## AI Collaboration

This project was built at **AI Collaboration** level. Claude Code (Anthropic) assisted with code generation, chart design, and test writing. All AI-generated outputs were reviewed, tested, and modified to fit the system design.
