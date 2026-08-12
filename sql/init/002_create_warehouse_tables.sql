CREATE TABLE IF NOT EXISTS warehouse.dim_date (
    date_key DATE PRIMARY KEY,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    day INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    is_weekend BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_vendor (
    vendor_id INTEGER PRIMARY KEY,
    vendor_name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_payment_type (
    payment_type_id INTEGER PRIMARY KEY,
    payment_type_name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_location (
    location_id INTEGER PRIMARY KEY,
    borough VARCHAR(100),
    zone VARCHAR(150),
    service_zone VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS warehouse.fact_trips (
    trip_id VARCHAR(32) PRIMARY KEY,

    pickup_date DATE NOT NULL
        REFERENCES warehouse.dim_date(date_key),

    vendor_id INTEGER
        REFERENCES warehouse.dim_vendor(vendor_id),

    payment_type_id INTEGER
        REFERENCES warehouse.dim_payment_type(payment_type_id),

    pickup_location_id INTEGER,
    dropoff_location_id INTEGER,

    pickup_datetime TIMESTAMP NOT NULL,
    dropoff_datetime TIMESTAMP NOT NULL,

    passenger_count BIGINT,
    trip_distance DOUBLE PRECISION,
    trip_duration_minutes DOUBLE PRECISION,
    average_speed_mph DOUBLE PRECISION,

    rate_code_id BIGINT,

    fare_amount DOUBLE PRECISION,
    tip_amount DOUBLE PRECISION,
    tolls_amount DOUBLE PRECISION,
    total_amount DOUBLE PRECISION,

    tip_percentage DOUBLE PRECISION,
    gross_revenue DOUBLE PRECISION,

    is_airport_trip BOOLEAN,
    has_quality_warning BOOLEAN,

    source_file TEXT NOT NULL,
    source_year INTEGER NOT NULL,
    source_month INTEGER NOT NULL,

    loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fact_trips_pickup_date
    ON warehouse.fact_trips (pickup_date);

CREATE INDEX IF NOT EXISTS idx_fact_trips_pickup_location
    ON warehouse.fact_trips (pickup_location_id);

CREATE INDEX IF NOT EXISTS idx_fact_trips_vendor
    ON warehouse.fact_trips (vendor_id);