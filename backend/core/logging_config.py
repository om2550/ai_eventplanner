"""Structured, secret-sanitizing application logging configuration."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
from typing import Optional

from config import LOG_DIR, LOG_LEVEL

_HANDLER_MARKER = "_ai_event_planner_configured"

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}"), "[REDACTED_GOOGLE_KEY]"),
    (
        re.compile(
            r'((?:jwt_secret|secret_key|api_key|password|reset_token|smtp_password|access_token|token)'
            r'\s*[=:]\s*["\']?)([^"\'\s,;]+)',
            re.IGNORECASE,
        ),
        r"\1[REDACTED]",
    ),
]


def redact_secrets(text: str) -> str:
    """Scrub tokens, API keys, and credential assignments from a log string."""
    sanitized = str(text)
    for pattern, replacement in _SECRET_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized


class SecretSanitizingFilter(logging.Filter):
    """Logging filter that strips sensitive values before records hit console or disk."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            cleaned = redact_secrets(rendered)
            if cleaned != rendered:
                record.msg = cleaned
                record.args = ()
        except Exception:
            # Never break application logging if formatting fails on an exotic object.
            if isinstance(record.msg, str):
                record.msg = redact_secrets(record.msg)
        return True


def _coerce_level(raw_level: Optional[str]) -> int:
    name = (raw_level or LOG_LEVEL or "INFO").strip().upper()
    return getattr(logging, name, logging.INFO)


def configure_logging(
    *,
    level: Optional[str] = None,
    log_dir: Optional[str | Path] = None,
    enable_file_logging: Optional[bool] = None,
) -> logging.Logger:
    """Configure root logging with secret redaction and optional rotating file output."""
    resolved_level = _coerce_level(level)
    root_logger = logging.getLogger()
    root_logger.setLevel(resolved_level)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    sanitizer = SecretSanitizingFilter()

    has_stream = any(getattr(h, _HANDLER_MARKER, False) and isinstance(h, logging.StreamHandler) for h in root_logger.handlers)
    if not has_stream:
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(resolved_level)
        stream_handler.setFormatter(formatter)
        stream_handler.addFilter(sanitizer)
        setattr(stream_handler, _HANDLER_MARKER, True)
        root_logger.addHandler(stream_handler)

    if enable_file_logging is None:
        enable_file_logging = os.getenv("TESTING", "").strip() != "1"

    if enable_file_logging:
        has_file = any(getattr(h, _HANDLER_MARKER, False) and isinstance(h, RotatingFileHandler) for h in root_logger.handlers)
        if not has_file:
            target_dir = Path(log_dir or LOG_DIR)
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
                file_handler = RotatingFileHandler(
                    target_dir / "app.log",
                    maxBytes=5 * 1024 * 1024,
                    backupCount=5,
                    encoding="utf-8",
                )
                file_handler.setLevel(resolved_level)
                file_handler.setFormatter(formatter)
                file_handler.addFilter(sanitizer)
                setattr(file_handler, _HANDLER_MARKER, True)
                root_logger.addHandler(file_handler)
            except OSError as exc:
                root_logger.warning("File logging disabled (%s): %s", target_dir, redact_secrets(str(exc)))

    # Keep verbose third-party transport loggers quiet unless explicitly debugging.
    if resolved_level > logging.DEBUG:
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)
        logging.getLogger("chromadb.telemetry").setLevel(logging.WARNING)

    return root_logger
