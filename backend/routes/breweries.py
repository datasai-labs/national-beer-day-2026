from __future__ import annotations

import logging

from fastapi import APIRouter, Request

from backend.core.errors import DatabricksNotConfigured, DatabricksPermissionError, http_error
from backend.db.client import DatabricksSqlClient
from backend.db.queries import brewery_types_by_state_sql, brewery_types_national_sql
from backend.models.common import BreweryTypeByState, BreweryTypeNational
from backend.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["breweries"])


@router.get("/brewery-types", response_model=list[BreweryTypeNational])
def brewery_types_national(request: Request) -> list[BreweryTypeNational]:
    settings = get_settings()
    db = DatabricksSqlClient(settings)
    try:
        result = db.fetch_all(brewery_types_national_sql())
        return [BreweryTypeNational(**row) for row in result.rows]
    except DatabricksNotConfigured:
        raise http_error(status_code=503, code="NOT_CONFIGURED", message="Databricks SQL warehouse is not configured.")
    except DatabricksPermissionError as exc:
        raise http_error(status_code=403, code="PERMISSION_DENIED", message=str(exc))
    except Exception:
        rid = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled error in brewery_types_national [request_id=%s]", rid)
        raise http_error(
            status_code=500, code="DB_ERROR", message="Failed to fetch national brewery types.", details={"request_id": rid}
        )


@router.get("/brewery-types/by-state", response_model=list[BreweryTypeByState])
def brewery_types_by_state(request: Request) -> list[BreweryTypeByState]:
    settings = get_settings()
    db = DatabricksSqlClient(settings)
    try:
        result = db.fetch_all(brewery_types_by_state_sql())
        return [BreweryTypeByState(**row) for row in result.rows]
    except DatabricksNotConfigured:
        raise http_error(status_code=503, code="NOT_CONFIGURED", message="Databricks SQL warehouse is not configured.")
    except DatabricksPermissionError as exc:
        raise http_error(status_code=403, code="PERMISSION_DENIED", message=str(exc))
    except Exception:
        rid = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled error in brewery_types_by_state [request_id=%s]", rid)
        raise http_error(
            status_code=500, code="DB_ERROR", message="Failed to fetch brewery types by state.", details={"request_id": rid}
        )
