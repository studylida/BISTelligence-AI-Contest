"""Real core, filesystem and MCP/CLI integration. Sources are synthetic fixtures.

These tests establish execution and state contracts, not model judgment quality.
"""
import asyncio
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from mcp import Client
from mcp.client.stdio import StdioServerParameters
from typer.testing import CliRunner

from technical_review.interfaces import cli


def identity(prefix):
    return f"{prefix}_{uuid4()}"


def ref(item):
    return {"id": item["id"], "entity_revision": item["entity_revision"]}


def cli_call(workspace, operation, arguments):
    request = workspace / f"request-{uuid4()}.json"
    request.parent.mkdir(parents=True, exist_ok=True)
    request.write_text(json.dumps(arguments, ensure_ascii=False), encoding="utf-8")
    result = subprocess.run([sys.executable, "-m", "technical_review.interfaces.cli", "call", operation,
                             "--workspace", str(workspace), "--input", str(request)],
                            text=True, capture_output=True, timeout=20, check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    response = json.loads(result.stdout)
    assert response["status"] != "error", response
    return response


def stdio_client(workspace):
    return Client(StdioServerParameters(command=sys.executable,
        args=["-m", "technical_review.interfaces.cli", "mcp", "--workspace", str(workspace)], env=dict(os.environ)),
        read_timeout_seconds=20)


async def mcp_call(client, operation, arguments):
    result = await client.call_tool(operation, arguments)
    assert result.structured_content == json.loads(result.content[0].text)
    assert not result.is_error, result.structured_content
    assert result.structured_content["status"] != "error", result.structured_content
    return result.structured_content


def test_cli_create_import_then_new_mcp_process_reads_same_case(tmp_path):
    workspace = tmp_path / "실제 코어 연결"
    created = cli_call(workspace, "tr_case_create", {
        "idea": "Synthetic integration fixture: export Korean text as CSV", "idempotency_key": "create",
        "research_mode": "supplied_sources"})
    case_id = created["data"]["case"]["case_id"]
    content = "테스트 명세 v1: UTF-8 CSV export includes a header.\n실제 제품 평가가 아닌 계약 검사용 입력입니다."
    source = cli_call(workspace, "tr_source_acquire", {
        "case_id": case_id, "mode": "text", "text": content, "provenance": "user_supplied",
        "version_scope": "synthetic fixture v1", "idempotency_key": "source"})
    receipt = source["data"]["receipt"]
    assert receipt["provenance"] == "user_supplied"

    async def scenario():
        async with stdio_client(workspace) as client:
            assert len((await client.list_tools()).tools) == 18
            read = await mcp_call(client, "tr_source_read", {"case_id": case_id, "receipt_id": receipt["id"]})
            assert read["data"]["anchor"]["excerpt"] == content
            assert read["data"]["anchor"]["receipt_ref"] == ref(receipt)
            resumed = await mcp_call(client, "tr_case_resume", {"case_id": case_id})
            assert resumed["data"]["case"]["case_id"] == case_id
            assert resumed["data"]["core_will_call_host_model"] is False
    asyncio.run(scenario())


def test_source_acquire_optional_input_revision(tmp_path):
    async def scenario():
        async with stdio_client(tmp_path) as client:
            created = await mcp_call(client, "tr_case_create", {
                "idea": "Synthetic source revision test", "idempotency_key": "create"})
            current = created["input_revision"]
            args = {"case_id": created["data"]["case"]["case_id"], "mode": "text",
                    "text": "Synthetic source content", "provenance": "user_supplied"}
            for key, fields in [("omitted", {}), ("null", {"expected_input_revision": None}),
                                ("current", {"expected_input_revision": current})]:
                await mcp_call(client, "tr_source_acquire", {**args, "idempotency_key": key, **fields})
            updated = await mcp_call(client, "tr_case_update", {
                "case_id": args["case_id"], "expected_input_revision": current, "idempotency_key": "update",
                "changes": [{"op": "replace", "kind": "goal", "value": "Review the updated fixture"}]})
            result = await client.call_tool("tr_source_acquire", {
                **args, "idempotency_key": "stale", "expected_input_revision": current})
            error = result.structured_content["error"]
            assert error["code"] == "revision_conflict"
            assert error["field_paths"] == ["expected_input_revision"]
            assert f"input revision {updated['input_revision']}" in error["message"]
            assert error["details"]["revision"] == {"current_input_revision": updated["input_revision"],
                                        "expected_input_revision": current}
    asyncio.run(scenario())


def test_real_mcp_evidence_review_decision_export_and_old_snapshot(tmp_path):
    workspace = tmp_path / "판단과 변경 기록"
    requirement = {"text": "UTF-8 CSV output with a header", "strength": "hard", "value_status": "confirmed",
        "origin": "user_statement", "confirmation": "explicit", "scope": {"kind": "case", "entity_ids": []},
        "predicate": "Export preserves UTF-8 and contains column headers", "decision_impact": "blocking",
        "impact_reason": "The downstream parser requires this interface", "source_refs": []}

    async def scenario():
        async with stdio_client(workspace) as client:
            create = await mcp_call(client, "tr_case_create", {"idea": "Synthetic CSV integration review",
                "requirements": [requirement], "research_mode": "supplied_sources", "idempotency_key": "create"})
            case_id = create["data"]["case"]["case_id"]
            req = next(x["payload"] for x in create["data"]["entities"] if x["kind"] == "Requirement")
            source = await mcp_call(client, "tr_source_acquire", {"case_id": case_id, "mode": "text",
                "text": "Synthetic asset X revision 1 exports UTF-8 CSV with column headers. This is a contract-test fixture.",
                "provenance": "user_supplied", "version_scope": "synthetic revision1", "idempotency_key": "source"})
            receipt = source["data"]["receipt"]
            read = await mcp_call(client, "tr_source_read", {"case_id": case_id, "receipt_id": receipt["id"]})
            cap_id, candidate_id, claim_id, solution_id, assessment_id = [identity(x) for x in ["cap", "candidate", "claim", "solution", "assessment"]]
            def r(key):
                return {"id": key, "entity_revision": 1}
            cap = {"id": cap_id, "name": "CSV export", "boundary": "Export only", "inputs": ["records"],
                   "outputs": ["UTF-8 CSV"], "depends_on": [], "requirement_refs": [ref(req)]}
            candidate = {"id": candidate_id, "name": "Synthetic asset X", "kind": "existing_asset",
                "identity": "fixture:asset-x", "version_kind": "asset_revision", "version_value": "1",
                "observed_at": "2026-12-11T00:00:00Z", "scope": "Contract fixture only", "source_refs": [ref(receipt)]}
            claim = {"id": claim_id, "statement": "The supplied synthetic specification states UTF-8 CSV export with headers.",
                "kind": "fact", "subject_refs": [r(candidate_id)], "applies_when": "Only the synthetic fixture setting",
                "evidence_status": "supported", "source_anchors": [read["data"]["anchor"]],
                "experiment_run_refs": [], "contradiction_refs": [], "limitations": ["Not real product validation"]}
            solution = {"id": solution_id, "name": "Use fixture asset", "scope": "Synthetic integration test",
                "choices": [{"capability_ref": r(cap_id), "strategy": "existing", "candidate_refs": [r(candidate_id)],
                    "reuse_boundary": "CSV interface", "change_boundary": "None in this test",
                    "integration_work": ["Connect the export interface"], "verification": "Read the fixture specification",
                    "rationale": "The fixed fixture states the required interface"}], "interfaces": [],
                "cross_component_requirement_refs": [ref(req)], "cost_and_effort_assumptions": [],
                "unresolved_issues": [], "alternative_solution_refs": []}
            assessment = {"id": assessment_id, "requirement_ref": ref(req), "target_ref": r(solution_id),
                "target_kind": "solution", "result": "pass", "rationale": "The synthetic interface matches the synthetic requirement",
                "claim_refs": [r(claim_id)], "applies_when": "Only this fixture; no production suitability claim"}
            batch = [{"kind": kind, "payload": payload} for kind, payload in [
                ("Capability", cap), ("CandidateVersion", candidate), ("Claim", claim),
                ("SolutionPlan", solution), ("RequirementAssessment", assessment)]]
            await mcp_call(client, "tr_analysis_submit", {"case_id": case_id, "expected_input_revision": 1,
                                                          "idempotency_key": "analysis", "items": batch})

            async def review(target, kind, key):
                return await mcp_call(client, "tr_review_submit", {"case_id": case_id, "expected_input_revision": 1,
                    "idempotency_key": key, "review": {"target_ref": target, "reviewed_input_revision": 1,
                    "kind": kind, "scope": "Synthetic protocol workflow", "reviewer_kind": "host_self_review",
                    "reviewer_record": "Test-submitted review declaration; not an independent evaluator",
                    "outcome": "accept", "findings": [], "evidence_refs": [ref(receipt)],
                    "resolution": "Fixture source text and declared conditions match the fixture claim"}})
            await review(r(claim_id), "semantic", "claim-review")
            await review(r(assessment_id), "semantic", "assessment-review")
            state = await mcp_call(client, "tr_case_get", {"case_id": case_id})
            action_id = identity("action")
            decision = {"basis": {"input_revision": 1, "captured_event_seq": state["event_seq"],
                                   "entity_refs": [ref(x["payload"]) for x in state["data"]["entities"]]},
                "recommendation_type": "proceed", "scope": "Synthetic contract scenario",
                "next_action_horizon": "Connect the fixture interface", "rationale": "The synthetic requirement is met by its declared fixture",
                "selected_solution_ref": r(solution_id), "decisive_requirement_refs": [ref(req)],
                "evidence_claim_refs": [r(claim_id)], "unresolved_issues": [],
                "next_actions": [{"id": action_id, "kind": "integrate", "description": "Connect fixture CSV output",
                    "owner_role": "test", "acceptance_criteria": "Fixture preserves UTF-8 headers", "depends_on": []}],
                "allowed_next_actions": [action_id], "gated_actions": [], "gate_conditions": [],
                "revisit_triggers": ["The supplied specification changes"],
                "search_and_execution_limitations": ["No external research or candidate execution; synthetic fixture only"]}
            submitted = await mcp_call(client, "tr_decision_submit", {"case_id": case_id, "expected_input_revision": 1,
                "idempotency_key": "decision", "decision": decision})
            decision_ref = ref(submitted["data"]["decision"])
            await review(decision_ref, "counterevidence", "counter-review")
            final = await review(decision_ref, "decision", "decision-review")
            assert final["data"]["target"]["preparation_status"] == "ready", final
            exported = await mcp_call(client, "tr_report_export", {"case_id": case_id, "decision_ref": decision_ref,
                                                                  "idempotency_key": "export"})
            saved = {f["format"]: Path(f["path"]).read_bytes() for f in exported["data"]["files"]}
            assert set(saved) == {"json", "html", "markdown"}
            assert json.loads(saved["json"])["decision"]["recommendation_type"] == "proceed"
            for file in exported["data"]["files"]:
                assert hashlib.sha256(saved[file["format"]]).hexdigest() == file["sha256"]
            await mcp_call(client, "tr_case_update", {"case_id": case_id, "expected_input_revision": 1,
                "idempotency_key": "new-goal", "changes": [{"op": "replace", "kind": "goal", "value": "Also support a new format"}]})
            resumed = await mcp_call(client, "tr_case_resume", {"case_id": case_id})
            assert resumed["input_revision"] == 2
            assert resumed["data"]["case"]["preparation_status"] == "stale"
            replay = await mcp_call(client, "tr_report_export", {"case_id": case_id,
                "snapshot_id": exported["data"]["snapshot"]["id"], "idempotency_key": "historical-export"})
            assert replay["data"]["historical"] is True
            assert {f["format"]: Path(f["path"]).read_bytes() for f in replay["data"]["files"]} == saved
    asyncio.run(scenario())


def test_cli_waits_before_closing_its_experiment_owner(tmp_path, monkeypatch):
    events = []
    case, job, spec = identity("case"), identity("job"), identity("spec")

    class LifecycleEngine:
        def call(self, name, arguments):
            events.append(name)
            return {"contract_version": "1.0", "request_id": arguments["request_id"], "status": "accepted",
                    "data": {"job": {"job_id": job}}, "warnings": [], "error": None,
                    "input_revision": 1, "event_seq": 1}

        def wait_job(self, case_id, job_id):
            assert (case_id, job_id) == (case, job)
            assert "closed" not in events
            events.append("waited")
            return {"status": "ok", "data": {"job": {"job_id": job_id, "status": "completed"}}}

        def close(self):
            events.append("closed")

    monkeypatch.setattr(cli, "_engine", lambda *args: LifecycleEngine())
    request = tmp_path / "start.json"
    request.write_text(json.dumps({"case_id": case, "spec_ref": {"id": spec, "entity_revision": 1}, "idempotency_key": "start"}))
    result = CliRunner().invoke(cli.app, ["call", "tr_experiment_start", "--input", str(request)])
    assert result.exit_code == 0, result.output
    assert events == ["tr_experiment_start", "waited", "closed"]
    assert json.loads(result.stdout)["data"]["job"]["status"] == "completed"


def test_cli_interrupt_reports_observed_job_and_preserves_recovery(tmp_path, monkeypatch):
    events = []
    case, job, spec = identity("case"), identity("job"), identity("spec")

    class InterruptedEngine:
        def call(self, name, arguments):
            events.append(name)
            if name == "tr_experiment_start":
                status, job_state = "accepted", "running"
            else:
                assert arguments["case_id"] == case
                assert arguments["job_id"] == job
                status, job_state = "ok", "cancel_requested"
            return {"contract_version": "1.0", "request_id": arguments["request_id"], "status": status,
                    "data": {"job": {"job_id": job, "status": job_state}}, "warnings": [], "error": None,
                    "input_revision": 1, "event_seq": 1}

        def wait_job(self, case_id, job_id):
            assert (case_id, job_id) == (case, job)
            events.append("interrupted")
            raise KeyboardInterrupt

        def close(self):
            events.append("closed")

    monkeypatch.setattr(cli, "_engine", lambda *args: InterruptedEngine())
    request = tmp_path / "start.json"
    request.write_text(json.dumps({"case_id": case, "spec_ref": {"id": spec, "entity_revision": 1},
                                   "idempotency_key": "start"}))
    result = CliRunner().invoke(cli.app, ["call", "tr_experiment_start", "--input", str(request)])
    assert result.exit_code == 130, result.output
    assert events == ["tr_experiment_start", "interrupted", "tr_job_cancel", "tr_job_get", "closed"]
    assert json.loads(result.stdout)["data"]["job"]["status"] == "cancel_requested"
    assert "Resume this case" in result.stderr
