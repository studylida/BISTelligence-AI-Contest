"""Workspace-scoped host installation with namespace ownership and rollback.

Never edit account tokens, global host settings or other servers' entries.
The shared .agents Skill is reference-counted across Codex and Antigravity.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import tomllib
from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path
from uuid import uuid4

from technical_review import __version__

HOSTS = {
    "codex": {"config": ".codex/config.toml", "skill": ".agents/skills/tech-review", "format": "toml"},
    "claude-code": {"config": ".mcp.json", "skill": ".claude/skills/tech-review", "format": "json"},
    "antigravity": {"config": ".agents/mcp_config.json", "skill": ".agents/skills/tech-review", "format": "json"},
}
MANIFEST = ".tech-review/installations.json"
START = "# BEGIN tech-review managed MCP server\n"
END = "# END tech-review managed MCP server\n"


class InstallError(ValueError):
    pass


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _checked_path(root: Path, relative: str) -> Path:
    path = root / relative
    if not path.resolve().is_relative_to(root):
        raise InstallError(f"Installation path escapes the workspace: {relative}")
    current = path
    while current != root:
        if current.is_symlink():
            raise InstallError(f"Installation does not replace symbolic links: {relative}")
        current = current.parent
    return path


def _read(path: Path) -> bytes | None:
    if not path.exists():
        return None
    if not path.is_file():
        raise InstallError(f"Expected a file: {path.name}")
    if path.stat().st_size > 4 * 1024 * 1024:
        raise InstallError(f"Configuration or Skill file exceeds 4 MiB: {path.name}")
    return path.read_bytes()


def _object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InstallError(f"Duplicate JSON configuration key: {key}")
        result[key] = value
    return result


def _json_object(data: bytes | None) -> dict:
    if data is None:
        return {}
    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=_object_pairs)
    except (ValueError, UnicodeError) as exc:
        raise InstallError("Existing JSON is invalid; it was not overwritten") from exc
    if not isinstance(value, dict):
        raise InstallError("Existing configuration must be an object")
    return value


def _json_bytes(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = (path.stat().st_mode & 0o777) if path.exists() else 0o600
    fd, name = tempfile.mkstemp(prefix=".tech-review-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def _lock(root: Path):
    path = _checked_path(root, ".tech-review/install.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise InstallError("Another installation is active or left an interrupted lock; check install.lock before retrying") from None
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(str(os.getpid()))
        yield
    finally:
        path.unlink(missing_ok=True)


def _load_manifest(root: Path) -> dict:
    document = _json_object(_read(_checked_path(root, MANIFEST)))
    if not document:
        return {"schema_version": 1, "hosts": {}, "skills": {}}
    if document.get("schema_version") != 1 or not isinstance(document.get("hosts"), dict) or not isinstance(document.get("skills"), dict):
        raise InstallError("Unsupported installation ownership record; no files changed")
    return document


def _skill_source(explicit: Path | None) -> Path:
    if explicit is not None:
        source = explicit.expanduser().resolve()
    else:
        bundled = Path(str(files("technical_review").joinpath("bundled_skill")))
        source = bundled if (bundled / "SKILL.md").is_file() else Path(__file__).resolve().parents[3] / "skills" / "tech-review"
    if not (source / "SKILL.md").is_file():
        raise InstallError("The packaged tech-review Skill is missing; reinstall the wheel")
    return source


def _source_files(source: Path) -> dict[str, bytes]:
    result = {}
    for path in sorted(source.rglob("*")):
        if path.is_symlink():
            raise InstallError("Skill distribution must not contain symbolic links")
        if path.is_file() and "__pycache__" not in path.parts:
            relative = path.relative_to(source).as_posix()
            if not path.resolve().is_relative_to(source):
                raise InstallError("Skill distribution path escaped its root")
            result[relative] = _read(path)
    if len(result) > 1000:
        raise InstallError("Skill distribution has unexpectedly many files")
    return result


def _read_entry(data: bytes | None, format_: str) -> dict | None:
    if format_ == "json":
        value = _json_object(data)
        servers = value.get("mcpServers", {})
    else:
        try:
            value = tomllib.loads((data or b"").decode("utf-8"))
        except (ValueError, UnicodeError) as exc:
            raise InstallError("Existing TOML is invalid; it was not overwritten") from exc
        servers = value.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise InstallError("The MCP server collection must be an object")
    return servers.get("tech-review")


def _toml_fragment(entry: dict) -> str:
    return "\n" + START + "[mcp_servers.tech-review]\n" + \
        "command = " + json.dumps(entry["command"], ensure_ascii=False) + "\n" + \
        "args = " + json.dumps(entry["args"], ensure_ascii=False) + "\n" + END


def _updated_config(original: bytes | None, format_: str, entry: dict | None, previous: dict | None) -> tuple[bytes | None, str | None]:
    if format_ == "json":
        value = _json_object(original)
        servers = value.setdefault("mcpServers", {})
        if entry is None:
            servers.pop("tech-review", None)
            if not servers:
                value.pop("mcpServers", None)
            return (_json_bytes(value) if value or (previous or {}).get("config_existed") else None), None
        servers["tech-review"] = entry
        return _json_bytes(value), None
    text = (original or b"").decode("utf-8")
    fragment = (previous or {}).get("toml_fragment")
    if fragment:
        if text.count(fragment) != 1:
            raise InstallError("Managed TOML block was edited; preserve the edit and resolve it before updating")
        text = text.replace(fragment, "", 1)
    if entry is None:
        return (text.encode() if text or (previous or {}).get("config_existed") else None), None
    fragment = _toml_fragment(entry)
    updated = text + fragment
    tomllib.loads(updated)
    return updated.encode(), fragment


def _apply(root: Path, changes: dict[str, bytes | None]) -> str:
    """Backup first, atomically replace files, restore applied files on failure."""
    changes = {relative: data for relative, data in changes.items()
               if _read(_checked_path(root, relative)) != data}
    if not changes:
        return ""
    before = {relative: _read(_checked_path(root, relative)) for relative in changes}
    backup = _checked_path(root, f".tech-review/installation-backups/{uuid4()}")
    backup.mkdir(parents=True)
    for index, (relative, data) in enumerate(before.items()):
        if data is not None:
            _atomic_write(backup / f"{index}.bin", data)
    _atomic_write(backup / "manifest.json", _json_bytes({
        "files": [{"path": relative, "before_file": f"{index}.bin" if data is not None else None,
                   "before_sha256": _digest(data) if data is not None else None}
                  for index, (relative, data) in enumerate(before.items())]}))
    applied = []
    try:
        for relative, data in changes.items():
            path = _checked_path(root, relative)
            if _read(path) != before[relative]:
                raise InstallError("A target changed during installation; no concurrent edit will be overwritten")
            if data is None:
                path.unlink(missing_ok=True)
            else:
                _atomic_write(path, data)
            applied.append(relative)
    except BaseException:
        for relative in reversed(applied):
            path = _checked_path(root, relative)
            if before[relative] is None:
                path.unlink(missing_ok=True)
            else:
                _atomic_write(path, before[relative])
        raise
    return str(backup)


def install_host(host: str, workspace: Path, *, command: list[str] | None = None,
                 skill_source: Path | None = None, input_roots: list[Path] | None = None) -> dict:
    if host not in HOSTS:
        raise InstallError(f"Unknown host: {host}. Choose codex, claude-code or antigravity")
    root = workspace.expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    layout = HOSTS[host]
    # A venv executable may be a symlink. Resolving it would lose the venv's
    # site-packages and make the installed MCP launcher unable to import us.
    launcher = list(command) if command is not None else [str(Path(sys.executable).absolute()), "-m", "technical_review.interfaces.cli",
                                                         "mcp", "--workspace", str(root)]
    for input_root in input_roots or []:
        launcher.extend(["--input-root", str(input_root.expanduser().resolve())])
    if not launcher or any(not isinstance(arg, str) or not arg for arg in launcher):
        raise InstallError("The launch command must be a nonempty argument list")
    entry = {"command": launcher[0], "args": launcher[1:]}
    if host == "claude-code":
        entry["type"] = "stdio"
    incoming = _source_files(_skill_source(skill_source))
    with _lock(root):
        manifest = _load_manifest(root)
        previous = manifest["hosts"].get(host)
        config = _read(_checked_path(root, layout["config"]))
        current_entry = _read_entry(config, layout["format"])
        if previous is None and current_entry is not None:
            raise InstallError("A tech-review MCP entry exists without ownership; it was not replaced")
        if previous is not None and current_entry != previous["entry"]:
            raise InstallError("The tech-review MCP entry was changed outside this installer; it was preserved")
        owned = manifest["skills"].get(layout["skill"])
        existing_files = owned["files"] if owned else {}
        for relative, digest in existing_files.items():
            data = _read(_checked_path(root, f"{layout['skill']}/{relative}"))
            if data is None or _digest(data) != digest:
                raise InstallError(f"An installed Skill file was changed and was preserved: {relative}")
        changes = {}
        for relative, data in incoming.items():
            destination = f"{layout['skill']}/{relative}"
            existing = _read(_checked_path(root, destination))
            if existing is not None and relative not in existing_files:
                raise InstallError(f"An unowned Skill file already exists: {relative}")
            changes[destination] = data
        for relative in existing_files.keys() - incoming.keys():
            changes[f"{layout['skill']}/{relative}"] = None
        new_config, fragment = _updated_config(config, layout["format"], entry, previous)
        changes[layout["config"]] = new_config
        owners = sorted(set((owned or {}).get("owners", [])) | {host})
        manifest["skills"][layout["skill"]] = {"owners": owners, "files": {p: _digest(b) for p, b in incoming.items()}}
        manifest["hosts"][host] = {"config": layout["config"], "skill": layout["skill"], "entry": entry,
                                   "version": __version__, "config_existed": previous["config_existed"] if previous else config is not None,
                                   "toml_fragment": fragment}
        changes[MANIFEST] = _json_bytes(manifest)
        backup = _apply(root, changes)
    return {"status": "ok", "host": host, "version": __version__, "workspace": str(root),
            "skill_path": str(root / layout["skill"]), "config_path": str(root / layout["config"]),
            "backup_path": backup or None, "host_connection": "unverified",
            "next_action": "Open the workspace in the host, allow its normal workspace/MCP trust flow, and call tr_runtime."}


def uninstall_host(host: str, workspace: Path) -> dict:
    if host not in HOSTS:
        raise InstallError(f"Unknown host: {host}")
    root = workspace.expanduser().resolve()
    layout = HOSTS[host]
    with _lock(root):
        manifest = _load_manifest(root)
        previous = manifest["hosts"].get(host)
        if previous is None:
            return {"status": "ok", "host": host, "removed": False, "reason": "not_installed_by_this_tool"}
        config = _read(_checked_path(root, layout["config"]))
        if _read_entry(config, layout["format"]) != previous["entry"]:
            raise InstallError("The MCP entry was changed outside this installer; it was preserved")
        owned = manifest["skills"].get(layout["skill"])
        if not owned or host not in owned["owners"]:
            raise InstallError("Skill ownership is inconsistent; files were preserved")
        changes = {}
        remaining_owners = [owner for owner in owned["owners"] if owner != host]
        if remaining_owners:
            owned["owners"] = remaining_owners
        else:
            for relative, digest in owned["files"].items():
                destination = f"{layout['skill']}/{relative}"
                current = _read(_checked_path(root, destination))
                if current is None or _digest(current) != digest:
                    raise InstallError(f"An installed Skill file was changed and was preserved: {relative}")
                changes[destination] = None
            del manifest["skills"][layout["skill"]]
        updated, _ = _updated_config(config, layout["format"], None, previous)
        changes[layout["config"]] = updated
        del manifest["hosts"][host]
        changes[MANIFEST] = _json_bytes(manifest)
        backup = _apply(root, changes)
    return {"status": "ok", "host": host, "removed": True, "backup_path": backup,
            "shared_skill_retained": bool(remaining_owners), "case_data_retained": True}
