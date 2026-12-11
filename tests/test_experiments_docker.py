"""Fake-driver contract tests; these are not evidence of a live Docker run."""

import io
import json
import subprocess
from threading import Event

import pytest

from technical_review.domain import ReviewError, generate_id
from technical_review.experiments import DockerRunner, evaluate_measurements, validate_manifest
from technical_review.storage import Store


IMAGE = "example/benchmark@sha256:" + "a" * 64


def manifest(**updates):
    return {"image": IMAGE, "argv": ["python", "/inputs/measure.py"], "files": [],
            "criteria": [{"name": "latency", "unit": "ms", "max": "20"}], **updates}


def output(value="15", unit="ms"):
    return json.dumps({"measurements": [{"name": "latency", "value": value, "unit": unit,
                                        "conditions": "Synthetic fixture, 10 records"}]}).encode()


class FakeProcess:
    def __init__(self, stdout, *, stay_running=False):
        self.stdout, self.stderr = io.BytesIO(stdout), io.BytesIO(b"fixture process")
        self.returncode = None if stay_running else 0

    def poll(self):
        return self.returncode

    def terminate(self):
        self.returncode = -15

    def kill(self):
        self.returncode = -9

    def wait(self, timeout=None):
        if self.returncode is None:
            raise subprocess.TimeoutExpired("fake docker", timeout)
        return self.returncode


class FakeDocker:
    def __init__(self, stdout=None, *, running=False, image_available=True, terminal=True, exit_code=0,
                 cancel_after_start=None):
        self.stdout = output() if stdout is None else stdout
        self.running, self.image_available, self.terminal, self.exit_code = running, image_available, terminal, exit_code
        self.cancel_after_start = cancel_after_start
        self.calls, self.processes = [], []

    def command(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        args = argv[1:]
        if args[:2] == ["context", "inspect"]:
            data = '"unix:///var/run/docker.sock"'
        elif args[0] == "version":
            data = json.dumps({"Version": "fixture", "Os": "linux", "Arch": "amd64"})
        elif args[:2] == ["image", "inspect"]:
            if not self.image_available:
                return subprocess.CompletedProcess(argv, 1, b"", b"No such image")
            data = json.dumps("sha256:" + "b" * 64)
        elif args[:2] == ["container", "create"]:
            data = "fixture-container-id"
        elif args[:2] == ["container", "inspect"]:
            data = json.dumps({"Status": "exited" if self.terminal else "running",
                               "Running": not self.terminal, "ExitCode": self.exit_code})
        elif args[:2] == ["container", "ls"]:
            data = "abcdef012345"
        elif args[:2] == ["container", "rm"]:
            data = "removed"
        else:
            raise AssertionError(args)
        return subprocess.CompletedProcess(argv, 0, data.encode(), b"")

    def popen(self, argv, **kwargs):
        self.calls.append((argv, kwargs))
        process = FakeProcess(self.stdout, stay_running=self.running)
        self.processes.append(process)
        if self.cancel_after_start is not None:
            self.cancel_after_start.set()
        return process

    def runner(self, **kwargs):
        return DockerRunner("/fixture/docker", command_runner=self.command, popen_factory=self.popen, **kwargs)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "store")


def spec(store, manifest_data=None, **updates):
    data = manifest_data or manifest()
    artifact = store.put_blob(json.dumps(data).encode())
    return {"execution_artifact_ids": [artifact["artifact_id"]], "data_artifact_ids": [], "network_policy": "off",
            "time_limit_seconds": 2, "memory_limit_mib": 256, **updates}


@pytest.mark.parametrize("image", ["python:latest", "-malicious@sha256:" + "a" * 64, "python@sha256:short"])
def test_unpinned_or_invalid_image_is_rejected(image):
    with pytest.raises(ReviewError):
        validate_manifest(manifest(image=image))


@pytest.mark.parametrize("path", ["../secret", "/etc/passwd", "a/../../b", "C:\\secret", "a//b", "./run.py"])
def test_input_path_cannot_escape(path):
    with pytest.raises(ReviewError):
        validate_manifest(manifest(files=[{"path": path, "artifact_id": generate_id("blob")}]))


def test_extra_manifest_fields_cannot_add_host_mounts_or_environment():
    value = manifest()
    value["mounts"] = ["/var/run/docker.sock"]
    with pytest.raises(ReviewError):
        validate_manifest(value)


def test_unknown_file_artifact_cannot_enter_experiment(store):
    blob = store.put_blob(b"print('hello')")
    data = spec(store, manifest(files=[{"path": "run.py", "artifact_id": blob["artifact_id"]}]))
    prepared = FakeDocker().runner().prepare(data, store)
    assert prepared["ready"] is False
    assert prepared["code"] == "missing_reference"


def test_allowlist_network_is_not_silently_run_with_unenforced_policy(store):
    prepared = FakeDocker().runner().prepare(spec(store, network_policy="approved_allowlist"), store)
    assert prepared["ready"] is False
    assert prepared["resource_status"] == "blocked"


def test_missing_local_image_does_not_trigger_a_pull(store):
    fake = FakeDocker(image_available=False)
    prepared = fake.runner().prepare(spec(store), store)
    assert prepared["ready"] is False
    assert prepared["resource_status"] == "waiting_resource"
    assert not any("pull" in args for args, _ in fake.calls)


def test_remote_docker_host_is_rejected_without_command(monkeypatch):
    monkeypatch.setenv("DOCKER_HOST", "tcp://remote.example:2375")
    fake = FakeDocker()
    assert fake.runner().probe()["available"] is False
    assert fake.calls == []


def test_successful_process_must_emit_valid_measurements(store):
    fake = FakeDocker(stdout=b"looks successful")
    result = fake.runner().run(generate_id("job"), spec(store), store, Event())
    assert result.execution_status == "completed"
    assert result.criteria_outcome == "inconclusive"
    assert result.measurements == []


def test_threshold_result_is_separate_from_execution_status(store):
    fake = FakeDocker(stdout=output("40"))
    result = fake.runner().run(generate_id("job"), spec(store), store, Event())
    assert result.execution_status == "completed"
    assert result.criteria_outcome == "fail"
    assert result.measurements[0]["value"] == "40"


def test_measurement_units_and_missing_criteria_are_not_ignored():
    status, _, limitations = evaluate_measurements(output(unit="s"), manifest()["criteria"])
    assert status == "inconclusive"
    assert limitations
    assert evaluate_measurements(output(), [])[0] == "inconclusive"


@pytest.mark.parametrize("value", ["NaN", "Infinity", True, {}, "1e10000"])
def test_nonfinite_or_invalid_measurement_does_not_pass(value):
    status, values, _ = evaluate_measurements(output(value), manifest()["criteria"])
    assert status == "inconclusive"
    assert values == []


def test_nonzero_container_exit_cannot_pass_measurements(store):
    result = FakeDocker(exit_code=3).runner().run(generate_id("job"), spec(store), store, Event())
    assert result.execution_status == "failed"
    assert result.criteria_outcome == "not_evaluated"


def test_unconfirmed_terminal_state_is_unknown(store):
    result = FakeDocker(terminal=False).runner().run(generate_id("job"), spec(store), store, Event())
    assert result.execution_status == "outcome_unknown"
    assert result.criteria_outcome == "not_evaluated"


def test_output_limit_stops_instead_of_accumulating_forever(store):
    result = FakeDocker(stdout=b"a" * 5000).runner(max_log_bytes=100).run(generate_id("job"), spec(store), store, Event())
    assert result.execution_status == "failed"
    assert result.criteria_outcome == "not_evaluated"
    assert "truncated" in " ".join(result.limitations)
    assert len(result.log_bytes) < 1000


def test_cancellation_before_start_never_launches_program(store):
    fake, event = FakeDocker(), Event()
    event.set()
    result = fake.runner().run(generate_id("job"), spec(store), store, event)
    assert result.execution_status == "cancelled"
    assert result.started_at is None
    assert fake.calls == []


def test_running_cancellation_confirms_container_removal(store):
    event = Event()
    fake = FakeDocker(running=True, cancel_after_start=event)
    result = fake.runner().run(generate_id("job"), spec(store), store, event)
    assert result.execution_status == "cancelled"
    assert result.started_at is not None
    assert any(args[1:3] == ["container", "rm"] for args, _ in fake.calls)


def test_isolation_flags_and_secret_environment_are_enforced(store, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-do-not-inherit")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "synthetic-do-not-inherit")
    fake = FakeDocker()
    result = fake.runner().run(generate_id("job"), spec(store), store, Event())
    assert result.criteria_outcome == "pass"
    creation = next(args for args, _ in fake.calls if args[1:3] == ["container", "create"])
    for flag in ("--pull=never", "--network=none", "--read-only", "--cap-drop=ALL", "--user=65534:65534",
                 "--security-opt=no-new-privileges:true", "--pids-limit=128", "--cpus=1"):
        assert flag in creation
    assert not any("docker.sock" in item for item in creation)
    for _, options in fake.calls:
        assert "OPENAI_API_KEY" not in options["env"]
        assert "AWS_SECRET_ACCESS_KEY" not in options["env"]
        assert "shell" not in options


def test_live_docker_probe_is_explicitly_unavailable_without_executable(monkeypatch):
    monkeypatch.setattr("technical_review.experiments.docker.shutil.which", lambda _: None)
    result = DockerRunner().probe()
    assert result["available"] is False
    assert "not installed" in result["reason"]


def test_time_limit_stops_a_running_container(store):
    fake = FakeDocker(running=True)
    result = fake.runner().run(generate_id("job"), spec(store, time_limit_seconds=1), store, Event())
    assert result.execution_status == "failed"
    assert result.criteria_outcome == "not_evaluated"
    assert "time limit" in " ".join(result.limitations)
    assert fake.processes[0].returncode is not None


def test_failed_cleanup_does_not_claim_cancellation_completed(store):
    event = Event()
    fake = FakeDocker(running=True, cancel_after_start=event)
    original = fake.command

    def command(argv, **kwargs):
        if argv[1:3] == ["container", "rm"]:
            fake.calls.append((argv, kwargs))
            return subprocess.CompletedProcess(argv, 1, b"", b"daemon unreachable")
        return original(argv, **kwargs)

    fake.command = command
    result = fake.runner().run(generate_id("job"), spec(store), store, event)
    assert result.execution_status == "outcome_unknown"
    assert result.started_at is not None
    assert any(args[1:3] == ["container", "rm"] for args, _ in fake.calls)
    assert "cleanup" in " ".join(result.limitations)


def test_recovery_is_scoped_to_exact_job_and_readonly_by_default():
    fake = FakeDocker(terminal=False)
    job = generate_id("job")
    recovered = fake.runner().reconcile(job)
    assert recovered["status"] == "observed"
    assert recovered["containers"][0]["state"] == "running"
    assert recovered["containers"][0]["exit_code"] is None
    assert recovered["containers"][0]["removed"] is None
    assert any(f"label=technical-review.job={job}" in args for args, _ in fake.calls)
    assert not any(args[1:3] == ["container", "rm"] for args, _ in fake.calls)
    recovered = fake.runner().reconcile(job, remove=True)
    assert recovered["containers"][0]["removed"] is True
    assert "criterion" in recovered["limitations"][0]
