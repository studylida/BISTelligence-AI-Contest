"""Explicit failures at acquisition boundaries; messages never include input secrets."""

from __future__ import annotations

from typing import Any


_STAGES = {"request", "transport", "http_response", "extraction", "import"}
_CONTENT_STATES = {"text_extracted", "html_redirect", "html_interstitial", "client_rendered_shell", "no_extractable_text"}


def source_diagnostics(details: dict | None, *, stage: str | None = None,
                       retry_after_ms: int | None = None) -> dict:
    """Expose bounded factual diagnostics without response headers or URLs.

    A third-party transport may attach arbitrary values to ResearchError. Only
    typed allowlisted observations cross the public error/receipt boundary.
    """
    values = details if isinstance(details, dict) else {}
    result = {}
    for key, minimum, maximum in (("http_status", 100, 599), ("redirect_count", 0, None), ("retry_after_ms", 0, None)):
        value = retry_after_ms if key == "retry_after_ms" and retry_after_ms is not None else values.get(key)
        if type(value) is int and value >= minimum and (maximum is None or value <= maximum):
            result[key] = value
    actual_stage = values.get("acquisition_stage", "http_response" if "http_status" in result else stage)
    if isinstance(actual_stage, str) and actual_stage in _STAGES:
        result["acquisition_stage"] = actual_stage
    content_status = values.get("content_status")
    if isinstance(content_status, str) and content_status in _CONTENT_STATES:
        result["content_status"] = content_status
    return result


class ResearchError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        retry_after_seconds: float | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
            "retry_after_seconds": self.retry_after_seconds,
            "details": self.details,
        }
