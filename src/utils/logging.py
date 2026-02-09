"""Logging helpers with rich context."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class LogContext:
    """Context attached to log records."""

    request_id: str | None = None
    image_set_id: str | None = None


class ContextAdapter(logging.LoggerAdapter):
    """Attach a LogContext to every log record."""

    def __init__(self, logger: logging.Logger, context: LogContext) -> None:
        super().__init__(logger, {"context": context})

    def process(self, msg: str, kwargs: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
        context = self.extra.get("context")
        if context is not None:
            kwargs.setdefault("extra", {})
            kwargs["extra"]["context"] = context
        return msg, kwargs


def get_logger(name: str, level: str = "INFO") -> logging.Logger:
    """Create or fetch a configured logger."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(level.upper())
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s %(name)s %(message)s %(context)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    return logger
