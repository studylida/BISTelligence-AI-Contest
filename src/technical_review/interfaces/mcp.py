"""Official MCP 2.x stdio transport for the shared application service."""
from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from uuid import uuid4

import anyio
from pydantic import ValidationError

from technical_review import __version__
from technical_review.interfaces.models import TOOL_MODELS, domain_schema, validate_arguments
from technical_review.policy.query import reject_secrets
from technical_review.research.errors import ResearchError

LOG = logging.getLogger(__name__)

DESCRIPTIONS = {
    "tr_runtime": "Inspect core capabilities, list domain artifact kinds, or retrieve selected domain_schemas for host payloads. Host declarations remain unverified.",
    "tr_case_create": "Start a technical adoption review from an idea, goals, requirements and explicit assumptions.",
    "tr_case_get": "Read bounded case sections, fixed entity revisions and outstanding work.",
    "tr_case_update": "Apply explicit condition changes with optimistic revisions; preserve prior decisions.",
    "tr_plan_submit": "Submit decision-relevant research tasks or evidenced task completion records.",
    "tr_work_next": "Get actionable research, interpretation, review or user-question work for the host agent.",
    "tr_search": "Discover candidates in public catalogs or request host-native search using generalized queries.",
    "tr_source_acquire": "Acquire public material or import explicitly supplied content, preserving origin and failures.",
    "tr_source_read": "Read exact stored source ranges or lexical context bundles with required conditions, canonical anchors and an explicit output budget.",
    "tr_analysis_submit": "Submit capabilities, candidates, claims, requirement assessments or solution combinations.",
    "tr_experiment_prepare": "Prepare a versioned experiment and observe resource readiness without claiming execution.",
    "tr_experiment_start": "Start an isolated, reviewed experiment or report an unavailable resource.",
    "tr_job_get": "Read and reconcile actual job state; interrupted owner recovery may update state and remove this job's container.",
    "tr_job_cancel": "Request cancellation; distinguish the request from observed termination.",
    "tr_decision_submit": "Submit a decision with fixed evidence basis and conditional next actions.",
    "tr_review_submit": "Record a semantic, counterevidence, decision, change-impact or experiment-design review.",
    "tr_report_export": "Export one immutable decision snapshot as Markdown, HTML or JSON.",
    "tr_case_resume": "Reconcile interrupted jobs and resume current conditions, pending reviews and evidence pointers; recovery can update local state.",
}
# Recovery observes and persists interrupted jobs and may remove their owned
# container, so job_get/case_resume must not advertise a read-only operation.
READ_ONLY = {"tr_runtime", "tr_case_get", "tr_source_read", "tr_work_next"}


def error_response(arguments: dict, code: str, message: str, fields: list[str] | None = None) -> dict:
    """Keep transport errors in the same envelope as application errors."""
    from technical_review.interfaces.models import Request

    # Schema errors can include caller-supplied field names as well as values.
    try:
        reject_secrets((arguments, message, fields))
    except ResearchError as exc:
        arguments, code, message, fields = {}, exc.code, exc.message, []
    try:
        request_id = Request.model_validate({"request_id": arguments.get("request_id")}).request_id
    except (ValidationError, TypeError):
        request_id = f"req_{uuid4()}"
    return {
        "contract_version": "1.0", "request_id": request_id, "status": "error", "data": {},
        "warnings": [], "input_revision": None, "event_seq": None,
        "error": {"code": code, "message": message, "field_paths": fields or [],
                  "retryable": False, "retry_after_ms": None,
                  "suggested_action": "Read the tool input schema and correct the indicated fields."},
    }


def dispatch(engine, name: str, arguments: dict) -> dict:
    try:
        validated = validate_arguments(name, arguments)
    except ValidationError as exc:
        fields = [".".join(str(p) for p in error["loc"]) or "request" for error in exc.errors()]
        # Pydantic's full error repr includes the submitted input. Do not echo it.
        messages = "; ".join(error["msg"] for error in exc.errors())
        return error_response(arguments, "invalid_input", messages, fields)
    except (TypeError, ValueError) as exc:
        return error_response(arguments, "invalid_input", str(exc))
    try:
        return engine.call(name, validated)
    except Exception:
        LOG.exception("Unhandled application failure in %s", name)
        return error_response(validated, "internal_error", "The operation failed; no successful outcome was recorded by this transport.")


def create_server(engine):
    """Build a real SDK server; tests can connect using mcp.Client(server)."""
    from mcp.server import Server
    from mcp.types import CallToolResult, ListToolsResult, TextContent, Tool, ToolAnnotations

    schema = domain_schema()
    # Do not repeat the complete domain schema in every discovered tool. The
    # shared envelope needs only its own reachable definitions.
    definitions = {}
    output = dict(schema["$defs"]["ToolResponse"])

    def include_refs(node):
        if isinstance(node, dict):
            reference = node.get("$ref", "")
            if reference.startswith("#/$defs/"):
                name = reference.removeprefix("#/$defs/")
                if name not in definitions:
                    definitions[name] = schema["$defs"][name]
                    include_refs(definitions[name])
            for child in node.values():
                include_refs(child)
        elif isinstance(node, list):
            for child in node:
                include_refs(child)

    include_refs(output)
    output["$defs"] = definitions

    async def list_tools(context, params):
        return ListToolsResult(tools=[
            Tool(name=name, description=DESCRIPTIONS[name], input_schema=model.model_json_schema(),
                 output_schema=output, annotations=ToolAnnotations(
                     read_only_hint=name in READ_ONLY,
                     destructive_hint=False,
                     idempotent_hint=True,
                     open_world_hint=name in {"tr_search", "tr_source_acquire", "tr_experiment_start"},
                 )) for name, model in TOOL_MODELS.items()
        ])

    async def call_tool(context, params):
        result = await anyio.to_thread.run_sync(dispatch, engine, params.name, params.arguments or {})
        rendered = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        return CallToolResult(content=[TextContent(type="text", text=rendered)],
                              structured_content=result, is_error=result.get("status") == "error")

    @asynccontextmanager
    async def lifespan(server):
        try:
            yield {}
        finally:
            closer = getattr(engine, "close", None)
            if closer is not None:
                with anyio.CancelScope(shield=True):
                    await anyio.to_thread.run_sync(closer)

    return Server("tech-review", version=__version__, on_list_tools=list_tools, on_call_tool=call_tool,
                  lifespan=lifespan,
                  get_tool_input_schema=lambda name: TOOL_MODELS[name].model_json_schema() if name in TOOL_MODELS else None,
                  instructions="Use the tech-review Skill to interpret evidence. Core tool success is not semantic proof or commercial approval.")


async def serve_stdio(engine) -> None:
    from mcp.server.stdio import stdio_server

    server = create_server(engine)
    try:
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())
    finally:
        closer = getattr(engine, "close", None)
        if closer is not None:
            with anyio.CancelScope(shield=True):
                await anyio.to_thread.run_sync(closer)


def serve(engine) -> None:
    logging.basicConfig(level=logging.WARNING)
    anyio.run(serve_stdio, engine)
