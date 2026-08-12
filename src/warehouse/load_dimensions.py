from __future__ import annotations

import csv

from src.config import TAXI_ZONE_LOOKUP_PATH
from src.warehouse.database import get_connection


def load_location_dimension() -> None:
    if not TAXI_ZONE_LOOKUP_PATH.exists():
        raise FileNotFoundError(
            f"Taxi zone lookup not found: {TAXI_ZONE_LOOKUP_PATH}"
        )

    rows = []

    with TAXI_ZONE_LOOKUP_PATH.open(
        newline="",
        encoding="utf-8",
    ) as file:
        reader = csv.DictReader(file)

        for row in reader:
            rows.append(
                (
                    int(row["LocationID"]),
                    row["Borough"],
                    row["Zone"],
                    row["service_zone"],
                )
            )

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO warehouse.dim_location (
                    location_id,
                    borough,
                    zone,
                    service_zone
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (location_id)
                DO UPDATE SET
                    borough = EXCLUDED.borough,
                    zone = EXCLUDED.zone,
                    service_zone = EXCLUDED.service_zone
                """,
                rows,
            )

        connection.commit()

    print(f"Loaded {len(rows):,} taxi zones.")


def main() -> None:
    load_location_dimension()


if __name__ == "__main__":
    main()