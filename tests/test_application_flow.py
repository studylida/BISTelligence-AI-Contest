"""Public-boundary development scenarios using explicitly synthetic evidence.

These tests exercise the real application, storage and renderers. They are not
an independent decision-quality benchmark and do not execute a real model.
"""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest

from technical_review.application.service import ReviewEngine
from technical_review.application.checks import check_action_graph, mitigated_candidate_failures
from technical_review.domain import ReviewError, content_payload, extract_refs, generate_id, utc_now
from technical_review.experiments import RunOutcome


MUTATIONS = {"tr_case_update", "tr_plan_submit", "tr_analysis_submit", "tr_experiment_prepare",
             "tr_decision_submit", "tr_review_submit"}
IDEMPOTENT = MUTATIONS | {"tr_case_create", "tr_source_acquire", "tr_search", "tr_experiment_start",
                         "tr_job_cancel", "tr_report_export"}


def ref(value):
    return {"id": value["id"], "entity_revision": value.get("entity_revision", 1)}


def hard_requirement(**updates):
    return {"id": generate_id("req"), "text": "The solution must operate without an external network.",
            "strength": "hard", "value_status": "confirmed", "origin": "user_statement", "confirmation": "explicit",
            "scope": {"kind": "case", "entity_ids": []}, "predicate": "No runtime external network is required.",
            "decision_impact": "blocking", "impact_reason": "The deployment environment has no network egress.",
            "source_refs": [], **updates}


class Scenario:
    def __init__(self, directory, **case_options):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=True)
        self.engine = ReviewEngine(self.root / "data", self.root / "reports", [self.root / "inputs"])
        self.case_id = None
        self.req = hard_requirement(**case_options.pop("requirement_updates", {}))
        args = {"idea": "Synthetic development case: integrate a local document search component.",
                "requirements": [self.req], "research_mode": "supplied_sources", **case_options}
        args.setdefault("idempotency_key", generate_id("request"))
        self.create_request = deepcopy(args)
        result = self.ok("tr_case_create", **args)
        self.creation_result = deepcopy(result)
        self.case_id = result["case"]["case_id"]
        self.req = next(item["payload"] for item in result["entities"] if item["kind"] == "Requirement")

    def call(self, tool, **arguments):
        if self.case_id is not None and tool not in {"tr_case_create", "tr_runtime"}:
            arguments.setdefault("case_id", self.case_id)
        if tool in IDEMPOTENT:
            arguments.setdefault("idempotency_key", generate_id("request"))
        if tool in MUTATIONS:
            arguments.setdefault("expected_input_revision", self.engine.store.get_case(self.case_id)["input_revision"])
        return self.engine.call(tool, arguments)

    def ok(self, tool, **arguments):
        result = self.call(tool, **arguments)
        assert result["status"] in {"ok", "accepted", "partial"}, (tool, result)
        return result["data"]

    def build_analysis(self, assessment="pass"):
        text = "Synthetic fixture component version 1.0 operates fully offline. It needs no external network at runtime."
        acquired = self.ok("tr_source_acquire", mode="text", text=text, provenance="user_supplied", version_scope="synthetic fixture 1.0")
        self.receipt = acquired["receipt"]
        self.anchor = self.ok("tr_source_read", receipt_id=self.receipt["id"])["anchor"]
        self.capability = {"id": generate_id("cap"), "name": "Local document lookup", "boundary": "Index and query local documents",
                           "inputs": ["Documents", "Question"], "outputs": ["Source ranges"], "depends_on": [], "requirement_refs": [ref(self.req)]}
        self.candidate = {"id": generate_id("candidate"), "name": "Synthetic fixture component", "kind": "existing_asset",
                          "identity": "synthetic:offline-component", "version_kind": "release", "version_value": "1.0",
                          "observed_at": utc_now(), "scope": "Local lookup component", "source_refs": [ref(self.receipt)]}
        self.claim = {"id": generate_id("claim"), "statement": "The supplied synthetic component description declares offline operation.",
                      "kind": "fact", "subject_refs": [ref(self.candidate)], "applies_when": "Synthetic fixture 1.0",
                      "evidence_status": "supported", "source_anchors": [self.anchor], "experiment_run_refs": [],
                      "contradiction_refs": [], "limitations": ["Supplied synthetic description; no actual benchmark or product verification."]}
        self.solution = {"id": generate_id("solution"), "name": "Reuse synthetic local component", "scope": "The declared offline search capability",
                         "choices": [{"capability_ref": ref(self.capability), "strategy": "existing", "candidate_refs": [ref(self.candidate)],
                                      "reuse_boundary": "Reuse local lookup", "change_boundary": "Configure input path", "integration_work": ["Connect local input adapter"],
                                      "verification": "Confirm the adapter against supplied fixture data", "rationale": "The supplied source covers the declared runtime constraint."}],
                         "interfaces": [], "cross_component_requirement_refs": [ref(self.req)], "cost_and_effort_assumptions": [],
                         "unresolved_issues": [], "alternative_solution_refs": []}
        self.assessment = {"id": generate_id("assessment"), "requirement_ref": ref(self.req), "target_ref": ref(self.solution),
                           "target_kind": "solution", "result": assessment,
                           "rationale": "The supplied fixture describes the whole selected single-component solution.",
                           "claim_refs": [ref(self.claim)] if assessment in {"pass", "fail"} else [],
                           "applies_when": "Synthetic fixture and declared offline boundary"}
        items = [{"kind": kind, "payload": getattr(self, name)} for kind, name in [
            ("Capability", "capability"), ("CandidateVersion", "candidate"), ("Claim", "claim"),
            ("SolutionPlan", "solution"), ("RequirementAssessment", "assessment"),
        ]]
        result = self.ok("tr_analysis_submit", items=items)
        for item in result["entities"]:
            name = {"Capability": "capability", "CandidateVersion": "candidate", "Claim": "claim",
                    "SolutionPlan": "solution", "RequirementAssessment": "assessment"}[item["kind"]]
            setattr(self, name, item["payload"])
        return result

    def review(self, target, kind="semantic", outcome="accept", **updates):
        value = {"target_ref": ref(target), "reviewed_input_revision": self.engine.store.get_case(self.case_id)["input_revision"],
                 "kind": kind, "scope": "Synthetic source meaning and declared conditions", "reviewer_kind": "host_self_review",
                 "reviewer_record": "Development test reviewer declaration; not an independent expert assessment.",
                 "outcome": outcome, "findings": [], "evidence_refs": [ref(self.receipt)] if hasattr(self, "receipt") else [],
                 "resolution": "Source interpretation checked for this synthetic test." if outcome == "accept" else "Requires revision.", **updates}
        return self.ok("tr_review_submit", review=value)

    def decision_payload(self, **updates):
        case = self.engine.store.get_case(self.case_id)
        rows = self.engine.store.list_entities(self.case_id)
        action = {"id": generate_id("action"), "kind": "integrate", "description": "Connect the local fixture input adapter.",
                  "owner_role": "developer", "acceptance_criteria": "Declared local fixture inputs produce traceable source ranges.", "depends_on": []}
        return {"basis": {"input_revision": case["input_revision"], "captured_event_seq": case["event_seq"],
                          "entity_refs": [ref(item["payload"]) for item in rows]},
                "recommendation_type": "proceed", "scope": "Synthetic fixture integration only", "next_action_horizon": "Next integration task",
                "rationale": "The supplied synthetic evidence supports this bounded action.", "selected_solution_ref": ref(self.solution),
                "decisive_requirement_refs": [ref(self.req)], "evidence_claim_refs": [ref(self.claim)], "unresolved_issues": [],
                "next_actions": [action], "allowed_next_actions": [action["id"]], "gated_actions": [], "gate_conditions": [],
                "revisit_triggers": ["Deployment conditions change"],
                "search_and_execution_limitations": ["Synthetic supplied sources only; no external discovery, model or Docker execution."], **updates}

    def finalize(self):
        self.review(self.claim)
        self.review(self.assessment)
        self.decision = self.ok("tr_decision_submit", decision=self.decision_payload())["decision"]
        self.review(self.decision, kind="counterevidence")
        result = self.review(self.decision, kind="decision")
        assert result["target"]["preparation_status"] == "ready", result
        self.decision = result["target"]
        return result

    def close(self):
        self.engine.close()


@pytest.fixture
def scenario(tmp_path):
    example = Scenario(tmp_path)
    try:
        yield example
    finally:
        example.close()


def test_synthetic_key_never_reaches_case_search_or_report(scenario, monkeypatch):
    marker = "sk-" + "z" * 20
    text = f"검색{marker}로 확인"
    monkeypatch.setattr("technical_review.application.evidence_ops.reserve",
                        lambda *args: pytest.fail("A secret must be rejected before reserving a request"))
    attempts = [
        scenario.call("tr_case_create", idea=text),
        scenario.call("tr_case_create", idea="Synthetic", requirements=[hard_requirement(text=text)]),
        *[scenario.call("tr_search", query=text, provider=p) for p in ("host", "github", "crossref", "arxiv")],
    ]
    for result in attempts:
        assert result["status"] == "error" and result["error"]["code"] == "policy_blocked"
        assert marker not in json.dumps(result)
    monkeypatch.undo()
    scenario.build_analysis()
    scenario.finalize()
    scenario.ok("tr_report_export", decision_ref=ref(scenario.decision))
    assert all(marker.encode() not in path.read_bytes() for path in scenario.root.rglob("*") if path.is_file())


def test_file_import_blocks_synthetic_secret_before_blob_storage(scenario):
    source = scenario.root / "inputs" / "synthetic.txt"
    source.parent.mkdir(exist_ok=True)
    marker = "sk-" + "z" * 20
    source.write_text(f"샘플 {marker}로 확인", encoding="utf-8")
    result = scenario.call("tr_source_acquire", mode="file", path=str(source))
    assert result["error"]["code"] == "policy_blocked"
    assert marker not in json.dumps(result)
    assert all(marker.encode() not in p.read_bytes() for p in scenario.engine.root.rglob("*") if p.is_file())


def test_legacy_secret_prevents_export_without_mutating_history(scenario):
    scenario.build_analysis()
    scenario.finalize()
    with scenario.engine.store.transaction(scenario.case_id) as tx:
        tx.append_event("host_search_query", {"query": "sk-" + "x" * 20 + "로", "changed": False})
    before = scenario.engine.store.get_case(scenario.case_id)["event_seq"]
    result = scenario.call("tr_report_export", decision_ref=ref(scenario.decision))
    assert result["error"]["code"] == "policy_blocked"
    assert scenario.engine.store.get_case(scenario.case_id)["event_seq"] == before
    assert not list((scenario.root / "reports").glob("*"))


def test_replay_checks_frozen_report_before_writing_files(scenario, monkeypatch):
    scenario.build_analysis()
    scenario.finalize()
    request = dict(decision_ref=ref(scenario.decision), idempotency_key=generate_id("request"))
    report = scenario.ok("tr_report_export", **request)
    store = scenario.engine.store
    get_snapshot = store.get_snapshot

    def legacy_snapshot(*args):
        frozen = get_snapshot(*args)
        frozen["frozen_data"]["report"]["case"]["idea"] = "sk-" + "x" * 20 + "로"
        return frozen

    monkeypatch.setattr(store, "get_snapshot", legacy_snapshot)
    scenario.engine.export_root = scenario.root / "replayed"
    for args in [request, {"snapshot_id": report["snapshot"]["id"]}]:
        assert scenario.call("tr_report_export", **args)["error"]["code"] == "policy_blocked"
    assert not list(scenario.engine.export_root.glob("*"))


def test_host_search_queries_in_export_scope(scenario):
    scenario.build_analysis()
    scenario.finalize()
    for queries in ([], ["synthetic sensors", "synthetic documentation"]):
        with scenario.engine.store.transaction(scenario.case_id) as tx:
            for query in queries:
                tx.append_event("host_search_query", {"query": query, "changed": False})
        report = scenario.ok("tr_report_export", decision_ref=ref(scenario.decision))
        files = {file["format"]: Path(file["path"]).read_text(encoding="utf-8") for file in report["files"]}
        assert json.loads(files["json"])["host_search_queries"] == queries
        scope = files["markdown"].split("### 조사·실행 범위")[1].split("### 논문 근거")[0]
        assert ("기록된 호스트 검색어 없음" in scope) == (not queries)
        for query in queries:
            assert f"- {query}" in scope and query in files["html"]


def test_full_review_to_three_formats_and_immutable_historical_report(scenario):
    scenario.build_analysis()
    scenario.finalize()
    first = scenario.ok("tr_report_export", decision_ref=ref(scenario.decision))
    assert {file["format"] for file in first["files"]} == {"markdown", "html", "json"}
    original = {file["format"]: Path(file["path"]).read_bytes() for file in first["files"]}
    report = json.loads(original["json"])
    assert report["decision"]["recommendation_type"] == "proceed"
    assert report["decision"]["preparation_status"] == "ready"
    assert "진행" in original["markdown"].decode() and "진행" in original["html"].decode()
    scenario.engine.close()
    scenario.engine = ReviewEngine(scenario.root / "data", scenario.root / "reports")
    assert scenario.ok("tr_case_resume")["case"]["input_revision"] == 1
    scenario.ok("tr_case_update", changes=[{"op": "replace", "kind": "goal", "value": "Require another deployment environment"}])
    current = scenario.ok("tr_case_get")
    assert current["case"]["preparation_status"] == "stale"
    assert current["case"]["input_revision"] == 2
    denied = scenario.call("tr_report_export", decision_ref=ref(scenario.decision))
    assert denied["status"] == "error"
    assert denied["error"]["code"] == "decision_not_ready"
    historical = scenario.ok("tr_report_export", snapshot_id=first["snapshot"]["id"])
    assert historical["historical"] is True
    for file in historical["files"]:
        assert Path(file["path"]).read_bytes() == original[file["format"]]


def test_forged_anchor_rolls_back_the_entire_analysis_batch(scenario):
    scenario.build_analysis()
    before = scenario.engine.store.get_case(scenario.case_id)["event_seq"]
    new_candidate = content_payload("CandidateVersion", scenario.candidate)
    new_candidate.update(id=generate_id("candidate"))
    forged = content_payload("Claim", scenario.claim)
    forged.update(id=generate_id("claim"), source_anchors=[{**scenario.anchor, "excerpt": "Fabricated evidence"}])
    result = scenario.call("tr_analysis_submit", items=[{"kind": "CandidateVersion", "payload": new_candidate}, {"kind": "Claim", "payload": forged}])
    assert result["status"] == "error"
    assert result["error"]["code"] == "anchor_mismatch"
    assert scenario.engine.store.get_case(scenario.case_id)["event_seq"] == before
    assert new_candidate["id"] not in {row["payload"]["id"] for row in scenario.engine.store.list_entities(scenario.case_id)}


@pytest.mark.parametrize("field,value", [("interpretation_review", "reviewed"), ("projection_event_seq", 999)])
def test_host_cannot_approve_claim_by_forging_projection(scenario, field, value):
    scenario.build_analysis()
    claim = content_payload("Claim", scenario.claim)
    claim.update(id=generate_id("claim"), **{field: value})
    result = scenario.call("tr_analysis_submit", items=[{"kind": "Claim", "payload": claim}])
    assert result["status"] == "error"
    assert result["error"]["code"] == "invalid_arguments"


@pytest.mark.parametrize("kind", ["ExperimentRun", "SourceReceipt", "ReportSnapshot"])
def test_host_cannot_submit_core_observation_kinds(scenario, kind):
    result = scenario.call("tr_analysis_submit", items=[{"kind": kind, "payload": {}}])
    assert result["status"] == "error"
    assert result["error"]["code"] == "invalid_arguments"


@pytest.mark.parametrize("assessment,code", [("fail", "hard_requirement_failed"), ("unknown", "hard_requirement_unknown"),
                                           ("not_applicable", "hard_requirement_unknown")])
def test_hard_constraint_cannot_be_bypassed_by_failure_unknown_or_all_na(scenario, assessment, code):
    scenario.build_analysis(assessment)
    result = scenario.call("tr_decision_submit", decision=scenario.decision_payload())
    assert result["status"] == "error"
    assert result["error"]["code"] == code


def test_unconfirmed_hard_requirement_blocks_unconditional_proceed(tmp_path):
    scenario = Scenario(tmp_path, requirement_updates={"value_status": "missing"})
    try:
        scenario.build_analysis()
        result = scenario.call("tr_decision_submit", decision=scenario.decision_payload())
        assert result["error"]["code"] in {"unconfirmed_hard_requirement", "unresolved_requirement"}
    finally:
        scenario.close()


def test_decisive_assumption_must_be_in_basis_and_confirmed(scenario):
    assumption = {"statement": "The intended deployment allows the chosen component.", "reason": "Deployment policy was not supplied.",
                  "verification_method": "Obtain a deployment policy confirmation", "status": "proposed",
                  "affected_requirement_refs": [ref(scenario.req)], "source_refs": []}
    scenario.ok("tr_case_update", changes=[{"op": "add", "kind": "Assumption", "value": assumption}])
    scenario.build_analysis()
    decision = scenario.decision_payload()
    result = scenario.call("tr_decision_submit", decision=decision)
    assert result["error"]["code"] == "unconfirmed_assumption"
    assumption_ids = {row["payload"]["id"] for row in scenario.engine.store.list_entities(scenario.case_id, "Assumption")}
    decision["basis"]["entity_refs"] = [r for r in decision["basis"]["entity_refs"] if r["id"] not in assumption_ids]
    result = scenario.call("tr_decision_submit", decision=decision)
    assert result["error"]["code"] == "incomplete_basis"


def test_late_evidence_requires_new_decision_basis(scenario):
    scenario.build_analysis()
    scenario.finalize()
    scenario.ok("tr_source_acquire", mode="text", text="Synthetic new note: an additional operating condition applies.",
                provenance="user_supplied", version_scope="late fixture note")
    result = scenario.review(scenario.decision, kind="decision")
    assert result["target"]["preparation_status"] != "ready"
    result = scenario.call("tr_report_export", decision_ref=ref(scenario.decision))
    assert result["status"] == "error"


def test_idempotent_creation_and_source_import_do_not_duplicate_observations(scenario):
    request = {"mode": "text", "text": "Synthetic source only", "provenance": "user_supplied", "idempotency_key": "repeat-source"}
    first = scenario.ok("tr_source_acquire", **request)
    event_seq = scenario.engine.store.get_case(scenario.case_id)["event_seq"]
    second = scenario.ok("tr_source_acquire", **request)
    assert second == first
    assert scenario.engine.store.get_case(scenario.case_id)["event_seq"] == event_seq
    mismatch = scenario.call("tr_source_acquire", **{**request, "text": "Different source"})
    assert mismatch["error"]["code"] == "idempotency_conflict"


def test_input_update_retry_replays_before_stale_revision_check(scenario):
    request = {"changes": [{"op": "replace", "kind": "goal", "value": "A changed goal"}],
               "expected_input_revision": 1, "idempotency_key": "repeat-update"}
    first = scenario.ok("tr_case_update", **request)
    second = scenario.ok("tr_case_update", **request)
    assert second == first
    assert scenario.engine.store.get_case(scenario.case_id)["input_revision"] == 2
    stale = scenario.call("tr_case_update", **{**request, "idempotency_key": "different-update"})
    assert stale["error"]["code"] == "revision_conflict"


def test_missing_semantic_review_blocks_ready_and_export(scenario):
    scenario.build_analysis()
    scenario.review(scenario.claim)
    decision = scenario.ok("tr_decision_submit", decision=scenario.decision_payload())["decision"]
    scenario.review(decision, kind="counterevidence")
    result = scenario.review(decision, kind="decision")
    assert result["target"]["preparation_status"] == "review_required"
    assert scenario.call("tr_report_export", decision_ref=ref(decision))["error"]["code"] == "decision_not_ready"


def test_cross_case_source_reference_is_rejected(scenario):
    scenario.build_analysis()
    other_case = scenario.ok("tr_case_create", idea="Another case in the SAME workspace store", research_mode="supplied_sources")["case"]
    claim = content_payload("Claim", scenario.claim)
    claim.pop("case_id")
    claim["subject_refs"] = []
    result = scenario.call("tr_analysis_submit", case_id=other_case["case_id"], expected_input_revision=1,
                           items=[{"kind": "Claim", "payload": claim}])
    assert result["error"]["code"] == "missing_reference"


def test_read_only_report_preserves_user_edits_on_reexport(scenario):
    scenario.build_analysis()
    scenario.finalize()
    report = scenario.ok("tr_report_export", decision_ref=ref(scenario.decision), formats=["markdown"])
    path = Path(report["files"][0]["path"])
    path.write_text("User-owned edits that must be preserved", encoding="utf-8")
    result = scenario.call("tr_report_export", snapshot_id=report["snapshot"]["id"], formats=["markdown"])
    assert result["error"]["code"] == "export_collision"
    assert path.read_text() == "User-owned edits that must be preserved"


def test_blocked_source_is_recorded_as_failure_not_empty_discovery(scenario):
    result = scenario.call("tr_source_acquire", mode="url", url="http://127.0.0.1/private", idempotency_key="blocked-source")
    assert result["status"] == "error"
    assert result["error"]["code"] == "policy_blocked"
    receipts = scenario.engine.store.list_entities(scenario.case_id, "SourceReceipt")
    assert len(receipts) == 1
    assert receipts[0]["payload"]["acquisition_status"] == "blocked"
    assert receipts[0]["payload"]["content_artifact_id"] is None
    assert scenario.call("tr_source_read", receipt_id=receipts[0]["payload"]["id"])["error"]["code"] == "source_unavailable"


def test_file_import_cannot_escape_registered_input_roots(scenario):
    outside = scenario.root / "outside.txt"
    outside.write_text("Synthetic private fixture", encoding="utf-8")
    result = scenario.call("tr_source_acquire", mode="file", path=str(outside))
    assert result["status"] == "error"
    assert result["error"]["code"] == "access_denied"


def test_supplied_source_mode_does_not_claim_external_discovery(scenario):
    result = scenario.call("tr_search", query="document lookup", provider="host")
    assert result["error"]["code"] == "research_unavailable"


def test_plan_dependency_and_completion_require_actual_result_references(scenario):
    task = {"decision_question": "Can the declared component operate offline?", "requirement_refs": [ref(scenario.req)],
            "possible_decision_change": "A network dependency would require another solution.", "needed_evidence": ["documentation"],
            "termination_condition": "Find version-specific evidence or record an access limitation.", "depends_on": [], "priority": "blocking"}
    result = scenario.ok("tr_plan_submit", tasks=[task])
    stored = result["tasks"][0]
    pending = scenario.ok("tr_work_next")
    assert any(work.get("task_ref") == ref(stored) for work in pending["host_work"])
    denied = scenario.call("tr_plan_submit", completions=[{"task_ref": ref(stored), "state": "done", "result_refs": []}])
    assert denied["error"]["code"] == "task_result_required"
    receipt = scenario.ok("tr_source_acquire", mode="text", text="Synthetic offline capability evidence.", provenance="user_supplied")["receipt"]
    done = scenario.ok("tr_plan_submit", completions=[{"task_ref": ref(stored), "state": "done", "result_refs": [ref(receipt)]}])
    assert done["completed"][0]["state"] == "done"
    assert done["completed"][0]["entity_revision"] == stored["entity_revision"]


@pytest.mark.parametrize("requirement_update", [
    {"strength": "undetermined", "decision_impact": "blocking"},
    {"strength": "preference", "value_status": "missing", "decision_impact": "decisive"},
])
def test_material_ambiguity_is_not_bypassed_by_the_hard_requirement_filter(tmp_path, requirement_update):
    scenario = Scenario(tmp_path, requirement_updates=requirement_update)
    try:
        scenario.build_analysis()
        result = scenario.call("tr_decision_submit", decision=scenario.decision_payload())
        assert result["status"] == "error", result
        assert result["error"]["code"] != "internal_error"
    finally:
        scenario.close()


def test_unreviewed_assessment_claim_is_required_even_if_omitted_from_decision_claim_list(scenario):
    scenario.build_analysis()
    scenario.review(scenario.claim)
    hidden = content_payload("Claim", scenario.claim)
    hidden.update(id=generate_id("claim"))
    assessment = content_payload("RequirementAssessment", scenario.assessment)
    assessment.update(entity_revision=2, claim_refs=[ref(hidden)])
    stored = scenario.ok("tr_analysis_submit", items=[{"kind": "Claim", "payload": hidden},
                                                     {"kind": "RequirementAssessment", "payload": assessment, "expected_entity_revision": 1}])
    scenario.assessment = next(item["payload"] for item in stored["entities"] if item["kind"] == "RequirementAssessment")
    scenario.review(scenario.assessment)
    decision = scenario.ok("tr_decision_submit", decision=scenario.decision_payload())["decision"]
    scenario.review(decision, kind="counterevidence")
    result = scenario.review(decision, kind="decision")
    assert result["target"]["preparation_status"] == "review_required"
    assert scenario.call("tr_report_export", decision_ref=ref(decision))["status"] == "error"


def test_claim_counterevidence_rework_is_not_erased_by_decision_approval(scenario):
    scenario.build_analysis()
    scenario.finalize()
    scenario.review(scenario.claim, kind="counterevidence", outcome="rework", findings=["Contradictory operating condition needs resolution."])
    result = scenario.review(scenario.decision, kind="decision")
    assert result["target"]["preparation_status"] != "ready", result


def test_creation_retry_does_not_mix_original_case_with_current_entity_state(scenario):
    scenario.build_analysis()
    replayed = scenario.ok("tr_case_create", **scenario.create_request)
    assert replayed == scenario.creation_result


def test_failed_acquisition_retry_reuses_the_recorded_attempt(scenario):
    arguments = {"mode": "url", "url": "http://127.0.0.1/private", "idempotency_key": "repeat-blocked"}
    first = scenario.call("tr_source_acquire", **arguments)
    event_seq = scenario.engine.store.get_case(scenario.case_id)["event_seq"]
    second = scenario.call("tr_source_acquire", **arguments)
    assert first["error"] == second["error"]
    assert len(scenario.engine.store.list_entities(scenario.case_id, "SourceReceipt")) == 1
    assert scenario.engine.store.get_case(scenario.case_id)["event_seq"] == event_seq


def test_allowed_action_cannot_depend_on_its_own_gated_followup(scenario):
    scenario.build_analysis()
    payload = scenario.decision_payload(recommendation_type="proceed_with_conditions")
    blocked = payload["next_actions"][0]
    verification = {"id": generate_id("action"), "kind": "validate", "description": "Verify the condition",
                    "owner_role": "developer", "acceptance_criteria": "The condition is satisfied", "depends_on": [blocked["id"]]}
    payload.update(next_actions=[verification, blocked], allowed_next_actions=[verification["id"]], gated_actions=[blocked["id"]],
                   gate_conditions=[{"id": generate_id("gate"), "condition": "Verification must finish",
                                     "verification_action_id": verification["id"], "blocked_action_ids": [blocked["id"]],
                                     "pass_criteria": "Observed condition matches", "on_failure": "Choose another approach"}])
    result = scenario.call("tr_decision_submit", decision=payload)
    assert result["status"] == "error"
    assert result["error"]["code"] != "internal_error"


def _candidate_assessment(scenario, result, applies_when):
    return {"id": generate_id("assessment"), "requirement_ref": ref(scenario.req), "target_ref": ref(scenario.candidate),
            "target_kind": "candidate", "result": result, "rationale": f"Synthetic candidate assessment: {result}.",
            "claim_refs": [ref(scenario.claim)], "applies_when": applies_when}


def _validate_first_payload(scenario):
    payload = scenario.decision_payload(recommendation_type="validate_first")
    blocked = payload["next_actions"][0]
    verification = {"id": generate_id("action"), "kind": "validate", "owner_role": "developer", "depends_on": [],
                    "description": "Measure the synthetic component offline.", "acceptance_criteria": "Search works with network disabled."}
    payload.update(next_actions=[verification, blocked], allowed_next_actions=[verification["id"]], gated_actions=[blocked["id"]],
                   gate_conditions=[{"id": generate_id("gate"), "condition": verification["description"],
                                     "verification_action_id": verification["id"], "blocked_action_ids": [blocked["id"]],
                                     "pass_criteria": verification["acceptance_criteria"], "on_failure": "Choose another candidate."}])
    return payload


def test_validate_first_requires_a_gate_even_with_a_next_action(scenario):
    scenario.build_analysis()
    payload = scenario.decision_payload(recommendation_type="validate_first")
    result = scenario.call("tr_decision_submit", decision=payload)
    assert "gate_conditions" in result["error"]["message"]
    payload["recommendation_type"] = "proceed"
    scenario.ok("tr_decision_submit", decision=payload)


@pytest.mark.parametrize(("field", "empty"), [
    ("condition", "  "), ("pass_criteria", "  "), ("blocked_action_ids", []), ("on_failure", "  "),
])
def test_validate_first_identifies_incomplete_gate(scenario, field, empty):
    scenario.build_analysis()
    payload = _validate_first_payload(scenario)
    payload["gate_conditions"][0][field] = empty
    result = scenario.call("tr_decision_submit", decision=payload)
    assert result["status"] == "error"
    assert field in str(result["error"]["field_paths"])


def test_validate_first_rejects_empty_blocked_actions_even_when_another_gate_covers_all_actions(scenario):
    scenario.build_analysis()
    payload = _validate_first_payload(scenario)
    gates = payload["gate_conditions"]
    gates.append({**gates[0], "id": generate_id("gate"), "blocked_action_ids": []})
    with pytest.raises(ReviewError) as exc:
        check_action_graph(payload)
    assert exc.value.code == "invalid_gate"
    assert exc.value.field_paths == ["gate_conditions[1].blocked_action_ids"]


def test_validate_first_accepts_complete_gate(scenario):
    scenario.build_analysis()
    check_action_graph(_validate_first_payload(scenario))


@pytest.mark.parametrize("condition", ["Synthetic license", "   "])
def test_same_condition_contradiction_blocks_even_with_another_pass(scenario, condition):
    scenario.build_analysis()
    failed = _candidate_assessment(scenario, "fail", condition)
    passed = _candidate_assessment(scenario, "pass", f" {condition} ")
    changed = _candidate_assessment(scenario, "pass", "Purchased synthetic license")
    scenario.ok("tr_analysis_submit", items=[{"kind": "RequirementAssessment", "payload": item}
                                             for item in (failed, changed, passed)])
    result = scenario.call("tr_decision_submit", decision=_validate_first_payload(scenario))
    error = result["error"]
    assert error["code"] == "contradictory_candidate_assessments"
    for item in (scenario.candidate, scenario.req, failed, passed):
        assert item["id"] in error["message"]
    assert "Resolve the contradiction" in error["message"]


def test_unrelated_or_blank_pass_cannot_mitigate_a_candidate_failure(scenario):
    scenario.build_analysis()
    failed = _candidate_assessment(scenario, "fail", "Synthetic baseline")
    passed = _candidate_assessment(scenario, "pass", "Changed synthetic inputs")
    for field in ("target_ref", "requirement_ref"):
        unrelated = {**passed, field: {"id": "unrelated", "entity_revision": 1}}
        assert not mitigated_candidate_failures([failed, unrelated])
    assert not mitigated_candidate_failures([failed, {**passed, "applies_when": ""}])


@pytest.mark.parametrize("mitigated", [False, True])
def test_selected_candidate_failing_a_hard_requirement_needs_a_recorded_mitigation(scenario, mitigated):
    scenario.build_analysis()
    items = [{"kind": "RequirementAssessment", "payload": _candidate_assessment(scenario, "fail", "Published license, competing hosted offering")}]
    if mitigated:
        items.append({"kind": "RequirementAssessment",
                      "payload": _candidate_assessment(scenario, "pass", "With a purchased commercial license")})
    scenario.ok("tr_analysis_submit", items=items)
    result = scenario.call("tr_decision_submit", decision=_validate_first_payload(scenario))
    if mitigated:
        assert result["status"] == "ok", result
    else:
        assert result["status"] == "error"
        assert result["error"]["code"] == "selected_candidate_fails_hard_requirement"


@pytest.mark.parametrize("assessment", ["fail", "unknown"])
def test_conditional_proceed_distinguishes_failed_and_unverified_hard_requirement(scenario, assessment):
    scenario.build_analysis(assessment)
    payload = scenario.decision_payload(recommendation_type="proceed_with_conditions")
    blocked = payload["next_actions"][0]
    verification = {"id": generate_id("action"), "kind": "validate", "owner_role": "developer", "depends_on": [],
                    "description": "Test whether the whole solution works offline.",
                    "acceptance_criteria": "The search works with network disabled."}
    payload.update(next_actions=[verification, blocked], allowed_next_actions=[verification["id"]], gated_actions=[blocked["id"]],
                   gate_conditions=[{"id": generate_id("gate"), "condition": verification["description"],
                                     "verification_action_id": verification["id"], "blocked_action_ids": [blocked["id"]],
                                     "pass_criteria": verification["acceptance_criteria"], "on_failure": "Choose another approach."}])
    result = scenario.call("tr_decision_submit", decision=payload)
    if assessment == "fail":
        assert result["status"] == "error"
        assert result["error"]["code"] == "hard_requirement_failed"
    else:
        assert result["status"] == "ok"


def test_stale_case_cursor_cannot_mix_new_and_old_reads(scenario):
    scenario.build_analysis()
    first = scenario.ok("tr_case_get", limit=1)
    assert first["next_cursor"]
    scenario.ok("tr_source_acquire", mode="text", text="Another synthetic source", provenance="user_supplied")
    result = scenario.call("tr_case_get", cursor=first["next_cursor"], limit=1)
    assert result["error"]["code"] == "stale_cursor"


def test_host_search_receives_minimized_query_and_does_not_claim_execution(tmp_path):
    scenario = Scenario(tmp_path, research_mode="host_and_public", policy={
        "query_mappings": {"INTERNAL_CLIENT_X": "industrial customer"}, "sensitive_terms": ["INTERNAL_CLIENT_X"],
    })
    try:
        result = scenario.ok("tr_search", provider="host", query="INTERNAL_CLIENT_X document search")
        assert result["search_executed"] is False
        assert "INTERNAL_CLIENT_X" not in result["host_work"]["query"]
        assert "industrial customer" in result["host_work"]["query"]
        assert scenario.engine.store.list_entities(scenario.case_id, "Discovery") == []
    finally:
        scenario.close()


def test_missing_container_resources_never_create_a_successful_execution(scenario, monkeypatch):
    monkeypatch.setattr("technical_review.experiments.docker.shutil.which", lambda _: None)
    manifest = {"image": "fixture/python@sha256:" + "a" * 64, "argv": ["python", "--version"], "files": [], "criteria": []}
    receipt = scenario.ok("tr_source_acquire", mode="text", text=json.dumps(manifest), provenance="user_supplied")["receipt"]
    spec = {"purpose": "Synthetic environment boundary check", "claim_refs": [], "requirement_refs": [ref(scenario.req)],
            "candidate_refs": [], "data_artifact_ids": [], "ground_truth_basis": "No data test", "baseline_and_comparison": "No comparison",
            "split_and_repetition": "One attempted run", "environment": "Missing Docker fixture", "measurement_method": "Observe explicit unavailability",
            "success_criteria": "Do not claim that the program executed", "nondeterminism": "Not applicable",
            "execution_artifact_ids": [receipt["content_artifact_id"]], "network_policy": "off", "time_limit_seconds": 1, "memory_limit_mib": 64}
    prepared = scenario.ok("tr_experiment_prepare", spec=spec)
    assert prepared["executed"] is False
    assert prepared["spec"]["resource_status"] == "waiting_resource"
    scenario.review(prepared["spec"], kind="experiment_design")
    result = scenario.ok("tr_experiment_start", spec_ref=ref(prepared["spec"]))
    assert result["executed"] is False
    assert scenario.engine.store.list_entities(scenario.case_id, "ExperimentRun") == []
    assert scenario.engine.store.list_jobs(scenario.case_id) == []


def test_material_requirement_without_registered_dependency_still_requires_change_review(scenario):
    scenario.build_analysis()
    scenario.finalize()
    changed = scenario.ok("tr_case_update", changes=[{"op": "replace", "kind": "goal", "value": "Support a different unlinked use case"}])
    assert changed["case"]["change_review_required"] is True
    work = scenario.ok("tr_work_next")["host_work"]
    assert any(item["kind"] == "change_impact" for item in work)
    # Re-approving old semantic declarations does not resolve the full-solution change review.
    scenario.review(scenario.claim)
    scenario.review(scenario.assessment)
    new_decision = scenario.ok("tr_decision_submit", decision=scenario.decision_payload())["decision"]
    scenario.review(new_decision, kind="counterevidence")
    result = scenario.review(new_decision, kind="decision")
    assert result["target"]["preparation_status"] != "ready"
    scenario.review(scenario.solution, kind="change_impact")
    result = scenario.review(new_decision, kind="decision")
    assert result["target"]["preparation_status"] == "ready"


def test_report_freezes_exact_referenced_versions_including_old_alternative_assessments(scenario):
    scenario.build_analysis()
    alternative = content_payload("CandidateVersion", scenario.candidate)
    alternative.update(id=generate_id("candidate"), name="Historical unselected alternative v1")
    assessment = {"id": generate_id("assessment"), "requirement_ref": ref(scenario.req), "target_ref": ref(alternative),
                  "target_kind": "candidate", "result": "unknown", "rationale": "Alternative version 1 was not verified.",
                  "claim_refs": [], "applies_when": "Unselected alternative version 1 only"}
    scenario.ok("tr_analysis_submit", items=[{"kind": "CandidateVersion", "payload": alternative},
                                             {"kind": "RequirementAssessment", "payload": assessment}])
    updated = {**alternative, "entity_revision": 2, "name": "Changed alternative v2", "version_value": "2.0"}
    scenario.ok("tr_analysis_submit", items=[{"kind": "CandidateVersion", "payload": updated, "expected_entity_revision": 1}])
    scenario.finalize()
    exported = scenario.ok("tr_report_export", decision_ref=ref(scenario.decision), formats=["json", "markdown"])
    report = json.loads(Path(next(file["path"] for file in exported["files"] if file["format"] == "json")).read_text())
    frozen = {(row["payload"]["id"], row["payload"]["entity_revision"]) for row in report["entities"]}
    for row in report["entities"]:
        for dependency in extract_refs(content_payload(row["kind"], row["payload"])):
            assert (dependency["id"], dependency["entity_revision"]) in frozen, (row["kind"], dependency)
    markdown = Path(next(file["path"] for file in exported["files"] if file["format"] == "markdown")).read_text()
    assessment_line = next(line for line in markdown.splitlines() if "Alternative version 1 was not verified" in line)
    assert "Historical unselected alternative v1" in assessment_line
    assert "Changed alternative v2" not in assessment_line


def test_source_claim_and_decision_html_text_cannot_become_executable_report_markup(scenario):
    scenario.build_analysis()
    scenario.review(scenario.claim)
    scenario.review(scenario.assessment)
    payload = scenario.decision_payload(rationale='<script>alert("synthetic-xss")</script>')
    decision = scenario.ok("tr_decision_submit", decision=payload)["decision"]
    scenario.review(decision, kind="counterevidence")
    scenario.review(decision, kind="decision")
    exported = scenario.ok("tr_report_export", decision_ref=ref(decision), formats=["html"])
    html = Path(exported["files"][0]["path"]).read_text()
    assert "<script" not in html
    assert "synthetic-xss" in html
    assert "&lt;" in html


def test_explicit_registered_file_import_is_available(scenario):
    path = scenario.root / "inputs" / "source.txt"
    path.parent.mkdir()
    path.write_text("Synthetic local file source", encoding="utf-8")
    imported = scenario.ok("tr_source_acquire", mode="file", path=str(path))
    assert imported["receipt"]["provenance"] == "user_supplied"
    assert scenario.ok("tr_source_read", receipt_id=imported["receipt"]["id"])["anchor"]["excerpt"] == "Synthetic local file source"


@pytest.mark.parametrize("review_kind", ["semantic", "counterevidence"])
def test_selected_solution_rework_cannot_be_erased_by_decision_approval(scenario, review_kind):
    scenario.build_analysis()
    scenario.finalize()
    scenario.review(scenario.solution, kind=review_kind, outcome="rework",
                    findings=["The selected solution's integration assumptions remain unresolved."])
    result = scenario.review(scenario.decision, kind="decision")
    assert result["target"]["preparation_status"] != "ready", result
    assert scenario.call("tr_report_export", decision_ref=ref(scenario.decision))["status"] == "error"


def test_old_input_review_cannot_restore_ready_after_input_change(scenario):
    scenario.build_analysis()
    scenario.finalize()
    old_review = content_payload("Review", scenario.engine.store.list_entities(scenario.case_id, "Review")[-1]["payload"])
    old_review["id"] = generate_id("review")
    scenario.ok("tr_case_update", changes=[{"op": "replace", "kind": "goal", "value": "A materially different deployment goal"}])
    before = scenario.engine.store.get_case(scenario.case_id)["event_seq"]
    result = scenario.call("tr_review_submit", review=old_review)
    assert result["error"]["code"] == "stale_review"
    case = scenario.engine.store.get_case(scenario.case_id)
    assert case["event_seq"] == before
    assert case["preparation_status"] != "ready"


def test_review_of_superseded_claim_cannot_approve_its_replacement(scenario):
    scenario.build_analysis()
    scenario.finalize()
    old_claim = scenario.claim
    revised = content_payload("Claim", old_claim)
    revised.update(entity_revision=2, statement="The fixture statement only applies under the newly clarified conditions.")
    stored = scenario.ok("tr_analysis_submit", items=[{"kind": "Claim", "payload": revised, "expected_entity_revision": 1}])["entities"][0]["payload"]
    result = scenario.call("tr_review_submit", review={
        "target_ref": ref(old_claim), "reviewed_input_revision": 1,
        "kind": "semantic", "scope": "An obsolete claim revision", "reviewer_kind": "host_self_review",
        "reviewer_record": "Synthetic obsolete review", "outcome": "accept", "findings": [],
        "evidence_refs": [ref(scenario.receipt)], "resolution": "This cannot approve the replacement.",
    })
    assert result["error"]["code"] == "stale_reference"
    assert scenario.engine.store.get_entity(scenario.case_id, ref(stored))["interpretation_review"] == "pending"
    assert scenario.engine.store.get_case(scenario.case_id)["preparation_status"] != "ready"


class _CancellationContractRunner:
    """Explicit fake runner for job coordination; no container or model runs."""

    def __init__(self):
        self.entered = threading.Event()
        self.release = threading.Event()
        self.calls = []

    def prepare(self, spec, store):
        return {"ready": True, "reason": "Synthetic coordination fixture only; no Docker availability claim.", "manifest": {}}

    def run(self, job_id, spec, store, cancel_event):
        self.calls.append(job_id)
        self.entered.set()
        started = utc_now()
        deadline = time.monotonic() + 10
        cancelled = False
        while time.monotonic() < deadline and not self.release.is_set():
            if cancel_event.is_set():
                cancelled = True
                break
            self.release.wait(0.01)
        return RunOutcome(
            execution_status="cancelled" if cancelled else "interrupted", criteria_outcome="not_evaluated",
            started_at=started, ended_at=utc_now(), environment_fingerprint="synthetic:application-job-coordination-only",
            log_bytes=b"Synthetic driver observed cancellation; no Docker process or model was executed.\n",
            measurements=[], limitations=["Explicit fake runner: this is not experimental product evidence."],
        )


def test_cancellation_from_another_process_reaches_the_actual_job_owner(scenario):
    """Real processes/SQLite, explicitly fake runner; checks durable cancellation."""
    runner = _CancellationContractRunner()
    scenario.engine.runner = runner
    manifest = {"image": "fixture/python@sha256:" + "a" * 64, "argv": ["python", "--version"], "files": [], "criteria": []}
    receipt = scenario.ok("tr_source_acquire", mode="text", text=json.dumps(manifest), provenance="user_supplied")["receipt"]
    spec = {"purpose": "Synthetic cross-process cancellation contract", "claim_refs": [], "requirement_refs": [ref(scenario.req)],
            "candidate_refs": [], "data_artifact_ids": [], "ground_truth_basis": "No data benchmark", "baseline_and_comparison": "No comparison",
            "split_and_repetition": "One coordination attempt", "environment": "Explicit fake runner", "measurement_method": "Observe persisted cancellation",
            "success_criteria": "Cancellation reaches the owner without creating a successful experiment result", "nondeterminism": "Thread scheduling only",
            "execution_artifact_ids": [receipt["content_artifact_id"]], "network_policy": "off", "time_limit_seconds": 10, "memory_limit_mib": 64}
    prepared = scenario.ok("tr_experiment_prepare", spec=spec)["spec"]
    scenario.review(prepared, kind="experiment_design")
    start_args = {"spec_ref": ref(prepared), "idempotency_key": "start-once-for-cross-process-cancel"}
    started = scenario.ok("tr_experiment_start", **start_args)
    job_id = started["job"]["job_id"]
    try:
        assert runner.entered.wait(3), "The owner did not enter the injected fixture runner."
        replay = scenario.ok("tr_experiment_start", **start_args)
        assert replay["job"]["job_id"] == job_id
        assert runner.calls == [job_id]
        script = """
import json
from pathlib import Path
import sys
from technical_review.application.service import ReviewEngine
with ReviewEngine(Path(sys.argv[1])) as engine:
    result = engine.call('tr_job_cancel', {
        'case_id': sys.argv[2], 'job_id': sys.argv[3], 'idempotency_key': 'cancel-from-second-process',
    })
    print(json.dumps(result))
"""
        child = subprocess.run([sys.executable, "-c", script, str(scenario.root / "data"), scenario.case_id, job_id],
                               text=True, capture_output=True, timeout=10, check=True)
        response = json.loads(child.stdout)
        assert response["status"] == "ok", response
        assert response["data"]["job"]["status"] == "cancel_requested"
        ended = scenario.engine.wait_job(scenario.case_id, job_id)
        assert ended["status"] == "ok", ended
        assert ended["data"]["job"]["status"] == "cancelled"
        assert ended["data"]["run"]["execution_status"] == "cancelled"
        assert ended["data"]["run"]["criteria_outcome"] == "not_evaluated"
        assert ended["data"]["run"]["measurements"] == []
        assert scenario.engine.store.get_case(scenario.case_id)["active_job_ids"] == []
        assert len(scenario.engine.store.list_entities(scenario.case_id, "ExperimentRun")) == 1
        assert len(scenario.engine.store.list_jobs(scenario.case_id)) == 1
    finally:
        runner.release.set()
