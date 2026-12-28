from uuid import UUID

from app.core.exceptions import AppError, ErrorKind
from app.db.models import UserRole
from app.repositories.predictions import PredictionRepository
from app.schemas.auth import AuthenticatedUser
from app.schemas.history import (
    HistoryDeleteResponse,
    HistoryDetail,
    HistoryFilters,
    HistoryItem,
    HistoryResponse,
)
from app.services.prediction import response_for


def visible_owner(user: AuthenticatedUser) -> int | None:
    return None if user.role == UserRole.ADMIN else user.id


class HistoryService:
    def __init__(self, repository: PredictionRepository):
        self.repository = repository

    def page(self, f: HistoryFilters, user: AuthenticatedUser) -> HistoryResponse:
        if not f.valid_period() or (
            f.min_probability is not None
            and f.max_probability is not None
            and f.min_probability > f.max_probability
        ):
            raise AppError(ErrorKind.INVALID_FILTERS)
        with self.repository.session.begin():
            self.repository.session.connection(
                execution_options={"isolation_level": "REPEATABLE READ"}
            )
            rows, total = self.repository.page(f, visible_owner(user))
            return HistoryResponse(
                items=[HistoryItem.model_validate(row, from_attributes=True) for row in rows],
                total=total,
                limit=f.limit,
                offset=f.offset,
            )

    def get(self, prediction_id: UUID, user: AuthenticatedUser) -> HistoryDetail:
        with self.repository.session.begin():
            row = self.repository.get_by_id(prediction_id, visible_owner(user))
            if row is None:
                raise AppError(ErrorKind.PREDICTION_NOT_FOUND)
            return HistoryDetail(
                **response_for(row).model_dump(),
                user_id=row.user_id,
                inference_time_ms=row.inference_time_ms,
            )

    def clear(self) -> HistoryDeleteResponse:
        with self.repository.session.begin():
            return HistoryDeleteResponse(deleted_count=self.repository.delete_all())
