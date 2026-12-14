"""Contract and authority regressions; synthetic fixtures do not prove quality."""

from copy import deepcopy
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
import pytest

from technical_review.domain import (
    ReviewError, canonical_json, check_acyclic, extract_refs, generate_id, schema,
    validate, validate_submission,
)


EXAMPLES = json.loads((Path(__file__).parents[1] / "docs/design/technical_review_contract_examples_v1.json").read_text())


@pytest.mark.parametrize("example", EXAMPLES["schema_examples"], ids=lambda example: example["name"])
def test_frozen_contract_examples(example):
    validator = Draft202012Validator(schema(), format_checker=FormatChecker())
    assert validator.is_valid(example["document"]) is example["expected_schema_valid"]


def sample(kind):
    return deepcopy(next(item["document"]["payload"] for item in EXAMPLES["schema_examples"]
                         if item["document"]["kind"] == kind and item["expected_schema_valid"]))


def test_host_cannot_publish_read_projection():
    value = sample("Decision")
    with pytest.raises(ReviewError, match="Server-derived") as error:
        validate_submission("Decision", value)
    assert error.value.code == "access_denied"


@pytest.mark.parametrize("kind", ["SourceReceipt", "ExperimentRun", "ReportSnapshot", "CaseState"])
def test_host_cannot_submit_observation_kinds(kind):
    with pytest.raises(ReviewError) as error:
        validate_submission(kind, {})
    assert error.value.code == "access_denied"


def test_host_cannot_claim_core_discovery_provenance():
    with pytest.raises(ReviewError) as error:
        validate_submission("Discovery", {"provenance": "core_observed"})
    assert error.value.code == "access_denied"


def test_missing_requirement_threshold_remains_missing():
    value = sample("Requirement")
    validate("Requirement", value)
    assert value["value_status"] == "missing"


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf"), "\ud800"])
def test_non_json_or_non_utf8_is_rejected(value):
    with pytest.raises(ReviewError) as error:
        canonical_json({"measurement": value})
    assert error.value.code == "invalid_input"


def test_dependencies_include_nested_anchors_and_strategy_choices():
    source = {"id": generate_id("source"), "entity_revision": 2}
    candidate = {"id": generate_id("candidate"), "entity_revision": 1}
    value = {"source_anchors": [{"receipt_ref": source}], "choices": [{"candidate_refs": [candidate, source]}]}
    assert extract_refs(value) == [source, candidate]


def test_cycle_is_not_silently_scheduled():
    with pytest.raises(ReviewError, match="cycle"):
        check_acyclic({"first": ["second"], "second": ["first"]})


def test_missing_dependency_is_not_treated_as_done():
    with pytest.raises(ReviewError) as error:
        check_acyclic({"first": ["unknown"]})
    assert error.value.code == "missing_reference"


def test_anchor_requires_ordered_nonempty_range():
    with pytest.raises(ReviewError) as error:
        validate("SourceAnchor", {"receipt_ref": {"id": generate_id("source"), "entity_revision": 1},
                                 "kind": "text", "locator": "characters", "start": 10, "end": 5, "excerpt": "text"})
    assert error.value.code == "invalid_anchor"


def claim_with_trap():
    value = sample("Claim")
    value["source_anchors"] = [{"receipt_ref": {"id": generate_id("source"), "entity_revision": 1},
                                "kind": "text", "locator": "characters", "start": 0, "end": 4, "excerpt": "text"}]
    value["experiment_run_refs"] = []
    value["trap"] = {
        "category": "operational_failure",
        "severity": "high",
        "impact": "Offline jobs fail when the license server is unreachable.",
        "mitigation": "Activate an offline license before starting the job.",
    }
    return value


def test_claim_with_source_backed_trap():
    validate("Claim", claim_with_trap())


def test_claim_rejects_unknown_trap_category():
    value = claim_with_trap()
    value["trap"]["category"] = "unknown"
    with pytest.raises(ReviewError) as error:
        validate("Claim", value)
    assert error.value.code == "invalid_input"


def test_claim_trap_requires_evidence():
    value = claim_with_trap()
    value.update(source_anchors=[], evidence_status="unresolved")
    with pytest.raises(ReviewError, match=r"A trap needs source or experiment evidence\.") as error:
        validate("Claim", value)
    assert error.value.code == "invalid_input"


def test_claim_without_trap_still_validates():
    value = sample("Claim")
    value.update(source_anchors=[], experiment_run_refs=[], evidence_status="unresolved")
    validate("Claim", value)


def test_host_assumption_cannot_claim_explicit_user_confirmation():
    value = sample("Requirement")
    value.update(origin="host_assumption", confirmation="explicit")
    with pytest.raises(ReviewError):
        validate("Requirement", value)


@pytest.mark.parametrize("field,value", [("observed_at", "2026-13-40T25:99:99"), ("request_url", "not an absolute URI")])
def test_dates_and_uris_are_actually_format_checked(field, value):
    receipt = sample("SourceReceipt")
    receipt[field] = value
    with pytest.raises(ReviewError):
        validate("SourceReceipt", receipt)
