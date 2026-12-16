"""Education endpoints."""

from fastapi import APIRouter, Query, Request

from sokodata.config import normalize_country

router = APIRouter(tags=["education"])


@router.get("/education/annual")
def edu_annual(
    request: Request,
    country: str | None = Query(
        default=None, max_length=3, description="Country ISO2 or ISO3 code"
    ),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    sql = (
        "SELECT date, country, primary_ner_pct, secondary_ner_pct, adult_literacy_pct, "
        "primary_completion_pct, source FROM education_annual"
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
