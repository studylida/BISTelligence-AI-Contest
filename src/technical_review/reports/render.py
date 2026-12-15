"""Three views of one frozen decision, with no live state lookups."""
from __future__ import annotations

import html
import json
import re
from urllib.parse import urlsplit

RENDERER_VERSION = "1.8"
TRAP_CATEGORIES = {
    "license": "라이선스·이용 조건",
    "operational_failure": "실제 장애·운영 문제",
    "condition_break": "우리 조건에서 깨지는 지점",
    "data_interpretation": "데이터 해석",
}
SEVERITIES = {"high": "높음", "medium": "중간", "low": "낮음"}
LABELS = {"proceed": "진행", "proceed_with_conditions": "조건부 진행", "validate_first": "검증 우선",
          "revise_requirements": "요구조건 수정", "defer": "보류", "stop": "중단"}
STRATEGIES = {"existing": "기존 자산 활용", "adopt": "도입", "adapt": "수정하여 활용", "build": "자체 개발", "no_change": "변경 없음"}
IMPACTS = {"blocking": "진행을 막음", "decisive": "선택을 바꿀 수 있음", "bounded": "영향 범위가 제한됨", "minor": "경미"}
ASSUMPTIONS = {"proposed": "확인 전 가정", "confirmed": "확인 근거가 기록된 가정",
               "rejected": "기각한 가정", "superseded": "대체된 가정"}
ORIGINS = {"user_statement": "사용자 진술", "supplied_document": "제공 자료", "host_assumption": "호스트 가정",
           "research_evidence": "조사 근거", "experiment_observation": "실험 관측"}
VALUES = {"confirmed": "확정 값", "assumed": "가정 값", "missing": "값 미정"}


def safe_url(url):
    if not isinstance(url, str):
        return None
    try:
        parsed = urlsplit(url)
        return url if parsed.scheme in {"http", "https"} and parsed.hostname and not parsed.username and not parsed.password and not any(ord(c) < 33 or c in '<>"`' for c in url) else None
    except ValueError:
        return None


def md(text):
    value = str(text).replace("\\", "\\\\")
    for character in "`*_{}[]<>|":
        value = value.replace(character, "\\" + character)
    return value.replace("\r", " ").replace("\n", " ")


def sections(data):
    decision = data["decision"]
    entities = {(r["payload"]["id"], r["payload"]["entity_revision"]): r["payload"] for r in data["entities"]}
    solution = resolve(entities, decision["selected_solution_ref"]) if decision["selected_solution_ref"] else None
    choices = []
    for choice in solution["choices"] if solution else []:
        capability = resolve(entities, choice["capability_ref"])
        candidates = [resolve(entities, r)["name"] for r in choice["candidate_refs"]]
        choices.append({"capability": capability["name"], "strategy": STRATEGIES[choice["strategy"]],
                        "candidates": ", ".join(candidates) or "해당 없음", "reuse": choice["reuse_boundary"],
                        "change": choice["change_boundary"], "integration": "; ".join(choice["integration_work"]),
                        "verification": choice["verification"], "rationale": choice["rationale"],
                        "comparison": choice.get("comparison")})
    return decision, entities, choices


def resolve(index, reference):
    return index[(reference["id"], reference["entity_revision"])]


def current_entities(data, kind):
    """Use snapshot-local current references, never live or historical assumptions."""
    current = {(r["id"], r["entity_revision"]) for r in data.get("current_entity_refs", [])}
    rows = [row["payload"] for row in data["entities"] if row["kind"] == kind]
    if "current_entity_refs" in data:
        return [row for row in rows if (row["id"], row["entity_revision"]) in current]
    # Older compatible inputs without a cutoff list retain only the latest
    # frozen revision per identity. This does not query the current ledger.
    latest = {}
    for row in rows:
        if row["entity_revision"] > latest.get(row["id"], {}).get("entity_revision", 0):
            latest[row["id"]] = row
    return list(latest.values())


def condition_lines(data, plain=False):
    lines = ["### 조건과 가정", ""]
    requirements = current_entities(data, "Requirement")
    for item in requirements:
        confirmation = "명시됨" if item["confirmation"] == "explicit" else "확인 필요"
        if plain:
            unsure = "" if item["confirmation"] == "explicit" and item["value_status"] == "confirmed" else " (확인 필요)"
            lines.append(f"- 요구: {md(item['text'].rstrip('.'))}{unsure}")
            continue
        lines.append(f"- 요구: {md(item['text'])} "
                     f"({md(ORIGINS.get(item['origin'], item['origin']))}; "
                     f"{md(VALUES.get(item['value_status'], item['value_status']))}; {confirmation}).")
    assumptions = current_entities(data, "Assumption")
    for item in assumptions:
        label = ASSUMPTIONS.get(item["status"], item["status"])
        if item["status"] == "confirmed" and not item.get("confirmation_evidence"):
            label = "확인 상태로 저장된 가정 · 확인 선언 상세 없음"
        lines.append(f"- **{md(label)}**: {md(item['statement'].rstrip('.'))}. "
                     f"확인 방법: {md(item['verification_method'].rstrip('.'))}.")
    if not requirements and not assumptions:
        lines.append("별도로 기록된 요구조건·가정 없음.")
    return lines


def _evidence_labels(index, references):
    labels = []
    for reference in references:
        item = resolve(index, reference)
        labels.append(md(item.get("name") or item.get("statement") or item.get("text") or item.get("description")
                         or item.get("final_url") or item.get("request_url") or item["id"]))
    return "; ".join(labels) or "연결된 근거 없음"


def comparison_lines(decision, index):
    if not decision["selected_solution_ref"]:
        return []
    solution = resolve(index, decision["selected_solution_ref"])
    entries = solution.get("candidate_dispositions", [])
    lines = ["### 후보를 선택하거나 제외한 이유", ""]
    if not entries:
        return lines + ["구조화된 후보 비교 기록 없음. 후보 탐색의 완전성이나 최소 개발량을 입증하지 않습니다.", ""]
    labels = {"selected": "선택", "rejected": "제외", "deferred": "추가 확인"}
    for entry in entries:
        target = resolve(index, entry["target_ref"])
        name = target.get("name") or target.get("url") or target.get("description") or target["id"]
        capabilities = _evidence_labels(index, entry["capability_refs"])
        lines += [f"- **{md(labels.get(entry['disposition'], entry['disposition']))} · {md(name)}** "
                  f"(관련 기능: {capabilities}): {md(entry['reason'])}",
                  f"  판단 근거: {_evidence_labels(index, entry['evidence_refs'])}"]
    return lines + [""]


def gate_history_lines(decision, index):
    entries = decision.get("gate_resolutions", [])
    if not entries:
        return []
    labels = {"carried_forward": "유지", "replaced": "대체", "retired": "해제"}
    current_numbers = {gate["id"]: number for number, gate in enumerate(decision["gate_conditions"], 1)}
    lines = ["### 이전 검증 과제의 처리", "",
             "검증 과제를 유지·대체·해제한 선언입니다. 해제는 검증 통과를 뜻하지 않습니다.", ""]
    for entry in entries:
        previous = resolve(index, entry["previous_decision_ref"])
        gate = next(item for item in previous["gate_conditions"] if item["id"] == entry["gate_id"])
        successors = ", ".join(_link(f"G{current_numbers[identity]}", f"gate-{current_numbers[identity]}")
                               for identity in entry["current_gate_ids"]) or "없음"
        lines += [f"- **{md(labels.get(entry['disposition'], entry['disposition']))}**: {md(gate['condition'])}",
                  f"  이전 통과 기준: {md(gate['pass_criteria'])}",
                  f"  처리 이유: {md(entry['reason'])}; 현재 검증 과제: {successors}",
                  f"  판단 근거: {_evidence_labels(index, entry['evidence_refs'])}"]
    return lines + [""]


def _link(label, target):
    # Labels and targets here are renderer-owned ordinals, never source URLs.
    return f"[{label}](#tr-{target})"


def _action_links(identities, actions):
    return ", ".join(_link(f"A{actions[identity]}", f"action-{actions[identity]}")
                     if identity in actions else md(identity) for identity in identities) or "없음"


def _anchor(target):
    # Separate the generated HTML anchor from following Markdown block syntax.
    return f'<a id="tr-{target}"></a>\n'


def _action_status(action, allowed, gated):
    return "허용" if action["id"] in allowed else "진행 조건 통과 후" if action["id"] in gated else "계획"


_MARKUP = re.compile(r"^(?:[-=*_`~#>|{}\[\]():;.\s]+|```.*|\{[^}]*\}|#{1,6}\s.*|(?:def|class|async def)\s.*|[\d.]+\s.{0,40})$")


def _is_prose(line):
    """Skip separators, code fences, directives, headings and signatures when quoting a trap's source."""
    return not _MARKUP.match(line) and len(line.split()) >= 3


def _words(text):
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if len(word) > 1 or word.isdigit()}


def _trap_quote(claim):
    """Pick the earliest excerpt line scoring best on terms shared with the trap statement plus being prose."""
    wanted = _words(claim["statement"])
    candidates = [(len(_words(line) & wanted) + _is_prose(line), -order, line, anchor)
                  for order, (anchor, line) in enumerate(
                      (anchor, line.strip()) for anchor in claim["source_anchors"]
                      for line in (anchor.get("excerpt") or "").splitlines() if line.strip())]
    if not candidates:
        return claim["source_anchors"][0], ""
    _, _, line, anchor = max(candidates, key=lambda item: item[:2])
    return anchor, line


def _trap_evidence(claim, entities):
    if claim.get("source_anchors"):
        anchor, first = _trap_quote(claim)
        receipt = resolve(entities, anchor["receipt_ref"])
        scope = receipt.get("version_scope") or ""
        url = safe_url(receipt.get("final_url")) or safe_url(receipt.get("request_url"))
        if not url:
            # Imported host records may identify the source only in the version scope.
            url = next((part for part in scope.split() if safe_url(part)), None)
        if len(first) > 160:
            first = first[:160] + "…"
        evidence = md(f"“{first}”" if first else anchor["locator"])
        if url:
            return f"{evidence} <{url}>"
        return f"{evidence} · {md(receipt['provenance'])} · {md(scope or receipt['id'])}"
    if claim.get("experiment_run_refs"):
        run = resolve(entities, claim["experiment_run_refs"][0])
        return md(f"실험 실행 {run['id']}: {run['execution_status']}")
    return "근거 미기록"


TRAP_TABLE = ["| 함정 | 근거 | 우리 조건에서의 영향 | 심각도 | 대응 |", "|---|---|---|---|---|"]
MAIN_TRAPS = 7
_CHECK_TAG = re.compile(r"^\[([a-z_]+)\] TRIGGERED ")


def _sorted_traps(data):
    traps = [claim for claim in current_entities(data, "Claim") if claim.get("trap")]
    return sorted(traps, key=lambda claim: (tuple(SEVERITIES).index(claim["trap"]["severity"]),
                                            tuple(TRAP_CATEGORIES).index(claim["trap"]["category"])))


def _trap_row(claim, entities, statement=None):
    trap = claim["trap"]
    label = md(f"[{TRAP_CATEGORIES[trap['category']]}] {statement or claim['statement']}")
    return (f"| {label} | {_trap_evidence(claim, entities)} | {md(trap['impact'])} | "
            f"{SEVERITIES[trap['severity']]} | {md(trap['mitigation'])} |")


def _trap_groups(traps):
    """Group traps from the same data check with the same stated impact; keep others alone."""
    groups, keys = [], {}
    for claim in traps:
        tag = _CHECK_TAG.match(_trap_quote(claim)[1]) if claim.get("source_anchors") else None
        key = (claim["trap"]["category"], tag[1], claim["trap"]["impact"]) if tag else id(claim)
        if key in keys:
            groups[keys[key]].append(claim)
        else:
            keys[key] = len(groups)
            groups.append([claim])
    return groups


def _shown(groups):
    """Every high-severity group, then lower ones up to MAIN_TRAPS rows."""
    return max(MAIN_TRAPS, sum(group[0]["trap"]["severity"] == "high" for group in groups))


def trap_lines(data, entities):
    lines = [_anchor("traps"), "## 함정 목록", ""]
    traps = _sorted_traps(data)
    groups = _trap_groups(traps)
    if traps:
        lines += TRAP_TABLE
        shown = _shown(groups)
        for group in groups[:shown]:
            extra = f" (같은 검사에서 {len(group)}건, 전체는 함정 전체 목록 참조)" if len(group) > 1 else ""
            lines.append(_trap_row(group[0], entities, group[0]["statement"] + extra))
        hidden = sum(len(group) for group in groups[shown:])
        if hidden or any(len(group) > 1 for group in groups):
            lines += ["", f"전체 {len(traps)}건을 같은 검사끼리 묶어 심각도 순 상위 {min(len(groups), shown)}행만 보였습니다. "
                      f"모든 함정은 {_link('함정 전체 목록', 'all-traps')}에 있습니다."]
    else:
        lines.append("기록된 함정 없음. 함정이 없다는 보증이 아닙니다.")
    present = {claim["trap"]["category"] for claim in traps}
    missing = [f"- {label}: 기록된 함정 없음. 탐색 범위는 {_link('조사·실행 범위', 'limitations')} 참조."
               for category, label in TRAP_CATEGORIES.items()
               if category != "data_interpretation" and category not in present]
    if missing:
        lines += ["", "범주별 탐색 결과:", *missing]
    return lines + [""]



def _first_sentence(text):
    """The first sentence in full; summary cells wrap instead of cutting it."""
    return re.split(r"(?<=[.?!。])\s", text.strip(), maxsplit=1)[0].rstrip(".")


def _plain_actions(identities, actions):
    by_id = {action["id"]: action for action in actions}
    return ", ".join(md(_first_sentence(by_id[identity]["description"])) if identity in by_id else md(identity)
                     for identity in identities) or "없음"


_PAPER_HOSTS = ("doi.org", "arxiv.org", "api.crossref.org", "openreview.net", "aclanthology.org",
                "proceedings.neurips.cc", "papers.nips.cc", "proceedings.mlr.press", "dl.acm.org", "ieeexplore.ieee.org")
_CITATIONS = re.compile(r"(?:인용\s*수?|피인용|cited by|citations?|is-referenced-by-count)\D{0,12}?(\d[\d,]*)", re.IGNORECASE)


def _host(url):
    return (urlsplit(url).hostname or "").lower() if url else ""


def paper_sources(data, entities):
    """Papers the review relied on, with why, recorded citation count and an official implementation if linked."""
    papers = {}
    for claim in current_entities(data, "Claim"):
        receipts = [resolve(entities, anchor["receipt_ref"]) for anchor in claim.get("source_anchors", [])]
        urls = [receipt["final_url"] or receipt["request_url"] or "" for receipt in receipts]
        code = [url for url in urls if _host(url) == "github.com"]
        for url in urls:
            host = _host(url)
            if any(host == name or host.endswith("." + name) for name in _PAPER_HOSTS):
                entry = papers.setdefault(url, {"reasons": [], "citations": None, "code": []})
                entry["reasons"].append(claim["statement"])
                found = _CITATIONS.search(claim["statement"] + " " + claim.get("applies_when", ""))
                if found and entry["citations"] is None:
                    entry["citations"] = found.group(1)
                entry["code"] += [link for link in code if link not in entry["code"]]
    return papers


def paper_lines(papers):
    lines = [_anchor("papers"), "### 논문 근거", ""]
    if not papers:
        return lines + ["이번 검토는 논문을 근거로 쓰지 않았습니다. 논문 수치에 기대는 주장이 없었거나 논문 조사를 하지 않았습니다.", ""]
    for number, (url, entry) in enumerate(papers.items(), 1):
        safe = safe_url(url)
        lines += [f"- **P{number}** " + (f"<{safe}>" if safe else md(url)),
                  f"  쓴 이유: {'; '.join(md(reason) for reason in entry['reasons'])}",
                  f"  인용 수: {md(entry['citations']) if entry['citations'] else '기록 없음'}",
                  "  공식 구현: " + (", ".join(f"<{safe_url(link)}>" for link in entry["code"] if safe_url(link))
                                    or "확인 못 함")]
    return lines + [""]


def _approval_lines(decision, actions, allowed, gated, papers):
    """What the reader is asked to approve, what it costs if recorded, and what unlocks the rest."""
    now = [action for action in actions if action["id"] in allowed]
    later = [action for action in actions if action["id"] in gated]
    roles = sorted({action["owner_role"] for action in now if action.get("owner_role")})
    gates = decision["gate_conditions"]
    lines = [f"**승인 요청 범위**: 허용된 작업 {len(now)}건은 선행 작업 순서에 따라 진행합니다. 진행 조건이 있는 일은 {len(later)}건입니다. "
             f"{_link('할 일 목록', 'summary-actions')}", "",
             "**예상 기간·인력**: 미확인. 이 검토는 기간과 비용을 산정하지 않았습니다."
             + (f" 맡을 역할: {', '.join(md(role) for role in roles)}." if roles else ""), "",
             (f"**통과 기준**: 진행 조건 {len(gates)}개 중 각 작업에 연결된 조건을 모두 충족해야 해당 작업을 시작할 수 있습니다. "
              f"{_link('진행 조건', 'summary-gates')}") if gates else "**통과 기준**: 기록된 진행 조건 없음.", "",
             f"**논문 근거**: {len(papers)}건 ({_link('논문 근거', 'papers')})" if papers
             else f"**논문 근거**: 없음 ({_link('이유', 'papers')})", ""]
    return lines


def _summary_actions(actions, allowed, gated, selected):
    rows = []
    for number, action in enumerate(actions, 1):
        if action["id"] not in selected:
            continue
        rows.append(f"| {_action_status(action, allowed, gated)} | {md(action['description'])} | "
                    f"{_plain_actions(action.get('depends_on', []), actions)} | {_link('상세', f'action-{number}')} |")
    return ["| 상태 | 할 일 | 먼저 할 일 | 상세 |", "|---|---|---|---|", *rows]


def markdown(data):
    decision, entities, choices = sections(data)
    allowed, gated = set(decision["allowed_next_actions"]), set(decision["gated_actions"])
    action_numbers = {action["id"]: number for number, action in enumerate(decision["next_actions"], 1)}
    actions = decision["next_actions"]
    traps = _sorted_traps(data)
    groups = _trap_groups(traps)
    abbreviated = len(groups) > _shown(groups) or len(groups) < len(traps)
    papers = paper_sources(data, entities)
    lines = ["# 기술 검토 결정", "",
             " · ".join(_link(label, target) for label, target in [
                 ("의사결정 요약", "summary"), ("함정 목록", "traps"), ("판정 원문", "decision"), ("행동과 진행 조건", "actions"),
                 ("기술 근거", "evidence"), ("조사·실행 한계", "limitations")]), "",
             _anchor("summary"), "## 의사결정 요약", "",
             "### 결정 범위", "", md(data["case"]["goal"] or "결정 목적 미기록."), "",
             f"적용 범위: {md(decision['scope'])}", "",
             "### 추천 경로", "", f"**권고: {LABELS[decision['recommendation_type']]}**", ""]
    if choices:
        lines += ["| 기능 | 방안 | 후보 | 상세 |", "|---|---|---|---|"]
    for number, choice in enumerate(choices, 1):
        cells = [md(choice[key]) for key in ["capability", "strategy", "candidates"]]
        lines.append("| " + " | ".join([*cells, _link("상세", f"choice-{number}")]) + " |")
    if not choices:
        lines.append("선택된 기능별 방안 없음.")
    lines += ["", "### 선택 이유", "", md(decision["rationale"] or "선택 이유 미기록."), "",
              "### 직접 만들 부분", ""]
    work = []
    for choice in choices:
        parts = [value for value in (choice["change"], choice["integration"]) if value.strip()]
        if parts:
            work.append(f"- {md(choice['capability'])} — {md(' · '.join(parts))}")
    lines += work or ["기록된 개발·통합 작업 없음."]
    lines += ["", _anchor("summary-actions"), "### 지금 시작할 일", ""]
    if allowed:
        lines += ["허용된 일에도 '먼저 할 일'이 적용됩니다. 완료 기준과 담당은 상세에 있습니다.", ""]
    lines += _summary_actions(actions, allowed, gated, allowed) if allowed else ["지금 시작할 일 없음."]
    lines += ["", _anchor("summary-gates"), "### 진행 조건", ""]
    for number, gate in enumerate(decision["gate_conditions"], 1):
        lines += [f"- **{md(gate['condition'])}** 통과 기준: {md(gate['pass_criteria'])} "
                  f"통과 전 보류: {_plain_actions(gate['blocked_action_ids'], actions)}. "
                  f"실패 시: {md(gate['on_failure'])} {_link('상세', f'gate-{number}')}"]
    if not decision["gate_conditions"]:
        lines.append("기록된 진행 조건 없음.")
    lines += ["", "### 보류할 일", ""]
    lines += _summary_actions(actions, allowed, gated, gated) if gated else ["기록된 보류 항목 없음."]
    planned = set(action_numbers) - allowed - gated
    if planned:
        lines += ["", "### 착수 여부 미정", "", *_summary_actions(actions, allowed, gated, planned)]
    if decision["recommendation_type"] in {"defer", "stop"} and decision["revisit_triggers"]:
        lines += ["", "### 다시 판단할 때", "", *[f"- {md(x)}" for x in decision["revisit_triggers"]]]
    lines += ["", *_approval_lines(decision, actions, allowed, gated, papers),
              f"함정 {len(traps)}건이 기록되었습니다. 근거와 대응은 {_link('함정 목록', 'traps')}에 있습니다." if traps
              else f"기록된 함정 없음. 탐색 범위는 {_link('함정 목록', 'traps')} 참조.", "",
              f"판단 기준: 입력 {data['case']['input_revision']} · 고정 시각 {md(data['created_at'])}", "",
              "각 항목의 '상세' 링크에서 판단 이유, 근거, 완료 기준을 확인할 수 있습니다. 필요한 조건이 길면 여러 쪽으로 이어집니다.", ""]
    lines += condition_lines(data, plain=True)
    lines += ["", "### 아직 답하지 못한 질문", ""]
    for number, issue in enumerate(decision["unresolved_issues"], 1):
        lines += [f"- {md(issue['question'])} (영향: {md(IMPACTS.get(issue['impact'], issue['impact']))}; "
                  f"확인할 일: {_plain_actions([issue['next_action_id']], actions)}). {_link('상세', f'issue-{number}')}"]
    if not decision["unresolved_issues"]:
        lines.append("현재 판단에 기록된 미해결 항목 없음. 모든 위험의 부재를 보증하지 않음.")
    lines += ["", _link("결정 이유 원문", "decision") + " · " + _link("결론을 바꿀 조건", "revisit") + " · " +
              _link("조사·실행 한계 원문", "limitations"), "", *trap_lines(data, entities),
              _anchor("appendix"), "## 기술 부록", "",
              "아래는 요약과 동일한 판단의 상세입니다. 실행하지 않은 검증을 완료된 결과로 해석하지 않습니다.", ""]
    if abbreviated:
        lines += [_anchor("all-traps"), "### 함정 전체 목록", "", *TRAP_TABLE,
                  *[_trap_row(claim, entities) for claim in traps], ""]
    lines += [_anchor("decision"), "### 판정 원문", "", f"**권고: {LABELS[decision['recommendation_type']]}**", "",
              f"목적: {md(data['case']['goal'])}", "", f"적용 범위: {md(decision['scope'])}", "",
              f"판단 기준: 입력 {data['case']['input_revision']} · 고정 시각 {md(data['created_at'])}", "",
              "결정 이유: " + md(decision["rationale"]), ""]
    lines += condition_lines(data)
    for item in current_entities(data, "Assumption"):
        lines += ["", f"가정 이유: {md(item['reason'])}"]
        evidence = item.get("confirmation_evidence")
        if evidence:
            lines += [f"확인 선언의 출처: {md(ORIGINS.get(evidence['kind'], evidence['kind']))}; "
                      f"내용: {md(evidence['statement'])}. 호스트가 기록한 확인 근거입니다."]
    lines += ["", "### 기능별 선택 상세", ""]
    for number, choice in enumerate(choices, 1):
        lines += [_anchor(f"choice-{number}"), f"#### C{number} · {md(choice['capability'])}", "",
                  f"방안: {md(choice['strategy'])}; 후보: {md(choice['candidates'])}", "",
                  f"재사용 범위: {md(choice['reuse'])}", "", f"변경 범위: {md(choice['change'])}", "",
                  f"통합 작업: {md(choice['integration'])}", "", f"검증: {md(choice['verification'])}", "",
                  f"선택 이유: {md(choice['rationale'])}", ""]
        comparison = choice["comparison"]
        if comparison:
            label = "명시한 범위의 비교 근거 기록" if comparison["status"] == "investigated" else "잠정 판단"
            lines += [f"비교 상태: {label}. 조사 범위: {md(comparison['findings'])}", "",
                      f"비교 근거: {_evidence_labels(entities, comparison['evidence_refs'])}", ""]
            lines += [f"- 비교 한계: {md(item)}" for item in comparison["limitations"]] + [""]
        else:
            lines += ["비교 상태: 잠정 판단 · 별도의 비교 근거 범위가 기록되지 않았습니다.", ""]
    lines += comparison_lines(decision, entities)
    lines += [_anchor("actions"), "### 다음 행동 상세", ""]
    for number, action in enumerate(decision["next_actions"], 1):
        lines += [_anchor(f"action-{number}"), f"#### A{number} · {_action_status(action, allowed, gated)}", "",
                  md(action["description"]), "", f"완료 기준: {md(action['acceptance_criteria'])}", "",
                  f"담당: {md(action.get('owner_role', '기록 없음'))}; "
                  f"선행: {_action_links(action.get('depends_on', []), action_numbers)}", ""]
    lines += ["### 진행 조건 상세", ""]
    for number, gate in enumerate(decision["gate_conditions"], 1):
        lines += [_anchor(f"gate-{number}"), f"#### G{number}", "", f"조건: {md(gate['condition'])}", "",
                  f"통과 기준: {md(gate['pass_criteria'])}", "", f"미충족 시: {md(gate['on_failure'])}", "",
                  f"검증 행동: {_action_links([gate['verification_action_id']], action_numbers)}; "
                  f"제한 행동: {_action_links(gate['blocked_action_ids'], action_numbers)}", ""]
        if gate.get("requirement_refs"):
            lines += [f"검증할 요구조건: {_evidence_labels(entities, gate['requirement_refs'])}", ""]
    lines += gate_history_lines(decision, entities)
    lines += ["### 위험과 미확인 상세", ""]
    for number, issue in enumerate(decision["unresolved_issues"], 1):
        lines += [_anchor(f"issue-{number}"), f"#### U{number} · {md(issue['question'])}", "",
                  f"영향: {md(IMPACTS.get(issue['impact'], issue['impact']))}; 이유: {md(issue['impact_reason'])}", "",
                  f"후속 행동: {_action_links([issue['next_action_id']], action_numbers)}", ""]
    if not decision["unresolved_issues"]:
        lines += ["현재 판단에 기록된 미해결 항목 없음. 모든 위험의 부재를 보증하지 않음.", ""]
    lines += [_anchor("revisit"), "### 결론을 바꿀 조건", ""] + [f"- {md(x)}" for x in decision["revisit_triggers"]]
    lines += ["", _anchor("limitations"), "### 조사·실행 범위", ""] + [f"- {md(x)}" for x in decision["search_and_execution_limitations"]]
    queries = data.get("host_search_queries", [])
    if queries:
        lines += ["", "호스트 검색에 허용된 검색어 (실제 전송 여부는 미확인)", ""]
        lines += [f"- {md(query)}" for query in queries]
    else:
        lines += ["- 기록된 호스트 검색어 없음"]
    lines += ["", *paper_lines(papers), _anchor("evidence"), "### 핵심 근거", ""]
    for evidence_ref in decision["evidence_claim_refs"]:
        claim = resolve(entities, evidence_ref)
        lines += [f"- {md(claim['statement'])} — 적용 조건: {md(claim['applies_when'])}"]
        for anchor in claim["source_anchors"]:
            receipt = resolve(entities, anchor["receipt_ref"])
            url = safe_url(receipt["final_url"] or receipt["request_url"])
            lines += [f"  출처: <{url}> · {md(anchor['locator'])} · {md(receipt['provenance'])}" if url
                      else f"  출처: {receipt['id']} · {md(anchor['locator'])} · {md(receipt['provenance'])}"]
    lines += ["", "### 요구조건 평가", "",
              "| 요구 | 대상 | 결과 | 판단 근거 |", "|---|---|---|---|"]
    for row in data["entities"]:
        if row["kind"] == "RequirementAssessment":
            assessment = row["payload"]
            requirement = resolve(entities, assessment["requirement_ref"])
            target = resolve(entities, assessment["target_ref"])
            current_keys = {(r['id'],r['entity_revision']) for r in data.get('current_entity_refs', [])}
            historical = any((r['id'],r['entity_revision']) not in current_keys for r in [assessment['requirement_ref'],assessment['target_ref']])
            result_label = assessment['result'] + (' (과거 조건/판본)' if historical else '')
            lines.append(f"| {md(requirement['text'])} | {md(target.get('name',target['id']))} | {result_label} | {md(assessment['rationale'])} |")
    lines += ["", "### 실험 관측", ""]
    runs = [r["payload"] for r in data["entities"] if r["kind"] == "ExperimentRun"]
    if not runs:
        lines.append("이번 판단 자료에 실제 실험 실행 기록 없음.")
    for run in runs:
        lines += [f"- {run['id']}: 실행 {run['execution_status']} · 기준 결과 {run['criteria_outcome']}"]
        for measurement in run["measurements"]:
            lines += [f"  - {md(measurement['name'])}: {measurement['value']} {md(measurement['unit'])}; {md(measurement['conditions'])}"]
    lines += ["", "### 검토 기록", ""]
    for row in data["entities"]:
        if row["kind"] == "Review":
            review = row["payload"]
            lines += [f"- {review['kind']}: {review['outcome']} · {review['reviewer_kind']} · {md(review['scope'])}"]
    lines += ["", "고정된 판단·근거·검토 상태에서 생성한 보고서입니다. 형식 검사는 사실의 정확성이나 독립 검증 완료를 의미하지 않습니다.", ""]
    return "\n".join(lines)


def _inline(value):
    """Render only our escaped Markdown subset; never pass through raw HTML."""
    rendered, index = [], 0
    while index < len(value):
        if value[index] == "\\" and index + 1 < len(value) and value[index + 1] in "\\`*_{}[]<>|":
            rendered.append(html.escape(value[index + 1]))
            index += 2
            continue
        if value.startswith("**", index):
            end = value.find("**", index + 2)
            if end != -1:
                rendered.append("<strong>" + _inline(value[index + 2:end]) + "</strong>")
                index = end + 2
                continue
        if value[index] == "[":
            link = re.match(r"\[([^\[\]\n]+)\]\(#(tr-[a-z0-9-]+)\)", value[index:])
            if link:
                rendered.append(f'<a href="#{link[2]}">{_inline(link[1])}</a>')
                index += link.end()
                continue
        if value[index] == "<":
            end = value.find(">", index + 1)
            url = safe_url(value[index + 1:end]) if end != -1 else None
            if url:
                escaped = html.escape(url, quote=True)
                rendered.append(f'<a href="{escaped}" rel="noopener noreferrer">{escaped}</a>')
                index = end + 1
                continue
        rendered.append(html.escape(value[index]))
        index += 1
    return "".join(rendered)


def html_report(data):
    # Markdown and HTML share exactly the same ordered report content. Only the
    # generated, escaped subset is rendered; source HTML never becomes markup.
    blocks, in_table, in_list, in_section = [], False, False, False
    for line in markdown(data).splitlines():
        if line.startswith("|---"):
            continue
        if line.startswith("| "):
            cells = line.strip("|").split(" | ")
            if not in_table:
                blocks.append('<div class="table-wrap"><table><thead><tr>' + "".join(
                    f'<th scope="col">{_inline(c.strip())}</th>' for c in cells) + '</tr></thead><tbody>')
                in_table = True
            else:
                blocks.append("<tr>" + "".join(f"<td>{_inline(c.strip())}</td>" for c in cells) + "</tr>")
            continue
        if in_table:
            blocks.append("</tbody></table></div>")
            in_table = False
        if line.lstrip().startswith("- "):
            if not in_list:
                blocks.append("<ul>")
                in_list = True
            blocks.append("<li>" + _inline(line.lstrip()[2:]) + "</li>")
            continue
        if in_list:
            blocks.append("</ul>")
            in_list = False
        anchor = re.fullmatch(r'<a id="(tr-[a-z0-9-]+)"></a>', line)
        if anchor:
            target = anchor[1]
            if target == "tr-traps" and in_section:
                blocks.append("</section>")
                in_section = False
            if target in {"tr-summary", "tr-appendix"}:
                if in_section:
                    blocks.append("</section>")
                class_name = "decision-summary" if target == "tr-summary" else "technical-appendix"
                blocks.append(f'<section id="{target}" class="{class_name}" aria-labelledby="{target}-heading">')
                in_section = True
            else:
                blocks.append(f'<span id="{target}" class="report-anchor"></span>')
        elif line.startswith("[의사결정 요약](#tr-summary)"):
            blocks.append('<nav aria-label="보고서 탐색">' + _inline(line) + '</nav>')
        elif line.startswith("# "):
            blocks.append(f"<h1>{_inline(line[2:])}</h1>")
        elif line.startswith("#### "):
            blocks.append(f"<h4>{_inline(line[5:])}</h4>")
        elif line.startswith("### "):
            blocks.append(f"<h3>{_inline(line[4:])}</h3>")
        elif line.startswith("## "):
            heading_id = {"의사결정 요약": "tr-summary-heading", "기술 부록": "tr-appendix-heading"}.get(line[3:])
            identifier = f' id="{heading_id}"' if heading_id else ""
            blocks.append(f"<h2{identifier}>{_inline(line[3:])}</h2>")
        elif line:
            blocks.append(f"<p>{_inline(line)}</p>")
    if in_table:
        blocks.append("</tbody></table></div>")
    if in_list:
        blocks.append("</ul>")
    if in_section:
        blocks.append("</section>")
    css = (
        "body{font:16px/1.7 system-ui,sans-serif;max-width:1040px;margin:48px auto;padding:0 24px;color:#183042;background:#f9fbfd}"
        "main{background:#fff;border:1px solid #dce5ec;border-radius:12px;padding:32px}"
        "h1{font-size:32px;letter-spacing:-.04em}h2{margin-top:36px;border-top:1px solid #dce5ec;padding-top:20px}"
        "h3{margin-top:28px}h4{margin:20px 0 8px}nav{margin:0 0 24px;font-size:14px}"
        "table{border-collapse:collapse;width:100%;background:white}td,th{padding:12px;border:1px solid #dce5ec;vertical-align:top;text-align:left}"
        "th{background:#edf3f7}.table-wrap{overflow:auto}p,li,td{overflow-wrap:anywhere}li{margin:8px 0}"
        "a{color:#165c89;text-decoration-thickness:1px;text-underline-offset:3px}.report-anchor{display:block;scroll-margin-top:24px}"
        ".decision-summary{border:1px solid #bcd0df;border-top:4px solid #165c89;border-radius:8px;padding:20px;line-height:1.5}"
        ".decision-summary h2{margin:0 0 12px;padding:0;border:0}.decision-summary h3{font-size:16px;margin:18px 0 8px}"
        ".decision-summary p{margin:8px 0}.decision-summary li{margin:5px 0}.decision-summary td,.decision-summary th{padding:7px;font-size:14px}"
        "@media(max-width:640px){body{margin:16px auto;padding:0 8px}main{padding:16px}.decision-summary{padding:12px}td,th{padding:8px}}"
        "@page{margin:16mm}@media print{body{margin:0;padding:0;max-width:none;font-size:10pt;line-height:1.4;background:white}"
        "main{border:0;padding:0}nav{display:none}h1{font-size:18pt;margin:0 0 12px}h2,h3,h4{break-after:avoid}"
        "tr{break-inside:avoid}a{color:inherit}.table-wrap{overflow:visible}.decision-summary{border:0;padding:0;line-height:1.35}"
        ".decision-summary h2{font-size:14pt}.decision-summary h3{font-size:10pt;margin:12px 0 5px}"
        ".decision-summary td,.decision-summary th{padding:4px;font-size:9pt}.decision-summary p,.decision-summary li{margin:5px 0}"
        ".technical-appendix{break-before:page}.technical-appendix>h2{margin-top:0}}"
    )
    return '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><title>기술 검토 결정</title><style>' + css + '</style></head><body><main>' + "\n".join(blocks) + '</main></body></html>'


def render(data, format_name):
    if format_name == "markdown":
        return markdown(data).encode("utf-8")
    if format_name == "html":
        return html_report(data).encode("utf-8")
    if format_name == "json":
        return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    raise ValueError("Unsupported report format")
