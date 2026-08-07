from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from src.config import (
    DEFAULT_MONTH,
    DEFAULT_YEAR,
    build_yellow_taxi_path,
)


def profile_parquet(file_path: Path, year: int, month: int) -> None:
    """Profile data quality issues in one Yellow Taxi Parquet file."""

    if not file_path.exists():
        raise FileNotFoundError(
            f"File not found: {file_path}\n"
            "Run the download command first."
        )

    escaped_path = str(file_path).replace("'", "''")
    month_start = f"{year}-{month:02d}-01"

    if month == 12:
        next_month_start = f"{year + 1}-01-01"
    else:
        next_month_start = f"{year}-{month + 1:02d}-01"

    with duckdb.connect() as connection:
        source = f"read_parquet('{escaped_path}')"

        print("\n=== BASIC PROFILE ===")

        basic_profile = connection.execute(
            f"""
            SELECT
                COUNT(*) AS total_rows,

                COUNT(*) FILTER (
                    WHERE tpep_pickup_datetime IS NULL
                ) AS null_pickup_datetime,

                COUNT(*) FILTER (
                    WHERE tpep_dropoff_datetime IS NULL
                ) AS null_dropoff_datetime,

                COUNT(*) FILTER (
                    WHERE trip_distance IS NULL
                ) AS null_trip_distance,

                COUNT(*) FILTER (
                    WHERE fare_amount IS NULL
                ) AS null_fare_amount,

                COUNT(*) FILTER (
                    WHERE total_amount IS NULL
                ) AS null_total_amount

            FROM {source}
            """
        ).fetchdf()

        print(basic_profile.to_string(index=False))

        print("\n=== TIMESTAMP QUALITY ===")

        timestamp_profile = connection.execute(
            f"""
            SELECT
                COUNT(*) FILTER (
                    WHERE tpep_pickup_datetime < TIMESTAMP '{month_start}'
                       OR tpep_pickup_datetime >= TIMESTAMP '{next_month_start}'
                ) AS pickup_outside_expected_month,

                COUNT(*) FILTER (
                    WHERE tpep_dropoff_datetime
                        < tpep_pickup_datetime
                ) AS dropoff_before_pickup,

                COUNT(*) FILTER (
                    WHERE tpep_dropoff_datetime
                        = tpep_pickup_datetime
                ) AS zero_duration_trips,

                COUNT(*) FILTER (
                    WHERE DATE_DIFF(
                        'minute',
                        tpep_pickup_datetime,
                        tpep_dropoff_datetime
                    ) > 1440
                ) AS trips_longer_than_24_hours

            FROM {source}
            """
        ).fetchdf()

        print(timestamp_profile.to_string(index=False))

        print("\n=== NUMERIC QUALITY ===")

        numeric_profile = connection.execute(
            f"""
            SELECT
                COUNT(*) FILTER (
                    WHERE trip_distance < 0
                ) AS negative_trip_distance,

                COUNT(*) FILTER (
                    WHERE trip_distance = 0
                ) AS zero_trip_distance,

                COUNT(*) FILTER (
                    WHERE trip_distance > 200
                ) AS trip_distance_over_200_miles,

                COUNT(*) FILTER (
                    WHERE fare_amount < 0
                ) AS negative_fare_amount,

                COUNT(*) FILTER (
                    WHERE total_amount < 0
                ) AS negative_total_amount,

                COUNT(*) FILTER (
                    WHERE passenger_count < 0
                ) AS negative_passenger_count,

                COUNT(*) FILTER (
                    WHERE passenger_count = 0
                ) AS zero_passenger_count,

                COUNT(*) FILTER (
                    WHERE passenger_count > 8
                ) AS passenger_count_over_8

            FROM {source}
            """
        ).fetchdf()

        print(numeric_profile.to_string(index=False))

        print("\n=== CATEGORICAL VALUES ===")

        vendor_counts = connection.execute(
            f"""
            SELECT
                VendorID,
                COUNT(*) AS row_count
            FROM {source}
            GROUP BY VendorID
            ORDER BY row_count DESC
            """
        ).fetchdf()

        print("\nVendorID:")
        print(vendor_counts.to_string(index=False))

        payment_counts = connection.execute(
            f"""
            SELECT
                payment_type,
                COUNT(*) AS row_count
            FROM {source}
            GROUP BY payment_type
            ORDER BY row_count DESC
            """
        ).fetchdf()

        print("\npayment_type:")
        print(payment_counts.to_string(index=False))

        ratecode_counts = connection.execute(
            f"""
            SELECT
                RatecodeID,
                COUNT(*) AS row_count
            FROM {source}
            GROUP BY RatecodeID
            ORDER BY row_count DESC
            """
        ).fetchdf()

        print("\nRatecodeID:")
        print(ratecode_counts.to_string(index=False))

        print("\n=== DUPLICATE ESTIMATE ===")

        duplicate_profile = connection.execute(
            f"""
            SELECT
                COUNT(*) - COUNT(
                    DISTINCT HASH(
                        VendorID,
                        tpep_pickup_datetime,
                        tpep_dropoff_datetime,
                        PULocationID,
                        DOLocationID,
                        trip_distance,
                        fare_amount,
                        total_amount
                    )
                ) AS possible_duplicate_rows

            FROM {source}
            """
        ).fetchdf()

        print(duplicate_profile.to_string(index=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Profile one NYC Yellow Taxi Parquet file."
    )

    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    file_path = build_yellow_taxi_path(args.year, args.month)

    profile_parquet(
        file_path=file_path,
        year=args.year,
        month=args.month,
    )


if __name__ == "__main__":
    main()