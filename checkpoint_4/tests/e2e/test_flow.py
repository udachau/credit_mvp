from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import login


@pytest.mark.db
def test_scoring_flow(client: TestClient, sample: dict[str, Any]) -> None:
    headers = login(client, "analyst")
    response = client.post("/forward", headers=headers, json=sample)
    assert response.status_code == 200
    prediction = response.json()
    assert prediction["default_probability"] == pytest.approx(0.0685323173, abs=1e-6)
    assert prediction["data_quality"]["missing_features"] == 233
    item = client.get("/history/" + prediction["prediction_id"], headers=headers).json()
    assert item["inference_time_ms"] > 0 and item["data_quality"] == prediction["data_quality"]
    history = client.get("/history?sort_by=default_probability", headers=headers).json()
    assert history["items"][0]["prediction_id"] == prediction["prediction_id"]
    assert client.delete("/history", headers=headers).status_code == 403
    control = login(client, "admin")
    assert client.delete("/history", headers=control).json() == {"deleted_count": 1}
    assert client.get("/history", headers=headers).json()["items"] == []
    stats = client.get("/stats", headers=headers).json()
    assert stats["total_requests"] == 8
    assert stats["successful_requests"] == 7 and stats["client_errors"] == 1
