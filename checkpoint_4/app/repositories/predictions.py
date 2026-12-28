from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import Prediction
from app.schemas.history import HistoryFilters


class PredictionRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, row: Prediction) -> None:
        self.session.add(row)
        self.session.flush()

    def get_by_id(self, prediction_id: UUID, owner: int | None) -> Prediction | None:
        query = select(Prediction).where(Prediction.id == prediction_id)
        if owner is not None:
            query = query.where(Prediction.user_id == owner)
        return self.session.scalar(query)

    def page(self, f: HistoryFilters, owner: int | None) -> tuple[Sequence[Prediction], int]:
        p = Prediction
        query = select(p)
        if owner is not None:
            query = query.where(p.user_id == owner)
        if f.application_id is not None:
            query = query.where(p.application_id == f.application_id)
        if f.model_version is not None:
            query = query.where(p.model_version == f.model_version)
        if f.min_probability is not None:
            query = query.where(p.default_probability >= f.min_probability)
        if f.max_probability is not None:
            query = query.where(p.default_probability <= f.max_probability)
        if f.date_from is not None:
            query = query.where(p.created_at >= f.date_from)
        if f.date_to is not None:
            query = query.where(p.created_at < f.date_to)
        sort = {
            "created_at": p.created_at,
            "application_id": p.application_id,
            "default_probability": p.default_probability,
        }[f.sort_by]
        primary = sort.asc() if f.order == "asc" else sort.desc()
        secondary = p.id.asc() if f.order == "asc" else p.id.desc()
        total = self.session.scalar(select(func.count()).select_from(query.subquery())) or 0
        page = query.order_by(primary.nulls_last(), secondary).offset(f.offset).limit(f.limit)
        return self.session.scalars(page).all(), total

    def delete_all(self) -> int:
        return self.session.connection().execute(delete(Prediction)).rowcount
