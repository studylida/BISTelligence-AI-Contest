"""Transactional local review ledger with immutable content and projections.

Keep a transaction short: reserve work, commit, perform network/container work,
then append its observation in a new transaction. No model or external process
is invoked by this module. Public application methods own write authorization.
"""

from __future__ import annotations

from contextlib import closing, contextmanager
from copy import deepcopy
from functools import wraps
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
from typing import Any, Callable, Iterator

from technical_review.domain import (
    PROJECTION_FIELDS, ReviewError, canonical_json,
    check_acyclic, content_payload, extract_refs, generate_id, read_payload,
    utc_now, validate, validate_submission,
)


SCHEMA_VERSION = 1
_STATE_FIELDS = {
    "case_id", "input_revision", "event_seq", "phase", "run_status",
    "preparation_status", "decision_ref", "research_mode", "pending_review_refs", "active_job_ids",
}
_PROJECTION_CASE_FIELDS = {
    "phase", "run_status", "preparation_status", "decision_ref", "research_mode",
    "pending_review_refs", "active_job_ids", "last_material_event_seq", "change_review_required",
}
_SQL = """
CREATE TABLE IF NOT EXISTS cases (
 case_id TEXT PRIMARY KEY, input_revision INTEGER NOT NULL CHECK(input_revision > 0),
 event_seq INTEGER NOT NULL CHECK(event_seq >= 0), payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS case_creations (
 case_id TEXT PRIMARY KEY REFERENCES cases(case_id) ON DELETE CASCADE,
 request_hash TEXT NOT NULL, idempotency_key TEXT UNIQUE, result TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
 case_id TEXT NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
 event_seq INTEGER NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL,
 PRIMARY KEY(case_id,event_seq)
);
CREATE TABLE IF NOT EXISTS entities (
 case_id TEXT NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
 entity_id TEXT NOT NULL, entity_revision INTEGER NOT NULL CHECK(entity_revision > 0),
 kind TEXT NOT NULL, content TEXT NOT NULL, created_event_seq INTEGER NOT NULL,
 PRIMARY KEY(case_id,entity_id,entity_revision)
);
CREATE TABLE IF NOT EXISTS entity_heads (
 case_id TEXT NOT NULL, entity_id TEXT NOT NULL, entity_revision INTEGER NOT NULL,
 kind TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, event_seq INTEGER NOT NULL,
 PRIMARY KEY(case_id,entity_id),
 FOREIGN KEY(case_id,entity_id,entity_revision) REFERENCES entities(case_id,entity_id,entity_revision)
);
CREATE TABLE IF NOT EXISTS entity_lifecycle (
 case_id TEXT NOT NULL, entity_id TEXT NOT NULL, entity_revision INTEGER NOT NULL,
 event_seq INTEGER NOT NULL, active INTEGER NOT NULL,
 PRIMARY KEY(case_id,entity_id,event_seq),
 FOREIGN KEY(case_id,entity_id,entity_revision) REFERENCES entities(case_id,entity_id,entity_revision)
);
CREATE TABLE IF NOT EXISTS projections (
 case_id TEXT NOT NULL, entity_id TEXT NOT NULL, entity_revision INTEGER NOT NULL,
 event_seq INTEGER NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(case_id,entity_id,entity_revision,event_seq),
 FOREIGN KEY(case_id,entity_id,entity_revision) REFERENCES entities(case_id,entity_id,entity_revision)
);
CREATE TABLE IF NOT EXISTS dependencies (
 case_id TEXT NOT NULL, entity_id TEXT NOT NULL, entity_revision INTEGER NOT NULL,
 target_id TEXT NOT NULL, target_revision INTEGER NOT NULL,
 PRIMARY KEY(case_id,entity_id,entity_revision,target_id,target_revision),
 FOREIGN KEY(case_id,entity_id,entity_revision) REFERENCES entities(case_id,entity_id,entity_revision),
 FOREIGN KEY(case_id,target_id,target_revision) REFERENCES entities(case_id,entity_id,entity_revision)
 DEFERRABLE INITIALLY DEFERRED
);
CREATE INDEX IF NOT EXISTS dependency_target ON dependencies(case_id,target_id,target_revision);
CREATE TABLE IF NOT EXISTS idempotency (
 case_id TEXT NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
 operation TEXT NOT NULL, key TEXT NOT NULL, request_hash TEXT NOT NULL, result TEXT NOT NULL,
 PRIMARY KEY(case_id,operation,key)
);
CREATE TABLE IF NOT EXISTS jobs (
 case_id TEXT NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
 job_id TEXT NOT NULL, payload TEXT NOT NULL, event_seq INTEGER NOT NULL,
 PRIMARY KEY(case_id,job_id)
);
CREATE TABLE IF NOT EXISTS snapshots (
 case_id TEXT NOT NULL, snapshot_id TEXT NOT NULL, entity_revision INTEGER NOT NULL,
 metadata TEXT NOT NULL, frozen_data TEXT NOT NULL, event_seq INTEGER NOT NULL,
 PRIMARY KEY(case_id,snapshot_id),
 FOREIGN KEY(case_id,snapshot_id,entity_revision) REFERENCES entities(case_id,entity_id,entity_revision)
);
CREATE TABLE IF NOT EXISTS artifacts (
 artifact_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, size INTEGER NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS entity_artifacts (
 case_id TEXT NOT NULL, entity_id TEXT NOT NULL, entity_revision INTEGER NOT NULL,
 artifact_id TEXT NOT NULL REFERENCES artifacts(artifact_id),
 PRIMARY KEY(case_id,entity_id,entity_revision,artifact_id),
 FOREIGN KEY(case_id,entity_id,entity_revision) REFERENCES entities(case_id,entity_id,entity_revision)
);
"""


def _hash(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _sqlite_error(exc: sqlite3.Error) -> ReviewError:
    if "locked" in str(exc).lower() or "busy" in str(exc).lower():
        return ReviewError("storage_busy", "The review store is busy.", retryable=True,
                           retry_after_ms=250, suggested_action="Retry the same idempotent request after a short delay.")
    return ReviewError("storage_error", "The review store could not complete the operation.",
                       suggested_action="Preserve the data directory and inspect the storage diagnostics.")


def _artifact_ids(value: Any, key: str = "") -> set[str]:
    result: set[str] = set()
    if isinstance(value, dict):
        for name, item in value.items():
            result.update(_artifact_ids(item, name))
    elif isinstance(value, list):
        for item in value:
            result.update(_artifact_ids(item, key))
    elif isinstance(value, str) and (key.endswith("artifact_id") or key.endswith("artifact_ids")):
        result.add(value)
    return result


def _atomic_method(method):
    """Keep a failed batch atomic even when its caller catches the exception."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        self._write()
        self._savepoint_index += 1
        name = f"review_operation_{self._savepoint_index}"
        before = deepcopy(self.case)
        self.connection.execute(f"SAVEPOINT {name}")
        try:
            result = method(self, *args, **kwargs)
            self.connection.execute(f"RELEASE SAVEPOINT {name}")
            return result
        except BaseException:
            self.connection.execute(f"ROLLBACK TO SAVEPOINT {name}")
            self.connection.execute(f"RELEASE SAVEPOINT {name}")
            self.case = before
            raise
    return wrapped


class Store:
    """One workspace's local SQLite/blob store; each call opens its own connection.

    ``transaction(case_id, expected_input_revision)`` yields a CaseTransaction.
    Use its methods for atomic multi-object edits. Read methods return copies.
    ``put_blob`` atomically writes bytes before a database reference is created.
    """

    def __init__(self, root: str | Path, *, busy_timeout_ms: int = 5000) -> None:
        self.root = Path(root).expanduser().resolve()
        # On Windows, 0o700 overrides the inherited ACL.
        directory_mode = 0o777 if os.name == "nt" else 0o700
        self.root.mkdir(parents=True, exist_ok=True, mode=directory_mode)
        self.db_path = self.root / "review.sqlite3"
        self.blob_root = self.root / "blobs"
        if self.blob_root.is_symlink() or self.db_path.is_symlink():
            raise ReviewError("policy_blocked", "Storage database and blob paths must not be symbolic links.")
        self.blob_root.mkdir(exist_ok=True, mode=directory_mode)
        self.busy_timeout_ms = busy_timeout_ms
        self._initialize()

    def _connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=self.busy_timeout_ms / 1000, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute(f"PRAGMA busy_timeout={int(self.busy_timeout_ms)}")
        return connection

    def _initialize(self) -> None:
        existed = self.db_path.exists() and self.db_path.stat().st_size > 0
        connection = self._connection()
        try:
            current = connection.execute("PRAGMA user_version").fetchone()[0]
            if current > SCHEMA_VERSION:
                raise ReviewError("unsupported_schema", "This data directory was created by a newer core.",
                                   suggested_action="Use a compatible newer core; do not downgrade this database.")
            if current < SCHEMA_VERSION and existed:
                backup = self.root / f"before-schema-{SCHEMA_VERSION}-{generate_id('backup')}.sqlite3"
                with closing(sqlite3.connect(backup)) as destination, destination:
                    connection.backup(destination)
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA synchronous=FULL")
            if current < SCHEMA_VERSION:
                connection.executescript("BEGIN IMMEDIATE;\n" + _SQL + f"\nPRAGMA user_version={SCHEMA_VERSION};\nCOMMIT;")
        except sqlite3.Error as exc:
            if connection.in_transaction:
                connection.rollback()
            raise _sqlite_error(exc) from exc
        finally:
            connection.close()

    @contextmanager
    def transaction(self, case_id: str, expected_input_revision: int | None = None) -> Iterator["CaseTransaction"]:
        """Serialize a short write and roll it back completely on any exception."""
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            tx = CaseTransaction(self, connection, case_id)
            if expected_input_revision is not None and tx.case["input_revision"] != expected_input_revision:
                raise ReviewError("revision_conflict", "The case input changed since it was read.",
                                   ["expected_input_revision"], suggested_action="Read the current case and review the changes before submitting again.")
            yield tx
            connection.commit()
        except sqlite3.Error as exc:
            connection.rollback()
            raise _sqlite_error(exc) from exc
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @contextmanager
    def _read(self, case_id: str) -> Iterator["CaseTransaction"]:
        connection = self._connection()
        try:
            connection.execute("BEGIN")
            yield CaseTransaction(self, connection, case_id, readonly=True)
        except sqlite3.Error as exc:
            raise _sqlite_error(exc) from exc
        finally:
            connection.rollback()
            connection.close()

    def create_case(self, idea: str, *, goal: str | None = None, policy: dict | None = None,
                    research_mode: str = "public_catalogs", case_id: str | None = None,
                    idempotency_key: str | None = None, request_id: str | None = None,
                    initial_entities: list[dict] | None = None, creation_payload: Any | None = None,
                    initial_validator: Callable[["CaseTransaction"], None] | None = None) -> dict:
        """Create case and initial input atomically, replaying its original result.

        ``creation_payload`` may hold the original semantic request before UUID
        assignment; it is the idempotency fingerprint when supplied. Initial
        entities use the normal batch shape and must share this explicit case ID.
        An application validator may check the initial batch within this same
        transaction. It never reruns when an original creation result is replayed.
        """
        if not isinstance(idea, str) or not idea.strip() or len(idea) > 12000:
            raise ReviewError("invalid_input", "An idea must contain 1–12000 characters.", ["idea"])
        if goal is not None and (not isinstance(goal, str) or not goal.strip() or len(goal) > 12000):
            raise ReviewError("invalid_input", "A goal must contain 1–12000 characters.", ["goal"])
        if policy is not None and not isinstance(policy, dict):
            raise ReviewError("invalid_input", "Case policy must be an object.", ["policy"])
        supplied_id = case_id
        case_id = case_id or generate_id("case")
        validate("Id", case_id)
        request = {"idea": idea, "goal": goal or idea, "policy": policy or {}, "research_mode": research_mode}
        request_hash = _hash(creation_payload if creation_payload is not None else
                             {**request, "initial_entities": initial_entities or []})
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = None
            if idempotency_key:
                row = connection.execute("SELECT * FROM case_creations WHERE idempotency_key=?", (idempotency_key,)).fetchone()
            if row is None and supplied_id:
                row = connection.execute("SELECT * FROM case_creations WHERE case_id=?", (case_id,)).fetchone()
            if row:
                if row["request_hash"] != request_hash or (supplied_id and row["case_id"] != supplied_id):
                    raise ReviewError("idempotency_conflict", "This case creation identity was used with different input.")
                connection.commit()
                return json.loads(row["result"])
            data = {
                "case_id": case_id, **request, "input_revision": 1, "event_seq": 1,
                "phase": "intake", "run_status": "active", "preparation_status": "draft",
                "decision_ref": None, "pending_review_refs": [], "active_job_ids": [],
                "last_material_event_seq": 1, "change_review_required": False,
                "created_at": utc_now(),
            }
            validate("CaseState", {name: data[name] for name in _STATE_FIELDS})
            connection.execute("INSERT INTO cases VALUES(?,?,?,?)", (case_id, 1, 1, canonical_json(data)))
            connection.execute("INSERT INTO events VALUES(?,?,?,?,?)", (case_id, 1, "case_created", canonical_json(request), utc_now()))
            if initial_entities:
                if any(item.get("kind") not in {"Requirement", "Assumption"} for item in initial_entities):
                    raise ReviewError("invalid_input", "Initial case input can contain requirements and assumptions only.")
                transaction = CaseTransaction(self, connection, case_id)
                transaction.put_entities(initial_entities)
                if initial_validator is not None:
                    initial_validator(transaction)
                transaction.case["last_material_event_seq"] = transaction.case["event_seq"]
                transaction._persist_case()
                data = deepcopy(transaction.case)
            connection.execute("INSERT INTO case_creations VALUES(?,?,?,?)", (case_id, request_hash, idempotency_key, canonical_json(data)))
            connection.commit()
            return data
        except sqlite3.Error as exc:
            connection.rollback()
            raise _sqlite_error(exc) from exc
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_case(self, case_id: str) -> dict:
        with self._read(case_id) as tx:
            return deepcopy(tx.case)

    def close(self) -> None:
        """Compatibility lifecycle hook; every connection is already scoped."""

    def list_cases(self) -> list[dict]:
        connection = self._connection()
        try:
            return [json.loads(row[0]) for row in connection.execute("SELECT payload FROM cases ORDER BY case_id")]
        finally:
            connection.close()

    def get_entity(self, case_id: str, ref: dict | str, kind: str | None = None,
                   *, as_of_event_seq: int | None = None) -> dict:
        with self._read(case_id) as tx:
            return tx.get_entity(ref, kind, as_of_event_seq=as_of_event_seq)

    def list_entities(self, case_id: str, kind: str | None = None, *, latest: bool = True,
                      as_of_event_seq: int | None = None) -> list[dict]:
        with self._read(case_id) as tx:
            return tx.list_entities(kind, latest=latest, as_of_event_seq=as_of_event_seq)

    def get_snapshot(self, case_id: str, snapshot_id: str) -> dict:
        with self._read(case_id) as tx:
            return tx.get_snapshot(snapshot_id)

    def get_job(self, case_id: str, job_id: str) -> dict:
        with self._read(case_id) as tx:
            return tx.get_job(job_id)

    def list_jobs(self, case_id: str) -> list[dict]:
        with self._read(case_id) as tx:
            return tx.list_jobs()

    def events(self, case_id: str, *, after: int = 0, limit: int = 1000) -> list[dict]:
        if after < 0 or not 1 <= limit <= 10000:
            raise ReviewError("invalid_input", "Invalid event cursor or limit.")
        with self._read(case_id) as tx:
            rows = tx.connection.execute(
                "SELECT * FROM events WHERE case_id=? AND event_seq>? ORDER BY event_seq LIMIT ?", (case_id, after, limit))
            return [{"event_seq": row["event_seq"], "kind": row["kind"], "data": json.loads(row["payload"]),
                     "created_at": row["created_at"]} for row in rows]

    def _write_blob_file(self, content: bytes) -> tuple[str, int]:
        if not isinstance(content, bytes):
            raise ReviewError("invalid_input", "Blob content must be bytes.")
        digest = hashlib.sha256(content).hexdigest()
        target = self.blob_root / digest
        if target.is_symlink():
            raise ReviewError("policy_blocked", "Blob paths must not be symbolic links.")
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
                raise ReviewError("storage_corrupt", "A stored blob failed its content hash check.")
            return digest, len(content)
        descriptor, temporary = tempfile.mkstemp(prefix=".pending-", dir=self.blob_root)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
            if os.name == "posix":
                directory = os.open(self.blob_root, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return digest, len(content)

    def _register_blob(self, connection: sqlite3.Connection, digest: str, size: int) -> dict:
        row = connection.execute("SELECT * FROM artifacts WHERE sha256=?", (digest,)).fetchone()
        if row is None:
            artifact_id = generate_id("blob")
            connection.execute("INSERT INTO artifacts VALUES(?,?,?,?)", (artifact_id, digest, size, utc_now()))
        else:
            artifact_id = row["artifact_id"]
        return {"artifact_id": artifact_id, "sha256": digest, "size": size}

    def put_blob(self, content: bytes) -> dict:
        """Persist bytes atomically; call outside an existing transaction."""
        digest, size = self._write_blob_file(content)
        connection = self._connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            result = self._register_blob(connection, digest, size)
            connection.commit()
            return result
        except sqlite3.Error as exc:
            connection.rollback()
            raise _sqlite_error(exc) from exc
        finally:
            connection.close()

    def _blob_info(self, connection: sqlite3.Connection, artifact_id: str) -> dict:
        row = connection.execute("SELECT * FROM artifacts WHERE artifact_id=?", (artifact_id,)).fetchone()
        if row is None:
            raise ReviewError("missing_reference", f"Unknown artifact: {artifact_id}.")
        return dict(row)

    def blob_info(self, artifact_id: str) -> dict:
        connection = self._connection()
        try:
            return self._blob_info(connection, artifact_id)
        finally:
            connection.close()

    def _read_blob(self, info: dict) -> bytes:
        if not isinstance(info.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", info["sha256"]):
            raise ReviewError("storage_corrupt", "An artifact has an invalid content-addressed path.")
        path = self.blob_root / info["sha256"]
        if path.is_symlink() or not path.is_file():
            raise ReviewError("storage_corrupt", "An artifact's blob is missing or unsafe.")
        data = path.read_bytes()
        if len(data) != info["size"] or hashlib.sha256(data).hexdigest() != info["sha256"]:
            raise ReviewError("storage_corrupt", "An artifact failed its content hash check.")
        return data

    def read_blob(self, artifact_id: str) -> bytes:
        return self._read_blob(self.blob_info(artifact_id))

    def backup(self, destination: str | Path) -> Path:
        """Create a new consistent database+blob backup; never overwrite a path."""
        target = Path(destination).expanduser().absolute()
        if target.exists() or target.is_symlink():
            raise ReviewError("policy_blocked", "Backup destination already exists.")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix=".review-backup-", dir=target.parent))
        connection = self._connection()
        try:
            with closing(sqlite3.connect(temporary / "review.sqlite3")) as output, output:
                connection.backup(output)
                artifacts = output.execute("SELECT artifact_id,sha256,size FROM artifacts").fetchall()
                output.execute("PRAGMA journal_mode=DELETE")
            (temporary / "blobs").mkdir()
            for artifact_id, digest, size in artifacts:
                data = self._read_blob({"sha256": digest, "size": size})
                (temporary / "blobs" / digest).write_bytes(data)
            (temporary / "backup.json").write_text(canonical_json({
                "schema_version": SCHEMA_VERSION, "created_at": utc_now(), "artifacts": len(artifacts),
            }), encoding="utf-8")
            if target.exists():
                raise ReviewError("policy_blocked", "Backup destination appeared during backup.")
            temporary.rename(target)
            return target
        finally:
            connection.close()
            if temporary.exists():
                shutil.rmtree(temporary)

    @classmethod
    def restore(cls, backup: str | Path, destination: str | Path) -> "Store":
        """Restore a verified backup into a new directory, leaving originals intact."""
        source, target = Path(backup).resolve(), Path(destination).absolute()
        if target.exists() or target.is_symlink():
            raise ReviewError("policy_blocked", "Restore destination must be a new directory.")
        if not (source / "backup.json").is_file() or not (source / "review.sqlite3").is_file():
            raise ReviewError("invalid_input", "The source is not a review backup.")
        if (source / "review.sqlite3").is_symlink() or (source / "blobs").is_symlink():
            raise ReviewError("policy_blocked", "Backup database and blob directory must not be symbolic links.")
        manifest = json.loads((source / "backup.json").read_text(encoding="utf-8"))
        if manifest.get("schema_version") != SCHEMA_VERSION:
            raise ReviewError("unsupported_schema", "This backup needs a different core schema version.")
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix=".review-restore-", dir=target.parent))
        try:
            shutil.copyfile(source / "review.sqlite3", temporary / "review.sqlite3")
            (temporary / "blobs").mkdir()
            with closing(sqlite3.connect(temporary / "review.sqlite3")) as connection, connection:
                if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ReviewError("storage_corrupt", "Backup database integrity check failed.")
                if connection.execute("PRAGMA foreign_key_check").fetchone() is not None:
                    raise ReviewError("storage_corrupt", "Backup contains invalid references.")
                for digest, size in connection.execute("SELECT sha256,size FROM artifacts"):
                    if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                        raise ReviewError("storage_corrupt", "Backup artifact path is not a SHA-256 content address.")
                    path = source / "blobs" / digest
                    if path.is_symlink() or not path.is_file():
                        raise ReviewError("storage_corrupt", "Backup is missing a safe artifact.")
                    data = path.read_bytes()
                    if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                        raise ReviewError("storage_corrupt", "Backup artifact hash mismatch.")
                    (temporary / "blobs" / digest).write_bytes(data)
            temporary.rename(target)
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)
        return cls(target)


class CaseTransaction:
    """Case-scoped transaction. EntityRefs never resolve in a different case."""

    def __init__(self, store: Store, connection: sqlite3.Connection, case_id: str, *, readonly: bool = False) -> None:
        self.store, self.connection, self.case_id, self.readonly = store, connection, case_id, readonly
        self._savepoint_index = 0
        row = connection.execute("SELECT * FROM cases WHERE case_id=?", (case_id,)).fetchone()
        if row is None:
            raise ReviewError("missing_reference", f"Unknown review case: {case_id}.")
        self.case = json.loads(row["payload"])
        self.case.update(input_revision=row["input_revision"], event_seq=row["event_seq"])

    def _write(self) -> None:
        if self.readonly:
            raise ReviewError("access_denied", "A read transaction cannot mutate the review store.")

    def _persist_case(self) -> None:
        validate("CaseState", {key: self.case[key] for key in _STATE_FIELDS})
        self.connection.execute("UPDATE cases SET input_revision=?, event_seq=?, payload=? WHERE case_id=?", (
            self.case["input_revision"], self.case["event_seq"], canonical_json(self.case), self.case_id,
        ))

    def append_event(self, kind: str, data: dict) -> int:
        self._write()
        if not isinstance(kind, str) or not kind:
            raise ReviewError("invalid_input", "An event kind is required.")
        self.case["event_seq"] += 1
        sequence = self.case["event_seq"]
        self.connection.execute("INSERT INTO events VALUES(?,?,?,?,?)", (
            self.case_id, sequence, kind, canonical_json(data), utc_now(),
        ))
        self._persist_case()
        return sequence

    def count_events(self, kind: str) -> int:
        """Count this case's events of one kind, including failures and retries."""
        return self.connection.execute("SELECT COUNT(*) FROM events WHERE case_id=? AND kind=?",
                                       (self.case_id, kind)).fetchone()[0]

    def event_data(self, kind: str) -> list[dict]:
        """Read ordered audit payloads for one event kind in this transaction."""
        return [json.loads(row[0]) for row in self.connection.execute(
            "SELECT payload FROM events WHERE case_id=? AND kind=? ORDER BY event_seq", (self.case_id, kind),
        )]

    def artifact_ids_for_case(self) -> set[str]:
        """Collect distinct historical artifacts, including retained raw sources.

        Report snapshots and prior entity versions stay in entity_artifacts.
        Source/job observation events retain blobs not represented by a current
        read object. This method does not treat an arbitrary event as ownership.
        """
        identifiers = {row[0] for row in self.connection.execute(
            "SELECT DISTINCT artifact_id FROM entity_artifacts WHERE case_id=?", (self.case_id,),
        )}
        for kind in ("source_artifacts", "job_recorded"):
            for event in self.event_data(kind):
                identifiers.update(_artifact_ids(event))
        for job in self.list_jobs():
            identifiers.update(_artifact_ids(job))
        return identifiers

    def assert_artifact_in_case(self, artifact_id: str) -> None:
        """Require acquisition provenance in this case before using an input.

        A random globally stored blob, an experiment's assertion or another
        case's source does not authorize reading it as this case's input.
        """
        self.store._blob_info(self.connection, artifact_id)
        row = self.connection.execute(
            "SELECT 1 FROM entity_artifacts a JOIN entities e ON e.case_id=a.case_id "
            "AND e.entity_id=a.entity_id AND e.entity_revision=a.entity_revision "
            "WHERE a.case_id=? AND a.artifact_id=? AND e.kind='SourceReceipt' LIMIT 1",
            (self.case_id, artifact_id),
        ).fetchone()
        if row is not None:
            return
        if any(artifact_id in _artifact_ids(event) for event in self.event_data("source_artifacts")):
            return
        raise ReviewError("missing_reference", "Artifact was not acquired or imported into this case.",
                           suggested_action="Explicitly acquire or import the input in this case before using it.")

    def update_case(self, **fields: Any) -> dict:
        """Update derived case state only; input changes require bump_input."""
        self._write()
        extra = set(fields) - _PROJECTION_CASE_FIELDS
        if extra:
            raise ReviewError("invalid_input", "Use bump_input to change case input.", sorted(extra))
        if "last_material_event_seq" in fields and (
            type(fields["last_material_event_seq"]) is not int or
            not 0 <= fields["last_material_event_seq"] <= self.case["event_seq"]
        ):
            raise ReviewError("invalid_input", "Material event sequence must refer to an existing event.")
        if "change_review_required" in fields and type(fields["change_review_required"]) is not bool:
            raise ReviewError("invalid_input", "change_review_required must be a boolean.")
        proposed = {**self.case, **deepcopy(fields)}
        validate("CaseState", {key: proposed[key] for key in _STATE_FIELDS})
        self._check_refs(fields)
        self.case = proposed
        self.append_event("case_state_changed", fields)
        return deepcopy(self.case)

    def bump_input(self, changes: dict) -> dict:
        """Increment input_revision once; extra keys record requirement/assumption edits."""
        self._write()
        canonical_json(changes)
        for key in ("goal", "idea"):
            if key in changes and (not isinstance(changes[key], str) or not changes[key].strip()):
                raise ReviewError("invalid_input", f"{key} must be nonempty text.")
        if "policy" in changes and not isinstance(changes["policy"], dict):
            raise ReviewError("invalid_input", "Policy must be an object.")
        self.case.update({key: deepcopy(changes[key]) for key in ("goal", "idea", "policy") if key in changes})
        self.case["input_revision"] += 1
        self.append_event("case_input_changed", changes)
        return deepcopy(self.case)

    def _cutoff(self, value: int | None) -> int:
        cutoff = self.case["event_seq"] if value is None else value
        if isinstance(cutoff, bool) or not isinstance(cutoff, int) or not 0 <= cutoff <= self.case["event_seq"]:
            raise ReviewError("invalid_input", "The event cutoff is outside this case's history.")
        return cutoff

    def _row(self, ref: dict | str, *, as_of_event_seq: int | None = None) -> sqlite3.Row:
        cutoff = self._cutoff(as_of_event_seq)
        if isinstance(ref, str):
            row = self.connection.execute(
                "SELECT e.* FROM entity_lifecycle l JOIN entities e ON e.case_id=l.case_id AND e.entity_id=l.entity_id "
                "AND e.entity_revision=l.entity_revision WHERE l.case_id=? AND l.entity_id=? AND l.event_seq=("
                "SELECT MAX(event_seq) FROM entity_lifecycle WHERE case_id=? AND entity_id=? AND event_seq<=?) AND l.active=1",
                (self.case_id, ref, self.case_id, ref, cutoff),
            ).fetchone()
        else:
            validate("EntityRef", ref)
            row = self.connection.execute(
                "SELECT * FROM entities WHERE case_id=? AND entity_id=? AND entity_revision=? AND created_event_seq<=?",
                (self.case_id, ref["id"], ref["entity_revision"], cutoff),
            ).fetchone()
        if row is None:
            raise ReviewError("missing_reference", "Entity or exact revision is not present in this case.",
                               suggested_action="Use an existing reference from the current case; references do not cross cases.")
        return row

    def _projection(self, row: sqlite3.Row, cutoff: int) -> dict:
        record = self.connection.execute(
            "SELECT payload FROM projections WHERE case_id=? AND entity_id=? AND entity_revision=? AND event_seq<=? "
            "ORDER BY event_seq DESC LIMIT 1", (self.case_id, row["entity_id"], row["entity_revision"], cutoff),
        ).fetchone()
        return json.loads(record[0]) if record else {}

    def get_entity(self, ref: dict | str, kind: str | None = None, *, as_of_event_seq: int | None = None) -> dict:
        cutoff = self._cutoff(as_of_event_seq)
        row = self._row(ref, as_of_event_seq=cutoff)
        if kind is not None and row["kind"] != kind:
            raise ReviewError("version_mismatch", f"Expected {kind}, found {row['kind']}.")
        return read_payload(row["kind"], json.loads(row["content"]), self._projection(row, cutoff), cutoff)

    def entity_kind(self, ref: dict | str) -> str:
        return self._row(ref)["kind"]

    def list_entities(self, kind: str | None = None, *, latest: bool = True,
                      as_of_event_seq: int | None = None) -> list[dict]:
        cutoff = self._cutoff(as_of_event_seq)
        if latest:
            rows = self.connection.execute(
                "SELECT e.* FROM entity_lifecycle l JOIN entities e ON e.case_id=l.case_id AND e.entity_id=l.entity_id "
                "AND e.entity_revision=l.entity_revision WHERE l.case_id=? AND l.active=1 AND l.event_seq=("
                "SELECT MAX(l2.event_seq) FROM entity_lifecycle l2 WHERE l2.case_id=l.case_id AND l2.entity_id=l.entity_id "
                "AND l2.event_seq<=?) ORDER BY e.created_event_seq", (self.case_id, cutoff),
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM entities WHERE case_id=? AND created_event_seq<=? ORDER BY created_event_seq", (self.case_id, cutoff),
            ).fetchall()
        return [{"kind": row["kind"], "payload": read_payload(row["kind"], json.loads(row["content"]),
                  self._projection(row, cutoff), cutoff)} for row in rows if kind is None or row["kind"] == kind]

    def _check_refs(self, payload: Any, allowed: set[tuple[str, int]] | None = None) -> None:
        for ref in extract_refs(payload):
            if allowed and (ref["id"], ref["entity_revision"]) in allowed:
                continue
            self._row(ref)

    def _check_artifacts(self, payload: dict) -> set[str]:
        artifact_ids = _artifact_ids(payload)
        for artifact_id in artifact_ids:
            info = self.store._blob_info(self.connection, artifact_id)
            self.store._read_blob(info)
        return artifact_ids

    def put_entity(self, kind: str, payload: dict, expected_entity_revision: int | None = None,
                   *, authority: str = "host") -> dict:
        return self.put_entities([{"kind": kind, "payload": payload,
                                   "expected_entity_revision": expected_entity_revision}], authority=authority)[0]

    @_atomic_method
    def put_entities(self, items: list[dict], *, authority: str = "host") -> list[dict]:
        """Write an atomic batch, allowing forward references within that batch."""
        self._write()
        if not items:
            return []
        prepared, identities = [], set()
        for item in items:
            kind, supplied = item["kind"], item["payload"]
            full = validate_submission(kind, supplied, authority=authority)
            if full.get("case_id") != self.case_id or "id" not in full or "entity_revision" not in full:
                raise ReviewError("invalid_input", "An entity write needs this case ID, entity ID and revision.")
            if full["id"] in identities:
                raise ReviewError("invalid_input", "An atomic batch cannot revise the same entity twice.")
            identities.add(full["id"])
            head = self.connection.execute("SELECT * FROM entity_heads WHERE case_id=? AND entity_id=?",
                                           (self.case_id, full["id"])).fetchone()
            expected = item.get("expected_entity_revision")
            old_revision = head["entity_revision"] if head else 0
            stale = (head and expected != old_revision) or (not head and expected not in {None, 0})
            if not stale and head and (head["kind"] != kind or not head["active"]):
                raise ReviewError("version_mismatch", "An entity cannot change kind or silently restore a removed identity.")
            if stale or full["entity_revision"] != old_revision + 1:
                raise ReviewError(
                    "revision_conflict",
                    f"Entity {full['id']} is at revision {old_revision}; send entity_revision {old_revision + 1} "
                    f"(expected_entity_revision {old_revision}) for new content.",
                    ["expected_entity_revision", "entity_revision"],
                    details={"revision": {"entity_id": full["id"], "current_entity_revision": old_revision,
                                          "expected_entity_revision": expected}},
                )
            content = content_payload(kind, full)
            if kind == "SourceReceipt" and content.get("content_artifact_id") and content.get("normalized_sha256"):
                info = self.store._blob_info(self.connection, content["content_artifact_id"])
                if info["sha256"] != content["normalized_sha256"]:
                    raise ReviewError("invalid_input", "Receipt normalized hash does not match its content artifact.")
            prepared.append((kind, full, content, self._check_artifacts(content)))
        allowed = {(full["id"], full["entity_revision"]) for _, full, _, _ in prepared}
        for _, _, content, _ in prepared:
            self._check_refs(content, allowed)
        for kind, full, content, artifacts in prepared:
            ref = {"id": full["id"], "entity_revision": full["entity_revision"]}
            sequence = self.append_event("entity_written", {"kind": kind, "ref": ref, "authority": authority})
            self.connection.execute("INSERT INTO entities VALUES(?,?,?,?,?,?)", (
                self.case_id, full["id"], full["entity_revision"], kind, canonical_json(content), sequence,
            ))
            self.connection.execute("INSERT INTO entity_heads VALUES(?,?,?,?,1,?) ON CONFLICT(case_id,entity_id) "
                                    "DO UPDATE SET entity_revision=excluded.entity_revision,event_seq=excluded.event_seq", (
                                        self.case_id, full["id"], full["entity_revision"], kind, sequence,
                                    ))
            self.connection.execute("INSERT INTO entity_lifecycle VALUES(?,?,?,?,1)", (
                self.case_id, full["id"], full["entity_revision"], sequence,
            ))
            if kind in PROJECTION_FIELDS:
                projection = {key: full[key] for key in PROJECTION_FIELDS[kind] if key != "projection_event_seq"}
                self.connection.execute("INSERT INTO projections VALUES(?,?,?,?,?)", (
                    self.case_id, full["id"], full["entity_revision"], sequence, canonical_json(projection),
                ))
            for target in extract_refs(content):
                self.connection.execute("INSERT INTO dependencies VALUES(?,?,?,?,?)", (
                    self.case_id, full["id"], full["entity_revision"], target["id"], target["entity_revision"],
                ))
            for artifact_id in artifacts:
                self.connection.execute("INSERT INTO entity_artifacts VALUES(?,?,?,?)", (
                    self.case_id, full["id"], full["entity_revision"], artifact_id,
                ))
        for graph_kind in {kind for kind, _, _, _ in prepared} & {"PlanTask", "Capability"}:
            entries = self.list_entities(graph_kind)
            graph = {entry["payload"]["id"]: [ref["id"] for ref in entry["payload"]["depends_on"]] for entry in entries}
            check_acyclic(graph)
        return [self.get_entity({"id": full["id"], "entity_revision": full["entity_revision"]}) for _, full, _, _ in prepared]

    def set_projection(self, ref: dict, patch: dict) -> dict:
        """Append server-derived state without changing immutable entity_revision."""
        self._write()
        row = self._row(ref)
        allowed = PROJECTION_FIELDS.get(row["kind"], frozenset()) - {"projection_event_seq"}
        if not patch or set(patch) - allowed:
            raise ReviewError("invalid_input", "Projection patches may only set derived fields for this kind.")
        self._check_refs(patch)
        projected = {**self._projection(row, self.case["event_seq"]), **deepcopy(patch)}
        read_payload(row["kind"], json.loads(row["content"]), projected, self.case["event_seq"])
        sequence = self.append_event("projection_changed", {"ref": ref, "fields": sorted(patch)})
        self.connection.execute("INSERT INTO projections VALUES(?,?,?,?,?)", (
            self.case_id, row["entity_id"], row["entity_revision"], sequence, canonical_json(projected),
        ))
        return self.get_entity(ref)

    def remove_entity(self, ref: dict) -> None:
        """Remove only the current identity from future lists, preserving history."""
        self._write()
        row = self._row(ref)
        head = self.connection.execute("SELECT * FROM entity_heads WHERE case_id=? AND entity_id=?",
                                       (self.case_id, ref["id"])).fetchone()
        if not head["active"] or head["entity_revision"] != ref["entity_revision"]:
            raise ReviewError("revision_conflict", "Only the current active entity revision can be removed.")
        sequence = self.append_event("entity_removed", {"ref": ref, "kind": row["kind"]})
        self.connection.execute("UPDATE entity_heads SET active=0,event_seq=? WHERE case_id=? AND entity_id=?",
                                (sequence, self.case_id, ref["id"]))
        self.connection.execute("INSERT INTO entity_lifecycle VALUES(?,?,?,?,0)", (
            self.case_id, ref["id"], ref["entity_revision"], sequence,
        ))

    def dependencies(self, ref: dict, *, transitive: bool = False) -> list[dict]:
        self._row(ref)
        return self._walk_refs(ref, reverse=False, transitive=transitive)

    def dependents(self, ref: dict, *, transitive: bool = True) -> list[dict]:
        self._row(ref)
        return self._walk_refs(ref, reverse=True, transitive=transitive)

    def _walk_refs(self, ref: dict, *, reverse: bool, transitive: bool) -> list[dict]:
        seed = (ref["id"], ref["entity_revision"])
        pending, seen, result = [seed], {seed}, []
        while pending:
            identity, revision = pending.pop(0)
            if reverse:
                rows = self.connection.execute(
                    "SELECT d.entity_id,d.entity_revision FROM dependencies d JOIN entity_heads h "
                    "ON h.case_id=d.case_id AND h.entity_id=d.entity_id AND h.entity_revision=d.entity_revision "
                    "WHERE d.case_id=? AND d.target_id=? AND d.target_revision=? AND h.active=1",
                    (self.case_id, identity, revision),
                ).fetchall()
            else:
                rows = self.connection.execute("SELECT target_id,target_revision FROM dependencies WHERE case_id=? "
                                               "AND entity_id=? AND entity_revision=?", (self.case_id, identity, revision)).fetchall()
            for row in rows:
                target = (row[0], row[1])
                if target not in seen:
                    result.append({"id": target[0], "entity_revision": target[1]})
                    seen.add(target)
                    if transitive:
                        pending.append(target)
        return result

    def idempotency_get(self, operation: str, key: str, payload: Any) -> Any | None:
        if not operation or not key:
            raise ReviewError("invalid_input", "An operation and idempotency key are required.")
        row = self.connection.execute("SELECT * FROM idempotency WHERE case_id=? AND operation=? AND key=?",
                                       (self.case_id, operation, key)).fetchone()
        if row is None:
            return None
        if row["request_hash"] != _hash(payload):
            raise ReviewError("idempotency_conflict", "This idempotency key was used with different input.")
        return json.loads(row["result"])

    def idempotency_put(self, operation: str, key: str, payload: Any, result: Any) -> None:
        self._write()
        prior = self.idempotency_get(operation, key, payload)
        if prior is not None:
            if canonical_json(prior) != canonical_json(result):
                raise ReviewError("idempotency_conflict", "A stored operation result cannot be replaced.")
            return
        self.connection.execute("INSERT INTO idempotency VALUES(?,?,?,?,?)", (
            self.case_id, operation, key, _hash(payload), canonical_json(result),
        ))

    def put_blob(self, content: bytes) -> dict:
        """Persist/register bytes using this transaction (for small artifacts)."""
        self._write()
        digest, size = self.store._write_blob_file(content)
        return self.store._register_blob(self.connection, digest, size)

    def read_blob(self, artifact_id: str) -> bytes:
        return self.store._read_blob(self.store._blob_info(self.connection, artifact_id))

    def put_job(self, job_id: str, data: dict) -> dict:
        """Record observed job state. The runner owns execution success claims."""
        self._write()
        validate("Id", job_id)
        if data.get("case_id", self.case_id) != self.case_id or data.get("job_id", job_id) != job_id:
            raise ReviewError("invalid_input", "Job identity or case does not match.")
        result = {**deepcopy(data), "case_id": self.case_id, "job_id": job_id}
        self._check_refs(result)
        sequence = self.append_event("job_recorded", {"job_id": job_id, "state": result})
        self.connection.execute("INSERT INTO jobs VALUES(?,?,?,?) ON CONFLICT(case_id,job_id) "
                                "DO UPDATE SET payload=excluded.payload,event_seq=excluded.event_seq", (
                                    self.case_id, job_id, canonical_json(result), sequence,
                                ))
        return result

    def get_job(self, job_id: str) -> dict:
        row = self.connection.execute("SELECT payload FROM jobs WHERE case_id=? AND job_id=?", (self.case_id, job_id)).fetchone()
        if row is None:
            raise ReviewError("missing_reference", "Job is not present in this case.")
        return json.loads(row[0])

    def list_jobs(self) -> list[dict]:
        return [json.loads(row[0]) for row in self.connection.execute("SELECT payload FROM jobs WHERE case_id=? ORDER BY event_seq", (self.case_id,))]

    @_atomic_method
    def save_snapshot(self, snapshot_payload: dict, frozen_data: dict) -> dict:
        """Store an immutable report and its complete read projection, atomically."""
        self._write()
        validate("ReportSnapshot", snapshot_payload)
        basis = snapshot_payload["basis"]
        if basis["input_revision"] != self.case["input_revision"] or basis["captured_event_seq"] > self.case["event_seq"]:
            raise ReviewError("stale_basis", "Report snapshot basis does not match current input or existing events.")
        self._check_refs(snapshot_payload)
        for item in snapshot_payload["blob_manifest"]:
            if self.store._blob_info(self.connection, item["artifact_id"])["sha256"] != item["sha256"]:
                raise ReviewError("invalid_input", "Snapshot manifest hash does not match its stored artifact.")
        for ref in basis["entity_refs"]:
            head = self.connection.execute("SELECT entity_revision,active FROM entity_heads WHERE case_id=? AND entity_id=?",
                                           (self.case_id, ref["id"])).fetchone()
            if not head or not head["active"] or head["entity_revision"] != ref["entity_revision"]:
                raise ReviewError("stale_basis", "A report dependency was replaced or removed before export.")
        if self.connection.execute("SELECT 1 FROM snapshots WHERE case_id=? AND snapshot_id=?",
                                   (self.case_id, snapshot_payload["id"])).fetchone():
            raise ReviewError("revision_conflict", "Report snapshots are immutable; create a new snapshot.")
        stored = self.put_entity("ReportSnapshot", snapshot_payload, authority="core")
        self.connection.execute("INSERT INTO snapshots VALUES(?,?,?,?,?,?)", (
            self.case_id, stored["id"], stored["entity_revision"], canonical_json(stored),
            canonical_json(frozen_data), self.case["event_seq"],
        ))
        return {"metadata": stored, "frozen_data": deepcopy(frozen_data)}

    def get_snapshot(self, snapshot_id: str) -> dict:
        row = self.connection.execute("SELECT * FROM snapshots WHERE case_id=? AND snapshot_id=?",
                                       (self.case_id, snapshot_id)).fetchone()
        if row is None:
            raise ReviewError("missing_reference", "Report snapshot is not present in this case.")
        return {"metadata": json.loads(row["metadata"]), "frozen_data": json.loads(row["frozen_data"])}
