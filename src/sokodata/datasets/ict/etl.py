"""ICT ETL: World Bank + POTRAZ scrape -> SQLite."""

import argparse
import logging
from pathlib import Path

from sokodata.config import DB_PATH, RAW_DIR
from sokodata.datasets.ict.clean import clean_annual
from sokodata.datasets.ict.fetch import fetch_ict_all
from sokodata.datasets.ict.store import connect, load_tables

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


def run_etl(
    data_dir: Path = RAW_DIR, db_path: Path = DB_PATH, *, country: str = "ZW"
) -> dict[str, int]:
    raw = fetch_ict_all(country, data_dir)
    annual = clean_annual(raw["annual"])
    conn = connect(db_path)
    try:
        counts = load_tables(conn, annual, country=country)
    finally:
        conn.close()
    log.info("ict loaded %s into %s", counts, db_path)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="SokoData ICT ETL")
    parser.add_argument("--data-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--country", default="ZW", help="country ISO3 code (ZW, KE, etc.)")
    args = parser.parse_args()
    run_etl(args.data_dir, args.db, country=args.country)


if __name__ == "__main__":
    main()
