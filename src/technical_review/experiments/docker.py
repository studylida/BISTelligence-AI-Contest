"""Bounded local Docker experiments without host-shell or model fallbacks.

An experiment manifest names an already-present, digest-pinned image. Its
program writes one JSON object to stdout: {"measurements": [{"name": ...,
"value": "decimal", "unit": ..., "conditions": ...}]}. Other logs go to
stderr. A zero process exit code alone never passes measurement criteria.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path, PurePosixPath
from queue import Empty, Full, Queue
import re
import shutil
import subprocess
import tempfile
from threading import Event, Thread
import time
from typing import Any, Callable
from uuid import uuid4

from technical_review.domain import ReviewError, canonical_json, utc_now, validate


_IMAGE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]*@sha256:[0-9a-f]{64}\Z")
_DECIMAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?\Z")
_SAFE_ENV = {
    "PATH", "HOME", "USERPROFILE", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT",
    "TMP", "TEMP", "TMPDIR", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG",
}


@dataclass(frozen=True)
class RunOutcome:
    execution_status: str
    criteria_outcome: str
    started_at: str | None
    ended_at: str | None
    environment_fingerprint: str
    log_bytes: bytes
    measurements: list[dict] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)


def _number(value: Any) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ReviewError("invalid_input", "Measurements and thresholds must be finite decimal numbers.")
    text = str(value)
    if len(text) > 1000:
        raise ReviewError("invalid_input", "Numeric value is too long.")
    try:
        result = Decimal(text)
    except InvalidOperation as exc:
        raise ReviewError("invalid_input", "A numeric value is not a decimal number.") from exc
    if not result.is_finite() or abs(result.adjusted()) > 1000:
        raise ReviewError("invalid_input", "Numeric value is nonfinite or outside the supported exponent range.")
    return result


def validate_manifest(value: Any) -> dict:
    """Validate the executable manifest, not the scientific quality of its test."""
    if not isinstance(value, dict) or set(value) != {"image", "argv", "files", "criteria"}:
        raise ReviewError("invalid_input", "Manifest fields must be exactly image, argv, files and criteria.")
    if not isinstance(value["image"], str) or not _IMAGE.fullmatch(value["image"]):
        raise ReviewError("invalid_input", "Use an image pinned as repository@sha256:<64 hexadecimal characters>.")
    argv = value["argv"]
    if not isinstance(argv, list) or not 1 <= len(argv) <= 64 or any(
        not isinstance(item, str) or not item or len(item) > 4096 or "\0" in item for item in argv
    ):
        raise ReviewError("invalid_input", "argv must contain 1–64 nonempty bounded arguments.")
    if argv[0].startswith("-"):
        raise ReviewError("invalid_input", "The executable cannot begin with an option marker.")
    files = value["files"]
    if not isinstance(files, list) or len(files) > 128:
        raise ReviewError("invalid_input", "A manifest may declare at most 128 input files.")
    paths: set[str] = set()
    for entry in files:
        if not isinstance(entry, dict) or set(entry) != {"path", "artifact_id"}:
            raise ReviewError("invalid_input", "Each file must declare path and artifact_id.")
        path = entry["path"]
        if not isinstance(path, str) or not path or len(path) > 1000 or any(char in path for char in ("\0", "\\", ":")):
            raise ReviewError("policy_blocked", "Input file paths must be portable relative paths.")
        pure = PurePosixPath(path)
        if pure.is_absolute() or any(part in {".", "..", ""} for part in path.split("/")):
            raise ReviewError("policy_blocked", "Input paths cannot escape their experiment directory.")
        if path in paths or any(path.startswith(old + "/") or old.startswith(path + "/") for old in paths):
            raise ReviewError("invalid_input", "Input file paths must be unique and must not overlap directories.")
        paths.add(path)
        validate("Id", entry["artifact_id"])
    criteria = value["criteria"]
    if not isinstance(criteria, list) or len(criteria) > 64:
        raise ReviewError("invalid_input", "A manifest may declare at most 64 measurement criteria.")
    names = set()
    for criterion in criteria:
        if not isinstance(criterion, dict) or set(criterion) - {"name", "unit", "min", "max"} or not {"name", "unit"} <= set(criterion):
            raise ReviewError("invalid_input", "Each criterion needs name, unit, and min and/or max.")
        if not any(bound in criterion for bound in ("min", "max")):
            raise ReviewError("invalid_input", "A measurement criterion must have a min or max threshold.")
        for key, limit in (("name", 256), ("unit", 128)):
            if not isinstance(criterion[key], str) or not criterion[key].strip() or len(criterion[key]) > limit:
                raise ReviewError("invalid_input", f"Criterion {key} must be bounded nonempty text.")
        if criterion["name"] in names:
            raise ReviewError("invalid_input", "Measurement criterion names must be unique.")
        names.add(criterion["name"])
        lower = _number(criterion["min"]) if "min" in criterion else None
        upper = _number(criterion["max"]) if "max" in criterion else None
        if lower is not None and upper is not None and lower > upper:
            raise ReviewError("invalid_input", "Criterion min cannot exceed max.")
    return json.loads(canonical_json(value))


def evaluate_measurements(stdout: bytes, criteria: list[dict]) -> tuple[str, list[dict], list[str]]:
    """Apply declared numeric thresholds, retaining missing-unit/data limitations."""
    try:
        output = json.loads(stdout.decode("utf-8"), parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
    except (ValueError, UnicodeDecodeError, RecursionError):
        return "inconclusive", [], ["Program stdout was not one UTF-8 measurement JSON object."]
    if not isinstance(output, dict) or set(output) != {"measurements"} or not isinstance(output["measurements"], list):
        return "inconclusive", [], ["Program stdout did not follow the measurement output contract."]
    if len(output["measurements"]) > 256:
        return "inconclusive", [], ["Program emitted too many measurements."]
    measurements, by_name = [], {}
    try:
        for item in output["measurements"]:
            if not isinstance(item, dict) or set(item) != {"name", "value", "unit", "conditions"}:
                raise ReviewError("invalid_input", "Every measurement needs name, value, unit and conditions.")
            name = item["name"]
            if not isinstance(name, str) or name in by_name:
                raise ReviewError("invalid_input", "Measurement names must be text and unique.")
            value = format(_number(item["value"]), "f")
            measurement = {"name": name, "value": value, "unit": item["unit"], "aggregation": "program_reported",
                           "conditions": item["conditions"], "raw_artifact_ids": []}
            validate("Measurement", measurement)
            measurements.append(measurement)
            by_name[name] = measurement
    except ReviewError as exc:
        return "inconclusive", [], [exc.message]
    if not criteria:
        return "inconclusive", measurements, ["No quantitative pass criteria were declared."]
    missing, failed = [], []
    for criterion in criteria:
        found = by_name.get(criterion["name"])
        if found is None or found["unit"] != criterion["unit"]:
            missing.append(criterion["name"])
            continue
        value = _number(found["value"])
        if ("min" in criterion and value < _number(criterion["min"])) or (
            "max" in criterion and value > _number(criterion["max"])
        ):
            failed.append(criterion["name"])
    limitations = (["Missing measurements or unmatched units: " + ", ".join(missing)] if missing else [])
    if failed:
        return "fail", measurements, limitations + ["Failed quantitative criteria: " + ", ".join(failed)]
    if missing:
        return "inconclusive", measurements, limitations
    return "pass", measurements, []


class DockerRunner:
    """Local Linux-container driver; no image pulls, remote daemon or host-shell fallback.

    ``command_runner`` and ``popen_factory`` are injectable for contract tests;
    those tests do not establish that Docker or a model executed in production.
    """

    def __init__(self, executable: str | None = None, *, command_runner: Callable = subprocess.run,
                 popen_factory: Callable = subprocess.Popen, max_log_bytes: int = 2 * 1024 * 1024,
                 max_input_bytes: int = 512 * 1024 * 1024) -> None:
        self.executable = executable or shutil.which("docker")
        self.command_runner = command_runner
        self.popen_factory = popen_factory
        self.max_log_bytes = max_log_bytes
        self.max_input_bytes = max_input_bytes

    @property
    def environment(self) -> dict[str, str]:
        # These values configure the CLI; no host environment flags are passed
        # into the container. LLM keys, cloud keys and arbitrary variables drop.
        return {key: value for key, value in os.environ.items() if key in _SAFE_ENV}

    def _command(self, args: list[str], *, timeout: float = 8) -> subprocess.CompletedProcess:
        if not self.executable:
            raise FileNotFoundError("Docker executable is unavailable")
        return self.command_runner([self.executable, *args], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   env=self.environment, timeout=timeout, check=False)

    def probe(self) -> dict:
        if not self.executable:
            return {"available": False, "reason": "Docker executable is not installed.", "fingerprint": "unavailable"}
        endpoint = os.environ.get("DOCKER_HOST")
        if endpoint and not endpoint.startswith(("unix://", "npipe://")):
            return {"available": False, "reason": "Only a local Docker daemon is supported.", "fingerprint": "unverified"}
        try:
            context = self._command(["context", "inspect", "--format", "{{json .Endpoints.docker.Host}}"])
            context_endpoint = json.loads(context.stdout) if context.returncode == 0 else None
            if not isinstance(context_endpoint, str) or not context_endpoint.startswith(("unix://", "npipe://")):
                return {"available": False, "reason": "The active Docker context is unavailable or not local.", "fingerprint": "unverified"}
            version = self._command(["version", "--format", "{{json .Server}}"])
            server = json.loads(version.stdout) if version.returncode == 0 else None
            if not isinstance(server, dict) or server.get("Os") != "linux":
                return {"available": False, "reason": "A reachable Linux-container Docker daemon is required.", "fingerprint": "unavailable"}
            fingerprint = canonical_json({"docker_version": server.get("Version"), "os": server.get("Os"), "arch": server.get("Arch")})
            return {"available": True, "reason": "Local Linux Docker daemon responded.", "fingerprint": fingerprint}
        except (OSError, ValueError, subprocess.SubprocessError):
            return {"available": False, "reason": "Docker capability check failed or timed out.", "fingerprint": "unavailable"}

    def prepare(self, spec: dict, store: Any) -> dict:
        try:
            if spec.get("network_policy") != "off":
                raise ReviewError("capability_unavailable", "This driver supports network-off experiments only; an enforced allowlist driver is not available.")
            artifacts = spec.get("execution_artifact_ids", [])
            if not artifacts:
                raise ReviewError("invalid_input", "The first execution artifact must contain a manifest JSON file.")
            raw = store.read_blob(artifacts[0])
            if len(raw) > 64 * 1024:
                raise ReviewError("invalid_input", "Experiment manifest exceeds 64 KiB.")
            manifest = validate_manifest(json.loads(raw.decode("utf-8")))
            time_limit, memory_limit = spec.get("time_limit_seconds"), spec.get("memory_limit_mib")
            if type(time_limit) is not int or not 1 <= time_limit <= 3600:
                raise ReviewError("invalid_input", "Experiment time limit must be 1–3600 seconds.")
            if type(memory_limit) is not int or not 16 <= memory_limit <= 16384:
                raise ReviewError("invalid_input", "Experiment memory limit must be 16–16384 MiB.")
            allowed = set(spec.get("data_artifact_ids", [])) | set(artifacts)
            total = 0
            for entry in manifest["files"]:
                if entry["artifact_id"] not in allowed:
                    raise ReviewError("missing_reference", "Manifest files must be declared as experiment data or execution artifacts.")
                total += len(store.read_blob(entry["artifact_id"]))
                if total > self.max_input_bytes:
                    raise ReviewError("policy_blocked", "Experiment input exceeds the configured byte budget.")
        except (ValueError, UnicodeDecodeError, RecursionError):
            return {"ready": False, "reason": "Experiment manifest is not valid UTF-8 JSON.", "manifest": None,
                    "resource_status": "blocked", "code": "invalid_input"}
        except ReviewError as exc:
            return {"ready": False, "reason": exc.message, "manifest": None, "resource_status": "blocked", "code": exc.code}
        runtime = self.probe()
        if not runtime["available"]:
            return {"ready": False, "reason": runtime["reason"], "manifest": manifest,
                    "resource_status": "waiting_resource", "code": "capability_unavailable"}
        try:
            image = self._command(["image", "inspect", "--format", "{{json .Id}}", manifest["image"]])
            image_id = json.loads(image.stdout) if image.returncode == 0 else None
            if not isinstance(image_id, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", image_id):
                return {"ready": False, "reason": "The digest-pinned image is not present locally; no image was pulled.",
                        "manifest": manifest, "resource_status": "waiting_resource", "code": "capability_unavailable"}
            return {"ready": True, "reason": "Manifest, input artifacts and local image are available.", "manifest": manifest,
                    "resource_status": "ready", "fingerprint": runtime["fingerprint"], "image_id": image_id}
        except (OSError, ValueError, subprocess.SubprocessError):
            return {"ready": False, "reason": "Local image inspection failed or timed out.", "manifest": manifest,
                    "resource_status": "waiting_resource", "code": "capability_unavailable"}

    def _create_args(self, container: str, directory: Path, spec: dict, manifest: dict, job_id: str) -> list[str]:
        if "," in str(directory):
            raise ReviewError("policy_blocked", "The temporary input path cannot contain a mount separator.")
        return ["container", "create", "--name", container, "--pull=never", "--network=none", "--read-only",
                "--label", f"technical-review.job={job_id}",
                "--cap-drop=ALL", "--security-opt=no-new-privileges:true", "--user=65534:65534", "--pids-limit=128",
                f"--memory={spec['memory_limit_mib']}m", f"--memory-swap={spec['memory_limit_mib']}m", "--cpus=1",
                "--init", "--log-driver=none", "--stop-timeout=2", "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
                "--mount", f"type=bind,source={directory},target=/inputs,readonly", "--workdir=/inputs",
                "--entrypoint", manifest["argv"][0], manifest["image"], *manifest["argv"][1:]]

    def reconcile(self, job_id: str, *, remove: bool = False) -> dict:
        """Observe containers for a recorded job after ownership is resolved.

        The application must establish that the previous owner/lease is gone
        before requesting removal. An absent container or recovered exit code
        cannot reconstruct missing logs or establish criterion success.
        """
        validate("Id", job_id)
        runtime = self.probe()
        if not runtime["available"]:
            return {"status": "unavailable", "containers": [], "limitations": [runtime["reason"]]}
        try:
            listed = self._command(["container", "ls", "--all", "--filter", f"label=technical-review.job={job_id}",
                                    "--format", "{{.ID}}"])
            if listed.returncode != 0:
                raise ValueError("Container list unavailable")
            identities = listed.stdout.decode("ascii").splitlines()
            if len(identities) > 16 or any(not re.fullmatch(r"[0-9a-f]{12,64}", identity) for identity in identities):
                raise ValueError("Invalid or excessive container list")
            found = []
            for identity in identities:
                result = self._command(["container", "inspect", "--format", "{{json .State}}", identity])
                state = json.loads(result.stdout) if result.returncode == 0 else None
                if not isinstance(state, dict):
                    found.append({"container_id": identity, "state": "unknown", "exit_code": None,
                                  "removed": self._remove(identity) if remove else None})
                    continue
                found.append({"container_id": identity, "state": state.get("Status", "unknown"),
                              "exit_code": state.get("ExitCode") if state.get("Running") is False else None,
                              "removed": self._remove(identity) if remove else None})
            return {"status": "observed" if found else "absent", "containers": found,
                    "limitations": ["Recovered container state does not establish missing measurements or criterion outcomes."]}
        except (OSError, ValueError, UnicodeDecodeError, subprocess.SubprocessError):
            return {"status": "unavailable", "containers": [], "limitations": ["Job container recovery could not be confirmed."]}

    def _remove(self, container: str) -> bool:
        try:
            result = self._command(["container", "rm", "--force", container], timeout=8)
            return result.returncode == 0 or b"No such container" in result.stderr
        except (OSError, subprocess.SubprocessError):
            return False

    def _terminal(self, container: str) -> tuple[bool, int | None]:
        try:
            result = self._command(["container", "inspect", "--format", "{{json .State}}", container])
            state = json.loads(result.stdout) if result.returncode == 0 else None
            if isinstance(state, dict) and state.get("Status") in {"exited", "dead"} and state.get("Running") is False:
                code = state.get("ExitCode")
                return True, code if type(code) is int else None
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        return False, None

    def _collect(self, process: Any, container: str, seconds: int, cancel: Event) -> tuple[bytes, bytes, str | None, bool]:
        queue: Queue = Queue(maxsize=64)
        stop = Event()

        def reader(stream: Any, name: str) -> None:
            try:
                while not stop.is_set():
                    chunk = stream.read(4096)
                    if not chunk:
                        break
                    while not stop.is_set():
                        try:
                            queue.put((name, chunk), timeout=0.1)
                            break
                        except Full:
                            continue
            finally:
                stream.close()

        threads = [Thread(target=reader, args=(process.stdout, "stdout"), daemon=True),
                   Thread(target=reader, args=(process.stderr, "stderr"), daemon=True)]
        for thread in threads:
            thread.start()
        buffers = {"stdout": bytearray(), "stderr": bytearray()}
        started, total, reason, confirmed = time.monotonic(), 0, None, True
        try:
            while True:
                if cancel.is_set():
                    reason = "cancelled"
                elif time.monotonic() - started >= seconds:
                    reason = "timeout"
                if reason:
                    confirmed = self._remove(container)
                    if process.poll() is None:
                        process.terminate()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=2)
                    break
                try:
                    name, chunk = queue.get(timeout=0.05)
                    available = max(0, self.max_log_bytes - total)
                    buffers[name].extend(chunk[:available])
                    total += len(chunk)
                    if total > self.max_log_bytes:
                        reason = "log_limit"
                except Empty:
                    pass
                if process.poll() is not None and all(not thread.is_alive() for thread in threads) and queue.empty():
                    break
        finally:
            stop.set()
            for thread in threads:
                thread.join(timeout=0.5)
        return bytes(buffers["stdout"]), bytes(buffers["stderr"]), reason, confirmed

    def run(self, job_id: str, spec: dict, store: Any, cancel_event: Event) -> RunOutcome:
        validate("Id", job_id)
        if cancel_event.is_set():
            return RunOutcome("cancelled", "not_evaluated", None, utc_now(), "not_started", b"",
                              limitations=["Cancellation was observed before the experiment started."])
        prepared = self.prepare(spec, store)
        if not prepared["ready"]:
            return RunOutcome("failed", "not_evaluated", None, utc_now(), "not_started", b"",
                              limitations=["Experiment did not start: " + prepared["reason"]])
        manifest = prepared["manifest"]
        fingerprint = canonical_json({"runtime": prepared["fingerprint"], "image": manifest["image"], "image_id": prepared["image_id"]})
        container = "tech-review-" + job_id.rsplit("_", 1)[-1] + "-" + uuid4().hex[:8]
        stdout, stderr, started_at, outcome, criteria = b"", b"", None, "failed", "not_evaluated"
        measurements, limitations = [], []
        creation_attempted, process = False, None
        try:
            with tempfile.TemporaryDirectory(prefix="tech-review-input-") as directory:
                root = Path(directory)
                root.chmod(0o755)
                for entry in manifest["files"]:
                    path = root.joinpath(*PurePosixPath(entry["path"]).parts)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    for parent in path.parents:
                        if parent == root:
                            break
                        parent.chmod(0o755)
                    path.write_bytes(store.read_blob(entry["artifact_id"]))
                    path.chmod(0o444)
                creation_attempted = True
                creation = self._command(self._create_args(container, root, spec, manifest, job_id))
                if creation.returncode != 0:
                    stderr = creation.stderr[:self.max_log_bytes]
                    limitations.append("Docker did not create the isolated experiment container.")
                else:
                    if cancel_event.is_set():
                        outcome = "cancelled"
                        limitations.append("Cancellation was observed before container execution.")
                    else:
                        process = self.popen_factory([self.executable, "container", "start", "--attach", container],
                                                     stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                                     env=self.environment, bufsize=0)
                        started_at = utc_now()
                        stdout, stderr, reason, stopped = self._collect(process, container, spec["time_limit_seconds"], cancel_event)
                        if reason:
                            outcome = "cancelled" if reason == "cancelled" and stopped else "failed" if stopped else "outcome_unknown"
                            limitations.append({"cancelled": "Cancellation was observed and container removal was requested.",
                                                "timeout": "Experiment exceeded its time limit.",
                                                "log_limit": "Experiment exceeded its output byte limit; logs were truncated."}[reason])
                        else:
                            terminal, exit_code = self._terminal(container)
                            if not terminal or exit_code is None:
                                outcome = "outcome_unknown"
                                limitations.append("Docker did not confirm a terminal container state.")
                            elif exit_code != 0 or process.returncode != 0:
                                outcome = "failed"
                                limitations.append(f"Experiment exited with container code {exit_code}.")
                            else:
                                outcome = "completed"
                                criteria, measurements, evaluation_limits = evaluate_measurements(stdout, manifest["criteria"])
                                limitations.extend(evaluation_limits)
        except (OSError, subprocess.SubprocessError, ReviewError) as exc:
            limitations.append("Experiment driver failed: " + (exc.message if isinstance(exc, ReviewError) else type(exc).__name__))
            outcome = "outcome_unknown" if started_at else "failed"
        finally:
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)
            # The known name is also cleaned after a create timeout: Docker may
            # have accepted creation even if its CLI response was interrupted.
            if creation_attempted or started_at:
                if not self._remove(container):
                    limitations.append("Container cleanup could not be confirmed; inspect the recorded job before retrying.")
                    if outcome in {"cancelled", "failed"} and started_at:
                        outcome = "outcome_unknown"
        log = canonical_json({"stdout": stdout.decode("utf-8", errors="replace"),
                              "stderr": stderr.decode("utf-8", errors="replace"), "limitations": limitations}).encode("utf-8")
        return RunOutcome(outcome, criteria, started_at, utc_now(), fingerprint, log, measurements, limitations)
