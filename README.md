# NYC Taxi Data Engineering Pipeline

A production-style batch data pipeline that processes NYC taxi trip records, validates data quality, performs incremental transformations, and loads analytics-ready data into PostgreSQL.

## Project Status

Currently under development.

## Planned Architecture

```text
NYC Taxi Parquet Files
        ↓
Data Validation
        ↓
Transformation
        ↓
PostgreSQL
        ↓
Analytics Models
        ↓
Dashboard
```

## Planned Features

- Incremental batch processing
- Data quality validation
- Quarantine for invalid records
- PostgreSQL data warehouse
- Automated ETL scheduling
- Idempotent data loading
- SQL analytics models

## Tech Stack

- Python
- Pandas
- DuckDB
- Parquet
- PostgreSQL
- Docker
- Apache Airflow
- dbt