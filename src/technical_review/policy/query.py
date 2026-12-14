"""Data minimization for this core's public queries, not a host-wide firewall."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Mapping
from urllib.parse import unquote

from technical_review.research.errors import ResearchError


# Named so a blocked query can say which kind of secret it held without echoing the secret.
_SECRET_PATTERNS = (
    ("AWS access key", re.compile(r"\bAKIA[A-Z0-9]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b")),
    ("GitHub token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("API secret key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("bearer token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE)),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?(?:-----END [^-]*PRIVATE KEY-----|$)")),
    ("key, token or password assignment",
     re.compile(r"\b(?:api[_-]?key|access[_-]?token|secret|password)\s*[:=]\s*[^\s&]{4,}", re.IGNORECASE)),
    ("test secret marker", re.compile(r"\b(?:TR|TECH_REVIEW|SYNTHETIC)_SECRET_[A-Za-z0-9_-]+\b")),
)


@dataclass(frozen=True)
class QueryTransformation:
    query: str
    changed: bool
    replacements: tuple[str, ...]
    limitations: tuple[str, ...] = (
        "Only configured names and recognized secret patterns are minimized; unknown private context may remain.",
        "This policy controls core outbound requests, not every native host tool.",
    )


@dataclass(frozen=True)
class QueryPolicy:
    replacements: Mapping[str, str] = field(default_factory=dict, repr=False)
    protected_terms: tuple[str, ...] = field(default=(), repr=False)
    max_query_characters: int = 8000

    def __post_init__(self) -> None:
        for name, replacement in self.replacements.items():
            if not isinstance(name, str) or not name.strip() or not isinstance(replacement, str) or not replacement.strip():
                raise ValueError("Query replacement names and general technical descriptions must be nonempty strings.")
        if any(not isinstance(term, str) or not term.strip() for term in self.protected_terms):
            raise ValueError("Protected query terms must be nonempty strings.")

    def minimize(self, text: str) -> QueryTransformation:
        if not isinstance(text, str) or not text.strip() or len(text) > self.max_query_characters:
            raise ResearchError("invalid_input", "Provide a nonempty public query within the configured length limit.")
        if any(ord(character) < 32 and character not in "\t\r\n" for character in text):
            raise ResearchError("invalid_input", "Public queries cannot contain control characters.")
        result = text
        changes: list[str] = []
        if self.replacements:
            by_name = {name.casefold(): replacement for name, replacement in self.replacements.items()}
            pattern = re.compile("|".join(re.escape(name) for name in sorted(self.replacements, key=len, reverse=True)), re.IGNORECASE)
            result, count = pattern.subn(lambda match: by_name[match.group(0).casefold()], result)
            if count:
                changes.append("configured_name")
        for kind, pattern in _SECRET_PATTERNS:
            if pattern.search(result):
                raise ResearchError("policy_blocked", f"The public query contains a recognized secret ({kind}) and was not sent. "
                                    "Remove the secret from the query and search again.")
        result = " ".join(result.split())
        if self.contains_protected(result):
            raise ResearchError("policy_blocked", "A protected term remains in the public query; configure a general technical replacement.")
        if not re.sub(r"[\W_]", "", result):
            raise ResearchError("policy_blocked", "No useful public query remains after removing sensitive input.")
        return QueryTransformation(result, result != text, tuple(dict.fromkeys(changes)))

    def contains_protected(self, text: str) -> bool:
        decoded = text
        for _ in range(3):
            decoded = unquote(decoded)
        folded = decoded.casefold()
        return any(term.casefold() in folded for term in (*self.protected_terms, *self.replacements)) or any(
            pattern.search(decoded) for _, pattern in _SECRET_PATTERNS
        )

    def check_public_url(self, url: str) -> None:
        if self.contains_protected(url):
            raise ResearchError("policy_blocked", "The source URL contains a configured private term or recognized secret.")
