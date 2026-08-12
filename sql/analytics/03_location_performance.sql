SELECT
    l.borough,
    l.zone,
    COUNT(*) AS total_trips,
    ROUND(SUM(f.total_amount)::numeric, 2) AS total_revenue,
    ROUND(AVG(f.total_amount)::numeric, 2) AS avg_trip_value,
    ROUND(AVG(f.trip_distance)::numeric, 2) AS avg_trip_distance
FROM warehouse.fact_trips f
LEFT JOIN warehouse.dim_location l
    ON f.pickup_location_id = l.location_id
GROUP BY
    l.location_id,
    l.borough,
    l.zone
ORDER BY total_trips DESC
LIMIT 20;