from fastapi import APIRouter, Request, Response
from sqlalchemy.exc import SQLAlchemyError

from app.api.dependencies import SessionDep
from app.db.session import schema_ready
from app.schemas.system import Checks, HealthResponse, ServiceInfo

router = APIRouter(tags=["System"])


@router.get("/info", summary="Назначение сервиса, версия и качество модели")
def info(request: Request) -> ServiceInfo:
    data: ServiceInfo = request.app.state.info
    return data


@router.get(
    "/health",
    summary="Проверка готовности базы и модели",
    responses={503: {"model": HealthResponse, "description": "Сервис не готов"}},
)
def health(request: Request, response: Response, session: SessionDep) -> HealthResponse:
    try:
        database = schema_ready(session, request.app.state.expected_heads)
    except SQLAlchemyError:
        database = False
    model = request.app.state.predictor is not None
    ready = database and model
    if not ready:
        response.status_code = 503
    return HealthResponse(
        status="healthy" if ready else "unhealthy",
        checks=Checks(database="ok" if database else "error", model="ok" if model else "error"),
    )
