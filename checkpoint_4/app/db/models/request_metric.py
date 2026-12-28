from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Double,
    Identity,
    Index,
    SmallInteger,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class RequestMetric(Base):
    __tablename__ = "request_metrics"
    __table_args__ = (
        CheckConstraint("status_code BETWEEN 100 AND 599", name="ck_http_status"),
        CheckConstraint("duration_ms >= 0 AND duration_ms < 'Infinity'", name="ck_duration"),
        Index("ix_metrics_route_time", "route", "method", "started_at"),
    )
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    method: Mapped[str] = mapped_column(String(10))
    route: Mapped[str] = mapped_column(String(255))
    status_code: Mapped[int] = mapped_column(SmallInteger)
    duration_ms: Mapped[float] = mapped_column(Double)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
