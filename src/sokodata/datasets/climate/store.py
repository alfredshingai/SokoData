"""SQLite warehouse for climate dataset."""

import sqlite3
from pathlib import Path

import pandas as pd

from sokodata.datasets.common import (
    init_country_schema,
    prepare_frame,
    replace_country_rows,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS climate_daily (
    date      TEXT NOT NULL,
    admin1    TEXT NOT NULL,
    country   TEXT NOT NULL,
    latitude  REAL,
    longitude REAL,
    tmean_c   REAL,
    tmax_c    REAL,
    tmin_c    REAL,
    precip_mm REAL,
    source    TEXT NOT NULL,
    PRIMARY KEY (date, admin1, source, country)
);
CREATE TABLE IF NOT EXISTS climate_monthly (
    date      TEXT NOT NULL,
    admin1    TEXT NOT NULL,
    country   TEXT NOT NULL,
    latitude  REAL,
    longitude REAL,
    tmean_c   REAL,
    tmax_c    REAL,
    tmin_c    REAL,
    precip_mm REAL,
    source    TEXT NOT NULL,
    PRIMARY KEY (date, admin1, source, country)
);
CREATE INDEX IF NOT EXISTS idx_climate_daily_admin1_date ON climate_daily(admin1, date);
CREATE INDEX IF NOT EXISTS idx_climate_monthly_admin1_date ON climate_monthly(admin1, date);
"""


def connect(db_path: Path | str, **kwargs) -> sqlite3.Connection:
    from sokodata.datasets.markets.store import connect as base_connect

    return base_connect(db_path, **kwargs)


def init_schema(conn: sqlite3.Connection) -> None:
    init_country_schema(conn, SCHEMA, ("climate_daily", "climate_monthly"))


def load_tables(
    conn: sqlite3.Connection,
    daily: pd.DataFrame,
    monthly: pd.DataFrame | None = None,
    country: str | None = None,
) -> dict[str, int]:
    init_schema(conn)
    daily = prepare_frame(daily, country)
    monthly = prepare_frame(monthly, country) if monthly is not None else monthly
    try:
        n_daily = replace_country_rows(conn, "climate_daily", daily, country)
        monthly = monthly if monthly is not None else pd.DataFrame()
        n_monthly = replace_country_rows(conn, "climate_monthly", monthly, country)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return {"daily": n_daily, "monthly": n_monthly}
