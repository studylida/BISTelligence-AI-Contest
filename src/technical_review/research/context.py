"""Budgeted source excerpts with stable character coordinates and required context.

This is deterministic lexical retrieval, not semantic verification. A selected
span and every supplied dependency retain exact offsets into normalized text.
"""

from __future__ import annotations

import bisect
import json
import re

from technical_review.research.errors import ResearchError


def _line_offsets(text: str) -> list[int]:
    offsets = [0]
    offsets.extend(match.end() for match in re.finditer("\n", text))
    # A terminal newline is part of the last line, not an extra content line.
    if len(offsets) > 1 and offsets[-1] == len(text):
        offsets.pop()
    return offsets


def read_source(text: str, start: int = 1, end: int | None = None, *, unit: str = "line", max_characters: int = 20000) -> dict:
    if not isinstance(text, str) or type(start) is not int or (end is not None and type(end) is not int) or type(max_characters) is not int or max_characters < 1:
        raise ResearchError("invalid_input", "Source ranges require integer bounds and a positive output budget.")
    offsets = _line_offsets(text)
    if unit == "line":
        last = len(offsets) if text else 0
        requested_end = last if end is None else end
        if start < 1 or requested_end < start or start > last or requested_end > last:
            raise ResearchError("invalid_anchor", "The requested inclusive line range is outside the source.")
        low = offsets[start - 1]
        high = offsets[requested_end] if requested_end < last else len(text)
    elif unit == "character":
        low, high = start, len(text) if end is None else end
        if low < 0 or high <= low or high > len(text):
            raise ResearchError("invalid_anchor", "The requested character range is outside the source.")
    else:
        raise ResearchError("invalid_input", "Source range units are line or character.")
    bounded_end = min(high, low + max_characters)
    start_line = bisect.bisect_right(offsets, low)
    end_line = bisect.bisect_right(offsets, max(low, bounded_end - 1))
    return {"unit": "character", "start": low, "end": bounded_end, "excerpt": text[low:bounded_end],
            "start_line": start_line, "end_line": end_line,
            "locator": f"normalized text lines {start_line}-{end_line}; characters {low}:{bounded_end}",
            "requested_unit": unit, "truncated": bounded_end < high,
            "next_start": bounded_end if bounded_end < high else None, "next_unit": "character" if bounded_end < high else None}


def validate_anchor(text: str, start: int, end: int, excerpt: str | None = None) -> bool:
    if type(start) is not int or type(end) is not int or start < 0 or end <= start or end > len(text):
        raise ResearchError("invalid_anchor", "The source anchor is outside the normalized text.")
    if excerpt is not None and text[start:end] != excerpt:
        raise ResearchError("invalid_anchor", "The quoted excerpt does not match the referenced source range.")
    return True


def _passages(text: str) -> list[dict]:
    offsets = _line_offsets(text)
    rows = text.splitlines(keepends=True)
    passages = []
    heading_refs: dict[int, tuple[int, int]] = {}
    current_start = None
    current_end = None
    current_headings: list[tuple[int, int]] = []

    def flush() -> None:
        nonlocal current_start, current_end
        if current_start is not None and current_end is not None and text[current_start:current_end].strip():
            passages.append({"start": current_start, "end": current_end, "headings": list(current_headings), "is_heading": False})
        current_start = current_end = None

    for index, row in enumerate(rows):
        low, high = offsets[index], offsets[index] + len(row)
        heading = re.match(r"^(#{1,6})\s+\S", row)
        if heading:
            flush()
            level = len(heading.group(1))
            heading_refs = {depth: ref for depth, ref in heading_refs.items() if depth < level}
            dependencies = [heading_refs[depth] for depth in sorted(heading_refs)]
            passages.append({"start": low, "end": high, "headings": dependencies, "is_heading": True})
            heading_refs[level] = (low, high)
        elif not row.strip():
            flush()
        else:
            if current_start is None:
                current_start = low
                current_headings = [heading_refs[depth] for depth in sorted(heading_refs)]
            current_end = high
            if high - current_start >= 1600:
                flush()
    flush()
    return passages


def select_context(text: str, query: str, *, max_characters: int = 12000, limit: int = 6, required_ranges: dict[int, list[tuple[int, int]]] | None = None) -> dict:
    if type(max_characters) is not int or max_characters < 1 or type(limit) is not int or limit < 1:
        raise ResearchError("invalid_input", "Context budgets and passage limits must be positive integers.")
    if not isinstance(query, str) or not query.strip():
        raise ResearchError("invalid_input", "Context search requires a nonempty query.")
    terms = list(dict.fromkeys(term.casefold() for term in re.findall(r"[\w.-]{2,}", query)))
    passages = _passages(text)
    scored = []
    for index, passage in enumerate(passages):
        body = text[passage["start"]:passage["end"]].casefold()
        count = sum(min(body.count(term), 3) for term in terms)
        if count:
            scored.append((count, index, passage))
    scored.sort(key=lambda row: (-row[0], row[1]))
    selected: list[dict] = []
    seen: set[tuple[int, int]] = set()
    omitted: list[dict] = []
    picked = 0
    for _, index, passage in scored:
        if picked >= limit:
            break
        key = (passage["start"], passage["end"])
        if key in seen:
            continue
        dependencies = list(passage["headings"])
        dependencies.extend((required_ranges or {}).get(passage["start"], []))
        # Nearby explicitly labeled conditions are relevant context candidates;
        # this heuristic does not claim to recover every semantic dependency.
        for neighbor in passages[max(0, index - 1):index + 2]:
            if neighbor is passage or neighbor["headings"] != passage["headings"]:
                continue
            beginning = text[neighbor["start"]:neighbor["end"]][:100]
            if re.match(r"\s*(?:conditions?|environment|limitations?|version|조건|환경|제한|버전)\b", beginning, re.IGNORECASE):
                dependencies.append((neighbor["start"], neighbor["end"]))
        bundle = []
        valid = True
        for low, high in dict.fromkeys([*dependencies, key]):
            try:
                validate_anchor(text, low, high)
            except ResearchError:
                valid = False
                break
            if (low, high) not in seen:
                item = read_source(text, low, high, unit="character", max_characters=len(text) or 1)
                item["role"] = "match" if (low, high) == key else "required_context"
                item["required_context_refs"] = [{"start": a, "end": b} for a, b in dependencies] if (low, high) == key else []
                bundle.append(item)
        if not valid:
            omitted.append({"start": key[0], "end": key[1], "reason": "required_context_missing"})
            continue
        candidate = [*selected, *bundle]
        if len(json.dumps(candidate, ensure_ascii=False, separators=(",", ":"))) > max_characters:
            omitted.append({"start": key[0], "end": key[1], "reason": "context_budget"})
            continue
        selected = candidate
        seen.update((item["start"], item["end"]) for item in bundle)
        picked += 1
    return {"query": query, "snippets": selected, "omitted": omitted, "matching_passages": len(scored),
            "serialized_characters": len(json.dumps(selected, ensure_ascii=False, separators=(",", ":"))),
            "limitations": ["Lexical source search; this does not prove complete coverage or semantic support.",
                            "Heading context and explicitly supplied dependencies are retained together; other unstated conditions still require host review."]}
