from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base application exception with HTTP metadata."""

    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(AppError):
    status_code = 404
    error_code = "not_found"


class ValidationError(AppError):
    status_code = 400
    error_code = "validation_error"


class ConflictError(AppError):
    status_code = 409
    error_code = "conflict"


class SecurityViolationError(AppError):
    status_code = 403
    error_code = "security_violation"


class ToolExecutionError(AppError):
    status_code = 400
    error_code = "tool_execution_error"


class ToolTimeoutError(AppError):
    status_code = 504
    error_code = "tool_timeout"


class ApprovalRequiredError(AppError):
    status_code = 409
    error_code = "approval_required"


class LLMConfigurationError(AppError):
    status_code = 503
    error_code = "llm_configuration_error"


class LLMProviderError(AppError):
    status_code = 502
    error_code = "llm_provider_error"
