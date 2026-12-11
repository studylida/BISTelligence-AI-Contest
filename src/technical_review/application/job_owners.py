"""Inspect durable worker identities without sending a signal to any process.

PID alone is insufficient after a restart because operating systems reuse it.
psutil's documented creation time and process inspection work on Windows as
well as POSIX. Missing identity or denied inspection remains unknown; it never
authorizes container recovery. See https://psutil.io/7.2/#psutil.Process .
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
from typing import Literal

import psutil

from technical_review.domain import ReviewError


@dataclass(frozen=True)
class OwnerObservation:
    state: Literal["alive", "gone", "unknown"]
    reason: str


def _valid_creation_time(value: object) -> bool:
    try:
        return type(value) in {int, float} and math.isfinite(value) and value > 0
    except OverflowError:
        return False


def current_owner_identity() -> dict:
    """Capture PID and creation time before starting a recoverable worker job."""
    pid = os.getpid()
    try:
        created = psutil.Process(pid).create_time()
    except (psutil.Error, OSError, ValueError) as exc:
        raise ReviewError(
            "owner_identity_unavailable", "The core cannot establish its worker process identity.",
            retryable=True, suggested_action="Restore permission to inspect this core process and retry the job start.",
        ) from exc
    if not _valid_creation_time(created):
        raise ReviewError("owner_identity_unavailable", "The core received an invalid process creation time.", retryable=True)
    return {"owner_pid": pid, "owner_create_time": created}


def is_current_owner(job: dict) -> bool:
    """A replay may launch a queued worker only in its original process."""
    if type(job.get("owner_pid")) is not int or job["owner_pid"] != os.getpid():
        return False
    if not _valid_creation_time(job.get("owner_create_time")):
        return False
    try:
        return job["owner_create_time"] == current_owner_identity()["owner_create_time"]
    except ReviewError:
        return False


def observe_owner(job: dict) -> OwnerObservation:
    """Return gone only for an observed absent or defunct process.

Legacy jobs without creation time and inaccessible process records are kept
active until their owner can be established. This conservative state prevents
an unrelated reader from stopping a potentially live worker's container.
"""
    pid, created = job.get("owner_pid"), job.get("owner_create_time")
    if type(pid) is not int or pid <= 0 or not _valid_creation_time(created):
        return OwnerObservation("unknown", "The recorded owner identity is incomplete; no recovery was authorized.")
    try:
        process = psutil.Process(pid)
        observed_creation = process.create_time()
        if not _valid_creation_time(observed_creation):
            return OwnerObservation("unknown", "The owner creation time could not be verified; no recovery was authorized.")
        if not process.is_running():
            return OwnerObservation("gone", "The recorded owner process has exited or its PID was reused.")
        # is_running() deliberately returns True for zombies in psutil.
        if process.status() in {psutil.STATUS_ZOMBIE, psutil.STATUS_DEAD}:
            return OwnerObservation("gone", "The recorded owner process is defunct and cannot finish the job.")
        if observed_creation != created:
            return OwnerObservation(
                "unknown", "The process creation time differs: possible PID reuse or system clock adjustment; no recovery was authorized.",
            )
        return OwnerObservation("alive", "The PID and creation time still identify a live owner process.")
    except (psutil.NoSuchProcess, psutil.ZombieProcess):
        return OwnerObservation("gone", "The recorded owner process no longer exists or is defunct.")
    except (psutil.Error, OSError, ValueError):
        return OwnerObservation("unknown", "The owner process cannot be inspected; no recovery was authorized.")
