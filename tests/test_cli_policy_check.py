"""Synthetic host queries only. No search requests are sent."""

import json

from typer.testing import CliRunner

from technical_review.interfaces.cli import app
from technical_review.interfaces.mcp import dispatch
from technical_review.storage.sqlite import Store


def test_synthetic_secret_is_blocked_without_echo():
    secret = "SYNTHETIC_SECRET_EXAMPLE"
    result = CliRunner().invoke(app, ["policy-check", "--query", f"docs {secret}"])
    assert result.exit_code == 3
    assert secret not in result.output
    assert json.loads(result.output)["status"] == "blocked"


def test_invalid_field_name_cannot_echo_a_synthetic_key():
    marker = "sk-" + "z" * 20 + "로"
    response = dispatch(None, "tr_case_create", {marker: "synthetic"})
    assert response["error"]["code"] == "policy_blocked"
    assert marker not in json.dumps(response, ensure_ascii=False)


def test_case_records_only_the_allowed_minimized_query(tmp_path):
    store = Store(tmp_path / ".tech-review")
    case = store.create_case("Synthetic review", policy={
        "query_mappings": {"SyntheticCo": "manufacturer"}, "sensitive_terms": ["PrivatePlant"],
    })
    args = ["policy-check", "--workspace", str(tmp_path), "--case-id", case["case_id"], "--query"]
    runner = CliRunner()
    allowed = runner.invoke(app, [*args, "SyntheticCo sensors"])
    assert allowed.exit_code == 0
    assert json.loads(allowed.output)["query"] == "manufacturer sensors"
    blocked = runner.invoke(app, [*args, "PrivatePlant sensors"])
    assert blocked.exit_code == 3
    assert "PrivatePlant" not in blocked.output
    marker = "sk-" + "q" * 18
    blocked = runner.invoke(app, [*args, f"검색{marker}로 확인"])
    assert blocked.exit_code == 3
    assert marker not in blocked.output
    events = [e["data"] for e in store.events(case["case_id"]) if e["kind"] == "host_search_query"]
    assert events == [{"query": "manufacturer sensors", "changed": True}]


def test_empty_case_id_does_not_fall_back_to_secret_only_checks(tmp_path):
    result = CliRunner().invoke(app, ["policy-check", "-w", str(tmp_path), "--case-id", "", "--query", "docs"])
    assert result.exit_code == 2
    assert json.loads(result.output)["status"] == "error"
