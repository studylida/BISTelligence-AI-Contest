"""Strict public operation inputs, shared by MCP, CLI and the application.

Domain payloads are checked again against the versioned domain contract by the
application. A read projection is deliberately not an accepted write payload.
"""
from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

JsonObject = dict[str, JsonValue]
NonEmpty = Annotated[str, Field(min_length=1, max_length=12000)]
EntityId = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*_[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")]
Revision = Annotated[int, Field(ge=1)]
ResearchMode = Literal["host_and_public", "public_catalogs", "supplied_sources", "unavailable"]
AnalysisKind = Literal["Capability", "CandidateVersion", "Discovery", "Claim", "RequirementAssessment", "SolutionPlan"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    @model_validator(mode="before")
    @classmethod
    def finite_json(cls, value):
        # Nested JsonValue floats must also reject NaN/Infinity.
        if isinstance(value, dict):
            json.dumps(value, ensure_ascii=False, allow_nan=False)
        return value


class EntityRef(StrictModel):
    id: EntityId
    entity_revision: Revision


class Request(StrictModel):
    contract_version: Literal["1.0"] = "1.0"
    request_id: EntityId = Field(default_factory=lambda: f"req_{uuid4()}")


class CaseRequest(Request):
    case_id: EntityId


class Mutation(CaseRequest):
    expected_input_revision: Revision
    idempotency_key: Annotated[str, Field(min_length=1, max_length=256)]


class RuntimeRequest(Request):
    host_capabilities: JsonObject = Field(default_factory=dict)
    probe_network: bool = False
    domain_schemas: list[Annotated[str, Field(min_length=1, max_length=80)]] = Field(
        default_factory=list, max_length=30,
        description="Return schemas only for these domain artifact kinds, for example Claim or Decision. "
                    "An empty list returns available kind names without schema documents. "
                    "Host-submission schemas omit core-owned read projections.",
    )


class CaseCreateRequest(Request):
    idea: NonEmpty
    goal: NonEmpty | None = None
    requirements: list[JsonObject] = Field(default_factory=list, max_length=200)
    assumptions: list[JsonObject] = Field(default_factory=list, max_length=200)
    policy: JsonObject = Field(default_factory=dict)
    research_mode: ResearchMode = "public_catalogs"
    idempotency_key: Annotated[str, Field(min_length=1, max_length=256)]

    @model_validator(mode="after")
    def clean_initial_entities(self):
        for kind, items in (("Requirement", self.requirements), ("Assumption", self.assumptions)):
            for item in items:
                reject_readonly(kind, item)
        return self


class CaseGetRequest(CaseRequest):
    sections: list[str] = Field(default_factory=list, max_length=30)
    cursor: str | None = None
    limit: Annotated[int, Field(ge=1, le=500)] = 100


class Change(StrictModel):
    op: Literal["add", "replace", "remove"]
    kind: Literal["goal", "policy", "Requirement", "Assumption"]
    id: EntityId | None = None
    expected_entity_revision: Revision | None = None
    value: JsonValue = None

    @model_validator(mode="after")
    def validate_change(self):
        if self.op != "remove" and "value" not in self.model_fields_set:
            raise ValueError("add and replace require an explicit value")
        if self.kind in {"Requirement", "Assumption"}:
            if self.op != "add" and (not self.id or self.expected_entity_revision is None):
                raise ValueError("replace/remove require id and expected_entity_revision")
            if self.op != "remove":
                if not isinstance(self.value, dict):
                    raise ValueError("entity changes require an object value")
                reject_readonly(self.kind, self.value)
        return self


class CaseUpdateRequest(Mutation):
    changes: list[Change] = Field(min_length=1, max_length=200)


class TaskCompletion(StrictModel):
    task_ref: EntityRef
    result_refs: list[EntityRef] = Field(default_factory=list, max_length=200)
    state: Literal["done", "waiting_input", "waiting_resource", "failed", "cancelled"]
    reason: NonEmpty | None = None

    @model_validator(mode="after")
    def explain_incomplete(self):
        if self.state != "done" and self.reason is None:
            raise ValueError("unfinished tasks require a reason")
        return self


class PlanSubmitRequest(Mutation):
    tasks: list[JsonObject] = Field(default_factory=list, max_length=200)
    completions: list[TaskCompletion] = Field(default_factory=list, max_length=200)

    @model_validator(mode="after")
    def check_tasks(self):
        if not self.tasks and not self.completions:
            raise ValueError("submit at least one task or completion")
        for task in self.tasks:
            reject_readonly("PlanTask", task)
        return self


class WorkNextRequest(CaseRequest):
    pass


class SearchRequest(CaseRequest):
    expected_input_revision: Revision | None = None
    query: NonEmpty
    provider: Literal["host", "github", "crossref", "arxiv"] = "host"
    task_ref: EntityRef | None = None
    limit: Annotated[int, Field(ge=1, le=50)] = 10
    idempotency_key: Annotated[str, Field(min_length=1, max_length=256)]


class SourceAcquireRequest(CaseRequest):
    expected_input_revision: Revision | None = None
    mode: Literal["url", "text", "file"]
    url: str | None = None
    text: Annotated[str, Field(max_length=2_000_000)] | None = None
    path: str | None = None
    provenance: Literal["imported_host_record", "user_supplied"] | None = None
    version_scope: NonEmpty = "unverified"
    idempotency_key: Annotated[str, Field(min_length=1, max_length=256)]

    @model_validator(mode="after")
    def require_content(self):
        field = {"url": "url", "text": "text", "file": "path"}[self.mode]
        if getattr(self, field) is None:
            raise ValueError(f"{self.mode} acquisition requires {field}")
        if self.mode != "text" and self.provenance is not None:
            raise ValueError("provenance can be declared only for imported text")
        if self.mode == "text" and self.provenance is None:
            raise ValueError("imported text requires an explicit provenance declaration")
        if self.mode != "file" and self.path is not None:
            raise ValueError("path is only valid for file acquisition")
        if self.mode != "text" and self.text is not None:
            raise ValueError("text is only valid for text acquisition")
        if self.mode == "file" and self.url is not None:
            raise ValueError("url is not a file-acquisition parameter")
        return self


class SourceReadRequest(CaseRequest):
    receipt_id: EntityId
    offset: Annotated[int, Field(ge=0)] = 0
    limit: Annotated[int, Field(ge=1, le=20_000)] = 12_000
    query: NonEmpty | None = None
    hit_limit: Annotated[int, Field(ge=1, le=12)] = 6
    required_ranges: dict[
        Annotated[str, Field(pattern=r"^(0|[1-9][0-9]{0,9})$")],
        Annotated[list[Annotated[list[Annotated[int, Field(ge=0)]], Field(min_length=2, max_length=2)]],
                  Field(min_length=1, max_length=8)],
    ] = Field(default_factory=dict, max_length=32)

    @model_validator(mode="after")
    def check_context_mode(self):
        if self.query is None:
            if self.required_ranges or self.hit_limit != 6:
                raise ValueError("hit_limit and required_ranges require a context query")
        elif not self.query.strip() or self.offset != 0:
            raise ValueError("context queries must be nonempty and use the whole source, without an offset")
        if any(end <= start for ranges in self.required_ranges.values() for start, end in ranges):
            raise ValueError("required ranges must be nonempty [start,end) character ranges")
        return self


class AnalysisItem(StrictModel):
    kind: AnalysisKind
    payload: JsonObject
    expected_entity_revision: Revision | None = None

    @model_validator(mode="after")
    def check_projection(self):
        reject_readonly(self.kind, self.payload)
        if self.kind == "Discovery" and self.payload.get("provenance") == "core_observed":
            raise ValueError("host analysis cannot assert core-observed discovery")
        return self


class AnalysisSubmitRequest(Mutation):
    items: list[AnalysisItem] = Field(min_length=1, max_length=200)


class ExperimentPrepareRequest(Mutation):
    spec: JsonObject

    @model_validator(mode="after")
    def check_projection(self):
        reject_readonly("ExperimentSpec", self.spec)
        return self


class ExperimentStartRequest(CaseRequest):
    expected_input_revision: Revision | None = None
    spec_ref: EntityRef
    idempotency_key: Annotated[str, Field(min_length=1, max_length=256)]
    retry_of: EntityId | None = None


class JobGetRequest(CaseRequest):
    job_id: EntityId


class JobCancelRequest(JobGetRequest):
    expected_input_revision: Revision | None = None
    idempotency_key: Annotated[str, Field(min_length=1, max_length=256)]


class DecisionSubmitRequest(Mutation):
    decision: JsonObject

    @model_validator(mode="after")
    def check_projection(self):
        reject_readonly("Decision", self.decision)
        return self


class ReviewSubmitRequest(Mutation):
    review: JsonObject


class ReportExportRequest(CaseRequest):
    expected_input_revision: Revision | None = None
    decision_ref: EntityRef | None = None
    snapshot_id: EntityId | None = None
    formats: list[Literal["markdown", "html", "json"]] = Field(default_factory=lambda: ["markdown", "html", "json"], min_length=1)
    idempotency_key: Annotated[str, Field(min_length=1, max_length=256)]

    @model_validator(mode="after")
    def require_basis(self):
        if self.decision_ref is None and self.snapshot_id is None:
            raise ValueError("decision_ref or snapshot_id is required")
        if len(set(self.formats)) != len(self.formats):
            raise ValueError("formats must not contain duplicates")
        return self


class CaseResumeRequest(CaseRequest):
    pass


@lru_cache(maxsize=1)
def domain_schema() -> dict:
    return json.loads(files("technical_review.contracts").joinpath("domain-v1.schema.json").read_text(encoding="utf-8"))


def reject_readonly(kind: str, payload: dict) -> None:
    properties = domain_schema()["$defs"][kind].get("properties", {})
    blocked = [key for key, spec in properties.items() if spec.get("readOnly") and key in payload]
    if blocked:
        raise ValueError(f"{kind} fields are core-owned read projections: {', '.join(blocked)}")


TOOL_MODELS: dict[str, type[Request]] = {
    "tr_runtime": RuntimeRequest,
    "tr_case_create": CaseCreateRequest,
    "tr_case_get": CaseGetRequest,
    "tr_case_update": CaseUpdateRequest,
    "tr_plan_submit": PlanSubmitRequest,
    "tr_work_next": WorkNextRequest,
    "tr_search": SearchRequest,
    "tr_source_acquire": SourceAcquireRequest,
    "tr_source_read": SourceReadRequest,
    "tr_analysis_submit": AnalysisSubmitRequest,
    "tr_experiment_prepare": ExperimentPrepareRequest,
    "tr_experiment_start": ExperimentStartRequest,
    "tr_job_get": JobGetRequest,
    "tr_job_cancel": JobCancelRequest,
    "tr_decision_submit": DecisionSubmitRequest,
    "tr_review_submit": ReviewSubmitRequest,
    "tr_report_export": ReportExportRequest,
    "tr_case_resume": CaseResumeRequest,
}


def validate_arguments(tool_name: str, arguments: dict) -> dict:
    """Validate without coercing host input or silently dropping unknown fields."""
    try:
        model = TOOL_MODELS[tool_name]
    except KeyError:
        raise ValueError(f"Unknown tool: {tool_name}") from None
    return model.model_validate(arguments).model_dump(mode="json")
