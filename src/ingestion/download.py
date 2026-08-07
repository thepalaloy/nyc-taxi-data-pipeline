from __future__ import annotations

import argparse
from pathlib import Path

import requests

from src.config import (
    DEFAULT_MONTH,
    DEFAULT_YEAR,
    build_yellow_taxi_path,
    build_yellow_taxi_url,
    create_directories,
)


def download_file(
    url: str,
    destination: Path,
    chunk_size: int = 1024 * 1024,
) -> Path:
    """Download a file in chunks without loading it all into memory."""

    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.exists():
        print(f"File already exists: {destination}")
        return destination

    temporary_path = destination.with_suffix(destination.suffix + ".part")

    try:
        with requests.get(url, stream=True, timeout=60) as response:
            response.raise_for_status()

            total_size = int(response.headers.get("content-length", 0))
            downloaded = 0

            with temporary_path.open("wb") as output_file:
                for chunk in response.iter_content(chunk_size=chunk_size):
                    if not chunk:
                        continue

                    output_file.write(chunk)
                    downloaded += len(chunk)

                    if total_size:
                        percentage = downloaded / total_size * 100
                        print(
                            f"\rDownloading: {percentage:6.2f}%",
                            end="",
                            flush=True,
                        )

        temporary_path.replace(destination)
        print(f"\nSaved to: {destination}")
        return destination

    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download one NYC Yellow Taxi monthly Parquet file."
    )

    parser.add_argument("--year", type=int, default=DEFAULT_YEAR)
    parser.add_argument("--month", type=int, default=DEFAULT_MONTH)

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not 1 <= args.month <= 12:
        raise ValueError("Month must be between 1 and 12.")

    create_directories()

    url = build_yellow_taxi_url(args.year, args.month)
    destination = build_yellow_taxi_path(args.year, args.month)

    print(f"Source: {url}")
    download_file(url, destination)


if __name__ == "__main__":
    main()