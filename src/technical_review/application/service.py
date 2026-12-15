"""Public application boundary used identically by MCP and the CLI."""
from __future__ import annotations

from pathlib import Path
from pydantic import ValidationError

from technical_review.domain import ReviewError, generate_id, validate
from technical_review.interfaces.models import validate_arguments
from technical_review.policy.query import reject_secrets
from technical_review.research import ResearchError
from technical_review.research.errors import source_diagnostics
from technical_review.application.common import EngineContext
from technical_review.application import case_ops, decision_ops, evidence_ops, experiment_ops, report_ops


HANDLERS = {
    "tr_runtime": case_ops.runtime,
    "tr_case_create": case_ops.create,
    "tr_case_get": case_ops.get,
    "tr_case_update": case_ops.update,
    "tr_plan_submit": case_ops.plan,
    "tr_work_next": case_ops.work_next,
    "tr_search": evidence_ops.search,
    "tr_source_acquire": evidence_ops.acquire,
    "tr_source_read": evidence_ops.read,
    "tr_analysis_submit": evidence_ops.analysis,
    "tr_experiment_prepare": experiment_ops.prepare,
    "tr_experiment_start": experiment_ops.start,
    "tr_job_get": experiment_ops.get_job,
    "tr_job_cancel": experiment_ops.cancel_job,
    "tr_decision_submit": decision_ops.submit,
    "tr_review_submit": decision_ops.review,
    "tr_report_export": report_ops.export,
    "tr_case_resume": case_ops.resume,
}


class ReviewEngine(EngineContext):
    def __init__(self, root: Path, export_root: Path | None = None, input_roots: list[Path] | None = None):
        super().__init__(root, export_root, input_roots)

    def call(self, tool_name: str, arguments: dict) -> dict:
        request_id, case_id = generate_id("req"), None
        try:
            reject_secrets(arguments)
            args = validate_arguments(tool_name, arguments)
            request_id = args["request_id"]
            case_id = args.get("case_id")
            result = HANDLERS[tool_name](self, args)
            if not case_id and tool_name == "tr_case_create":
                case_id = result.data["case"]["case_id"]
            envelope = {"contract_version": "1.0", "request_id": request_id, "status": result.status,
                        "data": result.data, "warnings": result.warnings, "error": None,
                        "input_revision": None, "event_seq": None}
        except ValidationError as exc:
            # Do not echo user input or secret values from Pydantic diagnostics.
            fields = [".".join(str(x) for x in error["loc"]) or "request" for error in exc.errors(include_input=False)]
            envelope = self._error(request_id, ReviewError("invalid_arguments", "The request does not match the strict operation schema.", fields,
                                                          suggested_action="Inspect the tool schema and supply the named fields without read-only projections."))
        except ReviewError as exc:
            envelope = self._error(request_id, exc)
        except ResearchError as exc:
            retry_ms = int(exc.retry_after_seconds * 1000) if exc.retry_after_seconds is not None else None
            envelope = self._error(request_id, ReviewError(exc.code, exc.message, retryable=exc.retryable,
                retry_after_ms=retry_ms,
                details={"diagnostics": source_diagnostics(exc.details, stage="request", retry_after_ms=retry_ms)},
                suggested_action="Correct the source request or disclose the access limitation."))
        except (ValueError, TypeError):
            envelope = self._error(request_id, ReviewError("invalid_arguments", "The request contains an invalid value or shape.",
                                                          suggested_action="Inspect the operation schema and retry with corrected input."))
        except Exception as exc:
            envelope = self._error(request_id, ReviewError("internal_error", f"The core could not complete the operation ({type(exc).__name__}).",
                                                          suggested_action="Preserve the case and report the operation and request identifier; no success was recorded."))
        if case_id:
            try:
                case = self.store.get_case(case_id)
                envelope.update(input_revision=case["input_revision"], event_seq=case["event_seq"])
            except ReviewError:
                pass
        validate("ToolResponse", envelope)
        return envelope

    @staticmethod
    def _error(request_id, error):
        return {"contract_version": "1.0", "request_id": request_id, "status": "error", "data": {}, "warnings": [],
                "error": error.to_dict(), "input_revision": None, "event_seq": None}

    def wait_job(self, case_id: str, job_id: str) -> dict:
        """Keep a CLI process alive while its owned experiment is running."""
        with self.jobs_lock:
            active = self.jobs.get(job_id)
        if active:
            try:
                active[1].join()
            except KeyboardInterrupt:
                active[0].set()
                active[1].join(timeout=10)
                raise
        return self.call("tr_job_get", {"case_id": case_id, "job_id": job_id})

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
