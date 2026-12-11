"""Portable worker identity checks; fake inspection is not Windows execution.

The replay regression uses a second real Python process and the real ledger.
Its runner is explicitly fake: no Docker container or model is executed.
"""
import json
import os
import subprocess
import sys

import psutil
import pytest

from technical_review.application import experiment_ops, job_owners
from technical_review.application.service import ReviewEngine
from technical_review.domain import ReviewError, generate_id


class ProcessObservation:
    def __init__(self, created=100.25, running=True, status=psutil.STATUS_RUNNING):
        self.created, self.running, self.state = created, running, status

    def create_time(self):
        return self.created

    def is_running(self):
        return self.running

    def status(self):
        return self.state


@pytest.mark.parametrize("created,running,status,expected", [
    (100.25, True, psutil.STATUS_RUNNING, "alive"),
    (200.25, True, psutil.STATUS_RUNNING, "unknown"),
    (100.25, False, psutil.STATUS_RUNNING, "gone"),
    (100.25, True, psutil.STATUS_ZOMBIE, "gone"),
    (100.25, True, psutil.STATUS_DEAD, "gone"),
])
def test_owner_observation_distinguishes_live_reused_exited_and_defunct_processes(monkeypatch, created, running, status, expected):
    monkeypatch.setattr(job_owners.psutil, "Process", lambda _: ProcessObservation(created, running, status))
    def no_signals(*_):
        pytest.fail("Owner inspection must never call os.kill.")
    monkeypatch.setattr(os, "kill", no_signals)
    result = job_owners.observe_owner({"owner_pid": 123, "owner_create_time": 100.25})
    assert result.state == expected
    assert result.reason


@pytest.mark.parametrize("failure,expected", [
    (psutil.AccessDenied(123), "unknown"),
    (PermissionError("An inaccessible owner is not dead"), "unknown"),
    (psutil.NoSuchProcess(123), "gone"),
    (psutil.ZombieProcess(123), "gone"),
])
def test_failed_process_inspection_preserves_uncertainty(monkeypatch, failure, expected):
    def inspect(_):
        raise failure
    monkeypatch.setattr(job_owners.psutil, "Process", inspect)
    assert job_owners.observe_owner({"owner_pid": 123, "owner_create_time": 100.25}).state == expected


@pytest.mark.parametrize("record", [
    {"owner_pid": 123},
    {"owner_pid": None, "owner_create_time": 100.25},
    {"owner_pid": 123, "owner_create_time": 10 ** 400},
])
def test_legacy_or_invalid_owner_identity_never_authorizes_recovery(monkeypatch, record):
    def no_inspection(_):
        pytest.fail("An incomplete durable identity cannot establish its original process.")
    monkeypatch.setattr(job_owners.psutil, "Process", no_inspection)
    assert job_owners.observe_owner(record).state == "unknown"


def test_current_process_identity_survives_json_and_remains_non_destructive():
    identity = json.loads(json.dumps(job_owners.current_owner_identity()))
    assert identity["owner_pid"] == os.getpid()
    assert job_owners.observe_owner(identity).state == "alive"
    assert job_owners.is_current_owner(identity)
    assert not job_owners.is_current_owner({**identity, "owner_create_time": identity["owner_create_time"] - 1})


def test_uninspectable_current_process_cannot_reserve_an_unrecoverable_new_job(monkeypatch):
    def denied(_):
        raise psutil.AccessDenied(os.getpid())
    monkeypatch.setattr(job_owners.psutil, "Process", denied)
    with pytest.raises(ReviewError) as error:
        job_owners.current_owner_identity()
    assert error.value.code == "owner_identity_unavailable"


class RecoverySpy:
    def __init__(self):
        self.calls = []

    def reconcile(self, job_id, *, remove):
        self.calls.append((job_id, remove))
        return {"status": "not_found", "limitations": ["Synthetic recovery observation only."]}


@pytest.mark.parametrize("observation,expected_status,cleanup", [
    (job_owners.OwnerObservation("unknown", "Inspection denied in this synthetic fixture."), "running", False),
    (job_owners.OwnerObservation("gone", "The recorded process no longer exists."), "outcome_unknown", True),
])
def test_only_established_lost_owner_allows_container_recovery(tmp_path, monkeypatch, observation, expected_status, cleanup):
    with ReviewEngine(tmp_path / "data") as engine:
        case = engine.store.create_case("Synthetic owner recovery case")
        job_id = generate_id("job")
        with engine.store.transaction(case["case_id"]) as tx:
            tx.put_job(job_id, {"status": "running", "owner_pid": 123, "owner_create_time": 100.25})
            tx.update_case(active_job_ids=[job_id])
        spy = RecoverySpy()
        engine.runner = spy
        monkeypatch.setattr(experiment_ops, "observe_owner", lambda _: observation)
        response = engine.call("tr_job_get", {"case_id": case["case_id"], "job_id": job_id})
        assert response["status"] == "ok", response
        assert response["data"]["job"]["status"] == expected_status
        assert response["data"]["job"]["owner_observation"]["reason"] == observation.reason
        assert response["data"]["run"] is None
        assert spy.calls == ([(job_id, True)] if cleanup else [])
        assert engine.store.get_case(case["case_id"])["active_job_ids"] == ([] if cleanup else [job_id])


def test_second_process_cannot_launch_the_first_owners_queued_job_on_replay(tmp_path, monkeypatch):
    from test_application_flow import Scenario, ref

    class ReadyOnlyRunner:
        def prepare(self, spec, store):
            return {"ready": True, "reason": "Synthetic replay fixture only; not Docker.", "manifest": {}}

    class PausedThread:
        """Hold the real job at queued state without executing an experiment."""
        def __init__(self, *_, **__):
            pass

        def start(self):
            pass

        def join(self, timeout=None):
            pass

    scenario = Scenario(tmp_path)
    try:
        scenario.engine.runner = ReadyOnlyRunner()
        receipt = scenario.ok("tr_source_acquire", mode="text", text="Synthetic replay manifest", provenance="user_supplied")["receipt"]
        spec = {"purpose": "Queued owner replay fixture", "claim_refs": [], "requirement_refs": [ref(scenario.req)],
                "candidate_refs": [], "data_artifact_ids": [], "ground_truth_basis": "No actual benchmark",
                "baseline_and_comparison": "No comparison", "split_and_repetition": "No execution",
                "environment": "Explicit fake runner", "measurement_method": "Observe worker ownership",
                "success_criteria": "A replay cannot silently transfer process ownership", "nondeterminism": "None",
                "execution_artifact_ids": [receipt["content_artifact_id"]], "network_policy": "off",
                "time_limit_seconds": 1, "memory_limit_mib": 64}
        prepared = scenario.ok("tr_experiment_prepare", spec=spec)["spec"]
        scenario.review(prepared, kind="experiment_design")
        arguments = {"case_id": scenario.case_id, "spec_ref": ref(prepared), "idempotency_key": "queued-owner-replay"}
        # Restore real threads before Windows subprocess pipe readers start.
        with monkeypatch.context() as paused_worker:
            paused_worker.setattr(experiment_ops.threading, "Thread", PausedThread)
            first = scenario.ok("tr_experiment_start", **arguments)
        marker = tmp_path / "unauthorized-worker-started"
        script = """
import json
from pathlib import Path
import sys
from technical_review.application.service import ReviewEngine
class Runner:
    def prepare(self, spec, store):
        return {'ready': True, 'reason': 'Explicit fake replay fixture', 'manifest': {}}
    def run(self, *args):
        Path(sys.argv[3]).write_text('The wrong process launched a worker.')
        raise RuntimeError('No actual experiment is permitted in this test.')
with ReviewEngine(Path(sys.argv[1])) as engine:
    engine.runner = Runner()
    print(json.dumps(engine.call('tr_experiment_start', json.loads(sys.argv[2]))))
"""
        child = subprocess.run([sys.executable, "-c", script, str(scenario.root / "data"), json.dumps(arguments), str(marker)],
                               text=True, capture_output=True, timeout=10, check=True)
        replayed = json.loads(child.stdout)
        assert replayed["status"] == "accepted", replayed
        assert replayed["data"]["job"]["job_id"] == first["job"]["job_id"]
        assert not marker.exists()
        job = scenario.engine.store.get_job(scenario.case_id, first["job"]["job_id"])
        assert job["status"] == "queued"
        assert job["owner_pid"] == os.getpid()
        assert job["owner_create_time"] == psutil.Process().create_time()
        assert len(scenario.engine.store.list_jobs(scenario.case_id)) == 1
    finally:
        scenario.close()
