"""SQLite warehouse for economy dataset."""

import sqlite3
from pathlib import Path

import pandas as pd

from sokodata.datasets.common import (
    init_country_schema,
    prepare_frame,
    replace_country_rows,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS economy_rates (
    date    TEXT NOT NULL,
    country TEXT NOT NULL,
    rate    REAL NOT NULL,
    source  TEXT NOT NULL,
    PRIMARY KEY (date, country, source)
);
CREATE TABLE IF NOT EXISTS economy_cpi (
    date            TEXT NOT NULL,
    country         TEXT NOT NULL,
    cpi             REAL,
    inflation_yoy   REAL,
    inflation_mom   REAL,
    source          TEXT NOT NULL,
    PRIMARY KEY (date, country, source)
);
CREATE TABLE IF NOT EXISTS economy_fuel (
    date      TEXT NOT NULL,
    country   TEXT NOT NULL,
    fuel_type TEXT NOT NULL,
    price     REAL NOT NULL,
    currency  TEXT NOT NULL,
    source    TEXT NOT NULL,
    PRIMARY KEY (date, country, fuel_type, source)
);
CREATE TABLE IF NOT EXISTS dataset_meta (
    dataset_id TEXT PRIMARY KEY,
    last_sync  TEXT,
    rows       INTEGER
);
"""


def connect(db_path: Path | str, **kwargs) -> sqlite3.Connection:
    from sokodata.datasets.markets.store import connect as base_connect

    return base_connect(db_path, **kwargs)


def init_schema(conn: sqlite3.Connection) -> None:
    init_country_schema(
        conn,
        SCHEMA,
        ("economy_rates", "economy_cpi", "economy_fuel"),
    )


def load_tables(
    conn: sqlite3.Connection,
    rates: pd.DataFrame,
    cpi: pd.DataFrame,
    fuel: pd.DataFrame,
    country: str | None = None,
) -> dict[str, int]:
    init_schema(conn)
    rates = prepare_frame(rates, country)
    cpi = prepare_frame(cpi, country)
    fuel = prepare_frame(fuel, country)
    try:
        n_rates = replace_country_rows(conn, "economy_rates", rates, country)
        n_cpi = replace_country_rows(conn, "economy_cpi", cpi, country)
        n_fuel = replace_country_rows(conn, "economy_fuel", fuel, country)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return {"rates": n_rates, "cpi": n_cpi, "fuel": n_fuel}
