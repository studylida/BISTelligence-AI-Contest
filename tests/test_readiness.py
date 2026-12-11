"""Report-readiness regressions using only explicitly synthetic fixture data."""
from copy import deepcopy

import pytest

from technical_review.domain import content_payload, generate_id
from test_application_flow import Scenario, ref


@pytest.fixture
def scenario(tmp_path):
    example = Scenario(tmp_path)
    try:
        yield example
    finally:
        example.close()


def review_keys(readiness):
    return {(item["target_ref"]["id"], item["target_ref"]["entity_revision"], item["review_kind"])
            for item in readiness["blockers"] if item["review_kind"]}


def test_all_missing_reviews_are_identical_in_submit_work_and_export(scenario):
    scenario.build_analysis()
    submitted = scenario.ok("tr_decision_submit", decision=scenario.decision_payload())
    decision = submitted["decision"]
    expected = {(scenario.claim["id"], 1, "semantic"), (scenario.assessment["id"], 1, "semantic"),
                (decision["id"], 1, "decision"), (decision["id"], 1, "counterevidence")}
    assert review_keys(submitted["readiness"]) == expected
    before = scenario.engine.store.get_case(scenario.case_id)
    work = scenario.ok("tr_work_next")
    assert scenario.engine.store.get_case(scenario.case_id) == before
    assert work["readiness"] == submitted["readiness"]
    failed = scenario.call("tr_report_export", decision_ref=ref(decision))
    assert failed["status"] == "error"
    assert failed["error"]["code"] == "decision_not_ready"
    assert failed["error"]["details"]["readiness"] == work["readiness"]
    for blocker in work["host_work"]:
        assert blocker["blocking"] is True
        assert blocker["input_revision"] == 1
        assert blocker["next_tool"] == "tr_review_submit"
        assert blocker["submission_fields"]["review"] == {
            "kind": blocker["review_kind"], "target_ref": blocker["target_ref"], "reviewed_input_revision": 1}
        assert "outcome" not in blocker["submission_fields"]["review"]


def test_final_semantic_review_refreshes_ready_without_reapproving_decision(scenario):
    scenario.build_analysis()
    decision = scenario.ok("tr_decision_submit", decision=scenario.decision_payload())["decision"]
    first = scenario.review(decision, kind="decision")
    assert (decision["id"], 1, "counterevidence") in review_keys(first["readiness"])
    scenario.review(decision, kind="counterevidence")
    scenario.review(scenario.claim)
    completed = scenario.review(scenario.assessment)
    assert completed["readiness"]["ready"] is True
    assert completed["readiness"]["blockers"] == []
    assert scenario.ok("tr_case_get")["case"]["preparation_status"] == "ready"
    scenario.ok("tr_report_export", decision_ref=ref(decision), formats=["json"])
    assert scenario.ok("tr_work_next")["host_work"] == []


def test_pending_historical_reviews_are_optional_and_do_not_reopen_completed_case(scenario):
    scenario.build_analysis()
    historical_assessment = deepcopy(scenario.assessment)
    new_solution = content_payload("SolutionPlan", scenario.solution)
    new_solution.update(id=generate_id("solution"), name="Selected synthetic replacement")
    new_assessment = content_payload("RequirementAssessment", scenario.assessment)
    new_assessment.update(id=generate_id("assessment"), target_ref=ref(new_solution))
    alternative = content_payload("CandidateVersion", scenario.candidate)
    alternative.update(id=generate_id("candidate"), name="Unselected synthetic alternative")
    alternative_assessment = {"id": generate_id("assessment"), "requirement_ref": ref(scenario.req),
                              "target_ref": ref(alternative), "target_kind": "candidate", "result": "unknown",
                              "rationale": "Synthetic alternative is not selected or validated.", "claim_refs": [],
                              "applies_when": "Unselected synthetic candidate"}
    stored = scenario.ok("tr_analysis_submit", items=[
        {"kind": "SolutionPlan", "payload": new_solution},
        {"kind": "RequirementAssessment", "payload": new_assessment},
        {"kind": "CandidateVersion", "payload": alternative},
        {"kind": "RequirementAssessment", "payload": alternative_assessment},
    ])["entities"]
    scenario.solution = next(row["payload"] for row in stored if row["kind"] == "SolutionPlan")
    scenario.assessment = next(row["payload"] for row in stored if row["payload"]["id"] == new_assessment["id"])
    scenario.finalize()
    scenario.ok("tr_report_export", decision_ref=ref(scenario.decision), formats=["json"])
    resumed = scenario.ok("tr_case_resume")
    assert resumed["case"]["run_status"] == "completed"
    assert resumed["readiness"]["ready"] is True
    assert resumed["host_work"] == []
    assert {item["target_ref"]["id"] for item in resumed["optional_work"]} == {
        historical_assessment["id"], alternative_assessment["id"]}
    assert all(item["blocking"] is False for item in resumed["optional_work"])
    scenario.review(historical_assessment, outcome="rework", findings=["Synthetic historical limitation"])
    after = scenario.ok("tr_case_resume")
    assert after["case"]["run_status"] == "completed"
    assert after["case"]["preparation_status"] == "ready"
    assert after["host_work"] == []


@pytest.mark.parametrize("review_kind", ["semantic", "counterevidence"])
def test_selected_solution_rework_names_the_exact_required_review(scenario, review_kind):
    scenario.build_analysis()
    scenario.finalize()
    result = scenario.review(scenario.solution, kind=review_kind, outcome="rework",
                             findings=["Synthetic selected-solution concern"])
    blocker = next(item for item in result["readiness"]["blockers"] if item["code"] == "solution_review_required")
    assert blocker["review_kind"] == review_kind
    assert blocker["target_ref"] == ref(scenario.solution)
    assert scenario.call("tr_report_export", decision_ref=ref(scenario.decision))["status"] == "error"
    scenario.review(scenario.solution, kind=review_kind)
    assert scenario.ok("tr_work_next")["readiness"]["ready"] is True


def test_changed_input_reports_stale_basis_and_current_input_review_targets(scenario):
    scenario.build_analysis()
    scenario.finalize()
    scenario.ok("tr_case_update", changes=[{"op": "replace", "kind": "goal", "value": "Synthetic changed goal"}])
    pending = scenario.ok("tr_work_next")["readiness"]
    assert "stale_basis" in {item["code"] for item in pending["blockers"]}
    assert "change_review_required" in {item["code"] for item in pending["blockers"]}
    for item in pending["blockers"]:
        assert item["input_revision"] == 2
        if item["review_kind"]:
            assert item["submission_fields"]["review"]["reviewed_input_revision"] == 2
    assert pending["ready"] is False


def test_comparison_only_claim_is_required_review_not_optional_backlog(scenario):
    scenario.build_analysis()
    comparison_claim = content_payload("Claim", scenario.claim)
    comparison_claim.update(id=generate_id("claim"), statement="The synthetic declaration also supports the bounded comparison.")
    solution = content_payload("SolutionPlan", scenario.solution)
    solution["entity_revision"] = 2
    solution["choices"][0]["comparison"] = {
        "status": "provisional", "evidence_refs": [ref(comparison_claim)],
        "findings": "The supplied synthetic description is only an initial comparison basis.",
        "limitations": ["No independent candidate execution or external search."],
    }
    assessment = content_payload("RequirementAssessment", scenario.assessment)
    assessment.update(entity_revision=2, target_ref=ref(solution))
    rows = scenario.ok("tr_analysis_submit", items=[
        {"kind": "Claim", "payload": comparison_claim},
        {"kind": "SolutionPlan", "payload": solution, "expected_entity_revision": 1},
        {"kind": "RequirementAssessment", "payload": assessment, "expected_entity_revision": 1},
    ])["entities"]
    scenario.solution = next(row["payload"] for row in rows if row["kind"] == "SolutionPlan")
    scenario.assessment = next(row["payload"] for row in rows if row["kind"] == "RequirementAssessment")
    comparison_claim = next(row["payload"] for row in rows if row["kind"] == "Claim")
    scenario.review(scenario.claim)
    scenario.review(scenario.assessment)
    decision = scenario.ok("tr_decision_submit", decision=scenario.decision_payload())["decision"]
    scenario.review(decision, kind="decision")
    scenario.review(decision, kind="counterevidence")
    work = scenario.ok("tr_work_next")
    assert review_keys(work["readiness"]) == {(comparison_claim["id"], 1, "semantic")}
    assert all(item["target_ref"] != ref(comparison_claim) for item in work["optional_work"])
    scenario.review(comparison_claim)
    assert scenario.ok("tr_work_next")["readiness"]["ready"] is True


def test_declared_adoption_validation_is_separate_from_report_blockers(scenario):
    scenario.build_analysis(assessment="unknown")
    validate_id, integrate_id = generate_id("action"), generate_id("action")
    actions = [
        {"id": validate_id, "kind": "validate", "description": "Run a synthetic follow-up check.",
         "owner_role": "developer", "acceptance_criteria": "Compare output to a separately prepared synthetic oracle.", "depends_on": []},
        {"id": integrate_id, "kind": "integrate", "description": "Connect only after that check passes.",
         "owner_role": "developer", "acceptance_criteria": "Verified synthetic behavior is preserved.", "depends_on": [validate_id]},
    ]
    gate = {"id": generate_id("gate"), "condition": "The proposed synthetic check must pass before integration.",
            "verification_action_id": validate_id, "blocked_action_ids": [integrate_id],
            "pass_criteria": "The proposed synthetic oracle matches every tested item.",
            "on_failure": "Keep the integration blocked and inspect the discrepancy."}
    decision = scenario.ok("tr_decision_submit", decision=scenario.decision_payload(
        recommendation_type="validate_first", next_actions=actions, allowed_next_actions=[validate_id],
        gated_actions=[integrate_id], gate_conditions=[gate]))["decision"]
    scenario.review(scenario.claim)
    scenario.review(scenario.assessment)
    scenario.review(decision, kind="decision")
    scenario.review(decision, kind="counterevidence")
    work = scenario.ok("tr_work_next")
    assert work["host_work"] == []
    assert work["readiness"]["ready"] is True
    assert len(work["adoption_work"]) == 1
    adoption = work["adoption_work"][0]
    assert adoption["action"]["id"] == validate_id
    assert adoption["gates"] == [gate]
    assert adoption["blocking"] is False
    assert adoption["execution_status"] == "not_evaluated"


def test_historical_decision_requires_snapshot_export_even_if_current_report_is_ready(scenario):
    scenario.build_analysis()
    scenario.finalize()
    first = deepcopy(scenario.decision)
    scenario.finalize()
    error = scenario.call("tr_report_export", decision_ref=ref(first))
    readiness = error["error"]["details"]["readiness"]
    assert readiness["ready"] is False
    blocker = readiness["blockers"][0]
    assert blocker["code"] == "current_decision_required"
    assert blocker["submission_fields"]["decision_ref"] == ref(scenario.decision)
