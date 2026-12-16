"""Indicators endpoints."""

from fastapi import APIRouter, HTTPException, Query, Request

from sokodata.config import normalize_country

router = APIRouter(prefix="/indicators", tags=["indicators"])


@router.get("/annual")
def indicators_annual(
    request: Request,
    country: str | None = Query(
        default=None, max_length=3, description="Country ISO2 or ISO3 code"
    ),
    indicator: str | None = Query(
        default=None, max_length=64, description="Specific indicator code/column"
    ),
    limit: int = Query(default=100, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
):
    """Get annual SDG/NDP indicators."""
    conn = request.app.state.conn
    try:
        available = {
            row[1] for row in conn.execute("PRAGMA table_info(indicators_annual)").fetchall()
        }
    except Exception:
        return []
    if not available:
        return []

    select_cols = "*"
    clauses: list[str] = []
    params: list = []
    if indicator:
        if indicator not in available:
            raise HTTPException(status_code=404, detail=f"indicator {indicator} not found")
        select_cols = f'date, country, source, "{indicator}"'
        clauses.append(f'"{indicator}" IS NOT NULL')
    if country:
        clauses.append("country = ?")
        params.append(normalize_country(country))

    sql = f"SELECT {select_cols} FROM indicators_annual"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY date DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])
    try:
        rows = conn.execute(sql, params).fetchall()
    except Exception:
        return []
    return [dict(r) for r in rows]


@router.get("/metadata")
def indicators_metadata():
    """Get metadata about available indicators."""
    return {
        "indicators": {
            "sg_gen_parl_zs": "Women in parliament (%)",
            "sh_sta_mmr": "Maternal mortality ratio",
            "sh_sta_brtc": "Birth registration (%)",
            "sh_dyn_mort": "Under-5 mortality rate",
            "sh_sta_stnt": "Stunting prevalence (%)",
            "sh_h2o_smdw": "Safely managed drinking water (%)",
            "sh_sta_smsz": "Safely managed sanitation (%)",
            "eg_elc_accs_zs": "Access to electricity (%)",
            "eg_fec_rnew_zs": "Renewable energy consumption (%)",
            "se_prm_nenr": "Primary net enrollment (%)",
            "se_sec_nenr": "Secondary net enrollment (%)",
            "sl_ue_totl_zs": "Unemployment rate (%)",
            "si_pov_dday": "Extreme poverty rate (%)",
            "si_pov_gini": "Gini index",
            "ny_gdp_pcap_kd": "GDP per capita (constant 2015 US$)",
            "fp_cpi_totl_zg": "Inflation, consumer prices (%)",
            # ... more indicators
        }
    }
