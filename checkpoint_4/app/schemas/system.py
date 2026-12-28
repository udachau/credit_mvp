from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Evaluation(BaseModel):
    test_rows: int = Field(gt=0)
    period_start: date
    period_end: date
    average_precision: float = Field(ge=0, le=1)
    roc_auc: float = Field(ge=0, le=1)


class Metadata(BaseModel):
    model_version: str
    sha256: str
    evaluation: Evaluation


class ModelInfo(BaseModel):
    name: str = "Logistic Regression"
    version: str
    dataset: str = "Home Credit"
    feature_count: int
    numeric_features: int
    categorical_features: int
    pca_components: int
    training_rows: int
    train_before: date
    calibration_status: str = "not_evaluated"


class ServiceInfo(BaseModel):
    name: str
    version: str
    description: str
    model: ModelInfo
    evaluation: Evaluation


class Checks(BaseModel):
    database: Literal["ok", "error"]
    model: Literal["ok", "error"]


class HealthResponse(BaseModel):
    status: Literal["healthy", "unhealthy"]
    checks: Checks
