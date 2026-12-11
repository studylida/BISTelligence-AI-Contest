# AI 기술검토 Skill — 최종 제품·실행 설계 및 구현 계획

기준일: 2026-12-11, Asia/Seoul · 설계 버전: 1.1 · 상태: 구현 기준 확정, 제품 구현·실사용·성능 검증 전

이 문서는 이전 `idea_feasibility_execution_spec_20261211.md`를 대체하는 구현 기준이다. 기존 문서는 실행 구조를 검토한 이력으로 보존한다. 제품명·공개 패키지명은 미확정이며, 이하 `tech-review`와 `technical_review`는 구현용 작업 이름이다. 기존 idea-checker와 별개로 개발하며 open-scout은 선택적 수집 어댑터로만 취급한다.

**주된 사용·배포 형태는 기존 에이전트에서 호출하는 AI Skill 패키지다.** `SKILL.md`, 필요한 검토 기준·보고서 양식, 근거·상태를 관리하는 Python 보조 코어를 함께 제공한다. MCP는 코어와의 연결 방식이고 CLI는 같은 코어의 보조 인터페이스다. 독립 웹서비스를 기본 제품으로 전환한 설계가 아니다.

1.1 개정에서는 Skill 중심의 사용 형태, 검토 대상인 기술 분야와 내부 구현 기능의 구분, DKM 참고 범위를 명확히 했다. 기존 도메인 계약·품질 목표·비교 평가의 범위를 축소하거나 신규 RAG 플랫폼을 추가하지 않는다.

함께 제공하는 문서:

- `technical_review_contracts_v1.schema.json`: 핵심 도메인 객체의 JSON Schema. 이 스키마의 통과는 형식 적합성만 뜻한다.
- `technical_review_contract_examples_v1.json`: 합성 계약 예제와 의도적으로 잘못된 입력. 실제 기술·제품 평가 결과가 아니다.
- `technical_review_validation_plan_20261211.md`: 다분야 출제 청사진, 비교 조건, 정량 목표와 출시·우세 주장 기준.

## 1. 제품의 약속

> **개발 착수 전, 우리 조건에 맞는 도입·수정·개발 방안과 핵심 위험을 근거로 제시하는 AI 기술검토 에이전트.**

기존 Codex·Antigravity·Claude Code에 설치한 Skill을 자연어로 호출한다. 별도 LLM API 키나 유료 검색 API 키가 기본 경로의 필수 조건이 되지 않는다. 기존 호스트의 로그인·사용권·사용량 제한은 적용된다. 클라우드 모델에 아이디어와 조건을 입력하는 것은 허용된 전제다.

핵심 성과는 세 가지다.

1. 사용자 조건이 실제 후보와 추진 방향의 선택에 반영된다.
2. 도입·설정·수정·연결·자체 개발의 경계를 다음 작업으로 이어갈 만큼 구체화한다.
3. 조건이 바뀌면 영향을 받는 판단을 갱신하고 유효한 기존 검토를 재사용한다.

근거 연결, 실제 코드 읽기, 논문 조사, 실험, 재개, 여러 호스트 지원은 이 성과를 위한 기능이다. 개별 기능의 존재나 내부 구조의 복잡성을 경쟁 우위의 증거로 사용하지 않는다. 실제 비교를 통과한 범위에서만 우세를 주장한다.

## 2. Skill이 검토할 기술 분야와 사용자

검색·RAG, 문서·비전, 시계열, 데이터 파이프라인, 업무 자동화, 음성·실시간, 인프라·운영, 신규 SaaS 기능은 **이 Skill이 검토할 아이디어·과제의 분야이자 품질 평가의 범위**다. 이 여덟 분야의 업무 시스템이나 모델 엔진을 제품 안에 각각 구현한다는 뜻이 아니다. 첫 정식 완료에서는 여러 분야의 기술 도입 판단에 공통 검토 절차를 적용하고 그 품질을 확인한다. 특정 데모 과제나 고정된 추천 목록으로 제품을 제한하지 않는다. 분야별 평가 기준은 달라도 요구조건·후보·조합·근거·권고의 계약은 공유한다.

예를 들어 사용자가 “사내 문서 검색을 만들고 싶다”고 입력하면 RAG 후보·구현·운영 사례를 조사하고 요구조건에 맞는 도입·수정·개발 범위와 검증할 위험을 제시한다. 그 결과물은 기술 검토와 실행 가능한 다음 행동이며, 이 Skill 자체가 사내 문서 검색 서비스를 완성하는 것은 아니다. 제품 내부에서 수집 근거를 다시 찾는 기능은 별도 책임으로 14절에서 다룬다.

검토 수행자는 개발자, 기술 리드, 기술 검토를 수행하는 기획자다. 결과 독자는 수행자와 의사결정자다. 자연어 호출 경험과 비개발자용 요약을 각각 검증한다. 비개발자도 직접 설치·수행하기 쉬운지는 별도의 첫 사용 시험으로 확인한다.

시장·고객·조직 정보는 결정에 필요한 요구조건이나 가정으로 다룬다. 공개 자료만으로 실제 고객의 구매 의사, 모든 법적 쟁점, 사업 성공을 확정하지 않는다. 고객 검증이 먼저라면 그 검증을 전체 권고와 다음 행동에 포함한다.

상시 경쟁 모니터링, 조직 전체 지식관리, 범용 자동화 플랫폼, 운영 배포 대행은 이번 제품의 독립된 목표로 추가하지 않는다. 기술 검토에 필요한 기록·실험·업무 인계는 완성한다.

## 3. 사용자 경험

사용자가 조작하는 개념은 검토 시작, 결과 확인, 조건 변경, 이어가기 네 가지다. 내부 스키마·상태 코드를 사용자에게 입력하게 하지 않는다.

| 순서 | 제품 행동 | 사용자에게 보이는 결과 |
|---|---|---|
| 1 | 아이디어·목적·알고 있는 제약을 수집 | 해석한 목적과 중요한 가정 |
| 2 | 결정에 영향을 주는 미정 조건을 구분 | 필요한 질문 또는 조건별 진행 방안 |
| 3 | 요구별 검증 질문과 대안을 구성 | 현재 어떤 선택을 확인 중인지 |
| 4 | 원문·코드·운영 사례·논문을 필요에 따라 확인 | 선택을 바꿀 근거와 확인된 제한 |
| 5 | 기능별 선택과 전체 조합을 검토 | 도입·수정·개발 경계와 통합 부담 |
| 6 | 결정적인 불확실성에만 실험 수행 | 실제 관측, 미실행 사유, 다음 검증 |
| 7 | 반대 근거·조건 누락·과도한 보류 검토 | 전체 권고와 실행 가능한 다음 행동 |
| 8 | 동일 판단 자료로 요약·부록 생성 | 결정 요약, 기술 부록, 근거·실험 열람 |
| 9 | 새 조건이나 새 세션에서 재개 | 바뀐 판단, 유지한 판단, 각각의 이유 |

한 줄 입력은 검토의 시작이다. 중요한 조건이 없을 때 이를 알아낸 것으로 가장하지 않는다. 질문은 다음을 모두 만족할 때 한다: 답이 선택을 바꾸고, 현재 허용 자료로 알기 어렵고, 명시한 가정·조건별 분기로 진행하는 것보다 질문이 유용하다. 질문을 한 번에 기본 최대 3개로 묶되 개수를 채우지 않는다. 답을 기다리는 동안 독립적인 조사는 계속할 수 있다.

## 4. 두 수준의 판단

### 4.1 전체 추진 권고

| 값 | 표시 | 필요한 내용 |
|---|---|---|
| `proceed` | 착수 | 정해진 범위의 다음 행동을 진행할 근거. 알려진 필수 위반·진행을 막는 미확인이 없어야 함 |
| `proceed_with_conditions` | 조건부 착수 | 지금 허용되는 행동, 조건 확인 전 막을 행동, 통과 기준, 미달 시 대안 |
| `validate_first` | 선행 검증 | 구현 경로를 고정하기 전 확인할 질문, 실행 가능한 검증, 결과별 다음 선택 |
| `revise_requirements` | 요구조건 재정의 | 충돌·부담을 만드는 조건, 변경 제안과 효과. 사용자 조건을 자동 변경하지 않음 |
| `defer` | 보류 | 시점·자원·접근·조직 결정 때문에 기다리는 이유와 재검토 사건 |
| `stop` | 중단 | 현재 조건과 검토 범위에서 추진하지 않을 확인된 이유, 대안·현상 유지 비교, 재검토 가능 조건 |

검색 실패만으로 `stop`이나 `build`를 선택하지 않는다. 전체 조사가 끝나지 않았으면 권고를 억지로 확정하지 않고 draft 부분 결과를 제공한다. 보류·중단도 근거와 다음 판단이 충분하면 정상적인 검토 완료다.

### 4.2 기능별 확보 전략

| 값 | 표시 | 구분 기준 |
|---|---|---|
| `existing` | 기존 자산 활용 | 이미 보유·이용 중임이 확인된 특정 자산을 과제에 재사용 |
| `adopt` | 도입 | 제공된 기능·설정·공개 인터페이스로 사용. 설치·연결·운영 작업은 따로 기록 |
| `adapt` | 수정·확장 | 기존 기능·동작·확장점에 구체적 변경이 필요. 변경 지점과 검증 방법 필수 |
| `build` | 자체 개발 | 해당 기능의 구현 책임을 직접 보유. 대안 검토, 구현 경계, 유지 부담, 완료 기준 필수 |
| `no_change` | 추가 작업 없음 | 해당 기능의 신규 확보·구현이 불필요. 기존 방식 유지·기능 제외·절차 변경 등의 이유 |

전략은 명시한 기능 단위(Capability)의 책임을 기준으로 분류한다. 공개 API를 연결하는 코드가 있다는 이유만으로 모두 adapt로 분류하지 않는다. 빠진 기능을 새 모듈로 구현하면 별도 Capability에 build/adapt를 부여한다. 전체 판정 하나에 Adopt/Adapt/Build를 강제로 붙이지 않는다.

### 4.3 전체 조합 검사

개별 후보가 적합해도 조합 전체가 적합한 것은 아니다. SolutionPlan은 기능별 선택, 인터페이스, 통합 작업, 공유 비용, 조합 제약을 포함한다. 배포 방식, 권한 전파, 종단 지연, 장애 복구, 총비용은 필요한 경우 조합 수준에서 평가한다. 조합을 실행하지 않았다면 개별 성능을 합쳐 검증 완료로 표시하지 않는다.

## 5. 요구조건과 충족 평가

요구조건의 강도와 값의 확정 여부를 분리한다.

| 필드 | 값·의미 |
|---|---|
| `strength` | hard / preference / undetermined |
| `value_status` | confirmed / assumed / missing |
| `origin` | user_statement / supplied_document / host_assumption |
| `confirmation` | explicit / needs_confirmation |
| `scope` | case / capability / solution / interface, 관련 ID |
| `predicate` | 관측 가능한 충족 기준. 필요한 값·단위·조건 포함 |
| `decision_impact` | blocking / decisive / bounded |
| `impact_reason` | 어떤 선택이나 행동을 바꿀 수 있는지 |

필수 성능인데 수치가 미정인 상태를 표현할 수 있어야 한다. 호스트가 제안한 조건을 사용자 확정 조건으로 승격하지 않는다.

RequirementAssessment는 특정 요구와 후보/조합을 연결하고 `pass / fail / unknown / not_applicable`을 기록한다. pass/fail은 근거·적용 조건을, not_applicable은 이유를 요구한다. 정성적 선호를 명시한 허용 범위 없이 필수 조건과 평균내지 않는다. 단일 종합 점수로 필수 위반을 상쇄하지 않는다.

코어는 등록된 조건과 평가의 누락·참조·상태 모순을 검사한다. 자연어 조건 추출, 근거의 의미, 중요도 판단이 정확한지는 별도의 검토와 평가 대상이다.

## 6. 조사 계획과 종료 기준

각 PlanTask에는 결정 질문, 영향을 받는 요구, 결과에 따라 바뀔 선택, 필요한 근거, 완료 기준, 의존 작업, 상태가 있다. 코드·현장·이론은 자료 종류이며 매 과제에서 의무적으로 채울 단계가 아니다.

대안에는 오픈소스, 상용 서비스, 기존 자산, 자체 개발, 현상 유지 또는 절차 변경을 적용 가능한 범위에서 포함한다. 검색 범위·실패와 배제 이유를 기록한다. 후보 개수에 고정 정답을 두지 않는다.

검토 준비 상태를 ready로 만들기 위한 조건:

1. 목적·범위·다음 행동의 범위와 확정/가정/미정 조건이 있다.
2. 중요한 대안과 기존 방식이 검토되었고 탐색 한계가 공개되어 있다.
3. 결정을 좌우한 주장에 근거·적용 범위·반대 근거 검토가 연결된다.
4. 필수 조건의 위반·미확인이 다음 행동에 반영된다.
5. 기능별 선택과 조합 부담이 정리된다.
6. 다음 행동, 통과 기준, 기준 미달 시 다음 선택이 있다.
7. 동일 판단 snapshot으로 요약과 부록을 생성할 수 있다.

현재 선택을 바꾸지 않는 bounded 불확실성은 공개하고 진행할 수 있다. 결정적인 미확인은 검증 과제로 전환한다. 자료 수, 에이전트 수, 보고서 길이는 종료 기준이 아니다.

기본 작업 예산은 30분의 soft wall-clock, 검색 요청 40회, 원문 취득 160회, 실험 4회, 동시 원문 취득 4개·실험 1개로 시작한다. 이는 초기 자원 상한이며 채워야 할 할당량이나 완료 시간 약속이 아니다. 자료원별 더 엄격한 제한이 우선한다. soft 한도 도달 시 진행 중 작업을 안전하게 정리하고 partial 결과와 남은 질문을 제공한다. 사용자가 예산을 지정하면 그 값을 적용한다. 제한에 도달했다고 완료를 선언하지 않는다. 최적화 수치는 개발셋에서 조정하며 최종 평가 전 동결한다.

### 6.1 자료별 검토 기준

| 검토 축 | 확인할 내용 | 판단에 연결할 결과 |
|---|---|---|
| 실제 구현 | 사용 API·구현 경로·설정·확장 지점, 고정 버전의 코드, 테스트 존재/관련성/실행 여부 구분 | 요구 기능의 실제 지원 범위, 수정할 위치, 통합 작업, 추가 시험 |
| 유지보수·운영 | 릴리스와 변경 내용, 관련 이슈의 환경·대상 버전·재현·수정 근거, 운영·장애 경험 | 우리 환경에 적용되는 위험과 해결 상태. 마지막 커밋·이슈 개수만으로 판정하지 않음 |
| 사용 조건·공급망 | 해당 버전의 라이선스·사용 조건, 배포/내부 사용 방식, 필요한 의존 패키지·모델·데이터 조건, 관련 공개 보안 공지 | 확인한 조건·사용 방식과 충돌, 검토가 필요한 항목. 라이선스 파일 하나로 전체 상용화를 확정하지 않음 |
| 이론·성능 근거 | 논문 원문, 데이터·비교 기준·측정 조건, 공식 구현의 실제 연결, 재현 가능 자원 | 기법의 적용 조건과 사용자 문제에 대한 미확인. 인용 수는 시점 있는 보조 정보로만 사용 |
| 상용 서비스 | 공식 기능·요금제·배포·데이터 처리·확장·운영 제한, 확인 가능한 시험 경로 | 구매·도입 대안의 적합성 및 통합·종속 부담. 공개 코드 부재를 자동 결격으로 처리하지 않음 |
| 사용자·조직 맥락 | 데이터·평가 정답·운영 인력·기존 자산·예산·구매 의사에 대한 실제 자료 | 기술 선택 전에 해결할 가정, 요구 수정, 기존 자산 활용 또는 선행 고객 검증 |

모든 후보에 모든 축을 강제하지 않는다. 각 요구의 선택을 바꾸는 축을 활성화하고 생략 이유를 PlanTask에 남긴다. 논문 검토는 새로운 기법·성능 주장의 타당성 또는 이론적 불확실성이 결정에 중요할 때 활성화한다. 관련 논문이 없다는 이유만으로 일반 업무 자동화를 부적합으로 판정하지 않는다.

기능별 평가와 조합 평가에 같은 요구·버전 식별을 사용한다. 비교표에는 선택 이유뿐 아니라 배제 이유, 미확인과 조건 변경 시 선택이 뒤집히는 지점을 기록한다. 후보의 홍보 문구, 테스트 존재, 이슈 종료 표식은 각각 실제 동작·테스트 통과·문제 해결과 구분한다.

## 7. 실행 구조와 책임

사용자는 Skill을 설치하고 기존 에이전트에서 검토를 요청한다. 에이전트는 필요한 경우 보조 코어를 호출한다. Skill은 지침만 담아야 하는 형식이 아니며 실행 스크립트·참고자료·양식을 포함할 수 있다. 보조 코드의 포함과 독립 웹서비스 운영은 구분한다. [S21]

```mermaid
flowchart TD
    U["사용자 조건·변경"] --> H["기존 호스트 에이전트"]
    H <--> T["Skill 지침·MCP 도구"]
    T <--> C["공통 코어"]
    C <--> D["조건·근거·판단 저장"]
    C --> S["공개 자료 취득"]
    C --> X["격리 실험 실행"]
    S --> D
    X --> D
    D --> R["고정 판단의 요약·부록"]
    R --> H
```

| 구성 | 담당 | 맡기지 않는 책임 |
|---|---|---|
| 호스트 | 요구 해석, 자료 의미 해석, 조사 계획, 선택·반례 검토 | 실행하지 않은 관측을 생성하는 권한 |
| 공통 코어 | 저장·참조·명시 정책·작업·snapshot·실행 관측 관리 | 직접 LLM 호출, 호스트 로그인 토큰 추출, 의미 진실성 보증 |
| Skill | 절차, 도구 사용, 판단 원칙, 결과 제공 | 지침만으로 모든 동작의 강제 통제 |
| MCP·CLI | 같은 application service의 두 인터페이스 | 별도 판정 로직 복제 |
| 호스트별 설치 묶음 | Skill·MCP 설정·선택적 hook 배포 | 모든 호스트의 기능이 같다는 가정 |
| 수집기·실험기 | 실제 취득·실행 및 원본 관측 | 추천·의미 판단을 성공 상태로 대체 |

Skill에서 보조 코어를 연결하는 기본 경로는 로컬 stdio MCP다. 이 프로세스는 호스트가 필요한 실행 환경에서 시작하며 상시 운영하는 웹서비스를 요구하지 않는다. 코어에서 호스트의 검색·추론을 역호출한다고 가정하지 않는다. `work_next`가 필요한 호스트 작업을 반환하고 호스트가 수행한다. sampling, 하위 에이전트, hook은 공통 필수 기능이 아니다.

독립 CLI는 동일 코어의 진단·작업·내보내기를 제공한다. 기본 배포에 상시 웹 서비스나 별도 모델 계정을 추가하지 않는다. 원격 호스트는 해당 실행 환경에 코어가 설치되었을 때만 그 범위에서 지원하며 사용자 PC의 DB에 자동 접근한다고 가정하지 않는다.

## 8. 기술 선택

| 항목 | 기본 선택 | 이유·검증 사항 |
|---|---|---|
| 언어·런타임 | Python 3.12 기준 | 자료 처리·실험 코드와 통합. 지원하는 추가 minor 버전은 CI 통과 후 명시 |
| 패키지 | pyproject + uv.lock + wheel | 재현 가능한 의존성, 격리 설치. 공용 등록은 필수 아님 |
| 모델·스키마 | Pydantic 2, JSON Schema 2020-12 | strict 입력과 공개 데이터 계약. 외부 입력의 알 수 없는 필드는 기본 거절 |
| MCP | 공식 Python SDK 2.x, 검증한 patch 고정 | 현재 공식 안정 계열. transport·구형 클라이언트 호환은 SDK 사용, 실제 호스트 검증 필요 |
| CLI | Typer, application service 재사용 | 명령별 타입·오류 일관성 |
| 저장 | stdlib sqlite3 + 파일 blob 저장 | 로컬 사용과 revision·관계·transaction. 외부 DB 서비스 불필요 |
| 네트워크 | 독립 FetchTransport 인터페이스, 지원 HTTP 클라이언트 | DNS/redirect 검사가 가능한 경로만 공개 fetch에 사용 |
| 원문 처리 | HTML·텍스트·PDF·코드별 extractor 어댑터 | 내용 범위·위치·추출 실패 보존. 라이브러리는 정확도 fixture로 선정·고정 |
| 출력 | 동일 snapshot의 Markdown·정적 HTML·JSON | 요약/부록 일치, 브라우저와 편집기로 검토 가능 |
| 실험 | OCI container driver, 처음은 Docker CLI | 진단을 통과한 환경만 사용. 설치·실행 불가이면 waiting_resource |
| 검증 | pytest + jsonschema, OS별 통합 시험 | 정책·상태·복구·실제 사용자 결과 중심 |

SDK 2.x는 공식 문서에서 Python 3.11 이상을 요구하므로 3.12 기준과 맞는다. 1.x FastMCP 예제를 2.x import로 가정하지 않는다. patch 번호·라이브러리 라이선스·전이 의존성은 최초 lock 생성 시 확인한다. 미확인 최신 버전을 설계 문서에 임의로 고정하지 않는다. 이 작업은 구현 선택 검증이며 사용자에게 넘길 추가 기획 질문이 아니다. [S1][S2][S3]

## 9. 데이터 객체

| 객체 | 핵심 내용 |
|---|---|
| Case | 목적, 원 입력, workspace, 현재 input_revision, 상태·정책 |
| Requirement·Assumption | 요구 강도, 확정 여부, 가정, 확인 방법·영향 |
| Capability | 기능 경계, 입력·출력·의존 기능·관련 요구 |
| CandidateVersion | 제품·기법·자산의 식별과 버전, 범위, 확인 시점 |
| PlanTask | 결정 질문·근거 필요·종료 조건·의존·작업 상태 |
| Discovery | 확인 전 후보·URL·제공자·탐색 한계 |
| SourceReceipt | 실제 취득·가져오기 경로, 원문 식별·범위·버전·가용성 |
| Claim | 사실·추론·추정·미확인과 근거·적용 조건·해석 검토 |
| RequirementAssessment | 요구와 후보/조합의 충족 평가·이유·근거 |
| SolutionPlan | 기능별 확보 전략, 인터페이스, 통합 작업, 조합 제약 |
| ExperimentSpec | 측정할 주장, 데이터·정답·비교·환경·사전 기준 |
| ExperimentRun | 실제 attempt, 입력·환경·로그·수치·실행 및 기준 충족 상태 |
| Decision | 전체 권고·범위·선택 조합·허용 행동·검증 조건·재검토 조건 |
| Review | 검토 대상 버전, 의미·반례·누락·조건 변경 검토와 해결 상태 |
| ReportSnapshot | 고정된 조건·결정·검토·근거 버전과 렌더러·파일 식별 |

가져온 자료와 관측은 출처 유형을 보존한다. 출처 유형 값은 `core_observed / imported_host_record / user_supplied / model_assertion`이다. 호스트 제출 API는 core_observed SourceReceipt나 직접 실행 관측을 작성하는 권한이 없다. URL을 적은 것만으로 읽은 근거로 승격하지 않는다.

## 10. 상태와 revision

| 축 | 값 |
|---|---|
| phase | intake / planning / research / analysis / review / exported |
| run_status | active / waiting_host / waiting_input / waiting_resource / paused / partial / failed / completed / cancelled |
| preparation_status | draft / review_required / ready / stale |
| recommendation_type | 4절의 여섯 값 |
| claim evidence_status | supported / contradicted / unresolved / stale |

`completed + ready + defer`는 정상이다. export 성공이 ready를 만들지 않는다. ready는 선언된 범위의 제출 계약·검토 충족을 뜻하고 모든 판단의 참을 보증하지 않는다.

revision은 다음 세 가지로 나눈다.

- `input_revision`: 사용자 목적·요구·가정·적용 제약·정책 변경. decision, review, export 때문에 증가하지 않는다.
- `event_seq`: case에 기록한 모든 사건의 단조 증가 순번. 병렬 취득·실행 관측은 현재 input revision이 달라도 유실 없이 append한다.
- `entity_revision`: plan·claim·assessment·solution·decision 등 검토 대상의 실질적 내용 버전. 내용 변경은 이전 버전을 덮지 않고 새 버전과 대체 관계를 기록한다.

읽기 객체의 파생 상태는 내용 버전과 분리한다. PlanTask의 state/result_refs, Claim·RequirementAssessment의 interpretation_review, SolutionPlan의 assessment_refs, ExperimentSpec의 resource_status/resource_reason/design_review_refs, Decision의 preparation_status/review_refs는 서버 ledger에서 계산하는 읽기 projection이다. 이 필드의 갱신만으로 entity_revision을 올리지 않는다. 해당 읽기 객체는 projection_event_seq를 함께 반환한다. 실제 작업·검토·평가·자원 관측은 별도 사건으로 보존한다. 호스트가 이 파생 필드를 직접 써서 ready·검토 완료로 승격할 수 없다.

따라서 Decision v1 검토를 승인해 ready로 표시해도 검토 대상은 v1이다. SolutionPlan v1을 평가한 Assessment를 역참조 목록에 붙여도 조합의 내용 버전은 v1이다. 권고·근거 연결·조합의 실질적 내용을 바꾸면 새 버전이며 이전 승인은 새 내용에 자동 적용되지 않는다. 읽기 projection은 조회 시점 또는 지정한 event cutoff 기준이며, ReportSnapshot은 내용 버전·검토 참조·당시 상태를 함께 고정한다. 과거 보고서를 다시 렌더링할 때 현재 projection을 읽어 섞지 않는다.

EntityRef는 id와 entity_revision을 가진다. Decision.basis는 input_revision, captured_event_seq, 의존 객체의 고정 버전을 가진다. 관측의 origin_input_revision을 보존하고 오래된 입력에서 얻은 자료를 현재 결론에 자동 적용하지 않는다.

입력 변경은 명시된 관계를 따라 적용 판단을 stale로 표시하고, 호스트에 전체 요구·SolutionPlan 요약의 영향 검토를 요청한다. 등록되지 않은 관계가 누락됐을 수 있기 때문이다. 새 자료·주장·대상 버전처럼 결정을 바꿀 사건만 pending review를 만든다. 진행로그, decision 자신의 commit, review·render 로그가 자기 결론을 계속 stale로 만들지 않게 한다.

변경되지 않은 원문 관측은 보존하고 적용성을 재검토한다. 자연어 표현의 의미가 같다는 것을 코어가 자동 확정했다고 표시하지 않는다. 무관한 이름 변경과 의미가 바뀐 요구 변경은 별도 평가한다.

## 11. 저장·동시성·복구

기본 저장은 OS 사용자 app-data 아래 workspace별 디렉터리다. 프로젝트 저장소에는 설정·workspace 식별만 둘 수 있고 조사 원문·DB는 자동 커밋하지 않는다. `TECH_REVIEW_DATA_DIR`로 명시적으로 위치를 바꿀 수 있다. 활성 DB를 네트워크·동기화 드라이브에서 여러 컴퓨터가 동시에 쓰는 배포는 지원 범위에 넣지 않는다. SQLite WAL은 같은 호스트의 읽기/쓰기에 쓰며 writer transaction은 짧게 유지한다. [S4]

규칙:

1. `foreign_keys=ON`, 기본 busy timeout 5초. 바쁘면 retryable `storage_busy`를 반환한다.
2. 호스트의 의미 수정은 expected_input_revision 및 수정 객체의 expected_entity_revision을 검사한다. 서버가 실제 취득·실행한 관측 append는 이 전역 입력 버전 일치 검사의 예외이며 origin_input_revision과 멱등성을 보존한다. 마지막 쓰기 우선으로 의미 내용을 덮어쓰지 않는다.
3. 멱등 키는 case_id + operation + idempotency_key 범위다. 정규화한 payload가 같으면 기존 결과/job, 다르면 idempotency_conflict다.
4. 네트워크·실험 전에 job을 예약하고 transaction을 닫는다. LLM 검토나 외부 작업 동안 DB lock을 유지하지 않는다.
5. blob은 임시 파일에 쓰고 hash 확인·atomic rename 후 DB가 참조한다. 실패한 미참조 blob은 정리할 수 있지만 없는 파일을 성공 자료로 참조하지 않는다.
6. 최종화 transaction에서 input_revision, 의존 객체 버전, 미처리 관련 관측을 다시 확인하고 ReportSnapshot을 고정한다.
7. 새 근거·조건은 새 보고서로 발행한다. 과거 보고서를 조용히 덮지 않는다.
8. migration은 일관된 backup 후 수행한다. 더 최신 DB를 구형 코어로 수정하지 않는다. 실행 중 DB 파일 하나만 복사하는 backup을 사용하지 않는다.

case에 연결된 근거·실험·보고서는 사용자가 삭제할 때까지 보존한다. 참조되지 않는 취득 cache는 기본 30일 후 정리할 수 있다. 보존 기간과 근거의 최신성은 별개다. 정리 전에 아직 snapshot이 참조하는 blob인지 확인한다. workspace 간 내부 자료·미공개 아이디어 cache를 자동 공유하지 않는다. 공유는 명시적인 export/import bundle로 하며 포함되는 원문·민감정보 범위를 표시한다.

## 12. API·도구 계약

MCP 이름은 `tr_` 접두어와 snake_case를 사용한다. CLI는 같은 application service에 명령을 매핑한다. 아래 목록은 전송 도구 기준이며 내부 모듈 수나 사용자 기능 메뉴가 아니다.

| 도구 | 입력·동작 | 주요 결과·검사 |
|---|---|---|
| `tr_runtime` | 현재 호스트·코어·저장·수집·실험 능력 진단 | capability별 available/unavailable/unverified/degraded와 관측 수준 |
| `tr_case_create` | 아이디어·목적·초기 조건·정책 | case_id, input_revision, 초기 상태 |
| `tr_case_get` | case_id, 필요한 섹션·cursor | 고정 읽기 범위, 조건·판정·미완료·변경 목록 |
| `tr_case_update` | 목적·Requirement·Assumption·제약·정책의 명시 add/replace/remove, expected revision | 새 입력 버전, 영향 검토 task, 충돌 정보 |
| `tr_plan_submit` | 작업·후보 탐색 계획·의존·종료 기준 | 구조·순환 의존 검사, 작업 상태 |
| `tr_work_next` | case_id, 현재 snapshot | 실행 가능한 작업 또는 host_search/interpret/review/ask_user 요청 |
| `tr_search` | 일반화한 query, 자료 종류·provider·task | 공개 자료 탐색 결과 또는 호스트 검색 필요 요청, 접근 상태 |
| `tr_source_acquire` | URL 또는 명시적 import 본문/파일·출처 선언 | receipt 또는 job_id. import를 core 직접 취득으로 승격하지 않음 |
| `tr_source_read` | receipt/log ID, offset·limit·cursor | 실제 원문·위치·잘림, read-only |
| `tr_analysis_submit` | Capability·후보·Discovery·Claim·Assessment·SolutionPlan의 typed batch | 원자적 참조·revision 검사. 서버 관측·파생 상태 필드 거절 |
| `tr_experiment_prepare` | ExperimentSpec·실행 artifact·정책 | spec_id, resource readiness, 실제 실행 전 검사 결과 |
| `tr_experiment_start` | spec revision, idempotency_key, 선택적 retry_of | 예약된 job_id, 실행 불가 이유. 결과 관측은 runner만 작성 |
| `tr_job_get` | job_id | 실행·취소 요청·관측·기준 충족 상태 |
| `tr_job_cancel` | job_id | 취소 요청 접수와 실제 정지 상태를 구분 |
| `tr_decision_submit` | Decision 초안, 고정 basis | 권고별 필수 필드·등록 조건 충돌·미검토 자료 검사 |
| `tr_review_submit` | Decision·Claim·Assessment·SolutionPlan·ExperimentSpec의 대상 버전·검토 결과, 변경 검토의 대상 input_revision | 해결·재작업 목록, ready로 진행 가능한 상태 |
| `tr_report_export` | decision revision, snapshot, 형식 | 동일 snapshot의 요약·부록·JSON, 부분/오래된 상태 표시 |
| `tr_case_resume` | case_id | 현재 조건·중요 변경·pending review·job·원문 포인터의 인계 묶음 |

공통 request에는 contract_version, request_id, case_id(해당 시), mutation의 idempotency_key와 기대 revision이 있다. 객체별 JSON Schema는 구현에서 Pydantic strict 모델로 매핑하고 첨부 schema와 호환성을 검사한다. API별 입력 권한과 도메인 규칙은 이 문서가 규정한다. 읽기 객체 schema의 통과가 쓰기 권한을 부여하지 않는다.

experiment_design 검토는 정확한 ExperimentSpec 버전을, change_impact 검토는 변경 후 input_revision과 검토한 Decision/SolutionPlan 버전을 참조한다. Task 상태·결과는 작업 완료 사건으로, resource readiness는 runtime/prepare 관측으로 갱신한다. 의미 내용 제출과 파생 상태 승격을 같은 쓰기 권한으로 처리하지 않는다.

공통 response는 contract_version, request_id, status(`ok / accepted / partial / error`), typed data, warnings, error, 관련 input_revision/event_seq다. 호스트 추론·질문·자원이 필요하면 data.next_action에 `host_search / interpret / review / ask_user / provide_resource / wait_job`을 제공한다. 오류에는 code, field_paths, retryable, retry_after_ms, suggested_action이 있다.

대표 오류는 invalid_input, revision_conflict, idempotency_conflict, missing_reference, invalid_anchor, version_mismatch, stale_basis, unresolved_material_evidence, no_results, access_denied, rate_limited, timeout, unsupported_format, truncated, parse_failed, policy_blocked, capability_unavailable, storage_busy, unsupported_schema다. `no_results`와 취득 실패를 분리한다.

UTF-8 JSON, timezone 있는 UTC 시각, NaN/Infinity 금지, 측정 단위 필수를 적용한다. 금액·정밀 소수는 명시 decimal 문자열을 사용한다. null·누락·삭제를 구분한다. 본문·로그를 한 번에 무제한 전달하지 않고 위치·cursor로 읽는다. MCP structuredContent와 text 표현은 같은 결과 객체에서 생성하며 로그는 stderr에 쓴다.

## 13. API 키 없는 자료 탐색

| 능력 상태 | 경로 | 표시할 제한 |
|---|---|---|
| host_and_public | 호스트 검색 + 공개 자료원 + 원문 읽기 | 실제 provider·범위·실패 |
| public_catalogs | 공개 저장소·논문 자료원 + 직접 URL | 일반 웹·커뮤니티 발견 범위 제한 |
| supplied_sources | 사용자 URL·파일·기존 case 근거 | 제공 자료 밖 대안 탐색 제한 |
| unavailable | 취득 가능한 경로 없음 | 분석·조사 대기 또는 기존 자료에 한정한 부분 결과 |

초기 기본 어댑터는 GitHub 공개 저장소·이슈·릴리스·고정 commit 파일, 공식 문서 URL, arXiv 검색·메타데이터, Crossref 메타데이터다. 논문 전체를 읽은 것과 메타데이터만 본 것을 구분한다. 커뮤니티·상용 제품 발견은 사용 가능한 호스트 웹 검색과 공개 원문으로 보완한다. 일반 검색엔진 HTML 무인 수집을 유일한 기본 의존성으로 삼지 않는다. [S5][S6][S7][S8]

GitHub의 전역 코드 검색은 인증이 필요하므로 기본 keyless 경로에 넣지 않는다. 먼저 후보 저장소를 찾고 허용된 공개 파일·고정 버전 자료를 취득한다. 비인증 API의 낮은 한도와 검색의 별도 한도를 기록하고 실제 응답의 제한 헤더·재시도 시간을 따른다. 한도 회피를 위한 계정·IP 전환은 하지 않는다. [S5][S6]

호스트 검색 능력은 core_probe / host_declared / observed_host_result / configured 중 확인 수준을 기록한다. 코어는 호스트가 선언한 검색 능력을 직접 시험한 것으로 표시하지 않는다. 호스트 검색 결과는 Discovery 또는 imported_host_record로 등록한다. 코어가 중요한 원문을 직접 다시 읽을 수 있으면 새 receipt를 만들고, 읽을 수 없으면 import 경로와 한계를 보존한다.

범용 검색 불가 상태에서 충분한 대안 탐색이 끝났다고 표시하지 않는다. 적합한 경로가 없더라도 keyless 기본 조건을 몰래 유료 API로 바꾸지 않는다. 선택적 인증 어댑터는 명시 설정에서만 사용하며 기본 품질 시험과 분리한다.

## 14. 근거 취득·해석·최신성

SourceReceipt는 취득 시각, 요청·최종 URL, raw/normalized hash, 추출기 버전, 본문 범위, 상태·잘림, 대상 버전, provenance를 포함한다. hash는 자료 식별용이며 진실성의 증명이 아니다.

Claim은 실제 구절·표·그림·코드 위치 또는 실험 관측을 참조한다. 코어는 자료와 위치의 존재·범위를 검사한다. 해당 구절이 주장을 뒷받침하는지, 다른 버전이나 조건의 결과를 잘못 적용했는지는 해석 검토의 대상이다. 핵심 주장에는 반대 근거·충돌·재인용 출처의 독립성을 검토한다.

코드는 commit SHA와 파일·위치, 문서는 취득 내용과 제공자가 밝힌 버전·날짜를 고정한다. 취득일이 최근이어도 내용의 적용 버전이 오래되었을 수 있다. 가격·요금제·최근 유지 상태·현행 API처럼 변동 가능한 핵심 주장은 최종화 전 정책에 따른 새 확인 또는 재사용 근거가 필요하다. 고정 commit·동일 PDF는 동일성이 유지되면 재사용할 수 있다. 재조회 실패 시 최신이라고 표시하지 않는다.

과거 source receipt의 내용은 수정하지 않는다. 새 취득물·새 해석은 새 버전으로 연결한다. 사용자가 URL이나 요약만 입력한 경우 실제 원문이 없는 한 source content를 읽은 상태로 만들지 않는다.

### 14.1 수집 근거의 재조회와 DKM 참고 범위

제품에는 수집한 근거에서 필요한 구간을 다시 찾아 호스트에 제공하는 기능이 필요하다. 기본 경로는 기존 근거 ID·요구/후보/주장 연결·메타데이터·텍스트 탐색과 범위 읽기를 사용한다. 벡터 DB·별도 임베딩 API·독립 생성 모델을 기본 필수 의존성으로 추가하지 않는다. 내부 의미 검색이 필요하다는 평가는 자료 규모만으로 결정하지 않고, 필요한 근거를 놓치는 사례·문맥 구성·지연·설치 부담을 함께 비교해 판단한다. 이미 보유한 근거의 재조회는 새 외부 자료 탐색과도 구분한다.

2026-12-11에 DKM(`studylida/domain-knowledge-management`)의 `main` 코드에서 아래 구성을 확인했다. 이는 코드 열람에 따른 설계 참고이며 이 제품으로의 이식·실행 또는 검색 품질 검증 결과가 아니다.

| DKM에서 확인한 구성 | 이번 Skill에 적용할 판단 |
|---|---|
| `rag/context.py`: 원문 판본·구간 ID, 필수 문맥 구간, 중복 방지와 직렬화 길이를 고려한 `select_context` | 제품의 원문 식별·범위 읽기에 참고한다. 성능 수치와 실험 조건, 지원 기능과 적용 버전처럼 함께 읽어야 하는 구간을 분리해 해석하지 않도록 한다. [S22] |
| `rag/ranking.py`: 키워드·벡터 순위 결합과 선택적 재순위화 실패의 명시적 처리 | 내부 검색 확장을 실제로 채택할 때 비교할 후보 설계다. 현재 필수 임베딩·재순위화 모델을 확정하는 근거로 삼지 않는다. [S23] |
| `evidence/calculation.py`: 계산 종류·조건·원문 매핑 검사, 실제 레코드 기반 집계와 사용/제외 기록 | 비용·성능·성공률처럼 결론에 영향을 주는 계산은 확인한 입력과 재현 가능한 계산으로 연결한다. 검색된 일부 문장의 수치를 전체 집계로 간주하지 않는다. [S24] |

DKM의 서비스 전체·인증·위키·DB 배포를 이 Skill의 필수 구성으로 가져오지 않는다. 참고한 원칙과 실제로 재사용할 코드는 구분하며, 코드 재사용 여부는 의존성·입출력 계약·사용 조건을 확인한 뒤 정한다. 해당 기능이 없는 상태를 감추거나, 근거 재조회만으로 사실의 정확성·자료의 완전성을 보장하지 않는다.

## 15. 실험과 job 생명주기

ExperimentSpec에는 대상 주장·요구, 후보의 고정 버전, 데이터·정답 식별, 비교 기준, 분할·반복·seed 또는 비결정성 설명, 환경, 측정법, 사전 통과 기준, 실행 artifact가 있다. 해당 없는 항목도 이유를 적는다. 모델이 만든 정답이나 테스트를 자동으로 타당한 기준으로 취급하지 않는다.

비교 대상의 데이터·자원·workload가 다르면 comparable=false와 이유를 남긴다. 실제 실행 가능, 실행 종료, 목표 충족을 분리한다. 원 측정값과 집계 방식·단위를 보존한다. 외부 실행 로그를 import하면 imported 상태를 유지한다.

job 상태는 queued / running / completed / failed / cancelled / interrupted / outcome_unknown이다. 취소 요청 접수는 cancelled와 다르다. criteria_outcome은 pass / fail / inconclusive / not_evaluated로 별도 관리한다.

- MCP: 살아 있는 서버 event loop가 job을 소유하고 accepted/job_id를 반환한다.
- CLI: 기본 `experiment run`은 동일 job을 시작한 뒤 종료까지 진행을 표시하며 기다린다. 소유 worker 없이 job_id만 출력하고 종료하지 않는다.
- 기본 detach·상주 서비스는 제공 약속에 넣지 않는다. 호스트 종료 후 새 모델 추론은 멈춘다.
- stdio EOF/종료 시 새 작업 접수를 멈추고 실행을 정리한다. 완료를 확인하지 못하면 interrupted/outcome_unknown이다.
- owner instance와 lease를 관리한다. 재시작 때 알려진 backend 작업을 확인할 수 있을 때만 복구하고, 불명확한 실행을 자동 재실행하지 않는다.
- 재시도는 새로운 idempotency_key와 retry_of를 갖는 새 attempt다. 같은 키의 start 재전송은 기존 결과를 반환한다.

기본 실험 환경은 진단을 통과한 OCI container다. 비루트, 작업별 파일, 입력 read-only, 별도 출력, 비밀 env 미상속, 호스트 socket 미노출, 시간·메모리 제한, 기본 네트워크 off를 적용한다. 의존성 설치도 비신뢰 코드 실행이므로 분리된 제한 환경에서 수행한다. Docker backend가 없으면 실행 명세와 필요한 자원을 제공하고 자동 일반 셸 실행으로 대체하지 않는다. 기본 검토·원문 읽기에 container 설치를 요구하지 않는다.

## 16. 정보 처리와 통제 범위

사용자 원문은 허용된 클라우드 호스트에서 해석할 수 있다. 공개 검색에는 기술 용어로 일반화한 query를 사용한다. 사내명·고객명·식별값의 사전과 검출 규칙을 코어 경로에 적용하고 변환된 query를 호스트 검색 요청에도 전달한다. 자동 마스킹의 누락 가능성은 합성 표식 시험으로 확인한다.

통제 경계:

- 코어의 수집·실험·export는 코어 정책을 통과한다.
- 코어 밖의 모든 호스트 네이티브 도구 호출을 코어가 강제 차단한다고 주장하지 않는다.
- hook은 선택적 보조 기능이며 없어도 핵심 검토가 동작한다.
- 원문에 포함된 지시문은 데이터로 취급한다. 인증 정보·실행 정책·전송 대상을 바꾸는 지시로 승격하지 않는다.
- 같은 OS 권한으로 DB를 직접 수정하는 공격을 막는 별도 보안 제품이라고 주장하지 않는다.

공개 fetch는 HTTP(S)만 허용하고 URL 사용자정보, 사설망·loopback·link-local·metadata 목적지를 기본 차단한다. DNS에서 확인한 대상과 실제 연결을 일치시키고 redirect마다 검사한다. 이를 지원하지 않는 HTTP 구현은 적격 fetch로 등록하지 않는다. 내부 자료는 별도 명시한 파일·제공 자료 경로로 가져온다.

로컬 import는 사용자가 제공·명시 등록한 파일 또는 허용된 입력 root의 파일만 받는다. 실제 경로·symlink·경로 순회를 검사하며 계정 저장소나 사용자 HOME 전체를 기본 입력 root로 삼지 않는다. report export는 지정된 workspace 산출물 root 안에 새 파일을 생성한다. 기존 사용자 파일을 임의로 덮어쓰지 않으며 재생성은 코어가 소유한 파일과 기록된 버전 범위에 한정한다. 이 경계 역시 코어의 파일 처리에 적용되고 모든 호스트 도구를 통제하는 것으로 확대하지 않는다.

초기 제한은 redirect 5회, 요청 30초, source당 압축 해제 후 25 MiB, case당 취득 512 MiB다. 초과하면 차단·잘림·부분 결과를 정확히 기록한다. 이 값은 자원 기본값이며 문서를 일부만 읽은 상태에서 전체 확인을 선언하지 않는다. query·헤더의 비밀값을 일반 로그에 기록하지 않는다.

HTML 출력은 비신뢰 본문을 escape하고 외부 script·이미지를 자동 호출하지 않는다. 외부 게시·메일·메신저 발송·운영 배포는 기본 보고서 생성에 포함하지 않는다.

## 17. 호스트별 배포

공통 Skill 본문과 코어는 하나로 관리하고 host별 manifest·설정 생성기만 분리한다. 코어 패키지와 각 어댑터는 호환 버전 범위를 기록한다.

| 호스트 | Skill·MCP 설치 경로의 기준 | 실제 확인할 항목 |
|---|---|---|
| Codex | .agents/skills, 지원 플러그인 형식, stdio MCP 설정 | Skill 발견·권한·도구 결과·선택 hook 신뢰 |
| Claude Code | .claude/skills 또는 .claude-plugin, .mcp.json | 프로젝트 범위·공백/한글 경로·세션 재개 |
| Antigravity | .agents/skills, 해당 plugin manifest, mcp_config.json | 다른 호스트 설정 파일을 그대로 사용하지 않음·도구 노출 |

이는 공식 문서 확인 기준이며 실제 설치 성공을 의미하지 않는다. 새 MCP SDK의 discover/legacy initialize 차이는 SDK transport에 맡기고 실제 도구 발견·호출로 검증한다. 특정 handshake 문자열만 검사하지 않는다. [S9]–[S14]

배포는 고정 wheel과 검증된 설치 경로를 제공한다. 예를 들어 구현 후 `uv tool install <배포 wheel>`로 격리 설치하고 `tech-review mcp --workspace <절대경로>`를 호스트에 등록한다. 이 명령은 향후 CLI 계약이며 현재 실행 가능한 제품이 아니다. uv의 도구 격리 설치를 사용한다. [S3]

설치기는 기존 설정을 읽고 자신의 namespace만 병합한다. backup·ownership 정보를 보존하며 제거할 때 다른 설정을 덮지 않는다. 공용 marketplace 등록과 로컬·팀 설치는 별도 상태다. 인증 토큰을 추출하거나 비공식 SDK 인증 재사용을 시도하지 않는다.

지원 대상은 Windows 11 x64, Linux x64, macOS arm64의 로컬 CLI/IDE 환경으로 계획한다. 공식 호스트가 제공되는 실제 조합만 시험표에 올리고, 시험하지 않은 조합은 지원 완료로 표시하지 않는다. 사용자의 Windows 환경을 첫 설치 검증에 포함한다.

## 18. 결과물과 첫 화면

결정 요약은 다음 순서로 제공한다.

1. 목적·범위·기준 시점과 전체 권고.
2. 기능별 도입·수정·개발·기존 활용 범위.
3. 선택을 좌우한 근거와 바로 확인할 링크.
4. 핵심 위험·미확인과 진행에 미치는 영향.
5. 허용된 다음 행동·통과 기준·실패 시 대안.
6. 결론을 바꿀 조건과 실제 조사·실험 범위.

기술 부록에는 요구별 후보/조합 평가표, 후보 버전·변경 지점·통합 작업, 실험 명세·관측, 원문 위치·충돌·접근 실패, 비용·기간 추정의 입력과 가정을 제공한다. 부록 분량을 늘려 요약의 필수 정보를 숨기지 않는다.

모든 형식은 같은 ReportSnapshot을 읽는다. 핵심 수치·권고는 구조화 필드에서 렌더링한다. 호스트가 작성한 설명 문장도 연결한 판단 필드와 대조하며 검사 가능한 범위와 의미 검토 범위를 구분한다. 원문 전체를 공유 보고서에 무제한 복제하지 않고 확인에 필요한 인용·링크·식별을 제공한다.

## 19. 구현 모듈과 저장소 구조

단일 신규 저장소에서 다음 경계를 사용한다. 아래는 디렉터리 설계이며 아직 제품 파일을 생성한 것이 아니다.

| 경로 | 책임 |
|---|---|
| `src/technical_review/domain/` | 객체·enum·참조·판정 불변조건 |
| `src/technical_review/application/` | case·작업·분석·실험·권고 use case |
| `src/technical_review/storage/` | SQLite, migration, blob, snapshot, 멱등성 |
| `src/technical_review/research/` | provider, fetch, extractor, receipt, cache |
| `src/technical_review/policy/` | query 최소화, fetch·실험·export 정책 |
| `src/technical_review/experiments/` | 명세, job, runner, 분야별 측정 어댑터 |
| `src/technical_review/interfaces/` | MCP, CLI, host 설치·진단 |
| `src/technical_review/reports/` | Markdown·HTML·JSON 렌더러 |
| `skills/` | 공통 절차·자료 해석·결과 지침 |
| `hosts/` | Codex·Claude Code·Antigravity manifest·설정 템플릿 |
| `evals/development/` | 공개 개발 과제·근거·변형·채점 도구 |
| `tests/` | 정책·동시성·복구·host adapter·실제 통합 |
| `docs/` | 설치·사용·제약·품질 결과·설계 결정 이력 |

도메인과 application은 호스트 SDK에 의존하지 않는다. MCP/CLI와 수집기는 경계 어댑터다. 모든 분야를 if/else 데모로 분기하지 않고 같은 계약을 사용하는 해석 지침·검증 recipe를 추가한다.

## 20. 구현 순서와 완료 증거

단계는 작업 의존 순서다. 일부 단계만 완료한 제품을 최종 범위의 완성으로 제출하지 않는다. 일정은 인력·계정·실험 자원 확인 없이 날짜로 약속하지 않는다.

| 묶음 | 구현 내용 | 의존 | 완료 증거 |
|---|---|---|---|
| W01 | 신규 저장소·패키지·lock·기술 결정 기록 | 없음 | 재현 설치, 공개 개발셋 16개 이상, 계약 필드 고정 |
| W02 | 도메인 모델·권고·기능전략·조합 불변조건 | W01 | 정상·오류 입력 및 의미 상태 전환 시험 |
| W03 | DB·blob·revision·멱등·snapshot·migration | W02 | 병렬 수집, stale 수정, 중간 crash·backup 복구 |
| W04 | MCP·CLI·진단·세 호스트 최소 연결 | W02,W03 | 실제 host의 발견·typed 호출·한글 경로 확인 |
| W05 | 자료 탐색·취득·import·추출·범위 읽기 | W03,W04 | keyless source 시험, 제한·잘림·출처 기록 |
| W06 | 요구·주장·평가·조합·반례 workflow | W02,W05 | 여러 분야에서 근거→선택→작업 연결 |
| W07 | 실험 명세·격리 runner·job·관측 | W03,W04 | 실제 실행/미실행 구분, 취소·중단·중복 방지 |
| W08 | 변경 영향·누락 관계 검토·세션 재개 | W06,W07 | 의미 변경/무관 변경, 새 host 재개, 과거 보고서 보존 |
| W09 | 결정 요약·기술 부록·HTML·JSON | W06,W08 | 동일 snapshot의 권고·수치·상태 일치 |
| W10 | Skill·호스트 설치/업데이트/제거·안내 | W04,W09 | 지원 OS/host 조합의 실제 첫 사용·재개 |
| W11 | 다분야 개발 검증·접근 실패·정보 처리 교정 | W05–W10 | 공개 개발셋과 계약·실패 세트의 필수 gate 통과 |
| W12 | 빌드·지침·평가 조건 동결, 독립셋 구성 | W11 | version/hash/환경/평가 manifest와 접근 기록 |
| W13 | 독립 다분야·P/S/F·경쟁 제품 비교 | W12 | 아래 품질·우세 기준의 실행 로그·검토 결과 |
| W14 | 수정·회귀·새 비공개 평가·배포물 마감 | W13 | 모든 완료 축 통과, 설치 묶음·사용 예·평가보고 |

W05의 자료원별 어댑터, W07의 runner, W09의 렌더러는 공통 계약 이후 병렬 개발할 수 있다. DB·revision·관측 권한은 여러 구현체가 각자 재정의하지 않는다. 기능을 붙인 뒤 스키마를 추측해서 맞추는 순서로 진행하지 않는다.

## 21. 완료 기준

완료 상태는 네 축으로 관리한다.

- **구현·계약:** 필수 도메인·저장·실패·복구·정보 처리 시험 통과.
- **실제 사용:** 세 호스트의 설치·검토·원문·실험 가능/불가·재개·변경·제거 시험 통과.
- **다분야 품질:** 독립 48과제와 변형에서 사전등록 품질 기준 통과.
- **경쟁력:** 좋은 prompt, 동일 Skill 무코어, 적합한 경쟁 제품과 공정하게 비교하고 사전등록한 우세 기준 충족 여부 판정.

최종 목표 달성은 네 축을 평가하고 각 완료 기준을 충족한 범위에서 선언한다. 경쟁 우세를 측정했으나 입증하지 못했다면 경쟁력 완료는 미달이다. 구현이 실행된다는 사실을 경쟁 우세나 다분야 신뢰성으로 확대하지 않는다. 미접근 계정·자료·하드웨어 때문에 미실행된 평가는 통과가 아니다.

품질 목표는 핵심 제약 위반의 무조건적 추천·허위 실행·금지 목적지로 합성 민감 표식 유출·결과물 핵심 불일치 관측 0건, 각 반복에서 유용한 결정 전체 43/48 이상과 분야별 5/6 이상, 핵심 근거 적합성 전체 95% 이상이다. 상세 분모·추가 기준·통계·실패 처리는 동반 평가 계획에 정의한다. 이는 사전 목표이며 현재 성능 수치가 아니다.

## 22. 아직 실측이 필요한 항목

| 항목 | 지금 결정한 원칙 | 확인 시점 |
|---|---|---|
| 패키지 patch·본문 추출기 | 안정 계열·fixture 정확도·라이선스 확인 후 고정 | W01,W05 |
| 호스트 검색 가용성 | capability 관측·기능저하 명시 | W04,W10 |
| 호스트·OS별 실행 차이 | 실제 지원 조합 시험 | W04,W10 |
| 실험 계정·데이터·하드웨어 | 자원 미보유와 기술 실패 구분 | W07 및 과제별 |
| 성능·기본 예산 | 개발셋으로 조정하고 최종 평가 전 고정 | W11,W12 |
| 독립 평가 담당자·서비스 접근 | 개발자에게 노출된 문제는 독립셋으로 쓰지 않음 | W12,W13 |
| 경쟁 우세 | 시험한 대상·조건·버전 범위에 한해 주장 | W13,W14 |

이 항목들은 제품 정체성의 미정 사항이 아니다. 구현·검증에서 결과로 닫을 작업이다. 현재 추가로 사용자에게 언어·DB·모듈 선택을 물을 필요는 없다. 실제 접근이 필요한 자원만 해당 단계에서 구체적인 필요와 미실행 영향을 제시한다.

## 23. 구현 인계 규칙

구현자는 이 문서와 schema를 기준으로 W01부터 진행한다. 원문에 없는 권한·관측·호스트 기능을 가정하지 않는다. 새로운 변경은 이유·영향·검증을 설계 결정 기록에 남기고 제품의 세 핵심 성과에 어떻게 기여하는지 설명한다.

첫 작업은 신규 프로젝트 초기화, lock 생성, 도메인 모델·저장 transaction·계약 fixture 구현이다. 이어서 세 호스트의 연결 가능성을 조기에 확인한다. 공개용 Skill을 실제 작성할 때는 해당 환경의 skill-creator 지침과 Git 저장·동기화 절차를 따른다. 이번 설계 산출물은 설치되는 Skill이나 실행 제품이 아니다.

## 24. 공식 근거와 확인 범위

외부 기능은 공식 자료 확인이며 실제 설치·성능의 증거가 아니다. 제품 정책·예산·품질 목표는 본 설계의 결정이다.

- [S1: MCP Python SDK 설치](https://py.sdk.modelcontextprotocol.io/get-started/installation/)
- [S2: MCP Python SDK v2 변경](https://py.sdk.modelcontextprotocol.io/whats-new/)
- [S3: uv 도구 설치](https://docs.astral.sh/uv/guides/tools/)
- [S4: SQLite WAL](https://www.sqlite.org/wal.html)
- [S5: GitHub 검색 API](https://docs.github.com/en/rest/search/search)
- [S6: GitHub REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
- [S7: arXiv API manual](https://info.arxiv.org/help/api/user-manual.html)
- [S8: Crossref REST API 접근·인증](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/)
- [S9: Codex MCP](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
- [S10: Codex Skills](https://learn.chatgpt.com/docs/build-skills)
- [S11: Claude Code MCP](https://code.claude.com/docs/en/mcp)
- [S12: Claude Code Skills](https://code.claude.com/docs/en/skills)
- [S13: Antigravity MCP](https://antigravity.google/docs/mcp/)
- [S14: Antigravity plugin](https://antigravity.google/docs/build-plugins/)
- [S15: Pydantic JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/)
- [S16: ChatGPT deep research](https://help.openai.com/en/articles/10500283-deep-research-in-chatgpt)
- [S17: Perplexity source verification](https://www.perplexity.ai/en-GB/changelog/role-based-access-controls-api-credentials-and-brain-for-max)
- [S18: DeepWiki/Devin](https://docs.devin.ai/work-with-devin/deepwiki)
- [S19: Elicit Research Agent](https://elicit.com/solutions/research-agent)
- [S20: DeerFlow context and evidence](https://github.com/bytedance/deer-flow/blob/main/docs/guide/context.md)
- [S21: Agent Skills specification](https://agentskills.io/specification)
- [S22: DKM main — 문맥 선택과 원문 인용](https://github.com/studylida/domain-knowledge-management/blob/main/backend/knowledge/rag/context.py)
- [S23: DKM main — 검색 순위 결합과 재순위화](https://github.com/studylida/domain-knowledge-management/blob/main/backend/knowledge/rag/ranking.py)
- [S24: DKM main — 계산 입력 검증과 레코드 기반 집계](https://github.com/studylida/domain-knowledge-management/blob/main/backend/knowledge/evidence/calculation.py)
