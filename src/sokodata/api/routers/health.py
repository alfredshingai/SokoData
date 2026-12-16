"""Health endpoints."""

from fastapi import APIRouter, Query, Request

from sokodata.config import normalize_country

router = APIRouter(tags=["health"])


@router.get("/health-stats/annual")
def health_annual(
    request: Request,
    country: str | None = Query(
        default=None, max_length=3, description="Country ISO2 or ISO3 code"
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    sql = (
        "SELECT date, country, infant_mort_per_1k, under5_mort_per_1k, measles_imm_pct, "
        "health_xpd_pct_gdp, source FROM health_annual"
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
