"""SQLite warehouse for mining dataset."""

import sqlite3
from pathlib import Path

import pandas as pd

from sokodata.datasets.common import (
    init_country_schema,
    prepare_frame,
    replace_country_rows,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS mining_annual (
    date                  TEXT NOT NULL,
    country               TEXT NOT NULL,
    mineral_rents_pct_gdp REAL,
    ore_metal_exports_pct REAL,
    fuel_exports_pct      REAL,
    source                TEXT NOT NULL,
    PRIMARY KEY (date, country)
);
"""


def connect(db_path: Path | str, **kwargs) -> sqlite3.Connection:
    from sokodata.datasets.markets.store import connect as base_connect

    return base_connect(db_path, **kwargs)


def init_schema(conn: sqlite3.Connection) -> None:
    init_country_schema(conn, SCHEMA, ("mining_annual",))


def load_tables(
    conn: sqlite3.Connection, annual: pd.DataFrame, country: str | None = None
) -> dict[str, int]:
    init_schema(conn)
    annual = prepare_frame(annual, country)
    try:
        n = replace_country_rows(conn, "mining_annual", annual, country)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return {"annual": n}
