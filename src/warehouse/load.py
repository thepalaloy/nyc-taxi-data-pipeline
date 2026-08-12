from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from src.config import (
    CURATED_DATA_DIR,
    DEFAULT_MONTH,
    DEFAULT_YEAR,
)
from src.warehouse.database import get_connection


def get_partition_paths(year: int, month: int) -> list[Path]:
    """Return all daily curated partitions for one month."""

    prefix = f"{year}-{month:02d}"

    root = CURATED_DATA_DIR / "yellow_taxi"

    return sorted(
        root.glob(
            f"pickup_date={prefix}-*/*.parquet"
        )
    )


def load_date_dimension(
    connection,
    year: int,
    month: int,
) -> None:
    """Populate dim_date from curated data."""

    partitions = get_partition_paths(year, month)

    if not partitions:
        raise FileNotFoundError(
            f"No curated partitions found for {year}-{month:02d}"
        )

    paths = [str(path) for path in partitions]

    dates = duckdb.sql(
        f"""
        SELECT DISTINCT
            pickup_date,
            EXTRACT(YEAR FROM pickup_date)::INTEGER AS year,
            EXTRACT(MONTH FROM pickup_date)::INTEGER AS month,
            EXTRACT(DAY FROM pickup_date)::INTEGER AS day,
            EXTRACT(ISODOW FROM pickup_date)::INTEGER AS day_of_week,
            DAYNAME(pickup_date) AS day_name,
            EXTRACT(ISODOW FROM pickup_date) IN (6, 7) AS is_weekend
        FROM read_parquet(
            {paths},
            hive_partitioning = true
        )
        ORDER BY pickup_date
        """
    ).fetchall()

    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO warehouse.dim_date (
                date_key,
                year,
                month,
                day,
                day_of_week,
                day_name,
                is_weekend
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (date_key) DO NOTHING
            """,
            dates,
        )


def load_fact_trips(
    connection,
    year: int,
    month: int,
) -> None:
    """Load curated taxi trips into fact_trips idempotently."""

    partitions = get_partition_paths(year, month)

    if not partitions:
        raise FileNotFoundError(
            f"No curated partitions found for {year}-{month:02d}"
        )


    with connection.cursor() as cursor:
        for partition_path in partitions:
            print(f"Loading {partition_path.parent.name}...")

            rows = duckdb.sql(
                f"""
                SELECT
                    trip_id,
                    pickup_date,
                    vendor_id,
                    payment_type,
                    pickup_location_id,
                    dropoff_location_id,
                    pickup_datetime,
                    dropoff_datetime,
                    passenger_count,
                    trip_distance,
                    trip_duration_minutes,
                    average_speed_mph,
                    rate_code_id,
                    fare_amount,
                    tip_amount,
                    tolls_amount,
                    total_amount,
                    tip_percentage,
                    gross_revenue,
                    is_airport_trip,
                    has_quality_warning,
                    source_file,
                    source_year,
                    source_month
                FROM read_parquet(
                    '{partition_path}',
                    hive_partitioning = true
                )
                """
            ).fetchall()

            cursor.executemany(
                """
                INSERT INTO warehouse.fact_trips (
                    trip_id,
                    pickup_date,
                    vendor_id,
                    payment_type_id,
                    pickup_location_id,
                    dropoff_location_id,
                    pickup_datetime,
                    dropoff_datetime,
                    passenger_count,
                    trip_distance,
                    trip_duration_minutes,
                    average_speed_mph,
                    rate_code_id,
                    fare_amount,
                    tip_amount,
                    tolls_amount,
                    total_amount,
                    tip_percentage,
                    gross_revenue,
                    is_airport_trip,
                    has_quality_warning,
                    source_file,
                    source_year,
                    source_month
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s
                )
                ON CONFLICT (trip_id) DO NOTHING
                """,
                rows,
            )


def load_month(year: int, month: int) -> None:
    """Load one curated month into PostgreSQL."""

    with get_connection() as connection:
        print("Loading date dimension...")
        load_date_dimension(connection, year, month)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM warehouse.fact_trips"
            )
            before_count = cursor.fetchone()[0]

        print("Loading fact trips...")
        load_fact_trips(
            connection,
            year,
            month,
        )

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) FROM warehouse.fact_trips"
            )
            after_count = cursor.fetchone()[0]

        connection.commit()

    inserted = after_count - before_count

    print("\n=== WAREHOUSE LOAD COMPLETE ===")
    print(f"Inserted rows: {inserted:,}")
    print(f"Total warehouse rows: {after_count:,}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load curated NYC Taxi data into PostgreSQL."
    )

    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    load_month(
        year=args.year,
        month=args.month,
    )


if __name__ == "__main__":
    main()