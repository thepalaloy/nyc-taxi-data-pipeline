from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path

from src.config import (
    DEFAULT_MONTH,
    DEFAULT_YEAR,
    build_yellow_taxi_path,
)
from src.ingestion.download import download_file
from src.metadata.database import (
    calculate_checksum,
    complete_run,
    fail_run,
    has_successful_run,
    start_run,
)
from src.transformation.partition import (
    build_paths as build_partition_paths,
    partition_month,
)
from src.transformation.transform import (
    build_paths as build_transform_paths,
    transform_month,
)
from src.validation.validate import validate_month


STAGE = "monthly_pipeline"


def run_pipeline(
    *,
    year: int,
    month: int,
    force: bool = False,
) -> None:
    """Run the monthly taxi pipeline end to end."""

    source_path = build_yellow_taxi_path(year, month)

    if not source_path.exists():
        from src.config import build_yellow_taxi_url

        url = build_yellow_taxi_url(year, month)
        download_file(url, source_path)

    checksum = calculate_checksum(source_path)

    if (
        not force
        and has_successful_run(
            stage=STAGE,
            source_path=source_path,
            partition_date=None,
            checksum=checksum,
        )
    ):
        print("This exact source file has already been processed successfully.")
        print("Skipping pipeline.")
        return

    run_id = start_run(
        stage=STAGE,
        source_path=source_path,
        partition_date=None,
        checksum=checksum,
    )

    try:
        print("\n[1/3] Validating data...")
        validate_month(
            input_path=source_path,
            year=year,
            month=month,
        )

        validated_path, transformed_path = build_transform_paths(
            year=year,
            month=month,
        )

        print("\n[2/3] Transforming data...")
        transform_month(
            input_path=validated_path,
            output_path=transformed_path,
            year=year,
            month=month,
        )

        transformed_input, curated_directory = build_partition_paths(
            year=year,
            month=month,
        )

        print("\n[3/3] Partitioning curated data...")
        partition_month(
            input_path=transformed_input,
            output_directory=curated_directory,
            year=year,
            month=month,
            overwrite=True,
        )

        import duckdb

        input_rows = duckdb.sql(
            f"""
            SELECT COUNT(*)
            FROM read_parquet('{source_path}')
            """
        ).fetchone()[0]

        output_rows = duckdb.sql(
            f"""
            SELECT COUNT(*)
            FROM read_parquet('{transformed_path}')
            """
        ).fetchone()[0]

        quarantine_path = (
            Path("data")
            / "quarantine"
            / "yellow_taxi"
            / f"yellow_tripdata_{year}-{month:02d}_quarantine.parquet"
        )

        quarantine_rows = duckdb.sql(
            f"""
            SELECT COUNT(*)
            FROM read_parquet('{quarantine_path}')
            """
        ).fetchone()[0]

        complete_run(
            run_id,
            input_rows=input_rows,
            output_rows=output_rows,
            quarantine_rows=quarantine_rows,
        )

        print("\nPipeline completed successfully.")

    except Exception as error:
        fail_run(run_id, str(error))
        print("\nPipeline failed.")
        raise


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run the monthly NYC Taxi pipeline."
    )

    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Reprocess even if the source checksum already succeeded.",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    started_at = datetime.now()

    run_pipeline(
        year=args.year,
        month=args.month,
        force=args.force,
    )

    elapsed = datetime.now() - started_at
    print(f"Elapsed time: {elapsed}")


if __name__ == "__main__":
    main()