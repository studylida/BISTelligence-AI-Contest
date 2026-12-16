"""Build a single portable idea-flow skill from a reviewed Open-Scout checkout."""

import argparse
import io
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import yaml

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "hosts" / "idea-flow"


def split_skill(text: str, name: str) -> tuple[str, str]:
    marker, metadata, body = text.replace("\r\n", "\n").split("---\n", 2)
    header = yaml.safe_load(metadata)
    if marker or header["name"] != name or not body.strip():
        raise ValueError(f"Invalid skill: {name}")
    return header["metadata"]["version"], body.strip()


def bundle(scout: Path, *, collection: bool = False) -> bytes:
    # Read the CLI and its instructions at the same commit. Never collect untracked local files.
    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", "-C", str(scout), *args])

    commit = git("rev-parse", "HEAD").decode().strip()
    sources = git("ls-tree", "-r", "--name-only", commit, "--", "src/open_scout").decode().splitlines()
    modules = [s for s in sources if s.endswith(".py")]
    if "src/open_scout/__main__.py" not in modules:
        raise ValueError("Open-Scout CLI missing from the specified checkout")
    inputs = {n: git("show", f"{commit}:{n}") for n in ["SKILL.md", "LICENSE", "references/cli.md", *modules]}
    intro = (ENTRY / "entry.md").read_text(encoding="utf-8").strip()
    split_skill(intro, "idea-flow")
    parts = [intro]
    files = {}
    for key, title in [
        ("idea-grill", "Idea Grill"),
        ("open-scout", "Open-Scout"),
        ("tech-review", "Tech Review"),
    ]:
        text = (
            inputs.pop("SKILL.md").decode()
            if key == "open-scout"
            else (ROOT / "skills" / key / "SKILL.md").read_text(encoding="utf-8")
        )
        version, body = split_skill(text, key)
        parts.append(f"---\n\n**{title} {version}**\n\n{body}")
        if collection:
            files[f"{key}/SKILL.md"] = text.encode()

    if collection:
        files["README.md"] = (ENTRY / "USAGE.md").read_text(encoding="utf-8").encode()
        files["open-scout/agents/openai.yaml"] = git("show", f"{commit}:agents/openai.yaml")
        files.update({f"open-scout/{name}": data for name, data in inputs.items()})
    inputs["SKILL.md"] = ("\n\n".join(parts) + "\n").encode()
    inputs["agents/openai.yaml"] = (ENTRY / "agents" / "openai.yaml").read_text(encoding="utf-8").encode()
    files.update({f"idea-flow/{name}": data for name, data in inputs.items()})
    buf = io.BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, data in sorted(files.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    return buf.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--open-scout", type=Path, required=True, help="Open-Scout Git checkout (HEAD)")
    parser.add_argument("--collection", action="store_true", help="Include separate skill folders and usage")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    content = bundle(args.open_scout, collection=args.collection)
    output = args.output or ROOT / "dist" / ("ai-skills.zip" if args.collection else "idea-flow.zip")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as f:
        f.write(content)
    print(output)


if __name__ == "__main__":
    main()
