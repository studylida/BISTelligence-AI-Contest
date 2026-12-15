# 선택 기능인 로컬 코어 설치와 호스트 연결

기본 스킬은 [한 파일로 시작](../README.md)합니다. 아래는 코어로 상세 검토를 요청했을 때만 적용됩니다.

Tech Review는 기존 에이전트에서 호출하는 Skill과 로컬 보조 코어다. 모델 추론은 사용 중인 Codex·Claude Code·Antigravity가 수행한다. 별도 모델 API 키를 설정하지 않는다. 기존 호스트의 로그인·사용권·권한은 그대로 적용된다.

이 문서의 명령은 프로젝트 루트에서 실행한다. 패키지와 도구 입력 계약의 버전은 `tech-review version`과 `tech-review schema`로 확인한다. 현재 구현 버전이 모든 호스트·OS·독립 품질 평가를 통과했다는 뜻은 아니다. 실제 확인 범위는 버전별 검증 기록을 따른다.

## 에이전트에게 준비부터 맡기기

처음에는 저장소 주소와 검토할 아이디어를 에이전트에게 함께 전달하면 된다.

> https://github.com/studylida/BISTelligence-AI-Contest 의 Tech Review Skill로 이 아이디어를 로컬 코어로 상세 검토해 줘. 필요한 준비는 네가 진행하고 현재 작업 폴더에 기록해 줘. 아이디어는 …

에이전트가 Skill의 [첫 사용 절차](../skills/tech-review/references/bootstrap.md)를 읽고 기존 코어를 확인하거나 격리된 실행 환경을 준비한다. 참고 문서가 포함된 Skill 폴더를 복사한 경우에도 필요한 전체 코어를 가져오는 경로를 안내한다. MCP가 연결되지 않은 현재 세션에서는 CLI로 동일한 검토를 진행한다. 첫 검토에 영구 Skill·MCP 등록은 필요하지 않다.

이 경로에는 에이전트의 명령 실행·파일 쓰기 권한과 최초 준비에 필요한 네트워크 접근이 필요하다. 권한이나 도구가 없는 환경은 실제 막힌 항목을 안내하며, 호스트가 요구하는 승인 절차를 따른다. 아래는 직접 설정하거나 지속적으로 호스트에 등록할 때의 절차다.

## 개발 체크아웃

Python 3.12와 uv를 준비한 뒤 실행한다.

```bash
uv sync --locked
uv run tech-review version
uv run tech-review runtime --workspace /absolute/review-workspace
```

`--workspace`에는 검토를 저장할 작업 폴더를 지정한다. 로컬 상태는 그 폴더의 `.tech-review`, 보고서는 `tech-review-reports`에 저장한다. 여러 호스트가 같은 작업 폴더를 쓰면 같은 검토 기록을 이어갈 수 있다. 다른 컴퓨터나 원격 호스트가 로컬 파일을 자동으로 공유하는 것은 아니다.

배포 wheel을 받았다면 해당 wheel의 실제 경로를 `uv tool install`에 전달한다. 이후에는 `uv run` 없이 `tech-review` 명령을 사용할 수 있다. 개발 체크아웃으로 설치한 호스트는 해당 Python 환경을 사용하므로 그 환경을 옮기거나 삭제했다면 설치 명령을 다시 실행해 연결 경로를 갱신한다.

## Skill과 MCP를 함께 연결

사용할 호스트에 해당하는 명령 하나를 실행한다. 여러 호스트를 같은 작업 폴더에 설치해도 된다.

```bash
uv run tech-review install codex --workspace /absolute/review-workspace
uv run tech-review install claude-code --workspace /absolute/review-workspace
uv run tech-review install antigravity --workspace /absolute/review-workspace
```

Windows에서는 절대 경로를 따옴표로 감싼다.

```powershell
uv run tech-review install codex --workspace 'C:\Projects\기술 검토'
```

설치기는 Skill을 복사하고 **자신의 `tech-review` MCP 항목만** 추가·갱신한다. 다른 서버나 설정은 보존한다. 기존 설정을 먼저 백업하고 소유 기록을 남긴다. 직접 수정한 Skill이나 MCP 항목이 발견되면 그 변경을 덮어쓰지 않고 이유를 반환한다. 설치 명령의 성공은 파일 배치와 설정 기록의 성공이며, 호스트가 실제 연결했다는 판정은 아니다.

| 호스트 | 프로젝트 Skill | 프로젝트 MCP 설정 |
|---|---|---|
| Codex | `.agents/skills/tech-review` | `.codex/config.toml` |
| Claude Code | `.claude/skills/tech-review` | `.mcp.json` |
| Antigravity | `.agents/skills/tech-review` | `.agents/mcp_config.json` |

위 경로는 2026-12-11에 확인한 [Codex Skills](https://learn.chatgpt.com/docs/build-skills), [Codex MCP](https://learn.chatgpt.com/docs/extend/mcp?surface=cli), [Claude Code Skills](https://code.claude.com/docs/en/skills), [Claude Code MCP](https://code.claude.com/docs/en/mcp), [Antigravity Skills](https://antigravity.google/docs/skills/), [Antigravity MCP](https://antigravity.google/docs/mcp/)를 기준으로 한다. 호스트별 프로젝트 신뢰·MCP 사용 허용 절차가 있으면 그 호스트의 정상 흐름에서 처리한다.

설치 후 해당 작업 폴더를 호스트에서 열고 Tech Review Skill을 요청한다. 호스트가 `tr_runtime`을 호출하고 실제 결과를 받는지 확인한다. 이어 검토를 만들고 원문 읽기·조건 변경·재개를 시험해야 실제 사용 범위를 판단할 수 있다. 각 호스트의 고유 검색·하위 에이전트·hook이 반드시 존재한다고 가정하지 않는다.

### 현재 연결 검증 범위

2026-12-11 기준으로 공식 Python MCP SDK 2.3.0의 실제 stdio 프로세스를 통해 검토 생성, 원문 읽기, 근거·검토·판정 제출, 보고서 내보내기, 조건 변경과 이전 스냅샷 재출력을 확인했다. CLI와 MCP를 별도 프로세스로 실행해 같은 검토 상태를 이어 읽는 경로도 확인했다. 이 검증의 자료와 판단은 합성 계약 테스트이며, 모델의 조사·판단 품질을 평가한 결과는 아니다.

설치된 Codex CLI `0.172.0-alpha.2`로 실제 연결도 시도했지만, 이 실행 환경의 읽기 전용 파일시스템 때문에 Codex app-server 초기화 단계에서 종료됐다. 문서화된 임시 상태·로그 경로 설정을 사용해도 동일했으며 MCP 도구는 호출되지 않았다. Claude Code와 Antigravity의 실제 호스트 세션은 아직 확인하지 않았다. 따라서 설정 생성과 SDK 연결 검증을 세 호스트의 실사용 검증으로 해석하면 안 된다. 호스트별 기록은 [`hosts/compatibility.json`](../hosts/compatibility.json)을 참고한다.

## CLI로 같은 코어 사용

```bash
uv run tech-review schema tr_case_create
uv run tech-review schema Claim
uv run tech-review call tr_case_create --workspace /absolute/review-workspace --input request.json
```

CLI와 MCP는 같은 application service를 호출한다. MCP가 연결되지 않았어도 호스트가 CLI를 실행할 수 있으면 이를 사용할 수 있다. CLI를 사용했다는 사실을 MCP 연결 성공으로 기록하지 않는다. `schema`는 현재 입력 형식을 출력하며, `call`은 UTF-8 JSON 응답을 출력한다. 오류 응답은 0이 아닌 종료 코드를 반환한다.

### Windows에서 JSON을 수집할 때

0.2.0부터 기계용 JSON stdout은 Python의 현재 코드 페이지와 관계없이 UTF-8
바이트로 출력한다. 호출하는 프로그램도 그 바이트를 UTF-8로 읽어야 한다.
Python에서 수집한다면 `subprocess.run(..., capture_output=True, encoding="utf-8")`
처럼 디코딩을 명시한다.

PowerShell 텍스트 파이프라인으로 수집할 때는 해당 세션의 외부 프로그램 출력
디코더를 UTF-8로 설정하고, 파일은 BOM 없는 UTF-8로 저장한다. 예:

```powershell
$previousOutputEncoding = [Console]::OutputEncoding
$captureUtf8 = [Text.UTF8Encoding]::new($false)
try {
    [Console]::OutputEncoding = $captureUtf8
    $response = uv run --locked tech-review runtime --workspace 'C:\Projects\기술 검토'
    $commandExitCode = $LASTEXITCODE
    [IO.File]::WriteAllText((Join-Path $PWD 'response.json'), ($response -join "`n"), $captureUtf8)
    if ($commandExitCode -ne 0) { throw '응답 파일의 error 항목을 확인하세요.' }
}
finally {
    [Console]::OutputEncoding = $previousOutputEncoding
}
```

이 설정은 현재 수집 구간에만 적용하며 사용자 프로필이나 전역 인코딩을 바꾸지
않는다. 출력이 깨졌다면 같은 검토를 UTF-8로 다시 읽어 저장값을 먼저 확인한다.
출력 문제만으로 데이터베이스의 한글을 치환하거나 새 검토를 만들 필요는 없다.

### 보고서 준비와 다음 작업

`tr_work_next`와 `tr_case_resume`의 `readiness.blockers`는 현재 보고서를 확정하려면
필요한 작업이다. 각 항목은 정확한 검토 종류·대상 판본·입력 버전과 다음 도구를
알려준다. 결정에 대한 일반 검토와 반대 근거 검토는 별도 선언이다.
`optional_work`는 현재 결정의 필수 범위에 포함되지 않은 검토이며, 선택하지 않은
현재 대안이나 과거 평가도 들어갈 수 있다. 보고서 준비 완료가 이 평가의 검증을
뜻하지 않는다. `adoption_work`는 보고서 이후의 확인·검증 행동이며, 표시됐다는
사실은 실행 완료를 뜻하지 않는다.
내보내기가 막히면 `error.details.readiness`에서 같은 미완료 조건을 확인한다.

현재 조건과 가정은 `context`에 함께 반환한다. 실제로 확인하지 않은 가정이나
진행 조건을 새 대화에서 확정 사실·통과 결과로 바꾸지 않는다. 세부 입력 예는
[도구 사용 안내](../skills/tech-review/references/tool-use.md)와
[조건·후보·검증 기준 관리](../skills/tech-review/references/decision-continuity.md)에 있다.

중첩 객체의 필드를 확인할 때는 `schema Claim` 또는 `schema --entity Claim`처럼 필요한 종류만 조회한다. MCP에서는 `tr_runtime`에 `{"domain_schemas": ["Claim", "Decision"]}`를 전달한다. 결과는 제출 가능한 필드와 코어가 채우는 필드를 구분하며, 코어 전용 관측 객체는 읽기 전용으로 표시한다. 모든 도메인 정의를 매번 에이전트에 전달할 필요는 없다.

CLI의 `tr_experiment_start`는 자신이 시작한 작업이 실행되는 동안 종료하지 않는다. 작업이 끝나면 코어의 `tr_job_get` 응답을 출력한다. `Ctrl+C`를 누르면 취소를 요청하고 관측된 작업 상태와 종료 코드 130을 반환한다. 취소 요청과 실제 정지를 구분하므로, 다음 실행에서 같은 case를 재개해 최종 상태를 확인한다.

## 로컬 파일과 실행 환경

파일을 가져올 때는 그 파일이 있는 입력 디렉터리를 명시한다.

```bash
uv run tech-review call tr_source_acquire --workspace /absolute/review-workspace --input-root /absolute/source-material --input import-request.json
```

기본 허용 입력 경로는 비어 있다. 전체 홈 디렉터리를 입력 범위로 등록할 필요는 없다. 호스트 MCP 프로세스에서 파일 import를 사용하려면 `install`에도 `--input-root`를 전달한다. 예를 들어 `tech-review install codex --workspace /absolute/review-workspace --input-root /absolute/source-material`로 필요한 경로만 등록한다. 이후 갱신할 때도 같은 입력 경로를 명시한다.

실험은 사용 가능한 격리 실행 환경에서만 수행한다. `tr_experiment_prepare`가 자원 사용 불가를 반환하면 실제 실행 결과가 생긴 것으로 표시하지 않는다. 조사와 보고서 작성 자체에 실험용 컨테이너 환경이 항상 필요한 것은 아니다.

## 업데이트와 제거

새 패키지 설치 후 같은 `install` 명령을 다시 실행하면 소유한 Skill 파일과 MCP 항목을 갱신한다. 기존 항목에 직접 변경한 내용이 있으면 먼저 그 변경을 검토하고 보존할 방법을 정한다. 오류 메시지를 무시하고 소유 기록을 삭제해 덮어쓰는 방식으로 갱신하지 않는다.

```bash
uv run tech-review uninstall codex --workspace /absolute/review-workspace
```

제거는 소유가 확인되고 설치 후 변경되지 않은 파일·항목만 대상으로 한다. Codex와 Antigravity 중 하나가 여전히 사용하는 공통 Skill은 유지한다. 검토 데이터와 보고서는 삭제하지 않는다. 기존 설정 백업과 설치 기록은 `.tech-review` 안에 남는다.

설치 중 프로세스가 비정상 종료되면 `install.lock`이 남을 수 있다. 설치 프로세스가 살아 있는지 확인하고 백업을 검토한 뒤 잠금을 정리한다. 실행 중인 설치의 잠금을 임의로 지우지 않는다.
