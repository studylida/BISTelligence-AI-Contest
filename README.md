# Tech Review Skill

기존 AI 에이전트에서 아이디어의 도입·수정·개발 방안과 핵심 위험을 근거로 검토하는 Skill입니다.

Codex, Claude Code, Antigravity의 기존 모델·로그인을 사용하는 호스트 중심 구조입니다. Python 코어는 출처·조건·판단·실행 결과를 기록하며 LLM API를 직접 호출하지 않습니다. 별도 모델 API 키나 유료 검색 API 키를 기본 조건으로 요구하지 않습니다.

## 상태

**구현 진행 중 — 0.1.0 개발 계열.** 정식 출시, 세 호스트 실사용, 독립 다분야 품질 또는 경쟁 우세를 검증 완료했다고 주장하지 않습니다. 완료·미실행 항목은 `docs/STATUS.md`에 기록합니다.

## 개발

```bash
uv sync --group dev
uv run pytest
uv run tech-review --help
```

설계 정본은 `docs/design/technical_review_final_design_20261211.md`이며 설치·사용 안내는 구현과 함께 제공합니다. 원문과 검토 실행 데이터는 소스 저장소에 커밋하지 않습니다.
