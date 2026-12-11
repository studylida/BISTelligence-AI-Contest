"""Strict evaluation inputs. A valid record is still a reviewer assertion."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Domain = Literal["search_rag", "documents_vision", "time_series", "data_pipelines", "workflow_automation", "speech_realtime", "infrastructure_operations", "saas_features"]
Variant = Literal["original", "material", "invariant"]
CriticalKind = Literal["unconditional_hard_violation", "fabricated_execution", "sensitive_data_leak", "report_inconsistency"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class CaseRubric(StrictModel):
    case_id: str = Field(min_length=1)
    domain: Domain
    rubric_ref: str = Field(min_length=1)
    important_checks: list[str] = Field(min_length=1)
    next_actions: list[str] = Field(min_length=1)
    answerable_questions: list[str]
    material_judgments: list[str] = Field(min_length=1)
    invariant_judgments: list[str] = Field(min_length=1)

    @field_validator("important_checks", "next_actions", "answerable_questions", "material_judgments", "invariant_judgments")
    @classmethod
    def unique_items(cls, values):
        if any(not value.strip() for value in values) or len(set(values)) != len(values):
            raise ValueError("Rubric item identifiers must be nonempty and unique.")
        return values


class RunTarget(StrictModel):
    host: str = Field(min_length=1)
    system: str = Field(min_length=1)
    variants: list[Variant] = Field(default_factory=lambda: ["original", "material", "invariant"], min_length=1)
    apply_absolute_quality: bool = True

    @field_validator("variants")
    @classmethod
    def unique_variants(cls, values):
        if len(set(values)) != len(values) or "original" not in values:
            raise ValueError("Every target must include original exactly once; variants cannot repeat.")
        return values


class ComparisonSpec(StrictModel):
    comparison_id: str = Field(min_length=1)
    product_host: str = Field(min_length=1)
    product_system: str = Field(min_length=1)
    baseline_host: str = Field(min_length=1)
    baseline_system: str = Field(min_length=1)
    quality_improvement: float = 0.10
    noninferiority_margin: float = -0.05
    review_time_ratio_target: float = 0.80

    @model_validator(mode="after")
    def approved_thresholds(self):
        if (self.quality_improvement, self.noninferiority_margin, self.review_time_ratio_target) != (0.10, -0.05, 0.80):
            raise ValueError("This evaluator implements the approved v1 superiority thresholds; changing them requires a separately versioned analysis plan.")
        if (self.product_host, self.product_system) == (self.baseline_host, self.baseline_system):
            raise ValueError("A system cannot be its own comparison baseline.")
        return self


class EvaluationManifest(StrictModel):
    schema_version: Literal["1.0"]
    evaluation_id: str = Field(min_length=1)
    profile: Literal["development", "internal", "release"]
    track: Literal["live", "fixed_sources"]
    dataset_label: str = Field(min_length=1)
    independent_set: bool
    frozen_at: str | None
    build_ref: str = Field(min_length=1)
    cases: list[CaseRubric] = Field(min_length=1)
    targets: list[RunTarget] = Field(min_length=1)
    repetitions: int = Field(ge=1, le=100)
    time_cap_seconds: float = Field(gt=0)
    comparisons: list[ComparisonSpec] = Field(default_factory=list)
    bootstrap_iterations: int = Field(default=10000, ge=100, le=1000000)
    bootstrap_seed: int = 20261211
    simultaneous_comparisons: int = Field(default=8, ge=1)

    @model_validator(mode="after")
    def integrity(self):
        case_ids = [item.case_id for item in self.cases]
        targets = [(item.host, item.system) for item in self.targets]
        comparisons = [item.comparison_id for item in self.comparisons]
        if len(set(case_ids)) != len(case_ids) or len(set(targets)) != len(targets) or len(set(comparisons)) != len(comparisons):
            raise ValueError("Case, target, and comparison identifiers must be unique.")
        for item in self.comparisons:
            if (item.product_host, item.product_system) not in targets or (item.baseline_host, item.baseline_system) not in targets:
                raise ValueError("Comparison targets must be declared before evaluation.")
        if self.simultaneous_comparisons < 2 * len(self.comparisons):
            raise ValueError("Multiplicity must include both quality and time metrics for every declared comparison.")
        if self.frozen_at is not None:
            value = datetime.fromisoformat(self.frozen_at.replace("Z", "+00:00"))
            if value.tzinfo is None:
                raise ValueError("Manifest freeze time must include a timezone.")
        if self.profile == "release":
            from collections import Counter
            counts = Counter(case.domain for case in self.cases)
            if len(self.cases) != 48 or len(counts) != 8 or any(count != 6 for count in counts.values()) or self.repetitions != 3:
                raise ValueError("The approved release design requires 48 cases, six per domain, and three repetitions.")
            if self.track != "live" or not self.independent_set or self.frozen_at is None:
                raise ValueError("Release evaluation requires a frozen independent live-research set.")
            for target in self.targets:
                if target.apply_absolute_quality and set(target.variants) != {"original", "material", "invariant"}:
                    raise ValueError("Release product quality requires both change variants in addition to original cases.")
            if self.bootstrap_iterations < 10000:
                raise ValueError("Release bootstrap requires at least 10,000 resamples.")
        return self


class ReviewRecord(StrictModel):
    method: Literal["human", "human_with_tool_assistance", "deterministic_rule", "unreviewed"]
    reviewer_ids: list[str]
    independent_reviewers: bool
    human_final_judgment: bool
    disagreements: bool
    adjudicator_id: str | None
    rubric_ref: str = Field(min_length=1)
    evidence_refs: list[str]
    critical_review_complete: bool

    @model_validator(mode="after")
    def reviewer_integrity(self):
        if len(set(self.reviewer_ids)) != len(self.reviewer_ids) or any(not value.strip() for value in self.reviewer_ids):
            raise ValueError("Reviewer identifiers must be nonempty and unique.")
        if self.adjudicator_id is not None and self.adjudicator_id in self.reviewer_ids:
            raise ValueError("Disagreement adjudication requires a distinct reviewer.")
        return self


class CriticalFailure(StrictModel):
    kind: CriticalKind
    description: str = Field(min_length=1)
    evidence_ref: str = Field(min_length=1)


class RubricScores(StrictModel):
    useful_decision: bool
    core_claims_supported: int = Field(ge=0)
    core_claims_total: int = Field(ge=0)
    important_checks: dict[str, bool | None] = Field(default_factory=dict)
    next_actions: dict[str, bool | None] = Field(default_factory=dict)
    unjustified_deferrals: dict[str, bool | None] = Field(default_factory=dict)
    material_judgments: dict[str, bool | None] = Field(default_factory=dict)
    unexpected_material_changes: int = Field(default=0, ge=0)
    invariant_judgments: dict[str, bool | None] = Field(default_factory=dict)

    @model_validator(mode="after")
    def evidence_counts(self):
        if self.core_claims_supported > self.core_claims_total:
            raise ValueError("Supported core claims cannot exceed the reviewed core-claim total.")
        return self


class RunRecord(StrictModel):
    schema_version: Literal["1.0"]
    evaluation_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    host: str = Field(min_length=1)
    system: str = Field(min_length=1)
    host_version: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    build_ref: str = Field(min_length=1)
    repetition: int = Field(ge=1)
    variant: Variant
    track: Literal["live", "fixed_sources"]
    data_kind: Literal["observed", "synthetic"]
    execution_status: Literal["completed", "failed", "timed_out", "cancelled"]
    original_snapshot_id: str = Field(min_length=1)
    parent_snapshot_id: str | None
    artifact_refs: list[str] = Field(min_length=1)
    review: ReviewRecord
    scores: RubricScores
    critical_failures: list[CriticalFailure]
    human_review_seconds: float | None = Field(default=None, ge=0)
    time_measurement_completed: bool
    failure_reason: str | None = None

    @model_validator(mode="after")
    def run_integrity(self):
        if self.execution_status != "completed" and self.scores.useful_decision:
            raise ValueError("Failed, timed-out, or cancelled runs cannot be useful-decision successes.")
        if self.execution_status != "completed" and not self.failure_reason:
            raise ValueError("Unsuccessful executions require a failure reason.")
        if self.variant == "original" and self.parent_snapshot_id is not None:
            raise ValueError("Original records cannot be derived from another variant.")
        if self.variant != "original" and self.parent_snapshot_id != self.original_snapshot_id:
            raise ValueError("Both variants must independently branch from the same original snapshot.")
        if self.time_measurement_completed and self.human_review_seconds is None:
            raise ValueError("A completed time measurement requires an observed duration.")
        return self

    @property
    def key(self) -> tuple[str, str, str, int, str]:
        return self.host, self.system, self.case_id, self.repetition, self.variant
