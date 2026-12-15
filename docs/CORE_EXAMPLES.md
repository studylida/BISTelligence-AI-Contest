# 기존 코어의 사례와 한계

아래 결과와 보호 기능은 로컬 코어에만 해당합니다. 기본 스킬은 [첫 화면](../README.md)에서 시작하세요.

## 수치가 판단을 좌우할 때 — 센서 불량 예측

[기존 센서 보고서](../examples/integrated-sensor/report.md#tr-traps)에서는 “정확도 92%이고 센서 s059가 불량 원인으로 보인다”는 주장을 공개 SECOM 데이터로 점검했습니다.

- **같은 평가 집단이라면** 정확도 92%는 전부 정상으로 예측한 93.36%보다 낮습니다. 원래 모델의 평가 행은 미확인입니다. 고객에게 제안하기 전에 같은 기간과 검사 대상에서 놓친 불량과 오경보 비용을 비교해야 합니다.
- **단일 센서 AUC 순위**에서 s059는 시간순 전반기 1위에서 후반기 112위로 내려갔습니다. 무작위로 반씩 나눈 20회에서는 가장 낮아도 10위였습니다. 이 비교만으로 공정이 바뀌었다거나 s059가 불량의 원인이라고 단정할 수 없습니다.

[센서 CSV 검사](../examples/secom-data-check/secom-check.txt)만 로컬에서 따로 실행한 기록은 약 10.8초였고 저장된 결과와 일치했습니다. 전체 아이디어 조사와 보고서 작성 시간은 포함하지 않습니다.

## 기존 코어 방식과 일반 AI를 비교한 범위와 한계

[기존 비교 기록](../examples/baseline/comparison.md)은 같은 모델에 같은 요청을 주고 센서, PDF SaaS, 매뉴얼 Q&A 세 사례를 방식별로 각 한 번씩 실행한 관찰입니다. 합계는 스킬 **178,126토큰**, 일반 AI **52,317토큰**으로 스킬이 약 **3.4배** 사용했습니다. 일반 AI가 센서의 월별 상관 변화 문제를 먼저 찾았고, 이후 스킬에 순위 안정성 검사를 추가했습니다. 이 비교로 어느 쪽의 품질이 더 높은지나 실제 비용 절감 효과를 판단할 수 없습니다.

이전 점검에서 보고서 인용 9건 중 4건의 문장이 해당 주장을 직접 뒷받침하지 못했습니다. 인용 범위를 좁히도록 지침을 수정한 뒤의 효과는 아직 재확인하지 않았습니다.

## 보안 마스킹과 비용

- 실제 인증 정보는 입력하지 마세요. 코어는 알려진 키·토큰·비밀번호 패턴을 검토 요청과 가져온 로컬 파일에서 발견하면 저장 전에 거부합니다. 공개 검색어는 치환 전후에 검사하고 등록한 보호어가 남으면 전송을 막습니다. 한글 조사가 붙은 키도 검사합니다.
- 같은 패턴이 보고서 데이터에 남아 있으면 새 보고서 생성과 기존 보고서 재출력을 차단합니다. 과거 기록과 이미 출력한 파일은 자동으로 정리되지 않습니다. 공유 전 별도로 확인하세요. 인식하지 못하는 형식, 바이너리 내부, 외부에서 받은 자료 전체와 호스트 자체 기록까지 보호하지는 못합니다.
- 보호어 목록은 기본값이 비어 있습니다. 케이스 정책의 `query_mappings`(바꿀 말)와 `sensitive_terms`(막을 말)에 등록해야 적용됩니다.
- 한계: 에이전트 자체의 웹 검색은 코어를 거치지 않습니다. 스킬은 검색 전에 `policy-check`로 검색어를 점검하도록 지시하지만 코어가 모든 외부 검색을 강제 통제할 수는 없습니다. 아이디어와 사내 자료는 지금 쓰는 에이전트의 모델에 전달되므로, 기밀 자료는 회사가 허용한 에이전트 환경에서만 쓰세요.
- 지금 쓰는 에이전트(Codex·Claude Code·Antigravity)의 모델과 로그인을 그대로 씁니다. **별도 모델 API 키가 필요 없습니다.** 에이전트의 이용 요금과 사용량 한도는 그대로 적용됩니다.
- 검토 기록은 사용자 작업 폴더의 로컬 SQLite에, 원문 사본은 같은 폴더의 파일 저장소에 저장됩니다.

## 설치와 사용

아래는 코어가 필요한 상세 검토에만 해당합니다.

> https://github.com/studylida/BISTelligence-AI-Contest 의 Skill로 이 아이디어를 코어로 상세 검토해 줘: (아이디어 한 줄)

직접 설치하려면 Git, Python 3.12 이상, [uv](https://docs.astral.sh/uv/)가 필요합니다. 아래는 Windows PowerShell 기준이며, 각 줄을 차례로 실행합니다.

```powershell
git clone https://github.com/studylida/BISTelligence-AI-Contest.git
cd BISTelligence-AI-Contest
uv sync --locked
uv run tech-review install codex --workspace "$HOME\tech-review-workspace"
```

`codex` 대신 `claude-code`나 `antigravity`를 쓸 수 있습니다. macOS·Linux에서는 `--workspace ~/tech-review-workspace`로 바꾸세요.

데이터 해석만 바로 점검할 수도 있습니다. 먼저 SECOM 예제 데이터를 받습니다(원본 데이터는 저장소에 포함하지 않습니다).

```powershell
uv run python examples/secom-data-check/download_secom.py data
```

```powershell
uv run tech-review data-check --csv data/secom.csv --target fail --time timestamp --claim "센서 데이터로 불량을 92% 정확도로 예측할 수 있고, 상관이 가장 높은 센서가 불량 원인이다" --output check.json
```

결과는 화면과 `check.json`, `check.txt`에 남습니다. 대상 열의 어느 값이 불량인지 자동으로 정하지 못하면 `--positive 불량`처럼 지정합니다.

## 검증 현황

실행 환경별 검사와 알려진 한계는 [검증 상태](STATUS.md)에 정리했습니다. [상세 구조와 설계](DETAILS.md)와 [설치 안내](INSTALLATION.md)도 참고하세요.
