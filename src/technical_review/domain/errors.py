"""Stable errors shared by the application and its transport adapters."""

from __future__ import annotations


class ReviewError(Exception):
    """An expected, user-correctable failure; never implies a completed review."""

    def __init__(
        self,
        code: str,
        message: str,
        field_paths: list[str] | None = None,
        retryable: bool = False,
        retry_after_ms: int | None = None,
        suggested_action: str = "Check the supplied input and retry the operation.",
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.field_paths = list(field_paths or [])
        self.retryable = retryable
        self.retry_after_ms = retry_after_ms
        self.suggested_action = suggested_action or "Check the supplied input and retry the operation."

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "message": self.message,
            "field_paths": self.field_paths,
            "retryable": self.retryable,
            "retry_after_ms": self.retry_after_ms,
            "suggested_action": self.suggested_action,
        }
