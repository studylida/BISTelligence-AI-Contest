"""Acquisition boundary: actual content, truthful coverage, no model inference."""

from __future__ import annotations

import hashlib
import mimetypes
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from urllib.parse import urlsplit

from technical_review.policy.files import read_import_file
from technical_review.policy.sources import SourcePolicy
from technical_review.research.errors import ResearchError, source_diagnostics
from technical_review.research.extraction import Extraction, extract_bytes
from technical_review.research.transport import HTTPResult, PublicHTTPTransport


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _partial_extraction(extraction: Extraction) -> bool:
    return (extraction.truncated or bool(extraction.metadata.get("empty_pages"))
            or extraction.metadata.get("content_status") in {"html_redirect", "html_interstitial", "client_rendered_shell"}
            or any("could not be decoded" in item for item in extraction.limitations))


@dataclass(frozen=True)
class Acquisition:
    request_url: str | None
    final_url: str | None
    status: str
    content_kind: str
    raw_bytes: bytes = field(repr=False)
    normalized_text: str = field(repr=False)
    raw_sha256: str
    normalized_sha256: str
    extractor_version: str
    coverage: str
    truncated: bool
    limitations: tuple[str, ...]
    version_scope: str = "Unspecified source version; acquisition time is not a version claim."
    provenance: str = "core_observed"
    observed_at: str = field(default_factory=utc_now)
    metadata: dict = field(default_factory=dict)

    def to_receipt(self, *, case_id: str, id: str, origin_input_revision: int, content_artifact_id: str, entity_revision: int = 1) -> dict:
        return {
            "id": id,
            "entity_revision": entity_revision,
            "case_id": case_id,
            "provenance": self.provenance,
            "origin_input_revision": origin_input_revision,
            "observed_at": self.observed_at,
            "request_url": self.request_url,
            "final_url": self.final_url,
            "acquisition_status": self.status,
            "content_kind": self.content_kind,
            "raw_sha256": self.raw_sha256,
            "normalized_sha256": self.normalized_sha256,
            "extractor_version": self.extractor_version,
            "content_artifact_id": content_artifact_id,
            "coverage": self.coverage,
            "truncated": self.truncated,
            "version_scope": self.version_scope,
            "limitations": list(self.limitations),
            "diagnostics": source_diagnostics(self.metadata),
        }

    def summary(self) -> dict:
        return {"request_url": self.request_url, "final_url": self.final_url, "status": self.status,
                "content_kind": self.content_kind, "raw_sha256": self.raw_sha256,
                "normalized_sha256": self.normalized_sha256, "extractor_version": self.extractor_version,
                "coverage": self.coverage, "truncated": self.truncated, "limitations": list(self.limitations),
                "provenance": self.provenance, "observed_at": self.observed_at, "metadata": self.metadata}


class SourceService:
    def __init__(self, policy: SourcePolicy | None = None, transport: PublicHTTPTransport | None = None):
        self.policy = policy or SourcePolicy()
        self.transport = transport or PublicHTTPTransport(self.policy)

    def acquire(self, url: str, *, version_scope: str = "Unspecified source version; acquisition time is not a version claim.") -> Acquisition:
        self.policy.query_policy.check_public_url(url)
        response = self.transport.get(url)
        return self.from_response(response, version_scope=version_scope)

    def from_response(self, response: HTTPResult, *, version_scope: str = "Unspecified source version; acquisition time is not a version claim.") -> Acquisition:
        if response.status_code < 200 or response.status_code >= 300:
            raise ResearchError("source_unavailable", "An unsuccessful HTTP response cannot be recorded as acquired content.",
                                details={"http_status": response.status_code, "redirect_count": response.redirect_count,
                                         "acquisition_stage": "http_response"})
        if len(response.body) > self.policy.maximum_bytes:
            raise ResearchError("source_too_large", "The source exceeds the configured size limit.",
                                details={"http_status": response.status_code, "acquisition_stage": "http_response"})
        try:
            extraction = extract_bytes(response.body, content_type=response.headers.get("content-type", ""), source_name=response.final_url,
                                       maximum_characters=self.policy.maximum_bytes)
        except ResearchError as exc:
            exc.details = {"http_status": response.status_code, "redirect_count": response.redirect_count,
                           **source_diagnostics(exc.details, stage="extraction")}
            raise
        warnings = list(extraction.limitations)
        if response.status_code == 206:
            warnings.append("The server returned partial HTTP content; the full resource was not acquired.")
        partial = _partial_extraction(extraction) or response.status_code == 206
        metadata = {**extraction.metadata, "http_status": response.status_code, "redirect_count": response.redirect_count,
                    "acquisition_stage": "extraction", "content_status": extraction.metadata.get("content_status", "text_extracted"),
                    "headers": {key: value for key, value in response.headers.items() if key in {"content-type", "content-range", "etag", "last-modified", "date", "x-ratelimit-remaining", "x-ratelimit-reset"}}}
        return self._acquisition(response.body, extraction, request_url=response.request_url, final_url=response.final_url,
                                 status="partial" if partial else "acquired", version_scope=version_scope,
                                 warnings=warnings, metadata=metadata)

    def import_file(self, path: str | Path, allowed_roots: Iterable[str | Path], *, version_scope: str = "Imported local file; the source version was not independently established.") -> Acquisition:
        target, raw = read_import_file(path, allowed_roots, self.policy.maximum_bytes)
        media = mimetypes.guess_type(target.name)[0] or ""
        extraction = extract_bytes(raw, content_type=media, source_name=target.name, maximum_characters=self.policy.maximum_bytes)
        partial = _partial_extraction(extraction)
        return self._acquisition(raw, extraction, status="partial" if partial else "imported", provenance="user_supplied",
                                 version_scope=version_scope, metadata={**extraction.metadata, "filename": target.name,
                                     "acquisition_stage": "import", "content_status": extraction.metadata.get("content_status", "text_extracted")})

    def import_text(self, text: str, url: str | None = None, provenance: str = "imported_host_record", *, version_scope: str = "Imported text; the original external resource was not independently fetched.") -> Acquisition:
        if provenance not in {"imported_host_record", "user_supplied"}:
            raise ResearchError("invalid_input", "Imported text must retain user-supplied or imported-host provenance.")
        if not isinstance(text, str) or not text.strip():
            raise ResearchError("invalid_input", "Imported source text must be nonempty.")
        if url is not None:
            try:
                parts = urlsplit(url)
                if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None or parts.password is not None or any(ord(c) < 33 for c in url):
                    raise ValueError
            except ValueError:
                raise ResearchError("invalid_input", "The imported source reference must be an HTTP(S) URL without credentials.") from None
        raw = text.encode("utf-8")
        if len(raw) > self.policy.maximum_bytes:
            raise ResearchError("source_too_large", "The imported text exceeds the configured size limit.")
        extraction = extract_bytes(raw, content_type="text/plain; charset=utf-8", source_name="imported.txt", maximum_characters=self.policy.maximum_bytes)
        warnings = [*extraction.limitations, "The host or user supplied this text; the core did not verify that it matches the linked external resource."]
        return self._acquisition(raw, extraction, request_url=url, final_url=url,
                                 status="partial" if _partial_extraction(extraction) else "imported", provenance=provenance,
                                 version_scope=version_scope, warnings=warnings,
                                 metadata={**extraction.metadata, "acquisition_stage": "import",
                                           "content_status": extraction.metadata.get("content_status", "text_extracted")})

    def search(self, provider: str, query: str, *, limit: int = 10):
        from technical_review.research.providers import search
        return search(self, provider, query, limit=limit)

    def github_repository(self, repository: str):
        from technical_review.research.providers import github_repository
        return github_repository(self, repository)

    def github_issues(self, repository: str, *, limit: int = 20):
        from technical_review.research.providers import github_collection
        return github_collection(self, repository, "issues", limit=limit)

    def github_releases(self, repository: str, *, limit: int = 20):
        from technical_review.research.providers import github_collection
        return github_collection(self, repository, "releases", limit=limit)

    def github_file(self, repository: str, commit_sha: str, path: str) -> Acquisition:
        from technical_review.research.providers import github_file
        return github_file(self, repository, commit_sha, path)

    @staticmethod
    def _acquisition(raw: bytes, extraction: Extraction, *, request_url: str | None = None, final_url: str | None = None,
                     status: str, provenance: str = "core_observed", version_scope: str,
                     warnings: list[str] | None = None, metadata: dict | None = None) -> Acquisition:
        return Acquisition(request_url=request_url, final_url=final_url, status=status, content_kind=extraction.content_kind,
                           raw_bytes=raw, normalized_text=extraction.text, raw_sha256=hashlib.sha256(raw).hexdigest(),
                           normalized_sha256=hashlib.sha256(extraction.text.encode("utf-8")).hexdigest(),
                           extractor_version=extraction.extractor_version, coverage=extraction.coverage,
                           truncated=extraction.truncated, limitations=tuple(warnings if warnings is not None else extraction.limitations),
                           version_scope=version_scope, provenance=provenance, metadata=metadata if metadata is not None else extraction.metadata)
