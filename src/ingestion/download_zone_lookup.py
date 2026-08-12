from __future__ import annotations

from src.config import (
    TAXI_ZONE_LOOKUP_PATH,
    TAXI_ZONE_LOOKUP_URL,
)
from src.ingestion.download import download_file


def main() -> None:
    download_file(
        TAXI_ZONE_LOOKUP_URL,
        TAXI_ZONE_LOOKUP_PATH,
    )


if __name__ == "__main__":
    main()