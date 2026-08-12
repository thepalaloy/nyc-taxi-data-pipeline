SELECT
    pickup_date,
    COUNT(*) AS total_trips,
    ROUND(SUM(total_amount)::numeric, 2) AS total_revenue,
    ROUND(AVG(total_amount)::numeric, 2) AS avg_trip_value,
    ROUND(AVG(trip_distance)::numeric, 2) AS avg_distance
FROM warehouse.fact_trips
GROUP BY pickup_date
ORDER BY pickup_date;