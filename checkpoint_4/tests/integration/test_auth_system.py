import json
import os
from time import time
from uuid import UUID

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.api.routes import system
from app.core.config import ROOT, SeedSettings, Settings
from app.db.models import User
from app.db.session import Database
from scripts.seed_users import seed

pytestmark = pytest.mark.db


def test_info(client: TestClient) -> None:
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json()["model"]["version"] == "home-credit-logreg-pca-v1"
    assert response.json()["model"]["feature_count"] == 349
    assert response.json()["evaluation"]["average_precision"] == 0.1031
    UUID(response.headers["X-Request-ID"])


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {
        "status": "healthy",
        "checks": {"database": "ok", "model": "ok"},
    }


def test_unready_db(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(system, "schema_ready", lambda session, heads: False)
    assert client.get("/health").status_code == 503
    assert client.get("/info").status_code == 200


def test_unready_model(
    client: TestClient,
    api: FastAPI,
    analyst: dict[str, str],
    sample: dict[str, object],
) -> None:
    original = api.state.predictor
    try:
        api.state.predictor = None
        assert client.get("/health").status_code == 503
        assert client.post("/forward", json=sample, headers=analyst).status_code == 503
    finally:
        api.state.predictor = original


def test_openapi(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert len(schema["components"]["schemas"]["ApplicationFeatures"]["required"]) == 349
    forward = schema["paths"]["/forward"]["post"]
    assert forward["security"] and "security" not in schema["paths"]["/info"]["get"]
    assert len(forward["requestBody"]["content"]["application/json"]["examples"]) == 5
    assert "403" in schema["paths"]["/history"]["delete"]["responses"]


@pytest.mark.parametrize(
    "name",
    ["application_00", "application_02", "application_06", "application_09", "invalid_application"],
)
def test_forward_swagger_examples(client: TestClient, analyst: dict[str, str], name: str) -> None:
    schema = client.get("/openapi.json").json()
    content = schema["paths"]["/forward"]["post"]["requestBody"]["content"]["application/json"]
    payload = content["examples"][name]["value"]
    assert payload == json.loads((ROOT / "examples" / f"{name}.json").read_bytes())
    response = client.post("/forward", headers=analyst, json=payload)
    if name == "invalid_application":
        assert response.status_code == 422
        error = response.json()["error"]
        assert error["errors_count"] == 1
        assert error["details"][0]["field"] == "body.features.static_0__credamount_770A__value"
    else:
        assert response.status_code == 200
        assert response.json()["data_quality"]["missing_features"] == sum(
            value is None for value in payload["features"].values()
        )


@pytest.mark.parametrize("username", ["admin", "analyst"])
def test_login(client: TestClient, username: str) -> None:
    response = client.post(
        "/auth/token",
        json={"username": username, "password": os.environ[f"{username.upper()}_PASSWORD"]},
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] > 0


@pytest.mark.parametrize("name", ["analyst", "absent"])
def test_bad_login(client: TestClient, name: str) -> None:
    response = client.post("/auth/token", json={"username": name, "password": "wrong"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert "wrong" not in response.text


def test_redaction(client: TestClient) -> None:
    response = client.post("/auth/token", json={"password": "secret-value"})
    assert response.status_code == 422
    assert "secret-value" not in response.text


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/history"),
        ("GET", "/history/123"),
        ("POST", "/forward"),
        ("DELETE", "/history"),
        ("GET", "/stats"),
    ],
)
def test_missing_token(client: TestClient, method: str, path: str) -> None:
    r = client.request(method, path)
    assert r.status_code == 401
    assert r.headers["WWW-Authenticate"] == "Bearer"
    assert r.json()["error"]["request_id"] == r.headers["X-Request-ID"]


@pytest.mark.parametrize("token", ["Basic bad", "Bearer invalid", "Bearer abc.def.ghi"])
def test_invalid_token(client: TestClient, token: str) -> None:
    assert client.get("/history", headers={"Authorization": token}).status_code == 401


@pytest.mark.parametrize("mode", ["expired", "no_exp", "wrong_key", "unknown", "no_sub"])
def test_claims(client: TestClient, config: Settings, mode: str) -> None:
    now = int(time())
    claims: dict[str, int | str] = {"sub": "10000", "iat": now - 100, "exp": now + 300}
    if mode == "expired":
        claims["exp"] = now - 1
    if mode in {"no_exp", "no_sub"}:
        del claims[mode[3:]]
    key = config.jwt_secret_key.get_secret_value()
    token = jwt.encode(claims, key + "!" if mode == "wrong_key" else key, algorithm="HS256")
    r = client.get("/stats", headers={"Authorization": "Bearer " + token})
    assert r.status_code == 401
    if mode == "expired":
        assert r.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_inactive(client: TestClient, db: Database, analyst: dict[str, str]) -> None:
    with db.sessions.begin() as s:
        user = s.scalars(select(User).where(User.username == "analyst")).one()
        user.is_active = False
    try:
        assert client.get("/history", headers=analyst).status_code == 401
    finally:
        with db.sessions.begin() as s:
            s.merge(user).is_active = True


def test_seed_idempotent(db: Database) -> None:
    with db.sessions() as session:
        before = session.scalars(select(User.password_hash).order_by(User.id)).all()
    seed(db, SeedSettings())
    with db.sessions() as session:
        after = session.scalars(select(User.password_hash).order_by(User.id)).all()
    assert len(before) == 2 and before == after
    assert all(p.startswith("$argon2") for p in after)
