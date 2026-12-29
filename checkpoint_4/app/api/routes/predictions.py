import json

from fastapi import APIRouter
from fastapi.openapi.models import Example

from app.api.dependencies import CurrentUser, PredictionDep
from app.api.exception_handlers import errors
from app.core.config import ROOT
from app.schemas.prediction import PredictionRequest, PredictionResponse

router = APIRouter(tags=["Predictions"])
EXAMPLES: dict[str, Example] = {
    path.stem: {
        "summary": "invalid_application (422)" if path.stem == "invalid_application" else path.stem,
        "value": json.loads(path.read_text(encoding="utf-8")),
    }
    for path in sorted((ROOT / "examples").glob("*.json"))
}


@router.post(
    "/forward",
    summary="Оценить риск дефолта и сохранить результат",
    description=(
        "Все 349 ключей обязательны. Для пропусков передавайте null. "
        "Внутренний маркер `__MISSING__` в категориях запрещён."
    ),
    responses=errors(401, 422, 500, 503),
)
def forward(
    body: PredictionRequest,
    user: CurrentUser,
    service: PredictionDep,
) -> PredictionResponse:
    return service.predict(body, user.id)
