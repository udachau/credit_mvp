import math

from app.core.exceptions import AppError, ErrorKind
from app.db.models import Prediction
from app.ml.artifact import Predictor
from app.repositories.predictions import PredictionRepository
from app.schemas.prediction import DataQuality, PredictionRequest, PredictionResponse


def response_for(row: Prediction) -> PredictionResponse:
    return PredictionResponse(
        prediction_id=row.id,
        application_id=row.application_id,
        default_probability=row.default_probability,
        model_version=row.model_version,
        created_at=row.created_at,
        data_quality=DataQuality(
            total_features=row.total_features,
            missing_features=row.missing_features,
            missing_ratio=row.missing_features / row.total_features,
            fallback_categories_count=row.fallback_categories_count,
        ),
    )


class PredictionService:
    def __init__(self, repository: PredictionRepository, predictor: Predictor):
        self.repository = repository
        self.predictor = predictor

    def predict(self, request: PredictionRequest, user_id: int) -> PredictionResponse:
        try:
            result = self.predictor.predict(request.features)
        except Exception as exc:
            raise AppError(ErrorKind.PREDICTION_ERROR) from exc
        if not 0 <= result.probability <= 1 or not math.isfinite(result.inference_time_ms):
            raise AppError(ErrorKind.PREDICTION_ERROR)
        row = Prediction(
            user_id=user_id,
            application_id=request.application_id,
            default_probability=result.probability,
            model_version=result.model_version,
            inference_time_ms=result.inference_time_ms,
            total_features=result.total_features,
            missing_features=result.missing_features,
            fallback_categories_count=result.fallback_categories_count,
        )
        with self.repository.session.begin():
            self.repository.create(row)
            return response_for(row)
