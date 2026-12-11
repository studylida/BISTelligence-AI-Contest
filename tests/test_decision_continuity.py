"""Synthetic input/decision lifecycle regressions; no real candidate is evaluated."""
from copy import deepcopy
from pathlib import Path

import pytest

from technical_review.domain import ReviewError, content_payload, generate_id, utc_now, validate, validate_submission
from technical_review.application.service import ReviewEngine
from test_application_flow import Scenario, ref


@pytest.fixture
def scenario(tmp_path):
    value = Scenario(tmp_path)
    try:
        yield value
    finally:
        value.close()


def _proposed(scenario):
    value = {"statement": "Synthetic sample format X is a useful provisional scope.",
             "reason": "The user supplied no exact format inventory.",
             "verification_method": "Read an explicit user confirmation or sample inventory.",
             "status": "proposed", "affected_requirement_refs": [ref(scenario.req)], "source_refs": []}
    scenario.ok("tr_case_update", changes=[{"op": "add", "kind": "Assumption", "value": value}])
    return scenario.engine.store.list_entities(scenario.case_id, "Assumption")[-1]["payload"]


def _replace_assumption(scenario, old, **changes):
    value = content_payload("Assumption", old)
    value.pop("entity_revision")
    value.update(changes)
    return scenario.call("tr_case_update", changes=[{
        "op": "replace", "kind": "Assumption", "id": old["id"],
        "expected_entity_revision": old["entity_revision"], "value": value,
    }])


def _source(scenario, *, provenance="user_supplied"):
    return scenario.ok("tr_source_acquire", mode="text", text="Synthetic confirmation: format X is in scope.",
                       provenance=provenance, version_scope="explicit synthetic input record")["receipt"]


def _gated_decision(scenario, **updates):
    payload = scenario.decision_payload(recommendation_type="validate_first")
    integrate = payload["next_actions"][0]
    verification = {"id": generate_id("action"), "kind": "validate", "description": "Check the synthetic answer fixture.",
                    "owner_role": "reviewer", "acceptance_criteria": "Answer correctness and abstention criteria both pass.",
                    "depends_on": []}
    payload.update(next_actions=[verification, integrate], allowed_next_actions=[verification["id"]],
                   gated_actions=[integrate["id"]], gate_conditions=[{
                       "id": generate_id("gate"), "condition": "The baseline answer fixture must be evaluated.",
                       "verification_action_id": verification["id"], "blocked_action_ids": [integrate["id"]],
                       "pass_criteria": "Every synthetic answer and abstention item matches its expected result.",
                       "on_failure": "Keep the fixture integration gated; no prior pass is presumed.",
                       "requirement_refs": [ref(scenario.req)],
                   }], **updates)
    return payload


def _new_basis(scenario, decision):
    payload = content_payload("Decision", decision)
    payload.pop("id", None)
    payload.pop("case_id", None)
    payload.pop("entity_revision", None)
    payload["basis"] = scenario.decision_payload()["basis"]
    return payload


def _finalize(scenario, decision):
    scenario.review(scenario.claim)
    scenario.review(scenario.assessment)
    if scenario.engine.store.get_case(scenario.case_id)["change_review_required"]:
        scenario.review(decision, kind="change_impact")
    scenario.review(decision, kind="counterevidence")
    result = scenario.review(decision, kind="decision")
    assert result["target"]["preparation_status"] == "ready", result
    return result["target"]


def test_proposed_scope_remains_an_assumption_after_conditions_change_and_resume(scenario):
    assumption = _proposed(scenario)
    scenario.ok("tr_case_update", changes=[{"op": "replace", "kind": "goal", "value": "Add another synthetic requirement."}])
    result = scenario.ok("tr_case_resume")
    assert result["context"]["assumptions"][0]["status"] == "proposed"
    assert result["context"]["assumptions"][0]["id"] == assumption["id"]
    assert not any(value["text"] == assumption["statement"] for value in result["context"]["confirmed_requirements"])


@pytest.mark.parametrize("target_kind", ["self", "requirement"])
def test_create_rejects_confirmation_without_actual_source_and_rolls_back(tmp_path, target_kind):
    """Same-batch references must not impersonate confirmation source records."""
    from test_application_flow import hard_requirement
    assumption_id = generate_id("assumption")
    requirement = hard_requirement()
    target = {"id": assumption_id if target_kind == "self" else requirement["id"], "entity_revision": 1}
    assumption = {"id": assumption_id, "statement": "Synthetic initial confirmation without readable evidence.",
                  "reason": "Synthetic regression fixture.", "verification_method": "Read actual supplied source content.",
                  "status": "confirmed", "affected_requirement_refs": [], "source_refs": [],
                  "confirmation_evidence": {"kind": "user_statement", "statement": "Synthetic confirmation declaration.", "source_refs": [target]}}
    with ReviewEngine(tmp_path / "data") as engine:
        request = {"idea": "Synthetic create-path integrity fixture", "idempotency_key": "same-creation-key",
                   "requirements": [requirement], "assumptions": [assumption]}
        result = engine.call("tr_case_create", request)
        assert result["status"] == "error"
        assert result["error"]["code"] == "version_mismatch"
        # The same creation key remains usable because the whole bad creation rolled back.
        request["assumptions"][0]["status"] = "proposed"
        request["assumptions"][0].pop("confirmation_evidence")
        corrected = engine.call("tr_case_create", request)
        assert corrected["status"] == "ok", corrected
        case_id = corrected["data"]["case"]["case_id"]
        assert len(engine.store.list_entities(case_id, "Assumption")) == 1
        assert engine.store.list_entities(case_id, "SourceReceipt") == []


def test_creation_retry_replays_original_assumptions_after_evidence_confirmation(tmp_path):
    initial = {"id": generate_id("assumption"), "statement": "Synthetic tentative format.",
               "reason": "Exact format not yet supplied.", "verification_method": "Read the user's confirmation.",
               "status": "proposed", "affected_requirement_refs": [], "source_refs": []}
    scenario = Scenario(tmp_path, assumptions=[initial])
    try:
        original = deepcopy(scenario.creation_result)
        old = scenario.engine.store.list_entities(scenario.case_id, "Assumption")[0]["payload"]
        receipt = _source(scenario)
        assert _replace_assumption(scenario, old, status="confirmed", confirmation_evidence={
            "kind": "user_statement", "statement": "Synthetic supplied scope confirmation.", "source_refs": [ref(receipt)]})["status"] == "ok"
        replay = scenario.ok("tr_case_create", **scenario.create_request)
        assert replay == original
        assert next(item["payload"] for item in replay["entities"] if item["kind"] == "Assumption")["status"] == "proposed"
        assert scenario.engine.store.get_entity(scenario.case_id, old["id"])["status"] == "confirmed"
    finally:
        scenario.close()


def test_assumption_cannot_be_promoted_by_changing_only_its_status(scenario):
    old = _proposed(scenario)
    before = scenario.engine.store.get_case(scenario.case_id)["input_revision"]
    result = _replace_assumption(scenario, old, status="confirmed")
    assert result["error"]["code"] == "confirmation_evidence_required"
    current = scenario.engine.store.get_entity(scenario.case_id, old["id"])
    assert current["status"] == "proposed" and current["entity_revision"] == 1
    assert scenario.engine.store.get_case(scenario.case_id)["input_revision"] == before


def test_user_confirmation_rejects_a_host_import_mislabeled_as_user_evidence(scenario):
    old = _proposed(scenario)
    receipt = _source(scenario, provenance="imported_host_record")
    result = _replace_assumption(scenario, old, status="confirmed", confirmation_evidence={
        "kind": "user_statement", "statement": "Synthetic supplied scope confirmation.", "source_refs": [ref(receipt)]})
    assert result["error"]["code"] == "confirmation_origin"


def test_explicit_user_confirmation_preserves_exact_source_and_old_assumption(scenario):
    old = _proposed(scenario)
    receipt = _source(scenario)
    confirmation = {"kind": "user_statement", "statement": "Synthetic user included format X.", "source_refs": [ref(receipt)]}
    result = _replace_assumption(scenario, old, status="confirmed", confirmation_evidence=confirmation)
    assert result["status"] == "ok", result
    current = scenario.ok("tr_case_resume")["context"]["assumptions"][0]
    assert current["confirmation_evidence"] == confirmation and current["status"] == "confirmed"
    assert scenario.engine.store.get_entity(scenario.case_id, ref(old))["status"] == "proposed"


def test_research_can_confirm_technical_assumption_without_claiming_user_confirmation(scenario):
    old = _proposed(scenario)
    receipt = _source(scenario, provenance="imported_host_record")
    result = _replace_assumption(scenario, old, status="confirmed", confirmation_evidence={
        "kind": "research_evidence", "statement": "Synthetic research supports this technical premise.", "source_refs": [ref(receipt)]})
    assert result["status"] == "ok", result
    assert scenario.ok("tr_case_resume")["context"]["assumptions"][0]["confirmation_evidence"]["kind"] == "research_evidence"


@pytest.mark.parametrize("execution,outcome,accepted", [
    ("completed", "pass", True), ("completed", "fail", True),
    ("completed", "inconclusive", False), ("interrupted", "not_evaluated", False),
])
def test_experiment_confirmation_requires_completed_evaluated_record(scenario, execution, outcome, accepted):
    """Persist explicit synthetic runner states; this test runs no candidate."""
    old = _proposed(scenario)
    receipt = _source(scenario)
    spec = scenario.engine.stamp(scenario.case_id, "ExperimentSpec", {
        "purpose": "Synthetic confirmation state test", "claim_refs": [], "requirement_refs": [ref(scenario.req)],
        "candidate_refs": [], "data_artifact_ids": [], "ground_truth_basis": "No product benchmark",
        "baseline_and_comparison": "No comparison", "split_and_repetition": "One synthetic state",
        "environment": "Explicit synthetic observation fixture", "measurement_method": "No actual measurement",
        "success_criteria": "Only evaluated completed state may support confirmation", "nondeterminism": "None",
        "execution_artifact_ids": [receipt["content_artifact_id"]], "network_policy": "off", "time_limit_seconds": 1,
        "memory_limit_mib": 64,
    })
    with scenario.engine.store.transaction(scenario.case_id) as tx:
        stored_spec = tx.put_entity("ExperimentSpec", spec)
        run = tx.put_entity("ExperimentRun", scenario.engine.stamp(scenario.case_id, "ExperimentRun", {
            "spec_ref": ref(stored_spec), "origin_input_revision": tx.case["input_revision"], "job_id": generate_id("job"),
            "attempt": 1, "retry_of": None, "provenance": "core_observed", "execution_status": execution,
            "criteria_outcome": outcome, "started_at": utc_now(), "ended_at": utc_now(),
            "environment_fingerprint": "synthetic:typed-confirmation-regression-only", "input_artifact_ids": [],
            "log_artifact_ids": [], "measurements": [], "comparable": False,
            "comparison_limitations": ["Explicit synthetic persisted state; no candidate or Docker execution."],
        }), authority="core")
    result = _replace_assumption(scenario, old, status="confirmed", confirmation_evidence={
        "kind": "experiment_observation", "statement": "Host interpretation of the synthetic observation.", "source_refs": [ref(run)]})
    assert (result["status"] == "ok") is accepted
    if not accepted:
        assert result["error"]["code"] == "confirmation_evidence_required"


def test_legacy_confirmed_assumption_remains_readable_but_new_confirmation_needs_evidence(scenario):
    value = _proposed(scenario)
    value["status"] = "confirmed"
    assert validate("Assumption", value) == value
    with pytest.raises(ReviewError, match="confirmation"):
        validate_submission("Assumption", value)


def test_host_assumption_requirement_cannot_declare_a_confirmed_value(scenario):
    value = content_payload("Requirement", scenario.req)
    value.update(origin="host_assumption", confirmation="needs_confirmation", value_status="confirmed")
    with pytest.raises(ReviewError, match="host assumption"):
        validate_submission("Requirement", value)


def test_promoting_tentative_requirement_requires_source_record(scenario):
    assumption_requirement = content_payload("Requirement", scenario.req)
    assumption_requirement.update(id=generate_id("req"), origin="host_assumption", confirmation="needs_confirmation", value_status="assumed")
    scenario.ok("tr_case_update", changes=[{"op": "add", "kind": "Requirement", "value": assumption_requirement}])
    confirmed = deepcopy(assumption_requirement)
    confirmed.pop("entity_revision")
    confirmed.update(origin="user_statement", confirmation="explicit", value_status="confirmed")
    change = {"op": "replace", "kind": "Requirement", "id": confirmed["id"], "expected_entity_revision": 1, "value": confirmed}
    result = scenario.call("tr_case_update", changes=[change])
    assert result["error"]["code"] == "confirmation_evidence_required"
    receipt = _source(scenario)
    confirmed["source_refs"] = [ref(receipt)]
    assert scenario.call("tr_case_update", changes=[change])["status"] == "ok"


def test_two_step_requirement_relabel_cannot_erase_host_assumption_origin(scenario):
    value = content_payload("Requirement", scenario.req)
    value.update(id=generate_id("req"), origin="host_assumption", confirmation="needs_confirmation", value_status="assumed")
    scenario.ok("tr_case_update", changes=[{"op": "add", "kind": "Requirement", "value": value}])
    relabeled = deepcopy(value)
    relabeled.pop("entity_revision")
    relabeled["origin"] = "user_statement"
    change = {"op": "replace", "kind": "Requirement", "id": value["id"], "expected_entity_revision": 1, "value": relabeled}
    denied = scenario.call("tr_case_update", changes=[change])
    assert denied["error"]["code"] == "confirmation_evidence_required"
    current = scenario.engine.store.get_entity(scenario.case_id, value["id"])
    assert current["origin"] == "host_assumption" and current["entity_revision"] == 1
    relabeled.update(confirmation="explicit", value_status="confirmed")
    assert scenario.call("tr_case_update", changes=[change])["error"]["code"] == "confirmation_evidence_required"
    assert scenario.engine.store.list_entities(scenario.case_id, "SourceReceipt") == []


def test_changed_decision_cannot_drop_an_unpassed_baseline_gate(scenario):
    scenario.build_analysis()
    first = scenario.ok("tr_decision_submit", decision=_gated_decision(scenario))["decision"]
    scenario.ok("tr_case_update", changes=[{"op": "replace", "kind": "goal", "value": "Also check a second synthetic capability."}])
    result = scenario.call("tr_decision_submit", decision=_gated_decision(scenario))
    assert result["error"]["code"] == "gate_resolution_required"
    assert first["gate_conditions"][0]["id"] in result["error"]["field_paths"]


@pytest.mark.parametrize("same_identity", [False, True])
def test_old_but_valid_basis_cannot_hide_an_exported_predecessor_gate(scenario, same_identity):
    """Host cutoffs describe observations, not which persisted decision existed."""
    scenario.build_analysis()
    first_payload = _gated_decision(scenario)
    first = scenario.ok("tr_decision_submit", decision=first_payload)["decision"]
    _finalize(scenario, first)
    exported = scenario.ok("tr_report_export", decision_ref=ref(first))
    original = {value["format"]: Path(value["path"]).read_bytes() for value in exported["files"]}
    payload = scenario.decision_payload(recommendation_type="proceed")
    payload["id"] = first["id"] if same_identity else generate_id("decision")
    if same_identity:
        payload["entity_revision"] = first["entity_revision"] + 1
    payload["basis"] = deepcopy(first_payload["basis"])
    assert payload["basis"]["captured_event_seq"] >= scenario.engine.store.get_case(scenario.case_id)["last_material_event_seq"]
    result = scenario.call("tr_decision_submit", decision=payload)
    assert result["error"]["code"] == "gate_resolution_required"
    assert scenario.engine.store.get_case(scenario.case_id)["decision_ref"] == ref(first)
    assert len(scenario.engine.store.list_entities(scenario.case_id, "Decision")) == 1
    bogus = {"id": payload["id"], "entity_revision": payload.get("entity_revision", 1)}
    denied_review = scenario.call("tr_review_submit", review={
        "target_ref": bogus, "reviewed_input_revision": scenario.engine.store.get_case(scenario.case_id)["input_revision"],
        "kind": "decision", "scope": "Synthetic attempted approval after a rejected gate bypass.",
        "reviewer_kind": "host_self_review", "reviewer_record": "Synthetic test declaration only.",
        "outcome": "accept", "findings": [], "evidence_refs": [], "resolution": "A rejected decision cannot be finalized.",
    })
    assert denied_review["status"] == "error"
    denied = scenario.call("tr_report_export", decision_ref=bogus)
    assert denied["status"] == "error"
    historical = scenario.ok("tr_report_export", snapshot_id=exported["snapshot"]["id"])
    for value in historical["files"]:
        assert Path(value["path"]).read_bytes() == original[value["format"]]


def test_actual_predecessor_is_stable_after_later_decisions(scenario):
    from technical_review.application.continuity import check_gate_continuity, previous_decision
    scenario.build_analysis()
    first_payload = _gated_decision(scenario)
    first = scenario.ok("tr_decision_submit", decision=first_payload)["decision"]
    second = scenario.ok("tr_decision_submit", decision=_new_basis(scenario, first))["decision"]
    third = scenario.ok("tr_decision_submit", decision=_new_basis(scenario, second))["decision"]
    with scenario.engine.store.transaction(scenario.case_id) as tx:
        assert previous_decision(tx, first) is None
        assert ref(previous_decision(tx, second)) == ref(first)
        assert ref(previous_decision(tx, third)) == ref(second)
        check_gate_continuity(tx, first)
        check_gate_continuity(tx, second)
    bypass = scenario.decision_payload(recommendation_type="proceed", gate_resolutions=[{
        "previous_decision_ref": ref(first), "gate_id": first["gate_conditions"][0]["id"],
        "disposition": "retired", "current_gate_ids": [], "reason": "Synthetic attempted resolution of an older predecessor.",
        "evidence_refs": [],
    }])
    bypass["basis"] = deepcopy(first_payload["basis"])
    assert scenario.call("tr_decision_submit", decision=bypass)["error"]["code"] == "invalid_gate_resolution"


@pytest.mark.parametrize("field,value", [
    ("condition", "Different condition even though pass criteria are unchanged."),
    ("pass_criteria", "Only the new structural fixture passes."),
    ("on_failure", "Start integration despite this unpassed gate."),
    ("requirement_refs", []),
])
def test_same_gate_id_cannot_hide_changed_meaning(scenario, field, value):
    scenario.build_analysis()
    first = scenario.ok("tr_decision_submit", decision=_gated_decision(scenario))["decision"]
    second = _new_basis(scenario, first)
    second["gate_conditions"][0][field] = value
    result = scenario.call("tr_decision_submit", decision=second)
    assert result["error"]["code"] == "gate_resolution_required"


def test_unchanged_gate_carries_forward_without_redundant_resolution_record(scenario):
    scenario.build_analysis()
    first = scenario.ok("tr_decision_submit", decision=_gated_decision(scenario))["decision"]
    scenario.ok("tr_case_update", changes=[{"op": "replace", "kind": "goal", "value": "Add an unrelated synthetic preference."}])
    second = scenario.ok("tr_decision_submit", decision=_new_basis(scenario, first))["decision"]
    assert second["gate_conditions"] == first["gate_conditions"]


def test_explicit_replacement_accounts_for_previous_gate_and_preserves_original_export(scenario):
    scenario.build_analysis()
    first = scenario.ok("tr_decision_submit", decision=_gated_decision(scenario))["decision"]
    _finalize(scenario, first)
    exported = scenario.ok("tr_report_export", decision_ref=ref(first))
    original = {value["format"]: Path(value["path"]).read_bytes() for value in exported["files"]}
    scenario.ok("tr_case_update", changes=[{"op": "replace", "kind": "goal", "value": "Extend the synthetic test set."}])
    payload = _gated_decision(scenario)
    payload["gate_conditions"][0]["pass_criteria"] += " Also preserve every baseline item."
    resolution = {"previous_decision_ref": ref(first), "gate_id": first["gate_conditions"][0]["id"],
                  "disposition": "replaced", "current_gate_ids": [payload["gate_conditions"][0]["id"]],
                  "reason": "The new test set includes all previous checks and adds declared cases.", "evidence_refs": []}
    payload["gate_resolutions"] = [resolution]
    second = scenario.ok("tr_decision_submit", decision=payload)["decision"]
    _finalize(scenario, second)
    current = scenario.ok("tr_report_export", decision_ref=ref(second))
    assert current["snapshot"]["decision_ref"] == ref(second)
    restored = scenario.ok("tr_report_export", snapshot_id=exported["snapshot"]["id"])
    for value in restored["files"]:
        assert Path(value["path"]).read_bytes() == original[value["format"]]


def test_retirement_is_explicit_and_does_not_create_an_experiment_pass(scenario):
    scenario.build_analysis()
    first = scenario.ok("tr_decision_submit", decision=_gated_decision(scenario))["decision"]
    payload = scenario.decision_payload(recommendation_type="validate_first", gate_resolutions=[{
        "previous_decision_ref": ref(first), "gate_id": first["gate_conditions"][0]["id"],
        "disposition": "retired", "current_gate_ids": [], "reason": "The declared scope no longer includes this synthetic capability.",
        "evidence_refs": [],
    }])
    second = scenario.ok("tr_decision_submit", decision=payload)["decision"]
    assert second["gate_resolutions"][0]["disposition"] == "retired"
    assert scenario.engine.store.list_entities(scenario.case_id, "ExperimentRun") == []


def _comparison_solution(scenario, *, status="investigated", strategy="existing"):
    solution = content_payload("SolutionPlan", scenario.solution)
    solution["id"] = generate_id("solution")
    choice = solution["choices"][0]
    choice["strategy"] = strategy
    if strategy == "build":
        choice["candidate_refs"] = []
    choice["comparison"] = {"status": status, "evidence_refs": [ref(scenario.claim)],
                            "findings": "Synthetic fixture supports this declared boundary only.",
                            "limitations": ["No exhaustive search or real performance test."]}
    solution["candidate_dispositions"] = [{
        "target_ref": ref(scenario.candidate), "target_kind": "candidate", "capability_refs": [ref(scenario.capability)],
        "disposition": "rejected" if strategy == "build" else "selected",
        "reason": "Synthetic alternative does not cover the newly proposed boundary." if strategy == "build" else "The declared synthetic fixture covers this boundary.",
        "evidence_refs": [ref(scenario.claim)],
    }]
    return solution


def test_investigated_selection_requires_explanation_for_selected_candidate(scenario):
    scenario.build_analysis()
    solution = _comparison_solution(scenario)
    solution["candidate_dispositions"] = []
    result = scenario.call("tr_analysis_submit", items=[{"kind": "SolutionPlan", "payload": solution}])
    assert result["error"]["code"] == "candidate_disposition_required"
    solution = _comparison_solution(scenario)
    result = scenario.ok("tr_analysis_submit", items=[{"kind": "SolutionPlan", "payload": solution}])
    assert result["entities"][0]["payload"]["candidate_dispositions"] == solution["candidate_dispositions"]


def test_build_without_alternative_accounting_remains_provisional(scenario):
    scenario.build_analysis()
    solution = _comparison_solution(scenario, strategy="build")
    solution["candidate_dispositions"] = []
    result = scenario.call("tr_analysis_submit", items=[{"kind": "SolutionPlan", "payload": solution}])
    assert result["error"]["code"] == "build_comparison_required"
    solution["choices"][0]["comparison"]["status"] = "provisional"
    assert scenario.call("tr_analysis_submit", items=[{"kind": "SolutionPlan", "payload": solution}])["status"] == "ok"


def test_rejected_alternative_and_build_boundary_are_inspectable(scenario):
    scenario.build_analysis()
    solution = _comparison_solution(scenario, strategy="build")
    result = scenario.ok("tr_analysis_submit", items=[{"kind": "SolutionPlan", "payload": solution}])
    saved = result["entities"][0]["payload"]
    assert saved["choices"][0]["comparison"]["status"] == "investigated"
    assert saved["candidate_dispositions"][0]["disposition"] == "rejected"
    assert saved["candidate_dispositions"][0]["evidence_refs"] == [ref(scenario.claim)]


def test_comparison_evidence_claims_are_in_current_semantic_review_scope(scenario):
    scenario.build_analysis()
    claim = content_payload("Claim", scenario.claim)
    claim["id"] = generate_id("claim")
    claim["statement"] = "A separate synthetic source comparison informs selection."
    saved = scenario.ok("tr_analysis_submit", items=[{"kind": "Claim", "payload": claim}])["entities"][0]["payload"]
    solution = _comparison_solution(scenario)
    solution["choices"][0]["comparison"]["evidence_refs"] = [ref(saved)]
    scenario.solution = scenario.ok("tr_analysis_submit", items=[{"kind": "SolutionPlan", "payload": solution}])["entities"][0]["payload"]
    decision = scenario.ok("tr_decision_submit", decision=scenario.decision_payload(recommendation_type="validate_first"))["decision"]
    result = scenario.ok("tr_work_next")
    assert any(item["target_ref"] == ref(saved) and item["kind"] == "semantic_review" for item in result["readiness"]["blockers"])
    assert decision["selected_solution_ref"] == ref(scenario.solution)


def test_gate_resolution_claims_require_current_semantic_review(scenario):
    scenario.build_analysis()
    first = scenario.ok("tr_decision_submit", decision=_gated_decision(scenario))["decision"]
    claim = content_payload("Claim", scenario.claim)
    claim.update(id=generate_id("claim"), statement="A synthetic source informs the reason for replacing this gate.")
    evidence = scenario.ok("tr_analysis_submit", items=[{"kind": "Claim", "payload": claim}])["entities"][0]["payload"]
    payload = _gated_decision(scenario)
    payload["gate_resolutions"] = [{
        "previous_decision_ref": ref(first), "gate_id": first["gate_conditions"][0]["id"],
        "disposition": "replaced", "current_gate_ids": [payload["gate_conditions"][0]["id"]],
        "reason": "Synthetic recorded evidence informs this change; baseline coverage still needs host review.",
        "evidence_refs": [ref(evidence)],
    }]
    decision = scenario.ok("tr_decision_submit", decision=payload)["decision"]
    pending = scenario.ok("tr_work_next")["readiness"]["blockers"]
    assert any(item["target_ref"] == ref(evidence) and item["review_kind"] == "semantic" for item in pending)
    scenario.review(scenario.claim)
    scenario.review(scenario.assessment)
    scenario.review(decision, kind="decision")
    blocked = scenario.review(decision, kind="counterevidence")
    assert blocked["target"]["preparation_status"] != "ready"
    assert scenario.review(evidence)["readiness"]["ready"] is True


@pytest.mark.parametrize("status,accepted", [("access_denied", False), ("no_results", True)])
def test_build_search_limitations_are_not_confused_with_negative_results(scenario, status, accepted):
    scenario.build_analysis()
    discovery = {"query": "Synthetic candidate capability query", "provider": "synthetic fixture",
                 "url": None, "description": "Synthetic bounded search record, not a public search.",
                 "status": status, "provenance": "imported_host_record",
                 "limitations": ["Synthetic single-query scope; not an exhaustive or actual market search."],
                 "source_receipt_refs": []}
    saved = scenario.ok("tr_analysis_submit", items=[{"kind": "Discovery", "payload": discovery}])["entities"][0]["payload"]
    solution = _comparison_solution(scenario, strategy="build")
    solution["candidate_dispositions"] = []
    solution["choices"][0]["comparison"]["evidence_refs"] = [ref(saved)]
    result = scenario.call("tr_analysis_submit", items=[{"kind": "SolutionPlan", "payload": solution}])
    assert (result["status"] == "ok") is accepted
    if not accepted:
        assert result["error"]["code"] == "comparison_evidence_required"


@pytest.mark.parametrize("content_status,accepted", [
    ("html_redirect", False), ("html_interstitial", False),
    ("client_rendered_shell", False), ("no_extractable_text", False),
    ("text_extracted", True),
])
def test_known_non_document_content_cannot_substantiate_investigation_or_confirmation(scenario, content_status, accepted):
    """Synthetic source classifications exercise downstream evidence consumers."""
    old = _proposed(scenario)
    scenario.build_analysis()
    receipt = content_payload("SourceReceipt", scenario.receipt)
    receipt.update(id=generate_id("source"), acquisition_status="partial", diagnostics={"content_status": content_status})
    with scenario.engine.store.transaction(scenario.case_id) as tx:
        limited = tx.put_entity("SourceReceipt", receipt, authority="core")
    source_result = _replace_assumption(scenario, old, status="confirmed", confirmation_evidence={
        "kind": "research_evidence", "statement": "Synthetic attempted confirmation from classified content.", "source_refs": [ref(limited)]})
    assert (source_result["status"] == "ok") is accepted
    if not accepted:
        assert source_result["error"]["code"] == "confirmation_evidence_required"
    claim = content_payload("Claim", scenario.claim)
    claim.update(id=generate_id("claim"), source_anchors=[{**scenario.anchor, "receipt_ref": ref(limited)}])
    wrapped = scenario.ok("tr_analysis_submit", items=[{"kind": "Claim", "payload": claim}])["entities"][0]["payload"]
    for evidence in [ref(limited), ref(wrapped)]:
        solution = _comparison_solution(scenario, strategy="build")
        solution["choices"][0]["comparison"]["evidence_refs"] = [evidence]
        result = scenario.call("tr_analysis_submit", items=[{"kind": "SolutionPlan", "payload": solution}])
        assert (result["status"] == "ok") is accepted
        if not accepted:
            assert result["error"]["code"] == "comparison_evidence_required"
