"""Run `python -m technical_review.evaluation --help` for the offline scorer."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from technical_review.evaluation import EvaluationManifest, RunRecord, evaluate


def load_records(paths: list[Path]) -> list[RunRecord]:
    records = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = [json.loads(line) for line in text.splitlines() if line.strip()]
        if isinstance(payload, dict):
            payload = [payload]
        if not isinstance(payload, list):
            raise ValueError("Record files must contain a JSON record, a JSON array, or JSON Lines records.")
        records.extend(RunRecord.model_validate_json(json.dumps(item, allow_nan=False)) for item in payload)
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score recorded technical-review evaluations without calling a model or fabricating observations.")
    commands = parser.add_subparsers(dest="command", required=True)
    score = commands.add_parser("evaluate", help="Score observed records against a predeclared manifest; absent records yield not_run.")
    score.add_argument("--manifest", type=Path, required=True)
    score.add_argument("--records", type=Path, nargs="*", default=[])
    score.add_argument("--output", type=Path)
    score.add_argument("--bootstrap-iterations", type=int)
    score.add_argument("--bootstrap-seed", type=int)
    schemas = commands.add_parser("schemas", help="Print strict record and manifest JSON schemas.")
    schemas.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "schemas":
            result = {"manifest": EvaluationManifest.model_json_schema(), "record": RunRecord.model_json_schema()}
        else:
            manifest = EvaluationManifest.model_validate_json(args.manifest.read_text(encoding="utf-8"))
            records = load_records(args.records)
            result = evaluate(manifest, records, bootstrap_iterations=args.bootstrap_iterations, bootstrap_seed=args.bootstrap_seed)
        rendered = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
            print(json.dumps({"output": str(args.output.resolve()), "status": result.get("status", "schemas")}, ensure_ascii=False))
        else:
            print(rendered, end="")
        return 0
    except (OSError, ValueError, ValidationError) as error:
        print(json.dumps({"status": "invalid_input", "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
