"""Water endpoints."""

from fastapi import APIRouter, Query, Request

from sokodata.config import normalize_country

router = APIRouter(tags=["water"])


@router.get("/water/annual")
def water_annual(
    request: Request,
    country: str | None = Query(
        default=None, max_length=3, description="Country ISO2 or ISO3 code"
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    sql = (
        "SELECT date, country, safe_water_pct, safe_sanitation_pct, basic_water_pct, "
        "basic_sanitation_pct, source FROM water_annual"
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
