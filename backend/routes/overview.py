from __future__ import annotations

import logging

from cachetools import TTLCache
from fastapi import APIRouter, Request

from backend.core.errors import DatabricksNotConfigured, DatabricksPermissionError, http_error
from backend.db.client import DatabricksSqlClient
from backend.db.queries import overview_kpis_sql
from backend.models.common import OverviewKpis
from backend.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["overview"])

_kpi_cache: TTLCache[str, OverviewKpis] = TTLCache(maxsize=4, ttl=get_settings().kpi_cache_ttl_seconds)


@router.get("/overview", response_model=OverviewKpis)
def get_overview(request: Request) -> OverviewKpis:
    cache_key = "overview_kpis"
    cached = _kpi_cache.get(cache_key)
    if cached is not None:
        logger.info("Cache hit for overview KPIs")
        return cached

    settings = get_settings()
    db = DatabricksSqlClient(settings)
    try:
        result = db.fetch_all(overview_kpis_sql())
        if not result.rows:
            return OverviewKpis()
        row = result.rows[0]
        kpis = OverviewKpis(
            total_breweries=int(row.get("total_breweries", 0) or 0),
            total_states=int(row.get("total_states", 0) or 0),
            avg_breweries_per_100k=float(row.get("avg_breweries_per_100k") or 0),
            total_economic_impact=None,
            total_production_barrels=None,
            avg_gallons_per_adult=None,
        )
        _kpi_cache[cache_key] = kpis
        return kpis
    except DatabricksNotConfigured:
        raise http_error(status_code=503, code="NOT_CONFIGURED", message="Databricks SQL warehouse is not configured.")
    except DatabricksPermissionError as exc:
        raise http_error(status_code=403, code="PERMISSION_DENIED", message=str(exc))
    except Exception:
        rid = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled error in get_overview [request_id=%s]", rid)
        raise http_error(status_code=500, code="DB_ERROR", message="Failed to fetch overview KPIs.", details={"request_id": rid})
