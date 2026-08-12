from __future__ import annotations

import os

import psycopg
from psycopg import Connection


def get_connection() -> Connection:
    """Create a PostgreSQL connection from environment variables."""

    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "taxi_warehouse"),
        user=os.getenv("POSTGRES_USER", "taxi_user"),
        password=os.getenv("POSTGRES_PASSWORD", "change_me"),
    )