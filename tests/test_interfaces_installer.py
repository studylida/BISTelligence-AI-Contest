import json
import tomllib
from pathlib import Path

import pytest

from technical_review.interfaces import installer
from technical_review.interfaces.installer import InstallError, install_host, uninstall_host


@pytest.fixture
def skill_source(tmp_path):
    root = tmp_path / "distribution"
    (root / "references").mkdir(parents=True)
    (root / "SKILL.md").write_text("---\nname: tech-review\ndescription: Technical decisions.\n---\n# Review\n")
    (root / "references/guide.md").write_text("Evidence instructions\n")
    return root


def test_json_merge_uninstall_preserves_other_servers_and_new_edits(tmp_path, skill_source):
    project = tmp_path / "한글 프로젝트"
    project.mkdir()
    config = project / ".mcp.json"
    config.write_text(json.dumps({"mcpServers": {"existing": {"command": "old"}}, "custom": {"keep": True}}))
    result = install_host("claude-code", project, skill_source=skill_source)
    data = json.loads(config.read_text())
    assert data["mcpServers"]["existing"] == {"command": "old"}
    assert data["custom"] == {"keep": True}
    assert result["host_connection"] == "unverified"
    assert Path(result["backup_path"]).is_dir()
    data["mcpServers"]["later"] = {"command": "new"}
    config.write_text(json.dumps(data))
    installed = project / ".claude/skills/tech-review"
    (installed / "personal-note.txt").write_text("user addition")
    uninstall_host("claude-code", project)
    after = json.loads(config.read_text())
    assert set(after["mcpServers"]) == {"existing", "later"}
    assert (installed / "personal-note.txt").read_text() == "user addition"
    assert not (installed / "SKILL.md").exists()


def test_codex_preserves_comments_and_roundtrips_original_bytes(tmp_path, skill_source):
    project = tmp_path / "project"
    config = project / ".codex/config.toml"
    config.parent.mkdir(parents=True)
    original = b'# personal comment\nmodel = "chosen"\n[mcp_servers.existing]\ncommand = "other"\n'
    config.write_bytes(original)
    command = ["/path with spaces/python", "-m", "technical_review.interfaces.cli", "mcp", "--workspace", str(project)]
    install_host("codex", project, command=command, skill_source=skill_source)
    parsed = tomllib.loads(config.read_text())
    assert parsed["model"] == "chosen"
    assert parsed["mcp_servers"]["tech-review"]["args"] == command[1:]
    assert config.read_bytes().startswith(original)
    uninstall_host("codex", project)
    assert config.read_bytes() == original


def test_shared_skill_survives_uninstall_until_last_owner(tmp_path, skill_source):
    project = tmp_path / "project"
    install_host("codex", project, skill_source=skill_source)
    install_host("antigravity", project, skill_source=skill_source)
    skill = project / ".agents/skills/tech-review/SKILL.md"
    assert uninstall_host("codex", project)["shared_skill_retained"]
    assert skill.is_file()
    assert not uninstall_host("antigravity", project)["shared_skill_retained"]
    assert not skill.exists()


def test_update_refuses_user_changed_owned_file(tmp_path, skill_source):
    project = tmp_path / "project"
    install_host("codex", project, skill_source=skill_source)
    installed = project / ".agents/skills/tech-review/SKILL.md"
    installed.write_text("personal edit")
    with pytest.raises(InstallError, match="changed"):
        install_host("codex", project, skill_source=skill_source)
    with pytest.raises(InstallError, match="changed"):
        uninstall_host("codex", project)
    assert installed.read_text() == "personal edit"


def test_unowned_namespace_and_symlink_are_not_overwritten(tmp_path, skill_source):
    project = tmp_path / "project"
    project.mkdir()
    config = project / ".mcp.json"
    original = '{"mcpServers":{"tech-review":{"command":"personal"}}}'
    config.write_text(original)
    with pytest.raises(InstallError, match="without ownership"):
        install_host("claude-code", project, skill_source=skill_source)
    assert config.read_text() == original
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (project / ".agents").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("This OS/account cannot create symlinks")
    with pytest.raises(InstallError, match="escapes|symbolic"):
        install_host("antigravity", project, skill_source=skill_source)
    assert list(outside.iterdir()) == []


def test_failed_install_restores_earlier_writes(tmp_path, skill_source, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    config = project / ".mcp.json"
    original = b'{"mcpServers":{"existing":{"command":"keep"}}}'
    config.write_bytes(original)
    original_writer = installer._atomic_write

    def fail_config(path, data):
        if path == config:
            raise OSError("injected disk failure")
        return original_writer(path, data)

    monkeypatch.setattr(installer, "_atomic_write", fail_config)
    with pytest.raises(OSError, match="injected"):
        install_host("claude-code", project, skill_source=skill_source)
    assert config.read_bytes() == original
    assert not (project / ".claude/skills/tech-review/SKILL.md").exists()
    assert not (project / installer.MANIFEST).exists()
    assert not (project / ".tech-review/install.lock").exists()


def test_shared_skill_update_removes_obsolete_files_safely(tmp_path, skill_source):
    project = tmp_path / "project"
    install_host("codex", project, skill_source=skill_source)
    install_host("antigravity", project, skill_source=skill_source)
    (skill_source / "references/guide.md").unlink()
    (skill_source / "references/new.md").write_text("new version")
    install_host("codex", project, skill_source=skill_source)
    assert not (project / ".agents/skills/tech-review/references/guide.md").exists()
    assert (project / ".agents/skills/tech-review/references/new.md").read_text() == "new version"
    uninstall_host("antigravity", project)
    assert (project / ".agents/skills/tech-review/SKILL.md").exists()


def test_explicit_import_root_is_registered_without_shell_quoting(tmp_path, skill_source):
    project = tmp_path / "project"
    allowed = tmp_path / "원문 입력"
    install_host("claude-code", project, skill_source=skill_source, input_roots=[allowed])
    entry = json.loads((project / ".mcp.json").read_text())["mcpServers"]["tech-review"]
    assert entry["args"][-2:] == ["--input-root", str(allowed.resolve())]
