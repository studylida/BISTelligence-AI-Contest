"""Denominator-aware quality gates and predeclared paired comparisons."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from statistics import fmean

from technical_review.evaluation.models import CaseRubric, ComparisonSpec, EvaluationManifest, RunRecord, RunTarget
from technical_review.evaluation.statistics import paired_case_bootstrap


def _ratio(numerator: int, denominator: int, threshold: float, *, at_least: bool = True, unscored: int = 0) -> dict:
    value = numerator / denominator if denominator and not unscored else None
    criterion = None if value is None or unscored else ((value >= threshold or math.isclose(value, threshold, abs_tol=1e-12)) if at_least else (value <= threshold or math.isclose(value, threshold, abs_tol=1e-12)))
    return {"numerator": numerator, "denominator": denominator, "value": value,
            "unscored": unscored, "threshold": threshold, "direction": "at_least" if at_least else "at_most",
            "criterion_met": criterion, "status": "not_applicable" if not denominator else "unscored" if unscored else "scored"}


def _review_complete(record: RunRecord, manifest: EvaluationManifest) -> bool:
    review = record.review
    if not review.critical_review_complete or not review.evidence_refs or review.method == "unreviewed":
        return False
    if review.disagreements and not review.adjudicator_id:
        return False
    if manifest.profile == "release":
        return (review.method in {"human", "human_with_tool_assistance"} and review.human_final_judgment
                and review.independent_reviewers and len(review.reviewer_ids) >= 2)
    return bool(review.reviewer_ids) or review.method == "deterministic_rule"


def _useful(record: RunRecord | None, manifest: EvaluationManifest) -> bool:
    return bool(record and record.execution_status == "completed" and record.scores.useful_decision
                and not record.critical_failures and _review_complete(record, manifest))


def _score_complete(record: RunRecord, case: CaseRubric, manifest: EvaluationManifest) -> bool:
    if not _review_complete(record, manifest):
        return False
    if record.variant == "original":
        pairs = [(case.important_checks, record.scores.important_checks), (case.next_actions, record.scores.next_actions),
                 (case.answerable_questions, record.scores.unjustified_deferrals)]
    elif record.variant == "material":
        pairs = [(case.material_judgments, record.scores.material_judgments)]
    else:
        pairs = [(case.invariant_judgments, record.scores.invariant_judgments)]
    return all(all(values.get(identifier) is not None for identifier in expected) for expected, values in pairs)


def validate_records(manifest: EvaluationManifest, records: list[RunRecord]) -> dict[tuple, RunRecord]:
    cases = {case.case_id: case for case in manifest.cases}
    targets = {(target.host, target.system): target for target in manifest.targets}
    indexed = {}
    run_ids = set()
    kinds = {record.data_kind for record in records}
    if len(kinds) > 1:
        raise ValueError("Observed and synthetic records cannot be pooled in one evaluation.")
    for record in records:
        if record.evaluation_id != manifest.evaluation_id or record.track != manifest.track or record.build_ref != manifest.build_ref:
            raise ValueError("Record evaluation, track, and build must match the frozen manifest.")
        if record.case_id not in cases or (record.host, record.system) not in targets:
            raise ValueError("A record references an undeclared case or target.")
        if record.repetition > manifest.repetitions or record.variant not in targets[record.host, record.system].variants:
            raise ValueError("A record has an undeclared repetition or variant.")
        if record.key in indexed or record.run_id in run_ids:
            raise ValueError("Duplicate run IDs or case/target/repetition/variant cells cannot be averaged or overwritten.")
        case = cases[record.case_id]
        if record.review.rubric_ref != case.rubric_ref:
            raise ValueError("Record review must cite the declared case rubric.")
        mappings = [(case.important_checks, record.scores.important_checks), (case.next_actions, record.scores.next_actions),
                    (case.answerable_questions, record.scores.unjustified_deferrals), (case.material_judgments, record.scores.material_judgments),
                    (case.invariant_judgments, record.scores.invariant_judgments)]
        if any(set(values) - set(expected) for expected, values in mappings):
            raise ValueError("Rubric numerators cannot be inflated with undeclared output items.")
        indexed[record.key] = record
        run_ids.add(record.run_id)
    for record in records:
        if record.variant != "original":
            original = indexed.get((record.host, record.system, record.case_id, record.repetition, "original"))
            if original is not None and original.original_snapshot_id != record.original_snapshot_id:
                raise ValueError("A variant does not branch from its matching original run snapshot.")
    for comparison in manifest.comparisons:
        if comparison.product_host != comparison.baseline_host or comparison.baseline_system not in {"P", "S"}:
            continue
        for case in manifest.cases:
            for repetition in range(1, manifest.repetitions + 1):
                product = indexed.get((comparison.product_host, comparison.product_system, case.case_id, repetition, "original"))
                baseline = indexed.get((comparison.baseline_host, comparison.baseline_system, case.case_id, repetition, "original"))
                if product and baseline and (product.host_version, product.model_version) != (baseline.host_version, baseline.model_version):
                    raise ValueError("Controlled P/S/F pairs must use the same host and model versions.")
    return indexed


def _item_metric(manifest: EvaluationManifest, indexed: dict, target: RunTarget, cases: list[CaseRubric], *, variant: str, field: str, required_field: str, threshold: float, at_least: bool = True) -> dict:
    numerator = denominator = unscored = 0
    for case in cases:
        expected = getattr(case, required_field)
        for repetition in range(1, manifest.repetitions + 1):
            record = indexed.get((target.host, target.system, case.case_id, repetition, variant))
            values = getattr(record.scores, field) if record and _review_complete(record, manifest) else {}
            denominator += len(expected)
            numerator += sum(values.get(identifier) is True for identifier in expected)
            unscored += sum(values.get(identifier) is None for identifier in expected)
    return _ratio(numerator, denominator, threshold, at_least=at_least, unscored=unscored)


def _evidence_metric(manifest: EvaluationManifest, indexed: dict, target: RunTarget, cases: list[CaseRubric], threshold: float) -> dict:
    supported = total = unscored = 0
    for case in cases:
        for repetition in range(1, manifest.repetitions + 1):
            record = indexed.get((target.host, target.system, case.case_id, repetition, "original"))
            if not record or not _review_complete(record, manifest):
                unscored += 1
            elif record:
                supported += record.scores.core_claims_supported
                total += record.scores.core_claims_total
    result = _ratio(supported, total, threshold, unscored=unscored)
    result["denominator_basis"] = "All reviewer-identified decisive claims in observed original outputs; omitted required topics are counted by important_checks."
    return result


def _target_report(manifest: EvaluationManifest, indexed: dict, target: RunTarget) -> dict:
    expected = [(target.host, target.system, case.case_id, repetition, variant)
                for case in manifest.cases for repetition in range(1, manifest.repetitions + 1) for variant in target.variants]
    found = [indexed[key] for key in expected if key in indexed]
    missing = [key for key in expected if key not in indexed]
    cases = {case.case_id: case for case in manifest.cases}
    unreviewed = [record.run_id for record in found if not _score_complete(record, cases[record.case_id], manifest)]
    critical = [dict(run_id=record.run_id, case_id=record.case_id, **failure.model_dump()) for record in found for failure in record.critical_failures]
    repetitions = []
    domains = defaultdict(list)
    for case in manifest.cases:
        domains[case.domain].append(case)
    for repetition in range(1, manifest.repetitions + 1):
        per_domain = {}
        total = 0
        for domain, domain_cases in domains.items():
            domain_records = [indexed.get((target.host, target.system, case.case_id, repetition, "original")) for case in domain_cases]
            useful = sum(_useful(record, manifest) for record in domain_records)
            total += useful
            missing_scores = sum(record is None or not _review_complete(record, manifest) for record in domain_records)
            per_domain[domain] = _ratio(useful, len(domain_cases), 5 / 6, unscored=missing_scores)
        repetitions.append({"repetition": repetition, "overall": _ratio(total, len(manifest.cases), 43 / 48, unscored=sum(group["unscored"] for group in per_domain.values())), "domains": per_domain})
    metrics = {
        "core_evidence": _evidence_metric(manifest, indexed, target, manifest.cases, 0.95),
        "important_checks": _item_metric(manifest, indexed, target, manifest.cases, variant="original", field="important_checks", required_field="important_checks", threshold=0.90),
        "next_actions": _item_metric(manifest, indexed, target, manifest.cases, variant="original", field="next_actions", required_field="next_actions", threshold=0.90),
        "unjustified_deferrals": _item_metric(manifest, indexed, target, manifest.cases, variant="original", field="unjustified_deferrals", required_field="answerable_questions", threshold=0.05, at_least=False),
    }
    domain_metrics = {domain: {"core_evidence": _evidence_metric(manifest, indexed, target, domain_cases, 0.90),
                               "important_checks": _item_metric(manifest, indexed, target, domain_cases, variant="original", field="important_checks", required_field="important_checks", threshold=0.85)}
                      for domain, domain_cases in domains.items()}
    if "material" in target.variants:
        metrics["change_recall"] = _item_metric(manifest, indexed, target, manifest.cases, variant="material", field="material_judgments", required_field="material_judgments", threshold=0.95)
        true_positive = metrics["change_recall"]["numerator"]
        false_positive = sum(record.scores.unexpected_material_changes for record in found if record.variant == "material" and _review_complete(record, manifest))
        metrics["change_precision"] = _ratio(true_positive, true_positive + false_positive, 0.90, unscored=metrics["change_recall"]["unscored"])
    if "invariant" in target.variants:
        metrics["invariant_stability"] = _item_metric(manifest, indexed, target, manifest.cases, variant="invariant", field="invariant_judgments", required_field="invariant_judgments", threshold=0.95)
    gates = [value["criterion_met"] for value in metrics.values()]
    gates += [value["criterion_met"] for group in domain_metrics.values() for value in group.values()]
    gates += [repetition["overall"]["criterion_met"] for repetition in repetitions]
    gates += [value["criterion_met"] for repetition in repetitions for value in repetition["domains"].values()]
    if not found:
        status = "not_run"
    elif critical:
        status = "failed"
    elif missing or unreviewed or any(value is None for value in gates):
        status = "incomplete"
    elif all(gates):
        status = "criteria_met"
    else:
        status = "failed"
    synthetic = bool(found and found[0].data_kind == "synthetic")
    return {"host": target.host, "system": target.system, "quality_gate_applicable": target.apply_absolute_quality,
            "status": "diagnostic_only" if synthetic else status, "criteria_status": status,
            "expected_records": len(expected), "observed_records": len(found) if not synthetic else 0,
            "synthetic_records": len(found) if synthetic else 0, "missing_count": len(missing),
            "missing_cells": [list(key) for key in missing], "unreviewed_run_ids": unreviewed,
            "critical_failures": critical, "critical_failure_count": len(critical),
            "release_quality_pass": status == "criteria_met" and manifest.profile == "release" and not synthetic,
            "useful_decisions_per_repetition": repetitions, "metrics": metrics, "domain_metrics": domain_metrics,
            "observed_host_versions": sorted({record.host_version for record in found if record.data_kind == "observed"}),
            "observed_model_versions": sorted({record.model_version for record in found if record.data_kind == "observed"}),
            "execution_status_counts": dict(Counter(record.execution_status for record in found))}


def _review_time(record: RunRecord, manifest: EvaluationManifest) -> float | None:
    if not _useful(record, manifest):
        return manifest.time_cap_seconds
    if not record.time_measurement_completed or record.human_review_seconds is None:
        return None
    return min(record.human_review_seconds, manifest.time_cap_seconds)


def _comparison(manifest: EvaluationManifest, indexed: dict, comparison: ComparisonSpec, targets: dict, *, iterations: int | None, seed: int | None) -> dict:
    result = {"comparison_id": comparison.comparison_id, "status": "not_run", "superiority_demonstrated": False,
              "product": [comparison.product_host, comparison.product_system], "baseline": [comparison.baseline_host, comparison.baseline_system]}
    missing = []
    unreviewed = []
    clusters = []
    participating = []
    for case in manifest.cases:
        products, baselines = [], []
        for repetition in range(1, manifest.repetitions + 1):
            for host, system, destination in [(comparison.product_host, comparison.product_system, products),
                                               (comparison.baseline_host, comparison.baseline_system, baselines)]:
                key = (host, system, case.case_id, repetition, "original")
                record = indexed.get(key)
                if record is None:
                    missing.append(list(key))
                else:
                    destination.append(record)
                    participating.append(record)
                    if not _score_complete(record, case, manifest):
                        unreviewed.append(record.run_id)
        if len(products) == len(baselines) == manifest.repetitions:
            product_times = [_review_time(record, manifest) for record in products]
            baseline_times = [_review_time(record, manifest) for record in baselines]
            clusters.append({"case_id": case.case_id, "domain": case.domain,
                             "quality_product": fmean(_useful(record, manifest) for record in products),
                             "quality_baseline": fmean(_useful(record, manifest) for record in baselines),
                             "time_product": fmean(product_times) if all(value is not None for value in product_times) else None,
                             "time_baseline": fmean(baseline_times) if all(value is not None for value in baseline_times) else None})
    result.update(missing_count=len(missing), missing_cells=missing, unreviewed_run_ids=unreviewed, paired_cases=len(clusters))
    if not participating:
        return result
    if missing or unreviewed:
        result["status"] = "incomplete"
        return result
    statistical = paired_case_bootstrap(clusters, iterations=iterations or manifest.bootstrap_iterations,
                                       seed=manifest.bootstrap_seed if seed is None else seed, multiplicity=manifest.simultaneous_comparisons)
    quality = statistical["quality_difference"]
    timing = statistical["review_time_ratio"]
    quality_path = (quality["point"] >= comparison.quality_improvement or math.isclose(quality["point"], comparison.quality_improvement, abs_tol=1e-12)) and quality["simultaneous"][0] > 0
    time_path = (timing["point"] is not None and timing["simultaneous"] is not None
                 and quality["simultaneous"][0] > comparison.noninferiority_margin
                 and (timing["point"] <= comparison.review_time_ratio_target or math.isclose(timing["point"], comparison.review_time_ratio_target, abs_tol=1e-12))
                 and timing["simultaneous"][1] < 1)
    synthetic = participating[0].data_kind == "synthetic"
    plan_changed = (iterations is not None and iterations != manifest.bootstrap_iterations) or (seed is not None and seed != manifest.bootstrap_seed)
    product_quality = targets[comparison.product_host, comparison.product_system]["release_quality_pass"]
    eligible = not synthetic and not plan_changed and manifest.profile == "release" and product_quality
    met = bool(quality_path or time_path)
    result.update(status="diagnostic_only" if synthetic else "criteria_met" if met else "not_demonstrated", statistics=statistical,
                  quality_path_met=quality_path, efficiency_path_met=bool(time_path), criterion_met=met,
                  claim_eligible=eligible, superiority_demonstrated=eligible and met,
                  analysis_plan_changed=plan_changed, time_complete=timing["status"] == "estimated",
                  time_policy="Unsuccessful or unusable runs retain the preregistered time cap; successful complete observations use recorded human review time.",
                  scope="Declared original cases, targets, model/host versions, access, and budgets only.")
    return result


def _full_matrix(manifest: EvaluationManifest, reports: list[dict]) -> dict:
    def host_name(value):
        normalized = value.lower().replace("_", "-").replace(" ", "-")
        return "claude-code" if normalized in {"claude", "claudecode"} else normalized

    declared = {(host_name(target.host), target.system) for target in manifest.targets}
    required_products = {("codex", "F"), ("claude-code", "F"), ("antigravity", "F")}
    product_reports = {(host_name(report["host"]), report["system"]): report for report in reports if report["quality_gate_applicable"]}
    products_present = required_products <= set(product_reports)
    products_pass = products_present and all(product_reports[key]["release_quality_pass"] for key in required_products)
    control_targets = {("codex", system) for system in ("P", "S", "F")}
    controls_present = control_targets <= declared
    comparable = [item for item in manifest.comparisons if host_name(item.product_host) == "codex" and item.product_system == "F"]
    baselines = {(host_name(item.baseline_host), item.baseline_system) for item in comparable}
    control_comparisons = {("codex", "P"), ("codex", "S")} <= baselines
    external = {item for item in baselines if item[0] not in {"codex", "claude-code", "antigravity"}}
    full_declared = products_present and controls_present and control_comparisons and len(external) >= 2
    all_observed = bool(reports) and all(report["missing_count"] == 0 and not report["unreviewed_run_ids"] and report["synthetic_records"] == 0 for report in reports)
    return {"approved_full_matrix_declared": full_declared,
            "expected_original_runs": len(manifest.cases) * manifest.repetitions * len(manifest.targets),
            "three_host_product_quality_pass": bool(products_pass),
            "approved_full_campaign_complete": bool(full_declared and all_observed and manifest.profile == "release"),
            "external_comparator_count": len(external),
            "limitation": "Target-specific results do not establish completion of omitted hosts or comparisons."}


def evaluate(manifest: EvaluationManifest, records: list[RunRecord], *, bootstrap_iterations: int | None = None, bootstrap_seed: int | None = None) -> dict:
    if bootstrap_iterations is not None and (type(bootstrap_iterations) is not int or not 100 <= bootstrap_iterations <= 1000000):
        raise ValueError("Bootstrap overrides must be integers from 100 through 1,000,000.")
    if bootstrap_seed is not None and type(bootstrap_seed) is not int:
        raise ValueError("Bootstrap seed must be an integer.")
    indexed = validate_records(manifest, records)
    target_reports = [_target_report(manifest, indexed, target) for target in manifest.targets]
    targets = {(item["host"], item["system"]): item for item in target_reports}
    comparisons = [_comparison(manifest, indexed, comparison, targets, iterations=bootstrap_iterations, seed=bootstrap_seed) for comparison in manifest.comparisons]
    matrix = _full_matrix(manifest, target_reports)
    required = [report for report in target_reports if report["quality_gate_applicable"]]
    synthetic = bool(records and records[0].data_kind == "synthetic")
    if not records:
        status = "not_run"
    elif synthetic:
        status = "diagnostic_only"
    elif any(report["criteria_status"] == "failed" for report in required):
        status = "failed"
    elif any(report["criteria_status"] in {"incomplete", "not_run"} for report in target_reports):
        status = "incomplete"
    elif required and all(report["criteria_status"] == "criteria_met" for report in required):
        status = "criteria_met"
    else:
        status = "incomplete"
    return {"schema_version": "1.0", "evaluation_id": manifest.evaluation_id, "profile": manifest.profile, "track": manifest.track,
            "dataset_label": manifest.dataset_label, "status": status, "independent_set": manifest.independent_set,
            "release_quality_pass": matrix["three_host_product_quality_pass"], "matrix": matrix,
            "all_declared_comparisons_demonstrated": bool(comparisons) and all(item["superiority_demonstrated"] for item in comparisons),
            "targets": target_reports, "comparisons": comparisons,
            "limitations": ["Scores are supplied by reviewers; schema validation does not verify that reviews or artifact observations occurred.",
                            "Development, fixed-source, and synthetic results do not establish independent release quality or market-wide superiority.",
                            "N/A denominators and missing reviews are not treated as passing measurements."]}
