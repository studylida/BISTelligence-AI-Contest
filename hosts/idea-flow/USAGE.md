# Idea Flow 설치와 실행

Codex와 Claude Code 중 사용하는 앱 하나에 설치합니다. 전체 과정을 실행하려면 압축을 푼 뒤 `idea-flow` 폴더 하나만 복사하면 됩니다.

| 앱 | 설치 후 파일 위치 | 실행 명령 |
|---|---|---|
| [Codex](https://learn.chatgpt.com/docs/build-skills) | `~/.agents/skills/idea-flow/SKILL.md` | `$idea-flow` |
| [Claude Code](https://code.claude.com/docs/en/skills) | `~/.claude/skills/idea-flow/SKILL.md` | `/idea-flow` |

`~`는 사용자 홈 폴더입니다. 특정 프로젝트에서만 사용하려면 홈 폴더 대신 프로젝트 루트에 설치합니다. 같은 이름의 폴더가 있다면 덮어쓰기 전에 `SKILL.md`의 `metadata.version`을 확인합니다.

## 첫 실행

새 대화에서 실행 명령 뒤에 질문을 입력합니다. 아래는 Codex 예시입니다. Claude Code에서는 첫 단어를 `/idea-flow`로 바꿉니다.

```text
$idea-flow 전송 실패 로그가 늘었다. 재시도 후에도 전송에 실패한 작업이 늘었는지 어떻게 확인할까?
```

재시도가 있다면 한 작업에서 실패 로그가 여러 건 발생할 수 있습니다. 같은 대화에서 다음 조건을 추가하면 **작업별 최종 결과**를 기준으로 분석 방법을 다시 검토할 수 있습니다.

> 전송에 실패하면 한 번 더 시도한다. 같은 작업의 모든 시도에는 동일한 작업 ID가 기록된다.

새 대화에서는 이전 판단과 근거, 달라진 조건을 함께 입력합니다. 스킬이 결과를 자동 저장하거나 변경 사항을 감시하지는 않습니다.

## 개별 스킬 설치

필요한 스킬의 폴더만 같은 경로에 복사합니다. 각 스킬은 독립적으로 실행됩니다.

| 용도 | 폴더 | Codex | Claude Code |
|---|---|---|---|
| 조사 질문 구체화 | `idea-grill` | `$idea-grill` | `/idea-grill` |
| 기존 기술과 대안 탐색 | `open-scout` | `$open-scout` | `/open-scout` |
| 근거와 적용 조건 검토 | `tech-review` | `$tech-review` | `/tech-review` |

앱의 자동 선택 결과는 달라질 수 있습니다. 개별 스킬을 업데이트해도 통합본에는 반영되지 않습니다.

## 외부 자료 검색

보유한 자료만으로도 검토할 수 있습니다. 추가 조사가 필요하면 앱에서 허용한 웹 검색이나 Open-Scout 수집기를 사용합니다.

**외부 검색에는 공개 가능한 용어만 사용합니다.** 스킬 지침만으로는 회사 자료, 개인정보, 인증 정보의 전송을 차단할 수 없습니다.

<details>
<summary>수집기 실행 환경과 배포 범위</summary>

`open-scout`과 `idea-flow`에는 같은 수집기가 포함됩니다. 수집기를 직접 실행할 때는 Python 3.10 이상과 실행 권한이 필요하며, 외부 조회에는 인터넷 접근 권한도 필요합니다.

각 폴더의 `src`에서 `python -B -X utf8 -m open_scout --version`으로 버전을 확인할 수 있습니다. 명령 목록은 `references/cli.md`에 있습니다.

배포본에는 Tech Review의 상세 기록용 코어와 모델 간 협업 실행기가 포함되지 않습니다.

</details>
