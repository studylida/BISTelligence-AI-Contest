"""Selective schema discovery with explicitly synthetic host submissions."""
import asyncio
from copy import deepcopy
import json

import pytest
from jsonschema import Draft202012Validator
from mcp import Client
from pydantic import ValidationError
from typer.testing import CliRunner

from technical_review.application.service import ReviewEngine
from technical_review.domain import ReviewError, schema as domain_contract, validate_submission
from technical_review.experiments import DockerRunner
from technical_review.interfaces import cli
from technical_review.interfaces.mcp import create_server
from technical_review.interfaces.models import TOOL_MODELS, validate_arguments
from technical_review.interfaces.schemas import available_domain_kinds, describe_domain_schema


@pytest.fixture
def engine(tmp_path, monkeypatch):
    monkeypatch.setattr(DockerRunner, "probe", lambda self: {
        "available": False, "reason": "Synthetic schema test: no Docker probe is performed."})
    with ReviewEngine(tmp_path / "core") as value:
        yield value


def test_runtime_discovery_via_real_mcp_keeps_default_and_eighteen_operations(engine):
    async def scenario():
        async with Client(create_server(engine), raise_exceptions=True) as client:
            tools = (await client.list_tools()).tools
            assert len(tools) == len(TOOL_MODELS) == 18
            runtime = next(tool for tool in tools if tool.name == "tr_runtime")
            assert "domain_schemas" in runtime.input_schema["properties"]
            assert "domain_schemas" not in runtime.input_schema.get("required", [])
            assert all("Claim" not in tool.input_schema.get("$defs", {}) for tool in tools)

            default = await client.call_tool("tr_runtime", {})
            assert not default.is_error
            data = default.structured_content["data"]
            assert data["model_inference"] == "host_only"
            assert data["capabilities"][0]["capability"] == "local_core"
            assert data["domain_schemas"] == {}
            assert data["available_domain_kinds"] == available_domain_kinds()
            assert "Claim" in data["available_domain_kinds"]
            assert "EntityRef" not in data["available_domain_kinds"]

            selected = await client.call_tool("tr_runtime", {"domain_schemas": ["Claim"]})
            assert not selected.is_error
            assert selected.structured_content == json.loads(selected.content[0].text)
            assert selected.structured_content["data"]["domain_schemas"] == {
                "Claim": describe_domain_schema("Claim")}
    asyncio.run(scenario())


def test_submission_schemas_remove_projections_but_keep_nested_identities():
    original = deepcopy(domain_contract())
    for kind, projections in {
        "Claim": {"interpretation_review", "projection_event_seq"},
        "PlanTask": {"state", "result_refs", "projection_event_seq"},
        "Decision": {"preparation_status", "review_refs", "projection_event_seq"},
    }.items():
        description = describe_domain_schema(kind)
        document = description["schema"]
        Draft202012Validator.check_schema(document)
        assert description["host_submittable"] is True
        assert set(description["read_only_fields"]) == projections
        assert not projections.intersection(document["properties"])
        assert not (projections | {"id", "case_id", "entity_revision"}).intersection(document["required"])
        assert set(document["$defs"]["EntityRef"]["required"]) == {"id", "entity_revision"}
    claim = describe_domain_schema("Claim")["schema"]
    assert set(claim["$defs"]) == {"Id", "EntityRef", "SourceAnchor"}
    decision = describe_domain_schema("Decision")["schema"]
    assert "id" in decision["$defs"]["NextAction"]["required"]
    assert "id" in decision["$defs"]["GateCondition"]["required"]
    assert "input_revision" in decision["$defs"]["SnapshotBasis"]["required"]
    assert domain_contract() == original


def test_core_objects_stay_read_only_and_discovery_provenance_stays_host_owned():
    receipt = describe_domain_schema("SourceReceipt")
    assert receipt["schema_kind"] == "core_read"
    assert receipt["host_submittable"] is False
    assert receipt["core_stamped_fields"] == []
    assert {"id", "case_id", "entity_revision"} <= set(receipt["schema"]["required"])
    assert set(receipt["read_only_fields"]) == set(receipt["schema"]["properties"])
    with pytest.raises(ReviewError, match="core-owned"):
        validate_submission("SourceReceipt", {})
    discovery = describe_domain_schema("Discovery")["schema"]
    assert discovery["properties"]["provenance"]["enum"] == ["imported_host_record", "user_supplied"]
    assert "core_observed" in domain_contract()["$defs"]["Discovery"]["properties"]["provenance"]["enum"]


def test_discovered_claim_payload_is_stamped_and_still_subject_to_domain_validation(engine):
    created = engine.call("tr_case_create", {"idea": "Synthetic schema-discovery fixture",
        "research_mode": "supplied_sources", "idempotency_key": "create"})
    assert created["status"] == "ok", created
    case_id = created["data"]["case"]["case_id"]
    claim = {"statement": "Synthetic fixture capability has not been verified.", "kind": "unknown",
             "subject_refs": [], "applies_when": "Synthetic contract test only", "evidence_status": "unresolved",
             "source_anchors": [], "experiment_run_refs": [], "contradiction_refs": [],
             "limitations": ["No source or experiment evidence was supplied."]}
    validator = Draft202012Validator(describe_domain_schema("Claim")["schema"])
    validator.validate(claim)

    def submit(payload, key):
        return engine.call("tr_analysis_submit", {"case_id": case_id, "expected_input_revision": 1,
            "idempotency_key": key, "items": [{"kind": "Claim", "payload": payload}]})

    accepted = submit(claim, "claim")
    assert accepted["status"] == "ok", accepted
    stored = accepted["data"]["entities"][0]["payload"]
    assert stored["id"].startswith("claim_")
    assert stored["case_id"] == case_id
    assert stored["entity_revision"] == 1
    assert stored["interpretation_review"] == "pending"
    assert submit({**claim, "interpretation_review": "reviewed"}, "projection")["status"] == "error"
    unsupported = {**claim, "evidence_status": "supported"}
    validator.validate(unsupported)
    rejected = submit(unsupported, "unsupported")
    assert rejected["status"] == "error"
    assert rejected["error"]["code"] == "invalid_input"


def test_runtime_rejects_unknown_names_and_malformed_selection(engine):
    assert validate_arguments("tr_runtime", {})["domain_schemas"] == []
    for selection in ("Claim", [1], [""]):
        with pytest.raises(ValidationError):
            validate_arguments("tr_runtime", {"domain_schemas": selection})
    rejected = engine.call("tr_runtime", {"domain_schemas": ["Claim", "MissingArtifact"]})
    assert rejected["status"] == "error"
    assert rejected["error"]["code"] == "unsupported_schema"
    assert rejected["error"]["field_paths"] == ["domain_schemas"]
    assert rejected["data"] == {}


def test_cli_domain_selection_and_existing_operation_forms():
    runner = CliRunner()
    listing = runner.invoke(cli.app, ["schema"])
    assert listing.exit_code == 0, listing.output
    assert json.loads(listing.stdout)["tools"] == list(TOOL_MODELS)
    assert "Claim" in json.loads(listing.stdout)["available_domain_kinds"]
    for arguments in (["schema", "Claim"], ["schema", "--entity", "Claim"]):
        result = runner.invoke(cli.app, arguments)
        assert result.exit_code == 0, result.output
        assert json.loads(result.stdout) == describe_domain_schema("Claim")
    for arguments in (["schema", "tr_analysis_submit"], ["schema", "--tool", "tr_analysis_submit"]):
        result = runner.invoke(cli.app, arguments)
        assert result.exit_code == 0, result.output
        assert json.loads(result.stdout) == TOOL_MODELS["tr_analysis_submit"].model_json_schema()
    for arguments in (["schema", "--entity", "MissingArtifact"],
                      ["schema", "--tool", "tr_runtime", "--entity", "Claim"]):
        assert runner.invoke(cli.app, arguments).exit_code == 2
