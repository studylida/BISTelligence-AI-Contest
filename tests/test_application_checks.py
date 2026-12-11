"""Synthetic SQLite regressions for reference integrity and bounded reads."""

from unittest.mock import patch

import pytest

from technical_review.application.checks import check_current, ref
from technical_review.domain import ReviewError, canonical_json, content_payload, generate_id
from technical_review.storage import Store
from technical_review.storage import sqlite as sqlite_storage


def requirement(case_id):
    return {
        "id": generate_id("req"), "entity_revision": 1, "case_id": case_id,
        "text": "Synthetic requirement for reference lookup regression.",
        "strength": "hard", "value_status": "confirmed", "origin": "user_statement",
        "confirmation": "explicit", "scope": {"kind": "case", "entity_ids": []},
        "predicate": "Synthetic fixture only", "decision_impact": "blocking",
        "impact_reason": "Synthetic lookup contract", "source_refs": [],
    }


def claim(case_id):
    return {
        "id": generate_id("claim"), "entity_revision": 1, "case_id": case_id,
        "statement": "Synthetic claim for reference lookup regression.", "kind": "unknown",
        "subject_refs": [], "applies_when": "Synthetic fixture only", "evidence_status": "unresolved",
        "source_anchors": [], "experiment_run_refs": [], "contradiction_refs": [],
        "limitations": ["Synthetic data; no factual or product-performance finding."],
    }


@pytest.fixture
def ledger(tmp_path):
    store = Store(tmp_path / "synthetic-reference-store")
    case = store.create_case("Synthetic reference lookup regression")
    return store, case["case_id"]


def test_current_reference_returns_exact_content_with_updated_projection(ledger):
    store, case_id = ledger
    with store.transaction(case_id) as tx:
        first = tx.put_entity("Claim", claim(case_id))
        assert check_current(tx, ref(first), kind="Claim") == first
        reviewed = tx.set_projection(ref(first), {"interpretation_review": "reviewed"})
        assert reviewed["entity_revision"] == first["entity_revision"]
        assert check_current(tx, ref(first), kind="Claim") == reviewed


def test_current_reference_sees_revision_and_removal_in_same_transaction(ledger):
    store, case_id = ledger
    with store.transaction(case_id) as tx:
        first = tx.put_entity("Requirement", requirement(case_id))
        assert check_current(tx, ref(first), kind="Requirement") == first
        second = tx.put_entity("Requirement", {
            **first, "entity_revision": 2, "text": "Synthetic revised requirement.",
        }, expected_entity_revision=1)
        assert check_current(tx, ref(second), kind="Requirement") == second
        with pytest.raises(ReviewError) as error:
            check_current(tx, ref(first), kind="Requirement")
        assert error.value.code == "stale_reference"
        assert error.value.field_paths == [first["id"]]
        tx.remove_entity(ref(second))
        for historical in (first, second):
            assert tx.get_entity(ref(historical), kind="Requirement") == historical
            with pytest.raises(ReviewError) as removed_error:
                check_current(tx, ref(historical), kind="Requirement")
            assert removed_error.value.to_dict() == error.value.to_dict()


@pytest.mark.parametrize("invalid,code", [
    ("wrong_kind", "version_mismatch"),
    ("unknown_id", "missing_reference"),
    ("unknown_revision", "missing_reference"),
    ("invalid_revision", "invalid_input"),
])
def test_exact_reference_errors_are_not_replaced_by_staleness(ledger, invalid, code):
    store, case_id = ledger
    with store.transaction(case_id) as tx:
        first = tx.put_entity("Requirement", requirement(case_id))
        tx.remove_entity(ref(first))
        reference = ref(first)
        kind = "Requirement"
        if invalid == "wrong_kind":
            kind = "Claim"
        elif invalid == "unknown_id":
            reference["id"] = generate_id("req")
        else:
            reference["entity_revision"] = 2 if invalid == "unknown_revision" else 0
        with pytest.raises(ReviewError) as error:
            check_current(tx, reference, kind=kind)
        assert error.value.code == code


@pytest.mark.parametrize("invalid", ["content", "projection"])
def test_current_head_content_and_projection_still_require_validation(ledger, invalid):
    """Corrupt only this synthetic database to exercise actual read validation."""
    store, case_id = ledger
    with store.transaction(case_id) as tx:
        first = tx.put_entity("Claim", claim(case_id))
        second = tx.put_entity("Claim", {
            **content_payload("Claim", first), "entity_revision": 2,
            "statement": "Synthetic revised claim.",
        }, expected_entity_revision=1)
        if invalid == "content":
            corrupted = {**content_payload("Claim", second), "statement": None}
            tx.connection.execute(
                "UPDATE entities SET content=? WHERE case_id=? AND entity_id=? AND entity_revision=2",
                (canonical_json(corrupted), case_id, first["id"]),
            )
        else:
            tx.connection.execute(
                "UPDATE projections SET payload=? WHERE case_id=? AND entity_id=? AND entity_revision=2",
                (canonical_json({"statement": "Synthetic forbidden projection override."}), case_id, first["id"]),
            )
        # The exact old revision is valid; validation of its newer head must
        # still fail rather than being hidden behind a stale-reference error.
        assert tx.get_entity(ref(first))["statement"] == first["statement"]
        for reference in (ref(first), ref(second)):
            with pytest.raises(ReviewError) as error:
                check_current(tx, reference, kind="Claim")
            assert error.value.code == "invalid_input"


def test_id_lookup_matches_historical_lists_and_projections(ledger):
    store, case_id = ledger
    with store.transaction(case_id) as tx:
        before_creation = tx.case["event_seq"]
        first = tx.put_entity("Claim", claim(case_id))
        history = [(tx.case["event_seq"], first)]
        reviewed = tx.set_projection(ref(first), {"interpretation_review": "reviewed"})
        history.append((tx.case["event_seq"], reviewed))
        second = tx.put_entity("Claim", {
            **content_payload("Claim", first), "entity_revision": 2,
            "statement": "Synthetic revised claim.",
        }, expected_entity_revision=1)
        history.append((tx.case["event_seq"], second))
        tx.remove_entity(ref(second))
        removed_at = tx.case["event_seq"]
    for cutoff, expected in history:
        assert store.get_entity(case_id, first["id"], kind="Claim", as_of_event_seq=cutoff) == expected
        assert store.list_entities(case_id, "Claim", as_of_event_seq=cutoff) == [
            {"kind": "Claim", "payload": expected},
        ]
    for cutoff in (before_creation, removed_at):
        assert store.list_entities(case_id, as_of_event_seq=cutoff) == []
        with pytest.raises(ReviewError) as error:
            store.get_entity(case_id, first["id"], as_of_event_seq=cutoff)
        assert error.value.code == "missing_reference"
    # Exact history remains readable after removal, with the projection from
    # the requested time; a future exact revision is not visible early.
    assert store.get_entity(case_id, ref(first), as_of_event_seq=removed_at)["interpretation_review"] == "reviewed"
    with pytest.raises(ReviewError) as error:
        store.get_entity(case_id, ref(second), as_of_event_seq=history[0][0])
    assert error.value.code == "missing_reference"


def test_current_reference_reads_do_not_scale_with_unrelated_entities(ledger):
    """Bound SQLite queries and decoded payloads, without a timing threshold."""
    store, case_id = ledger
    with store.transaction(case_id) as tx:
        targets = tx.put_entities([
            {"kind": "Requirement", "payload": requirement(case_id)} for _ in range(8)
        ])
        references = [ref(target) for target in targets] * 4
        target_ids = {target["id"] for target in targets}

        def measured_reads():
            statements = []
            with patch.object(sqlite_storage, "read_payload", wraps=sqlite_storage.read_payload) as reader:
                tx.connection.set_trace_callback(statements.append)
                try:
                    for reference in references:
                        assert check_current(tx, reference, kind="Requirement")["id"] == reference["id"]
                finally:
                    tx.connection.set_trace_callback(None)
            payload_ids = [call.args[1]["id"] for call in reader.call_args_list]
            assert set(payload_ids) == target_ids
            return sum(sql.lstrip().upper().startswith("SELECT ") for sql in statements), len(payload_ids)

        small = measured_reads()
        tx.put_entities([
            {"kind": "Requirement", "payload": requirement(case_id)} for _ in range(512)
        ])
        large = measured_reads()
    assert small == large
    assert 0 < large[0] <= 4 * len(references)
    assert 0 < large[1] <= 2 * len(references)
