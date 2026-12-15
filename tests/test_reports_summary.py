"""Presentation-only synthetic fixtures; not observed review or benchmark data."""

from copy import deepcopy
from html.parser import HTMLParser
import json
import re

import pytest

from technical_review.reports.render import html_report, markdown, md, render


def _ref(identity):
    return {"id": identity, "entity_revision": 1}


def _row(kind, identity, **fields):
    return {"kind": kind, "payload": {**_ref(identity), **fields}}


def snapshot():
    return {
        "case": {"goal": "Synthetic review presentation", "input_revision": 2},
        "created_at": "2026-12-11T10:00:00Z", "current_entity_refs": [],
        "decision": {
            "recommendation_type": "proceed_with_conditions", "selected_solution_ref": _ref("solution"),
            "scope": "Allow a local pilot only. Production is blocked until every recorded gate passes.",
            "rationale": "Canonical rationale with all its clauses; no second summary should rewrite this reasoning.",
            "allowed_next_actions": ["pilot"], "gated_actions": ["operate"],
            "next_actions": [
                {"id": "pilot", "description": "Build the synthetic pilot without sending customer data.",
                 "acceptance_criteria": "Pilot preserves source locations and explicitly reports partial failures.",
                 "owner_role": "Developer", "depends_on": []},
                {"id": "operate", "description": "Operate only the scope verified by the pilot.",
                 "acceptance_criteria": "Every target has an observed status; unavailable targets remain unknown.",
                 "owner_role": "Reviewer", "depends_on": ["pilot"]},
            ],
            "gate_conditions": [{
                "id": "gate", "condition": "Validate missing inputs and fail-closed behavior.",
                "pass_criteria": "Zero hidden failures in the declared fixture; this is not a population accuracy claim.",
                "on_failure": "Retain manual review and do not start production.",
                "blocked_action_ids": ["operate"], "verification_action_id": "pilot",
            }],
            "unresolved_issues": [
                {"id": "unknown", "question": "The real deployment inventory is absent.", "impact": "decisive",
                 "impact_reason": "The scope therefore remains a pilot; no full deployment is authorized.",
                 "next_action_id": "pilot"},
                {"id": "cost", "question": "Operating effort has not been measured.", "impact": "bounded",
                 "impact_reason": "Measure effort before expanding the operating scope.", "next_action_id": "pilot"},
            ],
            "evidence_claim_refs": [_ref("claim")],
            "revisit_triggers": ["Revisit if unattended scheduling becomes mandatory."],
            "search_and_execution_limitations": ["No real experiment was run; no model quality was measured."],
        },
        "entities": [
            _row("Capability", "cap", name="Local collection"),
            _row("CandidateVersion", "candidate", name="Synthetic component"),
            _row("SolutionPlan", "solution", choices=[{
                "capability_ref": _ref("cap"), "strategy": "adapt", "candidate_refs": [_ref("candidate")],
                "reuse_boundary": "Reuse the public read interface only.",
                "change_boundary": "Adapt failure handling; do not add write operations.",
                "integration_work": ["Connect local inputs", "Retain source identifiers"],
                "verification": "Replay known missing-input cases.", "rationale": "A bounded change meets the declared pilot scope.",
            }]),
            _row("Claim", "claim", statement="Long technical evidence belongs after actions, gates and blockers.",
                 applies_when="Synthetic fixture version only", source_anchors=[{
                     "receipt_ref": _ref("source"), "locator": "lines 1–2",
                 }]),
            _row("SourceReceipt", "source", final_url="https://example.com/evidence", request_url=None,
                 provenance="user_supplied"),
        ],
    }


class Document(HTMLParser):
    def __init__(self, content):
        super().__init__(convert_charrefs=True)
        self.ids, self.links, self.tags, self.text = [], [], [], []
        self.feed(content)

    def handle_starttag(self, tag, attributes):
        self.tags.append((tag, dict(attributes)))
        attributes = dict(attributes)
        if "id" in attributes:
            self.ids.append(attributes["id"])
        if tag == "a":
            self.links.append(attributes.get("href", ""))

    def handle_data(self, text):
        self.text.append(text)


def _trap_snapshot(excerpt):
    data = snapshot()
    data["entities"] += [
        _row("Claim", "limit", statement="Batch limit exceeded.", source_anchors=[{
            "receipt_ref": _ref("source"), "locator": "line 4", "excerpt": None,
        }], trap={"category": "condition_break", "severity": "low",
                  "impact": "Partial output", "mitigation": "Split batches"}),
        _row("Claim", "terms", statement="Redistribution restricted.", source_anchors=[{
            "receipt_ref": _ref("source"), "locator": "lines 1–3", "excerpt": excerpt,
        }], trap={"category": "license", "severity": "high",
                  "impact": "Release blocked", "mitigation": "Obtain permission"}),
    ]
    data["current_entity_refs"] = [_ref("limit"), _ref("terms")]
    return data


@pytest.mark.parametrize(("scope", "location"), [
    ("v2 https://example.com/license §13", "<https://example.com/license>"),
    ("v2 LICENSE §13", r"imported\_host\_record · v2 LICENSE §13"),
])
def test_trap_summary_locates_imported_evidence_without_receipt_urls(scope, location):
    data = _trap_snapshot("Internal use only.")
    receipt = next(row["payload"] for row in data["entities"] if row["kind"] == "SourceReceipt")
    receipt.update(final_url=None, provenance="imported_host_record", version_scope=scope)
    summary = markdown(data).split("## 함정 목록")[1].split("## 기술 부록")[0]
    assert location in summary


def test_summary_precedes_traps_and_traps_precede_the_appendix_in_severity_order():
    result = markdown(_trap_snapshot("\nInternal use only.\nMore terms."))
    assert result.index("## 의사결정 요약") < result.index("## 함정 목록") < result.index("## 기술 부록")
    assert "함정 2건이 기록되었습니다." in result.split("## 함정 목록", 1)[0]
    opening = traps = result.split("## 함정 목록", 1)[1].split("## 기술 부록", 1)[0]
    assert traps.index("Redistribution restricted.") < traps.index("Batch limit exceeded.")
    assert "“Internal use only.” <https://example.com/evidence> | Release blocked | 높음 | Obtain permission" in opening
    assert "line 4 <https://example.com/evidence> | Partial output | 낮음 | Split batches" in opening
    assert "실제 장애·운영 문제: 기록된 함정 없음" in opening
    assert "데이터 해석" not in opening


@pytest.mark.parametrize("lead", ["---", "```{note}", "def extract_text(", "5.1.1.  The bm25() function", "## Limits"])
def test_trap_quote_skips_markup_lines(lead):
    result = markdown(_trap_snapshot(f"{lead}\nInternal use only here.\nMore terms."))
    assert "“Internal use only here.”" in result


def test_trap_quote_prefers_the_line_matching_the_statement():
    data = _trap_snapshot("---\nAbout this project.")
    data["entities"].append(_row("SourceReceipt", "card", final_url="https://example.com/terms", request_url=None,
                                 provenance="user_supplied"))
    claim = next(row for row in data["entities"] if row["payload"]["id"] == "terms")
    claim["payload"]["statement"] = "The model is licensed CC BY-NC 4.0."
    claim["payload"]["source_anchors"].append({"receipt_ref": _ref("card"), "locator": "line 2",
                                               "excerpt": "tags: embeddings\nlicense: cc-by-nc-4.0"})
    assert "“license: cc-by-nc-4.0” <https://example.com/terms>" in markdown(data)


def _data_traps(data, count, check="missingness", severity="high"):
    for number in range(count):
        name = f"{check}{number}"
        line = f"[{check}] TRIGGERED s{number:03d} differs between classes."
        data["entities"].append(_row("Claim", name, statement=f"s{number:03d} differs between classes.", source_anchors=[{
            "receipt_ref": _ref("source"), "locator": f"line {number}", "excerpt": line,
        }], trap={"category": "data_interpretation", "severity": severity, "impact": "Bias", "mitigation": "Check"}))
        data["current_entity_refs"].append(_ref(name))
    return data


def test_traps_from_the_same_check_share_one_row_and_stay_listed_in_the_appendix():
    data = _data_traps(_trap_snapshot("Internal use only."), 8)
    result = markdown(data)
    main = result.split("## 함정 목록", 1)[1].split("## 기술 부록", 1)[0]
    assert "s001" not in main and "s007" not in main
    assert "s000 differs between classes. (같은 검사에서 8건" in main
    assert "전체 10건을 같은 검사끼리 묶어" in main and "[함정 전체 목록](#tr-all-traps)" in main
    appendix = result.split('<a id="tr-all-traps"></a>', 1)[1].split("### 판정 원문", 1)[0]
    assert all(f"s{number:03d} differs" in appendix for number in range(8))
    assert "Redistribution restricted." in appendix and "Batch limit exceeded." in appendix


def test_main_trap_table_shows_at_most_seven_rows():
    data = _trap_snapshot("Internal use only.")
    for number in range(9):
        _data_traps(data, 1, check=f"check{chr(97 + number)}", severity="medium")
    main = markdown(data).split("## 함정 목록", 1)[1].split("## 기술 부록", 1)[0]
    rows = [line for line in main.splitlines() if line.startswith("| \\[")]
    assert len(rows) == 7 and "Redistribution restricted." in rows[0]
    assert "전체 11건" in main


def test_high_severity_traps_are_never_hidden_from_the_main_table():
    data = _trap_snapshot("Internal use only.")
    for number in range(9):
        _data_traps(data, 1, check=f"check{chr(97 + number)}")
    main = markdown(data).split("## 함정 목록", 1)[1].split("## 기술 부록", 1)[0]
    rows = [line for line in main.splitlines() if line.startswith("| \\[")]
    assert len(rows) == 10 and "Batch limit exceeded." not in main


def test_no_full_trap_list_when_nothing_is_grouped_or_hidden():
    result = markdown(_trap_snapshot("Internal use only."))
    assert "tr-all-traps" not in result and "함정 전체 목록" not in result


def test_html_summary_section_closes_before_the_trap_list():
    result = html_report(_data_traps(_trap_snapshot("Internal use only."), 3))
    summary = result.split('class="decision-summary"', 1)[1].split("</section>", 1)[0]
    assert "함정 목록</h2>" not in summary and "함정 목록</h2>" in result
    assert 'id="tr-all-traps"' in result


def test_trap_categories_header_is_omitted_when_every_category_has_a_trap():
    data = _trap_snapshot("Internal use only.")  # already has license and condition_break traps
    data["entities"].append(_row("Claim", "ops", statement="Outage reported.", source_anchors=[{
        "receipt_ref": _ref("source"), "locator": "line 9", "excerpt": None,
    }], trap={"category": "operational_failure", "severity": "low", "impact": "Downtime", "mitigation": "Retry"}))
    data["current_entity_refs"].append(_ref("ops"))
    assert "범주별 탐색 결과" not in markdown(data)


def test_no_traps_does_not_guarantee_absence():
    assert "기록된 함정 없음. 함정이 없다는 보증이 아닙니다." in markdown(snapshot())


def test_trap_excerpt_is_escaped_in_markdown_and_html():
    data = _trap_snapshot("terms | <script>")
    assert r"“terms \| \<script\>”" in markdown(data)
    result = html_report(data)
    assert "<script>" not in result
    assert "“terms | <script>”" in "".join(Document(result).text)


def test_summary_precedes_long_evidence_and_preserves_every_action_gate_and_issue():
    data = snapshot()
    result = markdown(data)
    summary, appendix = result.split('<a id="tr-appendix"></a>', 1)
    decision = data["decision"]
    assert decision["scope"] in summary and decision["scope"] in appendix
    assert "권고: 조건부 진행" in summary and "권고: 조건부 진행" in appendix
    assert "수정하여 활용" in summary and "수정하여 활용" in appendix
    assert decision["rationale"] in summary and decision["rationale"] in appendix
    for action in decision["next_actions"]:
        assert action["description"] in summary and action["description"] in appendix
        assert action["acceptance_criteria"] in appendix
        assert action["owner_role"] in appendix
    assert "| 허용 | Build" in summary
    assert "| 진행 조건 통과 후 | Operate" in summary
    assert "| Build the synthetic pilot without sending customer data | [상세](#tr-action-2) |" in summary
    assert "…" not in summary
    assert not re.search(r"\[[ACGU]\d+\]\(", summary)
    for gate in decision["gate_conditions"]:
        for key in ["condition", "pass_criteria"]:
            assert gate[key] in summary and gate[key] in appendix
        assert gate["on_failure"] in appendix
    assert "통과 전 보류: Operate only the scope verified by the pilot" in summary
    assert "검증 행동: [A1](#tr-action-1)" in appendix
    for issue in decision["unresolved_issues"]:
        assert issue["question"] in summary and issue["question"] in appendix
        assert issue["impact_reason"] in appendix
    evidence = data["entities"][3]["payload"]["statement"]
    assert evidence not in summary and evidence in appendix
    assert result.index("다음 행동 상세") < result.index(evidence)
    assert result.index("진행 조건 상세") < result.index(evidence)
    assert result.index("위험과 미확인 상세") < result.index(evidence)


def test_navigation_targets_exist_and_print_appendix_is_separated_without_clipping():
    result = html_report(snapshot())
    document = Document(result)
    assert len(document.ids) == len(set(document.ids))
    internal_links = [href[1:] for href in document.links if href.startswith("#")]
    assert document.links[0] == "#tr-summary"
    assert internal_links and set(internal_links) <= set(document.ids)
    assert "https://example.com/evidence" in document.links
    assert any(tag == "nav" and attrs.get("aria-label") == "보고서 탐색" for tag, attrs in document.tags)
    assert 'class="decision-summary"' in result and 'class="technical-appendix"' in result
    assert ".technical-appendix{break-before:page}" in result
    assert "max-height" not in result and "line-clamp" not in result and "overflow:hidden" not in result
    assert "필요한 조건이 길면 여러 쪽으로 이어집니다" in result


def test_long_gate_clauses_are_neither_truncated_nor_rephrased():
    data = snapshot()
    clause = "Keep this exact qualification; a missing result remains unknown. " * 180
    data["decision"]["gate_conditions"][0]["pass_criteria"] = clause
    result = markdown(data)
    summary, appendix = result.split('<a id="tr-appendix"></a>', 1)
    assert clause in summary and clause in appendix
    text = "".join(Document(html_report(data)).text)
    assert text.count(clause) == 2


def test_canonical_content_and_json_export_remain_unchanged():
    data = snapshot()
    original = deepcopy(data)
    report = markdown(data)
    document = Document(html_report(data))
    visible = "".join(document.text)
    decision = data["decision"]
    values = [decision["scope"], decision["rationale"], *decision["revisit_triggers"],
              *decision["search_and_execution_limitations"]]
    choice = data["entities"][2]["payload"]["choices"][0]
    values += [choice[key] for key in ["reuse_boundary", "change_boundary", "verification", "rationale"]]
    values += choice["integration_work"]
    for value in values:
        assert md(value) in report and value in visible
    assert json.loads(render(data, "json")) == original
    assert data == original
    assert render(data, "markdown") == report.encode()
    assert render(data, "html").decode() == html_report(data)


def test_summary_fields_and_internal_link_syntax_cannot_inject_html():
    data = snapshot()
    attack = '<img src=x onerror="alert(1)"> [unsafe](javascript:alert(2)) <script>bad()</script>'
    data["decision"]["scope"] = attack
    data["decision"]["next_actions"][0]["description"] = attack
    data["decision"]["gate_conditions"][0]["pass_criteria"] = attack
    data["decision"]["unresolved_issues"][0]["question"] = attack
    data["entities"][0]["payload"]["name"] = attack
    data["entities"][4]["payload"]["final_url"] = "javascript:alert(3)"
    result = html_report(data)
    document = Document(result)
    assert attack in "".join(document.text)
    assert not any(tag in {"script", "img", "iframe"} for tag, _ in document.tags)
    assert not any(key.startswith("on") for _, attrs in document.tags for key in attrs)
    assert not any(href.startswith("javascript:") for href in document.links)
    assert not re.search(r"<img\b|<script\b", result)
    assert "&lt;img" in result


def test_no_selected_solution_or_recorded_actions_is_explicit():
    data = snapshot()
    data["decision"].update(selected_solution_ref=None, next_actions=[], allowed_next_actions=[],
                            gated_actions=[], gate_conditions=[], unresolved_issues=[])
    summary = markdown(data).split('<a id="tr-appendix"></a>', 1)[0]
    assert "선택된 기능별 방안 없음" in summary
    assert "기록된 개발·통합 작업 없음" in summary
    assert "지금 시작할 일 없음" in summary
    assert "기록된 보류 항목 없음" in summary
    assert "기록된 진행 조건 없음" in summary
    assert "모든 위험의 부재를 보증하지 않음" in summary


def test_current_assumption_is_visible_without_promoting_it_or_reviving_history():
    data = snapshot()
    first = _row("Assumption", "formats", statement="Synthetic PDF scope", reason="A sample choice only",
                 verification_method="Ask about actual documents", status="proposed")
    current = deepcopy(first)
    current["payload"].update(entity_revision=2, statement="Synthetic XLSX is a proposed sample")
    requirement = _row("Requirement", "req", text="Use original source positions", origin="user_statement",
                       confirmation="explicit", value_status="confirmed")
    data["entities"] += [first, current, requirement]
    data["current_entity_refs"] = [_ref("req"), {"id": "formats", "entity_revision": 2}]
    before = deepcopy(data)
    report = markdown(data)
    summary, appendix = report.split('<a id="tr-appendix"></a>', 1)
    assert "Synthetic XLSX is a proposed sample" in summary
    assert "확인 전 가정" in summary and "확인 전 가정" in appendix
    assert "사용자 진술; 확정 값; 명시됨" not in summary and "사용자 진술; 확정 값; 명시됨" in appendix
    assert "Ask about actual documents" in summary
    assert "Synthetic PDF scope" not in report
    assert data == before


def test_comparison_rationale_and_gate_retirement_remain_inspectable_not_passed():
    data = snapshot()
    solution = data["entities"][2]["payload"]
    choice = solution["choices"][0]
    choice["comparison"] = {
        "status": "provisional", "findings": "Synthetic comparison is incomplete.",
        "evidence_refs": [_ref("claim")], "limitations": ["No complete alternative was exercised."],
    }
    solution["candidate_dispositions"] = [{
        "target_ref": _ref("candidate"), "target_kind": "candidate", "capability_refs": [_ref("cap")],
        "disposition": "deferred", "reason": "Synthetic evidence leaves a material requirement unknown.",
        "evidence_refs": [_ref("claim")],
    }]
    old_gate = deepcopy(data["decision"]["gate_conditions"][0])
    old_gate.update(id="old_gate", condition="Synthetic prior QA validation", pass_criteria="Known answers must match")
    data["entities"].append(_row("Decision", "prior", gate_conditions=[old_gate]))
    data["decision"]["gate_resolutions"] = [{
        "previous_decision_ref": _ref("prior"), "gate_id": "old_gate", "disposition": "retired",
        "current_gate_ids": [], "reason": "The user removed this feature from scope.",
        "evidence_refs": [_ref("claim")],
    }]
    report = markdown(data)
    visible = "".join(Document(html_report(data)).text)
    for value in ["Synthetic comparison is incomplete.", "No complete alternative was exercised.",
                  "Synthetic evidence leaves a material requirement unknown.", "Synthetic prior QA validation",
                  "Known answers must match", "The user removed this feature from scope."]:
        assert value in report and value in visible
    assert "비교 상태: 잠정 판단" in report
    assert "추가 확인" in report
    assert "해제는 검증 통과를 뜻하지 않습니다" in report


def test_confirmed_assumption_records_confirmation_source_and_escapes_content():
    data = snapshot()
    attack = '<script>untrusted()</script>'
    assumption = _row("Assumption", "assumption", statement="Synthetic confirmed source format",
                      reason="Previously provisional", verification_method="Ask the user", status="confirmed",
                      confirmation_evidence={"kind": "user_statement", "statement": attack, "source_refs": []})
    data["entities"].append(assumption)
    data["current_entity_refs"] = [_ref("assumption")]
    report = markdown(data)
    document = Document(html_report(data))
    assert "확인 근거가 기록된 가정" in report
    assert "확인 선언의 출처: 사용자 진술" in report
    assert attack in "".join(document.text)
    assert not any(tag == "script" for tag, _ in document.tags)


def test_legacy_confirmed_assumption_does_not_invent_a_confirmation_record():
    data = snapshot()
    data["entities"].append(_row("Assumption", "legacy", statement="Synthetic legacy assumption",
                                 reason="Recorded by an older version", verification_method="Ask the user",
                                 status="confirmed"))
    data["current_entity_refs"] = [_ref("legacy")]
    report = markdown(data)
    assert "확인 상태로 저장된 가정 · 확인 선언 상세 없음" in report
    assert "확인 근거가 기록된 가정" not in report
    assert "확인 선언의 출처" not in report


@pytest.mark.parametrize("renderer", [markdown, html_report])
def test_summary_orders_the_decision_before_conditions_and_traps(renderer):
    data = snapshot()
    decision = data["decision"]
    choice = data["entities"][2]["payload"]["choices"][0]
    decision["next_actions"].reverse()
    report = renderer(data).split('id="tr-summary"', 1)[1]
    ordered = ["결정 범위", data["case"]["goal"], decision["scope"], "추천 경로", "Synthetic component",
               "선택 이유", decision["rationale"], "직접 만들 부분", choice["change_boundary"],
               *choice["integration_work"], "지금 시작할 일", decision["next_actions"][1]["description"],
               "진행 조건", decision["gate_conditions"][0]["condition"], "보류할 일",
               decision["next_actions"][0]["description"], 'id="tr-traps"']
    for value in ordered:
        assert value in report
        report = report.split(value, 1)[1]


def test_summary_retains_approval_scope_effort_and_pass_criteria():
    summary = markdown(snapshot()).split("## 함정 목록", 1)[0]
    assert "허용된 작업 1건은 선행 작업 순서에 따라 진행합니다. 진행 조건이 있는 일은 1건입니다." in summary
    assert "**예상 기간·인력**: 미확인." in summary and "맡을 역할: Developer." in summary
    assert "각 작업에 연결된 조건을 모두 충족해야" in summary
    assert "게이트" not in summary


@pytest.mark.parametrize("renderer", [markdown, html_report])
def test_deferral_distinguishes_allowed_gated_and_unapproved_plans(renderer):
    data = snapshot()
    decision = data["decision"]
    decision.update(recommendation_type="defer", scope="Production rollout only")
    decision["next_actions"].append({**decision["next_actions"][0], "id": "maybe",
                                     "description": "Optional migration without a decision"})
    summary = renderer(data).split('id="tr-traps"', 1)[0]
    now, waiting = summary.split('id="tr-summary-actions"', 1)[1].split('id="tr-summary-gates"', 1)
    assert "Build the synthetic pilot" in now and "Optional migration" not in now
    blocked, planned = waiting.split("착수 여부 미정", 1)
    assert "Operate only the scope" in blocked and "Optional migration" not in blocked
    assert "Optional migration" in planned and decision["revisit_triggers"][0] in planned


def test_papers_list_reason_citations_and_official_code_or_say_none():
    assert "이번 검토는 논문을 근거로 쓰지 않았습니다." in markdown(snapshot())
    data = _trap_snapshot("Internal use only.")
    data["entities"] += [
        _row("SourceReceipt", "paper", final_url="https://doi.org/10.1000/synthetic", request_url=None,
             provenance="user_supplied"),
        _row("SourceReceipt", "repo", final_url="https://github.com/example/synthetic-code", request_url=None,
             provenance="user_supplied"),
        _row("Claim", "method", statement="The synthetic method reports 0.9 F1 on its own split; 인용 수 42.",
             applies_when="Only on the paper's dataset", source_anchors=[
                 {"receipt_ref": _ref("paper"), "locator": "abstract", "excerpt": None},
                 {"receipt_ref": _ref("repo"), "locator": "README", "excerpt": None}]),
        _row("Claim", "other", statement="A second synthetic paper is cited without code.", source_anchors=[
            {"receipt_ref": _ref("card2"), "locator": "abstract", "excerpt": None}]),
        _row("SourceReceipt", "card2", final_url="https://arxiv.org/abs/0000.00000", request_url=None,
             provenance="user_supplied"),
    ]
    data["current_entity_refs"] += [_ref("method"), _ref("other")]
    report = markdown(data)
    assert "**논문 근거**: 2건" in report.split("## 함정 목록", 1)[0]
    papers = report.split("### 논문 근거", 1)[1].split("### 핵심 근거", 1)[0]
    assert "<https://doi.org/10.1000/synthetic>" in papers and "인용 수: 42" in papers
    assert "공식 구현: <https://github.com/example/synthetic-code>" in papers
    assert "인용 수: 기록 없음" in papers and "공식 구현: 확인 못 함" in papers
