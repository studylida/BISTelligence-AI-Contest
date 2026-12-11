"""One explanation of report readiness for review, work guidance and export.

Readiness checks recorded declarations and deterministic integrity constraints.
It does not certify source meaning or infer that a proposed validation ran.
"""
from __future__ import annotations

from technical_review.application.checks import check_decision, decision_claim_refs, ref, ref_key, selected_assessments
from technical_review.domain import ReviewError


def _work(case, code, kind, instruction, *, target=None, review_kind=None,
          blocking=True, next_tool="tr_review_submit", field_paths=None):
    fields = {"expected_input_revision": case["input_revision"]}
    if review_kind and target:
        fields["review"] = {"kind": review_kind, "target_ref": target,
                            "reviewed_input_revision": case["input_revision"]}
    result = {"code": code, "kind": kind, "review_kind": review_kind, "target_ref": target,
              "input_revision": case["input_revision"], "blocking": blocking,
              "next_tool": next_tool, "instruction": instruction, "submission_fields": fields}
    if field_paths:
        result["field_paths"] = field_paths
    return result


def _latest_reviews(rows, target, input_revision):
    # Store order is creation-event order; later declarations supersede earlier
    # declarations of the same kind, but never another entity/input revision.
    return {row["payload"]["kind"]: row["payload"] for row in rows
            if row["kind"] == "Review" and row["payload"]["target_ref"] == target
            and row["payload"]["reviewed_input_revision"] == input_revision}


def _review_work(case, rows, item, *, blocking):
    target = ref(item)
    latest = _latest_reviews(rows, target, case["input_revision"])
    work = []
    for kind in ("semantic", "counterevidence"):
        review = latest.get(kind)
        required = (kind == "semantic" and (not review or review["outcome"] != "accept")) or (
            kind == "counterevidence" and review and review["outcome"] == "rework")
        if required:
            work.append(_work(
                case, "semantic_review_required" if kind == "semantic" else "counterevidence_review_required",
                "semantic_review" if kind == "semantic" else "counterevidence_review",
                "Check source meaning, version, conditions and contradictory evidence; submit the actual review outcome."
                if kind == "semantic" else
                "Resolve the latest counterevidence rework finding and record a new counterevidence review.",
                target=target, review_kind=kind, blocking=blocking,
            ))
    # A conservative pending projection may remain after material changes. An
    # explicit renewed semantic review is required even when older declarations
    # at this input revision were accepted.
    if item.get("interpretation_review") != "reviewed" and not work:
        work.append(_work(case, "semantic_review_required", "semantic_review",
                          "Recheck this pending interpretation against the current evidence and record the outcome.",
                          target=target, review_kind="semantic", blocking=blocking))
    return work


def decision_readiness(tx, decision=None):
    """Compute blockers without changing the ledger or stored projections."""
    case, rows = tx.case, tx.list_entities()
    current_ref = case.get("decision_ref")
    if decision is None and current_ref:
        decision = tx.get_entity(current_ref, kind="Decision")
    decision_ref = ref(decision) if decision else None
    result = {"decision_ref": decision_ref, "input_revision": case["input_revision"], "ready": False,
              "blockers": [], "optional_reviews": [], "adoption_work": [],
              "assurance": "Report readiness checks recorded reviews and integrity; proposed validation actions are not execution results."}
    blockers = result["blockers"]
    if decision and decision_ref != current_ref:
        blocker = _work(case, "current_decision_required", "select_current_decision",
                        "Export the current decision, or use snapshot_id to reproduce a historical report.",
                        target=current_ref, next_tool="tr_report_export")
        blocker["submission_fields"] = {"decision_ref": current_ref}
        blockers.append(blocker)
        return result
    if not decision:
        blockers.append(_work(case, "decision_required", "plan_or_decide",
                              "Submit a decision-relevant investigation plan or an evidenced decision; disclose unavailable evidence.",
                              next_tool="tr_decision_submit"))
        relevant = {}
    else:
        try:
            assessments = selected_assessments(tx, decision)
            claim_refs = decision_claim_refs(tx, decision)
        except ReviewError:
            assessments = []  # The integrity check below explains a broken selection.
            claim_refs = decision["evidence_claim_refs"]
        relevant = {ref_key(ref(item)): item for item in assessments}
        for reference in claim_refs:
            try:
                relevant[ref_key(reference)] = tx.get_entity(reference, kind="Claim")
            except ReviewError:
                pass  # Preserve the authoritative check's exact error below.
        for item in relevant.values():
            blockers.extend(_review_work(case, rows, item, blocking=True))
        if case.get("change_review_required"):
            blockers.append(_work(case, "change_review_required", "change_impact",
                                  "Review the whole current solution and requirements, including unlinked interactions; record change_impact.",
                                  target=decision_ref, review_kind="change_impact"))
        if decision["selected_solution_ref"]:
            solution_ref = decision["selected_solution_ref"]
            for kind, review in _latest_reviews(rows, solution_ref, case["input_revision"]).items():
                if kind in {"semantic", "counterevidence"} and review["outcome"] == "rework":
                    blockers.append(_work(case, "solution_review_required", f"{kind}_review",
                                          "Resolve this selected-solution rework finding before finalizing the report.",
                                          target=solution_ref, review_kind=kind))
        latest = _latest_reviews(rows, decision_ref, case["input_revision"])
        for kind in ("decision", "counterevidence"):
            if latest.get(kind, {}).get("outcome") != "accept":
                blockers.append(_work(case, f"{kind}_review_required", f"{kind}_review",
                                      "Review the current decision and record its outcome."
                                      if kind == "decision" else
                                      "Submit a separate counterevidence review of the current decision after considering disconfirming evidence.",
                                      target=decision_ref, review_kind=kind))
        try:
            # Always run this gate, including when review declarations are still
            # missing, so the caller sees integrity failures before another retry.
            check_decision(tx, decision, final=True)
        except ReviewError as exc:
            if exc.code not in {item["code"] for item in blockers}:
                blockers.insert(0, _work(case, exc.code, "repair_decision", exc.message,
                                         target=decision_ref, next_tool="tr_decision_submit",
                                         field_paths=exc.field_paths))
        allowed = set(decision["allowed_next_actions"])
        for action in decision["next_actions"]:
            if action["id"] in allowed and action["kind"] in {"validate", "review", "clarify"}:
                result["adoption_work"].append({
                    "kind": "adoption_validation", "blocking": False, "action": action,
                    "gates": [gate for gate in decision["gate_conditions"]
                              if gate["verification_action_id"] == action["id"]],
                    "execution_status": "not_evaluated",
                    "instruction": "This is a declared next action; inspect actual evidence or execute it before claiming it passed.",
                })
    for row in rows:
        item = row["payload"]
        if row["kind"] in {"Claim", "RequirementAssessment"} and ref_key(ref(item)) not in relevant:
            result["optional_reviews"].extend(_review_work(case, rows, item, blocking=False))
    result["ready"] = decision is not None and not blockers
    return result


def refresh_readiness(tx, result=None):
    """Refresh the current projection, optionally using this transaction's fresh result."""
    if result is None:
        result = decision_readiness(tx)
    if not result["decision_ref"]:
        return result
    current = tx.get_entity(result["decision_ref"], kind="Decision")
    preparation = "ready" if result["ready"] else (
        "stale" if current["basis"]["input_revision"] != tx.case["input_revision"] else "review_required")
    if current["preparation_status"] != preparation:
        tx.set_projection(result["decision_ref"], {"preparation_status": preparation})
    pending = {ref_key(item["target_ref"]): item["target_ref"]
               for item in result["blockers"] if item["target_ref"]}
    changes = {"preparation_status": preparation, "pending_review_refs": list(pending.values())}
    # An optional historical review does not reopen an already exported report.
    changes["run_status"] = ("completed" if tx.case["run_status"] == "completed" else "active") if result["ready"] else "waiting_host"
    if any(tx.case.get(key) != value for key, value in changes.items()):
        tx.update_case(**changes)
    return result
