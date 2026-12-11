"""Defaults for bounded, unauthenticated public-source acquisition."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Mapping

from technical_review.policy.query import QueryPolicy


@dataclass(frozen=True)
class SourcePolicy:
    timeout_seconds: float = 30.0
    maximum_bytes: int = 25 * 1024 * 1024
    maximum_redirects: int = 5
    allowed_ports: tuple[int, ...] = (80, 443)
    user_agent: str = "TechnicalReview/0.1 (+public-source-research)"
    replacements: Mapping[str, str] = field(default_factory=dict, repr=False)
    protected_terms: tuple[str, ...] = field(default=(), repr=False)

    def __post_init__(self) -> None:
        if (isinstance(self.timeout_seconds, bool) or not isinstance(self.timeout_seconds, (int, float))
                or not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0
                or type(self.maximum_bytes) is not int or self.maximum_bytes < 1
                or type(self.maximum_redirects) is not int or self.maximum_redirects < 0):
            raise ValueError("Acquisition time/size limits must be positive and redirect limits nonnegative.")
        if not self.allowed_ports or any(type(port) is not int or not 1 <= port <= 65535 for port in self.allowed_ports):
            raise ValueError("Allowed ports must be valid TCP ports.")
        if any(character in self.user_agent for character in "\r\n"):
            raise ValueError("User agent cannot contain header delimiters.")

    @property
    def query_policy(self) -> QueryPolicy:
        return QueryPolicy(self.replacements, self.protected_terms)
