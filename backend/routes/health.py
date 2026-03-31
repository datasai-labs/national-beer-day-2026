from __future__ import annotations

from fastapi import APIRouter

from backend.models.common import HealthResponse
from backend.settings import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    s = get_settings()
    return HealthResponse(
        status="ok",
        configured=s.configured,
        catalog=s.databricks_catalog,
        schema_name=s.databricks_schema,
    )
