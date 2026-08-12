SELECT
    p.payment_type_name,
    COUNT(*) AS total_trips,
    ROUND(
        COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (),
        2
    ) AS trip_percentage,
    ROUND(AVG(f.tip_amount)::numeric, 2) AS avg_tip,
    ROUND(AVG(f.tip_percentage)::numeric, 2) AS avg_tip_percentage,
    ROUND(SUM(f.total_amount)::numeric, 2) AS total_revenue
FROM warehouse.fact_trips f
LEFT JOIN warehouse.dim_payment_type p
    ON f.payment_type_id = p.payment_type_id
GROUP BY
    p.payment_type_id,
    p.payment_type_name
ORDER BY total_trips DESC;