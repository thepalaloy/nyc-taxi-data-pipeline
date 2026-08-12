WITH zone_daily AS (
    SELECT
        f.pickup_date,
        l.borough,
        l.zone,
        COUNT(*) AS total_trips,
        SUM(f.total_amount) AS revenue
    FROM warehouse.fact_trips f
    LEFT JOIN warehouse.dim_location l
        ON f.pickup_location_id = l.location_id
    GROUP BY
        f.pickup_date,
        l.borough,
        l.zone
),

ranked AS (
    SELECT
        *,
        RANK() OVER (
            PARTITION BY pickup_date
            ORDER BY total_trips DESC
        ) AS daily_trip_rank
    FROM zone_daily
)

SELECT
    pickup_date,
    borough,
    zone,
    total_trips,
    ROUND(revenue::numeric, 2) AS revenue,
    daily_trip_rank
FROM ranked
WHERE daily_trip_rank <= 5
ORDER BY
    pickup_date,
    daily_trip_rank;