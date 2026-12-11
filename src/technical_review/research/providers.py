"""Unauthenticated public catalogs; discovery is separate from full-source reading."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import TYPE_CHECKING
from urllib.parse import quote, urlencode, urlsplit

from technical_review.research.errors import ResearchError

if TYPE_CHECKING:
    from technical_review.research.service import Acquisition, SourceService


@dataclass(frozen=True)
class DiscoveryItem:
    url: str
    title: str
    description: str
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"url": self.url, "title": self.title, "description": self.description, "metadata": self.metadata}


@dataclass(frozen=True)
class SearchResult:
    query: str
    provider: str
    items: tuple[DiscoveryItem, ...]
    limitations: tuple[str, ...]
    acquisition: "Acquisition | None" = field(default=None, repr=False)
    retry_after_seconds: float | None = None

    @property
    def status(self) -> str:
        return "found" if self.items else "no_results"

    def to_dict(self) -> dict:
        return {"query": self.query, "provider": self.provider, "status": self.status, "provenance": "core_observed",
                "items": [item.to_dict() for item in self.items], "limitations": list(self.limitations),
                "retry_after_seconds": self.retry_after_seconds}


def _limit(limit: int) -> int:
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ResearchError("invalid_input", "Catalog limits must be integers from 1 through 100.")
    return limit


def _json(service: "SourceService", url: str):
    response = service.transport.get(url, accept="application/json")
    try:
        value = json.loads(response.body.decode("utf-8"))
    except (ValueError, UnicodeError):
        raise ResearchError("parse_failed", "The public catalog returned invalid JSON.") from None
    acquisition = service.from_response(response, version_scope="Public catalog response at acquisition time; linked sources require separate acquisition.")
    return value, acquisition


def _safe_link(value) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value)
        return value if parsed.scheme in {"http", "https"} and parsed.hostname and not parsed.username and not parsed.password else None
    except ValueError:
        return None


def search(service: "SourceService", provider: str, query: str, *, limit: int = 10) -> SearchResult:
    limit = _limit(limit)
    transform = service.policy.query_policy.minimize(query)
    query = transform.query
    limitations = ["Public catalog discovery does not cover the entire web, commercial market, or all operational reports.", *transform.limitations]
    if transform.changed:
        limitations.append("Configured names or recognized secrets were generalized before the public query.")
    if provider == "github":
        url = "https://api.github.com/search/repositories?" + urlencode({"q": query, "per_page": limit})
        result, acquisition = _json(service, url)
        if not isinstance(result, dict) or not isinstance(result.get("items"), list):
            raise ResearchError("parse_failed", "The GitHub catalog response is missing repository results.")
        items = []
        for row in result["items"][:limit]:
            if not isinstance(row, dict):
                raise ResearchError("parse_failed", "The GitHub catalog contains a malformed repository entry.")
            link = _safe_link(row.get("html_url"))
            if not link:
                continue
            title = str(row.get("full_name") or row.get("name") or link)
            items.append(DiscoveryItem(link, title, str(row.get("description") or "Repository metadata; implementation and operating behavior require source review."),
                                       {key: row.get(key) for key in ("full_name", "default_branch", "archived", "pushed_at", "updated_at", "license", "stargazers_count", "open_issues_count")}))
        if result.get("incomplete_results"):
            limitations.append("GitHub reports incomplete search results.")
        limitations.append("Repository metadata only. Popularity and timestamps do not establish suitability, maintenance quality, or test execution.")
    elif provider == "crossref":
        url = "https://api.crossref.org/works?" + urlencode({"query.bibliographic": query, "rows": limit})
        result, acquisition = _json(service, url)
        rows = result.get("message", {}).get("items") if isinstance(result, dict) else None
        if not isinstance(rows, list):
            raise ResearchError("parse_failed", "The Crossref response is missing work metadata.")
        items = []
        for row in rows[:limit]:
            if not isinstance(row, dict):
                raise ResearchError("parse_failed", "The Crossref catalog contains a malformed work entry.")
            link = _safe_link(row.get("URL"))
            doi = row.get("DOI")
            if not link and isinstance(doi, str):
                link = "https://doi.org/" + quote(doi, safe="/")
            if not link:
                continue
            titles = row.get("title") or []
            if not isinstance(titles, list):
                raise ResearchError("parse_failed", "The Crossref catalog contains malformed title metadata.")
            title = str(titles[0] if titles else doi or link)
            items.append(DiscoveryItem(link, title, title,
                                       {key: row.get(key) for key in ("DOI", "type", "author", "published", "is-referenced-by-count", "license", "link")}))
        limitations.append("Crossref metadata and recorded citation counts are not full-paper review or evidence of technical validity.")
    elif provider == "arxiv":
        url = "https://export.arxiv.org/api/query?" + urlencode({"search_query": "all:" + query, "start": 0, "max_results": limit})
        response = service.transport.get(url, accept="application/atom+xml")
        if b"<!DOCTYPE" in response.body.upper() or b"<!ENTITY" in response.body.upper():
            raise ResearchError("parse_failed", "The public metadata response contains unsupported XML declarations.")
        try:
            root = ET.fromstring(response.body)
        except ET.ParseError:
            raise ResearchError("parse_failed", "The arXiv catalog returned invalid Atom metadata.") from None
        ns = {"a": "http://www.w3.org/2005/Atom"}
        if root.tag != "{http://www.w3.org/2005/Atom}feed":
            raise ResearchError("parse_failed", "The arXiv response is not an Atom feed.")
        items = []
        for row in root.findall("a:entry", ns)[:limit]:
            link = _safe_link(row.findtext("a:id", default="", namespaces=ns))
            if not link:
                continue
            if "api/errors" in link:
                raise ResearchError("invalid_input", "The arXiv API rejected the search query.")
            title = " ".join(row.findtext("a:title", default=link, namespaces=ns).split())
            summary = " ".join(row.findtext("a:summary", default=title, namespaces=ns).split())
            items.append(DiscoveryItem(link, title, summary,
                                       {"published": row.findtext("a:published", namespaces=ns),
                                        "updated": row.findtext("a:updated", namespaces=ns),
                                        "authors": [item.text for item in row.findall("a:author/a:name", ns)],
                                        "links": [item.attrib for item in row.findall("a:link", ns)]}))
        acquisition = service.from_response(response, version_scope="arXiv Atom metadata at acquisition time; full papers were not acquired.")
        limitations.append("arXiv discovery includes abstracts and metadata; it does not establish peer review, citation count, or implementation quality.")
    else:
        raise ResearchError("capability_unavailable", "Supported public search providers are github, crossref, and arxiv. Global GitHub code search is not a keyless path.")
    return SearchResult(query, provider, tuple(items), tuple(limitations), acquisition)


def _repository(repository: str) -> str:
    if not isinstance(repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or any(part in {".", ".."} for part in repository.split("/")):
        raise ResearchError("invalid_input", "Specify a GitHub repository as owner/name.")
    return repository


def github_repository(service: "SourceService", repository: str) -> tuple[dict, "Acquisition"]:
    repository = _repository(repository)
    result, acquisition = _json(service, "https://api.github.com/repos/" + repository)
    if not isinstance(result, dict) or result.get("full_name", "").casefold() != repository.casefold():
        raise ResearchError("parse_failed", "The GitHub response does not identify the requested repository.")
    return result, acquisition


def github_collection(service: "SourceService", repository: str, collection: str, *, limit: int = 20) -> tuple[list, "Acquisition"]:
    repository = _repository(repository)
    limit = _limit(limit)
    if collection not in {"issues", "releases"}:
        raise ResearchError("invalid_input", "Unsupported GitHub public metadata collection.")
    parameters = {"per_page": limit}
    if collection == "issues":
        parameters["state"] = "all"
    result, acquisition = _json(service, f"https://api.github.com/repos/{repository}/{collection}?" + urlencode(parameters))
    if not isinstance(result, list):
        raise ResearchError("parse_failed", "The GitHub response is not a metadata collection.")
    if any(not isinstance(row, dict) for row in result):
        raise ResearchError("parse_failed", "The GitHub metadata collection contains a malformed entry.")
    return result[:limit], acquisition


def github_file(service: "SourceService", repository: str, commit_sha: str, path: str) -> "Acquisition":
    repository = _repository(repository)
    if not isinstance(commit_sha, str) or not re.fullmatch(r"[0-9a-fA-F]{40}", commit_sha):
        raise ResearchError("invalid_input", "A full 40-character commit SHA is required for a fixed GitHub source file.")
    if not isinstance(path, str) or not path or path.startswith("/") or any(part in {"", ".", ".."} for part in path.split("/")) or "\\" in path:
        raise ResearchError("invalid_input", "Provide a repository-relative source file path without traversal.")
    url = f"https://raw.githubusercontent.com/{repository}/{commit_sha.lower()}/" + quote(path, safe="/")
    return service.acquire(url, version_scope=f"GitHub repository {repository}, commit {commit_sha.lower()}, path {path}.")
