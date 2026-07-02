"""Structured logging setup."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from market_terminal.core.config import VALID_LOG_LEVELS
from market_terminal.core.exceptions import ConfigurationError


class JsonLineFormatter(logging.Formatter):
    """Emit compact JSON logs that are easy to ingest by filebeat or cloud agents."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "line": record.lineno,
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        if record.stack_info:
            payload["stack"] = self.formatStack(record.stack_info)
        return json.dumps(payload, ensure_ascii=True, separators=(",", ":"))


def configure_logging(level: str = "INFO", log_file: str | Path | None = None) -> None:
    """Configure console and optional file logging for the process."""

    normalized_level = level.strip().upper()
    if normalized_level not in VALID_LOG_LEVELS:
        raise ConfigurationError("Invalid log level.", details={"log_level": level})

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(normalized_level)

    formatter = JsonLineFormatter()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    root.addHandler(stream_handler)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)

    if log_file is not None:
        file_path = Path(log_file)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(file_path, encoding="utf-8")
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
