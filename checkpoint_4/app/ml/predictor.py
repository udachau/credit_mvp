import math
from time import perf_counter_ns

from scipy.special import expit

from app.ml.artifact import ModelArtifact, PredictionResult
from app.ml.preprocessing import encode_categories, prepare_numeric
from app.schemas.features import ApplicationFeatures


class CreditRiskPredictor:
    def __init__(self, artifact: ModelArtifact) -> None:
        self.artifact = artifact

    def predict(self, features: ApplicationFeatures) -> PredictionResult:
        started = perf_counter_ns()
        a = self.artifact
        numeric = prepare_numeric(features, a)
        indices, fallback = encode_categories(features, a)
        split = len(numeric)
        projection = numeric @ a.directions[:split]
        projection += a.directions[split:][indices].sum(axis=0)
        projection -= a.offset
        logit = float(projection @ a.coefficients + a.intercept)
        if not math.isfinite(logit):
            raise ArithmeticError("Некорректный результат модели")
        return PredictionResult(
            probability=float(expit(logit)),
            model_version=a.info.version,
            total_features=a.info.feature_count,
            missing_features=sum(x is None for x in features.__dict__.values()),
            fallback_categories_count=fallback,
            inference_time_ms=(perf_counter_ns() - started) / 1e6,
        )
