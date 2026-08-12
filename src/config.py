from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
CURATED_DATA_DIR = DATA_DIR / "curated"
QUARANTINE_DATA_DIR = DATA_DIR / "quarantine"
LOG_DIR = PROJECT_ROOT / "logs"
METADATA_DATA_DIR = DATA_DIR / "metadata"
PIPELINE_DATABASE_PATH = METADATA_DATA_DIR / "pipeline.db"
TAXI_ZONE_LOOKUP_PATH = RAW_DATA_DIR / "taxi_zone_lookup.csv"

YELLOW_TAXI_RAW_DIR = RAW_DATA_DIR / "yellow_taxi"

TLC_BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
TAXI_ZONE_LOOKUP_URL = (
    "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
)

DEFAULT_YEAR = 2026
DEFAULT_MONTH = 5

def create_directories() -> None:
    """Create required project directories if they do not exist."""

    directories = [
        RAW_DATA_DIR,
        YELLOW_TAXI_RAW_DIR,
        PROCESSED_DATA_DIR,
        CURATED_DATA_DIR,
        QUARANTINE_DATA_DIR,
        METADATA_DATA_DIR,
        LOG_DIR,
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)


def build_yellow_taxi_url(year: int, month: int) -> str:
    """Build the official NYC TLC Yellow Taxi Parquet URL."""

    filename = f"yellow_tripdata_{year}-{month:02d}.parquet"
    return f"{TLC_BASE_URL}/{filename}"


def build_yellow_taxi_path(year: int, month: int) -> Path:
    """Build the local raw-data path for a Yellow Taxi monthly file."""

    filename = f"yellow_tripdata_{year}-{month:02d}.parquet"
    return YELLOW_TAXI_RAW_DIR / filename