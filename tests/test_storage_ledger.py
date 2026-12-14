"""Persistence tests cover failure/redo boundaries and immutable history."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import sqlite3
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import call, patch

import pytest

from technical_review.domain import ReviewError, generate_id, utc_now
from technical_review.storage import Store


def reference(value):
    return {"id": value["id"], "entity_revision": value["entity_revision"]}


def requirement(case_id, **updates):
    return {
        "id": generate_id("req"), "entity_revision": 1, "case_id": case_id,
        "text": "Must work in the declared environment", "strength": "hard", "value_status": "confirmed",
        "origin": "user_statement", "confirmation": "explicit", "scope": {"kind": "case", "entity_ids": []},
        "predicate": "Works in declared environment", "decision_impact": "blocking",
        "impact_reason": "Deployment depends on this", "source_refs": [], **updates,
    }


def capability(case_id, **updates):
    return {"id": generate_id("cap"), "entity_revision": 1, "case_id": case_id, "name": "Search",
            "boundary": "Search current documents", "inputs": ["Question"], "outputs": ["Source passages"],
            "depends_on": [], "requirement_refs": [], **updates}


def claim(case_id, **updates):
    return {"id": generate_id("claim"), "entity_revision": 1, "case_id": case_id,
            "statement": "Current support is unknown", "kind": "unknown", "subject_refs": [],
            "applies_when": "Declared environment", "evidence_status": "unresolved", "source_anchors": [],
            "experiment_run_refs": [], "contradiction_refs": [], "limitations": ["Not measured"], **updates}


def source(case_id, **updates):
    return {"id": generate_id("source"), "entity_revision": 1, "case_id": case_id,
            "provenance": "core_observed", "origin_input_revision": 1, "observed_at": utc_now(),
            "request_url": "https://example.org/source", "final_url": "https://example.org/source",
            "acquisition_status": "unavailable", "content_kind": "text", "raw_sha256": None,
            "normalized_sha256": None, "extractor_version": None, "content_artifact_id": None,
            "coverage": "No source content acquired", "truncated": False, "version_scope": "Unknown",
            "limitations": ["Network unavailable"], **updates}


def decision(case_id, event_seq, **updates):
    return {"id": generate_id("decision"), "entity_revision": 1, "case_id": case_id,
            "basis": {"input_revision": 1, "captured_event_seq": event_seq, "entity_refs": []},
            "recommendation_type": "defer", "scope": "Declared idea", "next_action_horizon": "Next review",
            "rationale": "Wait for necessary input", "selected_solution_ref": None, "decisive_requirement_refs": [],
            "evidence_claim_refs": [], "unresolved_issues": [], "next_actions": [], "allowed_next_actions": [],
            "gated_actions": [], "gate_conditions": [], "revisit_triggers": ["Required input is available"],
            "search_and_execution_limitations": ["No actual execution"], **updates}


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "store")


@pytest.fixture
def case(store):
    return store.create_case("Review a searchable document service")


@pytest.mark.parametrize(("platform", "mode"), [("nt", 0o777), ("posix", 0o700)])
def test_store_directory_modes(tmp_path, monkeypatch, platform, mode):
    monkeypatch.setattr("technical_review.storage.sqlite.os", SimpleNamespace(name=platform))
    monkeypatch.setattr(Store, "_initialize", lambda self: None)
    root = tmp_path.resolve() / ".tech-review"
    with patch.object(Path, "mkdir", autospec=True) as mkdir:
        Store(root)
    assert mkdir.call_args_list == [
        call(root, parents=True, exist_ok=True, mode=mode),
        call(root / "blobs", exist_ok=True, mode=mode),
    ]


def test_creation_replays_original_result_and_rejects_different_semantics(store):
    original = store.create_case("Idea", idempotency_key="create-once", creation_payload={"idea": "Idea", "requirements": []})
    repeated = store.create_case("Idea", idempotency_key="create-once", creation_payload={"idea": "Idea", "requirements": []})
    assert repeated == original
    with pytest.raises(ReviewError) as error:
        store.create_case("Idea", idempotency_key="create-once", creation_payload={"idea": "Idea", "requirements": ["Offline"]})
    assert error.value.code == "idempotency_conflict"
    assert len(store.list_cases()) == 1


def test_case_creation_and_initial_requirements_are_atomic(store):
    identity = generate_id("case")
    invalid = requirement(identity, source_refs=[{"id": generate_id("source"), "entity_revision": 1}])
    with pytest.raises(ReviewError):
        store.create_case("Idea", case_id=identity, initial_entities=[{"kind": "Requirement", "payload": invalid}])
    assert store.list_cases() == []
    valid = requirement(identity)
    created = store.create_case("Idea", case_id=identity, initial_entities=[{"kind": "Requirement", "payload": valid}])
    assert created["input_revision"] == 1
    assert store.get_entity(identity, reference(valid)) == valid


def test_transaction_failure_preserves_input_and_history(store, case):
    with pytest.raises(RuntimeError):
        with store.transaction(case["case_id"], 1) as tx:
            tx.bump_input({"goal": "Changed goal"})
            tx.put_entity("Requirement", requirement(case["case_id"]))
            raise RuntimeError("simulated failure before commit")
    assert store.get_case(case["case_id"]) == case
    assert store.list_entities(case["case_id"]) == []
    assert len(store.events(case["case_id"])) == 1


@pytest.mark.parametrize(("expected", "revision"), [(0, 2), (1, 3)])
def test_entity_conflict_reports_current_and_next_revision(store, case, expected, revision):
    item = requirement(case["case_id"])
    with store.transaction(case["case_id"]) as tx:
        tx.put_entity("Requirement", item)
        with pytest.raises(ReviewError) as error:
            tx.put_entity("Requirement", {**item, "entity_revision": revision}, expected)
    assert error.value.code == "revision_conflict"
    assert error.value.field_paths == ["expected_entity_revision", "entity_revision"]
    assert f"Entity {item['id']} is at revision 1" in error.value.message
    assert "send entity_revision 2" in error.value.message
    assert error.value.details["revision"] == {"entity_id": item["id"], "current_entity_revision": 1,
                                   "expected_entity_revision": expected}


def test_stale_input_cannot_overwrite_new_requirement(store, case):
    with store.transaction(case["case_id"], 1) as tx:
        tx.bump_input({"goal": "An updated goal"})
    with pytest.raises(ReviewError) as error:
        with store.transaction(case["case_id"], 1) as tx:
            tx.put_entity("Requirement", requirement(case["case_id"]))
    assert error.value.code == "revision_conflict"
    assert store.list_entities(case["case_id"]) == []


def test_immutable_entity_revisions_and_stale_entity_write(store, case):
    first = requirement(case["case_id"])
    with store.transaction(case["case_id"], 1) as tx:
        tx.put_entity("Requirement", first)
    second = {**first, "entity_revision": 2, "text": "Changed condition"}
    with store.transaction(case["case_id"], 1) as tx:
        tx.put_entity("Requirement", second, expected_entity_revision=1)
        tx.bump_input({"requirements": [reference(second)]})
    assert store.get_entity(case["case_id"], reference(first))["text"] == first["text"]
    assert store.get_entity(case["case_id"], first["id"])["text"] == second["text"]
    with pytest.raises(ReviewError) as error:
        with store.transaction(case["case_id"], 2) as tx:
            tx.put_entity("Requirement", {**second, "entity_revision": 3}, expected_entity_revision=1)
    assert error.value.code == "revision_conflict"


def test_projection_changes_do_not_invalidate_content_revision(store, case):
    data = claim(case["case_id"])
    with store.transaction(case["case_id"], 1) as tx:
        first = tx.put_entity("Claim", data)
        cutoff = tx.case["event_seq"]
        reviewed = tx.set_projection(reference(first), {"interpretation_review": "reviewed"})
    assert first["entity_revision"] == reviewed["entity_revision"] == 1
    assert store.get_case(case["case_id"])["input_revision"] == 1
    assert store.get_entity(case["case_id"], reference(data), as_of_event_seq=cutoff)["interpretation_review"] == "pending"
    assert store.get_entity(case["case_id"], reference(data))["interpretation_review"] == "reviewed"
    with pytest.raises(ReviewError):
        with store.transaction(case["case_id"], 1) as tx:
            tx.set_projection(reference(data), {"statement": "Cannot replace content"})


def test_authority_is_not_inferred_from_schema_validity(store, case):
    receipt = source(case["case_id"])
    with pytest.raises(ReviewError) as error:
        with store.transaction(case["case_id"], 1) as tx:
            tx.put_entity("SourceReceipt", receipt)
    assert error.value.code == "access_denied"
    with store.transaction(case["case_id"]) as tx:
        tx.put_entity("SourceReceipt", receipt, authority="core")


def test_parallel_observations_survive_changed_input(store, case):
    with store.transaction(case["case_id"], 1) as tx:
        tx.bump_input({"goal": "Changed during acquisition"})

    def append(index):
        observation = source(case["case_id"], coverage=f"Attempt {index}")
        with store.transaction(case["case_id"]) as tx:
            tx.put_entity("SourceReceipt", observation, authority="core")
        return observation["id"]

    with ThreadPoolExecutor(max_workers=4) as executor:
        identities = list(executor.map(append, range(12)))
    receipts = store.list_entities(case["case_id"], "SourceReceipt")
    assert {item["payload"]["id"] for item in receipts} == set(identities)
    assert {item["payload"]["origin_input_revision"] for item in receipts} == {1}
    assert store.get_case(case["case_id"])["input_revision"] == 2
    events = store.events(case["case_id"])
    assert [item["event_seq"] for item in events] == list(range(1, len(events) + 1))


def test_cross_case_reference_is_rejected(store, case):
    other = store.create_case("Other idea")
    requirement_data = requirement(other["case_id"])
    with store.transaction(other["case_id"], 1) as tx:
        tx.put_entity("Requirement", requirement_data)
    with pytest.raises(ReviewError) as error:
        with store.transaction(case["case_id"], 1) as tx:
            tx.put_entity("Capability", capability(case["case_id"], requirement_refs=[reference(requirement_data)]))
    assert error.value.code == "missing_reference"
    assert store.list_entities(case["case_id"]) == []


def test_atomic_batch_supports_forward_references_and_rejects_cycle(store, case):
    first, second = capability(case["case_id"]), capability(case["case_id"])
    first["depends_on"] = [reference(second)]
    with store.transaction(case["case_id"], 1) as tx:
        tx.put_entities([{"kind": "Capability", "payload": first}, {"kind": "Capability", "payload": second}])
    cyclic = {**second, "entity_revision": 2, "depends_on": [reference(first)]}
    with pytest.raises(ReviewError, match="cycle"):
        with store.transaction(case["case_id"], 1) as tx:
            tx.put_entity("Capability", cyclic, expected_entity_revision=1)
    assert store.get_entity(case["case_id"], second["id"])["entity_revision"] == 1


def test_nested_dependency_walk_reaches_claim_and_decision(store, case):
    req = requirement(case["case_id"])
    candidate_claim = claim(case["case_id"], subject_refs=[reference(req)])
    with store.transaction(case["case_id"], 1) as tx:
        tx.put_entities([{"kind": "Requirement", "payload": req}, {"kind": "Claim", "payload": candidate_claim}])
        final = decision(case["case_id"], tx.case["event_seq"], evidence_claim_refs=[reference(candidate_claim)])
        tx.put_entity("Decision", final)
        assert tx.dependents(reference(req)) == [reference(candidate_claim), reference(final)]
        assert tx.dependencies(reference(final), transitive=True) == [reference(candidate_claim), reference(req)]


def test_idempotency_is_scoped_canonical_and_cannot_replace_result(store, case):
    with store.transaction(case["case_id"]) as tx:
        assert tx.idempotency_get("acquire", "same-key", {"a": 1, "b": 2}) is None
        tx.idempotency_put("acquire", "same-key", {"a": 1, "b": 2}, {"receipt": "result"})
        assert tx.idempotency_get("acquire", "same-key", {"b": 2, "a": 1}) == {"receipt": "result"}
        assert tx.idempotency_get("search", "same-key", {"a": 1, "b": 2}) is None
    with pytest.raises(ReviewError) as error:
        with store.transaction(case["case_id"]) as tx:
            tx.idempotency_get("acquire", "same-key", {"a": 2})
    assert error.value.code == "idempotency_conflict"


def test_removed_input_retains_old_references_and_historical_lists(store, case):
    value = requirement(case["case_id"])
    with store.transaction(case["case_id"], 1) as tx:
        tx.put_entity("Requirement", value)
        cutoff = tx.case["event_seq"]
        tx.remove_entity(reference(value))
        tx.bump_input({"removed": [reference(value)]})
    assert store.list_entities(case["case_id"], "Requirement") == []
    assert store.get_entity(case["case_id"], reference(value)) == value
    assert len(store.list_entities(case["case_id"], as_of_event_seq=cutoff)) == 1


def test_blob_content_addressing_integrity_and_missing_blob_reference(store, case):
    blob = store.put_blob("한글 원문".encode())
    assert store.put_blob("한글 원문".encode()) == blob
    receipt = source(case["case_id"], acquisition_status="acquired", content_artifact_id=blob["artifact_id"],
                     raw_sha256=blob["sha256"], normalized_sha256=blob["sha256"], coverage="Full content")
    with store.transaction(case["case_id"]) as tx:
        tx.put_entity("SourceReceipt", receipt, authority="core")
    (store.blob_root / blob["sha256"]).write_bytes(b"tampered")
    with pytest.raises(ReviewError) as error:
        store.read_blob(blob["artifact_id"])
    assert error.value.code == "storage_corrupt"


def test_snapshot_freezes_projection_and_survives_later_updates(store, case):
    with store.transaction(case["case_id"], 1) as tx:
        decision_data = tx.put_entity("Decision", decision(case["case_id"], tx.case["event_seq"]))
        decision_ref = reference(decision_data)
        tx.set_projection(decision_ref, {"preparation_status": "ready"})
        frozen = {"case": deepcopy(tx.case), "decision": tx.get_entity(decision_ref)}
        snapshot = {
            "id": generate_id("snapshot"), "entity_revision": 1, "case_id": case["case_id"],
            "basis": {"input_revision": 1, "captured_event_seq": tx.case["event_seq"], "entity_refs": [decision_ref]},
            "decision_ref": decision_ref, "review_refs": [], "evidence_refs": [], "blob_manifest": [],
            "renderer_version": "test", "created_at": utc_now(), "formats": ["json"], "preparation_status_at_export": "ready",
        }
        tx.save_snapshot(snapshot, frozen)
    frozen["decision"]["rationale"] = "Mutable caller copy"
    with store.transaction(case["case_id"], 1) as tx:
        tx.bump_input({"goal": "Changed goal"})
        tx.set_projection(decision_ref, {"preparation_status": "stale"})
    reopened = Store(store.root)
    saved = reopened.get_snapshot(case["case_id"], snapshot["id"])
    assert saved["frozen_data"]["decision"]["preparation_status"] == "ready"
    assert saved["frozen_data"]["decision"]["rationale"] != "Mutable caller copy"
    assert reopened.get_entity(case["case_id"], decision_ref)["preparation_status"] == "stale"


def test_backup_restores_database_and_blob_consistently(store, case, tmp_path):
    blob = store.put_blob(b"source revision one")
    with store.transaction(case["case_id"], 1) as tx:
        tx.put_entity("Requirement", requirement(case["case_id"]))
    backup = store.backup(tmp_path / "backup")
    with store.transaction(case["case_id"], 1) as tx:
        tx.bump_input({"goal": "Newer than backup"})
    restored = Store.restore(backup, tmp_path / "restored")
    assert restored.get_case(case["case_id"])["input_revision"] == 1
    assert restored.read_blob(blob["artifact_id"]) == b"source revision one"
    assert len(restored.list_entities(case["case_id"])) == 1
    with pytest.raises(ReviewError):
        store.backup(tmp_path / "backup")


def test_newer_schema_is_not_downgraded(store):
    with sqlite3.connect(store.db_path) as connection:
        connection.execute("PRAGMA user_version=99")
    with pytest.raises(ReviewError) as error:
        Store(store.root)
    assert error.value.code == "unsupported_schema"
    with sqlite3.connect(store.db_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 99


def test_busy_writer_is_retryable_without_partial_event(store, case):
    other = Store(store.root, busy_timeout_ms=5)
    with store.transaction(case["case_id"]) as first:
        with pytest.raises(ReviewError) as error:
            with other.transaction(case["case_id"]) as second:
                second.bump_input({"goal": "Should not run"})
        assert error.value.code == "storage_busy"
        assert error.value.retryable is True
        assert first.case["event_seq"] == case["event_seq"]


def test_blob_directory_symlink_is_rejected(tmp_path):
    target = tmp_path / "unsafe"
    target.mkdir()
    root = tmp_path / "root"
    root.mkdir()
    try:
        (root / "blobs").symlink_to(target, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("This OS/account cannot create symlinks")
    with pytest.raises(ReviewError) as error:
        Store(root)
    assert error.value.code == "policy_blocked"


def test_caught_failed_batch_does_not_leave_partial_writes(store, case):
    first, second = capability(case["case_id"]), capability(case["case_id"])
    first["depends_on"], second["depends_on"] = [reference(second)], [reference(first)]
    with store.transaction(case["case_id"], 1) as tx:
        with pytest.raises(ReviewError, match="cycle"):
            tx.put_entities([{"kind": "Capability", "payload": first}, {"kind": "Capability", "payload": second}])
        tx.append_event("diagnostic", {"message": "Batch was rejected"})
        assert tx.list_entities() == []
    assert [event["kind"] for event in store.events(case["case_id"])] == ["case_created", "diagnostic"]


def test_case_artifact_ownership_does_not_follow_workspace_blob_existence(store, case):
    other = store.create_case("Other case")
    raw = store.put_blob(b"raw source bytes")
    normalized = store.put_blob(b"normalized source")
    with store.transaction(other["case_id"]) as tx:
        tx.append_event("source_artifacts", {"raw_artifact_id": raw["artifact_id"], "normalized_artifact_id": normalized["artifact_id"]})
        assert tx.count_events("source_artifacts") == 1
        assert tx.artifact_ids_for_case() == {raw["artifact_id"], normalized["artifact_id"]}
        tx.assert_artifact_in_case(raw["artifact_id"])
    with store.transaction(case["case_id"]) as tx:
        with pytest.raises(ReviewError) as error:
            tx.assert_artifact_in_case(raw["artifact_id"])
        assert error.value.code == "missing_reference"
        tx.append_event("untrusted_note", {"artifact_id": raw["artifact_id"]})
        assert tx.artifact_ids_for_case() == set()
        with pytest.raises(ReviewError):
            tx.assert_artifact_in_case(raw["artifact_id"])


def test_process_crash_during_transaction_does_not_publish_partial_input(store, case):
    command = (
        "import os, sys\n"
        "from technical_review.storage import Store\n"
        "store = Store(sys.argv[1])\n"
        "with store.transaction(sys.argv[2], 1) as tx:\n"
        "    tx.bump_input({'goal': 'Uncommitted change'})\n"
        "    tx.put_blob(b'uncommitted observation')\n"
        "    os._exit(23)\n"
    )
    process = subprocess.run([sys.executable, "-c", command, str(store.root), case["case_id"]], timeout=10)
    assert process.returncode == 23
    reopened = Store(store.root)
    assert reopened.get_case(case["case_id"]) == case
    assert len(reopened.events(case["case_id"])) == 1


def test_restore_rejects_corrupt_artifact_paths(store, tmp_path):
    store.put_blob(b"example")
    backup = store.backup(tmp_path / "backup")
    with sqlite3.connect(backup / "review.sqlite3") as connection:
        connection.execute("UPDATE artifacts SET sha256='../../outside'")
    with pytest.raises(ReviewError) as error:
        Store.restore(backup, tmp_path / "restored")
    assert error.value.code == "storage_corrupt"
    assert not (tmp_path / "restored").exists()
