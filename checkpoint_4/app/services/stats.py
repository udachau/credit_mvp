from sqlalchemy.engine import RowMapping

from app.core.exceptions import AppError, ErrorKind
from app.repositories.metrics import MetricsRepository
from app.schemas.stats import EndpointStats, LatencyStats, StatsFilters, StatsResponse, Summary


def latency(row: RowMapping, prefix: str = "") -> LatencyStats:
    times = row[prefix + "percentiles"]
    if times is None:
        return LatencyStats()
    return LatencyStats(
        mean=row[prefix + "mean"],
        min=row[prefix + "min"],
        max=row[prefix + "max"],
        p50=times[0],
        p90=times[1],
        p95=times[2],
        p99=times[3],
    )


def summarize(row: RowMapping) -> Summary:
    return Summary(
        total_requests=row["total_requests"],
        successful_requests=row["successful_requests"],
        redirects=row["redirects"],
        client_errors=row["client_errors"],
        server_errors=row["server_errors"],
        response_time_ms=latency(row),
        successful_response_time_ms=latency(row, "ok_"),
    )


class StatsService:
    def __init__(self, repo: MetricsRepository):
        self.repo = repo

    def get(self, filters: StatsFilters) -> StatsResponse:
        if not filters.valid_period():
            raise AppError(ErrorKind.INVALID_FILTERS)
        with self.repo.session.begin():
            rows = self.repo.aggregate(filters)
        total = next(row for row in rows if row["route"] is None)
        endpoints = [
            EndpointStats(method=r["method"], path=r["route"], **summarize(r).model_dump())
            for r in rows
            if r["route"] is not None
        ]
        return StatsResponse(**summarize(total).model_dump(), endpoints=endpoints)
