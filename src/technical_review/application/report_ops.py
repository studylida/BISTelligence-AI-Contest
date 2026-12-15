"""Freeze a review transaction, then render only the frozen data."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from technical_review.domain import ReviewError, extract_refs, generate_id, utc_now
from technical_review.application.checks import ref, ref_key
from technical_review.application.common import Outcome
from technical_review.application.readiness import decision_readiness, refresh_readiness
from technical_review.policy.query import reject_secrets
from technical_review.reports.render import RENDERER_VERSION, render


EXTENSIONS = {"markdown": "md", "html": "html", "json": "json"}


def export_directory(root: Path):
    absolute = root.absolute()
    if any(part.is_symlink() for part in [absolute, *absolute.parents]):
        raise ReviewError("export_path", "The configured report directory cannot contain symbolic links.")
    absolute.mkdir(parents=True, exist_ok=True)
    if absolute.resolve() != absolute:
        raise ReviewError("export_path", "The report directory is not a canonical local path.")
    return absolute


def write_owned(root, snapshot_id, format_name, content):
    target = root / f"{snapshot_id}.{EXTENSIONS[format_name]}"
    if target.is_symlink():
        raise ReviewError("export_path", "Report export cannot follow a symbolic link.")
    if target.exists():
        if not target.is_file() or target.read_bytes() != content:
            raise ReviewError("export_collision", "An existing report file was modified; it was preserved.", suggested_action="Choose another output directory or preserve the edited file before retrying.")
        return target
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(target, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        # Leave a failed partial file visible rather than overwrite an unknown file on retry.
        raise
    return target


def export(engine, args):
    root = export_directory(engine.export_root)
    if args["snapshot_id"]:
        frozen = engine.store.get_snapshot(args["case_id"], args["snapshot_id"])
        if args["decision_ref"] and args["decision_ref"] != frozen["metadata"]["decision_ref"]:
            raise ReviewError("snapshot_mismatch", "The requested decision does not belong to this snapshot.")
        if set(args["formats"]) - set(frozen["metadata"]["formats"]):
            raise ReviewError("snapshot_format", "Historical exports can reproduce only formats frozen in that snapshot.")
    else:
        def freeze(tx):
            decision = tx.get_entity(args["decision_ref"], kind="Decision")
            readiness = decision_readiness(tx, decision)
            if not readiness["ready"]:
                raise ReviewError("decision_not_ready", "Resolve the current report's listed readiness blockers before export.",
                                  suggested_action="Use error.details.readiness.blockers or tr_work_next for exact review kinds and target revisions.",
                                  details={"readiness": readiness})
            refresh_readiness(tx, readiness)
            decision = tx.get_entity(args["decision_ref"], kind="Decision")
            current_rows = [row for row in tx.list_entities() if row["kind"] != "ReportSnapshot"]
            indexed = {ref_key(ref(row["payload"])): row for row in tx.list_entities(latest=False)}
            frozen_rows = {ref_key(ref(row["payload"])): row for row in current_rows}
            pending = list(current_rows)
            while pending:
                row = pending.pop()
                for dependency in extract_refs(row["payload"]):
                    key = ref_key(dependency)
                    if key not in frozen_rows:
                        historical = indexed[key]
                        frozen_rows[key] = historical
                        pending.append(historical)
            rows = list(frozen_rows.values())
            snapshot_id, created_at = generate_id("snapshot"), utc_now()
            data = {"schema_version": "1.0", "snapshot_id": snapshot_id, "created_at": created_at,
                    "case": {k: tx.case[k] for k in ["case_id", "idea", "goal", "input_revision", "event_seq", "research_mode"]},
                    "decision": decision, "entities": rows, "current_entity_refs": [ref(row["payload"]) for row in current_rows],
                    "host_search_queries": [event["query"] for event in tx.event_data("host_search_query")],
                    "renderer_version": RENDERER_VERSION}
            reject_secrets(data)
            manifests, format_artifacts = [], {}
            for format_name in args["formats"]:
                artifact = tx.put_blob(render(data, format_name))
                manifests.append({"artifact_id": artifact["artifact_id"], "sha256": artifact["sha256"]})
                format_artifacts[format_name] = artifact["artifact_id"]
            metadata = {"id": snapshot_id, "entity_revision": 1, "case_id": args["case_id"],
                        "basis": {"input_revision": tx.case["input_revision"], "captured_event_seq": tx.case["event_seq"],
                                  "entity_refs": [ref(row["payload"]) for row in current_rows]},
                        "decision_ref": args["decision_ref"], "review_refs": decision["review_refs"],
                        "evidence_refs": [ref(row["payload"]) for row in rows if row["kind"] in {"Claim", "SourceReceipt", "ExperimentRun"}],
                        "blob_manifest": manifests, "renderer_version": RENDERER_VERSION, "created_at": created_at,
                        "formats": args["formats"], "preparation_status_at_export": "ready"}
            frozen = tx.save_snapshot(metadata, {"report": data, "format_artifacts": format_artifacts})
            tx.update_case(phase="exported", run_status="completed")
            return {"snapshot_id": snapshot_id, "metadata": frozen["metadata"]}
        result = engine.mutate("tr_report_export", args, freeze)
        frozen = engine.store.get_snapshot(args["case_id"], result.data["snapshot_id"])
    # An idempotent retry can return a snapshot created before the current policy.
    reject_secrets(frozen["frozen_data"]["report"])
    files = []
    for format_name in args["formats"]:
        content = engine.store.read_blob(frozen["frozen_data"]["format_artifacts"][format_name])
        path = write_owned(root, frozen["metadata"]["id"], format_name, content)
        files.append({"format": format_name, "path": str(path), "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)})
    return Outcome({"snapshot": frozen["metadata"], "files": files, "historical": args["snapshot_id"] is not None})
