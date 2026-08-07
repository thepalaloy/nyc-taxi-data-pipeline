from src.config import PIPELINE_DATABASE_PATH
from src.metadata.database import initialize_database


def main() -> None:
    initialize_database()

    print("Pipeline metadata database initialized.")
    print(f"Database: {PIPELINE_DATABASE_PATH}")


if __name__ == "__main__":
    main()