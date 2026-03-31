from __future__ import annotations

from backend.settings import get_settings

_settings = get_settings()


def fq(table: str) -> str:
    return f"{_settings.databricks_catalog}.{_settings.databricks_schema}.{table}"


# ---------------------------------------------------------------------------
# Overview KPIs
# ---------------------------------------------------------------------------

def overview_kpis_sql() -> str:
    t = fq('gold_state_brewery_summary')
    return f"""
        SELECT
            COALESCE(SUM(brewery_count), 0) AS total_breweries,
            COUNT(DISTINCT state_key) AS total_states,
            ROUND(AVG(CASE WHEN breweries_per_100k IS NOT NULL THEN breweries_per_100k END), 2) AS avg_breweries_per_100k
        FROM {t}
    """


# ---------------------------------------------------------------------------
# State summaries
# ---------------------------------------------------------------------------

def states_list_sql() -> str:
    return f"""
        SELECT *
        FROM {fq('gold_state_brewery_summary')}
        ORDER BY brewery_count DESC
    """


_TOP_METRIC_ALLOWLIST = frozenset({
    "brewery_count",
    "breweries_per_100k",
    "economic_impact_million_usd",
    "production_barrels",
    "gallons_per_21plus_adult",
    "production_per_capita",
    "economic_impact_per_capita",
    "craft_breweries",
    "type_variety",
})


def states_top_sql(metric: str, limit: int) -> tuple[str, dict[str, int]]:
    if metric not in _TOP_METRIC_ALLOWLIST:
        raise ValueError(f"Invalid metric '{metric}'. Allowed: {sorted(_TOP_METRIC_ALLOWLIST)}")
    safe_limit = max(1, min(limit, 50))
    t = fq('gold_state_brewery_summary')
    sql = f"""
        SELECT s.*
        FROM (
            SELECT *, {metric} AS _sort_val
            FROM {t}
            WHERE {metric} IS NOT NULL
            ORDER BY {metric} DESC
            LIMIT :lim
        ) s
    """
    return sql, {"lim": safe_limit}


# ---------------------------------------------------------------------------
# Brewery types
# ---------------------------------------------------------------------------

def brewery_types_national_sql() -> str:
    return f"""
        SELECT
            brewery_type,
            SUM(count)                                                AS total_count,
            ROUND(SUM(count) * 100.0 / NULLIF(SUM(SUM(count)) OVER (), 0), 2) AS pct_of_national
        FROM {fq('gold_brewery_type_by_state')}
        GROUP BY brewery_type
        ORDER BY total_count DESC
    """


def brewery_types_by_state_sql() -> str:
    return f"""
        SELECT
            state_key,
            state_name,
            brewery_type,
            count,
            pct_of_state_total
        FROM {fq('gold_brewery_type_by_state')}
        ORDER BY state_name, count DESC
    """


# ---------------------------------------------------------------------------
# Climate correlation
# ---------------------------------------------------------------------------

def climate_correlation_sql() -> str:
    return f"""
        SELECT *
        FROM {fq('gold_climate_beer_correlation')}
        ORDER BY state_name
    """


# ---------------------------------------------------------------------------
# Production trend
# ---------------------------------------------------------------------------

def production_trend_sql() -> str:
    return f"""
        SELECT *
        FROM {fq('gold_national_production_trend')}
        ORDER BY 1
    """
