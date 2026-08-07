from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from src.config import (
    DEFAULT_MONTH,
    DEFAULT_YEAR,
    PROCESSED_DATA_DIR,
)


def build_paths(year: int, month: int) -> tuple[Path, Path]:
    """Build input and output paths for one monthly transformation."""

    filename_prefix = f"yellow_tripdata_{year}-{month:02d}"

    validated_path = (
        PROCESSED_DATA_DIR
        / "yellow_taxi"
        / f"{filename_prefix}_validated.parquet"
    )

    transformed_path = (
        PROCESSED_DATA_DIR
        / "yellow_taxi"
        / "transformed"
        / f"{filename_prefix}_transformed.parquet"
    )

    return validated_path, transformed_path


def transform_month(
    input_path: Path,
    output_path: Path,
    *,
    year: int,
    month: int,
) -> None:
    """Transform validated taxi records into analytics-ready data."""

    if not input_path.exists():
        raise FileNotFoundError(
            f"Validated input file not found: {input_path}\n"
            "Run src.validate_data first."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)

    escaped_input = str(input_path).replace("'", "''")
    escaped_output = str(output_path).replace("'", "''")
    source_filename = input_path.name.replace("'", "''")

    with duckdb.connect() as connection:
        print("Transforming validated records...")

        connection.execute(
            f"""
            COPY (
                SELECT
                    -- Deterministic identifier for idempotent loading.
                    MD5(
                        CONCAT_WS(
                            '|',
                            COALESCE(CAST(VendorID AS VARCHAR), ''),
                            COALESCE(
                                CAST(tpep_pickup_datetime AS VARCHAR),
                                ''
                            ),
                            COALESCE(
                                CAST(tpep_dropoff_datetime AS VARCHAR),
                                ''
                            ),
                            COALESCE(CAST(PULocationID AS VARCHAR), ''),
                            COALESCE(CAST(DOLocationID AS VARCHAR), ''),
                            COALESCE(CAST(trip_distance AS VARCHAR), ''),
                            COALESCE(CAST(fare_amount AS VARCHAR), ''),
                            COALESCE(CAST(total_amount AS VARCHAR), '')
                        )
                    ) AS trip_id,

                    VendorID AS vendor_id,
                    tpep_pickup_datetime AS pickup_datetime,
                    tpep_dropoff_datetime AS dropoff_datetime,

                    CAST(tpep_pickup_datetime AS DATE) AS pickup_date,
                    EXTRACT(
                        HOUR FROM tpep_pickup_datetime
                    )::INTEGER AS pickup_hour,

                    DAYNAME(
                        tpep_pickup_datetime
                    ) AS pickup_day_name,

                    EXTRACT(
                        ISODOW FROM tpep_pickup_datetime
                    )::INTEGER AS pickup_day_of_week,

                    (
                        EXTRACT(
                            ISODOW FROM tpep_pickup_datetime
                        ) IN (6, 7)
                    ) AS is_weekend,

                    passenger_count,
                    trip_distance,

                    trip_duration_minutes,

                    CASE
                        WHEN trip_duration_minutes > 0
                             AND trip_distance >= 0
                        THEN
                            trip_distance
                            / (trip_duration_minutes / 60.0)
                        ELSE NULL
                    END AS average_speed_mph,

                    RatecodeID AS rate_code_id,
                    store_and_fwd_flag,
                    PULocationID AS pickup_location_id,
                    DOLocationID AS dropoff_location_id,
                    payment_type,

                    fare_amount,
                    extra,
                    mta_tax,
                    tip_amount,
                    tolls_amount,
                    improvement_surcharge,
                    congestion_surcharge,
                    Airport_fee AS airport_fee,
                    cbd_congestion_fee,
                    total_amount,

                    CASE
                        WHEN fare_amount > 0
                        THEN tip_amount / fare_amount * 100
                        ELSE NULL
                    END AS tip_percentage,

                    (
                        RatecodeID = 2
                        OR COALESCE(Airport_fee, 0) > 0
                    ) AS is_airport_trip,

                    -- Retained for analytics; negative values may represent
                    -- corrections, disputes, or reversals.
                    total_amount AS gross_revenue,

                    warning_zero_distance,
                    warning_distance_over_200_miles,
                    warning_negative_fare,
                    warning_negative_total,
                    warning_zero_passenger,
                    warning_passenger_over_8,
                    has_quality_warning,

                    '{source_filename}' AS source_file,
                    {year}::INTEGER AS source_year,
                    {month}::INTEGER AS source_month

                FROM read_parquet('{escaped_input}')
            )
            TO '{escaped_output}'
            (
                FORMAT PARQUET,
                COMPRESSION ZSTD
            )
            """
        )

        summary = connection.execute(
            f"""
            SELECT
                COUNT(*) AS transformed_rows,

                COUNT(DISTINCT trip_id) AS distinct_trip_ids,

                COUNT(*) FILTER (
                    WHERE trip_id IS NULL
                ) AS null_trip_ids,

                COUNT(*) FILTER (
                    WHERE average_speed_mph > 150
                ) AS speed_over_150_mph,

                COUNT(*) FILTER (
                    WHERE tip_percentage > 100
                ) AS tip_over_100_percent,

                MIN(pickup_date) AS minimum_pickup_date,
                MAX(pickup_date) AS maximum_pickup_date

            FROM read_parquet('{escaped_output}')
            """
        ).fetchdf()

    print("\n=== TRANSFORMATION SUMMARY ===")
    print(summary.to_string(index=False))
    print(f"\nTransformed file: {output_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Transform validated Yellow Taxi records."
    )

    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    input_path, output_path = build_paths(
        year=args.year,
        month=args.month,
    )

    transform_month(
        input_path=input_path,
        output_path=output_path,
        year=args.year,
        month=args.month,
    )


if __name__ == "__main__":
    main()