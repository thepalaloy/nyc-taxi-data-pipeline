from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

import duckdb

from src.config import (
    CURATED_DATA_DIR,
    DEFAULT_MONTH,
    DEFAULT_YEAR,
)
from src.validation.validate import month_bounds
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
        """
        SELECT DISTINCT
            pickup_date,
            EXTRACT(YEAR FROM pickup_date)::INTEGER AS year,
            EXTRACT(MONTH FROM pickup_date)::INTEGER AS month,
            EXTRACT(DAY FROM pickup_date)::INTEGER AS day,
            EXTRACT(ISODOW FROM pickup_date)::INTEGER AS day_of_week,
            DAYNAME(pickup_date) AS day_name,
            EXTRACT(ISODOW FROM pickup_date) IN (6, 7) AS is_weekend
        FROM read_parquet(?, hive_partitioning = true)
        ORDER BY pickup_date
        """,
        params=[paths],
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
) -> int:
    """Load curated trips and return the number of input rows."""

    partitions = get_partition_paths(year, month)

    if not partitions:
        raise FileNotFoundError(
            f"No curated partitions found for {year}-{month:02d}"
        )


    curated_rows = 0
    with connection.cursor() as cursor:
        for partition_path in partitions:
            print(f"Loading {partition_path.parent.name}...")

            rows = duckdb.sql(
                """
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
                FROM read_parquet(?, hive_partitioning = true)
                """,
                params=[str(partition_path)],
            ).fetchall()
            curated_rows += len(rows)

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

    return curated_rows


def load_month(year: int, month: int) -> None:
    """Load one curated month into PostgreSQL."""

    start, end = (date.fromisoformat(bound) for bound in month_bounds(year, month))

    with get_connection() as connection:
        print("Loading date dimension...")
        load_date_dimension(connection, year, month)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) FROM warehouse.fact_trips
                WHERE pickup_date >= %s AND pickup_date < %s
                """,
                (start, end),
            )
            before_count = cursor.fetchone()[0]

        print("Loading fact trips...")
        curated_rows = load_fact_trips(
            connection,
            year,
            month,
        )

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COUNT(*), COUNT(*) FILTER (
                    WHERE trip_id = ''
                       OR CAST(pickup_datetime AS DATE) <> pickup_date
                       OR dropoff_datetime <= pickup_datetime
                       OR source_year <> %s
                       OR source_month <> %s
                )
                FROM warehouse.fact_trips
                WHERE pickup_date >= %s AND pickup_date < %s
                """,
                (year, month, start, end),
            )
            after_count, invalid_rows = cursor.fetchone()

        if invalid_rows:
            raise ValueError(
                f"Warehouse data quality check failed for {year}-{month:02d}: "
                f"{invalid_rows:,} facts have invalid trip or source fields."
            )
        if curated_rows == 0 or after_count != curated_rows:
            raise ValueError(
                f"Warehouse row counts do not reconcile for {year}-{month:02d}: "
                f"{curated_rows:,} curated rows and {after_count:,} warehouse facts. "
                "Check for empty input, duplicate trip IDs, or prior data for this month."
            )

        connection.commit()

    inserted = after_count - before_count

    print("\n=== WAREHOUSE LOAD COMPLETE ===")
    print(f"Inserted rows: {inserted:,}")
    print(f"Warehouse rows for {year}-{month:02d}: {after_count:,}")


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
