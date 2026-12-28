from fastapi import APIRouter, Response

from app.api.dependencies import AuthDep
from app.api.exception_handlers import errors
from app.schemas.auth import LoginRequest, TokenResponse

router = APIRouter(tags=["Authentication"])


@router.post("/auth/token", summary="Войти и получить JWT", responses=errors(401, 422, 503))
def login(body: LoginRequest, service: AuthDep, response: Response) -> TokenResponse:
    response.headers["Cache-Control"] = "no-store"
    return service.login(body)
