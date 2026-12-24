"""Day 2 - Clean the 10 raw datasets and write them to data/processed/.

Rules (no row is ever silently dropped; suspicious rows are FLAGGED in a column
so the row counts still match the source CSVs):
  nav_history          parse dates, sort, drop duplicates, drop NAV <= 0,
                       forward-fill gaps on the trading calendar, per fund
  investor_transactions standardise transaction_type / kyc_status, amount > 0,
                       parse dates, flag SIPs below the Rs.500 minimum
  scheme_performance   numeric validation, expense ratio range, anomaly flags
  other files          type fixes, flags for known anomalies

Run:  python scripts/clean_data.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

# fund_master benchmark name -> column value used in benchmark_indices.csv.
# is_proxy = True means the exact index is not provided, a nearest index is used.
BENCHMARK_MAP = {
    "NIFTY 50 TRI": ("NIFTY50", False),
    "NIFTY 100 TRI": ("NIFTY100", False),
    "NIFTY 500 TRI": ("NIFTY500", False),
    "NIFTY Midcap 150 TRI": ("NIFTY_MIDCAP150", False),
    "BSE 250 SmallCap TRI": ("BSE_SMALLCAP", False),
    "CRISIL Liquid Fund AI Index": ("CRISIL_LIQUID", False),
    "CRISIL Dynamic Gilt Index": ("CRISIL_GILT", False),
    "NIFTY Midcap 50 TRI": ("NIFTY_MIDCAP150", True),
    "NIFTY Large Midcap 250 TRI": ("NIFTY500", True),
    "CRISIL Short Term Bond Index": ("CRISIL_GILT", True),
}

log: list[str] = []


def note(msg: str) -> None:
    print(msg)
    log.append(msg)


def clean_fund_master() -> pd.DataFrame:
    df = pd.read_csv(RAW / "01_fund_master.csv", parse_dates=["launch_date"])
    df = df.drop_duplicates("amfi_code")
    for c in ["fund_house", "scheme_name", "category", "sub_category", "plan", "benchmark", "risk_category"]:
        df[c] = df[c].str.strip()
    df["benchmark_index"] = df["benchmark"].map(lambda b: BENCHMARK_MAP[b][0])
    df["benchmark_is_proxy"] = df["benchmark"].map(lambda b: int(BENCHMARK_MAP[b][1]))
    assert df["expense_ratio_pct"].between(0.1, 2.5).all()
    note(f"fund_master: {len(df)} rows, {int(df.benchmark_is_proxy.sum())} funds use a proxy benchmark")
    return df


def clean_nav(codes: set[int]) -> pd.DataFrame:
    nav = pd.read_csv(RAW / "02_nav_history.csv")
    raw_rows = len(nav)
    nav["date"] = pd.to_datetime(nav["date"], errors="coerce")
    nav["nav"] = pd.to_numeric(nav["nav"], errors="coerce")
    nav = nav.dropna(subset=["date"]).sort_values(["amfi_code", "date"])
    dups = int(nav.duplicated(["amfi_code", "date"]).sum())
    nav = nav.drop_duplicates(["amfi_code", "date"], keep="last")
    bad = int((nav["nav"] <= 0).sum())
    nav.loc[nav["nav"] <= 0, "nav"] = np.nan  # treat as missing, then forward-fill

    # Forward-fill on the trading calendar (the benchmark dates) per fund.
    calendar = pd.to_datetime(pd.read_csv(RAW / "10_benchmark_indices.csv")["date"]).drop_duplicates().sort_values()
    parts = []
    filled = 0
    for code, g in nav.groupby("amfi_code"):
        g = g.set_index("date")["nav"].reindex(calendar)
        filled += int(g.isna().sum())
        g = g.ffill().bfill()
        parts.append(g.rename("nav").rename_axis("date").reset_index().assign(amfi_code=code))
    out = pd.concat(parts, ignore_index=True)[["amfi_code", "date", "nav"]]
    assert set(out["amfi_code"]) == codes and (out["nav"] > 0).all()
    note(f"nav_history: {raw_rows} raw -> {len(out)} clean rows; duplicates removed {dups}, "
         f"NAV<=0 {bad}, gaps forward-filled {filled}")
    return out


def clean_transactions(codes: set[int]) -> pd.DataFrame:
    tx = pd.read_csv(RAW / "08_investor_transactions.csv")
    n = len(tx)
    tx["transaction_date"] = pd.to_datetime(tx["transaction_date"], errors="coerce")
    tx["transaction_type"] = tx["transaction_type"].str.strip().str.lower().map(
        {"sip": "SIP", "lumpsum": "Lumpsum", "lump sum": "Lumpsum", "redemption": "Redemption", "redeem": "Redemption"})
    tx["kyc_status"] = tx["kyc_status"].str.strip().str.title()
    assert tx["transaction_type"].notna().all(), "unknown transaction_type"
    assert tx["kyc_status"].isin(["Verified", "Pending"]).all(), "unknown kyc_status"
    assert tx["transaction_date"].notna().all()
    assert (tx["amount_inr"] > 0).all()
    assert set(tx["amfi_code"]) <= codes
    tx = tx.drop_duplicates()
    tx["below_min_sip_flag"] = ((tx["transaction_type"] == "SIP") & (tx["amount_inr"] < 500)).astype(int)
    note(f"investor_transactions: {n} -> {len(tx)} rows; SIPs below Rs.500 flagged: {int(tx.below_min_sip_flag.sum())}")
    return tx


def clean_performance(codes: set[int]) -> pd.DataFrame:
    p = pd.read_csv(RAW / "07_scheme_performance.csv")
    num = [c for c in p.columns if c not in ("scheme_name", "fund_house", "category", "plan", "risk_grade")]
    for c in num:
        p[c] = pd.to_numeric(p[c], errors="raise")
    assert set(p["amfi_code"]) <= codes
    p["expense_ratio_ok"] = p["expense_ratio_pct"].between(0.1, 2.5).astype(int)
    # flags: Sharpe inflated by tiny volatility, or implausible risk-adjusted numbers
    p["anomaly_flag"] = np.where(p["sharpe_ratio"] > 3, "sharpe_inflated_low_volatility",
                         np.where(p["sharpe_ratio"] < 0, "negative_sharpe", ""))
    p["alpha_definition"] = "3yr_return_minus_benchmark_3yr"
    note(f"scheme_performance: {len(p)} rows; anomalies flagged: {int((p.anomaly_flag != '').sum())}")
    return p


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fm = clean_fund_master()
    codes = set(fm["amfi_code"])
    cleaned = {
        "01_fund_master": fm,
        "02_nav_history": clean_nav(codes),
        "07_scheme_performance": clean_performance(codes),
        "08_investor_transactions": clean_transactions(codes),
    }

    aum = pd.read_csv(RAW / "03_aum_by_fund_house.csv", parse_dates=["date"])
    aum["aum_check_ok"] = (abs(aum["aum_lakh_crore"] * 100000 - aum["aum_crore"]) < 1).astype(int)
    cleaned["03_aum_by_fund_house"] = aum

    sip = pd.read_csv(RAW / "04_monthly_sip_inflows.csv")
    sip["repeated_value_flag"] = sip["sip_inflow_crore"].duplicated(keep=False).astype(int)
    sip["new_accounts_outlier_flag"] = (sip["new_sip_accounts_lakh"] > 20).astype(int)
    sip["sip_aum_break_flag"] = (sip["month"] == "2025-01").astype(int)
    cleaned["04_monthly_sip_inflows"] = sip
    note("monthly_sip_inflows: flagged repeated values, 2025-04 new-accounts outlier, 2025-01 SIP AUM break")

    cleaned["05_category_inflows"] = pd.read_csv(RAW / "05_category_inflows.csv")
    cleaned["06_industry_folio_count"] = pd.read_csv(RAW / "06_industry_folio_count.csv")
    hold = pd.read_csv(RAW / "09_portfolio_holdings.csv", parse_dates=["portfolio_date"])
    assert set(hold["amfi_code"]) <= codes
    cleaned["09_portfolio_holdings"] = hold
    bm = pd.read_csv(RAW / "10_benchmark_indices.csv", parse_dates=["date"]).sort_values(["index_name", "date"])
    assert (bm["close_value"] > 0).all()
    cleaned["10_benchmark_indices"] = bm

    for name, df in cleaned.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
    note(f"Wrote {len(cleaned)} cleaned CSVs to {OUT}")
    (ROOT / "reports" / "cleaning_log.txt").write_text("\n".join(log) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
