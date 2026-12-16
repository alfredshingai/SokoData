"""Regression tests for the Oct 2026 repair pass.

Each test pins a bug that shipped with the commons expansion and is now
fixed; if one of these fails again, the corresponding endpoint is broken
for real users, not just for lint.
"""

import os
import sqlite3
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from sokodata.api.main import create_app
from sokodata.core.auth import check_rate_limit, create_api_key, hash_key, init_auth_db


def test_export_prices_csv(client):
    r = client.get("/v1/export/prices?format=csv")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    header = r.text.splitlines()[0]
    assert "usdprice" in header


def test_export_markets_geojson(client):
    r = client.get("/v1/export/markets?format=geojson")
    assert r.status_code == 200
    body = r.json()
    assert body["type"] == "FeatureCollection"
    assert len(body["features"]) >= 1


def test_export_unknown_dataset_404(client):
    assert client.get("/v1/export/not_a_table").status_code == 404


def test_export_schema_tolerant(client):
    """The fixture prices table has no 'country' column; export must still work."""
    r = client.get("/v1/export/prices?format=csv&limit=5")
    assert r.status_code == 200


def test_analyze_anomalies_numeric(client):
    r = client.get("/v1/analyze/anomalies?table=prices&column=usdprice")
    assert r.status_code == 200
    body = r.json()
    assert {"table", "column", "anomaly_count", "anomalies"} <= set(body)
    for row in body["anomalies"]:
        assert "robust_z" in row


def test_analyze_anomalies_rejects_non_numeric(client):
    r = client.get("/v1/analyze/anomalies?table=prices&column=commodity")
    assert r.status_code == 400


def test_coverage_endpoint(client):
    r = client.get("/v1/coverage")
    assert r.status_code == 200
    body = r.json()
    assert body["totals"]["observations"] > 0
    assert any(c["country"] == "ZWE" for c in body["countries"])


def test_app_serves_on_missing_database(tmp_path):
    """Boot resilience: an absent warehouse must not take the API down."""
    app = create_app(tmp_path / "missing.db")
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/v1/markets").status_code == 200


def test_rate_limit_is_per_identity():
    """One anonymous client exhausting its budget must not throttle another."""
    check_rate_limit.__globals__["_rate_limit_cache"].clear()
    for _ in range(60):
        assert check_rate_limit("ip:1.2.3.4", 0)
    assert not check_rate_limit("ip:1.2.3.4", 0)
    assert check_rate_limit("ip:5.6.7.8", 0)


def test_alerts_cli_exits_cleanly_without_secrets(tmp_path):
    """python -m sokodata.alerts needs a __main__.py to run at all."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("TELEGRAM")}
    env["PYTHONPATH"] = "src"
    r = subprocess.run(
        [sys.executable, "-m", "sokodata.alerts"],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert r.returncode == 0, r.stderr


def test_etl_run_records_failures(tmp_path):
    """run_selected never raises; an unknown country lands in failures."""
    from sokodata.etl_run import run_selected

    ran, failures = run_selected({"markets"}, ["XX"], data_dir=tmp_path, db=tmp_path / "t.db")
    assert ran == 0
    assert "markets/XX" in failures


def test_api_key_roundtrip(tmp_path):
    db = tmp_path / "auth.db"
    init_auth_db(db)
    key_id, raw_key = create_api_key(name="test", tier=1, db_path=db)
    assert raw_key.startswith("sk_")

    import sqlite3

    conn = sqlite3.connect(db)
    try:
        stored = conn.execute(
            "SELECT key_hash, enabled FROM api_keys WHERE id=?", (key_id,)
        ).fetchone()
    finally:
        conn.close()
    assert stored[0] == hash_key(raw_key)  # the raw key is never stored
    assert stored[1] == 1


def test_economy_cpi_reads_the_cpi_table(tmp_path):
    """economy/cpi queried economy_rates without LIMIT placeholders and 500ed."""
    db = tmp_path / "econ.db"
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "CREATE TABLE economy_cpi (date TEXT, country TEXT, cpi REAL, inflation_yoy REAL, "
            "inflation_mom REAL, source TEXT)"
        )
        conn.executemany(
            "INSERT INTO economy_cpi VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("2024-01-31", "ZWE", 100.0, 10.0, 1.0, "ZIMSTAT PDF"),
                ("2024-02-29", "ZWE", 101.0, 11.0, 1.1, "ZIMSTAT PDF"),
            ],
        )
        conn.commit()
    finally:
        conn.close()
    with TestClient(create_app(db)) as client:
        r = client.get("/v1/economy/cpi", params={"limit": 1})
        assert r.status_code == 200
        rows = r.json()
        assert len(rows) == 1
        assert rows[0]["date"] == "2024-02-29"
        assert rows[0]["inflation_yoy"] == 11.0
        assert rows[0]["country"] == "ZWE"


def test_indicators_country_filter_and_indicator_select(tmp_path):
    """The country filter lost its params and every query returned []."""
    db = tmp_path / "ind.db"
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "CREATE TABLE indicators_annual (date TEXT NOT NULL, country TEXT NOT NULL, "
            "source TEXT NOT NULL, sh_sta_mmr REAL, PRIMARY KEY (date, country))"
        )
        conn.executemany(
            "INSERT INTO indicators_annual VALUES (?, ?, ?, ?)",
            [
                ("2020-12-31", "ZWE", "World Bank WDI SDG", 40.0),
                ("2021-12-31", "ZWE", "World Bank WDI SDG", 38.0),
                ("2020-12-31", "KEN", "World Bank WDI SDG", 53.0),
            ],
        )
        conn.commit()
    finally:
        conn.close()
    with TestClient(create_app(db)) as client:
        r = client.get(
            "/v1/indicators/annual",
            params={"country": "ZW", "indicator": "sh_sta_mmr"},
        )
        assert r.status_code == 200
        rows = r.json()
        assert [row["date"] for row in rows] == ["2021-12-31", "2020-12-31"]
        assert all(row["country"] == "ZWE" for row in rows)
        assert rows[0]["sh_sta_mmr"] == 38.0
        assert "source" in rows[0]

        ken = client.get("/v1/indicators/annual", params={"country": "KEN"}).json()
        assert [row["country"] for row in ken] == ["KEN"]

        bad = client.get("/v1/indicators/annual", params={"indicator": "nope"})
        assert bad.status_code == 404


def test_indicators_store_creates_table_and_keeps_countries(tmp_path):
    """A fresh warehouse has no indicators table; a second country must accumulate."""
    import pandas as pd

    from sokodata.datasets.indicators.store import connect, load_annual

    conn = connect(tmp_path / "ind.db")
    try:
        zw = pd.DataFrame(
            {
                "date": pd.to_datetime(["2020-12-31"]),
                "country": ["ZWE"],
                "source": ["World Bank WDI SDG"],
                "sh_sta_mmr": [40.0],
            }
        )
        ke = pd.DataFrame(
            {
                "date": pd.to_datetime(["2020-12-31"]),
                "country": ["KEN"],
                "source": ["World Bank WDI SDG"],
                "sh_sta_mmr": [53.0],
            }
        )
        assert load_annual(conn, zw) == {"annual": 1}
        assert load_annual(conn, ke) == {"annual": 1}
        rows = conn.execute(
            "SELECT country, sh_sta_mmr FROM indicators_annual ORDER BY country"
        ).fetchall()
        assert [tuple(r) for r in rows] == [("KEN", 53.0), ("ZWE", 40.0)]
    finally:
        conn.close()


def test_fetch_wdi_sdg_merges_indicators_cleanly(monkeypatch):
    """Merging per-indicator frames used to leak indicator_x / source_y columns."""
    import pandas as pd

    from sokodata.datasets.indicators import fetch as ind_fetch

    def fake_indicator(indicator, country):
        return pd.DataFrame(
            {
                "date": pd.to_datetime(["2020-12-31", "2021-12-31"]),
                "value": [1.0, 2.0],
                "indicator": indicator,
                "source": f"WDI {indicator}",
            }
        )

    monkeypatch.setattr(ind_fetch, "_fetch_wdi_indicator", fake_indicator)
    out = ind_fetch.fetch_wdi_sdg("ZW")
    assert out["country"].iloc[0] == "ZWE"
    assert set(ind_fetch.WDI_SDG_INDICATORS) <= set(out.columns)
    assert not [c for c in out.columns if c.endswith(("_x", "_y"))]
    assert len(out) == 2


def test_fetch_json_retries_transient_failures(monkeypatch):
    import urllib.error

    from sokodata.core import fetch as core_fetch

    calls = {"n": 0}

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b'{"ok": true}'

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        if calls["n"] < 3:
            raise urllib.error.HTTPError(req.full_url, 502, "Bad Gateway", {}, None)
        return _Resp()

    monkeypatch.setattr(core_fetch.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(core_fetch, "RETRY_BACKOFF", 0.0)
    assert core_fetch.fetch_json("https://example.test/retry") == {"ok": True}
    assert calls["n"] == 3


def test_fetch_json_does_not_retry_404(monkeypatch):
    import urllib.error

    from sokodata.core import fetch as core_fetch

    calls = {"n": 0}

    def fake_urlopen(req, timeout=None):
        calls["n"] += 1
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, None)

    monkeypatch.setattr(core_fetch.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(core_fetch, "RETRY_BACKOFF", 0.0)
    with pytest.raises(urllib.error.HTTPError):
        core_fetch.fetch_json("https://example.test/missing")
    assert calls["n"] == 1


def test_analyze_forecast_uses_requested_cycle(tmp_path):
    db = tmp_path / "fc.db"
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "CREATE TABLE economy_cpi (date TEXT, cpi REAL, inflation_yoy REAL, "
            "inflation_mom REAL, source TEXT)"
        )
        rows = []
        for month in range(1, 25):
            year = 2022 + (month - 1) // 12
            m = (month - 1) % 12 + 1
            rows.append((f"{year}-{m:02d}-28", 100.0 + month, 5.0, 0.2, "test"))
        conn.executemany("INSERT INTO economy_cpi VALUES (?, ?, ?, ?, ?)", rows)
        conn.commit()
    finally:
        conn.close()
    with TestClient(create_app(db)) as client:
        r = client.get(
            "/v1/analyze/forecast",
            params={
                "table": "economy_cpi",
                "column": "cpi",
                "periods": 12,
                "n_harmonics": 2,
                "horizon": 4,
            },
        )
        assert r.status_code == 200
        body = r.json()
        assert body["periods"] == 12
        assert body["n_harmonics"] == 2
        assert len(body["forecast"]) == 4


def test_clean_cpi_projects_warehouse_columns():
    import pandas as pd

    from sokodata.datasets.economy.clean import clean_cpi

    df = pd.DataFrame(
        {
            "date": ["2024-01-31"],
            "inflation": ["10.2"],
            "source": ["ZIMSTAT PDF"],
        }
    )
    out = clean_cpi(df)
    assert list(out.columns) == ["date", "cpi", "inflation_yoy", "inflation_mom", "source"]
    assert len(out) == 1


def test_country_config_accepts_iso3():
    from sokodata.config import get_country_config, normalize_country, resolve_iso3

    assert get_country_config("ZWE")["name"] == "Zimbabwe"
    assert resolve_iso3("ZW") == "ZWE"
    assert normalize_country("ZW") == "ZWE"
    assert normalize_country("XXQ") == "XXQ"


def test_annual_store_keeps_countries_and_rebuilds_legacy_table(tmp_path):
    """Annual tables used to be keyed by date alone and wiped other countries."""
    import pandas as pd

    from sokodata.datasets.health.store import connect, load_tables

    db = tmp_path / "h.db"
    conn = connect(db)
    try:
        # legacy single-country table without a country column
        conn.execute(
            "CREATE TABLE health_annual (date TEXT PRIMARY KEY, measles_imm_pct REAL, "
            "source TEXT NOT NULL)"
        )
        conn.commit()
    finally:
        conn.close()

    conn = connect(db)
    try:
        zw = pd.DataFrame(
            {
                "date": pd.to_datetime(["2020-12-31"]),
                "measles_imm_pct": [90.0],
                "source": ["WDI"],
            }
        )
        ke = pd.DataFrame(
            {
                "date": pd.to_datetime(["2020-12-31"]),
                "measles_imm_pct": [80.0],
                "source": ["WDI"],
            }
        )
        assert load_tables(conn, zw, country="ZW")["annual"] == 1
        assert load_tables(conn, ke, country="KE")["annual"] == 1
        rows = conn.execute(
            "SELECT country, measles_imm_pct FROM health_annual ORDER BY country"
        ).fetchall()
        assert [tuple(r) for r in rows] == [("KEN", 80.0), ("ZWE", 90.0)]
        cols = {row[1] for row in conn.execute("PRAGMA table_info(health_annual)")}
        assert "country" in cols
    finally:
        conn.close()


def test_annual_endpoints_filter_by_country(tmp_path):
    db = tmp_path / "annual.db"
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "CREATE TABLE health_annual (date TEXT NOT NULL, country TEXT NOT NULL, "
            "infant_mort_per_1k REAL, under5_mort_per_1k REAL, measles_imm_pct REAL, "
            "health_xpd_pct_gdp REAL, source TEXT NOT NULL, PRIMARY KEY (date, country))"
        )
        conn.execute(
            "CREATE TABLE economy_cpi (date TEXT NOT NULL, country TEXT NOT NULL, cpi REAL, "
            "inflation_yoy REAL, inflation_mom REAL, source TEXT NOT NULL, "
            "PRIMARY KEY (date, country, source))"
        )
        conn.executemany(
            "INSERT INTO health_annual VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                ("2020-12-31", "ZWE", 40.0, 50.0, 90.0, 5.0, "WDI"),
                ("2020-12-31", "KEN", 30.0, 40.0, 80.0, 4.0, "WDI"),
            ],
        )
        conn.executemany(
            "INSERT INTO economy_cpi VALUES (?, ?, ?, ?, ?, ?)",
            [
                ("2020-12-31", "ZWE", 100.0, 10.0, 1.0, "WDI"),
                ("2020-12-31", "KEN", 200.0, 20.0, 2.0, "WDI"),
            ],
        )
        conn.commit()
    finally:
        conn.close()
    with TestClient(create_app(db)) as client:
        zw = client.get("/v1/health-stats/annual", params={"country": "ZW"}).json()
        assert [row["country"] for row in zw] == ["ZWE"]
        assert zw[0]["measles_imm_pct"] == 90.0

        ke = client.get("/v1/health-stats/annual", params={"country": "KEN"}).json()
        assert [row["country"] for row in ke] == ["KEN"]

        cpi = client.get("/v1/economy/cpi", params={"country": "KE"}).json()
        assert [row["country"] for row in cpi] == ["KEN"]
        assert cpi[0]["inflation_yoy"] == 20.0
