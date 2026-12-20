-- P55 customer mart (SAMPLE): business impact of deduplication.
-- Revenue counts COMPLETED orders only, everywhere.

-- Q1: revenue and orders per golden record (top 20)
SELECT golden_id, full_name, city, record_count,
       completed_orders, ROUND(revenue_pkr, 2) AS revenue_pkr
FROM golden_records
ORDER BY revenue_pkr DESC, golden_id LIMIT 20;

-- Q2: repeat buyers AFTER dedup (golden grain, >= 2 completed orders)
SELECT COUNT(*) AS golden_with_orders,
       SUM(CASE WHEN completed_orders >= 2 THEN 1 ELSE 0 END) AS repeat_buyers,
       ROUND(SUM(revenue_pkr), 2) AS total_revenue_pkr
FROM golden_records WHERE completed_orders > 0;

-- Q3: repeat buyers BEFORE dedup (source-record grain)
SELECT COUNT(*) AS records_with_orders,
       SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_buyers
FROM (SELECT source_record_id, COUNT(*) AS n FROM orders
      WHERE status = 'completed' GROUP BY source_record_id);

-- Q4: revenue by city at golden grain
SELECT city, COUNT(*) AS golden_records,
       ROUND(SUM(revenue_pkr), 2) AS revenue_pkr
FROM golden_records GROUP BY city ORDER BY revenue_pkr DESC;

-- Q5: singleton golden records still carrying revenue (review first)
SELECT COUNT(*) AS singleton_golden_with_revenue,
       ROUND(SUM(revenue_pkr), 2) AS revenue_pkr
FROM golden_records WHERE record_count = 1 AND revenue_pkr > 0;
