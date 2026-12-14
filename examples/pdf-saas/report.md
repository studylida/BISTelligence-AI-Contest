# 기술 검토 결정

[의사결정 요약](#tr-summary) · [함정 목록](#tr-traps) · [판정 원문](#tr-decision) · [행동과 진행 조건](#tr-actions) · [기술 근거](#tr-evidence) · [조사·실행 한계](#tr-limitations)

<a id="tr-summary"></a>

## 의사결정 요약

**권고: 검증 우선**

적용 범위: 상용 비공개 SaaS의 고객 PDF 검색·요약

**승인 요청 범위**: 지금 할 일 3건을 승인하고, 1건은 진행 조건을 통과할 때까지 보류합니다. [할 일 목록](#tr-summary-actions)

**예상 기간·인력**: 미확인. 이 검토는 기간과 비용을 산정하지 않았습니다. 맡을 역할: 법무·배포 담당, 서비스 운영 담당, 제품·품질 담당.

**통과 기준**: 진행 조건 3개를 모두 통과해야 보류한 일을 시작합니다. [진행 조건](#tr-summary-gates)

**논문 근거**: 1건 ([논문 근거](#tr-papers))

함정 5건이 기록되었습니다. 근거와 대응은 [함정 목록](#tr-traps)에 있습니다.

판단 기준: 입력 1 · 고정 시각 2026-12-14T04:40:48.459057Z

각 항목의 '상세' 링크에서 판단 이유, 근거, 완료 기준을 확인할 수 있습니다. 필요한 조건이 길면 여러 쪽으로 이어집니다.

### 조건과 가정

- 요구: 상용 SaaS에서 자사 소스를 공개하지 않는다
- 요구: 고객 업로드 PDF의 요약과 검색을 제공한다
- **확인 전 가정**: 외부 전송 없이 서버에서 처리하고 기존 인증과 검색 저장소를 우선 검토한다. 확인 방법: 운영팀과 저장소·권한·서버 구성을 확인한다.
- **확인 전 가정**: 텍스트 PDF와 페이지 근거가 있는 발췌 요약·키워드 검색부터 시험한다. 확인 방법: 대표 문서와 기대 답변을 확보하고 OCR·생성 필요성과 목표 비용·지연을 확정한다.

### 기능별 선택

| 기능 | 방안 | 후보 | 상세 |
|---|---|---|---|
| 페이지 추출 | 수정하여 활용 | pypdf | [상세](#tr-choice-1) |
| 검색과 발췌 요약 | 수정하여 활용 | SQLite FTS5 | [상세](#tr-choice-2) |

<a id="tr-summary-actions"></a>

### 지금 할 일과 보류할 일

허용된 일에도 '먼저 할 일'이 적용됩니다. 완료 기준과 담당은 상세에 있습니다.

| 상태 | 할 일 | 먼저 할 일 | 상세 |
|---|---|---|---|
| 허용 | 실제 빌드의 라이브러리·확장·고지와 문서 처리 권한을 점검한다. OCR·모델 추가 시 가중치와 데이터 조건도 확인한다. | 없음 | [상세](#tr-action-1) |
| 허용 | 허가된 서로 다른 문서로 언어·표·다단·글꼴·스캔별 정답 페이지와 필수 문장을 표시한다. 추출, 검색, 요약 단계별 누락을 구분한다. | 없음 | [상세](#tr-action-2) |
| 허용 | 대형·암호·손상 파일과 동시 업로드, 두 테넌트의 권한 회수·삭제·재시도를 시험한다. 업로드부터 검색·요약 준비까지 p95와 월비용을 측정한다. | 없음 | [상세](#tr-action-3) |
| 진행 조건 통과 후 | 검증된 범위에서 고객 대상 서비스를 개시한다. | 실제 빌드의 라이브러리·확장·고지와 문서 처리 권한을 점검한다, 허가된 서로 다른 문서로 언어·표·다단·글꼴·스캔별 정답 페이지와 필수 문장을 표시한다, 대형·암호·손상 파일과 동시 업로드, 두 테넌트의 권한 회수·삭제·재시도를 시험한다 | [상세](#tr-action-4) |

<a id="tr-summary-gates"></a>

### 진행하기 전에 통과해야 할 조건

- **비공개 운영 권리가 확인됐는가?** 통과 기준: 자사 소스 공개 의무와 미확정 권리가 없고 필요한 고지를 반영한다. 통과 전 보류: 검증된 범위에서 고객 대상 서비스를 개시한다. [상세](#tr-gate-1)
- **요약과 검색이 대표 문서에서 유용한가?** 통과 기준: 제안 기준은 정답 페이지 상위 5개 적중률 95% 이상, 필수 조건 왜곡과 근거 없는 문장 0건, 단순 기준선 이상이다. 미처리 페이지를 모두 알리고 발췌 방식과 지원 범위를 제품 담당자가 승인해야 한다. 통과 전 보류: 검증된 범위에서 고객 대상 서비스를 개시한다. [상세](#tr-gate-2)
- **권한과 처리 한도를 지키는가?** 통과 기준: 무권한 노출·삭제 후 잔존 결과·중복 색인 0건이며 격리 작업이 제한 내 종료되고 사전에 합의한 지연·비용 상한을 지킨다. 통과 전 보류: 검증된 범위에서 고객 대상 서비스를 개시한다. [상세](#tr-gate-3)

### 아직 답하지 못한 질문

- 비공개 운영 권리가 확인됐는가? (영향: 진행을 막음; 확인할 일: 실제 빌드의 라이브러리·확장·고지와 문서 처리 권한을 점검한다). [상세](#tr-issue-1)
- 요약과 검색이 대표 문서에서 유용한가? (영향: 진행을 막음; 확인할 일: 허가된 서로 다른 문서로 언어·표·다단·글꼴·스캔별 정답 페이지와 필수 문장을 표시한다). [상세](#tr-issue-2)
- 권한과 처리 한도를 지키는가? (영향: 진행을 막음; 확인할 일: 대형·암호·손상 파일과 동시 업로드, 두 테넌트의 권한 회수·삭제·재시도를 시험한다). [상세](#tr-issue-3)

[결정 이유 원문](#tr-decision) · [결론을 바꿀 조건](#tr-revisit) · [조사·실행 한계 원문](#tr-limitations)

<a id="tr-traps"></a>

## 함정 목록

| 함정 | 근거 | 우리 조건에서의 영향 | 심각도 | 대응 |
|---|---|---|---|---|
| \[라이선스·이용 조건\] PyMuPDF는 AGPL과 상용 라이선스를 제공한다. Artifex는 서버 애플리케이션의 소스 공개 조건을 충족할 수 없으면 상용 계약이 필요하다고 안내한다. | “PyMuPDF and MuPDF are maintained by \[Artifex Software, Inc.\](https://artifex.com?utm\_source=github&utm\_medium=referral&utm\_campaign=pymupdf\_github&utm\_content=f…” <https://raw.githubusercontent.com/pymupdf/PyMuPDF/main/README.md> | 공급사 해석에 따르면 자사 소스를 공개하지 않는 상용 서비스와 충돌한다. | 높음 | 무료 AGPL 경로는 제외하고 필요 시 계약으로 비공개 운영 권한을 확인한다. |
| \[실제 장애·운영 문제\] 이슈 #4113은 특정 글꼴에서 단어가 갈라지는 현상을 보고했고 PR #4124가 해당 수정을 명시했다. | “BUG: 6.16.0 inserts spurious spaces inside words in \`extract\_text()\` for subset TrueType fonts without \`/Encoding\` (regression from #3905)” <https://api.github.com/repos/py-pdf/pypdf/issues/4113> | 단어 안의 공백으로 정확 검색이 누락되고 요약문이 손상될 수 있다. | 높음 | 해당 글꼴 표본으로 원문과 추출문, 검색 성공 여부를 버전마다 비교한다. |
| \[우리 조건에서 깨지는 지점\] 이미지뿐인 페이지는 추출문이 비거나 매우 짧을 수 있다. 전체 스트림 처리 시 비압축 약 300 MB에 RAM 10 GB가 필요했던 사례도 있다. | “we have seen 10 GB RAM being required for an uncompressed content stream of about 300 MB (which should not occur” <https://raw.githubusercontent.com/py-pdf/pypdf/7.3.1/docs/user/extract-text.md> | 스캔 페이지가 검색과 요약에서 빠지거나 대용량 작업이 중단된다. | 높음 | 페이지별 텍스트 품질을 판별하고 미처리 상태를 노출한다. 작업자 메모리·시간을 제한하고 OCR을 별도로 평가한다. |
| \[우리 조건에서 깨지는 지점\] Textract Core의 동기 PDF 한도는 10 MB와 1쪽이며 비동기는 500 MB와 3,000쪽이다. | “limit of 10 MB in memory. PDF and TIFF files also have a limit of 1” <https://docs.aws.amazon.com/textract/latest/dg/limits-document.html> | 여러 쪽인 고객 PDF를 동기 호출 한 번으로 처리할 수 없다. | 높음 | 외부 전송이 승인되면 비동기 작업과 실패 복구를 평가한다. |
| \[우리 조건에서 깨지는 지점\] FTS5는 BM25로 일치 행을 정렬한다. trigram 전문 검색은 유니코드 세 글자 미만인 부분 문자열에 매치하지 않는다. | “CREATE VIRTUAL TABLE tri USING fts5(a, tokenize="trigram");” <https://www.sqlite.org/fts5.html> | ‘계약’ 같은 짧은 검색어에 결과가 없을 수 있다. | 높음 | 세 글자 미만은 권한 범위 안에서 원문 부분 문자열 검색으로 분기하고 지연을 측정한다. |

<a id="tr-appendix"></a>

## 기술 부록

아래는 요약과 동일한 판단의 상세입니다. 실행하지 않은 검증을 완료된 결과로 해석하지 않습니다.

<a id="tr-decision"></a>

### 판정 원문

**권고: 검증 우선**

목적: 비공개 상용 서비스에서 검증할 PDF 처리 조합과 출시 조건 결정

적용 범위: 상용 비공개 SaaS의 고객 PDF 검색·요약

판단 기준: 입력 1 · 고정 시각 2026-12-14T04:40:48.459057Z

결정 이유: pypdf 7.3.1로 페이지를 추출하고 SQLite FTS5로 검색과 근거 문장 발췌를 시험한다. 두 프로젝트의 공개 조건은 유망하다. PyMuPDF의 무료 서버 통합은 공급사 공개 조건과 충돌한다. 스캔 누락과 두 글자 검색 실패를 먼저 점검한다.

### 조건과 가정

- 요구: 상용 SaaS에서 자사 소스를 공개하지 않는다. (사용자 진술; 확정 값; 명시됨).
- 요구: 고객 업로드 PDF의 요약과 검색을 제공한다. (사용자 진술; 확정 값; 명시됨).
- **확인 전 가정**: 외부 전송 없이 서버에서 처리하고 기존 인증과 검색 저장소를 우선 검토한다. 확인 방법: 운영팀과 저장소·권한·서버 구성을 확인한다.
- **확인 전 가정**: 텍스트 PDF와 페이지 근거가 있는 발췌 요약·키워드 검색부터 시험한다. 확인 방법: 대표 문서와 기대 답변을 확보하고 OCR·생성 필요성과 목표 비용·지연을 확정한다.

가정 이유: 기술 스택과 외부 전송 허용 여부가 미정이다.

가정 이유: 스캔 비중, 언어, 생성 요약 필요성, 부하와 예산은 미정이다.

### 기능별 선택 상세

<a id="tr-choice-1"></a>

#### C1 · 페이지 추출

방안: 수정하여 활용; 후보: pypdf

재사용 범위: pypdf 7.3.1의 페이지별 extract\_text를 사용한다.

변경 범위: 네트워크가 차단된 제한 작업자에서 실행하고 빈 페이지·깨진 글자·암호 문서는 실패 또는 검토 대상으로 구분한다.

통합 작업: 업로드 권한과 크기를 확인하고 재시도 시 같은 문서 버전의 중복 색인을 막는다.

검증: 글꼴·다단·표·혼합 스캔의 원문 순서와 누락을 대조한다.

선택 이유: 비공개 운영을 검토하기 좋은 조건이며 관리형 전송을 피할 수 있다. 품질이 부족하면 상용 PyMuPDF와 비교한다.

비교 상태: 잠정 판단. 조사 범위: 비공개 운영을 검토하기 좋은 조건이며 관리형 전송을 피할 수 있다. 품질이 부족하면 상용 PyMuPDF와 비교한다.

비교 근거: pypdf 7.3.1은 수정·재배포를 허용하며 소스·바이너리 재배포 시 고지와 면책문 보존, 무단 보증 표시 금지를 규정한다.; extract\_text는 콘텐츠 스트림을 따르며 읽기 순서를 보장하지 않는다. 테스트 하나는 정상 리소스의 특정 문구를 검사한다.; 이미지뿐인 페이지는 추출문이 비거나 매우 짧을 수 있다. 전체 스트림 처리 시 비압축 약 300 MB에 RAM 10 GB가 필요했던 사례도 있다.; 이슈 #4113은 특정 글꼴에서 단어가 갈라지는 현상을 보고했고 PR #4124가 해당 수정을 명시했다.; PyMuPDF는 AGPL과 상용 라이선스를 제공한다. Artifex는 서버 애플리케이션의 소스 공개 조건을 충족할 수 없으면 상용 계약이 필요하다고 안내한다.; DocLayNet 6개 문서 범주에서 10개 도구를 비교한 논문은 일반 텍스트 추출에서 PyMuPDF와 pypdfium의 강점을 보고했다.; Textract Core의 동기 PDF 한도는 10 MB와 1쪽이며 비동기는 500 MB와 3,000쪽이다.

- 비교 한계: 고객 표본과 기존 시스템의 실제 구성은 미확인이다.

<a id="tr-choice-2"></a>

#### C2 · 검색과 발췌 요약

방안: 수정하여 활용; 후보: SQLite FTS5

재사용 범위: 기존 인증과 저장소를 우선 확인하고 동등한 검색 기능이 없으면 SQLite FTS5를 시험한다.

변경 범위: 문장을 행으로 저장한다. 제목과 반복 핵심어를 질의로 삼아 BM25 상위 문장의 중복을 제거하고 원문 순으로 페이지와 함께 제시한다.

통합 작업: 세 글자 미만은 허가된 원문에서 직접 찾는다. 조회와 인용 시 권한과 최신 버전을 다시 확인하고 삭제 시 색인·요약 캐시도 폐기한다.

검증: 첫 세 문장 발췌와 단순 문자열 검색을 기준으로 핵심 조건 보존과 정답 페이지 순위를 비교한다.

선택 이유: 추가 모델 없이 출처를 검토할 수 있다. 생성 요약이나 의미 검색이 필수라면 재선정한다.

비교 상태: 잠정 판단. 조사 범위: 추가 모델 없이 출처를 검토할 수 있다. 생성 요약이나 의미 검색이 필수라면 재선정한다.

비교 근거: SQLite 저자들은 코드와 문서를 퍼블릭 도메인으로 제공한다고 밝힌다.; FTS5는 BM25로 일치 행을 정렬한다. trigram 전문 검색은 유니코드 세 글자 미만인 부분 문자열에 매치하지 않는다.

- 비교 한계: 고객 표본과 기존 시스템의 실제 구성은 미확인이다.

### 후보를 선택하거나 제외한 이유

- **선택 · pypdf** (관련 기능: 페이지 추출): 비공개 서비스용 텍스트 추출 시험에 채택한다.
  판단 근거: pypdf 7.3.1은 수정·재배포를 허용하며 소스·바이너리 재배포 시 고지와 면책문 보존, 무단 보증 표시 금지를 규정한다.; extract\_text는 콘텐츠 스트림을 따르며 읽기 순서를 보장하지 않는다. 테스트 하나는 정상 리소스의 특정 문구를 검사한다.; 이미지뿐인 페이지는 추출문이 비거나 매우 짧을 수 있다. 전체 스트림 처리 시 비압축 약 300 MB에 RAM 10 GB가 필요했던 사례도 있다.
- **선택 · SQLite FTS5** (관련 기능: 검색과 발췌 요약): 로컬 검색과 근거 문장 선별을 함께 시험한다.
  판단 근거: SQLite 저자들은 코드와 문서를 퍼블릭 도메인으로 제공한다고 밝힌다.; FTS5는 BM25로 일치 행을 정렬한다. trigram 전문 검색은 유니코드 세 글자 미만인 부분 문자열에 매치하지 않는다.
- **제외 · PyMuPDF** (관련 기능: 페이지 추출): 품질상 이점이 있을 수 있지만 무료 경로는 공급사 공개 조건과 충돌한다.
  판단 근거: PyMuPDF는 AGPL과 상용 라이선스를 제공한다. Artifex는 서버 애플리케이션의 소스 공개 조건을 충족할 수 없으면 상용 계약이 필요하다고 안내한다.; DocLayNet 6개 문서 범주에서 10개 도구를 비교한 논문은 일반 텍스트 추출에서 PyMuPDF와 pypdfium의 강점을 보고했다.
- **추가 확인 · Amazon Textract Core** (관련 기능: 페이지 추출): 외부 전송 승인과 여러 쪽 처리 방식이 미정이다.
  판단 근거: Textract Core의 동기 PDF 한도는 10 MB와 1쪽이며 비동기는 500 MB와 3,000쪽이다.

<a id="tr-actions"></a>

### 다음 행동 상세

<a id="tr-action-1"></a>

#### A1 · 허용

실제 빌드의 라이브러리·확장·고지와 문서 처리 권한을 점검한다. OCR·모델 추가 시 가중치와 데이터 조건도 확인한다.

완료 기준: 자사 소스 공개 의무와 미확정 권리가 없고 필요한 고지를 반영한다.

담당: 법무·배포 담당; 선행: 없음

<a id="tr-action-2"></a>

#### A2 · 허용

허가된 서로 다른 문서로 언어·표·다단·글꼴·스캔별 정답 페이지와 필수 문장을 표시한다. 추출, 검색, 요약 단계별 누락을 구분한다.

완료 기준: 제안 기준은 정답 페이지 상위 5개 적중률 95% 이상, 필수 조건 왜곡과 근거 없는 문장 0건, 단순 기준선 이상이다. 미처리 페이지를 모두 알리고 발췌 방식과 지원 범위를 제품 담당자가 승인해야 한다.

담당: 제품·품질 담당; 선행: 없음

<a id="tr-action-3"></a>

#### A3 · 허용

대형·암호·손상 파일과 동시 업로드, 두 테넌트의 권한 회수·삭제·재시도를 시험한다. 업로드부터 검색·요약 준비까지 p95와 월비용을 측정한다.

완료 기준: 무권한 노출·삭제 후 잔존 결과·중복 색인 0건이며 격리 작업이 제한 내 종료되고 사전에 합의한 지연·비용 상한을 지킨다.

담당: 서비스 운영 담당; 선행: 없음

<a id="tr-action-4"></a>

#### A4 · 진행 조건 통과 후

검증된 범위에서 고객 대상 서비스를 개시한다.

완료 기준: 세 검증을 모두 통과한다.

담당: 제품 책임자; 선행: [A1](#tr-action-1), [A2](#tr-action-2), [A3](#tr-action-3)

### 진행 조건 상세

<a id="tr-gate-1"></a>

#### G1

조건: 비공개 운영 권리가 확인됐는가?

통과 기준: 자사 소스 공개 의무와 미확정 권리가 없고 필요한 고지를 반영한다.

미충족 시: 문제 의존성을 교체하거나 상용 권리를 확보하고 재심사한다.

검증 행동: [A1](#tr-action-1); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 상용 SaaS에서 자사 소스를 공개하지 않는다.

<a id="tr-gate-2"></a>

#### G2

조건: 요약과 검색이 대표 문서에서 유용한가?

통과 기준: 제안 기준은 정답 페이지 상위 5개 적중률 95% 이상, 필수 조건 왜곡과 근거 없는 문장 0건, 단순 기준선 이상이다. 미처리 페이지를 모두 알리고 발췌 방식과 지원 범위를 제품 담당자가 승인해야 한다.

미충족 시: 스캔이 필요하면 OCR을 별도 검증한다. 읽기 순서가 문제면 상용 PyMuPDF를 대조하고 생성 요약이 필요하면 모델 조건부터 재검토한다.

검증 행동: [A2](#tr-action-2); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 고객 업로드 PDF의 요약과 검색을 제공한다.

<a id="tr-gate-3"></a>

#### G3

조건: 권한과 처리 한도를 지키는가?

통과 기준: 무권한 노출·삭제 후 잔존 결과·중복 색인 0건이며 격리 작업이 제한 내 종료되고 사전에 합의한 지연·비용 상한을 지킨다.

미충족 시: 출시를 보류하고 색인 분리, 동시성 제한과 기존 검색 인프라 활용을 재평가한다.

검증 행동: [A3](#tr-action-3); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 고객 업로드 PDF의 요약과 검색을 제공한다.

### 위험과 미확인 상세

<a id="tr-issue-1"></a>

#### U1 · 비공개 운영 권리가 확인됐는가?

영향: 진행을 막음; 이유: 확인 전 고객 배포를 보류한다.

후속 행동: [A1](#tr-action-1)

<a id="tr-issue-2"></a>

#### U2 · 요약과 검색이 대표 문서에서 유용한가?

영향: 진행을 막음; 이유: 확인 전 고객 배포를 보류한다.

후속 행동: [A2](#tr-action-2)

<a id="tr-issue-3"></a>

#### U3 · 권한과 처리 한도를 지키는가?

영향: 진행을 막음; 이유: 확인 전 고객 배포를 보류한다.

후속 행동: [A3](#tr-action-3)

<a id="tr-revisit"></a>

### 결론을 바꿀 조건

- 스캔·생성 요약·의미 검색이 필수이거나 외부 전송 또는 상용 계약이 허용되면 후보를 다시 비교한다.

<a id="tr-limitations"></a>

### 조사·실행 범위

- GitHub 고정 태그 코드·테스트·설정, 이슈와 수정 PR, 공급사·SQLite·AWS 문서와 논문 초록을 조사했다. 호스트 발췌를 가져왔고 코어가 원문 일치를 보증하지 않는다. PyMuPDF 문서 직접 요청은 403으로 GitHub와 Artifex 안내를 사용했다.
- Docker 부재로 격리 실험과 테스트를 실행하지 않았다. 고객 표본·부하·예산·기존 시스템은 미확인이다. 모델과 학습 데이터는 시범안에 포함하지 않았다. 자체 검토이며 법률 승인이나 독립 검증은 아니다.

<a id="tr-papers"></a>

### 논문 근거

- **P1** <https://arxiv.org/abs/2410.09871>
  쓴 이유: DocLayNet 6개 문서 범주에서 10개 도구를 비교한 논문은 일반 텍스트 추출에서 PyMuPDF와 pypdfium의 강점을 보고했다.
  인용 수: 기록 없음
  공식 구현: 확인 못 함

<a id="tr-evidence"></a>

### 핵심 근거

- pypdf 7.3.1은 수정·재배포를 허용하며 소스·바이너리 재배포 시 고지와 면책문 보존, 무단 보증 표시 금지를 규정한다. — 적용 조건: 기본 패키지의 BSD 3개 조항
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/7.3.1/LICENSE> · normalized characters 0:849 · imported\_host\_record
- extract\_text는 콘텐츠 스트림을 따르며 읽기 순서를 보장하지 않는다. 테스트 하나는 정상 리소스의 특정 문구를 검사한다. — 적용 조건: 7.3.1의 페이지 추출
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/7.3.1/pypdf/_page.py> · normalized characters 0:933 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/7.3.1/tests/test_page.py> · normalized characters 0:326 · imported\_host\_record
- 이미지뿐인 페이지는 추출문이 비거나 매우 짧을 수 있다. 전체 스트림 처리 시 비압축 약 300 MB에 RAM 10 GB가 필요했던 사례도 있다. — 적용 조건: 7.3.1 문서의 페이지 처리 주의사항
  출처: <https://raw.githubusercontent.com/py-pdf/pypdf/7.3.1/docs/user/extract-text.md> · normalized characters 0:698 · imported\_host\_record
- 이슈 #4113은 특정 글꼴에서 단어가 갈라지는 현상을 보고했고 PR #4124가 해당 수정을 명시했다. — 적용 조건: Linux 기본 모드, /Encoding 없는 일부 TrueType 부분 글꼴, 보고 범위 6.16.0~6.19.0
  출처: <https://api.github.com/repos/py-pdf/pypdf/issues/4113> · normalized characters 0:675 · imported\_host\_record
  출처: <https://api.github.com/repos/py-pdf/pypdf/pulls/4124> · normalized characters 0:1060 · imported\_host\_record
- PyMuPDF는 AGPL과 상용 라이선스를 제공한다. Artifex는 서버 애플리케이션의 소스 공개 조건을 충족할 수 없으면 상용 계약이 필요하다고 안내한다. — 적용 조건: Artifex가 안내한 서버 통합 형태
  출처: <https://raw.githubusercontent.com/pymupdf/PyMuPDF/main/README.md> · normalized characters 0:532 · imported\_host\_record
  출처: <https://artifex.com/licensing/> · normalized characters 0:345 · imported\_host\_record
- DocLayNet 6개 문서 범주에서 10개 도구를 비교한 논문은 일반 텍스트 추출에서 PyMuPDF와 pypdfium의 강점을 보고했다. — 적용 조건: arXiv 2410.09871 초록의 비교
  출처: <https://arxiv.org/abs/2410.09871> · normalized characters 0:841 · imported\_host\_record
- Textract Core의 동기 PDF 한도는 10 MB와 1쪽이며 비동기는 500 MB와 3,000쪽이다. — 적용 조건: AWS 공개 처리 한도
  출처: <https://docs.aws.amazon.com/textract/latest/dg/limits-document.html> · normalized characters 0:332 · imported\_host\_record
- SQLite 저자들은 코드와 문서를 퍼블릭 도메인으로 제공한다고 밝힌다. — 적용 조건: SQLite 자체
  출처: <https://sqlite.org/copyright.html> · normalized characters 0:281 · imported\_host\_record
- FTS5는 BM25로 일치 행을 정렬한다. trigram 전문 검색은 유니코드 세 글자 미만인 부분 문자열에 매치하지 않는다. — 적용 조건: FTS5 trigram MATCH 사용 시
  출처: <https://www.sqlite.org/fts5.html> · normalized characters 0:365 · imported\_host\_record
  출처: <https://www.sqlite.org/fts5.html> · normalized characters 0:1661 · imported\_host\_record

### 요구조건 평가

| 요구 | 대상 | 결과 | 판단 근거 |
|---|---|---|---|
| 상용 SaaS에서 자사 소스를 공개하지 않는다. | pypdf | pass | 기본 라이브러리의 명시 조건에서 자사 소스 공개 요구를 찾지 못했다. |
| 상용 SaaS에서 자사 소스를 공개하지 않는다. | SQLite FTS5 | pass | SQLite 자체의 공개 선언은 비공개 사용과 양립할 근거가 된다. |
| 상용 SaaS에서 자사 소스를 공개하지 않는다. | PyMuPDF | fail | 공급사의 AGPL 서버 안내와 자사 비공개 조건이 충돌한다. |
| 고객 업로드 PDF의 요약과 검색을 제공한다. | pypdf | unknown | 추출 품질과 이미지 페이지 처리가 검증되지 않았다. |
| 고객 업로드 PDF의 요약과 검색을 제공한다. | SQLite FTS5 | unknown | 검색 순위 기능만으로 발췌 품질과 짧은 질의의 성공을 보장할 수 없다. |
| 상용 SaaS에서 자사 소스를 공개하지 않는다. | pypdf 7.3.1 + SQLite FTS5로 페이지 검색과 발췌 요약 검증 | unknown | 기본 구성은 유망하지만 실제 배포 의존성과 고지 검토가 남았다. |
| 고객 업로드 PDF의 요약과 검색을 제공한다. | pypdf 7.3.1 + SQLite FTS5로 페이지 검색과 발췌 요약 검증 | unknown | 문장 순서, 짧은 질의, 스캔 누락, 권한 격리 및 전체 지연을 실측해야 한다. |

### 실험 관측

이번 판단 자료에 실제 실험 실행 기록 없음.

### 검토 기록

- semantic: accept · host_self_review · BSD 원문
- semantic: accept · host_self_review · 7.3.1 함수와 정상 경로 테스트
- semantic: accept · host_self_review · 이미지와 메모리
- semantic: accept · host_self_review · 이슈와 후속 PR
- semantic: accept · host_self_review · PyMuPDF 조건
- semantic: accept · host_self_review · 논문 적용성
- semantic: accept · host_self_review · 관리형 한도
- semantic: accept · host_self_review · SQLite의 공개 선언
- semantic: accept · host_self_review · FTS5 동작
- semantic: accept · host_self_review · pypdf 공개 의무
- semantic: accept · host_self_review · SQLite 권리
- semantic: accept · host_self_review · 추출 적합성
- semantic: accept · host_self_review · 검색과 요약 적합성
- semantic: accept · host_self_review · 조합의 상용 조건
- semantic: accept · host_self_review · 조합의 기능
- decision: accept · host_self_review · 두 필수 조건과 허용 범위
- counterevidence: accept · host_self_review · 대안과 반례, 전체 경로
- semantic: accept · host_self_review · PyMuPDF 무료 서버 통합의 적합성

고정된 판단·근거·검토 상태에서 생성한 보고서입니다. 형식 검사는 사실의 정확성이나 독립 검증 완료를 의미하지 않습니다.
