import json
import os
from collections.abc import Iterator
from secrets import token_hex
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, text
from sqlalchemy.pool import NullPool

from app.core.config import ROOT, BootstrapSettings, DatabaseSettings, SeedSettings, Settings
from app.db.models import Prediction, RequestMetric
from app.db.session import Database
from app.main import create_app
from app.ml.loader import load_artifact
from app.ml.predictor import CreditRiskPredictor
from scripts.bootstrap_db import bootstrap
from scripts.seed_users import seed


@pytest.fixture(scope="session")
def predictor() -> CreditRiskPredictor:
    return CreditRiskPredictor(
        load_artifact(ROOT / "artifacts/model.joblib", ROOT / "artifacts/metadata.json")
    )


@pytest.fixture
def sample() -> dict[str, Any]:
    result: dict[str, Any] = json.loads((ROOT / "examples/application_02.json").read_bytes())
    return result


@pytest.fixture(scope="session")
def config() -> Iterator[Settings]:
    if os.environ.get("APP_ENV") != "test" or os.environ.get("POSTGRES_DB") != "credit_risk_test":
        pytest.fail("APP_ENV=test and POSTGRES_DB=credit_risk_test required")
    db_name = "scoring_test_" + token_hex(8)
    roles = {"MIGRATOR": db_name + "_migrator", "APP": db_name + "_app"}
    engine = create_engine(
        DatabaseSettings().database_url, isolation_level="AUTOCOMMIT", poolclass=NullPool
    )
    with engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    try:
        with pytest.MonkeyPatch.context() as env:
            env.setenv("POSTGRES_DB", db_name)
            env.setenv("JWT_SECRET_KEY", token_hex(32))
            for role in ("ADMIN", "ANALYST"):
                env.setenv(f"{role}_USERNAME", role.lower())
                env.setenv(f"{role}_PASSWORD", token_hex(24))
            for role, name in roles.items():
                env.setenv(f"{role}_DB_USER", name)
                env.setenv(f"{role}_DB_PASSWORD", token_hex(24))
            bootstrap(BootstrapSettings())
            bootstrap(BootstrapSettings())
            alembic = Config(str(ROOT / "alembic.ini"))
            command.upgrade(alembic, "head")
            command.downgrade(alembic, "base")
            command.upgrade(alembic, "head")
            command.upgrade(alembic, "head")
            command.check(alembic)
            yield Settings()
    finally:
        with engine.connect() as conn:
            conn.execute(text(f'DROP DATABASE "{db_name}" WITH (FORCE)'))
            for name in roles.values():
                conn.execute(text(f'DROP ROLE IF EXISTS "{name}"'))
        engine.dispose()


@pytest.fixture(scope="session")
def db(config: Settings) -> Iterator[Database]:
    database = Database(SeedSettings())
    try:
        seed(database, SeedSettings())
        yield database
    finally:
        database.close()


@pytest.fixture(scope="session")
def api(config: Settings, db: Database) -> FastAPI:
    return create_app(config)


@pytest.fixture(scope="session")
def active(api: FastAPI) -> Iterator[TestClient]:
    with TestClient(api) as session:
        yield session


def login(client: TestClient, user: str) -> dict[str, str]:
    result = client.post(
        "/auth/token", json={"username": user, "password": os.environ[f"{user.upper()}_PASSWORD"]}
    )
    assert result.status_code == 200
    return {"Authorization": "Bearer " + result.json()["access_token"]}


@pytest.fixture(scope="session")
def analyst(active: TestClient) -> dict[str, str]:
    return login(active, "analyst")


@pytest.fixture(scope="session")
def admin(active: TestClient) -> dict[str, str]:
    return login(active, "admin")


@pytest.fixture
def client(
    active: TestClient, admin: dict[str, str], analyst: dict[str, str], db: Database, api: FastAPI
) -> Iterator[TestClient]:
    with db.sessions.begin() as session:
        session.execute(delete(RequestMetric))
        session.execute(delete(Prediction))
    try:
        yield active
    finally:
        api.dependency_overrides.clear()
