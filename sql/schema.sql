-- Bluestock MF Analytics - SQLite star schema (Day 2)
-- Dimensions: dim_fund, dim_date.  Facts: fact_nav, fact_transactions,
-- fact_performance, fact_aum (required) + 5 supporting tables.
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_benchmark;
DROP TABLE IF EXISTS fact_holdings;
DROP TABLE IF EXISTS fact_folio;
DROP TABLE IF EXISTS fact_category_inflow;
DROP TABLE IF EXISTS fact_sip_industry;
DROP TABLE IF EXISTS fact_aum;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_fund;

CREATE TABLE dim_fund (
    amfi_code          INTEGER PRIMARY KEY,
    fund_house         TEXT    NOT NULL,
    scheme_name        TEXT    NOT NULL,
    category           TEXT    NOT NULL,          -- Equity / Debt
    sub_category       TEXT    NOT NULL,          -- Large Cap, Liquid, ...
    plan               TEXT    NOT NULL CHECK (plan IN ('Regular','Direct')),
    launch_date        TEXT,
    benchmark          TEXT,
    benchmark_index    TEXT,                      -- matching name in fact_benchmark
    benchmark_is_proxy INTEGER DEFAULT 0,
    expense_ratio_pct  REAL CHECK (expense_ratio_pct BETWEEN 0.1 AND 2.5),
    exit_load_pct      REAL,
    min_sip_amount     INTEGER,
    min_lumpsum_amount INTEGER,
    fund_manager       TEXT,
    risk_category      TEXT,
    sebi_category_code TEXT
);

CREATE TABLE dim_date (
    date_key   INTEGER PRIMARY KEY,               -- yyyymmdd
    full_date  TEXT NOT NULL UNIQUE,
    year       INTEGER, quarter INTEGER, month INTEGER, month_name TEXT,
    day        INTEGER, day_of_week INTEGER, is_weekend INTEGER, fy TEXT
);

CREATE TABLE fact_nav (
    amfi_code INTEGER NOT NULL REFERENCES dim_fund(amfi_code),
    date_key  INTEGER NOT NULL REFERENCES dim_date(date_key),
    nav       REAL    NOT NULL CHECK (nav > 0),
    PRIMARY KEY (amfi_code, date_key)
);
CREATE INDEX idx_nav_date ON fact_nav(date_key);

CREATE TABLE fact_transactions (
    transaction_id     INTEGER PRIMARY KEY AUTOINCREMENT,   -- surrogate key (source has none)
    investor_id        TEXT NOT NULL,
    amfi_code          INTEGER NOT NULL REFERENCES dim_fund(amfi_code),
    date_key           INTEGER NOT NULL REFERENCES dim_date(date_key),
    transaction_type   TEXT NOT NULL CHECK (transaction_type IN ('SIP','Lumpsum','Redemption')),
    amount_inr         REAL NOT NULL CHECK (amount_inr > 0),
    state              TEXT, city TEXT, city_tier TEXT, age_group TEXT, gender TEXT,
    annual_income_lakh REAL,
    payment_mode       TEXT,
    kyc_status         TEXT CHECK (kyc_status IN ('Verified','Pending')),
    below_min_sip_flag INTEGER DEFAULT 0
);
CREATE INDEX idx_tx_fund ON fact_transactions(amfi_code);
CREATE INDEX idx_tx_date ON fact_transactions(date_key);
CREATE INDEX idx_tx_state ON fact_transactions(state);

CREATE TABLE fact_performance (
    amfi_code         INTEGER PRIMARY KEY REFERENCES dim_fund(amfi_code),
    return_1yr_pct REAL, return_3yr_pct REAL, return_5yr_pct REAL, benchmark_3yr_pct REAL,
    alpha REAL, beta REAL, sharpe_ratio REAL, sortino_ratio REAL,
    std_dev_ann_pct REAL, max_drawdown_pct REAL,
    aum_crore REAL, expense_ratio_pct REAL, morningstar_rating INTEGER,
    risk_grade TEXT, expense_ratio_ok INTEGER, anomaly_flag TEXT, alpha_definition TEXT
);

CREATE TABLE fact_aum (
    date_key       INTEGER NOT NULL REFERENCES dim_date(date_key),
    fund_house     TEXT    NOT NULL,
    aum_lakh_crore REAL, aum_crore REAL, num_schemes INTEGER, aum_check_ok INTEGER,
    PRIMARY KEY (date_key, fund_house)
);

CREATE TABLE fact_sip_industry (
    month TEXT PRIMARY KEY,                       -- yyyy-mm
    sip_inflow_crore REAL, active_sip_accounts_crore REAL, new_sip_accounts_lakh REAL,
    sip_aum_lakh_crore REAL, yoy_growth_pct REAL,
    repeated_value_flag INTEGER, new_accounts_outlier_flag INTEGER, sip_aum_break_flag INTEGER
);

CREATE TABLE fact_category_inflow (
    month TEXT NOT NULL, category TEXT NOT NULL, net_inflow_crore REAL,
    PRIMARY KEY (month, category)
);

CREATE TABLE fact_folio (
    month TEXT PRIMARY KEY,
    total_folios_crore REAL, equity_folios_crore REAL, debt_folios_crore REAL,
    hybrid_folios_crore REAL, others_folios_crore REAL
);

CREATE TABLE fact_holdings (
    amfi_code INTEGER NOT NULL REFERENCES dim_fund(amfi_code),
    stock_symbol TEXT NOT NULL, stock_name TEXT, sector TEXT,
    weight_pct REAL, market_value_cr REAL, current_price_inr REAL, portfolio_date TEXT,
    PRIMARY KEY (amfi_code, stock_symbol)
);

CREATE TABLE fact_benchmark (
    index_name TEXT NOT NULL,
    date_key   INTEGER NOT NULL REFERENCES dim_date(date_key),
    close_value REAL NOT NULL,
    PRIMARY KEY (index_name, date_key)
);
