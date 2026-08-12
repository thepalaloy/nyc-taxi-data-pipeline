SELECT
    v.vendor_name,
    COUNT(*) AS total_trips,
    ROUND(AVG(f.trip_distance)::numeric, 2) AS avg_distance,
    ROUND(AVG(f.total_amount)::numeric, 2) AS avg_trip_value,
    ROUND(SUM(f.total_amount)::numeric, 2) AS total_revenue
FROM warehouse.fact_trips f
LEFT JOIN warehouse.dim_vendor v
    ON f.vendor_id = v.vendor_id
GROUP BY
    v.vendor_id,
    v.vendor_name
ORDER BY total_trips DESC;