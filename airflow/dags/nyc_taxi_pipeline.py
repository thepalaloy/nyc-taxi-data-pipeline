
from datetime import datetime

from airflow.sdk import dag, task

from src.pipeline.run import run_pipeline
from src.warehouse.load import load_month


@dag(
    dag_id="nyc_taxi_monthly_pipeline",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
)
def nyc_taxi_pipeline():

    @task
    def process_month():
        run_pipeline(
            year=2026,
            month=5,
            force=False,
        )

    @task
    def load_warehouse():
        load_month(
            year=2026,
            month=5,
        )

    process_month() >> load_warehouse()


nyc_taxi_pipeline()
