"""Agriculture ETL: World Bank + FAO FAOSTAT + Agritex scrape -> SQLite."""

import argparse
import logging
from pathlib import Path

from sokodata.config import DB_PATH, RAW_DIR
from sokodata.datasets.agriculture.clean import clean_annual, clean_fao
from sokodata.datasets.agriculture.fetch import fetch_agriculture_all
from sokodata.datasets.agriculture.store import connect, load_tables

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger(__name__)


def run_etl(
    data_dir: Path = RAW_DIR, db_path: Path = DB_PATH, *, country: str = "ZW"
) -> dict[str, int]:
    raw = fetch_agriculture_all(country, data_dir)
    annual = clean_annual(raw["annual"])
    fao = clean_fao(raw["fao_maize"])
    conn = connect(db_path)
    try:
        counts = load_tables(conn, annual, fao, country=country)
    finally:
        conn.close()
    log.info("agriculture loaded %s into %s", counts, db_path)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="SokoData agriculture ETL")
    parser.add_argument("--data-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--db", type=Path, default=DB_PATH)
    parser.add_argument("--country", default="ZW", help="country ISO3 code (ZW, KE, etc.)")
    args = parser.parse_args()
    run_etl(args.data_dir, args.db, country=args.country)


if __name__ == "__main__":
    main()
