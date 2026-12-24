-- Bluestock MF Analytics - 10 analytical queries (SQLite). Day 2.
-- Each query is separated by a "-- Q<n>" header so scripts/run_queries.py can run them.

-- Q1: Top 5 funds by AUM (latest scheme_performance snapshot)
SELECT f.scheme_name, f.fund_house, p.aum_crore
FROM fact_performance p
JOIN dim_fund f ON f.amfi_code = p.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- Q2: Average NAV per month for HDFC Top 100 Direct (125497)
SELECT d.year, d.month, ROUND(AVG(n.nav), 2) AS avg_nav, COUNT(*) AS trading_days
FROM fact_nav n
JOIN dim_date d ON d.date_key = n.date_key
WHERE n.amfi_code = 125497
GROUP BY d.year, d.month
ORDER BY d.year, d.month
LIMIT 12;

-- Q3: SIP inflow YoY growth recomputed with LAG (compare with the file's yoy_growth_pct)
SELECT month, sip_inflow_crore,
       LAG(sip_inflow_crore, 12) OVER (ORDER BY month) AS same_month_last_year,
       ROUND(100.0 * (sip_inflow_crore - LAG(sip_inflow_crore, 12) OVER (ORDER BY month))
             / LAG(sip_inflow_crore, 12) OVER (ORDER BY month), 2) AS yoy_calc_pct,
       yoy_growth_pct AS yoy_in_file
FROM fact_sip_industry
ORDER BY month DESC
LIMIT 12;

-- Q4: Transactions by state (count, total invested and redeemed)
SELECT state,
       COUNT(*) AS transactions,
       ROUND(SUM(CASE WHEN transaction_type IN ('SIP','Lumpsum') THEN amount_inr ELSE 0 END) / 1e7, 2) AS invested_cr,
       ROUND(SUM(CASE WHEN transaction_type = 'Redemption' THEN amount_inr ELSE 0 END) / 1e7, 2) AS redeemed_cr
FROM fact_transactions
GROUP BY state
ORDER BY transactions DESC;

-- Q5: Funds with expense ratio below 1% (mostly Direct plans and debt funds)
SELECT scheme_name, plan, sub_category, expense_ratio_pct
FROM dim_fund
WHERE expense_ratio_pct < 1
ORDER BY expense_ratio_pct;

-- Q6: Best fund per category by 3-year return (RANK window function)
SELECT * FROM (
    SELECT f.sub_category, f.scheme_name, p.return_3yr_pct,
           RANK() OVER (PARTITION BY f.sub_category ORDER BY p.return_3yr_pct DESC) AS rnk
    FROM fact_performance p
    JOIN dim_fund f ON f.amfi_code = p.amfi_code
)
WHERE rnk = 1
ORDER BY return_3yr_pct DESC;

-- Q7: Monthly transaction mix (SIP vs Lumpsum vs Redemption), with net flow
SELECT substr(f.full_date, 1, 7) AS month,
       SUM(CASE WHEN t.transaction_type = 'SIP' THEN t.amount_inr END) / 1e7 AS sip_cr,
       SUM(CASE WHEN t.transaction_type = 'Lumpsum' THEN t.amount_inr END) / 1e7 AS lumpsum_cr,
       SUM(CASE WHEN t.transaction_type = 'Redemption' THEN t.amount_inr END) / 1e7 AS redemption_cr,
       ROUND((SUM(CASE WHEN t.transaction_type != 'Redemption' THEN t.amount_inr ELSE -t.amount_inr END)) / 1e7, 2) AS net_flow_cr
FROM fact_transactions t
JOIN dim_date f ON f.date_key = t.date_key
GROUP BY month
ORDER BY month;

-- Q8: T30 vs B30 cities - investors, average SIP ticket, KYC pending share
SELECT city_tier,
       COUNT(DISTINCT investor_id) AS investors,
       ROUND(AVG(CASE WHEN transaction_type = 'SIP' THEN amount_inr END), 0) AS avg_sip_inr,
       ROUND(100.0 * SUM(kyc_status = 'Pending') / COUNT(*), 2) AS kyc_pending_pct
FROM fact_transactions
GROUP BY city_tier;

-- Q9: Fund-house AUM market share at the latest snapshot
SELECT a.fund_house, a.aum_lakh_crore,
       ROUND(100.0 * a.aum_crore / SUM(a.aum_crore) OVER (), 2) AS market_share_pct
FROM fact_aum a
WHERE a.date_key = (SELECT MAX(date_key) FROM fact_aum)
ORDER BY a.aum_crore DESC;

-- Q10: Sector exposure across all equity fund holdings (average weight, number of funds)
SELECT sector,
       COUNT(DISTINCT amfi_code) AS funds_holding,
       ROUND(AVG(weight_pct), 2) AS avg_weight_pct,
       ROUND(SUM(market_value_cr), 0) AS total_market_value_cr
FROM fact_holdings
GROUP BY sector
ORDER BY avg_weight_pct DESC;

-- Q11 (bonus): Regular vs Direct plan - average return and expense for the same scheme family
SELECT f.plan,
       COUNT(*) AS funds,
       ROUND(AVG(p.return_3yr_pct), 2) AS avg_3yr_return,
       ROUND(AVG(f.expense_ratio_pct), 2) AS avg_expense_pct
FROM fact_performance p
JOIN dim_fund f ON f.amfi_code = p.amfi_code
GROUP BY f.plan;
