import os
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.errors import InsufficientPrivilege
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from app.core.config import ROOT, BootstrapSettings
from app.db.session import Database, get_expected_heads, schema_ready
from scripts.bootstrap_db import TABLES, bootstrap
from scripts.check_db_access import check_access

pytestmark = pytest.mark.db


def test_runtime_grants(active: TestClient, api: FastAPI, db: Database) -> None:
    with api.state.db.engine.connect() as conn:
        check_access(conn, os.environ["APP_DB_USER"])
    with db.engine.connect() as conn:
        assert conn.scalar(text("SELECT current_user")) == os.environ["MIGRATOR_DB_USER"]
        assert conn.scalar(
            text("""
            SELECT NOT (rolsuper OR rolcreatedb OR rolcreaterole)
                AND has_schema_privilege('public', 'CREATE')
            FROM pg_roles WHERE rolname=current_user
        """)
        )
        assert (
            conn.scalar(
                text("""
            SELECT count(*) FROM pg_tables
            WHERE schemaname = 'public' AND tableowner=current_user
                AND tablename IN ('users','predictions','request_metrics','alembic_version')
        """)
            )
            == 4
        )


@pytest.mark.parametrize(
    "statement",
    [
        "CREATE TABLE public.forbidden_test (id int)",
        "UPDATE users SET is_active=true WHERE false",
        "DELETE FROM request_metrics WHERE false",
        "DELETE FROM alembic_version WHERE false",
        "TRUNCATE predictions",
    ],
)
def test_forbidden_sql(active: TestClient, api: FastAPI, statement: str) -> None:
    with api.state.db.sessions() as session, pytest.raises(ProgrammingError) as error:
        session.execute(text(statement))
    assert isinstance(error.value.orig, InsufficientPrivilege)


@pytest.mark.parametrize("heads", [frozenset(), frozenset({"future"}), frozenset({"a", "b"})])
def test_wrong_heads(client: TestClient, api: FastAPI, heads: frozenset[str]) -> None:
    expected = api.state.expected_heads
    try:
        api.state.expected_heads = heads
        response = client.get("/health")
    finally:
        api.state.expected_heads = expected
    assert response.status_code == 503
    assert response.json()["checks"] == {"database": "error", "model": "ok"}


def test_migration_state(db: Database) -> None:
    heads = get_expected_heads()
    with db.sessions() as session:
        assert schema_ready(session, heads)
        session.execute(text("INSERT INTO alembic_version VALUES ('other_branch')"))
        assert not schema_ready(session, heads)
        assert schema_ready(session, heads | {"other_branch"})
        session.execute(text("DELETE FROM alembic_version"))
        assert not schema_ready(session, heads)
        assert not schema_ready(session, frozenset())
        session.execute(text("DROP TABLE alembic_version"))
        assert not schema_ready(session, heads)
    with db.sessions() as session:
        assert schema_ready(session, heads)


def test_legacy_upgrade(
    client: TestClient, analyst: dict[str, str], sample: dict[str, Any], db: Database
) -> None:
    prediction = client.post("/forward", headers=analyst, json=sample).json()
    url = "/history/" + prediction["prediction_id"]
    original = client.get(url, headers=analyst).json()
    config = Config(str(ROOT / "alembic.ini"))
    admin = Database(BootstrapSettings())
    try:
        command.downgrade(config, "001_initial_schema")
        with admin.engine.begin() as conn:
            for table in TABLES:
                conn.execute(text(f"ALTER TABLE public.{table} OWNER TO CURRENT_USER"))
        assert client.get("/health").status_code == 503
    finally:
        admin.close()
        bootstrap(BootstrapSettings())
        command.upgrade(config, "head")
    assert client.get("/health").status_code == 200
    assert client.get(url, headers=analyst).json() == original
    with db.engine.connect() as conn:
        assert conn.scalar(
            text("""
            SELECT bool_and(tableowner=current_user) FROM pg_tables WHERE schemaname='public'
        """)
        )
