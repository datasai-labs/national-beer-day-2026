from __future__ import annotations

import logging

from fastapi import APIRouter, Query, Request

from backend.core.errors import DatabricksNotConfigured, DatabricksPermissionError, http_error
from backend.db.client import DatabricksSqlClient
from backend.db.queries import states_list_sql, states_top_sql
from backend.models.common import StateSummary, StateTopItem
from backend.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["states"])


@router.get("/states", response_model=list[StateSummary])
def list_states(request: Request) -> list[StateSummary]:
    settings = get_settings()
    db = DatabricksSqlClient(settings)
    try:
        result = db.fetch_all(states_list_sql())
        return [StateSummary(**row) for row in result.rows]
    except DatabricksNotConfigured:
        raise http_error(status_code=503, code="NOT_CONFIGURED", message="Databricks SQL warehouse is not configured.")
    except DatabricksPermissionError as exc:
        raise http_error(status_code=403, code="PERMISSION_DENIED", message=str(exc))
    except Exception:
        rid = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled error in list_states [request_id=%s]", rid)
        raise http_error(status_code=500, code="DB_ERROR", message="Failed to fetch states list.", details={"request_id": rid})


@router.get("/states/top", response_model=list[StateSummary])
def top_states(
    request: Request,
    metric: str = Query(default="breweries_per_100k", description="Metric to rank states by"),
    limit: int = Query(default=10, ge=1, le=50, description="Number of top states to return"),
) -> list[StateSummary]:
    settings = get_settings()
    db = DatabricksSqlClient(settings)
    try:
        sql, params = states_top_sql(metric, limit)
        result = db.fetch_all(sql, params)
        return [StateSummary(**row) for row in result.rows]
    except ValueError as exc:
        raise http_error(status_code=400, code="BAD_REQUEST", message=str(exc))
    except DatabricksNotConfigured:
        raise http_error(status_code=503, code="NOT_CONFIGURED", message="Databricks SQL warehouse is not configured.")
    except DatabricksPermissionError as exc:
        raise http_error(status_code=403, code="PERMISSION_DENIED", message=str(exc))
    except Exception as exc:
        err_msg = str(exc)
        if "UNRESOLVED_COLUMN" in err_msg:
            logger.warning("Metric '%s' not available in gold table — returning empty", metric)
            return []
        rid = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled error in top_states [request_id=%s]", rid)
        raise http_error(status_code=500, code="DB_ERROR", message="Failed to fetch top states.", details={"request_id": rid})
