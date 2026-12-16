"""Trade endpoints."""

from fastapi import APIRouter, Query, Request

from sokodata.config import normalize_country

router = APIRouter(tags=["trade"])


@router.get("/trade/annual")
def trade_annual(
    request: Request,
    country: str | None = Query(
        default=None, max_length=3, description="Country ISO2 or ISO3 code"
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    sql = (
        "SELECT date, country, exports_pct_gdp, imports_pct_gdp, merch_exports_usd, "
        "merch_imports_usd, source FROM trade_annual"
    )
    params: list = []
    if country:
        sql += " WHERE country = ?"
        params.append(normalize_country(country))
    sql += " ORDER BY date DESC LIMIT ? OFFSET ?"
    params += [limit, offset]
    try:
        rows = request.app.state.conn.execute(sql, params).fetchall()
    except Exception:
        return []
    return [dict(r) for r in rows]
