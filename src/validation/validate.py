from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from src.config import (
    DEFAULT_MONTH,
    DEFAULT_YEAR,
    PROCESSED_DATA_DIR,
    QUARANTINE_DATA_DIR,
    build_yellow_taxi_path,
)


def month_bounds(year: int, month: int) -> tuple[str, str]:
    """Return the first day of the month and the following month."""

    month_start = f"{year}-{month:02d}-01"

    if month == 12:
        next_month_start = f"{year + 1}-01-01"
    else:
        next_month_start = f"{year}-{month + 1:02d}-01"

    return month_start, next_month_start


def validate_month(
    input_path: Path,
    year: int,
    month: int,
) -> None:
    """Split taxi records into validated and quarantined Parquet files."""

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    month_start, next_month_start = month_bounds(year, month)

    processed_dir = PROCESSED_DATA_DIR / "yellow_taxi"
    quarantine_dir = QUARANTINE_DATA_DIR / "yellow_taxi"

    processed_dir.mkdir(parents=True, exist_ok=True)
    quarantine_dir.mkdir(parents=True, exist_ok=True)

    validated_path = (
        processed_dir / f"yellow_tripdata_{year}-{month:02d}_validated.parquet"
    )
    quarantine_path = (
        quarantine_dir
        / f"yellow_tripdata_{year}-{month:02d}_quarantine.parquet"
    )

    escaped_input = str(input_path).replace("'", "''")
    escaped_validated = str(validated_path).replace("'", "''")
    escaped_quarantine = str(quarantine_path).replace("'", "''")

    with duckdb.connect() as connection:
        connection.execute(
            f"""
            CREATE TEMP VIEW classified_trips AS
            SELECT
                *,
                TRY_CAST(tpep_pickup_datetime AS TIMESTAMP) AS parsed_pickup,
                TRY_CAST(tpep_dropoff_datetime AS TIMESTAMP) AS parsed_dropoff,
                CASE
                    WHEN tpep_pickup_datetime IS NULL
                    THEN 'MISSING_PICKUP_TIMESTAMP'
                    WHEN tpep_dropoff_datetime IS NULL
                    THEN 'MISSING_DROPOFF_TIMESTAMP'
                    WHEN parsed_pickup IS NULL OR NOT isfinite(parsed_pickup)
                    THEN 'INVALID_PICKUP_TIMESTAMP'
                    WHEN parsed_dropoff IS NULL OR NOT isfinite(parsed_dropoff)
                    THEN 'INVALID_DROPOFF_TIMESTAMP'
                    WHEN parsed_pickup < TIMESTAMP '{month_start}'
                      OR parsed_pickup >= TIMESTAMP '{next_month_start}'
                    THEN 'PICKUP_OUTSIDE_EXPECTED_MONTH'
                    WHEN parsed_dropoff < parsed_pickup
                    THEN 'DROPOFF_BEFORE_PICKUP'
                    WHEN parsed_dropoff = parsed_pickup
                    THEN 'ZERO_TRIP_DURATION'
                    WHEN parsed_dropoff > parsed_pickup + INTERVAL '24 hours'
                    THEN 'TRIP_DURATION_OVER_24_HOURS'
                END AS quarantine_reason
            FROM read_parquet('{escaped_input}')
            """
        )

        print("Writing quarantined records...")

        connection.execute(
            f"""
            COPY (
                SELECT * EXCLUDE (parsed_pickup, parsed_dropoff)
                FROM classified_trips
                WHERE quarantine_reason IS NOT NULL
            )
            TO '{escaped_quarantine}'
            (
                FORMAT PARQUET,
                COMPRESSION ZSTD
            )
            """
        )

        print("Writing validated records...")

        connection.execute(
            f"""
            COPY (
                SELECT
                    * EXCLUDE (parsed_pickup, parsed_dropoff, quarantine_reason)
                      REPLACE (
                        parsed_pickup AS tpep_pickup_datetime,
                        parsed_dropoff AS tpep_dropoff_datetime
                      ),

                    EPOCH(parsed_dropoff - parsed_pickup) / 60.0
                        AS trip_duration_minutes,

                    (
                        trip_distance = 0
                    ) AS warning_zero_distance,

                    (
                        trip_distance > 200
                    ) AS warning_distance_over_200_miles,

                    (
                        fare_amount < 0
                    ) AS warning_negative_fare,

                    (
                        total_amount < 0
                    ) AS warning_negative_total,

                    (
                        passenger_count = 0
                    ) AS warning_zero_passenger,

                    (
                        passenger_count > 8
                    ) AS warning_passenger_over_8,

                    (
                        trip_distance = 0
                        OR trip_distance > 200
                        OR fare_amount < 0
                        OR total_amount < 0
                        OR passenger_count = 0
                        OR passenger_count > 8
                    ) AS has_quality_warning

                FROM classified_trips
                WHERE quarantine_reason IS NULL
            )
            TO '{escaped_validated}'
            (
                FORMAT PARQUET,
                COMPRESSION ZSTD
            )
            """
        )

        source_rows, validated_rows, quarantine_rows, warning_rows = connection.execute(
            f"""
            SELECT
                (SELECT COUNT(*)
                 FROM read_parquet('{escaped_input}')) AS source_rows,

                (SELECT COUNT(*)
                 FROM read_parquet('{escaped_validated}')) AS validated_rows,

                (SELECT COUNT(*)
                 FROM read_parquet('{escaped_quarantine}')) AS quarantine_rows,

                (SELECT COUNT(*)
                 FROM read_parquet('{escaped_validated}')
                 WHERE has_quality_warning) AS warning_rows
            """
        ).fetchone()

    if source_rows != validated_rows + quarantine_rows:
        raise ValueError(
            f"Validation row counts do not reconcile for {year}-{month:02d}: "
            f"{source_rows:,} source rows, {validated_rows:,} validated, "
            f"{quarantine_rows:,} quarantined."
        )

    print("\n=== VALIDATION SUMMARY ===")
    print(f"Source rows:      {source_rows:,}")
    print(f"Validated rows:   {validated_rows:,}")
    print(f"Quarantined rows: {quarantine_rows:,}")
    print(f"Warning rows:     {warning_rows:,}")

    print(f"\nValidated:  {validated_path}")
    print(f"Quarantine: {quarantine_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate one NYC Yellow Taxi monthly dataset."
    )
    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    input_path = build_yellow_taxi_path(args.year, args.month)

    validate_month(
        input_path=input_path,
        year=args.year,
        month=args.month,
    )


if __name__ == "__main__":
    main()
