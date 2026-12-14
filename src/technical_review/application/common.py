"""Application context shared by all public operation adapters."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Lock

from technical_review.domain import ReviewError, generate_id
from technical_review.storage import Store
from technical_review.application.checks import ref


DEFAULT_POLICY = {
    "max_search_requests": 40,
    "max_source_requests": 160,
    "max_experiments": 4,
    "max_case_bytes": 512 * 1024 * 1024,
    "soft_budget_seconds": 1800,
    "query_mappings": {},
    "sensitive_terms": [],
}


@dataclass
class Outcome:
    data: dict
    status: str = "ok"
    warnings: list[dict] = field(default_factory=list)


def warning(code: str, message: str, affected_ids: list[str] | None = None) -> dict:
    return {"code": code, "message": message, "affected_ids": affected_ids or []}


def semantic_arguments(arguments: dict) -> dict:
    # Preserve existing idempotency hashes when the optional revision is absent.
    return {k: v for k, v in arguments.items() if k not in {"request_id", "contract_version"}
            and not (k == "expected_input_revision" and v is None)}


def replay(saved: dict) -> Outcome:
    if "_error" in saved:
        raise ReviewError(**saved["_error"])
    return Outcome(**saved)


def policy_value(policy: dict) -> dict:
    unknown = set(policy) - DEFAULT_POLICY.keys()
    if unknown:
        raise ReviewError("invalid_policy", "Unknown case policy fields.", sorted(unknown))
    value = deepcopy(DEFAULT_POLICY)
    value.update(policy)
    for name in ["max_search_requests", "max_source_requests", "max_experiments", "max_case_bytes", "soft_budget_seconds"]:
        if type(value[name]) is not int or value[name] < 1:
            raise ReviewError("invalid_policy", "Resource budgets must be positive integers.", [name])
    if not isinstance(value["query_mappings"], dict) or any(not isinstance(k, str) or not k or not isinstance(v, str) or not v for k, v in value["query_mappings"].items()):
        raise ReviewError("invalid_policy", "Query mappings must contain nonempty string pairs.")
    if not isinstance(value["sensitive_terms"], list) or any(not isinstance(t, str) or not t for t in value["sensitive_terms"]):
        raise ReviewError("invalid_policy", "Sensitive terms must be nonempty strings.")
    return value


class EngineContext:
    def __init__(self, root: Path, export_root: Path | None = None, input_roots: list[Path] | None = None):
        self.store = Store(root)
        self.root = self.store.root
        self.export_root = Path(export_root or self.root / "reports").expanduser().absolute()
        self.input_roots = [Path(p).expanduser().resolve() for p in input_roots or []]
        self.jobs: dict[str, tuple[Event, object]] = {}
        self.jobs_lock = Lock()

    def stamp(self, case_id: str, kind: str, payload: dict, expected: int | None = None) -> dict:
        value = deepcopy(payload)
        if "case_id" in value and value["case_id"] != case_id:
            raise ReviewError("case_mismatch", "Objects must belong to the requested case.", ["case_id"])
        value.setdefault("id", generate_id(kind.lower()))
        value.setdefault("entity_revision", expected + 1 if expected is not None else 1)
        value["case_id"] = case_id
        return value

    def mutate(self, operation: str, arguments: dict, handler) -> Outcome:
        semantic = semantic_arguments(arguments)
        with self.store.transaction(arguments["case_id"]) as tx:
            previous = tx.idempotency_get(operation, arguments["idempotency_key"], semantic)
            if previous is not None:
                return replay(previous)
            expected = arguments.get("expected_input_revision")
            current = tx.case["input_revision"]
            if expected is not None and current != expected:
                raise ReviewError("revision_conflict", f"The case is at input revision {current}.",
                                  ["expected_input_revision"],
                                  details={"revision": {"current_input_revision": current, "expected_input_revision": expected}})
            result = handler(tx)
            if not isinstance(result, Outcome):
                result = Outcome(result)
            tx.idempotency_put(operation, arguments["idempotency_key"], semantic,
                               {"data": result.data, "status": result.status, "warnings": result.warnings})
            return result

    def material_changed(self, tx, references: list[dict], *, input_changed: bool = False) -> None:
        pending = { (x["id"], x["entity_revision"]): x for x in tx.case["pending_review_refs"] }
        pending.update({(x["id"], x["entity_revision"]): x for x in references})
        if tx.case["decision_ref"]:
            tx.set_projection(tx.case["decision_ref"], {"preparation_status": "stale" if input_changed else "review_required"})
        tx.update_case(last_material_event_seq=tx.case["event_seq"],
                       preparation_status="stale" if input_changed else "review_required",
                       pending_review_refs=list(pending.values()),
                       change_review_required=tx.case.get("change_review_required", False) or input_changed,
                       run_status="active")

    def record_failure(self, case_id: str, operation: str, error: ReviewError) -> None:
        with self.store.transaction(case_id) as tx:
            tx.append_event("operation_failed", {"operation": operation, "code": error.code, "retryable": error.retryable})

    def close(self) -> None:
        with self.jobs_lock:
            jobs = list(self.jobs.values())
        for cancel, _ in jobs:
            cancel.set()
        for _, thread in jobs:
            thread.join(timeout=5)
        self.store.close()


def mark_relevant_reviews_pending(tx) -> list[dict]:
    affected = []
    for row in tx.list_entities():
        if row["kind"] in {"Claim", "RequirementAssessment"}:
            tx.set_projection(ref(row["payload"]), {"interpretation_review": "pending"})
            affected.append(ref(row["payload"]))
    return affected
