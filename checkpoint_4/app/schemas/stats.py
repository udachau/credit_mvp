from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.history import Period


class StatsFilters(Period):
    path: str | None = Field(None, min_length=1, max_length=255, pattern="^/")
    method: Literal["GET", "POST", "DELETE"] | None = None


class LatencyStats(BaseModel):
    mean: float | None = None
    min: float | None = None
    max: float | None = None
    p50: float | None = None
    p90: float | None = None
    p95: float | None = None
    p99: float | None = None


class Summary(BaseModel):
    total_requests: int
    successful_requests: int
    redirects: int
    client_errors: int
    server_errors: int
    response_time_ms: LatencyStats
    successful_response_time_ms: LatencyStats


class EndpointStats(Summary):
    method: str
    path: str


class StatsResponse(Summary):
    endpoints: list[EndpointStats]
