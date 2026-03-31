from __future__ import annotations

from fastapi import APIRouter

from backend.routes.health import router as health_router
from backend.routes.overview import router as overview_router
from backend.routes.states import router as states_router
from backend.routes.breweries import router as breweries_router
from backend.routes.climate import router as climate_router

router = APIRouter(prefix="/v1")
router.include_router(health_router)
router.include_router(overview_router)
router.include_router(states_router)
router.include_router(breweries_router)
router.include_router(climate_router)
