from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from starlette.types import ASGIApp

from app.api.exception_handlers import register_handlers
from app.api.router import router
from app.api.routes.predictions import EXAMPLES
from app.core.config import ROOT, VERSION, Settings
from app.core.logging import configure_logging, log
from app.db.session import Database, get_expected_heads
from app.middleware.metrics import MetricsMiddleware
from app.ml.loader import load_artifact
from app.ml.predictor import CreditRiskPredictor
from app.schemas.prediction import PredictionRequest
from app.schemas.system import ServiceInfo

DESCRIPTION = "Оценка риска дефолта для приоритизации ручной проверки заявок Home Credit."


class ScoringAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        schema = super().openapi()
        content = schema["paths"]["/forward"]["post"]["requestBody"]["content"]
        content["application/json"]["examples"] = EXAMPLES
        return schema

    def build_middleware_stack(self) -> ASGIApp:
        return MetricsMiddleware(super().build_middleware_stack())


def create_app(config: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(api: FastAPI) -> AsyncIterator[None]:
        settings = config or Settings()
        configure_logging(settings.log_level)
        db = Database(settings)
        api.state.db = db
        api.state.settings = settings
        try:
            api.state.expected_heads = get_expected_heads()
            log.info("loading_model")
            artifact = load_artifact(
                ROOT / settings.model_path, ROOT / settings.model_metadata_path
            )
            predictor = CreditRiskPredictor(artifact)
            sample = PredictionRequest.model_validate_json(
                (ROOT / "examples/application_02.json").read_bytes()
            )
            predictor.predict(sample.features)
            api.state.predictor = predictor
            api.state.info = ServiceInfo(
                name=settings.app_name,
                version=VERSION,
                description=DESCRIPTION,
                model=artifact.info,
                evaluation=artifact.evaluation,
            )
            log.info("model_ready", extra={"model_version": artifact.info.version})
            yield
        finally:
            api.state.predictor = None
            db.close()
            log.info("shutdown")

    api = ScoringAPI(
        title="Credit Risk Scoring API", description=DESCRIPTION, version=VERSION, lifespan=lifespan
    )
    register_handlers(api)
    api.include_router(router)
    return api


app = create_app()
