"""CLI script to import and validate the twiggy_genie_v1 dataset into the database.

Usage:
    python scripts/import_dataset.py [--data-dir path/to/twiggy_genie_v1]
"""

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
import app.models  # noqa: F401, E402
from app.services.dataset_importer import import_dataset  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Import twiggy_genie_v1 dataset")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Path to directory containing restaurants.json and dishes.json",
    )
    args = parser.parse_args()

    settings = get_settings()
    data_dir = args.data_dir or settings.resolved_dataset_dir

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        report = import_dataset(db, data_dir)
    finally:
        db.close()

    print(json.dumps(report, indent=2))
    if report["restaurants_imported"] == 0 or report["dishes_imported"] == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
