"""Selective domain-schema discovery, derived from the authoritative contract.

These documents guide host payload construction. Actual submissions still pass
through the operation models, core stamping and domain/application validation.
"""
from __future__ import annotations

from copy import deepcopy

from technical_review.domain import ReviewError, schema
from technical_review.domain.contracts import CORE_ONLY_KINDS, PROJECTION_FIELDS


# Only these top-level payloads reach EngineContext.stamp through public writes.
# Nested EntityRef/NextAction/etc. identifiers must remain required.
HOST_STAMPED_KINDS = frozenset({
    "Requirement", "Assumption", "Capability", "CandidateVersion", "PlanTask",
    "Discovery", "Claim", "RequirementAssessment", "SolutionPlan",
    "ExperimentSpec", "Decision", "Review",
})


def available_domain_kinds() -> list[str]:
    """List artifact kinds, excluding reusable schema components such as Id."""
    return [entry["properties"]["kind"]["const"] for entry in schema()["oneOf"]]


def describe_domain_schema(kind: str) -> dict:
    """Return one host submission or explicitly core-owned read schema."""
    if kind not in available_domain_kinds():
        raise ReviewError(
            "unsupported_schema", f"Unknown domain artifact kind: {kind}.", ["domain_schemas"],
            suggested_action="Call tr_runtime without domain_schemas to list available_domain_kinds.",
        )
    contract = schema()
    document = deepcopy(contract["$defs"][kind])
    properties = document.get("properties", {})
    host_submittable = kind in HOST_STAMPED_KINDS and kind not in CORE_ONLY_KINDS
    read_only = sorted({name for name, spec in properties.items() if spec.get("readOnly")}
                       | set(PROJECTION_FIELDS.get(kind, ())))
    stamped = [name for name in ("id", "case_id", "entity_revision")
               if host_submittable and name in properties]
    notes = ["The engine validates submitted payloads against the authoritative domain contract and application rules; "
             "schema validity does not establish evidence support or factual approval."]
    if host_submittable:
        for name in read_only:
            properties.pop(name, None)
        document["required"] = [name for name in document.get("required", [])
                                if name not in {*read_only, *stamped}]
        notes.append("Omit the listed read_only_fields from submissions; the core supplies them in read results.")
        notes.append("Top-level id and entity_revision may be omitted for new artifacts; the core supplies them. "
                     "case_id is taken from the operation and must match if supplied. "
                     "For updates, follow the operation's identity and revision requirements. "
                     "Nested references and action identifiers are not stamped.")
        if kind == "Discovery":
            properties["provenance"]["enum"] = [value for value in properties["provenance"]["enum"]
                                                  if value != "core_observed"]
            notes.append("Host discovery imports cannot claim core_observed provenance.")
    else:
        read_only = sorted(properties)
        notes.append("This is a core-owned read object. Hosts cannot submit it as a domain artifact; "
                     "its required fields describe a complete core result.")

    definitions = {}

    def include_refs(node):
        if isinstance(node, dict):
            reference = node.get("$ref", "")
            if reference.startswith("#/$defs/"):
                name = reference.removeprefix("#/$defs/").split("/", 1)[0]
                if name not in definitions:
                    definitions[name] = deepcopy(contract["$defs"][name])
                    include_refs(definitions[name])
            for child in node.values():
                include_refs(child)
        elif isinstance(node, list):
            for child in node:
                include_refs(child)

    include_refs(document)
    document["$schema"] = contract["$schema"]
    document["title"] = f"{kind} {'host submission' if host_submittable else 'core read object'}"
    if definitions:
        document["$defs"] = definitions
    return {"contract_version": "1.0", "kind": kind,
            "schema_kind": "host_submission" if host_submittable else "core_read",
            "host_submittable": host_submittable, "read_only_fields": read_only,
            "core_stamped_fields": stamped, "notes": notes, "schema": document}
