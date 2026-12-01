# NYC Taxi Data Pipeline

A monthly batch pipeline that turns NYC Yellow Taxi trip records into a PostgreSQL warehouse for analyzing trip demand, recorded fares, payment patterns, and pickup zones. The demonstrated May 2026 batch produced **4,038,727 warehouse facts** from **4,090,836 source records**.

## Architecture

```mermaid
flowchart LR
    TLC[NYC TLC monthly Parquet] --> Raw[Raw Parquet]
    subgraph Process[Airflow process_month]
        Raw --> Validate[DuckDB validation]
        Validate --> Quarantine[Quarantine Parquet with reasons]
        Validate --> Transform[DuckDB transformations]
        Transform --> Curated[Daily pickup-date Parquet partitions]
        Curated --> Metadata[(SQLite run metadata)]
    end
    Curated --> Load[Airflow load_warehouse]
    Zones[NYC TLC taxi zone lookup] --> DW[(PostgreSQL star schema)]
    Load --> DW
    DW --> SQL[SQL analytics]
```

**Stack** — Python, DuckDB, Parquet, SQLite, PostgreSQL 17, Psycopg, Apache Airflow 3.3.0, and Docker Compose.

## ETL and data quality

1. **Ingest** the selected month from the [NYC TLC trip data catalog](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). The downloader caches the Parquet file locally. SQLite records the source checksum, run status, and row counts.
2. **Validate** every row. Quarantine missing or invalid timestamps, pickups outside the requested month, drop-offs at or before pickup, and durations over 24 hours. Each quarantined row retains its raw values and one reason. The run fails if `source rows != validated rows + quarantined rows`.
3. **Transform and partition** accepted trips. Derive trip duration, pickup calendar attributes, speed, and tip percentage. Keep warning flags for values such as zero distance, unusually high passenger counts, and negative charges, which may include corrections. Write compressed Parquet by `pickup_date` and verify that the curated and transformed counts match.
4. **Load** date and trip records in one PostgreSQL transaction. The loader checks the selected month's fact count against the curated input and checks pickup dates, timestamp order, and source month before committing. A deterministic trip key and `ON CONFLICT DO NOTHING` protect an unchanged replay from inserting duplicates.

See the [data dictionary](docs/data_dictionary.md) for field definitions and validation rules.

## Warehouse schema

| Table | Grain and role |
| --- | --- |
| `warehouse.fact_trips` | One row per deterministic `trip_id`, with trip timestamps, distance, amounts, warning status, and source metadata |
| `warehouse.dim_date` | One row per pickup date, populated from curated data |
| `warehouse.dim_vendor` | One row per seeded TLC vendor code |
| `warehouse.dim_payment_type` | One row per seeded payment code |
| `warehouse.dim_location` | One row per TLC taxi zone, populated by the separate lookup loader |

The fact table enforces foreign keys for date, vendor, and payment type. Pickup and drop-off location IDs are available for joins to `dim_location`. See the [warehouse DDL](sql/init/002_create_warehouse_tables.sql).

## Airflow orchestration

The manually triggered `nyc_taxi_monthly_pipeline` DAG runs `process_month >> load_warehouse`. Both tasks read the same typed `year` and `month` run parameters. The trigger form defaults to May 2026 and accepts months 1–12. Run one month at a time through the DAG.

## Verified May 2026 results

| Measure | Rows |
| --- | ---: |
| Raw source | 4,090,836 |
| Quarantined | 52,109 |
| Validated and transformed | 4,038,727 |
| Curated across 31 daily partitions | 4,038,727 |
| PostgreSQL facts reported after replay | 4,038,727 |
| New inserts reported on replay | 0 |

The first four counts come from local Parquet metadata. The last two come from the recorded successful Airflow replay, which skipped processing for the unchanged source. These figures describe the existing May batch.

## Run locally

Use Python 3.13 and Docker with Compose v2. Run commands from the repository root on a fresh checkout. The synthetic tests can run before starting any services.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

### Start the warehouse

Copy `.env.example` to `.env` and set a local warehouse password. Create the external network and volume once if they do not already exist, then start PostgreSQL. The image applies `sql/init/` when the volume is first initialized.

```bash
docker network create nyc-taxi-network
docker volume create nyc-taxi-data-pipeline_postgres_data
docker compose up -d --wait
```

Export the local connection settings and load the taxi-zone dimension before running location analytics.

```bash
set -a
source .env
set +a
export POSTGRES_HOST=localhost
python -m src.ingestion.download_zone_lookup
python -m src.warehouse.load_dimensions
```

### Run with Airflow

For a fresh setup, create an ignored `airflow.env` from `.env`. In `airflow.env`, set `POSTGRES_HOST=nyc_taxi_postgres` and `POSTGRES_PORT=5432` for container-to-container access. Set `AIRFLOW__API_AUTH__JWT_SECRET` to a unique value generated with `openssl rand -hex 32` and set `_AIRFLOW_WWW_USER_PASSWORD` to a unique UI password. To enable encryption of Airflow connection secrets on a fresh deployment, set `FERNET_KEY` to the output of `python -c 'import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'`. Set `AIRFLOW_UID` to your host user ID on Linux. For an existing deployment, preserve its Fernet key and persisted volume when updating the configuration.

Run the Airflow Compose commands in a fresh shell so that the host-side connection variables exported above do not override `airflow.env`.

```bash
mkdir -p airflow/config
docker compose --env-file airflow.env -f airflow-compose.yaml build
docker compose --env-file airflow.env -f airflow-compose.yaml up airflow-init
docker compose --env-file airflow.env -f airflow-compose.yaml up -d
```

Open `http://localhost:8080`, sign in, and trigger `nyc_taxi_monthly_pipeline` with `year=2026` and `month=5`. A first full-month run downloads and processes millions of rows.

### CLI alternative

With PostgreSQL running and the host connection variables exported as above, run the same two stages directly.

```bash
python -m src.pipeline.run --year 2026 --month 5
python -m src.warehouse.load --year 2026 --month 5
```

## SQL analytics examples

- [Daily trips, recorded charges, and average trip value](sql/analytics/01_daily_revenue.sql)
- [Hourly demand](sql/analytics/02_hourly_demand.sql)
- [Pickup zone performance](sql/analytics/03_location_performance.sql)
- [Payment mix and recorded tips](sql/analytics/04_payment_analysis.sql)
- [Vendor performance](sql/analytics/05_vendor_performance.sql)
- [Top pickup zones by day](sql/analytics/06_zone_ranking.sql)

For example, run the daily query with `docker compose exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" < sql/analytics/01_daily_revenue.sql` after exporting `.env` as shown above. The [performance scripts](sql/performance/) include date-range and timestamp query plans and a datetime index definition.

## Screenshots

| View | Placeholder |
| --- | --- |
| Airflow DAG graph | Add a screenshot of a successful `process_month >> load_warehouse` run |
| Warehouse verification | Add the May fact count and zero-insert replay log |
| Analytics result | Add the daily revenue or hourly demand query output |

## Known limitations

- The DAG is manually triggered. TLC file availability and schema can vary by month. The transform expects the demonstrated schema, including the congestion-fee column introduced in 2025.
- The warehouse loader is insert-only. Corrected source files may require a deliberate refresh strategy, and matching counts alone cannot prove trip-level equality. The checksum skip also assumes the curated files from the prior run are intact.
- PostgreSQL loads use per-file `executemany`, so a full replay still reads and attempts to insert every curated trip. Parquet publication replaces the month’s files in place. Avoid concurrent CLI runs for the same month.
- The Compose stack is for local demonstration. Automated tests use small synthetic fixtures and avoid the populated warehouse.
