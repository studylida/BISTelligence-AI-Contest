"""Internal disposable PDF parser. Invoke only through extract_bytes()."""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import asdict, replace

from technical_review.research.errors import ResearchError
from technical_review.research.extraction import _extract_pdf_direct


def main() -> int:
    logging.disable(logging.CRITICAL)
    limits = False
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
        limits = True
    except (ImportError, AttributeError, OSError, ValueError):
        pass
    try:
        maximum_characters, maximum_pages = int(sys.argv[1]), int(sys.argv[2])
        if not 1 <= maximum_characters <= 25 * 1024 * 1024 or not 1 <= maximum_pages <= 500:
            raise ResearchError("invalid_input", "PDF extraction limits are outside supported bounds.")
        raw = sys.stdin.buffer.read(25 * 1024 * 1024 + 1)
        if len(raw) > 25 * 1024 * 1024:
            raise ResearchError("source_too_large", "The PDF exceeds its parser input limit.")
        result = _extract_pdf_direct(raw, maximum_characters, maximum_pages)
        if not limits:
            result = replace(result, limitations=(*result.limitations, "The current OS did not provide hard PDF parser memory and CPU limits; wall-clock and output limits remain active."))
        print(json.dumps({"extraction": asdict(result)}, ensure_ascii=False))
    except ResearchError as error:
        print(json.dumps({"error": {"code": error.code, "message": error.message}}))
    except Exception:
        print(json.dumps({"error": {"code": "parse_failed", "message": "The PDF parser could not produce a bounded text extraction."}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
