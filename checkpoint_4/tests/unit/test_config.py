from secrets import token_hex

import pytest
from pydantic import ValidationError

from app.core.config import BootstrapSettings, MigrationSettings, Settings


def prepare_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_DB", "credit_risk")
    monkeypatch.setenv("JWT_SECRET_KEY", token_hex(32))
    for role in ("POSTGRES", "MIGRATOR_DB", "APP_DB"):
        monkeypatch.setenv(role + "_USER", role.lower())
        monkeypatch.setenv(role + "_PASSWORD", token_hex(24))


def test_distinct_connections(monkeypatch: pytest.MonkeyPatch) -> None:
    prepare_env(monkeypatch)
    assert BootstrapSettings().database_url.username == "postgres"
    assert MigrationSettings().database_url.username == "migrator_db"
    assert Settings().database_url.username == "app_db"
    for name in ("POSTGRES_USER", "POSTGRES_PASSWORD", "MIGRATOR_DB_PASSWORD"):
        monkeypatch.delenv(name)
    assert Settings(_env_file=None).database_url.username == "app_db"


@pytest.mark.parametrize(
    "setting,prefix", [(Settings, "APP_DB"), (MigrationSettings, "MIGRATOR_DB")]
)
@pytest.mark.parametrize("suffix", ["_USER", "_PASSWORD"])
def test_no_admin_fallback(
    monkeypatch: pytest.MonkeyPatch,
    setting: type[Settings | MigrationSettings],
    prefix: str,
    suffix: str,
) -> None:
    prepare_env(monkeypatch)
    monkeypatch.delenv(prefix + suffix)
    with pytest.raises(ValidationError):
        setting(_env_file=None)


@pytest.mark.parametrize("suffix", ["_USER", "_PASSWORD"])
def test_shared_credentials(monkeypatch: pytest.MonkeyPatch, suffix: str) -> None:
    prepare_env(monkeypatch)
    config = BootstrapSettings()
    value = (
        config.postgres_user if suffix == "_USER" else config.postgres_password.get_secret_value()
    )
    monkeypatch.setenv("APP_DB" + suffix, value)
    with pytest.raises(ValidationError):
        BootstrapSettings()
