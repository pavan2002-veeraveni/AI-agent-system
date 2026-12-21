from __future__ import annotations

import logging
import re

SECRET_PATTERNS = [
    re.compile(r"(sk-[A-Za-z0-9_\-]{8,})"),
    re.compile(r"(?i)(bearer\s+)([A-Za-z0-9_\-\.]{10,})"),
    re.compile(r"(?i)(api[_-]?key[\"']?\s*[:=]\s*[\"']?)([A-Za-z0-9_\-\.]{8,})"),
    re.compile(r"(?i)(password[\"']?\s*[:=]\s*[\"']?)([^\"'\s,;]{4,})"),
    re.compile(r"(?i)(secret[\"']?\s*[:=]\s*[\"']?)([^\"'\s,;]{4,})"),
]


def redact_secrets(text: str) -> str:
    """Redact potential API keys, bearer tokens, passwords, and secrets from text."""
    if not text:
        return text
    sanitized = str(text)
    sanitized = SECRET_PATTERNS[0].sub("[REDACTED_API_KEY]", sanitized)
    sanitized = SECRET_PATTERNS[1].sub(r"\1[REDACTED]", sanitized)
    sanitized = SECRET_PATTERNS[2].sub(r"\1[REDACTED]", sanitized)
    sanitized = SECRET_PATTERNS[3].sub(r"\1[REDACTED]", sanitized)
    sanitized = SECRET_PATTERNS[4].sub(r"\1[REDACTED]", sanitized)
    return sanitized


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_secrets(a) if isinstance(a, str) else a for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: (redact_secrets(v) if isinstance(v, str) else v)
                    for k, v in record.args.items()
                }
        return True


def configure_logging(level: int = logging.INFO) -> None:
    root = logging.getLogger()
    if not root.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
        )
        root.addHandler(handler)
    root.setLevel(level)
    redactor = SecretRedactingFilter()
    for handler in root.handlers:
        if not any(isinstance(f, SecretRedactingFilter) for f in handler.filters):
            handler.addFilter(redactor)
