"""Deterministic integrity checks, never a substitute for semantic review."""
from __future__ import annotations

from technical_review.domain import ReviewError, extract_refs


def ref(entity: dict) -> dict:
    return {"id": entity["id"], "entity_revision": entity["entity_revision"]}


def ref_key(entity_ref: dict) -> tuple[str, int]:
    return entity_ref["id"], entity_ref["entity_revision"]


def fail(code: str, message: str, *fields: str) -> None:
    raise ReviewError(code, message, list(fields), suggested_action="Read the current case and correct the affected evidence or assessment.")


def check_current(tx, reference: dict, *, kind: str | None = None) -> dict:
    value = tx.get_entity(reference, kind=kind)
    # Resolve this identity at the transaction's cutoff without reading every
    # current entity again for each reference in a decision's evidence graph.
    try:
        current = tx.get_entity(reference["id"])
    except ReviewError as exc:
        if exc.code != "missing_reference":
            raise
        current = None  # Exact historical content remains after removal.
    if current is None or current["entity_revision"] != reference["entity_revision"]:
        fail("stale_reference", "The reference is removed or has a newer substantive revision.", reference["id"])
    return value


def readable_source_evidence(tx, receipt: dict) -> bool:
    """Distinguish acquired document content from a known access/redirect shell."""
    if receipt.get("diagnostics", {}).get("content_status") in {
        "html_redirect", "html_interstitial", "client_rendered_shell", "no_extractable_text",
    }:
        return False
    return bool(receipt["content_artifact_id"]
                and receipt["acquisition_status"] in {"acquired", "imported", "partial"}
                and tx.read_blob(receipt["content_artifact_id"]).decode("utf-8").strip())


def claim_has_usable_evidence(tx, claim: dict) -> bool:
    """A claim about failed access may be valid without supplying document facts."""
    return any(readable_source_evidence(tx, tx.get_entity(anchor["receipt_ref"], kind="SourceReceipt"))
               for anchor in claim["source_anchors"]) or any(
        tx.get_entity(reference, kind="ExperimentRun")["execution_status"] == "completed"
        for reference in claim["experiment_run_refs"])


def check_input_evidence(tx, kind: str, value: dict, *, previous: dict | None = None) -> None:
    """Check explicit input promotions; declarations remain host-attributed.

    Existing read objects are left untouched. A new confirmation must point to
    readable evidence instead of changing an assumption label on its own.
    """
    from technical_review.domain import validate_submission
    validate_submission(kind, value)
    evidence = None
    if kind == "Assumption" and value["status"] == "confirmed":
        evidence = value.get("confirmation_evidence")
        if not evidence:
            fail("confirmation_evidence_required", "Confirming an assumption requires an explicit confirmation record and readable source references.", "confirmation_evidence")
    elif kind == "Requirement" and previous and previous["origin"] == "host_assumption" and value["origin"] != "host_assumption":
        evidence = {"kind": value["origin"], "source_refs": value["source_refs"]}
    if evidence is None:
        return
    if not evidence["source_refs"]:
        fail("confirmation_evidence_required", "Promoting a host assumption requires recorded user or document evidence.", "source_refs")
    for reference in evidence["source_refs"]:
        if evidence["kind"] == "experiment_observation":
            run = check_current(tx, reference, kind="ExperimentRun")
            if run["execution_status"] != "completed" or run["criteria_outcome"] not in {"pass", "fail"}:
                fail("confirmation_evidence_required", "An experimental confirmation needs a completed, evaluated execution record.", "source_refs")
            continue
        if evidence["kind"] == "research_evidence" and tx.entity_kind(reference) == "Claim":
            claim = check_current(tx, reference, kind="Claim")
            check_claim(tx, claim)
            if claim["evidence_status"] != "supported" or not claim_has_usable_evidence(tx, claim):
                fail("confirmation_evidence_required", "A research confirmation must point to supported evidence.", "source_refs")
            continue
        receipt = check_current(tx, reference, kind="SourceReceipt")
        if not readable_source_evidence(tx, receipt):
            fail("confirmation_evidence_required", "Confirmation must reference readable document content; failed access, redirects and empty shells do not confirm the premise.", "source_refs")
        if evidence["kind"] == "user_statement" and receipt["provenance"] != "user_supplied":
            fail("confirmation_origin", "A user-statement confirmation must reference a user-supplied record.", "source_refs")


def check_claim(tx, claim: dict) -> None:
    if claim["evidence_status"] in {"supported", "contradicted"} and not (
        claim["source_anchors"] or claim["experiment_run_refs"]
    ):
        fail("evidence_required", "Supported or contradicted claims need an actual source range or execution record.", "source_anchors")
    for anchor in claim["source_anchors"]:
        receipt = tx.get_entity(anchor["receipt_ref"], kind="SourceReceipt")
        if receipt["acquisition_status"] not in {"acquired", "imported", "partial"} or not receipt["content_artifact_id"]:
            fail("source_unavailable", "A source title, URL or failed fetch is not readable source evidence.", "source_anchors")
        if receipt["provenance"] == "model_assertion":
            fail("evidence_required", "A model assertion cannot be presented as acquired source evidence.")
        # Canonical offsets are Unicode code points in the normalized text, [start,end).
        if anchor["start"] is None or anchor["end"] is None or anchor["excerpt"] is None:
            fail("anchor_required", "This extractor requires exact normalized-text offsets and an excerpt.", "source_anchors")
        text = tx.read_blob(receipt["content_artifact_id"]).decode("utf-8")
        start, end = anchor["start"], anchor["end"]
        if not 0 <= start < end <= len(text) or text[start:end] != anchor["excerpt"]:
            fail("anchor_mismatch", "The claimed excerpt does not match the stored source range.", "source_anchors")
    for run_ref in claim["experiment_run_refs"]:
        run = tx.get_entity(run_ref, kind="ExperimentRun")
        if run["execution_status"] != "completed" and claim["evidence_status"] == "supported":
            fail("execution_not_completed", "An uncompleted experiment cannot substantiate a successful result.")


def check_assessment(tx, assessment: dict) -> None:
    check_current(tx, assessment["requirement_ref"], kind="Requirement")
    expected_kind = "CandidateVersion" if assessment["target_kind"] == "candidate" else "SolutionPlan"
    check_current(tx, assessment["target_ref"], kind=expected_kind)
    for claim_ref in assessment["claim_refs"]:
        claim = check_current(tx, claim_ref, kind="Claim")
        if assessment["result"] in {"pass", "fail"} and claim["evidence_status"] not in {"supported", "contradicted"}:
            fail("unresolved_evidence", "An unresolved claim cannot establish a pass or fail.", "claim_refs")


def check_solution(tx, solution: dict) -> None:
    selected = set()
    selected_refs = set()
    for choice in solution["choices"]:
        cap = check_current(tx, choice["capability_ref"], kind="Capability")
        if cap["id"] in selected:
            fail("duplicate_capability", "Choose exactly one strategy for each capability within a solution.")
        selected.add(cap["id"])
        selected_refs.add(ref_key(choice["capability_ref"]))
        for requirement in cap["requirement_refs"]:
            check_current(tx, requirement, kind="Requirement")
        for dependency in cap["depends_on"]:
            check_current(tx, dependency, kind="Capability")
        for candidate_ref in choice["candidate_refs"]:
            check_current(tx, candidate_ref, kind="CandidateVersion")
    for edge in solution["interfaces"]:
        if ref_key(edge["from_capability_ref"]) not in selected_refs or ref_key(edge["to_capability_ref"]) not in selected_refs:
            fail("integration_outside_solution", "Integration endpoints must be included in this solution.")
        for requirement in edge["requirement_refs"]:
            check_current(tx, requirement, kind="Requirement")
    for requirement in solution["cross_component_requirement_refs"]:
        check_current(tx, requirement, kind="Requirement")
    for choice in solution["choices"]:
        cap = tx.get_entity(choice["capability_ref"], kind="Capability")
        if any(dep["id"] not in selected for dep in cap["depends_on"]):
            fail("missing_capability", "A selected capability depends on a capability outside the solution.")
    check_candidate_comparisons(tx, solution)


def check_candidate_comparisons(tx, solution: dict) -> None:
    """Validate explicit comparison records, without inventing search coverage."""
    choices = {ref_key(choice["capability_ref"]): choice for choice in solution["choices"]}
    dispositions = solution.get("candidate_dispositions", [])
    seen = set()
    for item in dispositions:
        kind = "CandidateVersion" if item["target_kind"] == "candidate" else "Discovery"
        check_current(tx, item["target_ref"], kind=kind)
        for cap_ref in item["capability_refs"]:
            key = ref_key(cap_ref)
            if key not in choices:
                fail("comparison_scope", "A candidate disposition must name a capability in this solution.", "candidate_dispositions")
            pair = (ref_key(item["target_ref"]), key)
            if pair in seen:
                fail("duplicate_disposition", "Record one disposition per candidate/discovery and capability.", "candidate_dispositions")
            seen.add(pair)
            selected = {ref_key(r) for r in choices[key]["candidate_refs"]}
            is_selected = item["target_kind"] == "candidate" and ref_key(item["target_ref"]) in selected
            if (item["disposition"] == "selected") != is_selected:
                fail("comparison_selection", "The disposition must agree with this capability's selected candidate references.", "candidate_dispositions")
        for evidence in item["evidence_refs"]:
            check_current(tx, evidence)
    for choice in choices.values():
        comparison = choice.get("comparison")
        if not comparison:
            continue  # Legacy or omitted comparison means provisional, not investigated.
        usable = []
        for evidence in comparison["evidence_refs"]:
            value = check_current(tx, evidence)
            kind = tx.entity_kind(evidence)
            if kind not in {"SourceReceipt", "Discovery", "Claim", "ExperimentRun"}:
                fail("comparison_evidence", "Comparison evidence must be an acquired source, discovery, claim or execution record.", "comparison.evidence_refs")
            if kind == "SourceReceipt" and readable_source_evidence(tx, value):
                usable.append((kind, value))
            elif kind == "Discovery" and value["status"] in {"found", "no_results", "partial"}:
                usable.append((kind, value))
            elif kind == "Claim" and value["evidence_status"] in {"supported", "contradicted"} and claim_has_usable_evidence(tx, value):
                usable.append((kind, value))
            elif kind == "ExperimentRun" and value["execution_status"] == "completed":
                usable.append((kind, value))
        if comparison["status"] != "investigated":
            continue
        if not usable:
            fail("comparison_evidence_required", "An investigated comparison needs usable evidence; failed access alone leaves it provisional.", "comparison.evidence_refs")
        relevant = [item for item in dispositions if choice["capability_ref"] in item["capability_refs"]]
        selected = {ref_key(item["target_ref"]) for item in relevant if item["disposition"] == "selected"}
        if {ref_key(r) for r in choice["candidate_refs"]} - selected:
            fail("candidate_disposition_required", "An investigated comparison must explain the selected candidates for this capability.", "candidate_dispositions")
        if choice["strategy"] == "build" and not (
            any(item["disposition"] in {"rejected", "deferred"} for item in relevant)
            or any(kind == "Discovery" and value["status"] == "no_results" for kind, value in usable)
        ):
            fail("build_comparison_required", "Keep the build boundary provisional or record the relevant alternatives and their disposition, including a bounded no-results discovery when applicable.", "candidate_dispositions")


def check_action_graph(decision: dict) -> None:
    if decision["recommendation_type"] == "validate_first":
        if not decision["gate_conditions"]:
            fail("invalid_gate", "validate_first requires at least one gate_conditions entry with a question, "
                 "pass threshold, actions on success and an alternative on failure.", "gate_conditions")
        for index, gate in enumerate(decision["gate_conditions"]):
            for field, purpose in (("condition", "the key question"), ("pass_criteria", "the pass threshold"),
                                   ("on_failure", "the alternative choice if verification fails")):
                if not gate[field].strip():
                    fail("invalid_gate", f"Set {field} to {purpose}.", f"gate_conditions[{index}].{field}")
            if not gate["blocked_action_ids"]:
                fail("invalid_gate", "Specify at least one action to take when the gate passes.",
                     f"gate_conditions[{index}].blocked_action_ids")
    actions = {action["id"]: action for action in decision["next_actions"]}
    if len(actions) != len(decision["next_actions"]):
        fail("duplicate_action", "Action identifiers must be unique.")
    allowed, gated = set(decision["allowed_next_actions"]), set(decision["gated_actions"])
    if allowed & gated or not (allowed | gated) <= actions.keys():
        fail("action_scope", "Allowed and gated actions must be disjoint declared actions.")
    visited, visiting = set(), set()
    def walk(action_id):
        if action_id not in actions:
            fail("missing_action", "An action dependency is not declared.")
        if action_id in visiting:
            fail("action_cycle", "Action dependencies contain a cycle.")
        if action_id in visited:
            return
        visiting.add(action_id)
        for dependency in actions[action_id]["depends_on"]:
            walk(dependency)
        visiting.remove(action_id)
        visited.add(action_id)
    for action_id in actions:
        walk(action_id)
    for action_id in allowed:
        if not set(actions[action_id]["depends_on"]) <= allowed:
            fail("blocked_allowed_action", "An allowed action depends on an action that is not currently allowed.")
    covered = set()
    for gate in decision["gate_conditions"]:
        verify = gate["verification_action_id"]
        blocked = set(gate["blocked_action_ids"])
        if verify not in allowed or not blocked <= gated or verify in blocked:
            fail("invalid_gate", "A gate must connect an allowed verification action to declared blocked actions.")
        if actions[verify]["kind"] not in {"validate", "review", "clarify"}:
            fail("invalid_gate", "The gate verification action must validate, review or clarify.")
        covered |= blocked
    if gated - covered:
        fail("ungated_action", "Every blocked action needs a verification criterion and failure alternative.")
    for issue in decision["unresolved_issues"]:
        if issue["next_action_id"] not in actions:
            fail("missing_next_action", "Each unresolved issue must link to a declared next action.")


def selected_assessments(tx, decision: dict) -> list[dict]:
    if not decision["selected_solution_ref"]:
        return []
    solution = tx.get_entity(decision["selected_solution_ref"], kind="SolutionPlan")
    targets = {ref_key(decision["selected_solution_ref"])}
    targets |= {ref_key(c) for choice in solution["choices"] for c in choice["candidate_refs"]}
    return [row["payload"] for row in tx.list_entities("RequirementAssessment")
            if ref_key(row["payload"]["target_ref"]) in targets]


def mitigated_candidate_failures(assessments: list[dict]) -> set[int]:
    """Candidate failures answered by a passing assessment of the same candidate and requirement.

    The passing assessment's applies_when records the changed condition, such as a purchased
    commercial license, so the failure no longer applies to the selected use.
    """
    passing = {}
    for item in assessments:
        if item["target_kind"] == "candidate" and item["result"] == "pass":
            key = item["target_ref"]["id"], item["requirement_ref"]["id"]
            passing.setdefault(key, {})[" ".join(item["applies_when"].split())] = item["id"]
    mitigated = set()
    for item in assessments:
        if item["target_kind"] != "candidate" or item["result"] != "fail":
            continue
        candidate, requirement = item["target_ref"]["id"], item["requirement_ref"]["id"]
        conditions = passing.get((candidate, requirement), {})
        condition = " ".join(item["applies_when"].split())
        if condition in conditions:
            fail("contradictory_candidate_assessments",
                 f"Candidate {candidate}, requirement {requirement}: fail {item['id']} and pass "
                 f"{conditions[condition]} have the same applies_when. Resolve the contradiction by "
                 "re-checking the assessments or recording the changed condition in applies_when.",
                 "applies_when")
        if any(conditions):  # At least one nonblank condition remains distinct from the failure.
            mitigated.add(id(item))
    return mitigated


def decision_claim_refs(tx, decision: dict) -> list[dict]:
    """Collect current claim evidence used by the selected decision's reasoning."""
    claims = {ref_key(r): r for r in decision["evidence_claim_refs"]}
    claims.update({ref_key(r): r for item in selected_assessments(tx, decision) for r in item["claim_refs"]})
    additional = [r for resolution in decision.get("gate_resolutions", []) for r in resolution["evidence_refs"]]
    if decision["selected_solution_ref"]:
        solution = tx.get_entity(decision["selected_solution_ref"], kind="SolutionPlan")
        additional += [r for choice in solution["choices"] for r in choice.get("comparison", {}).get("evidence_refs", [])]
        additional += [r for item in solution.get("candidate_dispositions", []) for r in item["evidence_refs"]]
    for row in tx.list_entities("Assumption"):
        assumption = row["payload"]
        if assumption["status"] == "confirmed":
            additional += assumption.get("confirmation_evidence", {}).get("source_refs", [])
    for reference in additional:
        if tx.entity_kind(reference) == "Claim":
            claims[ref_key(reference)] = reference
    return list(claims.values())


def check_decision(tx, decision: dict, *, final: bool = False) -> None:
    basis = decision["basis"]
    if basis["input_revision"] != tx.case["input_revision"]:
        fail("stale_basis", "The decision was prepared against a different input revision.", "basis.input_revision")
    if basis["captured_event_seq"] > tx.case["event_seq"]:
        fail("future_basis", "The decision refers to events that do not exist.")
    if basis["captured_event_seq"] < tx.case.get("last_material_event_seq", 0):
        fail("unreviewed_observation", "New decision-relevant material arrived after this decision's basis.", "basis.captured_event_seq")
    basis_keys = {ref_key(r) for r in basis["entity_refs"]}
    for reference in basis["entity_refs"]:
        check_current(tx, reference)
    for name in ["decisive_requirement_refs", "evidence_claim_refs"]:
        if any(ref_key(r) not in basis_keys for r in decision[name]):
            fail("incomplete_basis", "The decision basis must freeze its decisive requirements and evidence.", name)
    check_action_graph(decision)
    from technical_review.application.continuity import check_gate_continuity
    check_gate_continuity(tx, decision)
    for gate in decision["gate_conditions"]:
        for reference in gate.get("requirement_refs", []):
            check_current(tx, reference, kind="Requirement")
    recommendation = decision["recommendation_type"]
    if recommendation in {"proceed", "proceed_with_conditions"} and not decision["evidence_claim_refs"]:
        fail("evidence_required", "A proceed recommendation needs explicit evidence claims.")
    if recommendation in {"proceed", "proceed_with_conditions"} and not decision["selected_solution_ref"]:
        fail("solution_required", "A proceed recommendation requires an explicit combined solution.")
    if decision["selected_solution_ref"]:
        solution = check_current(tx, decision["selected_solution_ref"], kind="SolutionPlan")
        if ref_key(decision["selected_solution_ref"]) not in basis_keys:
            fail("incomplete_basis", "The selected solution must be frozen in the decision basis.")
        check_solution(tx, solution)
    requirements = [x["payload"] for x in tx.list_entities("Requirement")]
    if any(ref_key(ref(r)) not in basis_keys for r in requirements):
        fail("incomplete_basis", "The decision basis must include every active requirement, including preferences.")
    assumptions = [x["payload"] for x in tx.list_entities("Assumption")]
    if any(ref_key(ref(a)) not in basis_keys for a in assumptions):
        fail("incomplete_basis", "The decision basis must include active assumptions.")
    if recommendation == "proceed":
        critical = {r["id"] for r in requirements if r["strength"] == "hard" or r["decision_impact"] in {"blocking", "decisive"}}
        for assumption in assumptions:
            if assumption["status"] == "proposed" and any(r["id"] in critical for r in assumption["affected_requirement_refs"]):
                fail("unconfirmed_assumption", "A decisive unconfirmed assumption prevents unconditional proceeding.")
    assessments = selected_assessments(tx, decision)
    if any(ref_key(ref(a)) not in basis_keys for a in assessments):
        fail("incomplete_basis", "The decision basis must include assessments of the selected solution and components.")
    for assessment in assessments:
        check_assessment(tx, assessment)
    mitigated = mitigated_candidate_failures(assessments)
    if recommendation in {"proceed", "proceed_with_conditions", "validate_first"}:
        hard = {r["id"] for r in requirements if r["strength"] == "hard"}
        if any(a["target_kind"] == "candidate" and a["result"] == "fail" and a["requirement_ref"]["id"] in hard
               and id(a) not in mitigated for a in assessments):
            fail("selected_candidate_fails_hard_requirement",
                 "A selected candidate fails a hard requirement. Select another candidate, or record a passing assessment "
                 "of the same candidate whose applies_when names the mitigated condition (for example a commercial license).",
                 "selected_solution_ref")
    for requirement in requirements:
        if recommendation == "proceed" and requirement["decision_impact"] in {"blocking", "decisive"} and (
            requirement["strength"] == "undetermined" or requirement["value_status"] == "missing"
        ):
            fail("unresolved_requirement", "A decision-changing requirement is not determined yet.")
        if requirement["strength"] != "hard":
            continue
        results = [a for a in assessments if a["requirement_ref"] == ref(requirement) and id(a) not in mitigated]
        if recommendation == "proceed":
            if requirement["value_status"] != "confirmed" or requirement["confirmation"] != "explicit":
                fail("unconfirmed_hard_requirement", "Unconditional proceeding requires confirmed hard constraints.")
        if recommendation in {"proceed", "proceed_with_conditions"} and any(a["result"] == "fail" for a in results):
            fail("hard_requirement_failed", "The selected solution or component violates a hard requirement.")
        if recommendation == "proceed":
            # A whole-solution assessment is essential for shared/integration constraints.
            if requirement["scope"]["kind"] in {"case", "solution", "interface"}:
                results = [a for a in results if a["target_kind"] == "solution"]
            if not results or not any(a["result"] == "pass" for a in results) or any(a["result"] not in {"pass", "not_applicable"} for a in results):
                fail("hard_requirement_unknown", "Every applicable hard constraint needs an evidenced assessment before unconditional proceeding.")
    if recommendation == "proceed" and any(issue["impact"] in {"blocking", "decisive"} for issue in decision["unresolved_issues"]):
        fail("unresolved_decisive_issue", "A blocking or decisive unresolved issue prevents unconditional proceeding.")
    if final:
        if tx.case.get("change_review_required"):
            fail("change_review_required", "Review the full solution's change impact before finalizing.")
        if decision["selected_solution_ref"]:
            solution_reviews = {
                row["payload"]["kind"]: row["payload"]
                for row in tx.list_entities("Review")
                if row["payload"]["target_ref"] == decision["selected_solution_ref"]
                and row["payload"]["reviewed_input_revision"] == tx.case["input_revision"]
                and row["payload"]["kind"] in {"semantic", "counterevidence"}
            }
            if any(review["outcome"] == "rework" for review in solution_reviews.values()):
                fail("solution_review_required", "Resolve each outstanding review of the selected solution before finalizing.")
        relevant = [tx.get_entity(r, kind="Claim") for r in decision_claim_refs(tx, decision)] + assessments
        for item in relevant:
            if item.get("interpretation_review") != "reviewed":
                fail("semantic_review_required", "Critical evidence and requirement assessments require a recorded interpretation review.")
        # Gate-resolution predecessor refs are intentionally historical. Their
        # exact identity is checked by check_gate_continuity, not current-head rules.
        for reference in extract_refs({k: v for k, v in decision.items() if k not in {"basis", "review_refs", "gate_resolutions"}}):
            check_current(tx, reference)


def evidence_closure(tx, references: list[dict]) -> list[dict]:
    found = {ref_key(r): r for r in references}
    pending = list(references)
    while pending:
        reference = pending.pop()
        for dependency in tx.dependencies(reference):
            key = ref_key(dependency)
            if key not in found:
                found[key] = dependency
                pending.append(dependency)
    return list(found.values())
