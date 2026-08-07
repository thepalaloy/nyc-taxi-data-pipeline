from src.config import (
    PROCESSED_DATA_DIR,
    PROJECT_ROOT,
    QUARANTINE_DATA_DIR,
    RAW_DATA_DIR,
    create_directories,
)


def main() -> None:
    """Initialize and display the project directories."""

    create_directories()

    print("NYC Taxi Data Pipeline")
    print(f"Project root: {PROJECT_ROOT}")
    print(f"Raw data: {RAW_DATA_DIR}")
    print(f"Processed data: {PROCESSED_DATA_DIR}")
    print(f"Quarantine data: {QUARANTINE_DATA_DIR}")


if __name__ == "__main__":
    main()