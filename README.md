# Bluestock Mutual Fund Analytics Platform (Capstone)

End-to-end data project on Indian mutual funds: ingestion, cleaning, SQL database,
EDA, risk metrics, Flask API and dashboard. Data is educational (AMFI-derived and
synthetic), not financial advice.

## Project structure

```
data/raw/        original CSVs (never edited), data/raw/live/ = mfapi.in downloads
data/processed/  cleaned outputs
notebooks/       EDA and analytics notebooks
scripts/         ETL and metric scripts
sql/             schema and queries
dashboard/       BI dashboard files
reports/         data quality report, final report
```

## Setup

```
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

## Day 1: how to run

```
python scripts/data_ingestion.py    # profiles all 10 CSVs, writes reports/data_quality_report.txt
python scripts/live_nav_fetch.py    # downloads live NAV for 6 schemes into data/raw/live/
```

## Progress

- [x] Day 1: setup + ingestion
- [ ] Day 2: cleaning + database
- [ ] Day 3: EDA
- [ ] Day 4: performance analytics
- [ ] Day 5: dashboard
- [ ] Day 6: advanced analytics
- [ ] Day 7: report + presentation
