from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.0.0"
ROLE_PATTERN = r"^[a-z_][a-z0-9_]{0,62}$"


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", extra="ignore", hide_input_in_errors=True
    )
    postgres_host: str = Field(min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(min_length=1)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


class BootstrapSettings(DatabaseSettings):
    app_db_user: str = Field(pattern=ROLE_PATTERN)
    app_db_password: SecretStr = Field(min_length=16)
    migrator_db_user: str = Field(pattern=ROLE_PATTERN)
    migrator_db_password: SecretStr = Field(min_length=16)

    @model_validator(mode="after")
    def separate_roles(self) -> Self:
        if len({self.postgres_user, self.migrator_db_user, self.app_db_user}) != 3:
            raise ValueError("Роли PostgreSQL должны различаться")
        if len({self.postgres_password, self.migrator_db_password, self.app_db_password}) != 3:
            raise ValueError("Пароли ролей PostgreSQL должны различаться")
        return self


class MigrationSettings(DatabaseSettings):
    postgres_user: str = Field(validation_alias="MIGRATOR_DB_USER", pattern=ROLE_PATTERN)
    postgres_password: SecretStr = Field(validation_alias="MIGRATOR_DB_PASSWORD", min_length=16)
    app_db_user: str = Field(pattern=ROLE_PATTERN)


class Settings(DatabaseSettings):
    postgres_user: str = Field(validation_alias="APP_DB_USER", pattern=ROLE_PATTERN)
    postgres_password: SecretStr = Field(validation_alias="APP_DB_PASSWORD", min_length=16)
    app_name: str = "Credit Risk Scoring API"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    jwt_secret_key: SecretStr = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=60, ge=1, le=1440)
    model_path: Path = ROOT / "artifacts/model.joblib"
    model_metadata_path: Path = ROOT / "artifacts/metadata.json"


class SeedSettings(MigrationSettings):
    admin_username: str = Field(default="admin", min_length=1, max_length=64)
    analyst_username: str = Field(default="analyst", min_length=1, max_length=64)
    admin_password: SecretStr = Field(min_length=12, max_length=256)
    analyst_password: SecretStr = Field(min_length=12, max_length=256)

    @model_validator(mode="after")
    def distinct_users(self) -> Self:
        if self.admin_username == self.analyst_username:
            raise ValueError("Логины должны различаться")
        return self
