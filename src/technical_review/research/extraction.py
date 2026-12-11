"""Conservative text extraction with explicit coverage and original-byte retention."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from technical_review.research.errors import ResearchError


@dataclass(frozen=True)
class Extraction:
    text: str
    content_kind: str
    extractor_version: str
    coverage: str
    truncated: bool = False
    limitations: tuple[str, ...] = ()
    metadata: dict = field(default_factory=dict)


_CODE_SUFFIXES = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".rs", ".go", ".java", ".c", ".h", ".cpp", ".hpp", ".cs", ".sh", ".sql", ".toml", ".yaml", ".yml", ".jsonl", ".ipynb"}
_TEXT_SUFFIXES = {".txt", ".md", ".rst", ".csv", ".tsv", ".xml", ".json", ".log", ".LICENSE"}


def _decode(raw: bytes, content_type: str) -> tuple[str, list[str]]:
    charset = re.search(r"charset\s*=\s*[\"']?([A-Za-z0-9._-]+)", content_type, re.IGNORECASE)
    encoding = charset.group(1) if charset else "utf-8-sig"
    try:
        return raw.decode(encoding, errors="strict"), []
    except LookupError:
        raise ResearchError("unsupported_format", "The source declares an unsupported character encoding.") from None
    except UnicodeDecodeError:
        text = raw.decode(encoding, errors="replace")
        return text, ["Some source bytes could not be decoded; replacement characters are present. Inspect the original bytes for affected claims."]


def _line_endings(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


class _VisibleHTML(HTMLParser):
    _IGNORE = {"script", "style", "template", "noscript", "svg"}
    _BLOCK = {"p", "div", "section", "article", "header", "footer", "nav", "main", "aside", "blockquote", "ul", "ol", "pre", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title: list[str] = []
        self.ignored: list[str] = []
        self.in_title = False
        self.has_table = False
        self.merged_cells = False
        self.has_image = False
        self.heading = False
        self.has_html_redirect = False
        self.has_challenge = False
        self.has_script = False
        self.has_app_root = False
        self.noscript_text: list[str] = []

    def handle_starttag(self, tag: str, attrs):
        attributes = dict(attrs)
        # Observe markup only. Never follow a meta refresh, execute scripts or
        # export their targets as diagnostic metadata.
        if tag == "meta" and (attributes.get("http-equiv") or "").strip().lower() == "refresh":
            self.has_html_redirect |= bool(re.search(r"(?:^|;)\s*url\s*=", attributes.get("content") or "", re.IGNORECASE))
        if tag == "script":
            self.has_script = True
            self.has_challenge |= "/cdn-cgi/challenge-platform/" in (attributes.get("src") or "").lower()
        if tag == "form":
            self.has_challenge |= (attributes.get("id") or "").lower() in {"challenge-form", "challenge-stage"}
        if tag in {"div", "main"} and (attributes.get("id") or "").lower() in {"app", "root", "__next", "__nuxt"}:
            self.has_app_root = True
        if self.ignored:
            if tag not in {"br", "img", "meta", "link", "input", "hr", "source", "wbr", "area", "base", "embed", "param", "track", "col"}:
                self.ignored.append(tag)
            return
        if tag in self._IGNORE or "hidden" in attributes or (attributes.get("aria-hidden") or "").lower() == "true":
            self.ignored.append(tag)
            return
        if tag == "title":
            self.in_title = True
        elif re.fullmatch(r"h[1-6]", tag):
            self.parts.append("\n\n" + "#" * int(tag[1]) + " ")
            self.heading = True
        elif tag == "br":
            self.parts.append("\n")
        elif tag in self._BLOCK:
            self.parts.append("\n\n")
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag == "tr":
            self.has_table = True
            self.parts.append("\n| ")
        elif tag in {"td", "th"}:
            self.merged_cells |= attributes.get("rowspan", "1") != "1" or attributes.get("colspan", "1") != "1"
        elif tag == "img":
            self.has_image = True
            if attributes.get("alt"):
                self.parts.append(" [image alt: " + attributes["alt"] + "] ")

    def handle_endtag(self, tag: str):
        if self.ignored:
            if tag in self.ignored:
                position = len(self.ignored) - 1 - self.ignored[::-1].index(tag)
                self.ignored = self.ignored[:position]
            return
        if tag == "title":
            self.in_title = False
        elif re.fullmatch(r"h[1-6]", tag):
            self.parts.append("\n\n")
            self.heading = False
        elif tag in self._BLOCK:
            self.parts.append("\n\n")
        elif tag in {"td", "th"}:
            self.parts.append(" | ")
        elif tag == "tr":
            self.parts.append("\n")

    def handle_data(self, data: str):
        if self.ignored:
            if "noscript" in self.ignored:
                self.noscript_text.append(data)
            return
        if self.in_title:
            self.title.append(data)
        else:
            self.parts.append(data)


def extract_bytes(raw: bytes, *, content_type: str = "", source_name: str = "", maximum_characters: int = 25 * 1024 * 1024, maximum_pdf_pages: int = 500) -> Extraction:
    if not isinstance(raw, bytes):
        raise ResearchError("invalid_input", "Source extraction requires bytes.")
    media_type = content_type.split(";", 1)[0].lower().strip()
    suffix = PurePosixPath(urlsplit(source_name).path or source_name).suffix.lower()
    if raw.startswith(b"%PDF-") or media_type == "application/pdf" or suffix == ".pdf":
        return _extract_pdf(raw, maximum_characters, maximum_pdf_pages)
    if b"\x00" in raw[:4096] and not re.search(r"charset\s*=\s*[\"']?utf-?(?:16|32)", content_type, re.IGNORECASE):
        raise ResearchError("unsupported_format", "Binary content has no supported text extractor.")
    text, warnings = _decode(raw, content_type)
    text = _line_endings(text)
    if media_type in {"text/html", "application/xhtml+xml"} or suffix in {".html", ".htm"} or re.match(r"\s*(?:<!doctype html|<html[\s>])", text, re.IGNORECASE):
        parser = _VisibleHTML()
        try:
            parser.feed(text)
            parser.close()
        except Exception:
            raise ResearchError("parse_failed", "HTML text extraction failed; the original source was not interpreted.") from None
        normalized = re.sub(r"\n[ \t]*\n(?:[ \t]*\n)+", "\n\n", "".join(parser.parts)).strip()
        warnings += ["Only the fetched HTML text was extracted; client-rendered content and script execution are not included."]
        content_status = "text_extracted"
        coverage = "Visible text in the fetched HTML response; scripts and styling excluded."
        if parser.has_html_redirect:
            content_status = "html_redirect"
            coverage = "Visible text of an HTML refresh page; the refresh destination was not acquired."
            warnings.append("HTML meta-refresh markup was detected. This may be a redirect notice rather than the requested document; use a verified public destination or a raw source path. No HTML redirect was followed.")
        elif parser.has_challenge:
            content_status = "html_interstitial"
            coverage = "Visible text of an HTML access-challenge page; the requested document was not confirmed."
            warnings.append("HTML access-challenge markup was detected. The extracted notice is not confirmed document content; use an accessible public source path or disclose the limitation.")
        elif not normalized and parser.has_script and (parser.has_app_root or re.search(r"javascript", " ".join(parser.noscript_text), re.IGNORECASE)):
            content_status = "client_rendered_shell"
            coverage = "An HTML application shell was fetched without extractable document text."
            warnings.append("An empty script-backed application shell was detected. Client-rendered document content was not acquired; use a public text, raw or export endpoint.")
        if parser.merged_cells:
            warnings.append("Merged HTML table cells were serialized as text; inspect the original table before interpreting cell relationships.")
        if parser.has_image:
            warnings.append("Images were not visually interpreted; available alternative text is labeled separately.")
        title = " ".join("".join(parser.title).split())
        return _bounded(normalized, "html", "html-visible/1.1", coverage, maximum_characters,
                        warnings, {"title": title, "has_tables": parser.has_table, "has_merged_cells": parser.merged_cells,
                                   "content_status": content_status})
    if media_type == "application/json" or suffix == ".json":
        try:
            parsed = json.loads(text)
            text = json.dumps(parsed, ensure_ascii=False, indent=2, allow_nan=False)
        except (ValueError, TypeError):
            raise ResearchError("parse_failed", "The source declares JSON but cannot be parsed as finite JSON data.") from None
        return _bounded(text, "metadata", "json/1.0", "JSON response content; metadata is not the referenced full article or repository.", maximum_characters, warnings)
    allowed_media = (not media_type or media_type.startswith("text/") or media_type in {"application/xml", "application/atom+xml", "application/rss+xml", "application/javascript", "application/x-yaml", "application/octet-stream"})
    if not allowed_media and suffix not in _CODE_SUFFIXES | _TEXT_SUFFIXES:
        raise ResearchError("unsupported_format", "The source media type has no supported text extractor.")
    if media_type == "application/octet-stream" and suffix not in _CODE_SUFFIXES | _TEXT_SUFFIXES:
        raise ResearchError("unsupported_format", "Unknown binary media is not treated as readable text.")
    kind = "code" if suffix in _CODE_SUFFIXES else "text"
    return _bounded(text, kind, "plain-text/1.0", "Decoded text of the fetched/imported file with line endings normalized.", maximum_characters, warnings)


def _bounded(text: str, kind: str, version: str, coverage: str, maximum: int, warnings: list[str], metadata: dict | None = None) -> Extraction:
    truncated = len(text) > maximum
    if truncated:
        text = text[:maximum]
        warnings.append("Extracted text was truncated at the configured character limit; omitted content is not reviewed.")
    if not text.strip() and (metadata or {}).get("content_status") not in {"html_redirect", "html_interstitial", "client_rendered_shell"}:
        raise ResearchError("parse_failed", "The source contains no extractable text; no full-content review was performed.",
                            details={"acquisition_stage": "extraction", "content_status": "no_extractable_text"})
    return Extraction(text, kind, version, coverage, truncated, tuple(warnings), metadata or {})


def _extract_pdf(raw: bytes, maximum_characters: int, maximum_pages: int) -> Extraction:
    """Keep an untrusted parser in a disposable, time-bounded trusted worker.

    This is parser resource isolation, not a container or arbitrary-code sandbox.
    POSIX workers additionally cap address space and CPU; other OSes advertise
    that those hard limits are unavailable.
    """
    if maximum_characters < 1 or maximum_pages < 1 or len(raw) > 25 * 1024 * 1024:
        raise ResearchError("source_too_large", "PDF input or extraction bounds exceed supported limits.")
    environment = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP") if key in os.environ}
    environment["PYTHONIOENCODING"] = "utf-8"
    try:
        process = subprocess.run([sys.executable, "-m", "technical_review.research.pdf_worker", str(maximum_characters), str(maximum_pages)],
                                 input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=environment, timeout=20, check=False)
    except subprocess.TimeoutExpired:
        raise ResearchError("timeout", "PDF extraction exceeded its 20-second parser budget.") from None
    except OSError:
        raise ResearchError("capability_unavailable", "The isolated PDF text worker could not be started.") from None
    if process.returncode != 0:
        raise ResearchError("parse_failed", "The PDF parser stopped before completing; no complete extraction was recorded.")
    try:
        data = json.loads(process.stdout)
        if data.get("error"):
            raise ResearchError(data["error"]["code"], data["error"]["message"])
        result = data["extraction"]
        return Extraction(result["text"], result["content_kind"], result["extractor_version"], result["coverage"], result["truncated"],
                          tuple(result["limitations"]), result["metadata"])
    except ResearchError:
        raise
    except (ValueError, KeyError, TypeError):
        raise ResearchError("parse_failed", "The PDF text worker returned an invalid result.") from None


def _extract_pdf_direct(raw: bytes, maximum_characters: int, maximum_pages: int) -> Extraction:
    try:
        from pypdf import PdfReader
    except ImportError:
        raise ResearchError("capability_unavailable", "PDF extraction requires the installed pypdf optional dependency.") from None
    try:
        reader = PdfReader(io.BytesIO(raw), strict=False)
        if reader.is_encrypted and reader.decrypt("") == 0:
            raise ResearchError("access_denied", "The PDF is encrypted and cannot be read without credentials.")
        page_count = len(reader.pages)
        selected = min(page_count, maximum_pages)
        pieces: list[str] = []
        empty_pages: list[int] = []
        mapping: list[dict] = []
        count = 0
        for number in range(selected):
            extracted = reader.pages[number].extract_text() or ""
            if not extracted.strip():
                empty_pages.append(number + 1)
            piece = f"\n# PDF page {number + 1}\n\n" + _line_endings(extracted)
            remaining = maximum_characters - count
            if remaining <= 0:
                break
            piece = piece[:remaining]
            mapping.append({"page": number + 1, "start": count, "end": count + len(piece)})
            pieces.append(piece)
            count += len(piece)
        if len(empty_pages) == len(mapping):
            raise ResearchError("parse_failed", "The PDF has no extractable text; OCR or visual inspection is required.")
        warnings = ["PDF text extraction does not verify visual reading order, merged table cells, equations, or figures."]
        if empty_pages:
            warnings.append(f"No extractable text on {len(empty_pages)} visited pages; those pages need visual inspection or OCR.")
        truncated = len(mapping) < page_count or count >= maximum_characters
        if truncated:
            warnings.append("PDF extraction stopped at the configured page or character limit.")
        return Extraction("".join(pieces), "pdf", "pypdf-text/1.0", f"Text extraction visited {len(mapping)} of {page_count} PDF pages.",
                          truncated, tuple(warnings), {"page_count": page_count, "page_ranges": mapping, "empty_pages": empty_pages})
    except ResearchError:
        raise
    except Exception:
        raise ResearchError("parse_failed", "The PDF could not be parsed as supported text.") from None
