from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.db.models import UserRole


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    username: str = Field(min_length=1, max_length=64)
    password: SecretStr = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class TokenPayload(BaseModel):
    model_config = ConfigDict(strict=True)
    sub: str = Field(pattern=r"^[1-9][0-9]{0,9}$")
    iat: int
    exp: int


class AuthenticatedUser(BaseModel):
    model_config = ConfigDict(from_attributes=True, frozen=True)
    id: int
    username: str
    role: UserRole
