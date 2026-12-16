"""Data export endpoints for CSV, Parquet, GeoJSON formats."""

import io
import logging
from datetime import date as Date

import pandas as pd
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from sokodata.config import normalize_country
from sokodata.datasets.indicators.fetch import WDI_SDG_INDICATORS

router = APIRouter(tags=["export"], prefix="/export")

logger = logging.getLogger(__name__)

# Dataset to table mapping
DATASET_TABLES = {
    "markets": (
        "markets",
        ["market_id", "market", "country", "admin1", "admin2", "latitude", "longitude"],
    ),
    "prices": (
        "prices",
        [
            "date",
            "market_id",
            "commodity_id",
            "commodity",
            "category",
            "unit",
            "priceflag",
            "pricetype",
            "currency",
            "price",
            "usdprice",
            "country",
        ],
    ),
    "economy_rates": ("economy_rates", ["date", "country", "rate", "source"]),
    "economy_cpi": (
        "economy_cpi",
        ["date", "country", "cpi", "inflation_yoy", "inflation_mom", "source"],
    ),
    "economy_fuel": (
        "economy_fuel",
        ["date", "country", "fuel_type", "price", "currency", "source"],
    ),
    "climate_daily": (
        "climate_daily",
        [
            "date",
            "admin1",
            "country",
            "latitude",
            "longitude",
            "tmean_c",
            "tmax_c",
            "tmin_c",
            "precip_mm",
            "source",
        ],
    ),
    "climate_monthly": (
        "climate_monthly",
        [
            "date",
            "admin1",
            "country",
            "latitude",
            "longitude",
            "tmean_c",
            "tmax_c",
            "tmin_c",
            "precip_mm",
            "source",
        ],
    ),
    "demo_annual": (
        "demo_annual",
        ["date", "country", "population", "pop_growth_pct", "urban_pct", "source"],
    ),
    "demo_census": (
        "demo_census",
        ["admin1", "country", "population", "male", "female", "source"],
    ),
    "agri_annual": (
        "agri_annual",
        [
            "date",
            "country",
            "cereal_yield_kg_ha",
            "agri_gdp_pct",
            "food_prod_idx",
            "crop_prod_idx",
            "source",
        ],
    ),
    "agri_fao_maize": ("agri_fao_maize", ["date", "country", "maize_tonnes", "source"]),
    "health_annual": (
        "health_annual",
        [
            "date",
            "country",
            "infant_mort_per_1k",
            "under5_mort_per_1k",
            "measles_imm_pct",
            "health_xpd_pct_gdp",
            "source",
        ],
    ),
    "education_annual": (
        "education_annual",
        [
            "date",
            "country",
            "primary_ner_pct",
            "secondary_ner_pct",
            "adult_literacy_pct",
            "primary_completion_pct",
            "source",
        ],
    ),
    "energy_annual": (
        "energy_annual",
        [
            "date",
            "country",
            "elec_access_pct",
            "elec_use_kwh_pc",
            "energy_imports_pct",
            "renewable_pct",
            "source",
        ],
    ),
    "water_annual": (
        "water_annual",
        [
            "date",
            "country",
            "safe_water_pct",
            "safe_sanitation_pct",
            "basic_water_pct",
            "basic_sanitation_pct",
            "source",
        ],
    ),
    "transport_annual": (
        "transport_annual",
        ["date", "country", "air_departures", "rail_km", "road_km", "internet_use_pct", "source"],
    ),
    "mining_annual": (
        "mining_annual",
        [
            "date",
            "country",
            "mineral_rents_pct_gdp",
            "ore_metal_exports_pct",
            "fuel_exports_pct",
            "source",
        ],
    ),
    "governance_annual": (
        "governance_annual",
        [
            "date",
            "country",
            "property_rights_cpia",
            "transparency_cpia",
            "women_parliament_pct",
            "military_xpd_pct_gdp",
            "gov_debt_pct_gdp",
            "source",
        ],
    ),
    "trade_annual": (
        "trade_annual",
        [
            "date",
            "country",
            "exports_pct_gdp",
            "imports_pct_gdp",
            "merch_exports_usd",
            "merch_imports_usd",
            "source",
        ],
    ),
    "labour_annual": (
        "labour_annual",
        [
            "date",
            "country",
            "unemployment_pct",
            "unemployment_national_pct",
            "labour_force_participation_pct",
            "vulnerable_employment_pct",
            "source",
        ],
    ),
    "environment_annual": (
        "environment_annual",
        ["date", "country", "co2_per_capita_t", "forest_pct", "pm25_ug_m3", "forest_km2", "source"],
    ),
    "poverty_annual": (
        "poverty_annual",
        [
            "date",
            "country",
            "extreme_poverty_pct",
            "gini_index",
            "national_poverty_pct",
            "bottom40_growth_pct",
            "source",
        ],
    ),
    "ict_annual": (
        "ict_annual",
        [
            "date",
            "country",
            "internet_users_pct",
            "cell_subs_per_100",
            "fixed_broadband_per_100",
            "tel_lines_per_100",
            "source",
        ],
    ),
    "finance_annual": (
        "finance_annual",
        [
            "date",
            "country",
            "domestic_credit_pct_gdp",
            "remittances_usd",
            "private_credit_pct_gdp",
            "accounts_pct",
            "source",
        ],
    ),
    "tourism_annual": (
        "tourism_annual",
        [
            "date",
            "country",
            "tourist_arrivals",
            "tourism_receipts_usd",
            "tourism_expenditure_usd",
            "source",
        ],
    ),
    "aid_annual": (
        "aid_annual",
        ["date", "country", "net_oda_usd", "oda_pct_gni", "oda_per_capita_usd", "source"],
    ),
    "gender_annual": (
        "gender_annual",
        [
            "date",
            "country",
            "women_parliament_pct",
            "female_lfpr_pct",
            "primary_parity_index",
            "maternal_mortality_per_100k",
            "source",
        ],
    ),
    "geospatial_metadata": ("geospatial_metadata", ["name", "format", "url", "source"]),
    "indicators_annual": (
        "indicators_annual",
        ["date", "country", "source", *WDI_SDG_INDICATORS],
    ),
}


@router.get("/datasets")
def list_exportable_datasets():
    """List all datasets available for export."""
    return {
        "datasets": [{"id": k, "table": v[0], "columns": v[1]} for k, v in DATASET_TABLES.items()]
    }


def _build_query(
    conn,
    dataset_id: str,
    request: Request,
    country: str | None = None,
    start: Date | None = None,
    end: Date | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> tuple[str, list]:
    """Build SQL query for dataset export.

    Column lists in DATASET_TABLES are advisory: the query selects the
    intersection with the table's real schema so exports work across
    warehouse versions (e.g. pre/post multi-country migration).
    """
    table, columns = DATASET_TABLES[dataset_id]
    available = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    selected = [c for c in columns if c in available]
    cols = ", ".join(selected) if selected else "*"
    sql = f"SELECT {cols} FROM {table}"
    params = []

    where_clauses = []
    if country:
        if "country" in available:
            where_clauses.append("country = ?")
            params.append(normalize_country(country))
        elif "countryiso3" in available:
            where_clauses.append("countryiso3 = ?")
            params.append(normalize_country(country))
    if "commodity_id" in available and "commodity_id" in request.query_params:
        where_clauses.append("commodity_id = ?")
        params.append(int(request.query_params["commodity_id"]))
    if "market_id" in available and "market_id" in request.query_params:
        where_clauses.append("market_id = ?")
        params.append(int(request.query_params["market_id"]))
    if "date" in available and start:
        where_clauses.append("date >= ?")
        params.append(start.isoformat())
    if "date" in available and end:
        where_clauses.append("date <= ?")
        params.append(end.isoformat())
    if "admin1" in available and "admin1" in request.query_params:
        where_clauses.append("admin1 = ?")
        params.append(request.query_params["admin1"])

    if where_clauses:
        sql += " WHERE " + " AND ".join(where_clauses)

    # Add ordering for time-series tables
    if "date" in available:
        sql += " ORDER BY date"

    if limit:
        sql += " LIMIT ?"
        params.append(limit)
    if offset:
        sql += " OFFSET ?"
        params.append(offset)

    return sql, params


@router.get("/{dataset_id}")
async def export_dataset(
    dataset_id: str,
    request: Request,
    format: str = Query(default="csv", pattern="^(csv|parquet|geojson)$"),
    country: str | None = Query(default=None, max_length=3, description="Country ISO3 code"),
    start: Date | None = Query(default=None, description="Inclusive start date (YYYY-MM-DD)"),
    end: Date | None = Query(default=None, description="Inclusive end date (YYYY-MM-DD)"),
    limit: int | None = Query(default=None, ge=1, le=1000000, description="Max rows to return"),
    offset: int = Query(default=0, ge=0),
):
    """Export a dataset in CSV, Parquet, or GeoJSON format."""

    if dataset_id not in DATASET_TABLES:
        raise HTTPException(status_code=404, detail=f"Dataset {dataset_id} not found")

    # The app's shared read-only connection already points at the
    # configured warehouse (SOKODATA_DATA_DIR-aware), not a hardcoded path.
    conn = request.app.state.conn
    sql, params = _build_query(conn, dataset_id, request, country, start, end, limit, offset)
    df = pd.read_sql(sql, conn, params=params)

    if df.empty:
        raise HTTPException(status_code=404, detail="No data found for the given filters")

    # Generate filename
    from datetime import datetime

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"sokodata_{dataset_id}_{timestamp}"

    if format == "csv":
        output = io.StringIO()
        df.to_csv(output, index=False)
        output.seek(0)
        return StreamingResponse(
            io.BytesIO(output.getvalue().encode()),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}.csv"},
        )
    elif format == "parquet":
        output = io.BytesIO()
        df.to_parquet(output, index=False)
        output.seek(0)
        return StreamingResponse(
            output,
            media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename={filename}.parquet"},
        )
    elif format == "geojson":
        # Only for datasets with lat/lon
        if "latitude" not in df.columns or "longitude" not in df.columns:
            raise HTTPException(
                status_code=400, detail="Dataset does not have geospatial coordinates"
            )

        features = []
        for _, row in df.iterrows():
            props = {k: v for k, v in row.items() if k not in ["latitude", "longitude"]}
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [row["longitude"], row["latitude"]],
                    },
                    "properties": props,
                }
            )

        geojson = {"type": "FeatureCollection", "features": features}

        import json

        output = io.BytesIO()
        output.write(json.dumps(geojson).encode())
        output.seek(0)
        return StreamingResponse(
            output,
            media_type="application/geo+json",
            headers={"Content-Disposition": f"attachment; filename={filename}.geojson"},
        )

    raise HTTPException(status_code=400, detail=f"Unsupported format: {format}")
