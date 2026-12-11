"""Opt-in real-container application integration; not a product benchmark.

CI explicitly pulls the official image, inspects its actual RepoDigest, then sets
TECH_REVIEW_LIVE_DOCKER=1 and TECH_REVIEW_DOCKER_IMAGE=python@sha256:....
Local runs skip unless explicitly opted in. Once opted in, absent Docker, absent
images and unsuccessful execution FAIL; they never become successful skips.
Neither these tests nor the product pull images.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time

import pytest

from technical_review.application.service import ReviewEngine
from technical_review.domain import generate_id
from technical_review.experiments import DockerRunner


pytestmark = pytest.mark.skipif(
    os.environ.get("TECH_REVIEW_LIVE_DOCKER") != "1",
    reason="Real Docker integration requires explicit TECH_REVIEW_LIVE_DOCKER=1 opt-in.",
)
CONDITIONS = "Synthetic CI arithmetic fixture; verifies orchestration, not product quality or performance."
PROGRAM = (
    "import json\n"
    "value = sum(range(1, 6))\n"
    "print(json.dumps({'measurements': [{'name': 'arithmetic_checksum', 'value': str(value), "
    f"'unit': 'count', 'conditions': {CONDITIONS!r}" + "}]}))\n"
)
SLEEP_PROGRAM = "import time\ntime.sleep(120)\n"


@pytest.fixture(scope="module")
def docker_runtime():
    image = os.environ.get("TECH_REVIEW_DOCKER_IMAGE", "")
    assert re.fullmatch(r"(?:(?:docker\.io/)?library/)?python@sha256:[0-9a-f]{64}", image), (
        "Opt-in requires an actual, already-present official Python repository digest in TECH_REVIEW_DOCKER_IMAGE."
    )
    runner = DockerRunner()
    runtime = runner.probe()
    assert runtime["available"] is True, runtime
    inspected = subprocess.run([runner.executable, "image", "inspect", image],
                               capture_output=True, text=True, check=True, timeout=10,
                               env=runner.environment)
    local = json.loads(inspected.stdout)[0]
    assert image in local["RepoDigests"], "The requested digest is not an actual local image RepoDigest."
    print(json.dumps({"live_docker": "available", "image": image, "image_id": local["Id"],
                      "runtime": runtime["fingerprint"], "scientific_benchmark": False}))
    return runner, image, local["Id"]


class LiveCase:
    def __init__(self, engine, runner, image):
        self.engine, self.runner, self.image = engine, runner, image
        self.case_id = None
        self.job_ids = []
        self.case_id = self.call(
            "tr_case_create", idea="Synthetic real-Docker application integration; no product benchmark.",
            research_mode="supplied_sources",
        )["case"]["case_id"]

    def call(self, operation, **arguments):
        if self.case_id is not None:
            arguments.setdefault("case_id", self.case_id)
        if operation not in {"tr_job_get"}:
            arguments.setdefault("idempotency_key", generate_id("request"))
        if operation in {"tr_experiment_prepare", "tr_review_submit"}:
            arguments.setdefault("expected_input_revision", self.engine.store.get_case(self.case_id)["input_revision"])
        response = self.engine.call(operation, arguments)
        assert response["status"] in {"ok", "accepted"}, (operation, response)
        return response["data"]

    def source(self, text):
        return self.call("tr_source_acquire", mode="text", text=text,
                         provenance="user_supplied")["receipt"]["content_artifact_id"]

    def start(self, program, threshold):
        code_id = self.source(program)
        manifest = {
            "image": self.image, "argv": ["python", "/inputs/measure.py"],
            "files": [{"path": "measure.py", "artifact_id": code_id}],
            "criteria": [{"name": "arithmetic_checksum", "unit": "count", "max": str(threshold)}],
        }
        manifest_id = self.source(json.dumps(manifest))
        spec = {
            "purpose": "Verify live container integration with synthetic arithmetic or cancellation.",
            "claim_refs": [], "requirement_refs": [], "candidate_refs": [], "data_artifact_ids": [],
            "ground_truth_basis": "Arithmetic sum 1+2+3+4+5=15; no real product or evaluation dataset.",
            "baseline_and_comparison": "No product comparison; a declared threshold exercises pass/fail handling.",
            "split_and_repetition": "One integration attempt per fixture; no statistical benchmark.",
            "environment": f"Real local Linux Docker, immutable local image {self.image}.",
            "measurement_method": "Parse actual container stdout under the measurement contract.",
            "success_criteria": f"Arithmetic checksum <= {threshold}; cancellation must remain unevaluated.",
            "nondeterminism": "Container startup and cancellation scheduling; arithmetic is deterministic.",
            "execution_artifact_ids": [manifest_id, code_id], "network_policy": "off",
            "time_limit_seconds": 45, "memory_limit_mib": 256,
        }
        prepared = self.call("tr_experiment_prepare", spec=spec)
        assert prepared["resource"]["ready"] is True, prepared
        saved = prepared["spec"]
        spec_ref = {"id": saved["id"], "entity_revision": saved["entity_revision"]}
        self.call("tr_review_submit", review={
            "target_ref": spec_ref, "reviewed_input_revision": self.engine.store.get_case(self.case_id)["input_revision"],
            "kind": "experiment_design", "scope": "Known synthetic CI arithmetic/sleep fixture only.",
            "reviewer_kind": "host_self_review",
            "reviewer_record": "Synthetic CI review declaration; no independent model or human evaluation occurred.",
            "outcome": "accept", "findings": [], "evidence_refs": [],
            "resolution": "Bounded synthetic fixture accepted solely to test orchestration.",
        })
        started = self.call("tr_experiment_start", spec_ref=spec_ref)
        job_id = started["job"]["job_id"]
        self.job_ids.append(job_id)
        return job_id

    def finish(self, job_id):
        with self.engine.jobs_lock:
            active = self.engine.jobs.get(job_id)
        if active:
            active[1].join(timeout=80)
            assert not active[1].is_alive(), "The live application worker exceeded its bounded integration deadline."
        response = self.engine.wait_job(self.case_id, job_id)
        assert response["status"] == "ok", response
        data = response["data"]
        assert data["run"] is not None, data
        assert self.engine.store.get_case(self.case_id)["active_job_ids"] == []
        cleanup = self.runner.reconcile(job_id)
        assert cleanup["status"] == "absent" and cleanup["containers"] == [], cleanup
        assert data["run"]["provenance"] == "core_observed"
        assert data["run"]["comparable"] is False
        print(json.dumps({"job_id": job_id, "execution_status": data["run"]["execution_status"],
                          "criteria_outcome": data["run"]["criteria_outcome"], "cleanup": "observed_absent",
                          "scientific_benchmark": False}))
        return data


@pytest.fixture
def live_case(tmp_path, docker_runtime):
    runner, image, _ = docker_runtime
    with ReviewEngine(tmp_path / "state") as engine:
        engine.runner = runner  # Actual production driver; no injected fake subprocesses.
        case = LiveCase(engine, runner, image)
        try:
            yield case
        finally:
            for job_id in case.job_ids:
                job = engine.store.get_job(case.case_id, job_id)
                if job["status"] in {"queued", "running", "cancel_requested"}:
                    case.call("tr_job_cancel", job_id=job_id)
            engine.close()
            # Cleanup after a failed assertion never changes that test into success.
            for job_id in case.job_ids:
                runner.reconcile(job_id, remove=True)


@pytest.mark.parametrize(("threshold", "expected"), [(20, "pass"), (10, "fail")], ids=["metric-pass", "metric-fail"])
def test_real_measurement_and_persisted_outcome(live_case, docker_runtime, threshold, expected):
    _, image, image_id = docker_runtime
    job_id = live_case.start(PROGRAM, threshold)
    data = live_case.finish(job_id)
    run = data["run"]
    assert data["job"]["status"] == run["execution_status"] == "completed", data
    assert run["criteria_outcome"] == expected
    assert len(run["measurements"]) == 1
    measurement = run["measurements"][0]
    assert (measurement["name"], measurement["value"], measurement["unit"]) == ("arithmetic_checksum", "15", "count")
    assert measurement["conditions"] == CONDITIONS
    assert measurement["raw_artifact_ids"] == run["log_artifact_ids"]
    fingerprint = json.loads(run["environment_fingerprint"])
    assert fingerprint["image"] == image and fingerprint["image_id"] == image_id
    log = json.loads(live_case.engine.store.read_blob(run["log_artifact_ids"][0]))
    assert json.loads(log["stdout"])["measurements"][0]["value"] == "15"


def test_running_container_cancellation_and_cleanup(live_case):
    job_id = live_case.start(SLEEP_PROGRAM, 20)
    deadline, observed_running = time.monotonic() + 25, False
    while time.monotonic() < deadline:
        state = live_case.runner.reconcile(job_id)
        if any(container["state"] == "running" for container in state["containers"]):
            observed_running = True
            break
        job = live_case.engine.store.get_job(live_case.case_id, job_id)
        assert job["status"] in {"queued", "running"}, job
        time.sleep(0.1)
    assert observed_running, "A real running container was not observed before cancellation."
    cancelled = live_case.call("tr_job_cancel", job_id=job_id)
    assert cancelled["job"]["status"] == "cancel_requested"
    data = live_case.finish(job_id)
    assert data["job"]["status"] == data["run"]["execution_status"] == "cancelled", data
    assert data["run"]["criteria_outcome"] == "not_evaluated"
    assert data["run"]["measurements"] == []
    assert data["run"]["started_at"] is not None
