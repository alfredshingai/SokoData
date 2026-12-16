"""SQLite warehouse for demographics dataset."""

import sqlite3
from pathlib import Path

import pandas as pd

from sokodata.datasets.common import (
    init_country_schema,
    prepare_frame,
    replace_country_rows,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS demo_annual (
    date            TEXT NOT NULL,
    country         TEXT NOT NULL,
    population      REAL,
    pop_growth_pct  REAL,
    urban_pct       REAL,
    source          TEXT NOT NULL,
    PRIMARY KEY (date, country)
);
CREATE TABLE IF NOT EXISTS demo_census (
    admin1      TEXT NOT NULL,
    country     TEXT NOT NULL,
    population  REAL NOT NULL,
    male        REAL,
    female      REAL,
    source      TEXT NOT NULL,
    PRIMARY KEY (admin1, country)
);
CREATE INDEX IF NOT EXISTS idx_demo_annual_date ON demo_annual(date);
"""


def connect(db_path: Path | str, **kwargs) -> sqlite3.Connection:
    from sokodata.datasets.markets.store import connect as base_connect

    return base_connect(db_path, **kwargs)


def init_schema(conn: sqlite3.Connection) -> None:
    init_country_schema(conn, SCHEMA, ("demo_annual", "demo_census"))


def load_tables(
    conn: sqlite3.Connection,
    annual: pd.DataFrame,
    census: pd.DataFrame,
    country: str | None = None,
) -> dict[str, int]:
    init_schema(conn)
    annual = prepare_frame(annual, country)
    census = prepare_frame(census, country)
    try:
        n_annual = replace_country_rows(conn, "demo_annual", annual, country)
        n_census = replace_country_rows(conn, "demo_census", census, country)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return {"annual": n_annual, "census": n_census}
