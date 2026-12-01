from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import duckdb

from src.config import (
    CURATED_DATA_DIR,
    DEFAULT_MONTH,
    DEFAULT_YEAR,
    PROCESSED_DATA_DIR,
)


def build_paths(year: int, month: int) -> tuple[Path, Path]:
    """Build transformed input path and curated output directory."""

    filename_prefix = f"yellow_tripdata_{year}-{month:02d}"

    transformed_path = (
        PROCESSED_DATA_DIR
        / "yellow_taxi"
        / "transformed"
        / f"{filename_prefix}_transformed.parquet"
    )

    curated_directory = CURATED_DATA_DIR / "yellow_taxi"

    return transformed_path, curated_directory


def partition_month(
    input_path: Path,
    output_directory: Path,
    *,
    year: int,
    month: int,
    overwrite: bool = False,
) -> None:
    """Write one Parquet file per pickup date."""

    if not input_path.exists():
        raise FileNotFoundError(
            f"Transformed input not found: {input_path}\n"
            "Run src.transformation.transform first."
        )

    output_directory.mkdir(parents=True, exist_ok=True)

    month_prefix = f"{year}-{month:02d}"

    if overwrite:
        for existing_directory in output_directory.glob(
            f"pickup_date={month_prefix}-*"
        ):
            if existing_directory.is_dir():
                shutil.rmtree(existing_directory)

    escaped_input = str(input_path).replace("'", "''")
    escaped_output = str(output_directory).replace("'", "''")

    with duckdb.connect() as connection:
        print("Writing daily Parquet partitions...")

        connection.execute(
            f"""
            COPY (
                SELECT *
                FROM read_parquet('{escaped_input}')
                ORDER BY pickup_datetime
            )
            TO '{escaped_output}'
            (
                FORMAT PARQUET,
                PARTITION_BY (pickup_date),
                COMPRESSION ZSTD,
                OVERWRITE_OR_IGNORE
            )
            """
        )

        source_count = connection.execute(
            f"""
            SELECT COUNT(*)
            FROM read_parquet('{escaped_input}')
            """
        ).fetchone()[0]

        curated_glob = (
            str(output_directory / "pickup_date=*" / "*.parquet")
            .replace("'", "''")
        )

        partitioned_count = connection.execute(
            f"""
            SELECT COUNT(*)
            FROM read_parquet('{curated_glob}', hive_partitioning = true)
            WHERE pickup_date >= DATE '{year}-{month:02d}-01'
              AND pickup_date < DATE_TRUNC(
                    'month',
                    DATE '{year}-{month:02d}-01'
                  ) + INTERVAL 1 MONTH
            """
        ).fetchone()[0]

        partition_count = connection.execute(
            f"""
            SELECT COUNT(DISTINCT pickup_date)
            FROM read_parquet('{curated_glob}', hive_partitioning = true)
            WHERE pickup_date >= DATE '{year}-{month:02d}-01'
              AND pickup_date < DATE_TRUNC(
                    'month',
                    DATE '{year}-{month:02d}-01'
                  ) + INTERVAL 1 MONTH
            """
        ).fetchone()[0]

        daily_summary = connection.execute(
            f"""
            SELECT
                pickup_date,
                COUNT(*) AS row_count
            FROM read_parquet(
                '{curated_glob}',
                hive_partitioning = true
            )
            WHERE pickup_date >= DATE '{year}-{month:02d}-01'
              AND pickup_date < DATE_TRUNC(
                    'month',
                    DATE '{year}-{month:02d}-01'
                  ) + INTERVAL 1 MONTH
            GROUP BY pickup_date
            ORDER BY pickup_date
            """
        ).fetchdf()

    if source_count != partitioned_count:
        raise ValueError(
            f"Partition row counts do not reconcile for {year}-{month:02d}: "
            f"{source_count:,} transformed rows and {partitioned_count:,} curated rows."
        )

    print("\n=== PARTITION SUMMARY ===")
    print(f"Source rows:      {source_count:,}")
    print(f"Partitioned rows: {partitioned_count:,}")
    print(f"Daily partitions: {partition_count}")

    print("\n=== DAILY ROW COUNTS ===")
    print(daily_summary.to_string(index=False))

    print(f"\nCurated directory: {output_directory}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Partition transformed Yellow Taxi data by pickup date."
    )

    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Delete existing partitions for the requested month first.",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    input_path, output_directory = build_paths(
        year=args.year,
        month=args.month,
    )

    partition_month(
        input_path=input_path,
        output_directory=output_directory,
        year=args.year,
        month=args.month,
        overwrite=args.overwrite,
    )


if __name__ == "__main__":
    main()
