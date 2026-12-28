from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.features import ApplicationFeatures

ApplicationId = Annotated[int, Field(ge=0, le=9223372036854775807)]
Probability = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    application_id: ApplicationId | None = None
    features: ApplicationFeatures


class DataQuality(BaseModel):
    total_features: int
    missing_features: int
    missing_ratio: float
    fallback_categories_count: int


class PredictionResponse(BaseModel):
    prediction_id: UUID
    application_id: int | None
    default_probability: Probability
    model_version: str
    data_quality: DataQuality
    created_at: datetime
