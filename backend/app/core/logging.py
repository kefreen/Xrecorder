"""Structured logging configuration."""

import logging
import sys
from typing import Any

import structlog
from structlog.types import Processor

from app.core.config import settings


def setup_logging() -> None:
    """Configure structured logging for the application."""

    # Determine log level based on debug mode
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO

    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )

    # Define shared processors
    shared_processors: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
        structlog.processors.TimeStamper(fmt="iso"),
    ]

    # Development vs Production formatting
    if settings.DEBUG:
        # Pretty printing for development
        processors: list[Processor] = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True)
        ]
    else:
        # JSON output for production
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]

    # Configure structlog
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = __name__) -> structlog.BoundLogger:
    """Get a structured logger instance."""
    return structlog.get_logger(name)


class RequestLogger:
    """Middleware-compatible request logger."""

    def __init__(self):
        self.logger = get_logger("request")

    def log_request(
        self,
        method: str,
        path: str,
        status_code: int,
        duration_ms: float,
        user_id: str | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        """Log an HTTP request."""
        log_data = {
            "method": method,
            "path": path,
            "status_code": status_code,
            "duration_ms": round(duration_ms, 2),
        }

        if user_id:
            log_data["user_id"] = user_id

        if extra:
            log_data.update(extra)

        if status_code >= 500:
            self.logger.error("request_error", **log_data)
        elif status_code >= 400:
            self.logger.warning("request_warning", **log_data)
        else:
            self.logger.info("request", **log_data)


class TaskLogger:
    """Logger for Celery tasks."""

    def __init__(self, task_name: str):
        self.logger = get_logger("celery.task")
        self.task_name = task_name

    def log_start(self, task_id: str, **kwargs: Any) -> None:
        """Log task start."""
        self.logger.info(
            "task_started",
            task_name=self.task_name,
            task_id=task_id,
            **kwargs,
        )

    def log_success(self, task_id: str, duration_ms: float, **kwargs: Any) -> None:
        """Log task success."""
        self.logger.info(
            "task_completed",
            task_name=self.task_name,
            task_id=task_id,
            duration_ms=round(duration_ms, 2),
            **kwargs,
        )

    def log_failure(self, task_id: str, error: str, **kwargs: Any) -> None:
        """Log task failure."""
        self.logger.error(
            "task_failed",
            task_name=self.task_name,
            task_id=task_id,
            error=error,
            **kwargs,
        )

    def log_retry(self, task_id: str, attempt: int, error: str, **kwargs: Any) -> None:
        """Log task retry."""
        self.logger.warning(
            "task_retry",
            task_name=self.task_name,
            task_id=task_id,
            attempt=attempt,
            error=error,
            **kwargs,
        )


# Initialize logging on module import
setup_logging()

# Export convenience logger
logger = get_logger()
