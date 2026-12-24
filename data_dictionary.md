# Data Dictionary - Bluestock MF Analytics

Source = raw CSV in `data/raw/`. Cleaned CSV = `data/processed/` (same file name). Database = `bluestock_mf.db` (SQLite).
Units: `*_crore` = Rs. crore (1 crore = 10 million), `*_lakh_crore` = Rs. 100,000 crore, `*_inr` = rupees, `*_pct` = percent (12.4 means 12.4%).
Data is educational and partly synthetic (NAVs simulated, investor transactions generated). Not financial advice.

## dim_fund (source: 01_fund_master.csv, 40 rows)
| Column | Type | Definition |
|---|---|---|
| amfi_code | INTEGER PK | AMFI scheme code, the join key across all tables |
| fund_house | TEXT | Asset management company (10 houses) |
| scheme_name | TEXT | Full scheme name including plan and option |
| category | TEXT | Broad class: Equity or Debt |
| sub_category | TEXT | SEBI-style sub-category (Large Cap, Liquid, Gilt, ...) |
| plan | TEXT | Regular (with distributor commission) or Direct |
| launch_date | TEXT | Scheme launch date, YYYY-MM-DD (Direct plans show 2013-01-01, the Direct plan start date) |
| benchmark | TEXT | Benchmark index name from the fund factsheet |
| benchmark_index | TEXT | Matching `index_name` in `fact_benchmark` (added in Day 2) |
| benchmark_is_proxy | INTEGER | 1 if the exact benchmark is not in the data and a nearest index is used (3 funds) |
| expense_ratio_pct | REAL | Annual fee charged by the fund, allowed range 0.1 to 2.5 |
| exit_load_pct | REAL | Fee for early redemption |
| min_sip_amount / min_lumpsum_amount | INTEGER | Minimum investment in rupees |
| fund_manager | TEXT | Lead manager |
| risk_category | TEXT | Low, Moderate, Moderately High, High, Very High |
| sebi_category_code | TEXT | Internal category code (EC = equity, DC = debt, EI = index) |

## fact_nav (02_nav_history.csv, 46,000 rows = 40 funds x 1,150 trading days)
| Column | Type | Definition |
|---|---|---|
| amfi_code | INTEGER FK | Scheme |
| date_key | INTEGER FK | yyyymmdd, joins to `dim_date` (2022-01-03 to 2026-05-29, weekdays only) |
| nav | REAL | Net Asset Value per unit in rupees, must be > 0 |

## fact_transactions (08_investor_transactions.csv, 32,778 rows)
| Column | Type | Definition |
|---|---|---|
| transaction_id | INTEGER PK | Surrogate key created at load (source has no id) |
| investor_id | TEXT | Investor (5,000 distinct) |
| amfi_code | INTEGER FK | Scheme |
| date_key | INTEGER FK | Transaction date (2024-01-01 to 2025-05-30) |
| transaction_type | TEXT | SIP, Lumpsum or Redemption |
| amount_inr | REAL | Transaction value in rupees, > 0 |
| state, city | TEXT | Investor location |
| city_tier | TEXT | T30 (top 30 cities) or B30 (beyond top 30) |
| age_group | TEXT | 18-25, 26-35, 36-45, 46-55, 56+ |
| gender | TEXT | Male or Female |
| annual_income_lakh | REAL | Investor income band in Rs. lakh, fixed per investor |
| payment_mode | TEXT | UPI, Net Banking, Cheque, Mandate |
| kyc_status | TEXT | Verified or Pending |
| below_min_sip_flag | INTEGER | 1 for SIPs under the Rs. 500 minimum (880 rows, kept but flagged) |

## fact_performance (07_scheme_performance.csv, 40 rows)
| Column | Type | Definition |
|---|---|---|
| amfi_code | INTEGER PK/FK | Scheme |
| return_1yr_pct / 3yr / 5yr | REAL | Annualised returns for 3 and 5 years, absolute for 1 year |
| benchmark_3yr_pct | REAL | Benchmark 3-year return |
| alpha | REAL | In this file: 3-year return minus benchmark 3-year return (not regression alpha) |
| beta | REAL | Sensitivity to the market (1 = moves with the market) |
| sharpe_ratio | REAL | (Return - risk-free rate) / volatility, higher is better |
| sortino_ratio | REAL | Like Sharpe, but penalises only downside volatility |
| std_dev_ann_pct | REAL | Annualised standard deviation of returns (volatility) |
| max_drawdown_pct | REAL | Largest peak-to-trough fall, negative |
| aum_crore | REAL | Fund size in Rs. crore |
| expense_ratio_pct | REAL | Same as `dim_fund` |
| morningstar_rating | INTEGER | 1 to 5 stars |
| risk_grade | TEXT | Same as `dim_fund.risk_category` |
| expense_ratio_ok | INTEGER | 1 if within 0.1 to 2.5 |
| anomaly_flag | TEXT | `sharpe_inflated_low_volatility` for the 3 Liquid funds (Sharpe 5 to 7.7 because volatility is only 0.5%) |
| alpha_definition | TEXT | Documents how alpha was computed |

## fact_aum (03_aum_by_fund_house.csv, 90 rows)
| Column | Type | Definition |
|---|---|---|
| date_key | INTEGER FK | Snapshot date (9 uneven snapshots, Mar 2022 to Dec 2025) |
| fund_house | TEXT | AMC name, part of the PK |
| aum_lakh_crore / aum_crore | REAL | Assets under management in the two units (crore = lakh crore x 100,000) |
| num_schemes | INTEGER | Number of schemes |
| aum_check_ok | INTEGER | 1 if the two AUM columns agree |

## fact_sip_industry (04_monthly_sip_inflows.csv, 48 rows)
| Column | Type | Definition |
|---|---|---|
| month | TEXT PK | yyyy-mm |
| sip_inflow_crore | REAL | Industry SIP collections in the month |
| active_sip_accounts_crore | REAL | Active SIP accounts in crore |
| new_sip_accounts_lakh | REAL | New SIP registrations in lakh |
| sip_aum_lakh_crore | REAL | AUM held through SIPs |
| yoy_growth_pct | REAL | Growth vs same month last year (null for 2022) |
| repeated_value_flag | INTEGER | 1 if the inflow equals another month's value exactly (suspicious) |
| new_accounts_outlier_flag | INTEGER | 1 for 2025-04 (46 lakh vs about 9 typical) |
| sip_aum_break_flag | INTEGER | 1 for 2025-01, where SIP AUM jumps from 9.7 to 13.0 (definition change) |

## fact_category_inflow (05_category_inflows.csv, 144 rows)
`month` (yyyy-mm), `category` (12 categories), `net_inflow_crore` (inflows minus outflows in Rs. crore). Covers Apr 2024 to Mar 2025.

## fact_folio (06_industry_folio_count.csv, 21 rows)
`month`, `total_folios_crore`, and the equity / debt / hybrid / others split in crore folios (a folio is an investor account with an AMC). Dates are irregular, not every month.

## fact_holdings (09_portfolio_holdings.csv, 322 rows)
| Column | Type | Definition |
|---|---|---|
| amfi_code | INTEGER FK | Scheme (34 of 40 funds, no debt or liquid funds) |
| stock_symbol, stock_name, sector | TEXT | The holding |
| weight_pct | REAL | Share of the fund portfolio, sums to 100 per fund |
| market_value_cr | REAL | Holding value in Rs. crore |
| current_price_inr | REAL | Price. Synthetic: the same stock has different prices in different funds, do not analyse |
| portfolio_date | TEXT | 2025-12-31 |

## fact_benchmark (10_benchmark_indices.csv, 8,050 rows = 7 indices x 1,150 days)
`index_name` (NIFTY50, NIFTY100, NIFTY500, NIFTY_MIDCAP150, BSE_SMALLCAP, CRISIL_GILT, CRISIL_LIQUID), `date_key`, `close_value` (index level).

## dim_date (generated, 1,826 rows from 2022-01-01 to 2026-12-31)
`date_key` (yyyymmdd), `full_date`, `year`, `quarter`, `month`, `month_name`, `day`, `day_of_week` (0 = Monday), `is_weekend`, `fy` (Indian financial year April to March, e.g. FY2024-25).

## Relationships
`dim_fund.amfi_code` is referenced by fact_nav, fact_transactions, fact_performance and fact_holdings. `dim_date.date_key` is referenced by fact_nav, fact_transactions, fact_aum and fact_benchmark. `dim_fund.benchmark_index` matches `fact_benchmark.index_name`.
