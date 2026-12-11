"""Keep input provenance and earlier validation obligations visible.

These checks verify identity and explicit accounting. They do not establish
that a replacement criterion is scientifically adequate or that a gate passed.
"""
from __future__ import annotations

from copy import deepcopy

from technical_review.domain import ReviewError


def _ref(value: dict) -> dict:
    return {"id": value["id"], "entity_revision": value["entity_revision"]}


def previous_decision(tx, decision: dict) -> dict | None:
    """Bind predecessors to actual ledger order, never a caller's basis cutoff.

    During submission the exact decision does not exist yet, so the latest
    persisted decision is its predecessor. Later review uses the row directly
    before that exact immutable revision; future decisions cannot change it.
    """
    own = _ref(decision)
    previous = None
    for row in tx.list_entities("Decision", latest=False):
        value = row["payload"]
        if _ref(value) == own:
            return previous
        previous = value
    return previous


def _gate_semantics(gate: dict) -> dict:
    # Action identifiers may change when a new decision declares a fresh plan.
    # Actual gate meaning, failure response and requirement scope must not drift.
    return {name: deepcopy(gate.get(name, [] if name == "requirement_refs" else None))
            for name in ("condition", "pass_criteria", "on_failure", "requirement_refs")}


def check_gate_continuity(tx, decision: dict) -> None:
    from technical_review.application.checks import check_current
    previous = previous_decision(tx, decision)
    resolutions = decision.get("gate_resolutions", [])
    if previous is None:
        if resolutions:
            raise ReviewError("invalid_gate_resolution", "A first decision has no earlier gates to resolve.", ["gate_resolutions"])
        return
    prior_ref = _ref(previous)
    old_gates = {gate["id"]: gate for gate in previous["gate_conditions"]}
    current = {gate["id"]: gate for gate in decision["gate_conditions"]}
    accounted = set()
    for resolution in resolutions:
        gate_id = resolution["gate_id"]
        if resolution["previous_decision_ref"] != prior_ref or gate_id not in old_gates or gate_id in accounted:
            raise ReviewError("invalid_gate_resolution", "Resolve each gate once against the exact immediately preceding decision.", ["gate_resolutions", gate_id])
        targets = resolution["current_gate_ids"]
        disposition = resolution["disposition"]
        if len(targets) != len(set(targets)) or any(target not in current for target in targets):
            raise ReviewError("invalid_gate_resolution", "A gate resolution must name distinct gates in the current decision.", ["current_gate_ids", gate_id])
        if disposition == "retired":
            if targets:
                raise ReviewError("invalid_gate_resolution", "A retired gate has no replacement gate; record why it no longer applies.", ["current_gate_ids", gate_id])
        elif not targets:
            raise ReviewError("invalid_gate_resolution", "Carried or replaced gates must identify their current gate targets.", ["current_gate_ids", gate_id])
        if disposition == "carried_forward" and (
            len(targets) != 1 or _gate_semantics(old_gates[gate_id]) != _gate_semantics(current[targets[0]])
        ):
            raise ReviewError("invalid_gate_resolution", "A changed condition, criterion, failure response or requirement scope must be explained as a replacement.", ["gate_resolutions", gate_id])
        for reference in resolution["evidence_refs"]:
            check_current(tx, reference)
        accounted.add(gate_id)
    missing = [gate_id for gate_id, gate in old_gates.items()
               if gate_id not in accounted and current.get(gate_id) != gate]
    if missing:
        raise ReviewError(
            "gate_resolution_required",
            "Earlier validation gates changed or disappeared without accounting: " + ", ".join(missing),
            ["gate_resolutions", *missing],
            suggested_action="Read the preceding decision's gates; carry each unchanged gate forward, or provide its exact previous_decision_ref and gate_id with a replacement/retirement reason. Retirement does not mean the gate passed.",
        )


def case_context(tx) -> dict:
    """Return structured current inputs without silently promoting assumptions."""
    rows = tx.list_entities()
    requirements = [row["payload"] for row in rows if row["kind"] == "Requirement"]
    confirmed = [value for value in requirements if value["value_status"] == "confirmed"
                 and value["confirmation"] == "explicit" and value["origin"] != "host_assumption"]
    confirmed_ids = {value["id"] for value in confirmed}
    assumptions = [row["payload"] for row in rows if row["kind"] == "Assumption"]
    decision = tx.get_entity(tx.case["decision_ref"], kind="Decision") if tx.case["decision_ref"] else None
    return {
        "confirmed_requirements": confirmed,
        "tentative_requirements": [value for value in requirements if value["id"] not in confirmed_ids],
        "assumptions": assumptions,
        "validation_gates": deepcopy(decision["gate_conditions"]) if decision else [],
        "gate_resolutions": deepcopy(decision.get("gate_resolutions", [])) if decision else [],
        "decision_ref": _ref(decision) if decision else None,
        "decision_input_revision": decision["basis"]["input_revision"] if decision else None,
        "current_input_revision": tx.case["input_revision"],
        "assurance": "Confirmation and gate dispositions are recorded declarations. Proposed assumptions stay tentative; a retained, replaced or retired gate is not an observed passing test.",
    }
