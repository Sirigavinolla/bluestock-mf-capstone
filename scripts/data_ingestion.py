"""Day 1 - Data ingestion for the Bluestock Mutual Fund Analytics capstone.

Loads all 10 provided CSV datasets, prints shape / dtypes / head / null and
duplicate counts for each, runs the Day 1 data-quality checks (AMFI code
validation, NAV integrity, holdings weights, known anomalies) and writes a
plain-text data quality report to reports/data_quality_report.txt.

Run from anywhere:
    python scripts/data_ingestion.py
"""
from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REPORT_PATH = PROJECT_ROOT / "reports" / "data_quality_report.txt"

DATASETS = {
    "fund_master": "01_fund_master.csv",
    "nav_history": "02_nav_history.csv",
    "aum_by_fund_house": "03_aum_by_fund_house.csv",
    "monthly_sip_inflows": "04_monthly_sip_inflows.csv",
    "category_inflows": "05_category_inflows.csv",
    "industry_folio_count": "06_industry_folio_count.csv",
    "scheme_performance": "07_scheme_performance.csv",
    "investor_transactions": "08_investor_transactions.csv",
    "portfolio_holdings": "09_portfolio_holdings.csv",
    "benchmark_indices": "10_benchmark_indices.csv",
}

DATE_COLUMNS = {
    "fund_master": ["launch_date"],
    "nav_history": ["date"],
    "aum_by_fund_house": ["date"],
    "investor_transactions": ["transaction_date"],
    "portfolio_holdings": ["portfolio_date"],
    "benchmark_indices": ["date"],
}


def load_all() -> dict[str, pd.DataFrame]:
    """Read every raw CSV into a DataFrame, parsing known date columns."""
    data = {}
    for name, filename in DATASETS.items():
        path = RAW_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"Missing raw file: {path}")
        data[name] = pd.read_csv(path, parse_dates=DATE_COLUMNS.get(name, []))
    return data


def profile(data: dict[str, pd.DataFrame]) -> None:
    """Print shape, dtypes, head, nulls and duplicate rows for each dataset."""
    for name, df in data.items():
        print("=" * 78)
        print(f"{name}  ->  shape {df.shape}")
        print("-- dtypes --")
        print(df.dtypes.to_string())
        print("-- head --")
        print(df.head().to_string())
        nulls = df.isna().sum()
        print("-- nulls --", nulls[nulls > 0].to_dict() or "none")
        print("-- duplicate rows --", int(df.duplicated().sum()))


def explore_fund_master(fm: pd.DataFrame) -> None:
    """Task 6: understand the fund master."""
    print("=" * 78)
    print("FUND MASTER OVERVIEW")
    for col in ["fund_house", "category", "sub_category", "plan", "risk_category"]:
        print(f"{col} ({fm[col].nunique()}): {sorted(fm[col].unique())}")


def validate(data: dict[str, pd.DataFrame]) -> list[str]:
    """Task 7: validate AMFI codes and run integrity checks. Returns findings."""
    fm = data["fund_master"]
    nav = data["nav_history"]
    tx = data["investor_transactions"]
    perf = data["scheme_performance"]
    hold = data["portfolio_holdings"]
    sip = data["monthly_sip_inflows"]
    bm = data["benchmark_indices"]
    findings: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> None:
        findings.append(f"[{'PASS' if ok else 'WARN'}] {label}" + (f" - {detail}" if detail else ""))

    master = set(fm["amfi_code"])
    check("All fund_master codes exist in nav_history", master <= set(nav["amfi_code"]))
    check("All nav_history codes exist in fund_master", set(nav["amfi_code"]) <= master)
    check("All transaction codes exist in fund_master", set(tx["amfi_code"]) <= master)
    check("All scheme_performance codes exist in fund_master", set(perf["amfi_code"]) <= master)
    check("All holdings codes exist in fund_master", set(hold["amfi_code"]) <= master)

    per_fund = nav.groupby("amfi_code").size()
    check("Every fund has the same number of NAV rows", per_fund.nunique() == 1,
          f"{per_fund.iloc[0]} rows per fund, {len(per_fund)} funds")
    check("No duplicate (amfi_code, date) in NAV", not nav.duplicated(["amfi_code", "date"]).any())
    check("All NAV values > 0", bool((nav["nav"] > 0).all()))
    check("No weekend dates in NAV", bool((nav["date"].dt.dayofweek < 5).all()),
          f"range {nav['date'].min().date()} to {nav['date'].max().date()}")
    nav_sorted = nav.sort_values(["amfi_code", "date"])
    ret = nav_sorted.groupby("amfi_code")["nav"].pct_change().dropna()
    check("No daily NAV move larger than 10%", bool((ret.abs() <= 0.10).all()),
          f"min {ret.min():.2%}, max {ret.max():.2%}")

    check("Benchmark series all have equal length", bm.groupby("index_name").size().nunique() == 1,
          f"indices: {sorted(bm['index_name'].unique())}")
    missing_bm = sorted(set(fm["benchmark"]) - {"NIFTY 50 TRI", "NIFTY 100 TRI", "NIFTY 500 TRI"})
    check("fund_master benchmark names map 1:1 to benchmark_indices", False,
          "names differ (e.g. 'NIFTY 100 TRI' vs 'NIFTY100'); needs a mapping table. "
          f"No direct index for: {missing_bm}")

    check("expense_ratio within 0.1%-2.5%", bool(fm["expense_ratio_pct"].between(0.1, 2.5).all()))
    check("Negative Sharpe ratios", not (perf["sharpe_ratio"] < 0).any(),
          f"{int((perf['sharpe_ratio'] < 0).sum())} funds")
    liquid = perf[perf["category"] == "Liquid"]
    check("Liquid fund Sharpe values are plausible", bool((liquid["sharpe_ratio"] < 3).all()),
          f"liquid Sharpe = {liquid['sharpe_ratio'].tolist()} (std dev only 0.5%, ratio is inflated)")

    check("Transaction amounts > 0", bool((tx["amount_inr"] > 0).all()))
    below_min = int(((tx["transaction_type"] == "SIP") & (tx["amount_inr"] < 500)).sum())
    check("SIP amounts respect the Rs.500 minimum SIP", below_min == 0, f"{below_min} SIP rows below Rs.500")
    check("Investor attributes consistent across rows",
          bool((tx.groupby("investor_id")[["state", "city", "age_group", "gender"]].nunique() <= 1).all().all()))
    check("Transaction date range", True,
          f"{tx['transaction_date'].min().date()} to {tx['transaction_date'].max().date()} "
          "(Jan 2024 - May 2025, not the full NAV period)")

    weights = hold.groupby("amfi_code")["weight_pct"].sum()
    check("Holdings weights sum to ~100% per fund", bool(weights.round(0).eq(100).all()))
    check("Holdings available for all 40 funds", hold["amfi_code"].nunique() == len(fm),
          f"{hold['amfi_code'].nunique()} of {len(fm)} funds (debt/liquid funds have none)")
    price_spread = hold.groupby("stock_symbol")["current_price_inr"].agg(["min", "max"])
    check("Same stock has the same price across funds", False,
          f"e.g. POWERGRID ranges {price_spread.loc['POWERGRID','min']:.0f}-{price_spread.loc['POWERGRID','max']:.0f}; "
          "synthetic, do not use current_price_inr for analysis")

    sip_dups = sip[sip["sip_inflow_crore"].duplicated(keep=False)]["month"].tolist()
    check("SIP inflow values are unique month to month", not sip_dups, f"repeated values in {sip_dups}")
    new_acc = sip.loc[sip["new_sip_accounts_lakh"].idxmax()]
    check("new_sip_accounts_lakh has no outliers", new_acc["new_sip_accounts_lakh"] < 20,
          f"{new_acc['month']} = {new_acc['new_sip_accounts_lakh']} lakh vs ~9 typical")
    jump = sip.loc[sip["month"] == "2025-01", "sip_aum_lakh_crore"].iloc[0] - \
        sip.loc[sip["month"] == "2024-12", "sip_aum_lakh_crore"].iloc[0]
    check("sip_aum_lakh_crore is continuous", jump < 1.0,
          f"jumps {jump:.1f} lakh crore between 2024-12 and 2025-01 (definition change)")
    check("yoy_growth_pct null only for the first 12 months", int(sip["yoy_growth_pct"].isna().sum()) == 12)
    aum = data["aum_by_fund_house"]
    check("AUM snapshots are evenly spaced", False,
          f"dates: {sorted(aum['date'].dt.strftime('%Y-%m-%d').unique())} (no Jun/Sep 2025; "
          "SBI shows 12.5 lakh crore in both Mar and Dec 2025)")
    return findings


def main() -> None:
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        data = load_all()
        profile(data)
        explore_fund_master(data["fund_master"])
        print("=" * 78)
        print("DATA QUALITY SUMMARY")
        for line in validate(data):
            print(line)
    output = buffer.getvalue()
    print(output)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(output, encoding="utf-8")
    print(f"\nReport saved to {REPORT_PATH}")


if __name__ == "__main__":
    main()
