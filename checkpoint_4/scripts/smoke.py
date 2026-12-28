import json
import math
import os
import sys
import time
from http.client import IncompleteRead
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8000"
client = build_opener(ProxyHandler({}))


def call(
    path: str, token: str = "", body: bytes | None = None, *, timeout: float = 10
) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(BASE_URL + path, data=body, headers=headers)
    with client.open(request, timeout=timeout) as response:
        data: dict[str, Any] = json.load(response)
        return data


def wait_for_health(timeout: float = 90) -> None:
    deadline = time.monotonic() + timeout
    reason = "нет ответа"
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            status = call("/health", timeout=min(3.0, remaining))["status"]
            if status == "healthy":
                return
            reason = f"status={status}"
        except HTTPError as exc:
            if exc.code not in (502, 503, 504):
                raise
            exc.close()
            reason = f"HTTP {exc.code}"
        except (URLError, ConnectionError, TimeoutError, IncompleteRead) as exc:
            reason = str(exc)
        time.sleep(max(0.0, min(1.0, deadline - time.monotonic())))
    raise RuntimeError(f"Сервис не готов за {timeout:g} с. Последний ответ /health — {reason}")


def check() -> None:
    wait_for_health()
    if call("/info")["model"]["feature_count"] != 349:
        raise RuntimeError("Неожиданная версия схемы")
    env = ROOT / ".env"
    fields = (
        dict(
            line.split("=", 1)
            for line in env.read_text(encoding="utf-8").splitlines()
            if line.startswith("ANALYST_") and "=" in line
        )
        if env.exists()
        else {}
    )
    name = os.getenv("ANALYST_USERNAME", fields.get("ANALYST_USERNAME", "analyst"))
    password = os.getenv("ANALYST_PASSWORD", fields.get("ANALYST_PASSWORD"))
    credentials = json.dumps({"username": name, "password": password}).encode()
    token = call("/auth/token", body=credentials)["access_token"]
    if len(sys.argv) > 1:
        prediction_id = UUID(sys.argv[1])
    else:
        payload = (ROOT / "examples/application_02.json").read_bytes()
        prediction_id = UUID(call("/forward", token, payload)["prediction_id"])
    result = call("/history/" + str(prediction_id), token)
    if not math.isclose(result["default_probability"], 0.0685323173, abs_tol=1e-6):
        raise RuntimeError("Прогноз не совпадает")
    for _ in range(50):
        if call("/stats?path=/forward&method=POST", token)["successful_requests"] > 0:
            print(prediction_id)
            return
        time.sleep(0.1)
    raise RuntimeError("Нет метрики POST /forward")


if __name__ == "__main__":
    check()
