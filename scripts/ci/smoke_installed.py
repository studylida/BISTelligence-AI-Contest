"""Exercise the installed console command, bundled schema and bundled Skill.

This verifies packaging and installer behavior only. It does not establish a
connection to Codex, Claude Code or Antigravity, or any decision-quality result.
"""

from __future__ import annotations

import argparse
from importlib import metadata, resources
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

import technical_review


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", required=True, type=Path)
    args = parser.parse_args()
    package = Path(technical_review.__file__).resolve()
    require(package.is_relative_to(Path(sys.prefix).resolve()), "Package was not imported from the clean venv.")
    require(not package.is_relative_to(args.checkout.resolve()), "Package was imported from the source checkout.")
    executable = Path(sys.executable).parent / ("tech-review.exe" if os.name == "nt" else "tech-review")
    require(executable.is_file(), "Installed console entry point is missing.")
    version = metadata.version("tech-review-skill")

    with tempfile.TemporaryDirectory(prefix="tech-review-installed-") as temporary:
        root = Path(temporary)

        def invoke(*arguments: str, as_json: bool = True):
            result = subprocess.run([str(executable), *arguments], cwd=root, text=True,
                                    encoding="utf-8", capture_output=True, check=True, timeout=30)
            return json.loads(result.stdout) if as_json else result.stdout.strip()

        require(invoke("version", as_json=False) == version, "CLI and wheel metadata versions disagree.")
        tools = invoke("schema")["tools"]
        require(len(tools) == 18 and "tr_case_create" in tools, "The installed operation catalog is incomplete.")
        require(invoke("schema", "tr_case_create")["type"] == "object", "The installed input schema is missing.")
        workspace = root / "review workspace"
        request = root / "create.json"
        request.write_text(json.dumps({
            "idea": "Synthetic installed-wheel smoke case; no model or product benchmark.",
            "research_mode": "supplied_sources", "idempotency_key": "wheel-smoke-create",
        }), encoding="utf-8")
        created = invoke("call", "tr_case_create", "--input", str(request), "--workspace", str(workspace))
        require(created["status"] == "ok", f"Installed application could not create a case: {created}")
        case_id = created["data"]["case"]["case_id"]
        request.write_text(json.dumps({"case_id": case_id}), encoding="utf-8")
        found = invoke("call", "tr_case_get", "--input", str(request), "--workspace", str(workspace))
        require(found["status"] == "ok" and found["data"]["case"]["case_id"] == case_id,
                "Installed application could not read its persisted case.")

        bundled = resources.files("technical_review").joinpath("bundled_skill", "SKILL.md").read_bytes()
        require(bool(bundled.strip()), "The wheel contains an empty Skill.")
        layouts = {
            "codex": (".codex/config.toml", ".agents/skills/tech-review", "mcp_servers"),
            "claude-code": (".mcp.json", ".claude/skills/tech-review", "mcpServers"),
            "antigravity": (".agents/mcp_config.json", ".agents/skills/tech-review", "mcpServers"),
        }
        for host, (config_relative, skill_relative, server_key) in layouts.items():
            host_workspace = root / f"{host} workspace"
            installed = invoke("install", host, "--workspace", str(host_workspace))
            require(installed["status"] == "ok", f"Bundled Skill installer failed for {host}.")
            require(installed["host_connection"] == "unverified", "An installer must not claim host integration.")
            skill = host_workspace / skill_relative / "SKILL.md"
            require(skill.read_bytes() == bundled, f"Installed {host} Skill differs from the bundled wheel.")
            config = host_workspace / config_relative
            document = (tomllib.loads(config.read_text(encoding="utf-8")) if config.suffix == ".toml"
                        else json.loads(config.read_text(encoding="utf-8")))
            launcher = document[server_key]["tech-review"]
            identity_probe = subprocess.run([
                launcher["command"], "-I", "-c",
                "import json, sys, technical_review\n"
                "print(json.dumps({'prefix': sys.prefix, 'executable': sys.executable, "
                "'package_import': technical_review.__file__}))",
            ], cwd=host_workspace, text=True, encoding="utf-8", capture_output=True, check=True, timeout=30)
            identity = json.loads(identity_probe.stdout)
            diagnostics = (
                f"{host}: command={launcher['command']!r}, executable={identity['executable']!r}, "
                f"prefix={identity['prefix']!r}, package={identity['package_import']!r}; "
                f"expected executable={sys.executable!r}, prefix={sys.prefix!r}, package={str(package)!r}"
            )
            # Directory/file identities accept Windows short-name aliases while
            # distinguishing a venv from the base interpreter it may symlink to.
            require(Path(identity["prefix"]).samefile(sys.prefix),
                    f"The recorded host launcher did not use the clean venv. {diagnostics}")
            require(Path(identity["package_import"]).samefile(package),
                    f"The recorded host launcher did not import the installed wheel. {diagnostics}")
            require(launcher["args"][:3] == ["-m", "technical_review.interfaces.cli", "mcp"],
                    "Installed MCP launcher is incomplete.")
            launched = subprocess.run([launcher["command"], *launcher["args"][:2], "schema"],
                                      cwd=host_workspace, text=True, encoding="utf-8", capture_output=True,
                                      check=True, timeout=30)
            require(json.loads(launched.stdout)["tools"] == tools, "The recorded host launcher cannot import the wheel.")
            removed = invoke("uninstall", host, "--workspace", str(host_workspace))
            require(removed["removed"] is True and not skill.exists(), f"Owned {host} Skill was not removed.")

    print(json.dumps({"status": "passed", "distribution": "tech-review-skill", "version": version,
                      "package_import": str(package), "console_entry_point": str(executable),
                      "checks": ["installed CLI", "bundled domain schema", "persistent case",
                                 "bundled Skill install/uninstall for all three host layouts"],
                      "host_connections": "not tested", "decision_quality": "not evaluated"}))


if __name__ == "__main__":
    main()
