CREATE INDEX IF NOT EXISTS idx_fact_trips_pickup_datetime
ON warehouse.fact_trips (pickup_datetime);

ANALYZE warehouse.fact_trips;