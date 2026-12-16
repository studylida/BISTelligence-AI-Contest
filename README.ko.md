# <img src="docs/assets/idea-flow.svg" alt="" width="34" height="24"> Idea Flow

**아이디어를 구체화하고, 기존 기술을 조사해 직접 개발할 범위를 정하는 세 가지 AI 스킬**

[설치와 실행](hosts/idea-flow/USAGE.md) · [사용 사례](examples/README.md) · [스킬 사용 전후 비교](examples/with-skills.md) · [English](README.md)

[![Idea Grill에서 질문을 좁히고 Open-Scout에서 후보를 찾은 뒤 Tech Review에서 조건에 맞는지 확인합니다.](docs/assets/flow.svg)](examples/signal-lab.html)

**속도가 달라도 같은 파형일까요?** [데모 파일](examples/signal-lab.html)을 내려받아 브라우저에서 열어 보세요.

> 웹 모니터링 데이터가 몇 달치 쌓였다. 무엇부터 분석할까?

## Idea Grill · 문제 정의

**서버가 느려진 시점을 찾을까, 사용자가 기다린 시간을 잴까?** 서버 성능은 API 응답 시간으로, 사용자의 대기 시간은 클릭부터 첫 결과가 화면에 나타날 때까지의 시간으로 측정합니다.

## Open-Scout · 기술 탐색

다른 분야에서 비슷한 문제를 어떻게 풀었는지 조사합니다. [설비 신호에서 비슷한 파형을 찾는 사례](examples/analysis-method.md)에서는 보행 데이터에서 한 걸음씩 구분하는 연구와 시계열 검색 라이브러리를 함께 살폈습니다.

## Tech Review · 근거 검토

성능 수치가 어떤 조건에서 나왔는지 확인합니다. [한 이상 탐지 실험](examples/with-skills.md#tech-review)에서 무작위로 부여한 점수의 F1은 **0.216**이었습니다. 이상 구간에서 한 번만 맞혀도 구간 전체를 정답으로 인정하자 **0.969**로 올랐습니다.

## 적용 사례 · 검색 지연 경보

검색 버튼을 누른 뒤 첫 결과가 뜨기까지 2초를 넘긴 경우를 지연으로 봅니다. 이 가상 사례의 경보 기준은 **지연 비율 5% 초과**입니다.

| 측정 기준 | 지연 비율 | 근거 |
|---|---:|---|
| 서버 요청 | 9% | 재시도도 별도 요청으로 집계 |
| 검색 클릭 | 4~6% | 100건 중 4건 지연, 2건은 시간 기록 누락 |

**누락된 두 건을 모두 확인해야 할까?** 한 건이라도 2초 이내에 결과가 뜬 기록을 찾으면 지연 비율은 최대 5%입니다. 경보 기준에 미달하므로 나머지 한 건은 복원할 필요가 없습니다.

[Codex와 Claude Code의 실제 답변 비교](examples/web-alert.md)

## 시작하기

Codex와 Claude Code 중 하나에서 사용할 수 있습니다. 세 단계를 함께 실행하려면 배포본의 `idea-flow` 폴더 하나만 설치합니다. 필요한 스킬만 개별 설치할 수도 있습니다.

[앱별 설치 경로와 실행 예시](hosts/idea-flow/USAGE.md) · [소스에서 통합본 만들기](docs/SKILL_VERSIONS.md#idea-flow)
