from __future__ import annotations

import hashlib
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

from src.config import PIPELINE_DATABASE_PATH


CREATE_PIPELINE_RUNS_TABLE = """
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,

    stage TEXT NOT NULL,
    source_path TEXT NOT NULL,
    partition_date TEXT,
    checksum TEXT,

    status TEXT NOT NULL
        CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),

    input_rows INTEGER,
    output_rows INTEGER,
    quarantine_rows INTEGER,

    started_at TEXT NOT NULL,
    completed_at TEXT,
    error_message TEXT,

    UNIQUE (
        stage,
        source_path,
        partition_date,
        checksum
    )
);
"""


def connect_database(
    database_path: Path = PIPELINE_DATABASE_PATH,
) -> sqlite3.Connection:
    """Open the local pipeline metadata database."""

    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row

    return connection


def initialize_database(
    database_path: Path = PIPELINE_DATABASE_PATH,
) -> None:
    """Create metadata tables if they do not already exist."""

    with connect_database(database_path) as connection:
        connection.execute(CREATE_PIPELINE_RUNS_TABLE)
        connection.commit()


def calculate_checksum(
    file_path: Path,
    chunk_size: int = 1024 * 1024,
) -> str:
    """Calculate a SHA-256 checksum without loading the whole file into RAM."""

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    digest = hashlib.sha256()

    with file_path.open("rb") as file:
        while chunk := file.read(chunk_size):
            digest.update(chunk)

    return digest.hexdigest()


def has_successful_run(
    *,
    stage: str,
    source_path: Path,
    partition_date: Optional[date],
    checksum: str,
) -> bool:
    """Return True when this exact input has already completed successfully."""

    initialize_database()

    partition_value = (
        partition_date.isoformat()
        if partition_date is not None
        else None
    )

    with connect_database() as connection:
        row = connection.execute(
            """
            SELECT 1
            FROM pipeline_runs
            WHERE stage = ?
              AND source_path = ?
              AND partition_date IS ?
              AND checksum = ?
              AND status = 'SUCCESS'
            LIMIT 1
            """,
            (
                stage,
                str(source_path),
                partition_value,
                checksum,
            ),
        ).fetchone()

    return row is not None


def start_run(
    *,
    stage: str,
    source_path: Path,
    partition_date: Optional[date],
    checksum: str,
) -> int:
    """Create or reset a pipeline run and return its run ID."""

    initialize_database()

    partition_value = (
        partition_date.isoformat()
        if partition_date is not None
        else None
    )

    started_at = datetime.now(timezone.utc).isoformat()

    with connect_database() as connection:
        connection.execute(
            """
            INSERT INTO pipeline_runs (
                stage,
                source_path,
                partition_date,
                checksum,
                status,
                started_at
            )
            VALUES (?, ?, ?, ?, 'RUNNING', ?)

            ON CONFLICT (
                stage,
                source_path,
                partition_date,
                checksum
            )
            DO UPDATE SET
                status = 'RUNNING',
                input_rows = NULL,
                output_rows = NULL,
                quarantine_rows = NULL,
                started_at = excluded.started_at,
                completed_at = NULL,
                error_message = NULL
            """,
            (
                stage,
                str(source_path),
                partition_value,
                checksum,
                started_at,
            ),
        )

        row = connection.execute(
            """
            SELECT run_id
            FROM pipeline_runs
            WHERE stage = ?
              AND source_path = ?
              AND partition_date IS ?
              AND checksum = ?
            """,
            (
                stage,
                str(source_path),
                partition_value,
                checksum,
            ),
        ).fetchone()

        connection.commit()

    if row is None:
        raise RuntimeError("Unable to create pipeline run.")

    return int(row["run_id"])


def complete_run(
    run_id: int,
    *,
    input_rows: int,
    output_rows: int,
    quarantine_rows: int = 0,
) -> None:
    """Mark one pipeline run as successful."""

    completed_at = datetime.now(timezone.utc).isoformat()

    with connect_database() as connection:
        connection.execute(
            """
            UPDATE pipeline_runs
            SET
                status = 'SUCCESS',
                input_rows = ?,
                output_rows = ?,
                quarantine_rows = ?,
                completed_at = ?,
                error_message = NULL
            WHERE run_id = ?
            """,
            (
                input_rows,
                output_rows,
                quarantine_rows,
                completed_at,
                run_id,
            ),
        )
        connection.commit()


def fail_run(
    run_id: int,
    error_message: str,
) -> None:
    """Mark one pipeline run as failed."""

    completed_at = datetime.now(timezone.utc).isoformat()

    with connect_database() as connection:
        connection.execute(
            """
            UPDATE pipeline_runs
            SET
                status = 'FAILED',
                completed_at = ?,
                error_message = ?
            WHERE run_id = ?
            """,
            (
                completed_at,
                error_message,
                run_id,
            ),
        )
        connection.commit()