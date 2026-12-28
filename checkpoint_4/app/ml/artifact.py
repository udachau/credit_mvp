from dataclasses import dataclass
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from app.schemas.features import ApplicationFeatures
from app.schemas.system import Evaluation, ModelInfo

Vector = NDArray[np.float32]


class Scaler(Protocol):
    n_features_in_: int
    scale_: NDArray[np.float64]
    mean_: NDArray[np.float64]

    def transform(self, data: Vector) -> Vector: ...


@dataclass(frozen=True, slots=True)
class ModelArtifact:
    info: ModelInfo
    evaluation: Evaluation
    numeric_columns: tuple[str, ...]
    categorical_columns: tuple[str, ...]
    amount_indices: NDArray[np.intp]
    medians: Vector
    scaler: Scaler
    category_maps: tuple[dict[str, int], ...]
    category_defaults: tuple[int, ...]
    one_hot_width: int
    directions: Vector
    offset: Vector
    coefficients: NDArray[np.float64]
    intercept: float


@dataclass(frozen=True, slots=True)
class PredictionResult:
    probability: float
    model_version: str
    total_features: int
    missing_features: int
    fallback_categories_count: int
    inference_time_ms: float


class Predictor(Protocol):
    def predict(self, features: ApplicationFeatures) -> PredictionResult: ...
