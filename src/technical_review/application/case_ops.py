"""Cases, planning, resumption and host work requests."""
from __future__ import annotations

import base64
import hashlib
import json
import shutil
from datetime import datetime, timezone
from uuid import UUID

from technical_review import __version__
from technical_review.domain import ReviewError, schema, utc_now, validate_submission
from technical_review.application.checks import check_current, ref
from technical_review.application.common import Outcome, mark_relevant_reviews_pending, policy_value, semantic_arguments, warning


def runtime(engine, args):
    from technical_review.experiments import DockerRunner
    from technical_review.interfaces.schemas import available_domain_kinds, describe_domain_schema
    requested_schemas = {kind: describe_domain_schema(kind) for kind in args.get("domain_schemas", [])}
    docker = DockerRunner().probe()
    capabilities = [
        {"capability": "local_core", "availability": "available", "evidence": "core_probe", "checked_at": utc_now(),
         "reason": "The local ledger is open.", "limitations": []},
        {"capability": "isolated_experiments", "availability": "available" if docker["available"] else "unavailable",
         "evidence": "core_probe", "checked_at": utc_now(), "reason": docker["reason"],
         "limitations": ["Available Docker does not establish that a required pinned image or data is present."]},
        {"capability": "public_catalogs", "availability": "unverified", "evidence": "configured", "checked_at": None,
         "reason": "GitHub repository metadata, Crossref and arXiv adapters are configured; network access is not assumed.",
         "limitations": ["No unauthenticated global GitHub code search; provider limits and access failures are reported."]},
    ]
    for name, declared in args["host_capabilities"].items():
        capabilities.append({"capability": name, "availability": "unverified", "evidence": "host_declared",
                             "checked_at": None, "reason": f"Host declared: {str(declared)[:1000]}",
                             "limitations": ["The core has not verified this host capability."]})
    warnings = []
    if args["probe_network"]:
        from technical_review.research import ResearchError, SourceService
        try:
            SourceService().acquire("https://api.github.com/rate_limit")
            capabilities[2].update(availability="degraded", evidence="core_probe", checked_at=utc_now(),
                                   reason="GitHub endpoint reachable; other providers remain unverified.")
        except ResearchError as exc:
            capabilities[2].update(availability="unavailable", evidence="core_probe", checked_at=utc_now(), reason=exc.message)
            warnings.append(warning(exc.code, exc.message))
    return Outcome({"version": __version__, "contract_version": "1.0", "capabilities": capabilities,
                    "host_executables": {name: bool(shutil.which(name)) for name in ["codex", "claude", "antigravity"]},
                    "model_inference": "host_only", "input_roots": [str(p) for p in engine.input_roots],
                    "export_root": str(engine.export_root), "available_domain_kinds": available_domain_kinds(),
                    "domain_schemas": requested_schemas}, warnings=warnings)


def create(engine, args):
    # Stable retry identity; this identifier is not an authorization secret.
    case_id = "case_" + str(UUID(bytes=hashlib.sha256(("case:" + args["idempotency_key"]).encode()).digest()[:16], version=4))
    initial = []
    for kind, key in [("Requirement", "requirements"), ("Assumption", "assumptions")]:
        for item in args[key]:
            payload = engine.stamp(case_id, kind, item)
            validate_submission(kind, payload)
            initial.append({"kind": kind, "payload": payload})
    case = engine.store.create_case(args["idea"], goal=args["goal"], policy=policy_value(args["policy"]),
                                    research_mode=args["research_mode"], case_id=case_id,
                                    idempotency_key=args["idempotency_key"], initial_entities=initial,
                                    creation_payload=semantic_arguments(args))
    return Outcome({"case": case, "entities": engine.store.list_entities(case_id, as_of_event_seq=case["event_seq"]),
                    "next": "Interpret the goal, state material assumptions and submit decision-relevant research tasks."})


def get(engine, args):
    case = engine.store.get_case(args["case_id"])
    available = set(schema()["$defs"])
    if set(args["sections"]) - available:
        raise ReviewError("invalid_section", "Sections must name domain artifact kinds.", ["sections"])
    offset = 0
    if args["cursor"]:
        try:
            if len(args["cursor"]) > 2048:
                raise ValueError
            cursor = json.loads(base64.urlsafe_b64decode(args["cursor"]))
            if cursor["case_id"] != args["case_id"] or cursor["sections"] != args["sections"]:
                raise ValueError
            if cursor["event_seq"] != case["event_seq"]:
                raise ReviewError("stale_cursor", "The case changed while reading pages; restart the read.")
            offset = cursor["offset"]
            if type(offset) is not int or offset < 0:
                raise ValueError
        except (ValueError, KeyError, TypeError):
            raise ReviewError("invalid_cursor", "The case cursor is invalid.") from None
    rows = engine.store.list_entities(args["case_id"], as_of_event_seq=case["event_seq"])
    if args["sections"]:
        rows = [r for r in rows if r["kind"] in args["sections"]]
    end = offset + args["limit"]
    cursor = None
    if end < len(rows):
        cursor = base64.urlsafe_b64encode(json.dumps({"case_id": args["case_id"], "event_seq": case["event_seq"],
                                                    "sections": args["sections"], "offset": end}).encode()).decode()
    return Outcome({"case": case, "entities": rows[offset:end], "next_cursor": cursor, "total_entities": len(rows)})


def update(engine, args):
    def apply(tx):
        affected, changes = [], {}
        for change in args["changes"]:
            kind, op = change["kind"], change["op"]
            if kind in {"goal", "policy"}:
                if op == "remove":
                    raise ReviewError("invalid_change", "Goal and policy cannot be removed; provide replacement values.")
                if kind == "goal" and (not isinstance(change["value"], str) or not change["value"].strip()):
                    raise ReviewError("invalid_change", "A goal must be a nonempty string.")
                changes[kind] = policy_value(change["value"]) if kind == "policy" else change["value"]
                continue
            expected = change["expected_entity_revision"]
            if op == "remove":
                old = {"id": change["id"], "entity_revision": expected}
                check_current(tx, old, kind=kind)
                affected += tx.dependents(old, transitive=True)
                tx.remove_entity(old)
            else:
                payload = dict(change["value"])
                if op == "replace":
                    old = {"id": change["id"], "entity_revision": expected}
                    check_current(tx, old, kind=kind)
                    affected += tx.dependents(old, transitive=True)
                    if payload.get("id", change["id"]) != change["id"]:
                        raise ReviewError("invalid_change", "Replacement identity differs from the target.")
                    payload["id"] = change["id"]
                payload = engine.stamp(args["case_id"], kind, payload, expected)
                stored = tx.put_entity(kind, payload, expected_entity_revision=expected)
                affected.append(ref(stored))
        tx.bump_input(changes)
        affected += mark_relevant_reviews_pending(tx)
        # Keep active current references. Removed objects remain in history, not actionable tasks.
        current = {row["payload"]["id"]: ref(row["payload"]) for row in tx.list_entities()}
        affected = list({r["id"]: current[r["id"]] for r in affected if r["id"] in current}.values())
        engine.material_changed(tx, affected, input_changed=True)
        return {"case": tx.case, "affected_refs": affected,
                "required_host_work": "Check the full solution for change impact, including dependencies that were not explicitly linked."}
    return engine.mutate("tr_case_update", args, apply)


def plan(engine, args):
    def apply(tx):
        tasks = [engine.stamp(args["case_id"], "PlanTask", payload) for payload in args["tasks"]]
        stored = tx.put_entities([{"kind": "PlanTask", "payload": p} for p in tasks]) if tasks else []
        for task in stored:
            tx.set_projection(ref(task), {"state": "waiting_host"})
        completed = []
        for completion in args["completions"]:
            task = check_current(tx, completion["task_ref"], kind="PlanTask")
            for result in completion["result_refs"]:
                tx.get_entity(result)
            if completion["state"] == "done" and not completion["result_refs"]:
                raise ReviewError("task_result_required", "A completed research task must link to its result or recorded limitation.")
            if completion["state"] == "done":
                for dependency in task["depends_on"]:
                    if tx.get_entity(dependency, kind="PlanTask")["state"] != "done":
                        raise ReviewError("task_dependency", "A task dependency is not completed.")
            tx.append_event("task_completion_submitted", completion)
            completed.append(tx.set_projection(completion["task_ref"], {"state": completion["state"], "result_refs": completion["result_refs"]}))
        tx.update_case(phase="planning", run_status="waiting_host")
        return {"tasks": [tx.get_entity(ref(x)) for x in stored], "completed": completed}
    return engine.mutate("tr_plan_submit", args, apply)


def work_next(engine, args):
    case = engine.store.get_case(args["case_id"])
    rows = engine.store.list_entities(args["case_id"], as_of_event_seq=case["event_seq"])
    requests = []
    if case.get("change_review_required"):
        requests.append({"kind": "change_impact", "instruction": "Review the whole solution and current requirements, including unlinked interactions; submit a current-input change_impact review."})
    tasks = {r["payload"]["id"]: r["payload"] for r in rows if r["kind"] == "PlanTask"}
    for task in tasks.values():
        if task["state"] in {"planned", "ready", "waiting_host"} and all(tasks.get(r["id"], {}).get("state") == "done" for r in task["depends_on"]):
            requests.append({"kind": "research", "task_ref": ref(task), "question": task["decision_question"],
                             "needed_evidence": task["needed_evidence"], "termination_condition": task["termination_condition"]})
    for row in rows:
        if row["kind"] in {"Claim", "RequirementAssessment"} and row["payload"]["interpretation_review"] != "reviewed":
            requests.append({"kind": "semantic_review", "target_ref": ref(row["payload"]),
                             "instruction": "Check source meaning, version, conditions, contradictory evidence and whether the claim supports the assessment."})
    if case["decision_ref"] and case["preparation_status"] != "ready":
        requests.append({"kind": "decision_review", "target_ref": case["decision_ref"], "instruction": "Review the current solution and counterevidence; update stale content before approving."})
    if not requests and not case["decision_ref"]:
        requests.append({"kind": "plan_or_decide", "instruction": "Submit a decision-relevant investigation plan or an evidenced decision; do not invent unavailable evidence."})
    elapsed = max(0, int((datetime.now(timezone.utc) - datetime.fromisoformat(case["created_at"])).total_seconds()))
    budget = {"elapsed_wall_seconds": elapsed, "soft_budget_seconds": case["policy"]["soft_budget_seconds"],
              "exceeded": elapsed >= case["policy"]["soft_budget_seconds"],
              "effect": "advisory_only", "clock_basis": "Elapsed since case creation, including idle time."}
    warnings = [warning("soft_budget_exceeded", "The advisory elapsed-time budget was reached. Prioritize remaining decision-critical work or state the bounded investigation limits.")] if budget["exceeded"] else []
    return Outcome({"case": case, "host_work": requests, "active_jobs": engine.store.list_jobs(args["case_id"]),
                    "budget": budget, "core_will_call_host_model": False}, warnings=warnings)


def resume(engine, args):
    from technical_review.application.experiment_ops import reconcile
    reconcile(engine, args["case_id"])
    result = work_next(engine, args)
    result.data["resume_policy"] = "Stored observations are retained. No inference or experiment is automatically restarted."
    return result
