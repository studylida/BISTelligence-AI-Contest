"""Tag an explicitly versioned main commit only after its required CI jobs pass.

The workflow grants repository write access only to this dependent job. Existing
tags are never replaced, development suffixes are not promoted, and no package
registry is published. This records implementation validation, not product
quality, host compatibility or independent superiority.
"""
from __future__ import annotations

import ast
import os
from pathlib import Path
import re
import subprocess
import tomllib


def git(*arguments: str) -> str:
    return subprocess.check_output(["git", *arguments], text=True).strip()


def main() -> None:
    if os.environ.get("GITHUB_EVENT_NAME") != "push" or os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise SystemExit("Version tags are created only by the successful main push workflow.")
    expected = os.environ.get("GITHUB_SHA", "")
    if not re.fullmatch(r"[0-9a-f]{40}", expected) or git("rev-parse", "HEAD") != expected:
        raise SystemExit("The checkout does not match the tested commit.")
    root = Path(__file__).resolve().parents[2]
    version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version):
        print(f"Development build {version}; no release tag requested.")
        return
    module = ast.parse((root / "src/technical_review/__init__.py").read_text(encoding="utf-8"))
    declared = [ast.literal_eval(node.value) for node in module.body
                if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "__version__"
                                                       for target in node.targets)]
    if declared != [version]:
        raise SystemExit("Package metadata and implementation versions disagree.")
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    if f"## [{version}]" not in changelog:
        raise SystemExit("A version-specific changelog entry is required before tagging.")
    tag = f"v{version}"
    if git("ls-remote", "--tags", "origin", f"refs/tags/{tag}"):
        print(f"Preserved existing tag {tag}; it was not moved.")
        return
    message = (
        f"Tech Review Skill {version}\n\n"
        "Passed the required core, clean-package and real-container CI jobs.\n"
        "Actual agent sessions, independent decision quality and competitive superiority "
        "remain separate validation gates; see docs/STATUS.md."
    )
    subprocess.run([
        "git", "-c", "user.name=github-actions[bot]", "-c",
        "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "tag", "-a", tag, expected, "-m", message,
    ], check=True)
    subprocess.run(["git", "push", "origin", f"refs/tags/{tag}"], check=True)
    print(f"Recorded {tag} at tested commit {expected}.")


if __name__ == "__main__":
    main()
