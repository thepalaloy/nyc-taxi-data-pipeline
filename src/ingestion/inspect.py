from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from src.config import (
    DEFAULT_MONTH,
    DEFAULT_YEAR,
    build_yellow_taxi_path,
)


def inspect_parquet(file_path: Path) -> None:
    """Inspect schema, row count, samples, and date range."""

    if not file_path.exists():
        raise FileNotFoundError(
            f"File not found: {file_path}\n"
            "Run the download command first."
        )

    escaped_path = str(file_path).replace("'", "''")

    with duckdb.connect() as connection:
        print("\n=== FILE ===")
        print(file_path)

        print("\n=== SCHEMA ===")
        schema = connection.execute(
            f"""
            DESCRIBE
            SELECT *
            FROM read_parquet('{escaped_path}')
            """
        ).fetchdf()

        print(schema.to_string(index=False))

        print("\n=== ROW COUNT ===")
        row_count = connection.execute(
            f"""
            SELECT COUNT(*)
            FROM read_parquet('{escaped_path}')
            """
        ).fetchone()[0]

        print(f"{row_count:,} rows")

        print("\n=== SAMPLE ROWS ===")
        sample = connection.execute(
            f"""
            SELECT *
            FROM read_parquet('{escaped_path}')
            LIMIT 5
            """
        ).fetchdf()

        print(sample.to_string(index=False))

        print("\n=== PICKUP DATE RANGE ===")
        date_range = connection.execute(
            f"""
            SELECT
                MIN(tpep_pickup_datetime) AS minimum_pickup,
                MAX(tpep_pickup_datetime) AS maximum_pickup
            FROM read_parquet('{escaped_path}')
            """
        ).fetchdf()

        print(date_range.to_string(index=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Inspect one NYC Yellow Taxi Parquet file."
    )
    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    file_path = build_yellow_taxi_path(args.year, args.month)
    inspect_parquet(file_path)


if __name__ == "__main__":
    main()