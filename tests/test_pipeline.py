import io
import sqlite3
from contextlib import ExitStack, closing, contextmanager, nullcontext, redirect_stdout
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from src.metadata import database as metadata
from src.pipeline import run
from src.transformation import partition, transform
from src.validation import validate
from src.warehouse import load


class WarehouseTestConnection:
    """Run the loader's SQL on a disposable DuckDB database."""

    def __init__(self, database):
        self.database = database

    def cursor(self):
        return nullcontext(self)

    def execute(self, sql, params=()):
        return self.database.execute(sql.replace("%s", "?"), params)

    def executemany(self, sql, rows):
        return self.database.executemany(sql.replace("%s", "?"), rows)

    def fetchone(self):
        return self.database.fetchone()

    def commit(self):
        self.database.commit()


class PipelineTests(TestCase):
    def setUp(self):
        cleanup = self.enterContext(ExitStack())
        root = Path(cleanup.enter_context(TemporaryDirectory()))
        self.raw = root / "yellow_tripdata_2026-05.parquet"
        curated = root / "curated"
        self.curated = curated / "yellow_taxi"
        self.metadata_db = root / "pipeline.db"
        processed = root / "processed"
        quarantine = root / "quarantine"
        self.validated = processed / "yellow_taxi/yellow_tripdata_2026-05_validated.parquet"
        self.quarantined = quarantine / "yellow_taxi/yellow_tripdata_2026-05_quarantine.parquet"
        self.output = cleanup.enter_context(redirect_stdout(io.StringIO()))

        for module, name, value in [
            (run, "build_yellow_taxi_path", lambda year, month: self.raw),
            (run, "QUARANTINE_DATA_DIR", quarantine),
            (validate, "PROCESSED_DATA_DIR", processed),
            (validate, "QUARANTINE_DATA_DIR", quarantine),
            (transform, "PROCESSED_DATA_DIR", processed),
            (partition, "PROCESSED_DATA_DIR", processed),
            (partition, "CURATED_DATA_DIR", curated),
            (load, "CURATED_DATA_DIR", curated),
        ]:
            cleanup.enter_context(patch.object(module, name, value))

        connect = metadata.connect_database
        cleanup.enter_context(
            patch.object(metadata, "connect_database", lambda *_: connect(self.metadata_db))
        )

        pickup = "2026-05-01 12:00:00"
        dropoff = "2026-05-01 12:15:00"
        trip = {
            "VendorID": 2,
            "passenger_count": 1,
            "trip_distance": 3.0,
            "RatecodeID": 1,
            "store_and_fwd_flag": "N",
            "PULocationID": 10,
            "DOLocationID": 20,
            "payment_type": 1,
            "fare_amount": 10.0,
            "extra": 0.0,
            "mta_tax": 0.5,
            "tip_amount": 1.0,
            "tolls_amount": 0.0,
            "improvement_surcharge": 1.0,
            "congestion_surcharge": 2.5,
            "Airport_fee": 0.0,
            "cbd_congestion_fee": 0.75,
            "total_amount": 15.75,
        }
        cases = [
            ("valid", pickup, dropoff),
            ("exactly_24_hours", pickup, "2026-05-02 12:00:00"),
            ("missing_pickup", None, dropoff),
            ("missing_dropoff", pickup, None),
            ("invalid_pickup", "unparseable", dropoff),
            ("invalid_dropoff", pickup, "infinity"),
            ("outside_month", "2026-06-01 12:00:00", "2026-06-01 12:15:00"),
            ("negative_duration", dropoff, pickup),
            ("zero_duration", pickup, pickup),
            ("over_24_hours", pickup, "2026-05-02 12:00:01"),
        ]
        pq.write_table(
            pa.Table.from_pylist(
                [
                    {
                        **trip,
                        "test_case": name,
                        "tpep_pickup_datetime": start,
                        "tpep_dropoff_datetime": end,
                    }
                    for name, start, end in cases
                ]
            ),
            self.raw,
        )

    def open_test_warehouse(self):
        database = self.enterContext(duckdb.connect())
        scripts = Path(__file__).resolve().parents[1] / "sql/init"
        for script in sorted(scripts.glob("*.sql")):
            database.execute(script.read_text())

        @contextmanager
        def connect():
            database.begin()
            try:
                yield WarehouseTestConnection(database)
            except Exception:
                database.rollback()
                raise

        self.enterContext(patch.object(load, "get_connection", connect))
        return database

    def test_validation_classifies_and_reconciles_every_row(self):
        validate.validate_month(self.raw, 2026, 5)

        valid = pq.read_table(self.validated).to_pylist()
        quarantined = pq.read_table(self.quarantined).to_pylist()
        self.assertEqual(
            {row["test_case"]: row["trip_duration_minutes"] for row in valid},
            {"valid": 15.0, "exactly_24_hours": 1440.0},
        )
        self.assertEqual(
            {row["test_case"]: row["quarantine_reason"] for row in quarantined},
            {
                "missing_pickup": "MISSING_PICKUP_TIMESTAMP",
                "missing_dropoff": "MISSING_DROPOFF_TIMESTAMP",
                "invalid_pickup": "INVALID_PICKUP_TIMESTAMP",
                "invalid_dropoff": "INVALID_DROPOFF_TIMESTAMP",
                "outside_month": "PICKUP_OUTSIDE_EXPECTED_MONTH",
                "negative_duration": "DROPOFF_BEFORE_PICKUP",
                "zero_duration": "ZERO_TRIP_DURATION",
                "over_24_hours": "TRIP_DURATION_OVER_24_HOURS",
            },
        )
        self.assertEqual(pq.ParquetFile(self.raw).metadata.num_rows, len(valid) + len(quarantined))

    def test_unchanged_source_skips_etl_replay(self):
        run.run_pipeline(year=2026, month=5)
        files = list(self.curated.glob("pickup_date=*/*.parquet"))
        self.assertEqual(len(files), 1)
        self.assertEqual(pq.ParquetFile(files[0]).metadata.num_rows, 2)
        with patch.object(run, "validate_month") as validation:
            run.run_pipeline(year=2026, month=5)
        validation.assert_not_called()

    def test_repeated_etl_attempt_records_its_own_status(self):
        identity = {
            "stage": run.STAGE,
            "source_path": self.raw,
            "partition_date": None,
            "checksum": "synthetic-checksum",
        }
        first = metadata.start_run(**identity)
        metadata.fail_run(first, "synthetic failure")
        second = metadata.start_run(**identity)
        metadata.complete_run(second, input_rows=10, output_rows=2, quarantine_rows=8)

        self.assertNotEqual(first, second)
        with closing(sqlite3.connect(self.metadata_db)) as db:
            rows = db.execute("SELECT run_id, status FROM pipeline_runs ORDER BY run_id").fetchall()
        self.assertEqual(rows, [(first, "FAILED"), (second, "SUCCESS")])

    def test_warehouse_replay_preserves_facts(self):
        run.run_pipeline(year=2026, month=5)
        db = self.open_test_warehouse()

        load.load_month(2026, 5)
        first = db.execute("SELECT trip_id FROM warehouse.fact_trips ORDER BY trip_id").fetchall()
        load.load_month(2026, 5)
        second = db.execute("SELECT trip_id FROM warehouse.fact_trips ORDER BY trip_id").fetchall()

        self.assertEqual(len(first), 2)
        self.assertEqual(first, second)
        self.assertIn("Inserted rows: 0", self.output.getvalue())

    def test_warehouse_rolls_back_when_counts_disagree(self):
        run.run_pipeline(year=2026, month=5)
        existing = next(self.curated.glob("pickup_date=*/*.parquet"))
        copyfile(existing, existing.with_name("duplicate.parquet"))
        db = self.open_test_warehouse()

        with self.assertRaisesRegex(ValueError, "4 curated rows and 2 warehouse facts"):
            load.load_month(2026, 5)

        self.assertEqual(db.execute("SELECT COUNT(*) FROM warehouse.fact_trips").fetchone(), (0,))
        self.assertEqual(db.execute("SELECT COUNT(*) FROM warehouse.dim_date").fetchone(), (0,))

    def test_warehouse_rolls_back_when_source_month_is_wrong(self):
        run.run_pipeline(year=2026, month=5)
        path = next(self.curated.glob("pickup_date=*/*.parquet"))
        table = pq.ParquetFile(path).read()
        index = table.schema.get_field_index("source_month")
        wrong_months = pa.array([6] * table.num_rows, type=table.schema.field(index).type)
        pq.write_table(table.set_column(index, "source_month", wrong_months), path)
        db = self.open_test_warehouse()

        with self.assertRaisesRegex(ValueError, "2 facts have invalid trip or source fields"):
            load.load_month(2026, 5)

        self.assertEqual(db.execute("SELECT COUNT(*) FROM warehouse.fact_trips").fetchone(), (0,))
