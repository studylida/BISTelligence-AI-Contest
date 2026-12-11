"""Public acquisition API, lazily loaded to keep policy modules independent."""

from importlib import import_module

__all__ = ["SourceService", "SourcePolicy", "Acquisition", "PublicHTTPTransport", "HTTPResult", "ResearchError", "SearchResult", "DiscoveryItem", "read_source", "select_context", "validate_anchor", "extract_bytes"]

_MODULES = {
    "SourceService": "technical_review.research.service",
    "Acquisition": "technical_review.research.service",
    "SourcePolicy": "technical_review.policy.sources",
    "PublicHTTPTransport": "technical_review.research.transport",
    "HTTPResult": "technical_review.research.transport",
    "ResearchError": "technical_review.research.errors",
    "SearchResult": "technical_review.research.providers",
    "DiscoveryItem": "technical_review.research.providers",
    "read_source": "technical_review.research.context",
    "select_context": "technical_review.research.context",
    "validate_anchor": "technical_review.research.context",
    "extract_bytes": "technical_review.research.extraction",
}


def __getattr__(name):
    if name not in _MODULES:
        raise AttributeError(name)
    result = getattr(import_module(_MODULES[name]), name)
    globals()[name] = result
    return result
