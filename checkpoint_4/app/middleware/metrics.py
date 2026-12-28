import logging
from datetime import UTC, datetime
from time import perf_counter_ns
from uuid import uuid4

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import log
from app.db.models import RequestMetric
from app.db.session import Database
from app.repositories.metrics import MetricsRepository

OBSERVED = {
    ("GET", "/info"),
    ("POST", "/auth/token"),
    ("POST", "/forward"),
    ("GET", "/history"),
    ("GET", "/history/{prediction_id}"),
    ("DELETE", "/history"),
}


def record_metric(db: Database, event: RequestMetric) -> None:
    with db.sessions.begin() as session:
        MetricsRepository(session).create(event)


class MetricsMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        start = perf_counter_ns()
        started_at = datetime.now(UTC)
        request_id = uuid4()
        scope.setdefault("state", {})["request_id"] = request_id
        status = 0
        elapsed: float | None = None

        async def send_message(message: Message) -> None:
            nonlocal status, elapsed
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = str(request_id)
            await send(message)
            if message["type"] == "http.response.body" and not message.get("more_body", False):
                elapsed = (perf_counter_ns() - start) / 1e6

        try:
            await self.app(scope, receive, send_message)
        finally:
            route = getattr(scope.get("route"), "path", None)
            method = scope["method"]
            if elapsed is None:
                log.warning("incomplete_response", extra={"request_id": request_id})
            elif (method, route) in OBSERVED:
                fields = {
                    "request_id": request_id,
                    "method": method,
                    "route": route,
                    "status_code": status,
                    "duration_ms": elapsed,
                }
                log.log(logging.WARNING if status >= 400 else logging.INFO, "request", extra=fields)
                event = RequestMetric(
                    method=method,
                    route=route,
                    status_code=status,
                    duration_ms=elapsed,
                    started_at=started_at,
                )
                try:
                    await run_in_threadpool(record_metric, scope["app"].state.db, event)
                except Exception as exc:
                    log.error(
                        "metric_write_failed",
                        extra={"request_id": request_id, "error_type": type(exc).__name__},
                    )
