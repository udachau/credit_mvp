from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.exceptions import RequestValidationError

from app.api.dependencies import AdminUser, CurrentUser, HistoryDep
from app.api.exception_handlers import errors
from app.core.logging import log
from app.schemas.auth import AuthenticatedUser
from app.schemas.history import (
    HistoryDeleteResponse,
    HistoryDetail,
    HistoryFilters,
    HistoryResponse,
)

router = APIRouter(tags=["History"])


@router.get(
    "/history",
    summary="История прогнозов с фильтрами и пагинацией",
    description="Аналитик видит свои записи, администратор видит все. Конец периода исключён.",
    responses=errors(400, 401, 422, 503),
)
def history(
    filters: Annotated[HistoryFilters, Query()], user: CurrentUser, service: HistoryDep
) -> HistoryResponse:
    return service.page(filters, user)


@router.get(
    "/history/{prediction_id}",
    summary="Получить подробности прогноза",
    responses=errors(401, 404, 422, 503),
)
def detail(prediction_id: UUID, user: CurrentUser, service: HistoryDep) -> HistoryDetail:
    return service.get(prediction_id, user)


async def deletion_authorization(request: Request, user: AdminUser) -> AuthenticatedUser:
    if request.query_params:
        raise RequestValidationError(
            [{"loc": ("query",), "msg": "Фильтры удаления запрещены", "type": "extra_forbidden"}]
        )
    async for chunk in request.stream():
        if chunk:
            raise RequestValidationError(
                [{"loc": ("body",), "msg": "Тело запроса запрещено", "type": "extra_forbidden"}]
            )
    return user


@router.delete(
    "/history",
    summary="Удалить всю историю всех пользователей",
    description="Только для администратора. Без параметров и тела. Статистика сохранится.",
    responses=errors(401, 403, 422, 503),
)
def clear_history(
    request: Request,
    user: Annotated[AuthenticatedUser, Depends(deletion_authorization)],
    service: HistoryDep,
) -> HistoryDeleteResponse:
    result = service.clear()
    log.warning(
        "history_deleted",
        extra={
            "actor_id": user.id,
            "request_id": request.state.request_id,
            "deleted_count": result.deleted_count,
        },
    )
    return result
