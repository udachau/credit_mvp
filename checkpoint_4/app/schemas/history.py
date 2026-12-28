from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.schemas.prediction import ApplicationId, PredictionResponse, Probability


class Period(BaseModel):
    model_config = ConfigDict(extra="forbid")
    date_from: AwareDatetime | None = None
    date_to: AwareDatetime | None = None

    def valid_period(self) -> bool:
        return self.date_from is None or self.date_to is None or self.date_from < self.date_to


class HistoryFilters(Period):
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0, le=9223372036854775807)
    application_id: ApplicationId | None = None
    model_version: str | None = Field(None, min_length=1, max_length=128, pattern=r"\S")
    min_probability: Probability | None = None
    max_probability: Probability | None = None
    sort_by: Literal["default_probability", "created_at", "application_id"] = "created_at"
    order: Literal["asc", "desc"] = "desc"


class HistoryItem(BaseModel):
    prediction_id: UUID = Field(validation_alias="id")
    application_id: int | None
    user_id: int
    default_probability: Probability
    model_version: str
    created_at: datetime


class HistoryDetail(PredictionResponse):
    user_id: int
    inference_time_ms: float


class HistoryResponse(BaseModel):
    items: list[HistoryItem]
    total: int
    limit: int
    offset: int


class HistoryDeleteResponse(BaseModel):
    deleted_count: int
