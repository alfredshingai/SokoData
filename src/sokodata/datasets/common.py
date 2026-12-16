"""Shared helpers for the country-aware annual commons tables.

Every annual commons table carries a ``country`` column (ISO3) in its primary
key. Loads replace only the country being loaded, so multi-country ETL runs
accumulate instead of each country wiping the previous one.
"""

import logging
import sqlite3

import pandas as pd

from sokodata.config import normalize_country

log = logging.getLogger(__name__)


def init_country_schema(conn: sqlite3.Connection, schema: str, tables: tuple[str, ...]) -> None:
    """Create tables, rebuilding legacy single-country tables once.

    Before the country-aware migration the annual tables were keyed by date
    only and had no ``country`` column. They are derived from source data and
    fully replaced by each ETL run, so dropping a legacy table is safe and
    avoids hand-written ALTER TABLE migrations per dataset.
    """
    for table in tables:
        cols = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if cols and "country" not in cols:
            log.info("recreating legacy single-country table %s", table)
            conn.execute(f"DROP TABLE {table}")
    conn.executescript(schema)
    conn.commit()


def prepare_frame(df: pd.DataFrame, country: str | None) -> pd.DataFrame:
    """Normalize a frame for loading: ISO3 country + ISO dates."""
    if df.empty:
        return df
    out = df.copy()
    if "country" not in out.columns:
        if not country:
            raise ValueError("country is required to load annual commons data")
        out["country"] = normalize_country(country)
    else:
        out["country"] = out["country"].astype("string").str.strip().str.upper()
    if "date" in out.columns:
        out["date"] = pd.to_datetime(out["date"]).dt.date.astype(str)
    return out


def replace_country_rows(
    conn: sqlite3.Connection,
    table: str,
    df: pd.DataFrame,
    country: str | None = None,
) -> int:
    """Delete only the countries present in *df* (or *country*) and insert *df*."""
    codes = (
        sorted({str(c) for c in df["country"].dropna().unique()})
        if "country" in df.columns
        else []
    )
    if not codes and country:
        codes = [normalize_country(country)]
    if codes:
        qmarks = ",".join("?" * len(codes))
        conn.execute(f"DELETE FROM {table} WHERE country IN ({qmarks})", codes)
    if not df.empty:
        df.to_sql(table, conn, if_exists="append", index=False)
    return len(df)
