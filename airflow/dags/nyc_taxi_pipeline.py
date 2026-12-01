from datetime import datetime, timezone

from airflow.sdk import Param, dag, get_current_context, task

from src.config import DEFAULT_MONTH, DEFAULT_YEAR
from src.pipeline.run import run_pipeline
from src.warehouse.load import load_month


@dag(
    dag_id="nyc_taxi_monthly_pipeline",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    params={
        "year": Param(DEFAULT_YEAR, type="integer", minimum=2009, maximum=9998),
        "month": Param(DEFAULT_MONTH, type="integer", minimum=1, maximum=12),
    },
)
def nyc_taxi_pipeline():

    @task
    def process_month():
        params = get_current_context()["params"]
        run_pipeline(
            year=int(params["year"]),
            month=int(params["month"]),
            force=False,
        )

    @task
    def load_warehouse():
        params = get_current_context()["params"]
        load_month(
            year=int(params["year"]),
            month=int(params["month"]),
        )

    process_month() >> load_warehouse()


nyc_taxi_pipeline()
