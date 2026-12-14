import asyncio
import json
import os
import sys
from uuid import uuid4

import pytest
from mcp import Client
from mcp.client.stdio import StdioServerParameters
from pydantic import ValidationError
from typer.testing import CliRunner

from technical_review.interfaces import cli
from technical_review.interfaces.mcp import create_server
from technical_review.interfaces.models import TOOL_MODELS, validate_arguments


def entity_id(prefix="case"):
    return f"{prefix}_{uuid4()}"


class RecordingEngine:
    def __init__(self):
        self.calls = []
        self.closed = False

    def call(self, name, arguments):
        self.calls.append((name, arguments))
        return {"contract_version": "1.0", "request_id": arguments["request_id"], "status": "ok",
                "data": {"called": name, "value": "한글 경로 확인"}, "warnings": [], "error": None,
                "input_revision": None, "event_seq": None}

    def close(self):
        self.closed = True


def test_cli_version_option_matches_command():
    runner = CliRunner()
    option = runner.invoke(cli.app, ["--version"])
    command = runner.invoke(cli.app, ["version"])
    assert option.exit_code == command.exit_code == 0
    assert option.stdout == command.stdout == f"{cli.__version__}\n"


def test_strict_boundary_and_readonly_projection():
    with pytest.raises(ValidationError):
        validate_arguments("tr_runtime", {"probe_network": "false"})
    with pytest.raises(ValidationError):
        validate_arguments("tr_case_get", {"case_id": entity_id(), "limit": True})
    with pytest.raises(ValidationError):
        validate_arguments("tr_runtime", {"unknown": 1})
    with pytest.raises(ValidationError, match="core-owned"):
        validate_arguments("tr_decision_submit", {"case_id": entity_id(), "expected_input_revision": 1,
            "idempotency_key": "draft-1", "decision": {"preparation_status": "ready"}})
    with pytest.raises(ValidationError):
        validate_arguments("tr_analysis_submit", {"case_id": entity_id(), "expected_input_revision": 1,
            "idempotency_key": "observe", "items": [{"kind": "ExperimentRun", "payload": {}}]})


def test_nested_nonfinite_numbers_and_explicit_null():
    with pytest.raises(ValidationError):
        validate_arguments("tr_runtime", {"host_capabilities": {"latency": float("nan")}})
    result = validate_arguments("tr_case_update", {"case_id": entity_id(), "expected_input_revision": 1,
        "idempotency_key": "null-test", "changes": [{"op": "replace", "kind": "policy", "value": None}]})
    assert "value" in result["changes"][0]
    assert result["changes"][0]["value"] is None


def test_acquisition_authority_and_report_basis():
    case = entity_id()
    with pytest.raises(ValidationError):
        validate_arguments("tr_source_acquire", {"case_id": case, "mode": "text", "text": "source",
                                                "provenance": "core_observed", "idempotency_key": "source"})
    with pytest.raises(ValidationError, match="explicit provenance"):
        validate_arguments("tr_source_acquire", {"case_id": case, "mode": "text", "text": "source",
                                                "idempotency_key": "source"})
    with pytest.raises(ValidationError):
        validate_arguments("tr_report_export", {"case_id": case, "idempotency_key": "report"})
    result = validate_arguments("tr_report_export", {"case_id": case, "snapshot_id": entity_id("snapshot"),
                                                     "idempotency_key": "report"})
    assert result["decision_ref"] is None


def test_task_completion_requires_reason_when_unfinished():
    request = {"case_id": entity_id(), "expected_input_revision": 1, "idempotency_key": "completion",
               "completions": [{"task_ref": {"id": entity_id("task"), "entity_revision": 1},
                                "state": "waiting_resource"}]}
    with pytest.raises(ValidationError, match="reason"):
        validate_arguments("tr_plan_submit", request)
    request["completions"][0]["reason"] = "No isolated container runtime is available"
    assert validate_arguments("tr_plan_submit", request)["completions"][0]["state"] == "waiting_resource"


def test_sdk_discovery_and_structured_text_consistency():
    async def scenario():
        engine = RecordingEngine()
        async with Client(create_server(engine), raise_exceptions=True) as client:
            discovered = await client.list_tools()
            assert {tool.name for tool in discovered.tools} == set(TOOL_MODELS)
            assert all(tool.input_schema["additionalProperties"] is False for tool in discovered.tools)
            result = await client.call_tool("tr_runtime", {})
            assert result.is_error is False
            assert result.structured_content == json.loads(result.content[0].text)
            assert result.structured_content["data"]["value"] == "한글 경로 확인"
            bad = await client.call_tool("tr_runtime", {"probe_network": "yes"})
            assert bad.is_error is True
            assert bad.structured_content["error"]["code"] == "invalid_input"
            assert len(engine.calls) == 1
            assert not engine.closed
        assert engine.closed
    asyncio.run(scenario())


def test_cli_uses_same_service_and_closes_engine(tmp_path, monkeypatch):
    engine = RecordingEngine()
    monkeypatch.setattr(cli, "_engine", lambda workspace, roots: engine)
    request = tmp_path / "요청 내용.json"
    request.write_text('{"host_capabilities": {"search": "unverified"}}', encoding="utf-8")
    result = CliRunner().invoke(cli.app, ["call", "tr_runtime", "--input", str(request),
                                        "--workspace", str(tmp_path / "검토 공간")])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["data"]["called"] == "tr_runtime"
    assert engine.closed
    assert engine.calls[0][1]["host_capabilities"]["search"] == "unverified"


def test_cli_invalid_json_does_not_create_engine(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "_engine", lambda *args: pytest.fail("invalid input reached the application"))
    request = tmp_path / "broken.json"
    request.write_text('{"x": NaN}')
    result = CliRunner().invoke(cli.app, ["call", "tr_runtime", "--input", str(request)])
    assert result.exit_code == 2
    assert json.loads(result.stdout)["status"] == "error"


def test_duplicate_json_keys_are_rejected(tmp_path):
    request = tmp_path / "ambiguous.json"
    request.write_text('{"probe_network":false,"probe_network":true}')
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        cli._read_input(request)


def test_actual_stdio_transport_with_unicode_process_path(tmp_path):
    server_file = tmp_path / "에이전트 연결.py"
    server_file.write_text('''from technical_review.interfaces.mcp import serve
class Engine:
    def call(self, name, arguments):
        return {"contract_version":"1.0", "request_id":arguments["request_id"],"status":"ok",
                "data":{"message":"연결 완료"},"warnings":[],"error":None,"input_revision":None,"event_seq":None}
serve(Engine())
''', encoding="utf-8")

    async def scenario():
        params = StdioServerParameters(command=sys.executable, args=[str(server_file)], env=dict(os.environ))
        async with Client(params, read_timeout_seconds=10) as client:
            tools = await client.list_tools()
            assert len(tools.tools) == 18
            result = await client.call_tool("tr_runtime", {})
            assert result.structured_content["data"]["message"] == "연결 완료"
            assert result.structured_content == json.loads(result.content[0].text)
    asyncio.run(scenario())
