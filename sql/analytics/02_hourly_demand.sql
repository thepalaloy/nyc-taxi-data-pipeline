SELECT
    EXTRACT(HOUR FROM pickup_datetime)::integer AS pickup_hour,
    COUNT(*) AS total_trips,
    ROUND(AVG(total_amount)::numeric, 2) AS avg_trip_value,
    ROUND(SUM(total_amount)::numeric, 2) AS total_revenue
FROM warehouse.fact_trips
GROUP BY pickup_hour
ORDER BY total_trips DESC;