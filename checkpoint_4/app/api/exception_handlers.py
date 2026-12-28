from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as DatabaseTimeout
from starlette.exceptions import HTTPException

from app.core.exceptions import AppError
from app.core.logging import log
from app.schemas.errors import ErrorInfo, ErrorResponse, ValidationIssue

DESCRIPTIONS = {
    400: "Противоречивые фильтры",
    401: "Требуется авторизация",
    403: "Только для администратора",
    404: "Запись не найдена",
    422: "Неверные параметры",
    500: "Внутренняя ошибка",
    503: "Компонент сервиса недоступен",
}


def errors(*codes: int) -> dict[int | str, dict[str, object]]:
    return {code: {"model": ErrorResponse, "description": DESCRIPTIONS[code]} for code in codes}


def response(request: Request, status: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorInfo(code=code, message=message, request_id=request.state.request_id)
    )
    return JSONResponse(
        status_code=status,
        content=body.model_dump(mode="json", exclude_none=True),
        headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
    )


def register_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        issues = exc.errors()
        details = [
            ValidationIssue(field=".".join(map(str, e["loc"])), message=e["msg"])
            for e in issues[:20]
        ]
        body = ErrorResponse(
            error=ErrorInfo(
                code="VALIDATION_ERROR",
                request_id=request.state.request_id,
                message="Некорректные входные данные",
                details=details,
                errors_count=len(issues),
                truncated=len(issues) > 20,
            )
        )
        return JSONResponse(status_code=422, content=body.model_dump(mode="json"))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        result = response(request, exc.status_code, "HTTP_ERROR", str(exc.detail))
        if exc.headers:
            result.headers.update(exc.headers)
        return result

    @app.exception_handler(AppError)
    async def application_error(request: Request, exc: AppError) -> JSONResponse:
        status, message = exc.kind.value
        if status >= 500:
            log.error(
                exc.kind.name,
                extra={
                    "request_id": request.state.request_id,
                    "error_type": type(exc.__cause__).__name__,
                },
            )
        return response(request, status, exc.kind.name, message)

    @app.exception_handler(OperationalError)
    @app.exception_handler(InterfaceError)
    @app.exception_handler(DatabaseTimeout)
    async def database_error(request: Request, exc: Exception) -> JSONResponse:
        log.error(
            "database_unavailable",
            extra={"request_id": request.state.request_id, "error_type": type(exc).__name__},
        )
        return response(request, 503, "DATABASE_UNAVAILABLE", "База данных недоступна")

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.error(
            "internal_error",
            extra={"request_id": request.state.request_id, "error_type": type(exc).__name__},
        )
        return response(request, 500, "INTERNAL_ERROR", "Внутренняя ошибка сервиса")
