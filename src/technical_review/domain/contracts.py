"""Validate immutable domain content separately from server-owned projections.

The published domain schema describes read/storage objects. A host submission
must omit projections and cannot manufacture core observations. Validation here
checks structure and local invariants; it cannot establish factual truth.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from functools import lru_cache
from importlib.resources import files
import json
from typing import Any, Iterator
from uuid import uuid4

from jsonschema import Draft202012Validator, FormatChecker

from .errors import ReviewError


CORE_ONLY_KINDS = frozenset({
    "SourceReceipt", "ExperimentRun", "ReportSnapshot", "CaseState",
    "CapabilityObservation", "ToolResponse",
})

DEFAULT_PROJECTIONS: dict[str, dict[str, Any]] = {
    "PlanTask": {"state": "planned", "result_refs": []},
    "Claim": {"interpretation_review": "pending"},
    "RequirementAssessment": {"interpretation_review": "pending"},
    "SolutionPlan": {"assessment_refs": []},
    "ExperimentSpec": {
        "resource_status": "unchecked",
        "resource_reason": "Resources have not been checked.",
        "design_review_refs": [],
    },
    "Decision": {"preparation_status": "draft", "review_refs": []},
}
PROJECTION_FIELDS = {
    kind: frozenset({*fields, "projection_event_seq"})
    for kind, fields in DEFAULT_PROJECTIONS.items()
}


def generate_id(prefix: str) -> str:
    """Generate the prefix_UUIDv4 identity used by the frozen contract."""
    if not prefix or not prefix[0].islower() or any(
        char not in "abcdefghijklmnopqrstuvwxyz0123456789_" for char in prefix
    ):
        raise ValueError("An identifier prefix must use lowercase letters, digits and underscores.")
    return f"{prefix}_{uuid4()}"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def canonical_json(value: Any) -> str:
    """Canonical JSON for persistence and idempotency, rejecting NaN/Infinity."""
    try:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        encoded.encode("utf-8")
        return encoded
    except (ValueError, TypeError, OverflowError, UnicodeEncodeError) as exc:
        raise ReviewError("invalid_input", "Input must be finite, UTF-8 JSON data.") from exc


@lru_cache(maxsize=1)
def schema() -> dict:
    source = files("technical_review.contracts").joinpath("domain-v1.schema.json")
    return json.loads(source.read_text(encoding="utf-8"))


@lru_cache(maxsize=64)
def _validator(kind: str) -> Draft202012Validator:
    if kind not in schema()["$defs"]:
        raise ReviewError("unsupported_schema", f"Unknown domain kind: {kind}.")
    document = {
        "$schema": schema()["$schema"],
        "$defs": schema()["$defs"],
        "$ref": f"#/$defs/{kind}",
    }
    return Draft202012Validator(document, format_checker=FormatChecker())


def validate(kind: str, payload: Any) -> Any:
    """Validate a complete read object and return it, without changing it."""
    canonical_json(payload)
    errors = sorted(_validator(kind).iter_errors(payload), key=lambda error: str(list(error.path)))
    if errors:
        fields = ["/" + "/".join(str(part) for part in error.absolute_path) for error in errors[:20]]
        raise ReviewError(
            "invalid_input", f"Invalid {kind}: {errors[0].message}", fields,
            suggested_action="Use the published schema for this object and omit server-owned fields from submissions.",
        )
    if isinstance(payload, dict):
        _validate_local_invariants(kind, payload)
    return payload


def content_payload(kind: str, payload: dict) -> dict:
    """Copy semantic content without server-derived read fields."""
    return {key: deepcopy(value) for key, value in payload.items() if key not in PROJECTION_FIELDS.get(kind, ())}


def read_payload(kind: str, content: dict, projection: dict | None = None, event_seq: int = 0) -> dict:
    """Build a schema-valid read projection at an explicitly selected cutoff."""
    result = deepcopy(content)
    if kind in DEFAULT_PROJECTIONS:
        result.update(deepcopy(DEFAULT_PROJECTIONS[kind]))
        if projection:
            unexpected = set(projection) - PROJECTION_FIELDS[kind]
            if unexpected:
                raise ReviewError("invalid_input", "A projection cannot change immutable content.", sorted(unexpected))
            result.update(deepcopy(projection))
        result["projection_event_seq"] = event_seq
    validate(kind, result)
    return result


def validate_submission(kind: str, payload: dict, *, authority: str = "host") -> dict:
    """Validate submitted content. Only trusted application code may use core authority.

    Public adapters must never obtain ``authority`` from user-supplied JSON.
    The caller stamps identity/revision fields; projection defaults are inserted
    only in the returned read shape, not accepted from the host.
    """
    if authority not in {"host", "core"}:
        raise ReviewError("access_denied", "Unrecognized write authority.")
    if not isinstance(payload, dict):
        raise ReviewError("invalid_input", "A domain submission must be an object.")
    if authority == "host":
        if kind in CORE_ONLY_KINDS:
            raise ReviewError("access_denied", f"{kind} is a core-owned observation or read object.")
        forbidden = set(payload) & PROJECTION_FIELDS.get(kind, frozenset())
        if forbidden:
            raise ReviewError("access_denied", "Server-derived fields cannot be submitted.", sorted(forbidden))
        if payload.get("provenance") == "core_observed":
            raise ReviewError("access_denied", "Host imports cannot claim core-observed provenance.", ["provenance"])
    result = read_payload(kind, content_payload(kind, payload),
                          {key: value for key, value in payload.items() if key in PROJECTION_FIELDS.get(kind, ())}
                          if authority == "core" else None)
    if authority == "host" and kind == "Assumption" and result["status"] == "confirmed" and not result.get("confirmation_evidence"):
        raise ReviewError(
            "confirmation_evidence_required", "New confirmed assumptions require an explicit user, document, research or experiment confirmation record.",
            ["confirmation_evidence"],
            suggested_action="Keep the assumption proposed, or record the confirmation statement and readable source references.",
        )
    if authority == "host" and kind == "Requirement" and result["origin"] == "host_assumption" and result["value_status"] == "confirmed":
        raise ReviewError("unconfirmed_assumption", "A host assumption cannot declare a confirmed requirement value.",
                          ["value_status"], suggested_action="Preserve assumed/missing status until user or document confirmation is recorded.")
    return result


def iter_refs(value: Any, path: tuple[str | int, ...] = ()) -> Iterator[tuple[tuple, dict]]:
    """Visit exact EntityRef shapes, including nested choices, anchors and basis."""
    if isinstance(value, dict):
        if set(value) == {"id", "entity_revision"}:
            validate("EntityRef", value)
            yield path, dict(value)
        else:
            for key, item in value.items():
                yield from iter_refs(item, (*path, key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from iter_refs(item, (*path, index))


def extract_refs(payload: Any) -> list[dict]:
    """Return unique content references in stable first-use order."""
    result, seen = [], set()
    for _, ref in iter_refs(payload):
        key = (ref["id"], ref["entity_revision"])
        if key not in seen:
            result.append(ref)
            seen.add(key)
    return result


def _validate_local_invariants(kind: str, data: dict) -> None:
    if kind == "SourceAnchor":
        start, end = data.get("start"), data.get("end")
        if (start is None) != (end is None) or (start is not None and end <= start):
            raise ReviewError("invalid_anchor", "An anchor must have a nonempty range, or both bounds must be null.")
    if kind == "Claim":
        for anchor in data["source_anchors"]:
            _validate_local_invariants("SourceAnchor", anchor)
        if not (data["source_anchors"] or data["experiment_run_refs"]):
            if data.get("trap") is not None:
                raise ReviewError("invalid_input", "A trap needs source or experiment evidence.", ["trap"])
            if data["evidence_status"] in {"supported", "contradicted"}:
                raise ReviewError("invalid_input", "A supported or contradicted claim needs source or experiment evidence.")
    if kind == "Decision":
        actions = data["next_actions"]
        action_ids = [action["id"] for action in actions]
        if len(action_ids) != len(set(action_ids)):
            raise ReviewError("invalid_input", "Next action identifiers must be unique.")
        allowed, gated = set(data["allowed_next_actions"]), set(data["gated_actions"])
        if allowed & gated:
            raise ReviewError("invalid_input", "An action cannot be both allowed and gated.")
        if (allowed | gated) - set(action_ids):
            raise ReviewError("missing_reference", "Allowed and gated actions must name a declared next action.")
        gate_ids = set()
        covered = set()
        for gate in data["gate_conditions"]:
            if gate["id"] in gate_ids:
                raise ReviewError("invalid_input", "Gate identifiers must be unique.")
            gate_ids.add(gate["id"])
            if gate["verification_action_id"] not in action_ids or set(gate["blocked_action_ids"]) - gated:
                raise ReviewError("missing_reference", "Each gate must name a declared verification action and gated actions.")
            covered.update(gate["blocked_action_ids"])
        if gated - covered:
            raise ReviewError("invalid_input", "Every gated action needs a verification gate.")
        for issue in data["unresolved_issues"]:
            if issue["next_action_id"] not in action_ids:
                raise ReviewError("missing_reference", "An unresolved issue must name a declared next action.")
        graph = {action["id"]: action["depends_on"] for action in actions}
        check_acyclic(graph)
    if kind == "SolutionPlan":
        capabilities = [choice["capability_ref"]["id"] for choice in data["choices"]]
        if len(capabilities) != len(set(capabilities)):
            raise ReviewError("invalid_input", "A solution must choose one strategy per capability.")
        for edge in data["interfaces"]:
            if {edge["from_capability_ref"]["id"], edge["to_capability_ref"]["id"]} - set(capabilities):
                raise ReviewError("missing_reference", "A solution interface must connect selected capabilities.")


def check_acyclic(graph: dict[str, list[str]]) -> None:
    """Reject missing nodes and cycles in an explicit dependency graph."""
    visiting, visited = set(), set()

    def visit(node: str) -> None:
        if node in visiting:
            raise ReviewError("invalid_input", "Dependency graph contains a cycle.")
        if node in visited:
            return
        if node not in graph:
            raise ReviewError("missing_reference", f"Dependency does not exist: {node}.")
        visiting.add(node)
        for dependency in graph[node]:
            visit(dependency)
        visiting.remove(node)
        visited.add(node)

    for item in graph:
        visit(item)
