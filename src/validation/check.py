from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from src.config import (
    DEFAULT_MONTH,
    DEFAULT_YEAR,
    PROCESSED_DATA_DIR,
    QUARANTINE_DATA_DIR,
)


def build_output_paths(year: int, month: int) -> tuple[Path, Path]:
    """Build validated and quarantine file paths."""

    filename_prefix = f"yellow_tripdata_{year}-{month:02d}"

    validated_path = (
        PROCESSED_DATA_DIR
        / "yellow_taxi"
        / f"{filename_prefix}_validated.parquet"
    )

    quarantine_path = (
        QUARANTINE_DATA_DIR
        / "yellow_taxi"
        / f"{filename_prefix}_quarantine.parquet"
    )

    return validated_path, quarantine_path


def check_validation_outputs(
    validated_path: Path,
    quarantine_path: Path,
) -> None:
    """Inspect validation output counts and example records."""

    if not validated_path.exists():
        raise FileNotFoundError(f"Validated file not found: {validated_path}")

    if not quarantine_path.exists():
        raise FileNotFoundError(f"Quarantine file not found: {quarantine_path}")

    escaped_validated = str(validated_path).replace("'", "''")
    escaped_quarantine = str(quarantine_path).replace("'", "''")

    with duckdb.connect() as connection:
        print("\n=== QUARANTINE REASONS ===")

        quarantine_reasons = connection.execute(
            f"""
            SELECT
                quarantine_reason,
                COUNT(*) AS row_count
            FROM read_parquet('{escaped_quarantine}')
            GROUP BY quarantine_reason
            ORDER BY row_count DESC
            """
        ).fetchdf()

        print(quarantine_reasons.to_string(index=False))

        print("\n=== WARNING COUNTS ===")

        warning_counts = connection.execute(
            f"""
            SELECT
                COUNT(*) FILTER (
                    WHERE warning_zero_distance
                ) AS zero_distance,

                COUNT(*) FILTER (
                    WHERE warning_distance_over_200_miles
                ) AS distance_over_200_miles,

                COUNT(*) FILTER (
                    WHERE warning_negative_fare
                ) AS negative_fare,

                COUNT(*) FILTER (
                    WHERE warning_negative_total
                ) AS negative_total,

                COUNT(*) FILTER (
                    WHERE warning_zero_passenger
                ) AS zero_passenger,

                COUNT(*) FILTER (
                    WHERE warning_passenger_over_8
                ) AS passenger_over_8,

                COUNT(*) FILTER (
                    WHERE has_quality_warning
                ) AS rows_with_any_warning

            FROM read_parquet('{escaped_validated}')
            """
        ).fetchdf()

        print(warning_counts.to_string(index=False))

        print("\n=== QUARANTINE SAMPLE ===")

        quarantine_sample = connection.execute(
            f"""
            SELECT
                tpep_pickup_datetime,
                tpep_dropoff_datetime,
                trip_distance,
                fare_amount,
                total_amount,
                quarantine_reason
            FROM read_parquet('{escaped_quarantine}')
            ORDER BY quarantine_reason
            LIMIT 10
            """
        ).fetchdf()

        print(quarantine_sample.to_string(index=False))

        print("\n=== VALIDATED WARNING SAMPLE ===")

        warning_sample = connection.execute(
            f"""
            SELECT
                tpep_pickup_datetime,
                tpep_dropoff_datetime,
                passenger_count,
                trip_distance,
                fare_amount,
                total_amount,
                warning_zero_distance,
                warning_distance_over_200_miles,
                warning_negative_fare,
                warning_negative_total,
                warning_zero_passenger,
                warning_passenger_over_8
            FROM read_parquet('{escaped_validated}')
            WHERE has_quality_warning
            LIMIT 10
            """
        ).fetchdf()

        print(warning_sample.to_string(index=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect validated and quarantined taxi records."
    )

    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    validated_path, quarantine_path = build_output_paths(
        year=args.year,
        month=args.month,
    )

    check_validation_outputs(
        validated_path=validated_path,
        quarantine_path=quarantine_path,
    )


if __name__ == "__main__":
    main()