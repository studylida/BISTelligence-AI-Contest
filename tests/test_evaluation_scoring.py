"""Synthetic scorer fixtures; these are not observed product evaluations."""

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from technical_review.evaluation import EvaluationManifest, RunRecord, evaluate, paired_case_bootstrap


DOMAINS = ["search_rag", "documents_vision", "time_series", "data_pipelines", "workflow_automation", "speech_realtime", "infrastructure_operations", "saas_features"]


def manifest(*, count=4, repetitions=1, variants=None, comparisons=False, one_domain=False):
    cases = [{"case_id": f"fixture_{index}", "domain": DOMAINS[0 if one_domain else index % len(DOMAINS)],
              "rubric_ref": f"fixture:rubric:{index}", "important_checks": ["risk_a", "risk_b"],
              "next_actions": ["action_a", "action_b"], "answerable_questions": ["question_a"],
              "material_judgments": ["change_a", "change_b"], "invariant_judgments": ["stable_a", "stable_b"]}
             for index in range(count)]
    targets = [{"host": "codex", "system": "F", "variants": variants or ["original", "material", "invariant"], "apply_absolute_quality": True}]
    if comparisons:
        targets.append({"host": "codex", "system": "P", "variants": ["original"], "apply_absolute_quality": False})
    return EvaluationManifest.model_validate({"schema_version": "1.0", "evaluation_id": "fixture-evaluation", "profile": "development", "track": "live",
        "dataset_label": "Synthetic scorer unit-test fixtures, not product results", "independent_set": False, "frozen_at": None,
        "build_ref": "fixture-build", "cases": cases, "targets": targets, "repetitions": repetitions, "time_cap_seconds": 600.0,
        "comparisons": [{"comparison_id": "F-P", "product_host": "codex", "product_system": "F", "baseline_host": "codex", "baseline_system": "P"}] if comparisons else [],
        "bootstrap_iterations": 1000, "bootstrap_seed": 11, "simultaneous_comparisons": 8})


def record(plan, case, *, system="F", variant="original", repetition=1, useful=True, seconds=30.0, **updates):
    snapshot = f"fixture-snapshot:{case.case_id}:{system}:{repetition}"
    payload = {"schema_version": "1.0", "evaluation_id": plan.evaluation_id,
               "run_id": f"fixture:{case.case_id}:{system}:{repetition}:{variant}", "case_id": case.case_id,
               "host": "codex", "system": system, "host_version": "fixture-host", "model_version": "fixture-model",
               "build_ref": plan.build_ref, "repetition": repetition, "variant": variant, "track": "live", "data_kind": "synthetic",
               "execution_status": "completed", "original_snapshot_id": snapshot, "parent_snapshot_id": None if variant == "original" else snapshot,
               "artifact_refs": ["fixture:artifact:only"],
               "review": {"method": "deterministic_rule", "reviewer_ids": ["fixture-rule"], "independent_reviewers": False,
                          "human_final_judgment": False, "disagreements": False, "adjudicator_id": None,
                          "rubric_ref": case.rubric_ref, "evidence_refs": ["fixture:source:only"], "critical_review_complete": True},
               "scores": {"useful_decision": useful, "core_claims_supported": 4, "core_claims_total": 4,
                          "important_checks": {item: True for item in case.important_checks},
                          "next_actions": {item: True for item in case.next_actions},
                          "unjustified_deferrals": {item: False for item in case.answerable_questions},
                          "material_judgments": {item: True for item in case.material_judgments},
                          "invariant_judgments": {item: True for item in case.invariant_judgments}},
               "critical_failures": [], "human_review_seconds": seconds, "time_measurement_completed": seconds is not None}
    payload.update(updates)
    return RunRecord.model_validate(payload)


def complete_records(plan):
    return [record(plan, case, system=target.system, variant=variant, repetition=repetition)
            for target in plan.targets for case in plan.cases for repetition in range(1, plan.repetitions + 1) for variant in target.variants]


def test_bundled_development_set_has_two_cases_per_domain_and_no_observed_records():
    root = Path(__file__).parents[1]
    data = json.loads((root / "evals/development/cases.json").read_text())
    plan = EvaluationManifest.model_validate_json((root / "evals/development/manifest.json").read_text())
    assert len(data["cases"]) == len(plan.cases) == 16
    assert all(sum(case["domain"] == domain for case in data["cases"]) == 2 for domain in DOMAINS)
    assert plan.profile == "development" and not plan.independent_set
    result = evaluate(plan, [])
    assert result["status"] == "not_run"
    assert sum(target["expected_records"] for target in result["targets"]) == 80
    assert all(target["observed_records"] == 0 for target in result["targets"])
    assert not result["release_quality_pass"]


def test_absent_runs_are_unscored_not_zero_observed_performance():
    result = evaluate(manifest(), [])
    target = result["targets"][0]
    assert target["status"] == "not_run"
    assert target["metrics"]["important_checks"]["value"] is None
    assert target["useful_decisions_per_repetition"][0]["overall"]["value"] is None
    assert target["missing_count"] == 12


def test_complete_synthetic_data_can_test_gates_but_cannot_claim_release_quality():
    plan = manifest()
    result = evaluate(plan, complete_records(plan))
    assert result["status"] == "diagnostic_only"
    assert result["targets"][0]["criteria_status"] == "criteria_met"
    assert not result["release_quality_pass"]
    assert not result["matrix"]["approved_full_campaign_complete"]


def test_missing_rubric_items_do_not_shrink_denominators_or_pass():
    plan = manifest(count=2, variants=["original"])
    first = record(plan, plan.cases[0])
    second = record(plan, plan.cases[1])
    second.scores.important_checks.pop("risk_b")
    result = evaluate(plan, [first, second])["targets"][0]
    metric = result["metrics"]["important_checks"]
    assert metric["numerator"] == 3
    assert metric["denominator"] == 4
    assert metric["unscored"] == 1 and metric["criterion_met"] is None
    assert result["criteria_status"] == "incomplete"


def test_output_padding_cannot_inflate_action_denominator():
    plan = manifest(count=1, variants=["original"])
    value = record(plan, plan.cases[0])
    value.scores.next_actions["trivial_extra"] = True
    with pytest.raises(ValueError, match="inflated"):
        evaluate(plan, [value])


def test_duplicate_and_mixed_provenance_records_are_rejected():
    plan = manifest(count=2, variants=["original"])
    values = complete_records(plan)
    with pytest.raises(ValueError, match="Duplicate"):
        evaluate(plan, [values[0], values[0]])
    mixed = copy.deepcopy(values)
    mixed[1].data_kind = "observed"
    with pytest.raises(ValueError, match="cannot be pooled"):
        evaluate(plan, mixed)
    values[0].track = "fixed_sources"
    with pytest.raises(ValueError, match="track"):
        evaluate(plan, values)


def test_critical_failure_forces_failure_and_remains_in_denominator():
    plan = manifest(count=12, variants=["original"], one_domain=True)
    values = complete_records(plan)
    values[0].critical_failures = [__import__("technical_review.evaluation.models", fromlist=["CriticalFailure"]).CriticalFailure(
        kind="fabricated_execution", description="Synthetic fixture reports a test without an execution artifact.", evidence_ref="fixture:failure")]
    target = evaluate(plan, values)["targets"][0]
    assert target["criteria_status"] == "failed"
    assert target["critical_failure_count"] == 1
    useful = target["useful_decisions_per_repetition"][0]["overall"]
    assert useful["numerator"] == 11 and useful["denominator"] == 12
    assert useful["criterion_met"] is True  # a high mean still cannot hide critical failure


def test_each_repetition_and_domain_has_its_own_useful_decision_gate():
    plan = manifest(count=8, repetitions=3, variants=["original"])
    values = complete_records(plan)
    values[0].scores.useful_decision = False
    target = evaluate(plan, values)["targets"][0]
    assert target["criteria_status"] == "failed"
    assert target["useful_decisions_per_repetition"][0]["domains"]["search_rag"]["criterion_met"] is False
    assert target["useful_decisions_per_repetition"][1]["overall"]["criterion_met"] is True


def test_zero_core_claim_denominator_is_na_not_a_pass():
    plan = manifest(count=1, variants=["original"])
    value = record(plan, plan.cases[0])
    value.scores.core_claims_supported = value.scores.core_claims_total = 0
    target = evaluate(plan, [value])["targets"][0]
    assert target["metrics"]["core_evidence"]["status"] == "not_applicable"
    assert target["metrics"]["core_evidence"]["criterion_met"] is None
    assert target["criteria_status"] == "incomplete"


def test_material_and_invariant_variants_must_branch_from_matching_original():
    plan = manifest(count=1)
    values = complete_records(plan)
    values[1].original_snapshot_id = values[1].parent_snapshot_id = "fixture:unrelated-original"
    with pytest.raises(ValueError, match="matching original"):
        evaluate(plan, values)
    invalid = record(plan, plan.cases[0], variant="invariant").model_dump()
    invalid["parent_snapshot_id"] = "fixture:material-variant"
    with pytest.raises(ValidationError):
        RunRecord.model_validate(invalid)


def test_change_false_positives_reduce_precision_without_changing_recall():
    plan = manifest(count=1)
    values = complete_records(plan)
    next(value for value in values if value.variant == "material").scores.unexpected_material_changes = 1
    metrics = evaluate(plan, values)["targets"][0]["metrics"]
    assert metrics["change_recall"]["value"] == 1.0
    assert metrics["change_precision"]["value"] == pytest.approx(2 / 3)
    assert not metrics["change_precision"]["criterion_met"]


def test_missing_pair_or_repetition_prevents_comparative_inference():
    plan = manifest(count=2, repetitions=3, variants=["original"], comparisons=True)
    values = complete_records(plan)[:-1]
    comparison = evaluate(plan, values)["comparisons"][0]
    assert comparison["status"] == "incomplete"
    assert comparison["missing_count"] == 1
    assert "statistics" not in comparison
    assert not comparison["superiority_demonstrated"]


def test_controlled_pairs_cannot_claim_core_effect_with_different_models():
    plan = manifest(count=2, variants=["original"], comparisons=True)
    values = complete_records(plan)
    next(value for value in values if value.system == "P").model_version = "fixture-other-model"
    with pytest.raises(ValueError, match="same host and model"):
        evaluate(plan, values)


def test_repeated_runs_remain_case_clusters_and_use_simultaneous_intervals():
    plan = manifest(count=4, repetitions=3, variants=["original"], comparisons=True)
    values = complete_records(plan)
    for value in values:
        value.human_review_seconds = 20.0 if value.system == "F" else 100.0
    comparison = evaluate(plan, values)["comparisons"][0]
    assert comparison["statistics"]["case_clusters"] == 4
    assert comparison["statistics"]["simultaneous_confidence"] == 1 - 0.05 / 8
    assert comparison["statistics"]["review_time_ratio"]["point"] == pytest.approx(0.2)
    assert comparison["efficiency_path_met"]
    assert comparison["status"] == "diagnostic_only"
    assert not comparison["superiority_demonstrated"]


def test_noninferiority_needs_interval_not_equal_quality_point_estimates():
    plan = manifest(count=10, variants=["original"], comparisons=True, one_domain=True)
    values = complete_records(plan)
    for value in values:
        value.human_review_seconds = 10.0 if value.system == "F" else 300.0
        if (value.system, value.case_id) in {("F", "fixture_0"), ("P", "fixture_1")}:
            value.scores.useful_decision = False
    comparison = evaluate(plan, values)["comparisons"][0]
    assert comparison["statistics"]["quality_difference"]["point"] == 0
    assert comparison["statistics"]["quality_difference"]["simultaneous"][0] < -0.05
    assert comparison["statistics"]["review_time_ratio"]["point"] < 0.8
    assert not comparison["efficiency_path_met"]


def test_small_positive_effect_does_not_pass_ten_percentage_point_threshold():
    plan = manifest(count=2, repetitions=20, variants=["original"], comparisons=True)
    values = complete_records(plan)
    for value in values:
        value.human_review_seconds = 500.0 if value.system == "F" else 10.0
        if value.system == "P" and value.repetition == 1:
            value.scores.useful_decision = False
    comparison = evaluate(plan, values)["comparisons"][0]
    assert comparison["statistics"]["quality_difference"]["point"] == pytest.approx(0.05)
    assert comparison["statistics"]["quality_difference"]["simultaneous"][0] > 0
    assert not comparison["quality_path_met"]


def test_failed_runs_remain_in_time_analysis_at_preregistered_cap():
    plan = manifest(count=2, variants=["original"], comparisons=True)
    values = complete_records(plan)
    for value in values:
        value.human_review_seconds = 30.0
        if value.system == "P":
            value.scores.useful_decision = False
            value.execution_status = "failed"
            value.failure_reason = "Synthetic unavailable-resource fixture"
    comparison = evaluate(plan, values)["comparisons"][0]
    assert comparison["statistics"]["review_time_ratio"]["point"] == pytest.approx(30 / 600)
    assert comparison["statistics"]["case_clusters"] == 2


def test_missing_successful_time_is_not_zero_and_does_not_infer_efficiency():
    plan = manifest(count=2, variants=["original"], comparisons=True)
    values = complete_records(plan)
    values[0].human_review_seconds = None
    values[0].time_measurement_completed = False
    comparison = evaluate(plan, values)["comparisons"][0]
    assert comparison["statistics"]["review_time_ratio"]["status"] == "not_estimable"
    assert comparison["statistics"]["review_time_ratio"]["point"] is None
    assert not comparison["efficiency_path_met"]


def test_analysis_override_is_labeled_and_not_claim_eligible():
    plan = manifest(count=2, variants=["original"], comparisons=True)
    comparison = evaluate(plan, complete_records(plan), bootstrap_iterations=200, bootstrap_seed=22)["comparisons"][0]
    assert comparison["analysis_plan_changed"]
    assert not comparison["claim_eligible"]
    assert comparison["statistics"]["iterations"] == 200


def test_bootstrap_uses_ratio_of_means_and_preserves_domain_counts():
    clusters = [dict(case_id="a", domain="x", quality_product=1.0, quality_baseline=1.0, time_product=10.0, time_baseline=100.0),
                dict(case_id="b", domain="y", quality_product=1.0, quality_baseline=1.0, time_product=50.0, time_baseline=50.0)]
    result = paired_case_bootstrap(clusters, iterations=100, seed=5)
    assert result["review_time_ratio"]["point"] == pytest.approx(60 / 150)
    assert result["domain_counts"] == {"x": 1, "y": 1}
    with pytest.raises(ValueError, match="once"):
        paired_case_bootstrap(clusters + [clusters[0]], iterations=100)


def test_bootstrap_is_reproducible_and_adjusted_intervals_are_not_narrower():
    clusters = [dict(case_id=str(index), domain="x", quality_product=index % 2, quality_baseline=(index + 1) % 2, time_product=float(10 + index), time_baseline=30.0) for index in range(6)]
    first = paired_case_bootstrap(clusters, iterations=1000, seed=9)
    assert first == paired_case_bootstrap(clusters, iterations=1000, seed=9)
    for metric in ("quality_difference", "review_time_ratio"):
        assert first[metric]["simultaneous"][0] <= first[metric]["descriptive_95"][0]
        assert first[metric]["simultaneous"][1] >= first[metric]["descriptive_95"][1]


def test_release_profile_cannot_be_declared_for_public_development_cases():
    value = manifest().model_dump()
    value["profile"] = "release"
    with pytest.raises(ValidationError):
        EvaluationManifest.model_validate(value)


def test_release_review_requires_independent_humans_and_complete_matrix():
    value = manifest(count=48, repetitions=3).model_dump()
    value.update(profile="release", independent_set=True, frozen_at="2026-12-11T02:00:00Z", bootstrap_iterations=10000)
    plan = EvaluationManifest.model_validate(value)
    records = complete_records(plan)  # deliberately synthetic, deterministic reviews
    result = evaluate(plan, records)
    assert result["targets"][0]["criteria_status"] == "incomplete"
    assert not result["matrix"]["approved_full_matrix_declared"]
    assert not result["release_quality_pass"]


def test_cli_without_records_reports_not_run_without_model_calls(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(manifest().model_dump_json())
    process = subprocess.run([sys.executable, "-m", "technical_review.evaluation", "evaluate", "--manifest", str(path)], capture_output=True, text=True, check=False)
    assert process.returncode == 0
    assert json.loads(process.stdout)["status"] == "not_run"
