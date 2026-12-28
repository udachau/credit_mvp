from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AppError, ErrorKind
from app.db.models import UserRole
from app.db.session import Database
from app.ml.artifact import Predictor
from app.repositories.metrics import MetricsRepository
from app.repositories.predictions import PredictionRepository
from app.repositories.users import UserRepository
from app.schemas.auth import AuthenticatedUser
from app.services.auth import AuthService
from app.services.history import HistoryService
from app.services.prediction import PredictionService
from app.services.stats import StatsService

bearer = HTTPBearer(auto_error=False, bearerFormat="JWT", description="Токен из POST /auth/token")


def get_session(request: Request) -> Iterator[Session]:
    db: Database = request.app.state.db
    with db.sessions() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def auth_service(request: Request, session: SessionDep) -> AuthService:
    settings: Settings = request.app.state.settings
    return AuthService(UserRepository(session), settings)


AuthDep = Annotated[AuthService, Depends(auth_service)]


def get_current_user(
    auth: AuthDep, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> AuthenticatedUser:
    if credentials is None:
        raise AppError(ErrorKind.AUTHENTICATION_REQUIRED)
    return auth.authenticate(credentials.credentials)


CurrentUser = Annotated[AuthenticatedUser, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> AuthenticatedUser:
    if user.role != UserRole.ADMIN:
        raise AppError(ErrorKind.PERMISSION_DENIED)
    return user


def get_predictor(request: Request) -> Predictor:
    predictor: Predictor | None = request.app.state.predictor
    if predictor is None:
        raise AppError(ErrorKind.MODEL_UNAVAILABLE)
    return predictor


def prediction_service(
    session: SessionDep, predictor: Annotated[Predictor, Depends(get_predictor)]
) -> PredictionService:
    return PredictionService(PredictionRepository(session), predictor)


def history_service(session: SessionDep) -> HistoryService:
    return HistoryService(PredictionRepository(session))


def stats_service(session: SessionDep) -> StatsService:
    return StatsService(MetricsRepository(session))


AdminUser = Annotated[AuthenticatedUser, Depends(require_admin)]
PredictionDep = Annotated[PredictionService, Depends(prediction_service)]
HistoryDep = Annotated[HistoryService, Depends(history_service)]
StatsDep = Annotated[StatsService, Depends(stats_service)]
