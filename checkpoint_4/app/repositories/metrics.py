from collections.abc import Sequence

from sqlalchemy import func, literal, select, tuple_
from sqlalchemy.dialects.postgresql import ARRAY, DOUBLE_PRECISION
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session

from app.db.models import RequestMetric
from app.schemas.stats import StatsFilters


class MetricsRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, event: RequestMetric) -> None:
        self.session.add(event)

    def aggregate(self, filters: StatsFilters) -> Sequence[RowMapping]:
        metric = RequestMetric
        code = metric.status_code
        duration = metric.duration_ms
        ok = code.between(200, 299)
        fractions = literal([0.5, 0.9, 0.95, 0.99], type_=ARRAY(DOUBLE_PRECISION))
        percentiles = func.percentile_cont(fractions).within_group(duration)
        stmt = select(
            metric.method,
            metric.route,
            func.count().label("total_requests"),
            func.count().filter(ok).label("successful_requests"),
            func.count().filter(code.between(300, 399)).label("redirects"),
            func.count().filter(code.between(400, 499)).label("client_errors"),
            func.count().filter(code.between(500, 599)).label("server_errors"),
            func.avg(duration).label("mean"),
            func.min(duration).label("min"),
            func.max(duration).label("max"),
            percentiles.label("percentiles"),
            func.avg(duration).filter(ok).label("ok_mean"),
            func.min(duration).filter(ok).label("ok_min"),
            func.max(duration).filter(ok).label("ok_max"),
            percentiles.filter(ok).label("ok_percentiles"),
        )
        if filters.date_from is not None:
            stmt = stmt.where(metric.started_at >= filters.date_from)
        if filters.date_to is not None:
            stmt = stmt.where(metric.started_at < filters.date_to)
        if filters.path is not None:
            stmt = stmt.where(metric.route == filters.path)
        if filters.method is not None:
            stmt = stmt.where(metric.method == filters.method)
        stmt = stmt.group_by(func.grouping_sets(tuple_(), tuple_(metric.method, metric.route)))
        return (
            self.session.execute(stmt.order_by(metric.route.nulls_first(), metric.method))
            .mappings()
            .all()
        )
