EXPLAIN (ANALYZE, BUFFERS)
SELECT
    pickup_date,
    COUNT(*) AS total_trips,
    SUM(total_amount) AS total_revenue
FROM warehouse.fact_trips
WHERE pickup_date BETWEEN DATE '2026-05-10'
                      AND DATE '2026-05-16'
GROUP BY pickup_date
ORDER BY pickup_date;