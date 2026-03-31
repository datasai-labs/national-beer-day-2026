from __future__ import annotations

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class HealthResponse(BaseModel):
    status: str
    configured: bool
    catalog: str
    schema_name: str


class OverviewKpis(BaseModel):
    total_breweries: int = 0
    total_states: int = 0
    avg_breweries_per_100k: Optional[float] = None
    total_economic_impact: Optional[float] = None
    total_production_barrels: Optional[int] = None
    avg_gallons_per_adult: Optional[float] = None


class StateSummary(BaseModel):
    model_config = {"extra": "allow"}

    state_key: str
    state_name: Optional[str] = None
    brewery_count: int = 0
    type_variety: Optional[int] = None
    craft_breweries: Optional[int] = None
    economic_impact_million_usd: Optional[float] = None
    production_barrels: Optional[int] = None
    gallons_per_21plus_adult: Optional[float] = None
    population_total: Optional[int] = None
    state_fips: Optional[str] = None
    avg_temp_f: Optional[float] = None
    max_temp_f: Optional[float] = None
    min_temp_f: Optional[float] = None
    annual_precip_inches: Optional[float] = None
    breweries_per_100k: Optional[float] = None
    production_per_capita: Optional[float] = None
    economic_impact_per_capita: Optional[float] = None
    beer_tier: Optional[str] = None
    ai_insight: Optional[str] = None


class StateTopItem(BaseModel):
    model_config = {"extra": "allow"}

    state_key: str
    state_name: Optional[str] = None


class BreweryTypeNational(BaseModel):
    brewery_type: str
    total_count: int = 0
    pct_of_national: float = 0.0


class BreweryTypeByState(BaseModel):
    state_key: str
    state_name: str
    brewery_type: str
    count: int = 0
    pct_of_state_total: float = 0.0


class ClimateCorrelation(BaseModel):
    model_config = {"extra": "allow"}

    state_key: str
    state_name: Optional[str] = None
    brewery_count: Optional[int] = None
    breweries_per_100k: Optional[float] = None
    population_total: Optional[int] = None
    economic_impact_million_usd: Optional[float] = None
    economic_impact_per_capita: Optional[float] = None
    production_barrels: Optional[int] = None
    production_per_capita: Optional[float] = None
    gallons_per_21plus_adult: Optional[float] = None
    avg_temp_f: Optional[float] = None
    max_temp_f: Optional[float] = None
    min_temp_f: Optional[float] = None
    annual_precip_inches: Optional[float] = None


class PageResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class ErrorPayload(BaseModel):
    code: str
    message: str
    details: Optional[dict[str, Any]] = None
