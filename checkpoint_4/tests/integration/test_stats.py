from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.db.models import Prediction, RequestMetric
from app.db.session import Database
from app.middleware import metrics

pytestmark = pytest.mark.db


def test_empty(client: TestClient, analyst: dict[str, str]) -> None:
    for endpoint in ("/docs", "/health", "/openapi.json", "/redoc", "/stats", "/unknown"):
        client.get(endpoint, headers=analyst)
    data = client.get("/stats", headers=analyst).json()
    assert data["total_requests"] == 0
    assert data["endpoints"] == []
    assert all(x is None for x in data["response_time_ms"].values())


def test_five_requests(client: TestClient, analyst: dict[str, str], db: Database) -> None:
    start = datetime(2026, 12, 25, tzinfo=UTC)
    observations = [
        ("POST", "/auth/token", 200, 40),
        ("POST", "/forward", 200, 80),
        ("POST", "/forward", 422, 20),
        ("GET", "/history", 200, 30),
        ("DELETE", "/history", 403, 10),
    ]
    with db.sessions.begin() as s:
        for i, (method, path, code, ms) in enumerate(observations):
            s.add(
                RequestMetric(
                    method=method,
                    route=path,
                    status_code=code,
                    duration_ms=ms,
                    started_at=start + timedelta(hours=i),
                )
            )
    data = client.get("/stats", headers=analyst).json()
    assert data["total_requests"] == 5 and data["client_errors"] == 2
    assert data["successful_requests"] == 3 and data["server_errors"] == 0
    assert len(data["endpoints"]) == 4
    assert data["response_time_ms"] == pytest.approx(
        {"mean": 36, "min": 10, "max": 80, "p50": 30, "p90": 64, "p95": 72, "p99": 78.4}
    )
    assert data["successful_response_time_ms"]["p95"] == pytest.approx(76)
    for q, n in [
        ("method=GET", 1),
        ("path=/history", 2),
        ("method=POST&path=/forward", 2),
        ("date_from=2026-12-25T01:00Z&date_to=2026-12-25T03:00Z", 2),
    ]:
        assert client.get("/stats?" + q, headers=analyst).json()["total_requests"] == n


def test_error_only(client: TestClient, analyst: dict[str, str]) -> None:
    assert client.delete("/history").status_code == 401
    stats = client.get("/stats", headers=analyst).json()
    assert stats["client_errors"] == 1
    assert stats["response_time_ms"]["p50"] == stats["response_time_ms"]["max"]
    assert stats["successful_response_time_ms"]["p50"] is None


def test_path_template(client: TestClient, analyst: dict[str, str]) -> None:
    for _ in range(2):
        client.get("/history/" + str(uuid4()), headers=analyst)
    data = client.get("/stats", headers=analyst).json()
    assert len(data["endpoints"]) == 1
    assert data["endpoints"][0]["path"] == "/history/{prediction_id}"
    assert data["endpoints"][0]["client_errors"] == 2


def test_storage_failure(
    client: TestClient,
    analyst: dict[str, str],
    sample: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(db: Database, event: RequestMetric) -> None:
        raise RuntimeError

    monkeypatch.setattr(metrics, "record_metric", fail)
    assert client.post("/forward", headers=analyst, json=sample).status_code == 200
    assert client.get("/history", headers=analyst).json()["total"] == 1


@pytest.mark.parametrize(("user_id", "probability"), [(1, 1.2), (99999, 0.02)])
def test_constraints(client: TestClient, db: Database, user_id: int, probability: float) -> None:
    with pytest.raises(IntegrityError), db.sessions.begin() as session:
        session.add(
            Prediction(
                user_id=user_id,
                default_probability=probability,
                inference_time_ms=1,
                model_version="test",
                total_features=349,
                missing_features=1,
                fallback_categories_count=0,
            )
        )


def test_period(client: TestClient, analyst: dict[str, str]) -> None:
    params = {"date_from": "2026-01-01T00:00Z", "date_to": "2025-01-01T00:00Z"}
    assert client.get("/stats", params=params, headers=analyst).status_code == 400
