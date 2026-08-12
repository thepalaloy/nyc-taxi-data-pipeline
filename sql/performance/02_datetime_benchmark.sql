EXPLAIN (ANALYZE, BUFFERS)
SELECT
    COUNT(*) AS total_trips,
    AVG(total_amount) AS avg_trip_value
FROM warehouse.fact_trips
WHERE pickup_datetime >= TIMESTAMP '2026-05-15 17:00:00'
  AND pickup_datetime <  TIMESTAMP '2026-05-15 20:00:00';