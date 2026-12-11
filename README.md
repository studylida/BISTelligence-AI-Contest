# Tech Review Skill

**아이디어를 실제 요구조건과 공개 근거에 대조해, 무엇을 도입·수정·개발하고 무엇부터 검증할지 결정하는 AI Skill입니다.**

사용 중인 Codex·Claude Code·Antigravity의 모델과 로그인을 이용합니다. Skill이 조사를 이끌고, 로컬 Python 코어가 출처·조건·판단·실행 결과를 보존합니다. 별도 모델 API 키나 유료 검색 API 키를 기본 조건으로 요구하지 않습니다. 기존 호스트의 사용권과 사용량 제한은 적용됩니다.

## 바로 시작

사용 중인 코딩 에이전트에게 **저장소 주소와 검토할 아이디어를 함께 전달**하세요.

> https://github.com/studylida/BISTelligence-AI-Contest 의 Tech Review Skill을 사용해서 아래 아이디어를 검토해 줘. 필요한 준비는 네가 진행하고, 현재 작업 폴더에 검토 기록을 남겨 줘.
>
> 아이디어: 공개 GitHub 프로젝트 30개의 릴리스와 중요 변경을 주간 보고서로 정리하고 싶어. 개발자 한 명이 관리하고 Windows 노트북에서 시작할 거야. 별도 유료 검색 API 키는 쓰지 않아. 도입·수정·개발할 부분과 먼저 확인해야 할 위험을 알려 줘.

에이전트는 [Skill](skills/tech-review/SKILL.md)을 읽고 현재 도구를 확인합니다. 코어가 준비되지 않았으면 [첫 사용 절차](skills/tech-review/references/bootstrap.md)에 따라 격리된 환경을 준비하고, **같은 대화에서 CLI로 검토를 시작**합니다. 사용자가 명령어를 직접 입력하거나, 첫 검토 전에 MCP 설정을 마칠 필요는 없습니다.

이 흐름에는 에이전트의 파일 읽기·명령 실행 권한과 최초 패키지 준비에 필요한 네트워크 접근이 필요합니다. 환경에서 막힌 권한이나 도구가 있으면 실제 막힌 항목을 안내합니다. 호스트가 자체적으로 요구하는 승인 절차는 따릅니다.

### 에이전트를 위한 진입점

이 저장소로 아이디어를 검토하라는 요청을 받았다면 [skills/tech-review/SKILL.md](skills/tech-review/SKILL.md)부터 읽고 실행하세요. 설치 설명을 사용자에게 전달하는 데서 끝내지 말고, 허용된 환경에서 준비와 검토를 이어가세요. 저장소를 개발하거나 테스트하라는 요청으로 바꾸지 마세요. 지속적인 Skill·MCP 등록은 사용자가 설치를 요청할 때 진행하며, 등록 전에도 CLI로 같은 코어를 사용할 수 있습니다.

### 직접 설치하는 경우

다음 명령은 직접 설정하거나 개발할 때 쓰는 선택 사항입니다. Python 3.12와 [uv](https://docs.astral.sh/uv/)를 사용합니다.

```bash
git clone https://github.com/studylida/BISTelligence-AI-Contest.git
cd BISTelligence-AI-Contest
uv sync --locked
uv run tech-review install codex --workspace /absolute/review-workspace
```

`codex` 대신 `claude-code` 또는 `antigravity`를 지정할 수 있습니다. Windows에서는 `--workspace 'C:\Projects\기술 검토'`처럼 절대 경로를 사용합니다. 설치기는 해당 프로젝트에 Skill과 자신의 MCP 설정을 추가하고 기존 설정을 백업합니다. 실제 호스트에서 도구가 연결되는지는 별도로 확인해야 합니다.

그 작업 폴더를 에이전트에서 열고 "Tech Review로 이 아이디어를 검토해 줘"라고 요청합니다. 사용자는 **검토 시작 → 결과 확인 → 조건 변경 → 이어서 검토**하면 됩니다. 내부 객체나 JSON을 직접 작성할 필요는 없습니다.

```bash
uv run tech-review version
uv run tech-review runtime --workspace /absolute/review-workspace
uv run tech-review schema tr_case_create
```

자세한 설정과 제거 방법은 [설치 안내](docs/INSTALLATION.md), 실제 사용 흐름은 [사용 안내](docs/USAGE.md)를 참고하세요.

## 검토 결과에 담기는 내용

| 질문 | 결과 |
|---|---|
| 지금 착수해도 되는가? | 진행·조건부 진행·검증 우선·요구조건 수정·보류·중단 중 하나와 적용 범위 |
| 무엇을 재사용하고 개발하는가? | 기능별 기존 자산 활용·도입·수정·개발·변경 없음과 조합 전체의 요구조건 평가 |
| 왜 그런 결론인가? | 실제 읽은 원문의 위치, 판본, 적용 조건, 반대 근거와 미확인 사항 |
| 다음에 무엇을 해야 하는가? | 지금 가능한 행동, 조건 확인까지 보류할 행동, 통과 기준과 실패 시 대안 |
| 조건이 바뀌면 어떻게 되는가? | 영향을 받는 판단의 재검토와 새로운 보고서. 이전 보고서는 그대로 재현 |

Markdown·HTML·JSON 보고서는 같은 고정 스냅샷에서 생성합니다. 의사결정 요약과 기술 부록이 같은 판단·출처·검토 상태를 사용합니다.

## 구현의 특징

- **근거의 연결:** 공개 코드, 운영 사례, 이용 조건, 필요 시 논문을 조사하고 주장을 정확한 원문 범위와 연결합니다. 테스트 파일 존재와 실제 테스트 실행을 구분합니다.
- **조건을 보존하는 판단:** 필수 조건 위반을 평균 점수로 상쇄하지 않습니다. 미확인 요구조건·가정·전체 조합의 위험을 드러냅니다.
- **변경에 대응하는 기록:** 입력과 근거의 버전, 검토 이력, 작업 상태를 SQLite에 보존합니다. 새로운 근거가 도착하면 이전 승인을 자동으로 재사용하지 않습니다.
- **관측을 구분하는 실행:** 코어가 수집한 자료, 호스트가 가져온 기록, 사용자가 제공한 자료를 구분합니다. 실험은 고정 이미지의 격리 실행에서만 관측하며 자원이 없거나 중단되면 그 상태를 남깁니다.
- **공개 검색 최소화:** 지정한 사내 명칭을 일반 기술어로 바꾸고 보호어·인식 가능한 비밀 패턴을 검사합니다. 호스트 자체 검색에도 Skill의 같은 규칙을 적용해야 합니다.

코어가 사실의 의미나 법적 적합성을 자동 인증하지는 않습니다. 해석과 권고는 기존 호스트가 수행하며, 자체 검토와 독립 검토의 구분을 기록합니다.

## 구성과 검증 상태

| 구성 | 역할 |
|---|---|
| `skills/tech-review` | 에이전트가 따르는 조사·평가·재검토 절차 |
| `src/technical_review/application` | 18개 공통 작업, 요구조건·근거·결정의 일관성 검사 |
| `storage`, `research`, `experiments` | 변경 이력, 공개 자료 수집, 격리 실행 |
| `interfaces`, `reports` | MCP·CLI·호스트 설치와 고정 보고서 |
| `evaluation`, `evals/development` | 다분야 개발 과제, 실제 평가 기록의 채점과 비교 |

**현재 개발 릴리스는 v0.1.1입니다.** v0.1.0에서 Ubuntu·Windows·macOS 각 285개 검사와 깨끗한 패키지 설치, 별도 실제 Docker 검사 3개를 통과했습니다. 새 버전에도 같은 필수 CI를 적용하며, [CI 기록](https://github.com/studylida/BISTelligence-AI-Contest/actions/workflows/quality.yml)에서 버전별 결과를 확인할 수 있습니다.

구현 검사, 실제 호스트 사용, 독립 다분야 품질, 경쟁 우세는 각각 [검증 상태](docs/STATUS.md)에 기록합니다. 세 호스트의 설치 설정이 있다는 사실만으로 세 호스트 실사용이나 경쟁 우세를 주장하지 않습니다. 독립 평가의 절차와 미실행 상태는 [평가 안내](docs/EVALUATION.md)에 있습니다.

이 프로젝트는 `idea-checker`와 독립적으로 구현합니다. `open-scout`에 의존하지 않습니다. DKM에서 참고한 출처·판본 보존, 문맥 묶음, 검색과 수치 검증의 구분은 [설계 정본](docs/design/technical_review_final_design_20261211.md)에 기록했습니다.

## 개발과 기록

```bash
uv sync --locked --group dev
uv run ruff check src tests
uv run pytest
uv run python -m technical_review.evaluation evaluate --manifest evals/development/manifest.json
```

평가 실행 기록을 공급하지 않으면 평가기는 `not_run`을 반환합니다. 테스트용 합성 자료를 실제 품질 측정치로 표시하지 않습니다. 기능별 커밋, [변경 기록](CHANGELOG.md), 검증 결과와 버전 태그를 함께 관리합니다. 원문 캐시, 검토 데이터, 생성 보고서는 기본적으로 Git 추적에서 제외합니다.
