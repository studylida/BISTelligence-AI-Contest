"""Concrete lexical-context contract regressions, not retrieval-quality claims."""
import json

import pytest

from technical_review.application.service import ReviewEngine
from technical_review.domain import generate_id, validate
from technical_review.interfaces.mcp import dispatch


@pytest.fixture
def source_case(tmp_path):
    with ReviewEngine(tmp_path / "data") as engine:
        created = engine.call("tr_case_create", {"idea": "Synthetic long-source context contract", "research_mode": "supplied_sources",
                                                 "idempotency_key": "context-case"})
        case_id = created["data"]["case"]["case_id"]
        text = ("# General material\n\n" + "Unrelated synthetic background paragraph.\n\n" * 800
                + "# Benchmark\n\nAccuracy is 95 percent for this synthetic fixture.\n\n"
                + "Conditions: English-only synthetic data, 100 records, CPU execution.\n\n"
                + "# Separate scope\n\nThe declaration applies exclusively to fixture release 1.0.\n")
        acquired = engine.call("tr_source_acquire", {"case_id": case_id, "mode": "text", "text": text,
                                                     "provenance": "user_supplied", "idempotency_key": "context-source"})
        assert acquired["status"] == "ok", acquired
        receipt = acquired["data"]["receipt"]
        normalized = engine.store.read_blob(receipt["content_artifact_id"]).decode("utf-8")
        yield engine, case_id, receipt, normalized


def context_request(source_case, **changes):
    engine, case_id, receipt, text = source_case
    match_start = text.index("Accuracy is")
    scope_start = text.index("The declaration applies")
    scope_end = scope_start + len("The declaration applies exclusively to fixture release 1.0.")
    arguments = {"case_id": case_id, "receipt_id": receipt["id"], "query": "accuracy", "hit_limit": 1,
                 "limit": 4000, "required_ranges": {str(match_start): [[scope_start, scope_end]]}, **changes}
    return engine.call("tr_source_read", arguments)


def assert_actual_budget(data):
    actual = len(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    assert actual == data["serialized_characters"]
    assert actual <= data["limit"]


def test_long_source_match_keeps_heading_conditions_and_explicit_scope_as_claim_ready_anchors(source_case):
    engine, case_id, receipt, text = source_case
    response = context_request(source_case)
    assert response["status"] == "ok", response
    data = response["data"]
    assert data["state"] == "selected"
    assert len(data["bundles"]) == 1
    assert data["anchors"][data["bundles"][0]["match_index"]]["start"] > 20_000
    excerpts = "\n".join(anchor["excerpt"] for anchor in data["anchors"])
    assert "# Benchmark" in excerpts
    assert "English-only synthetic data" in excerpts
    assert "fixture release 1.0" in excerpts
    for anchor in data["anchors"]:
        validate("SourceAnchor", anchor)
        assert anchor["receipt_ref"] == {"id": receipt["id"], "entity_revision": receipt["entity_revision"]}
        assert text[anchor["start"]:anchor["end"]] == anchor["excerpt"]
    assert_actual_budget(data)
    claim = {"statement": "The supplied synthetic fixture describes accuracy under the returned conditions.", "kind": "fact",
             "subject_refs": [], "applies_when": "Synthetic fixture 1.0 and the returned data conditions",
             "evidence_status": "supported", "source_anchors": data["anchors"], "experiment_run_refs": [],
             "contradiction_refs": [], "limitations": ["Synthetic supplied text; no measured product performance."]}
    submitted = engine.call("tr_analysis_submit", {"case_id": case_id, "expected_input_revision": 1,
                                                     "idempotency_key": generate_id("request"),
                                                     "items": [{"kind": "Claim", "payload": claim}]})
    assert submitted["status"] == "ok", submitted


def test_budget_never_returns_a_match_without_its_whole_context_bundle(source_case):
    full = context_request(source_case)["data"]
    response = context_request(source_case, limit=full["serialized_characters"] - 50)
    assert response["status"] == "partial", response
    data = response["data"]
    assert data["state"] == "no_complete_bundle"
    assert data["anchors"] == []
    assert data["bundles"] == []
    assert data["matching_passages"] > 0
    assert_actual_budget(data)
    too_small = context_request(source_case, limit=10)
    assert too_small["error"]["code"] == "context_budget"
    assert too_small["data"] == {}


@pytest.mark.parametrize("bad_key", [False, True])
def test_invalid_dependency_or_typo_in_passage_start_is_rejected(source_case, bad_key):
    _, _, _, text = source_case
    start = text.index("Accuracy is")
    required = {str(start + 1): [[0, 10]]} if bad_key else {str(start): [[len(text), len(text) + 10]]}
    response = context_request(source_case, required_ranges=required)
    assert response["status"] == "error"
    assert response["error"]["code"] == "invalid_dependency"


def test_ordinary_offset_read_remains_unchanged(source_case):
    engine, case_id, receipt, text = source_case
    # The transport normalizes defaults before the core validates them again.
    response = dispatch(engine, "tr_source_read", {"case_id": case_id, "receipt_id": receipt["id"], "offset": 5, "limit": 32})
    assert response["status"] == "ok", response
    data = response["data"]
    assert data["anchor"]["excerpt"] == text[5:37]
    assert data["anchor"]["start"] == 5 and data["anchor"]["end"] == 37
    assert data["next_offset"] == 37
    assert data["receipt"] == receipt


def test_lexical_no_match_is_explicitly_source_local_and_not_absence_of_evidence(source_case):
    response = context_request(source_case, query="missing_unique_technical_phrase", required_ranges={})
    assert response["status"] == "ok", response
    data = response["data"]
    assert data["state"] == "no_lexical_match_in_source"
    assert data["anchors"] == []
    assert data["matching_passages"] == 0
    assert any("not absence of evidence" in limitation for limitation in data["limitations"])
    assert any("semantic coverage is incomplete" in limitation for limitation in data["limitations"])
    assert_actual_budget(data)


@pytest.mark.parametrize("through_transport", [False, True])
def test_invalid_context_mode_returns_a_valid_error_envelope(source_case, through_transport):
    engine, case_id, receipt, _ = source_case
    arguments = {"case_id": case_id, "receipt_id": receipt["id"], "query": "accuracy", "offset": 1}
    response = dispatch(engine, "tr_source_read", arguments) if through_transport else engine.call("tr_source_read", arguments)
    validate("ToolResponse", response)
    assert response["status"] == "error"
    assert response["error"]["code"] in {"invalid_input", "invalid_arguments"}
    assert response["error"]["field_paths"] == ["request"]
