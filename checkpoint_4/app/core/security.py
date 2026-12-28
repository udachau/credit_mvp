from datetime import UTC, datetime

import jwt
from pwdlib import PasswordHash
from pydantic import ValidationError

from app.core.config import Settings
from app.core.exceptions import AppError, ErrorKind
from app.schemas.auth import TokenPayload, TokenResponse

passwords = PasswordHash.recommended()


def issue_token(user_id: int, settings: Settings) -> TokenResponse:
    now = int(datetime.now(UTC).timestamp())
    ttl = settings.jwt_expire_minutes * 60
    payload = TokenPayload(sub=str(user_id), iat=now, exp=now + ttl)
    token = jwt.encode(
        payload.model_dump(), settings.jwt_secret_key.get_secret_value(), algorithm="HS256"
    )
    return TokenResponse(access_token=token, expires_in=ttl)


def read_token(token: str, settings: Settings) -> int:
    try:
        data = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]},
        )
        payload = TokenPayload.model_validate(data)
    except jwt.ExpiredSignatureError as exc:
        raise AppError(ErrorKind.TOKEN_EXPIRED) from exc
    except (jwt.InvalidTokenError, ValidationError, TypeError, ValueError, OverflowError) as exc:
        raise AppError(ErrorKind.INVALID_TOKEN) from exc
    user_id = int(payload.sub)
    if user_id > 2147483647 or payload.exp <= payload.iat:
        raise AppError(ErrorKind.INVALID_TOKEN)
    return user_id
