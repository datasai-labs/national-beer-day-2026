from __future__ import annotations

import logging

from fastapi import APIRouter, Request

from backend.core.errors import DatabricksNotConfigured, DatabricksPermissionError, http_error
from backend.db.client import DatabricksSqlClient
from backend.db.queries import climate_correlation_sql
from backend.models.common import ClimateCorrelation
from backend.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["climate"])


@router.get("/climate/correlation", response_model=list[ClimateCorrelation])
def climate_correlation(request: Request) -> list[ClimateCorrelation]:
    settings = get_settings()
    db = DatabricksSqlClient(settings)
    try:
        result = db.fetch_all(climate_correlation_sql())
        return [ClimateCorrelation(**row) for row in result.rows]
    except DatabricksNotConfigured:
        raise http_error(status_code=503, code="NOT_CONFIGURED", message="Databricks SQL warehouse is not configured.")
    except DatabricksPermissionError as exc:
        raise http_error(status_code=403, code="PERMISSION_DENIED", message=str(exc))
    except Exception:
        rid = getattr(request.state, "request_id", "unknown")
        logger.exception("Unhandled error in climate_correlation [request_id=%s]", rid)
        raise http_error(
            status_code=500, code="DB_ERROR", message="Failed to fetch climate correlation data.", details={"request_id": rid}
        )
