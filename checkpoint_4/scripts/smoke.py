import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8000"
client = build_opener(ProxyHandler({}))


def call(path: str, token: str = "", body: bytes | None = None) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(BASE_URL + path, data=body, headers=headers)
    with client.open(request, timeout=10) as response:
        data: dict[str, Any] = json.load(response)
        return data


def check() -> None:
    for _ in range(90):
        try:
            if call("/health")["status"] == "healthy":
                break
        except URLError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("Сервис не готов")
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
