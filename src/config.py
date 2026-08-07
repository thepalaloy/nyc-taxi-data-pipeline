from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
QUARANTINE_DATA_DIR = DATA_DIR / "quarantine"
LOG_DIR = PROJECT_ROOT / "logs"


def create_directories() -> None:
    """Create required project directories if they do not exist."""

    directories = [
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        QUARANTINE_DATA_DIR,
        LOG_DIR,
    ]

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)