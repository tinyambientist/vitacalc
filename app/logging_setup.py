"""Structured logging: every log line is one JSON object on standard output.

A log tool such as Loki can then filter on the fields (level, status, path)
instead of searching free text.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """Turn a log record into a single line of JSON."""

    def __init__(self, static_fields: dict) -> None:
        super().__init__()
        self.static_fields = static_fields

    def format(self, record: logging.LogRecord) -> str:
        created = datetime.fromtimestamp(record.created, tz=timezone.utc)
        entry = {
            "time": created.isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        entry.update(self.static_fields)
        # Extra fields of one message, passed as extra={"fields": {...}}.
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def configure_logging(owner: str = "") -> None:
    """Send all logs of the process to stdout as JSON lines."""

    static_fields = {"service": "vitacalc"}
    if owner:
        static_fields["owner"] = owner

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(static_fields))

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(os.getenv("LOG_LEVEL", "INFO").upper())

    # Uvicorn's own messages go through the same JSON handler. Its plain-text
    # access log is switched off because the application logs every request
    # itself, with more fields.
    for name in ("uvicorn", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True
    logging.getLogger("uvicorn.access").disabled = True
