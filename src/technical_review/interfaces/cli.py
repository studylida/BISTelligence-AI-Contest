"""Command-line interface; all review operations share ReviewEngine.call."""
from __future__ import annotations

import json
import sys
from contextlib import nullcontext
from pathlib import Path
from typing import Annotated

import typer

from technical_review import __version__
from technical_review.interfaces.models import TOOL_MODELS

app = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False,
                  help="Evidence-backed technical adoption reviews in your existing agent.")
Workspace = Annotated[Path, typer.Option("--workspace", "-w", help="Workspace for this review's local state and reports.")]
InputRoots = Annotated[list[Path] | None, typer.Option("--input-root", help="Explicitly allow a local import directory; repeat as needed.")]


def _json(value) -> None:
    """Write the machine interface as UTF-8, including legacy Windows pipes.

    A text stream can inherit CP949 even when the request and database are
    UTF-8. Writing its binary channel avoids silent capture-side replacement
    and also supports characters that the inherited code page cannot encode.
    Test/embedded text-only streams keep the original Unicode value.
    """
    output = json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    binary = getattr(sys.stdout, "buffer", None)
    if binary is None:
        sys.stdout.write(output)
        sys.stdout.flush()
    else:
        sys.stdout.flush()
        binary.write(output.encode("utf-8"))
        binary.flush()


def _engine(workspace: Path, input_roots: list[Path] | None = None):
    from technical_review.application.service import ReviewEngine

    workspace = workspace.expanduser().resolve()
    return ReviewEngine(workspace / ".tech-review", export_root=workspace / "tech-review-reports",
                        input_roots=[p.expanduser().resolve() for p in input_roots or []])


def _read_input(path: Path | None) -> dict:
    if path is None:
        return {}
    if path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("JSON input exceeds the 4 MiB request limit")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"Invalid JSON constant: {value}")))
    if not isinstance(data, dict):
        raise ValueError("Tool input must be a JSON object")
    return data


def _invoke(name: str, arguments: dict, workspace: Path, input_roots: list[Path] | None = None) -> None:
    from technical_review.interfaces.mcp import dispatch, error_response
    from uuid import uuid4

    engine = _engine(workspace, input_roots)
    job_id = None
    try:
        result = dispatch(engine, name, arguments)
        if name == "tr_experiment_start" and result.get("status") == "accepted":
            job_id = result.get("data", {}).get("job", {}).get("job_id")
            if job_id:
                # No detached CLI worker is promised. Report the application's
                # observed job result after keeping this owning process alive.
                result = engine.wait_job(arguments["case_id"], job_id)
        _json(result)
        if result.get("status") == "error":
            raise typer.Exit(1)
    except KeyboardInterrupt:
        if job_id:
            dispatch(engine, "tr_job_cancel", {"case_id": arguments["case_id"], "job_id": job_id,
                                               "idempotency_key": f"cli-cancel-{uuid4()}"})
            _json(dispatch(engine, "tr_job_get", {"case_id": arguments["case_id"], "job_id": job_id}))
            typer.echo("Cancellation was requested. Resume this case to confirm the final observed job outcome.", err=True)
        else:
            _json(error_response(arguments, "interrupted", "The call was interrupted. Resume the case before retrying an uncertain mutation."))
        raise typer.Exit(130) from None
    finally:
        closer = getattr(engine, "close", None)
        if closer is not None:
            closer()


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def root(
    version: Annotated[bool, typer.Option("--version", callback=_version_callback, is_eager=True)] = False,
) -> None:
    pass


@app.command()
def version():
    """Print the installed implementation version."""
    typer.echo(__version__)


@app.command()
def call(tool: str, input_file: Annotated[Path | None, typer.Option("--input", "-i")] = None,
         workspace: Workspace = Path("."), input_root: InputRoots = None):
    """Call one of the eighteen review operations with a UTF-8 JSON file."""
    try:
        arguments = _read_input(input_file)
    except (OSError, UnicodeError, ValueError) as exc:
        from technical_review.interfaces.mcp import error_response
        _json(error_response({}, "invalid_input", str(exc)))
        raise typer.Exit(2) from None
    _invoke(tool, arguments, workspace, input_root)


@app.command()
def runtime(workspace: Workspace = Path("."), probe_network: bool = False):
    """Show observed and unverified capabilities without assuming host tools."""
    _invoke("tr_runtime", {"probe_network": probe_network}, workspace)


@app.command()
def schema(tool: Annotated[str | None, typer.Argument()] = None,
           tool_option: Annotated[str | None, typer.Option("--tool", help="Alternative spelling for the operation name.")] = None,
           entity_option: Annotated[str | None, typer.Option("--entity", help="Domain artifact kind, for example Claim.")] = None):
    """Print an operation or domain artifact schema, or list available names."""
    from technical_review.domain import ReviewError
    from technical_review.interfaces.schemas import available_domain_kinds, describe_domain_schema

    if tool_option is not None and entity_option is not None:
        typer.echo("Choose --tool or --entity.", err=True)
        raise typer.Exit(2)
    if tool is not None and tool_option is not None and tool != tool_option:
        typer.echo("Specify the same operation name when using both positional and --tool forms.", err=True)
        raise typer.Exit(2)
    if tool is not None and entity_option is not None and tool != entity_option:
        typer.echo("Specify the same artifact kind when using both positional and --entity forms.", err=True)
        raise typer.Exit(2)
    tool = tool if tool is not None else tool_option if tool_option is not None else entity_option
    if tool is None:
        _json({"contract_version": "1.0", "tools": list(TOOL_MODELS),
               "available_domain_kinds": available_domain_kinds()})
    elif tool in TOOL_MODELS and entity_option is None:
        _json(TOOL_MODELS[tool].model_json_schema())
    elif tool_option is not None:
        typer.echo(f"Unknown tool: {tool}", err=True)
        raise typer.Exit(2)
    else:
        try:
            _json(describe_domain_schema(tool))
        except ReviewError as exc:
            typer.echo(exc.message, err=True)
            raise typer.Exit(2) from None


@app.command()
def mcp(workspace: Workspace = Path("."), input_root: InputRoots = None):
    """Run the local stdio MCP server. Stdout is reserved for protocol data."""
    from technical_review.interfaces.mcp import serve
    serve(_engine(workspace, input_root))


@app.command()
def install(host: str, workspace: Workspace = Path("."), input_root: InputRoots = None,
            skill_source: Annotated[Path | None, typer.Option("--skill-source", hidden=True)] = None):
    """Install the project Skill and merge only tech-review's MCP entry."""
    from technical_review.interfaces.installer import InstallError, install_host
    try:
        _json(install_host(host, workspace, skill_source=skill_source, input_roots=input_root))
    except (InstallError, OSError, ValueError) as exc:
        _json({"status": "error", "message": str(exc)})
        raise typer.Exit(1) from None


@app.command()
def uninstall(host: str, workspace: Workspace = Path(".")):
    """Remove unchanged files owned by tech-review, preserving user changes."""
    from technical_review.interfaces.installer import InstallError, uninstall_host
    try:
        _json(uninstall_host(host, workspace))
    except (InstallError, OSError, ValueError) as exc:
        _json({"status": "error", "message": str(exc)})
        raise typer.Exit(1) from None


@app.command("policy-check")
def policy_check(
    query: Annotated[str, typer.Option("--query", help="Public search text the agent intends to send.")],
    workspace: Workspace = Path("."),
    case_id: Annotated[str | None, typer.Option("--case-id", help="Apply this case's names and protected terms, and record the allowed query.")] = None,
) -> None:
    """Apply the public-query policy before a host-native web search.

    Prints the query that may be sent, or a block naming the reason. Exit code 3 means blocked.
    """
    from technical_review.application.common import policy_value
    from technical_review.domain import ReviewError
    from technical_review.policy import QueryPolicy
    from technical_review.research import ResearchError

    engine = None
    try:
        if case_id is not None:
            engine = _engine(workspace)
        with engine.store.transaction(case_id) if engine else nullcontext() as tx:
            policy = policy_value(tx.case["policy"] if tx else {})
            try:
                checker = QueryPolicy(policy["query_mappings"], tuple(policy["sensitive_terms"]))
            except ValueError as exc:
                raise ReviewError("invalid_policy", str(exc)) from None
            result = checker.minimize(query)
            if tx:
                tx.append_event("host_search_query", {"query": result.query, "changed": result.changed})
        _json({"status": "allowed", "query": result.query, "changed": result.changed, "recorded": bool(engine)})
    except ResearchError as exc:
        _json({"status": "blocked", "code": exc.code, "message": exc.message})
        raise typer.Exit(3) from None
    except ReviewError as exc:
        _json({"status": "error", "code": exc.code, "message": exc.message})
        raise typer.Exit(2) from None
    finally:
        if engine is not None:
            engine.close()


@app.command("data-check")
def data_check(
    csv_path: Annotated[Path, typer.Option("--csv")],
    claim: Annotated[str, typer.Option("--claim")],
    target: Annotated[str | None, typer.Option("--target")] = None,
    time: Annotated[str | None, typer.Option("--time")] = None,
    group: Annotated[str | None, typer.Option("--group")] = None,
    positive: Annotated[str | None, typer.Option("--positive", help="Target value that marks the positive class.")] = None,
    output: Annotated[Path | None, typer.Option("--output")] = None,
) -> None:
    """Check a CSV for common data interpretation pitfalls."""
    from technical_review.data_checks import run_checks

    try:
        result = run_checks(csv_path, claim, target, time, group, positive)
        if output is not None:
            report = output.with_suffix(".txt")
            if len({csv_path.resolve(), output.resolve(), report.resolve()}) != 3:
                raise ValueError("CSV, JSON output and text report must have distinct paths.")
            payload = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
            output.write_text(payload, encoding="utf-8", newline="\n")
            report.write_text("\n".join(result["report_lines"]), encoding="utf-8", newline="\n")
        _json(result)
    except (ValueError, OSError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from None


def main() -> None:
    app()


if __name__ == "__main__":
    main()
