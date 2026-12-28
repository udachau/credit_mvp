from uuid import UUID

from pydantic import BaseModel


class ValidationIssue(BaseModel):
    field: str
    message: str


class ErrorInfo(BaseModel):
    code: str
    message: str
    request_id: UUID
    details: list[ValidationIssue] | None = None
    errors_count: int | None = None
    truncated: bool | None = None


class ErrorResponse(BaseModel):
    error: ErrorInfo
