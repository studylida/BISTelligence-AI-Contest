"""Durable experiment jobs; only the isolated runner produces observations."""
from __future__ import annotations

import threading

from technical_review.domain import ReviewError, generate_id, utc_now, validate_submission
from technical_review.experiments import DockerRunner
from technical_review.application.checks import check_current, ref
from technical_review.application.common import Outcome, warning
from technical_review.application.job_owners import current_owner_identity, is_current_owner, observe_owner


ACTIVE = {"queued", "running", "cancel_requested"}


def runner_for(engine):
    return getattr(engine, "runner", None) or DockerRunner()


def prepare(engine, args):
    value = args["spec"]
    expected = value.get("entity_revision", 1) - 1 or None
    spec = engine.stamp(args["case_id"], "ExperimentSpec", value, expected)
    validate_submission("ExperimentSpec", spec)
    with engine.store.transaction(args["case_id"]) as tx:
        for artifact_id in [*spec["data_artifact_ids"], *spec["execution_artifact_ids"]]:
            tx.assert_artifact_in_case(artifact_id)
    # The runner only inspects local immutable artifacts and availability here.
    state = runner_for(engine).prepare(spec, engine.store)
    def apply(tx):
        for artifact_id in [*spec["data_artifact_ids"], *spec["execution_artifact_ids"]]:
            tx.assert_artifact_in_case(artifact_id)
        stored = tx.put_entity("ExperimentSpec", spec, expected_entity_revision=expected)
        stored = tx.set_projection(ref(stored), {"resource_status": "ready" if state["ready"] else state.get("resource_status", "waiting_resource"),
                                                "resource_reason": state["reason"]})
        tx.append_event("experiment_prepared", {"spec_ref": ref(stored), "ready": state["ready"], "reason": state["reason"]})
        return Outcome({"spec": stored, "resource": state, "executed": False},
                       status="ok" if state["ready"] else "partial",
                       warnings=[] if state["ready"] else [warning("experiment_unavailable", state["reason"], [stored["id"]])])
    return engine.mutate("tr_experiment_prepare", args, apply)


def start(engine, args):
    spec_for_probe = engine.store.get_entity(args["case_id"], args["spec_ref"], kind="ExperimentSpec")
    probe = runner_for(engine).prepare(spec_for_probe, engine.store)
    def apply(tx):
        spec = check_current(tx, args["spec_ref"], kind="ExperimentSpec")
        reviews = [tx.get_entity(r, kind="Review") for r in spec["design_review_refs"]]
        current_reviews = [r for r in reviews if r["reviewed_input_revision"] == tx.case["input_revision"]]
        if not current_reviews or current_reviews[-1]["outcome"] != "accept":
            raise ReviewError("experiment_review_required", "Review this exact experiment design against current input before execution.")
        for artifact_id in [*spec["data_artifact_ids"], *spec["execution_artifact_ids"]]:
            tx.assert_artifact_in_case(artifact_id)
        jobs = tx.list_jobs()
        if any(job.get("status") in ACTIVE for job in jobs):
            raise ReviewError("experiment_busy", "Only one experiment per case may run at once.", retryable=True)
        if len(jobs) >= tx.case["policy"].get("max_experiments", 4):
            raise ReviewError("budget_exhausted", "The case experiment budget is exhausted.")
        retry_of = None
        if args["retry_of"]:
            previous = tx.get_job(args["retry_of"])
            if previous.get("status") in ACTIVE:
                raise ReviewError("experiment_busy", "A retry cannot overlap its previous attempt.")
            retry_of = previous.get("run_ref")
        if not probe["ready"]:
            tx.set_projection(args["spec_ref"], {"resource_status": probe.get("resource_status", "waiting_resource"), "resource_reason": probe["reason"]})
            return Outcome({"executed": False, "resource": probe}, status="partial",
                           warnings=[warning("experiment_unavailable", probe["reason"])])
        job_id = generate_id("job")
        job = {"job_id": job_id, "case_id": args["case_id"], "spec_ref": args["spec_ref"], "status": "queued",
               "origin_input_revision": tx.case["input_revision"], **current_owner_identity(),
               "queued_at": utc_now(), "started_at": None, "ended_at": None, "run_ref": None,
               "attempt": sum(x["spec_ref"] == args["spec_ref"] for x in jobs) + 1, "retry_of": retry_of}
        tx.put_job(job_id, job)
        tx.update_case(active_job_ids=[job_id])
        return Outcome({"job": job, "executed": False}, status="accepted")
    result = engine.mutate("tr_experiment_start", args, apply)
    job = result.data.get("job")
    if job and is_current_owner(job) and engine.store.get_job(args["case_id"], job["job_id"])["status"] == "queued":
        with engine.jobs_lock:
            if job["job_id"] not in engine.jobs:
                cancel = threading.Event()
                thread = threading.Thread(target=_execute, args=(engine, job, cancel), daemon=True, name="tech-review-experiment")
                engine.jobs[job["job_id"]] = (cancel, thread)
                thread.start()
    return result


def _execute(engine, job, cancel):
    try:
        with engine.store.transaction(job["case_id"]) as tx:
            live = tx.get_job(job["job_id"])
            if live["status"] not in {"queued", "cancel_requested"}:
                return
            if live["status"] == "cancel_requested":
                cancel.set()
            spec = tx.get_entity(job["spec_ref"], kind="ExperimentSpec")
            live.update(status="running", started_at=utc_now())
            tx.put_job(job["job_id"], live)
        class PersistedCancellation:
            def is_set(self):
                return cancel.is_set() or engine.store.get_job(job["case_id"], job["job_id"])["status"] == "cancel_requested"
        outcome = runner_for(engine).run(job["job_id"], spec, engine.store, PersistedCancellation())
        with engine.store.transaction(job["case_id"]) as tx:
            log = tx.put_blob(outcome.log_bytes)
            measurements = [{**m, "raw_artifact_ids": [log["artifact_id"]]} for m in outcome.measurements]
            run = {"id": generate_id("run"), "entity_revision": 1, "case_id": job["case_id"], "spec_ref": job["spec_ref"],
                   "origin_input_revision": job["origin_input_revision"], "job_id": job["job_id"], "attempt": job["attempt"],
                   "retry_of": job["retry_of"], "provenance": "core_observed", "execution_status": outcome.execution_status,
                   "criteria_outcome": outcome.criteria_outcome, "started_at": outcome.started_at, "ended_at": outcome.ended_at,
                   "environment_fingerprint": outcome.environment_fingerprint,
                   "input_artifact_ids": list(dict.fromkeys([*spec["data_artifact_ids"], *spec["execution_artifact_ids"]])),
                   "log_artifact_ids": [log["artifact_id"]], "measurements": measurements,
                   "comparable": False,
                   "comparison_limitations": [*outcome.limitations, "Comparability and measurement meaning require review of the experiment conditions."]}
            stored = tx.put_entity("ExperimentRun", run, authority="core")
            live = tx.get_job(job["job_id"])
            live.update(status=outcome.execution_status, ended_at=outcome.ended_at, run_ref=ref(stored))
            tx.put_job(job["job_id"], live)
            tx.update_case(active_job_ids=[x for x in tx.case["active_job_ids"] if x != job["job_id"]])
            engine.material_changed(tx, [ref(stored)])
    except Exception as exc:
        # No completed run is synthesized when execution/persistence outcome is uncertain.
        with engine.store.transaction(job["case_id"]) as tx:
            live = tx.get_job(job["job_id"])
            live.update(status="outcome_unknown", ended_at=utc_now(), error_code=type(exc).__name__)
            tx.put_job(job["job_id"], live)
            tx.update_case(active_job_ids=[x for x in tx.case["active_job_ids"] if x != job["job_id"]])
    finally:
        with engine.jobs_lock:
            engine.jobs.pop(job["job_id"], None)


def get_job(engine, args):
    reconcile(engine, args["case_id"])
    job = engine.store.get_job(args["case_id"], args["job_id"])
    run = engine.store.get_entity(args["case_id"], job["run_ref"], kind="ExperimentRun") if job.get("run_ref") else None
    return Outcome({"job": job, "run": run})


def cancel_job(engine, args):
    def apply(tx):
        job = tx.get_job(args["job_id"])
        if job["status"] in ACTIVE:
            job["status"] = "cancel_requested"
            tx.put_job(args["job_id"], job)
        return {"job": job}
    result = engine.mutate("tr_job_cancel", args, apply)
    with engine.jobs_lock:
        if args["job_id"] in engine.jobs:
            engine.jobs[args["job_id"]][0].set()
    return result


def reconcile(engine, case_id):
    lost = []
    with engine.store.transaction(case_id) as tx:
        for job in tx.list_jobs():
            if job.get("status") not in ACTIVE:
                continue
            observation = observe_owner(job)
            owner_observation = {"state": observation.state, "reason": observation.reason}
            changed_observation = job.get("owner_observation") != owner_observation
            job["owner_observation"] = owner_observation
            if observation.state == "gone":
                job.update(status="outcome_unknown", ended_at=utc_now(),
                           recovery_reason="The owning core process ended without a final observation; no result was inferred or rerun.")
                tx.put_job(job["job_id"], job)
                lost.append(job["job_id"])
            elif changed_observation:
                tx.put_job(job["job_id"], job)
        active = [j["job_id"] for j in tx.list_jobs() if j.get("status") in ACTIVE]
        if active != tx.case["active_job_ids"]:
            tx.update_case(active_job_ids=active)
    for job_id in lost:
        recovery = runner_for(engine).reconcile(job_id, remove=True)
        with engine.store.transaction(case_id) as tx:
            job = tx.get_job(job_id)
            job["container_recovery"] = recovery
            tx.put_job(job_id, job)
