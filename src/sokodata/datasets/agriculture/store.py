"""SQLite warehouse for agriculture dataset."""

import sqlite3
from pathlib import Path

import pandas as pd

from sokodata.datasets.common import (
    init_country_schema,
    prepare_frame,
    replace_country_rows,
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS agri_annual (
    date                TEXT NOT NULL,
    country             TEXT NOT NULL,
    cereal_yield_kg_ha  REAL,
    agri_gdp_pct        REAL,
    food_prod_idx       REAL,
    crop_prod_idx       REAL,
    source              TEXT NOT NULL,
    PRIMARY KEY (date, country)
);
CREATE TABLE IF NOT EXISTS agri_fao_maize (
    date         TEXT NOT NULL,
    country      TEXT NOT NULL,
    maize_tonnes REAL NOT NULL,
    source       TEXT NOT NULL,
    PRIMARY KEY (date, country)
);
"""


def connect(db_path: Path | str, **kwargs) -> sqlite3.Connection:
    from sokodata.datasets.markets.store import connect as base_connect

    return base_connect(db_path, **kwargs)


def init_schema(conn: sqlite3.Connection) -> None:
    init_country_schema(conn, SCHEMA, ("agri_annual", "agri_fao_maize"))


def load_tables(
    conn: sqlite3.Connection,
    annual: pd.DataFrame,
    fao_maize: pd.DataFrame,
    country: str | None = None,
) -> dict[str, int]:
    init_schema(conn)
    annual = prepare_frame(annual, country)
    fao_maize = prepare_frame(fao_maize, country)
    try:
        n_annual = replace_country_rows(conn, "agri_annual", annual, country)
        n_fao = replace_country_rows(conn, "agri_fao_maize", fao_maize, country)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return {"annual": n_annual, "fao_maize": n_fao}
