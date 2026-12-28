from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Double,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        CheckConstraint("application_id >= 0", name="ck_application_id"),
        CheckConstraint("default_probability BETWEEN 0 AND 1", name="ck_probability"),
        CheckConstraint(
            "inference_time_ms >= 0 AND inference_time_ms < 'Infinity'", name="ck_time"
        ),
        CheckConstraint("total_features > 0", name="ck_total"),
        CheckConstraint("missing_features BETWEEN 0 AND total_features", name="ck_missing"),
        CheckConstraint(
            "fallback_categories_count BETWEEN 0 AND total_features - missing_features",
            name="ck_fallback",
        ),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    application_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    default_probability: Mapped[float] = mapped_column(Double)
    model_version: Mapped[str] = mapped_column(String(128))
    inference_time_ms: Mapped[float] = mapped_column(Double)
    total_features: Mapped[int]
    missing_features: Mapped[int]
    fallback_categories_count: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


Index(
    "ix_predictions_owner_time",
    Prediction.user_id,
    Prediction.created_at.desc(),
    Prediction.id.desc(),
)
Index("ix_predictions_time", Prediction.created_at.desc(), Prediction.id.desc())
