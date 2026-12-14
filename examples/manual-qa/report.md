# 기술 검토 결정

[의사결정 요약](#tr-summary) · [함정 목록](#tr-traps) · [판정 원문](#tr-decision) · [행동과 진행 조건](#tr-actions) · [기술 근거](#tr-evidence) · [조사·실행 한계](#tr-limitations)

<a id="tr-summary"></a>

## 의사결정 요약

**권고: 검증 우선**

적용 범위: 개발자 한 명이 외부 유료 API 없이 한국어 PDF와 엑셀에 근거한 사내 답변을 제공할 수 있는지 검증한다.

**승인 요청 범위**: 지금 할 일 3건을 승인하고, 1건은 진행 조건을 통과할 때까지 보류합니다. [할 일 목록](#tr-summary-actions)

**예상 기간·인력**: 미확인. 이 검토는 기간과 비용을 산정하지 않았습니다. 맡을 역할: 담당 개발자.

**통과 기준**: 진행 조건 3개를 모두 통과해야 보류한 일을 시작합니다. [진행 조건](#tr-summary-gates)

**논문 근거**: 1건 ([논문 근거](#tr-papers))

함정 4건이 기록되었습니다. 근거와 대응은 [함정 목록](#tr-traps)에 있습니다.

판단 기준: 입력 1 · 고정 시각 2026-12-14T04:40:51.566359Z

각 항목의 '상세' 링크에서 판단 이유, 근거, 완료 기준을 확인할 수 있습니다. 필요한 조건이 길면 여러 쪽으로 이어집니다.

### 조건과 가정

- 요구: 한국어 PDF 매뉴얼과 엑셀 점검표 기반 사내 질의응답
- 요구: 실제 페이지와 표의 행을 답변 근거로 제시
- 요구: 개발자 1명
- 요구: 외부 유료 API 없이 운영
- **확인 전 가정**: 첫 비교에는 문자형 PDF와 XLSX, 원문 발췌형 답변을 쓴다. 확인 방법: 실제 파일 목록과 답변 예시를 업무 담당자와 확인한다.
- **확인 전 가정**: 내부 PC와 기존 권한별 저장소를 활용할 수 있다고 가정한다. 확인 방법: 운영 담당자와 사용 권한, 처리 시간과 1인 작업 한도를 정한다.
- **확인 전 가정**: PDF 파일 순번과 원본 시트 행 번호를 기본 위치로 쓴다. 확인 방법: 표지와 필터가 있는 예시에서 사용자가 찾는 위치를 확인한다.

### 기능별 선택

| 기능 | 방안 | 후보 | 상세 |
|---|---|---|---|
| 원본 위치 보존 | 수정하여 활용 | pypdf, openpyxl | [상세](#tr-choice-1) |
| 한국어 질문에 근거로 답하기 | 수정하여 활용 | 로컬 원문 발췌 | [상세](#tr-choice-2) |

<a id="tr-summary-actions"></a>

### 지금 할 일과 보류할 일

허용된 일에도 '먼저 할 일'이 적용됩니다. 완료 기준과 담당은 상세에 있습니다.

| 상태 | 할 일 | 먼저 할 일 | 상세 |
|---|---|---|---|
| 허용 | 승인된 대표 파일을 판본 계열별로 나눠 조정에 쓰지 않은 질문으로 기존 직접 열람과 비교한다. PDF 단독·표 단독·두 문서 결합·무답을 포함하고 스캔, 병합, 빈 행, 수식, 약칭과 예외 조항을 넣는다. | 없음 | [상세](#tr-action-1) |
| 허용 | 문서별 색인·표시 승인과 의존성 고지를 확인한다. 계정 교차, 권한 회수, 삭제·교체 후 캐시와 원본 열기를 시험하고 통신·과금 기록을 대조한다. | 없음 | [상세](#tr-action-2) |
| 허용 | 대상 PC에서 문서량과 동시 사용자 수, 작업시간 한도와 지연 목표를 먼저 합의한다. 최초 색인부터 갱신·실패 복구까지 한 명의 시간과 저장량, 질문부터 원본 표시까지의 p95를 잰다. | 없음 | [상세](#tr-action-3) |
| 진행 조건 통과 후 | 사내 사용자를 대상으로 자동 답변을 운영한다. | 승인된 대표 파일을 판본 계열별로 나눠 조정에 쓰지 않은 질문으로 기존 직접 열람과 비교한다, 문서별 색인·표시 승인과 의존성 고지를 확인한다, 대상 PC에서 문서량과 동시 사용자 수, 작업시간 한도와 지연 목표를 먼저 합의한다 | [상세](#tr-action-4) |

<a id="tr-summary-gates"></a>

### 진행하기 전에 통과해야 할 조건

- **발췌형 답변과 원본 위치가 실제 업무에 맞는가?** 통과 기준: 제안 기준으로 답할 수 있는 질문의 90% 이상에서 조건과 단위를 포함해 정답을 제시하고, 제시한 모든 근거의 판본·쪽·시트·행이 맞으며 근거 없는 질문은 모두 보류한다. 필수 형식별로 따로 채점한다. 통과 전 보류: 사내 사용자를 대상으로 자동 답변을 운영한다. [상세](#tr-gate-1)
- **접근 권한과 사용권, 외부 유료 호출 제한을 지키는가?** 통과 기준: 사용권과 고지 확인 완료, 무권한 노출·폐기판 인용·외부 유료 API 호출 모두 0건이다. 통과 전 보류: 사내 사용자를 대상으로 자동 답변을 운영한다. [상세](#tr-gate-2)
- **개발자 한 명이 유지할 수 있는가?** 통과 기준: 합의한 일정·유지 시간·장비·응답 목표 안에서 한 명이 재색인과 복구까지 마친다. 통과 전 보류: 사내 사용자를 대상으로 자동 답변을 운영한다. [상세](#tr-gate-3)

### 아직 답하지 못한 질문

- 발췌형 답변과 원본 위치가 실제 업무에 맞는가? (영향: 진행을 막음; 확인할 일: 승인된 대표 파일을 판본 계열별로 나눠 조정에 쓰지 않은 질문으로 기존 직접 열람과 비교한다). [상세](#tr-issue-1)
- 접근 권한과 사용권, 외부 유료 호출 제한을 지키는가? (영향: 진행을 막음; 확인할 일: 문서별 색인·표시 승인과 의존성 고지를 확인한다). [상세](#tr-issue-2)
- 개발자 한 명이 유지할 수 있는가? (영향: 진행을 막음; 확인할 일: 대상 PC에서 문서량과 동시 사용자 수, 작업시간 한도와 지연 목표를 먼저 합의한다). [상세](#tr-issue-3)

[결정 이유 원문](#tr-decision) · [결론을 바꿀 조건](#tr-revisit) · [조사·실행 한계 원문](#tr-limitations)

<a id="tr-traps"></a>

## 함정 목록

| 함정 | 근거 | 우리 조건에서의 영향 | 심각도 | 대응 |
|---|---|---|---|---|
| \[라이선스·이용 조건\] Jina v3 모델 카드의 CC BY-NC 4.0은 상업 목적 이용을 제한한다. | “license: cc-by-nc-4.0” <https://huggingface.co/jinaai/jina-embeddings-v3/raw/main/README.md> | 로컬 추론이라도 영리 업무에 쓸 권리가 확보되지 않을 수 있다. | 높음 | 해당 모델을 기본안에서 빼고 권리 확인 전에는 쓰지 않는다. |
| \[실제 장애·운영 문제\] 이슈 #2295에서 번체 중국어 PDF의 추출 결과가 임의 문자처럼 보인다고 보고했다. | “Hi there, we're trying to utilize this cool library to extract text for some processing, but it seems it failed on the attached PDF. It contains some Traditiona…” <https://api.github.com/repos/py-pdf/pypdf/issues/2295> | 유사한 글꼴 매핑 문제가 생기면 비어 있지 않은 한글 오추출을 놓친다. | 높음 | 실제 글꼴별 표본에서 항목명·단위·부정어를 대조하고 불일치 파일을 격리한다. |
| \[우리 조건에서 깨지는 지점\] pypdf는 페이지별 텍스트 추출을 제공하지만 이미지 속 글자를 읽지 못하며 출력 순서도 보장하지 않는다. | “from pypdf import PdfReader” <https://raw.githubusercontent.com/py-pdf/pypdf/6.1.1/docs/user/extract-text.md> | 스캔 쪽이 누락되거나 다단 문장의 조건이 바뀌어도 페이지 번호는 정상처럼 보인다. | 높음 | 빈 쪽과 깨진 글자를 분리하고 원본 대조 전에는 답하지 않는다. 스캔이 필수면 한국어 OCR을 별도 검증한다. |
| \[우리 조건에서 깨지는 지점\] openpyxl은 원본 행·열로 셀을 순회한다. 병합 범위는 좌상단 외 셀을 대체하고 data\_only는 수식 대신 저장값을 돌려줄 수 있다. | “data\_only=False, keep\_links=True, rich\_text=False):” <https://files.pythonhosted.org/packages/c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl> | 병합된 점검 항목이 빠지거나 예전 수치가 현재 판정으로 인용될 수 있다. | 높음 | 필터링 전에 좌표를 저장하고 병합 범위와 머리글을 연결한다. 수식은 검증된 재계산본이 없으면 보류한다. |

<a id="tr-appendix"></a>

## 기술 부록

아래는 요약과 동일한 판단의 상세입니다. 실행하지 않은 검증을 완료된 결과로 해석하지 않습니다.

<a id="tr-decision"></a>

### 판정 원문

**권고: 검증 우선**

목적: 기존 도구로 도입 가능한 범위와 구현 전 검증할 조건을 결정한다.

적용 범위: 개발자 한 명이 외부 유료 API 없이 한국어 PDF와 엑셀에 근거한 사내 답변을 제공할 수 있는지 검증한다.

판단 기준: 입력 1 · 고정 시각 2026-12-14T04:40:51.566359Z

결정 이유: 문자형 PDF와 XLSX를 첫 표본으로 가정하고 pypdf와 openpyxl로 원본 위치를 먼저 고정한다. 질문에 해당하는 문장과 행을 그대로 보여 주고 근거가 부족하면 답을 보류한다. 이 설계는 유료 호출을 피하지만 글자 손상, 저장된 수식값, 권한 변경과 1인 유지 부담은 실제 자료로 확인해야 한다. 통합 서비스와 시트별 로더도 원본 행 연결이 확인되면 재비교한다.

### 조건과 가정

- 요구: 한국어 PDF 매뉴얼과 엑셀 점검표 기반 사내 질의응답 (사용자 진술; 확정 값; 명시됨).
- 요구: 실제 페이지와 표의 행을 답변 근거로 제시 (사용자 진술; 확정 값; 명시됨).
- 요구: 개발자 1명 (사용자 진술; 확정 값; 명시됨).
- 요구: 외부 유료 API 없이 운영 (사용자 진술; 확정 값; 명시됨).
- **확인 전 가정**: 첫 비교에는 문자형 PDF와 XLSX, 원문 발췌형 답변을 쓴다. 확인 방법: 실제 파일 목록과 답변 예시를 업무 담당자와 확인한다.
- **확인 전 가정**: 내부 PC와 기존 권한별 저장소를 활용할 수 있다고 가정한다. 확인 방법: 운영 담당자와 사용 권한, 처리 시간과 1인 작업 한도를 정한다.
- **확인 전 가정**: PDF 파일 순번과 원본 시트 행 번호를 기본 위치로 쓴다. 확인 방법: 표지와 필터가 있는 예시에서 사용자가 찾는 위치를 확인한다.

가정 이유: 스캔 비율과 구형 파일, 생성형 답변 필요 여부가 미정이다.

가정 이유: 기기 사양, 문서량, 동시 접속, 인증 체계와 일정이 미정이다.

가정 이유: 인쇄 쪽번호와 표시 행의 의미가 다를 수 있다.

### 기능별 선택 상세

<a id="tr-choice-1"></a>

#### C1 · 원본 위치 보존

방안: 수정하여 활용; 후보: pypdf, openpyxl

재사용 범위: pypdf 페이지 순회와 openpyxl 셀 순회를 사용한다.

변경 범위: 추출 직후 파일 해시와 PDF 순번 또는 시트·행·셀 범위를 붙이고 병합 머리글과 단위를 보존한다.

통합 작업: 추출 직후 파일 해시와 PDF 순번 또는 시트·행·셀 범위를 붙이고 병합 머리글과 단위를 보존한다.

검증: 표지·빈 행·같은 이름의 다른 시트·수식·숨김 행에서 원본으로 돌아간다.

선택 이유: 시트별 표 로더보다 원본 행을 직접 지정하는 경로가 분명하다.

비교 상태: 잠정 판단. 조사 범위: 시트별 표 로더보다 원본 행을 직접 지정하는 경로가 분명하다.

비교 근거: pypdf는 페이지별 텍스트 추출을 제공하지만 이미지 속 글자를 읽지 못하며 출력 순서도 보장하지 않는다.; 이슈 #2295에서 번체 중국어 PDF의 추출 결과가 임의 문자처럼 보인다고 보고했다.; openpyxl은 원본 행·열로 셀을 순회한다. 병합 범위는 좌상단 외 셀을 대체하고 data\_only는 수식 대신 저장값을 돌려줄 수 있다.; UnstructuredExcelLoader는 elements 모드를 시트별 표로 설명하고 partition\_xlsx에 처리를 위임한다.

- 비교 한계: 실제 사내 파일과 기존 검색 도구의 비교가 남았다.

<a id="tr-choice-2"></a>

#### C2 · 한국어 질문에 근거로 답하기

방안: 수정하여 활용; 후보: 로컬 원문 발췌

재사용 범위: 현재 원문 열람 절차와 항목명 검색을 기준으로 삼는다.

변경 범위: 한국어 띄어쓰기와 약칭을 검색용 사본에서 정규화하고 원문과 판본별 위치를 함께 표시한다.

통합 작업: 한국어 띄어쓰기와 약칭을 검색용 사본에서 정규화하고 원문과 판본별 위치를 함께 표시한다.

검증: 질문별 정답, 조건·예외, 위치와 보류 여부를 따로 채점한다.

선택 이유: 통합 서비스의 행 인용은 미확인이고 비상업 모델은 권리 확인이 필요하다.

비교 상태: 잠정 판단. 조사 범위: 통합 서비스의 행 인용은 미확인이고 비상업 모델은 권리 확인이 필요하다.

비교 근거: Jina v3 모델 카드의 CC BY-NC 4.0은 상업 목적 이용을 제한한다.; Google 안내상 AI 요금제 없는 노트북은 노트 외 출처 50개까지다. PDF·CSV와 Google Sheets는 명시되지만 해당 목록에서 XLSX 직접 입력과 행 인용 보장은 확인되지 않는다.; ALCE는 정답성과 인용 품질을 구분하고 평가 코드에서 인용 구절과 대상 문장의 함의 관계를 검사한다.; 페이지와 셀에 위치를 먼저 붙이고 로컬 문자열 검색으로 발췌하면 외부 유료 호출 없이 답과 위치를 대조할 검증안을 구성할 수 있다.

- 비교 한계: 실제 사내 파일과 기존 검색 도구의 비교가 남았다.

### 후보를 선택하거나 제외한 이유

- **선택 · pypdf** (관련 기능: 원본 위치 보존): 문자형 PDF의 페이지 단위 접근을 검증한다.
  판단 근거: pypdf는 페이지별 텍스트 추출을 제공하지만 이미지 속 글자를 읽지 못하며 출력 순서도 보장하지 않는다.; 이슈 #2295에서 번체 중국어 PDF의 추출 결과가 임의 문자처럼 보인다고 보고했다.
- **선택 · openpyxl** (관련 기능: 원본 위치 보존): 셀 좌표와 병합 범위를 직접 다룬다.
  판단 근거: openpyxl은 원본 행·열로 셀을 순회한다. 병합 범위는 좌상단 외 셀을 대체하고 data\_only는 수식 대신 저장값을 돌려줄 수 있다.
- **선택 · 로컬 원문 발췌** (관련 기능: 한국어 질문에 근거로 답하기): 발췌와 원본 위치를 한 쌍으로 제한한다.
  판단 근거: ALCE는 정답성과 인용 품질을 구분하고 평가 코드에서 인용 구절과 대상 문장의 함의 관계를 검사한다.; 페이지와 셀에 위치를 먼저 붙이고 로컬 문자열 검색으로 발췌하면 외부 유료 호출 없이 답과 위치를 대조할 검증안을 구성할 수 있다.
- **추가 확인 · Gemini Notebook** (관련 기능: 원본 위치 보존; 한국어 질문에 근거로 답하기): 무료 경로가 있지만 변환과 권한, 행 보존 확인이 필요하다.
  판단 근거: Google 안내상 AI 요금제 없는 노트북은 노트 외 출처 50개까지다. PDF·CSV와 Google Sheets는 명시되지만 해당 목록에서 XLSX 직접 입력과 행 인용 보장은 확인되지 않는다.
- **제외 · jina-embeddings-v3** (관련 기능: 한국어 질문에 근거로 답하기): 상업적 사용 권한이 미확인이라 이번 검증안에서는 제외한다.
  판단 근거: Jina v3 모델 카드의 CC BY-NC 4.0은 상업 목적 이용을 제한한다.
- **추가 확인 · UnstructuredExcelLoader** (관련 기능: 원본 위치 보존): 시트 아래의 행 연결을 별도로 확인해야 한다.
  판단 근거: UnstructuredExcelLoader는 elements 모드를 시트별 표로 설명하고 partition\_xlsx에 처리를 위임한다.

<a id="tr-actions"></a>

### 다음 행동 상세

<a id="tr-action-1"></a>

#### A1 · 허용

승인된 대표 파일을 판본 계열별로 나눠 조정에 쓰지 않은 질문으로 기존 직접 열람과 비교한다. PDF 단독·표 단독·두 문서 결합·무답을 포함하고 스캔, 병합, 빈 행, 수식, 약칭과 예외 조항을 넣는다.

완료 기준: 제안 기준으로 답할 수 있는 질문의 90% 이상에서 조건과 단위를 포함해 정답을 제시하고, 제시한 모든 근거의 판본·쪽·시트·행이 맞으며 근거 없는 질문은 모두 보류한다. 필수 형식별로 따로 채점한다.

담당: 담당 개발자; 선행: 없음

<a id="tr-action-2"></a>

#### A2 · 허용

문서별 색인·표시 승인과 의존성 고지를 확인한다. 계정 교차, 권한 회수, 삭제·교체 후 캐시와 원본 열기를 시험하고 통신·과금 기록을 대조한다.

완료 기준: 사용권과 고지 확인 완료, 무권한 노출·폐기판 인용·외부 유료 API 호출 모두 0건이다.

담당: 담당 개발자; 선행: 없음

<a id="tr-action-3"></a>

#### A3 · 허용

대상 PC에서 문서량과 동시 사용자 수, 작업시간 한도와 지연 목표를 먼저 합의한다. 최초 색인부터 갱신·실패 복구까지 한 명의 시간과 저장량, 질문부터 원본 표시까지의 p95를 잰다.

완료 기준: 합의한 일정·유지 시간·장비·응답 목표 안에서 한 명이 재색인과 복구까지 마친다.

담당: 담당 개발자; 선행: 없음

<a id="tr-action-4"></a>

#### A4 · 진행 조건 통과 후

사내 사용자를 대상으로 자동 답변을 운영한다.

완료 기준: 세 검증 기준을 모두 통과한다.

담당: 담당 개발자; 선행: [A1](#tr-action-1), [A2](#tr-action-2), [A3](#tr-action-3)

### 진행 조건 상세

<a id="tr-gate-1"></a>

#### G1

조건: 발췌형 답변과 원본 위치가 실제 업무에 맞는가?

통과 기준: 제안 기준으로 답할 수 있는 질문의 90% 이상에서 조건과 단위를 포함해 정답을 제시하고, 제시한 모든 근거의 판본·쪽·시트·행이 맞으며 근거 없는 질문은 모두 보류한다. 필수 형식별로 따로 채점한다.

미충족 시: 추출·검색·인용 중 실패 지점을 구분한다. 스캔은 OCR, 검색 누락은 약칭 사전부터 재평가하고 그동안 직접 열람한다.

검증 행동: [A1](#tr-action-1); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 한국어 PDF 매뉴얼과 엑셀 점검표 기반 사내 질의응답; 실제 페이지와 표의 행을 답변 근거로 제시

<a id="tr-gate-2"></a>

#### G2

조건: 접근 권한과 사용권, 외부 유료 호출 제한을 지키는가?

통과 기준: 사용권과 고지 확인 완료, 무권한 노출·폐기판 인용·외부 유료 API 호출 모두 0건이다.

미충족 시: 해당 자료와 구성 요소를 제외하고 기존 권한별 열람을 유지한다.

검증 행동: [A2](#tr-action-2); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 한국어 PDF 매뉴얼과 엑셀 점검표 기반 사내 질의응답; 실제 페이지와 표의 행을 답변 근거로 제시; 외부 유료 API 없이 운영

<a id="tr-gate-3"></a>

#### G3

조건: 개발자 한 명이 유지할 수 있는가?

통과 기준: 합의한 일정·유지 시간·장비·응답 목표 안에서 한 명이 재색인과 복구까지 마친다.

미충족 시: 자동화 범위를 줄여 재검증한다. 필수 범위를 감당하지 못하면 도입을 보류한다.

검증 행동: [A3](#tr-action-3); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 개발자 1명; 외부 유료 API 없이 운영

### 위험과 미확인 상세

<a id="tr-issue-1"></a>

#### U1 · 발췌형 답변과 원본 위치가 실제 업무에 맞는가?

영향: 진행을 막음; 이유: 추출·검색·인용 중 실패 지점을 구분한다. 스캔은 OCR, 검색 누락은 약칭 사전부터 재평가하고 그동안 직접 열람한다.

후속 행동: [A1](#tr-action-1)

<a id="tr-issue-2"></a>

#### U2 · 접근 권한과 사용권, 외부 유료 호출 제한을 지키는가?

영향: 진행을 막음; 이유: 해당 자료와 구성 요소를 제외하고 기존 권한별 열람을 유지한다.

후속 행동: [A2](#tr-action-2)

<a id="tr-issue-3"></a>

#### U3 · 개발자 한 명이 유지할 수 있는가?

영향: 진행을 막음; 이유: 자동화 범위를 줄여 재검증한다. 필수 범위를 감당하지 못하면 도입을 보류한다.

후속 행동: [A3](#tr-action-3)

<a id="tr-revisit"></a>

### 결론을 바꿀 조건

- 스캔·구형 XLS가 필수이거나 발췌 대신 종합 서술이 필요하면 구성과 평가를 다시 정한다.
- 기존 사내 도구가 동일한 위치·권한 검사를 통과하면 기존 도구를 우선한다.

<a id="tr-limitations"></a>

### 조사·실행 범위

- GitHub 코드·이슈, PyPI 휠, Google 도움말, 모델 카드와 CC 요약, ALCE 초록·평가 코드를 조사했다. 호스트 발췌를 가져왔으며 코어가 원문 일치를 인증하지 않았다.
- openpyxl 문서 접근 제한으로 3.1.5 휠 소스를 읽었다. 구버전 CJK 장애의 현재 재현 여부, 하위 파서, 전체 의존성 및 사내 데이터 권리는 미확인이다.
- Docker가 없고 실제 문서와 정답 세트가 제공되지 않아 후보 실행·성능 측정은 하지 않았다. 기준은 검증 제안이며 독립 평가가 아니다.

<a id="tr-papers"></a>

### 논문 근거

- **P1** <https://aclanthology.org/2023.emnlp-main.398/>
  쓴 이유: ALCE는 정답성과 인용 품질을 구분하고 평가 코드에서 인용 구절과 대상 문장의 함의 관계를 검사한다.
  인용 수: 기록 없음
  공식 구현: 확인 못 함

<a id="tr-evidence"></a>

### 핵심 근거

- pypdf는 페이지별 텍스트 추출을 제공하지만 이미지 속 글자를 읽지 못하며 출력 순서도 보장하지 않는다. — 적용 조건: 6.1.1 기본 추출과 이미지 전용 페이지
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/6.1.1/pypdf/_page.py> · normalized characters 0:940 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/6.1.1/docs/user/extract-text.md> · normalized characters 0:708 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/6.1.1/tests/test_page.py> · normalized characters 0:289 · imported\_host\_record
- 이슈 #2295에서 번체 중국어 PDF의 추출 결과가 임의 문자처럼 보인다고 보고했다. — 적용 조건: macOS 13.5 x86\_64, pypdf 3.16.2, 제보자가 CIDFontType0C를 언급한 파일
  출처: <https://api.github.com/repos/py-pdf/pypdf/issues/2295> · normalized characters 0:723 · imported\_host\_record
- openpyxl은 원본 행·열로 셀을 순회한다. 병합 범위는 좌상단 외 셀을 대체하고 data\_only는 수식 대신 저장값을 돌려줄 수 있다. — 적용 조건: 3.1.5 일반 워크시트, XLSX 로딩
  출처: <https://files.pythonhosted.org/packages/c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl> · normalized characters 0:767 · imported\_host\_record
  출처: <https://files.pythonhosted.org/packages/c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl> · normalized characters 0:725 · imported\_host\_record
- pypdf의 재배포에는 고지 유지 등 조건이 있고 openpyxl은 사본이나 상당 부분에 저작권과 허가문을 요구한다. — 적용 조건: 검토한 6.1.1 소스 및 3.1.5 휠의 허가문
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/6.1.1/LICENSE> · normalized characters 0:616 · imported\_host\_record
  출처: <https://files.pythonhosted.org/packages/c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl> · normalized characters 0:668 · imported\_host\_record
- Jina v3 모델 카드의 CC BY-NC 4.0은 상업 목적 이용을 제한한다. — 적용 조건: 공개 모델 카드와 CC 요약 기준이며 별도 계약이 없는 경우
  출처: <https://huggingface.co/jinaai/jina-embeddings-v3/raw/main/README.md> · normalized characters 0:74 · imported\_host\_record
  출처: <https://creativecommons.org/licenses/by-nc/4.0/deed.en> · normalized characters 0:185 · imported\_host\_record
- Google 안내상 AI 요금제 없는 노트북은 노트 외 출처 50개까지다. PDF·CSV와 Google Sheets는 명시되지만 해당 목록에서 XLSX 직접 입력과 행 인용 보장은 확인되지 않는다. — 적용 조건: 2026-12-14 확인한 Gemini Notebook 도움말, Sheets는 파일당 10만 토큰 제한
  출처: <https://support.google.com/notebooklm/answer/16215270?hl=en> · normalized characters 0:740 · imported\_host\_record
  출처: <https://support.google.com/gemininotebook/answer/16213268?hl=en> · normalized characters 0:592 · imported\_host\_record
- UnstructuredExcelLoader는 elements 모드를 시트별 표로 설명하고 partition\_xlsx에 처리를 위임한다. — 적용 조건: langchain-community main의 excel.py
  출처: <https://raw.githubusercontent.com/langchain-ai/langchain-community/main/libs/community/langchain_community/document_loaders/excel.py> · normalized characters 0:1789 · imported\_host\_record
- ALCE는 정답성과 인용 품질을 구분하고 평가 코드에서 인용 구절과 대상 문장의 함의 관계를 검사한다. — 적용 조건: EMNLP 2023 논문 초록과 공개 eval.py의 compute\_autoais
  출처: <https://aclanthology.org/2023.emnlp-main.398/> · normalized characters 0:1316 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/princeton-nlp/ALCE/main/eval.py> · normalized characters 0:280 · imported\_host\_record
- 페이지와 셀에 위치를 먼저 붙이고 로컬 문자열 검색으로 발췌하면 외부 유료 호출 없이 답과 위치를 대조할 검증안을 구성할 수 있다. — 적용 조건: 문자형 PDF와 XLSX, 기존 내부 접근 제어를 쓰고 모델 호출이 없는 설계
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/6.1.1/pypdf/_page.py> · normalized characters 0:940 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/6.1.1/docs/user/extract-text.md> · normalized characters 0:708 · imported\_host\_record
  출처: <https://files.pythonhosted.org/packages/c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl> · normalized characters 0:767 · imported\_host\_record
  출처: <https://files.pythonhosted.org/packages/c0/da/977ded879c29cbd04de313843e76868e6e13408a94ed6b987245dc7c8506/openpyxl-3.1.5-py2.py3-none-any.whl> · normalized characters 0:725 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/princeton-nlp/ALCE/main/eval.py> · normalized characters 0:280 · imported\_host\_record

### 요구조건 평가

| 요구 | 대상 | 결과 | 판단 근거 |
|---|---|---|---|
| 한국어 PDF 매뉴얼과 엑셀 점검표 기반 사내 질의응답 | pypdf | unknown | 실제 한국어 글꼴과 스캔 품질 미확인 |
| 실제 페이지와 표의 행을 답변 근거로 제시 | pypdf | unknown | 페이지 접근은 가능하나 추출 순서와 본문 일치 미검증 |
| 개발자 1명 | pypdf | unknown | 글꼴별 예외 검수 시간 미측정 |
| 외부 유료 API 없이 운영 | pypdf | pass | 로컬 페이지 추출 설계에 유료 호출이 없다. |
| 한국어 PDF 매뉴얼과 엑셀 점검표 기반 사내 질의응답 | openpyxl | unknown | 실제 통합문서의 형식과 수식 분포 미확인 |
| 실제 페이지와 표의 행을 답변 근거로 제시 | openpyxl | unknown | 좌표 접근은 가능하나 병합·숨김 처리 미검증 |
| 개발자 1명 | openpyxl | unknown | 서식별 예외 처리량 미측정 |
| 외부 유료 API 없이 운영 | openpyxl | pass | 로컬 셀 순회 설계에 유료 호출이 없다. |
| 한국어 PDF 매뉴얼과 엑셀 점검표 기반 사내 질의응답 | 로컬 원문 발췌 | unknown | 한국어 약칭·복합 질문의 검색 성공률 미측정 |
| 실제 페이지와 표의 행을 답변 근거로 제시 | 로컬 원문 발췌 | unknown | 출처 키와 답변의 의미 일치 미검증 |
| 개발자 1명 | 로컬 원문 발췌 | unknown | 동의어와 예외 관리 시간 미측정 |
| 외부 유료 API 없이 운영 | 로컬 원문 발췌 | pass | 로컬 문자열 대조와 발췌만 사용한다. |
| 한국어 PDF 매뉴얼과 엑셀 점검표 기반 사내 질의응답 | 원본 위치를 유지하는 로컬 발췌형 Q&A | unknown | 두 형식의 실제 답변과 보류 품질 미검증 |
| 실제 페이지와 표의 행을 답변 근거로 제시 | 원본 위치를 유지하는 로컬 발췌형 Q&A | unknown | 판본 교체와 복합 근거에서 위치가 맞는지 미검증 |
| 개발자 1명 | 원본 위치를 유지하는 로컬 발췌형 Q&A | unknown | 개발·검수·복구의 총시간과 한도 미정 |
| 외부 유료 API 없이 운영 | 원본 위치를 유지하는 로컬 발췌형 Q&A | pass | 세 단계 모두 로컬 함수로 제한한 설계다. 운영 통신 기록은 미검증이다. |

### 실험 관측

이번 판단 자료에 실제 실험 실행 기록 없음.

### 검토 기록

- semantic: accept · host_self_review · PDF · 질의응답
- semantic: accept · host_self_review · PDF · 근거 위치
- semantic: accept · host_self_review · PDF · 개발 인력
- semantic: accept · host_self_review · PDF · 유료 호출
- semantic: accept · host_self_review · 엑셀 · 질의응답
- semantic: accept · host_self_review · 엑셀 · 근거 위치
- semantic: accept · host_self_review · 엑셀 · 개발 인력
- semantic: accept · host_self_review · 엑셀 · 유료 호출
- semantic: accept · host_self_review · 발췌 · 질의응답
- semantic: accept · host_self_review · 발췌 · 근거 위치
- semantic: accept · host_self_review · 발췌 · 개발 인력
- semantic: accept · host_self_review · 발췌 · 유료 호출
- semantic: accept · host_self_review · 전체 · 질의응답
- semantic: accept · host_self_review · 전체 · 근거 위치
- semantic: accept · host_self_review · 전체 · 개발 인력
- semantic: accept · host_self_review · 전체 · 유료 호출
- semantic: accept · host_self_review · 6.1.1 기본 추출과 이미지 전용 페이지
- semantic: accept · host_self_review · macOS 13.5 x86\_64, pypdf 3.16.2, 제보자가 CIDFontType0C를 언급한 파일
- semantic: accept · host_self_review · 3.1.5 일반 워크시트, XLSX 로딩
- semantic: accept · host_self_review · 검토한 6.1.1 소스 및 3.1.5 휠의 허가문
- semantic: accept · host_self_review · 공개 모델 카드와 CC 요약 기준이며 별도 계약이 없는 경우
- semantic: accept · host_self_review · 2026-12-14 확인한 Gemini Notebook 도움말, Sheets는 파일당 10만 토큰 제한
- semantic: accept · host_self_review · langchain-community main의 excel.py
- semantic: accept · host_self_review · EMNLP 2023 논문 초록과 공개 eval.py의 compute\_autoais
- semantic: accept · host_self_review · 문자형 PDF와 XLSX, 기존 내부 접근 제어를 쓰고 모델 호출이 없는 설계
- decision: accept · host_self_review · 전체 구성과 검증 전 운영 제한
- counterevidence: accept · host_self_review · 통합형 대안 및 발췌 방식 실패 가능성

고정된 판단·근거·검토 상태에서 생성한 보고서입니다. 형식 검사는 사실의 정확성이나 독립 검증 완료를 의미하지 않습니다.
