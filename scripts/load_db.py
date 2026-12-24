"""Day 2 - Create bluestock_mf.db from sql/schema.sql and load the cleaned CSVs.

Uses SQLAlchemy create_engine + DataFrame.to_sql, then verifies that the row
count of every table equals the row count of its source CSV.

Run (after clean_data.py):  python scripts/load_db.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, event, text

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
DB_PATH = ROOT / "bluestock_mf.db"
SCHEMA = ROOT / "sql" / "schema.sql"


def date_key(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s).dt.strftime("%Y%m%d").astype(int)


def build_dim_date() -> pd.DataFrame:
    d = pd.DataFrame({"full_date": pd.date_range("2022-01-01", "2026-12-31")})
    d["date_key"] = d["full_date"].dt.strftime("%Y%m%d").astype(int)
    d["year"], d["month"], d["day"] = d.full_date.dt.year, d.full_date.dt.month, d.full_date.dt.day
    d["quarter"] = d.full_date.dt.quarter
    d["month_name"] = d.full_date.dt.month_name()
    d["day_of_week"] = d.full_date.dt.dayofweek
    d["is_weekend"] = (d["day_of_week"] >= 5).astype(int)
    fy_start = d["year"].where(d["month"] >= 4, d["year"] - 1)          # Indian FY Apr-Mar
    d["fy"] = "FY" + fy_start.astype(str) + "-" + ((fy_start + 1) % 100).astype(str).str.zfill(2)
    d["full_date"] = d["full_date"].dt.strftime("%Y-%m-%d")
    return d[["date_key", "full_date", "year", "quarter", "month", "month_name", "day", "day_of_week", "is_weekend", "fy"]]


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()
    engine = create_engine(f"sqlite:///{DB_PATH}")

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys = ON")

    raw_conn = engine.raw_connection()
    raw_conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    raw_conn.close()

    r = lambda name, **kw: pd.read_csv(PROC / f"{name}.csv", **kw)
    fund = r("01_fund_master")
    fund["launch_date"] = pd.to_datetime(fund["launch_date"]).dt.strftime("%Y-%m-%d")
    nav = r("02_nav_history", parse_dates=["date"])
    nav["date_key"] = date_key(nav["date"])
    aum = r("03_aum_by_fund_house", parse_dates=["date"])
    aum["date_key"] = date_key(aum["date"])
    tx = r("08_investor_transactions")
    tx["date_key"] = date_key(tx["transaction_date"])
    hold = r("09_portfolio_holdings")
    bm = r("10_benchmark_indices", parse_dates=["date"])
    bm["date_key"] = date_key(bm["date"])
    sip = r("04_monthly_sip_inflows")
    perf = r("07_scheme_performance")

    def cols(table: str) -> list[str]:
        with engine.connect() as c:
            return [row[1] for row in c.execute(text(f"PRAGMA table_info({table})"))]

    tables = {
        "dim_date": build_dim_date(),
        "dim_fund": fund,
        "fact_nav": nav,
        "fact_transactions": tx,
        "fact_performance": perf,
        "fact_aum": aum,
        "fact_sip_industry": sip,
        "fact_category_inflow": r("05_category_inflows"),
        "fact_folio": r("06_industry_folio_count"),
        "fact_holdings": hold,
        "fact_benchmark": bm,
    }
    expected = {  # source row counts
        "dim_fund": len(fund), "fact_nav": len(nav), "fact_transactions": len(tx),
        "fact_performance": len(perf), "fact_aum": len(aum), "fact_sip_industry": len(sip),
        "fact_category_inflow": len(r("05_category_inflows")), "fact_folio": len(r("06_industry_folio_count")),
        "fact_holdings": len(hold), "fact_benchmark": len(bm),
    }
    for name, df in tables.items():
        keep = [c for c in cols(name) if c in df.columns]
        df[keep].to_sql(name, engine, if_exists="append", index=False, chunksize=5000)
        print(f"loaded {name:<22} {len(df):>7} rows")

    print("\nRow count verification (table vs source CSV):")
    ok = True
    with engine.connect() as c:
        for name, n_src in expected.items():
            n_db = c.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar()
            status = "OK" if n_db == n_src else "MISMATCH"
            ok &= n_db == n_src
            print(f"  {name:<22} db={n_db:>7}  csv={n_src:>7}  {status}")
        fk = c.execute(text("PRAGMA foreign_key_check")).fetchall()
        print(f"\nForeign key violations: {len(fk)}")
        ok &= not fk
    print("\nALL CHECKS PASSED" if ok else "\nCHECKS FAILED")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
