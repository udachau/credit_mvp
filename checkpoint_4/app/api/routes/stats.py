from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CurrentUser, StatsDep
from app.api.exception_handlers import errors
from app.schemas.stats import StatsFilters, StatsResponse

router = APIRouter(tags=["Statistics"])


@router.get(
    "/stats",
    summary="Статистика вызовов и квантили в миллисекундах",
    description="Общая статистика всех пользователей. Конец периода исключён.",
    responses=errors(400, 401, 422, 503),
)
def stats(
    filters: Annotated[StatsFilters, Query()], user: CurrentUser, service: StatsDep
) -> StatsResponse:
    return service.get(filters)
