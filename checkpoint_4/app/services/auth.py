from functools import lru_cache
from secrets import token_hex

from app.core.config import Settings
from app.core.exceptions import AppError, ErrorKind
from app.core.security import issue_token, passwords, read_token
from app.repositories.users import UserRepository
from app.schemas.auth import AuthenticatedUser, LoginRequest, TokenResponse


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    return passwords.hash(token_hex(32))


class AuthService:
    def __init__(self, users: UserRepository, settings: Settings):
        self.users = users
        self.settings = settings

    def login(self, request: LoginRequest) -> TokenResponse:
        with self.users.session.begin():
            user = self.users.get_by_username(request.username)
        password_hash = user.password_hash if user else dummy_hash()
        valid = passwords.verify(request.password.get_secret_value(), password_hash)
        if user is None or not valid or not user.is_active:
            raise AppError(ErrorKind.INVALID_CREDENTIALS)
        return issue_token(user.id, self.settings)

    def authenticate(self, token: str) -> AuthenticatedUser:
        user_id = read_token(token, self.settings)
        with self.users.session.begin():
            user = self.users.get_by_id(user_id)
            if user is None or not user.is_active:
                raise AppError(ErrorKind.INVALID_TOKEN)
            return AuthenticatedUser.model_validate(user)
