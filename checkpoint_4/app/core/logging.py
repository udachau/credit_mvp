import json
import logging
from datetime import UTC, datetime


class EventFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields = {
            name: getattr(record, name)
            for name in (
                "request_id",
                "method",
                "route",
                "status_code",
                "duration_ms",
                "model_version",
                "error_type",
                "deleted_count",
                "actor_id",
            )
            if hasattr(record, name)
        }
        return json.dumps(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "level": record.levelname,
                "event": record.getMessage(),
                **fields,
            },
            ensure_ascii=False,
            default=str,
        )


log = logging.getLogger("credit_risk")


def configure_logging(level: str) -> None:
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(EventFormatter())
        log.addHandler(handler)
    log.setLevel(level)
    log.propagate = False
