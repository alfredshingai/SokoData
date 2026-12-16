"""Demographics endpoints."""

from fastapi import APIRouter, Query, Request

from sokodata.config import normalize_country

router = APIRouter(tags=["demographics"])


@router.get("/demographics/annual")
def demo_annual(
    request: Request,
    country: str | None = Query(
        default=None, max_length=3, description="Country ISO2 or ISO3 code"
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    sql = "SELECT date, country, population, pop_growth_pct, urban_pct, source FROM demo_annual"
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


@router.get("/demographics/census")
def demo_census(
    request: Request,
    country: str | None = Query(
        default=None, max_length=3, description="Country ISO2 or ISO3 code"
    ),
    admin1: str | None = Query(default=None),
):
    sql = "SELECT admin1, country, population, male, female, source FROM demo_census"
    params: list = []
    clauses = []
    if country:
        clauses.append("country = ?")
        params.append(normalize_country(country))
    if admin1:
        clauses.append("admin1 = ?")
        params.append(admin1)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY population DESC"
    try:
        rows = request.app.state.conn.execute(sql, params).fetchall()
    except Exception:
        return []
    return [dict(r) for r in rows]
