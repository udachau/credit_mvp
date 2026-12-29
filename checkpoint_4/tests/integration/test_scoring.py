from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.dependencies import get_predictor
from app.db.models import Prediction
from app.ml.artifact import PredictionResult
from app.repositories.predictions import PredictionRepository
from app.schemas.features import ApplicationFeatures

pytestmark = pytest.mark.db


class FakePredictor:
    def predict(self, features: ApplicationFeatures) -> PredictionResult:
        return PredictionResult(0.125, "test-v1", 349, 22, 1, 1.5)


class FailedPredictor:
    def predict(self, features: ApplicationFeatures) -> PredictionResult:
        raise ArithmeticError("private data")


@pytest.mark.parametrize(
    "change", ["absent", "extra", "empty", "target", "all_null", "wrong", "id"]
)
def test_bad_input(
    client: TestClient, analyst: dict[str, str], sample: dict[str, Any], change: str
) -> None:
    key = "static_0__credamount_770A__value"
    if change == "absent":
        del sample["features"][key]
    elif change == "extra":
        sample["foreign"] = True
    elif change == "empty":
        sample["features"] = {}
    elif change == "target":
        sample["features"]["target"] = 0
    elif change == "all_null":
        sample["features"] = dict.fromkeys(sample["features"])
    elif change == "wrong":
        sample["features"][key] = "confidential-value"
    else:
        sample["application_id"] = -1
    r = client.post("/forward", headers=analyst, json=sample)
    assert r.status_code == 422 and "confidential-value" not in r.text
    err = r.json()["error"]
    assert 0 < len(err["details"]) <= 20
    if change == "empty":
        assert err["errors_count"] == 349 and err["truncated"]
    assert client.get("/history", headers=analyst).json()["total"] == 0


def test_fake(
    client: TestClient, api: FastAPI, analyst: dict[str, str], sample: dict[str, Any]
) -> None:
    api.dependency_overrides[get_predictor] = FakePredictor
    del sample["application_id"]
    r = client.post("/forward", headers=analyst, json=sample)
    assert r.status_code == 200
    assert r.json()["default_probability"] == 0.125 and r.json()["application_id"] is None
    assert r.json()["model_version"] == "test-v1"


def test_failed_model(
    client: TestClient, api: FastAPI, analyst: dict[str, str], sample: dict[str, Any]
) -> None:
    api.dependency_overrides[get_predictor] = FailedPredictor
    r = client.post("/forward", headers=analyst, json=sample)
    assert r.status_code == 500 and "private data" not in r.text
    assert r.json()["error"]["code"] == "PREDICTION_ERROR"
    stats = client.get("/stats?path=/forward", headers=analyst).json()
    assert stats["server_errors"] == 1 and stats["total_requests"] == 1
    assert client.get("/history", headers=analyst).json()["total"] == 0


def test_rollback(
    client: TestClient,
    analyst: dict[str, str],
    sample: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken(self: PredictionRepository, row: Prediction) -> None:
        self.session.add(row)
        self.session.flush()
        raise OperationalError("INSERT", {}, Exception("failed"))

    monkeypatch.setattr(PredictionRepository, "create", broken)
    assert client.post("/forward", headers=analyst, json=sample).status_code == 503
    assert client.get("/history", headers=analyst).json()["total"] == 0


def test_access(
    client: TestClient, admin: dict[str, str], analyst: dict[str, str], sample: dict[str, Any]
) -> None:
    other = client.post("/forward", headers=admin, json=sample).json()
    url = "/history/" + other["prediction_id"]
    assert client.get(url, headers=analyst).status_code == 404
    assert client.get(url, headers=admin).status_code == 200
    assert client.get("/history", headers=analyst).json()["total"] == 0
    own = client.post("/forward", headers=analyst, json=sample).json()
    assert client.get("/history/" + own["prediction_id"], headers=admin).status_code == 200
    assert client.get("/history", headers=admin).json()["total"] == 2
    assert client.get("/history", headers=analyst).json()["total"] == 1
    assert client.get("/history/" + str(uuid4()), headers=admin).status_code == 404
    assert client.get("/history/invalid", headers=analyst).status_code == 422


def test_query(client: TestClient, analyst: dict[str, str], sample: dict[str, Any]) -> None:
    sample["application_id"] = 0
    ids = [
        client.post("/forward", headers=analyst, json=sample).json()["prediction_id"]
        for _ in range(3)
    ]
    assert len(set(ids)) == 3
    query = "/history?limit=1&offset=1&application_id=0&min_probability=0.05&max_probability=0.10"
    result = client.get(query, headers=analyst).json()
    assert result["total"] == 3 and len(result["items"]) == 1
    assert result["items"][0]["prediction_id"] == ids[1]
    for args in [
        "application_id=2",
        "min_probability=0.08",
        "max_probability=0.02",
        "model_version=other",
        "date_to=2000-01-01T00:00:00Z",
        "date_from=2099-01-01T00:00:00Z",
    ]:
        assert client.get("/history?" + args, headers=analyst).json()["total"] == 0
    beyond = client.get("/history?offset=100", headers=analyst).json()
    assert beyond["total"] == 3 and beyond["items"] == []


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ("limit=0", 422),
        ("limit=101", 422),
        ("offset=-1", 422),
        ("unknown=3", 422),
        ("sort_by=target", 422),
        ("order=descend", 422),
        ("min_probability=-1", 422),
        ("min_probability=0.2&max_probability=0.1", 400),
        ("date_from=2020-01-01T00:00:00", 422),
        ("date_from=2025-01-01T00:00Z&date_to=2024-01-01T00:00Z", 400),
    ],
)
def test_invalid_filters(
    client: TestClient, analyst: dict[str, str], args: str, expected: int
) -> None:
    assert client.get("/history?" + args, headers=analyst).status_code == expected


def test_delete_guard(client: TestClient, admin: dict[str, str], sample: dict[str, Any]) -> None:
    client.post("/forward", headers=admin, json=sample)
    assert client.delete("/history?application_id=2", headers=admin).status_code == 422
    rejected = client.request("DELETE", "/history", headers=admin, json={"application_id": 2})
    assert rejected.status_code == 422
    assert rejected.json()["error"]["details"][0]["field"] == "body"
    assert client.delete("/history", headers=admin).json() == {"deleted_count": 1}
    assert client.delete("/history", headers=admin).json() == {"deleted_count": 0}


@pytest.mark.parametrize(
    "value,other_null", [("__MISSING__", False), (" \t__MISSING__\n", False), ("__MISSING__", True)]
)
def test_reserved_category(
    client: TestClient,
    analyst: dict[str, str],
    sample: dict[str, Any],
    value: str,
    other_null: bool,
) -> None:
    field = "applprev_2__cacccardblochreas_147M__first_known"
    if other_null:
        sample["features"] = dict.fromkeys(sample["features"])
    sample["features"][field] = value
    response = client.post("/forward", json=sample, headers=analyst)
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["details"][0]["field"] == f"body.features.{field}"
    assert "null" in error["details"][0]["message"]
    assert client.get("/history", headers=analyst).json()["total"] == 0
