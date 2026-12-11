"""Explicit import roots and bounded regular-file reads."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Iterable

from technical_review.research.errors import ResearchError


def resolve_import_path(path: str | Path, allowed_roots: Iterable[str | Path]) -> Path:
    try:
        target = Path(path).expanduser().resolve(strict=True)
        roots = [Path(root).expanduser().resolve(strict=True) for root in allowed_roots]
    except (OSError, RuntimeError, ValueError):
        raise ResearchError("access_denied", "The registered input path or root is unavailable.") from None
    if not roots or not any(target == root or (root.is_dir() and target.is_relative_to(root)) for root in roots):
        raise ResearchError("policy_blocked", "The input file is outside the explicitly registered input roots.")
    if not target.is_file():
        raise ResearchError("unsupported_format", "Local source imports require a regular file.")
    return target


def read_import_file(path: str | Path, allowed_roots: Iterable[str | Path], maximum_bytes: int) -> tuple[Path, bytes]:
    roots = tuple(allowed_roots)
    target = resolve_import_path(path, roots)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    descriptor = None
    try:
        descriptor = os.open(target, flags)
        observed = os.fstat(descriptor)
        if not stat.S_ISREG(observed.st_mode):
            raise ResearchError("policy_blocked", "The source changed to a non-regular file before reading.")
        # Linux's descriptor path catches parent-directory symlink swaps. Other OSes
        # are covered by the resolved-path and post-open inode checks below.
        descriptor_path = Path(f"/proc/self/fd/{descriptor}")
        if descriptor_path.exists():
            opened = descriptor_path.resolve(strict=True)
            if opened != target:
                raise ResearchError("policy_blocked", "The source location changed during import.")
            resolve_import_path(opened, roots)
        after = target.stat()
        if (observed.st_dev, observed.st_ino) != (after.st_dev, after.st_ino):
            raise ResearchError("policy_blocked", "The source file changed during import.")
        if observed.st_size > maximum_bytes:
            raise ResearchError("source_too_large", "The source exceeds the configured uncompressed size limit.")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = None
            content = handle.read(maximum_bytes + 1)
            final = os.fstat(handle.fileno())
        if len(content) > maximum_bytes:
            raise ResearchError("source_too_large", "The source exceeds the configured uncompressed size limit.")
        if (observed.st_size, observed.st_mtime_ns) != (final.st_size, final.st_mtime_ns):
            raise ResearchError("source_changed", "The source changed during reading; retry the import.", retryable=True)
        return target, content
    except ResearchError:
        raise
    except (OSError, ValueError):
        raise ResearchError("access_denied", "The source file could not be read within the registered input roots.") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)
