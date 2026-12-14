# 상용 SaaS용 PDF 처리 오픈소스 선정 검토

## 1. 결론

**Apache PDFBox + Tesseract OCR + PostgreSQL(pgvector) 조합을 추천합니다.**

고객이 업로드한 PDF를 서버에서 처리하고 자사 서비스의 소스코드를 공개하지 않는다는 조건을 우선했습니다. 별도 상용 라이선스 구매 없이 시작할 수 있고, 고객 문서를 자체 인프라에서 처리할 수 있는 구성입니다.

### 최종 추천 기술 스택

| 영역 | 추천 오픈소스 | 라이선스 | 상용·비공개 적합성 |
|---|---|---|---|
| PDF 파싱 및 텍스트 추출 | [Apache PDFBox](https://pdfbox.apache.org/) | Apache 2.0 | ✅ 적합 |
| PDF 이미지 변환 | [Apache PDFBox](https://pdfbox.apache.org/) | Apache 2.0 | ✅ 적합 |
| 스캔 문서 OCR | [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) | Apache 2.0 | ✅ 적합 |
| 한글·영문 OCR 데이터 | [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) | Apache 2.0 | ✅ 적합 |
| 다국어 임베딩 | [BGE-M3](https://huggingface.co/BAAI/bge-m3) | MIT | ✅ 적합 |
| 문서 요약 및 질의응답 | [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) | Apache 2.0 | ✅ 적합 |
| 데이터베이스 | [PostgreSQL](https://www.postgresql.org/about/licence/) | PostgreSQL License | ✅ 적합 |
| 벡터 검색 | [pgvector](https://github.com/pgvector/pgvector/blob/master/LICENSE) | PostgreSQL License | ✅ 적합 |

위 평가는 각 프로젝트와 명시된 모델의 라이선스를 기준으로 합니다. 실제 배포에 포함되는 하위 의존성과 컨테이너 이미지까지 검증한 결과는 아닙니다.

---

## 2. PDF 라이브러리 선정

### 1순위 — Apache PDFBox

현재 요구사항에서 가장 먼저 선택할 라이브러리입니다.

- Java 기반 PDF 처리 라이브러리입니다.
- PDF 텍스트와 메타데이터를 추출할 수 있습니다.
- PDF 페이지를 이미지로 변환할 수 있습니다.
- Apache 2.0 라이선스로 상용 비공개 서비스에 적용하기 좋습니다.
- 별도 PDF 렌더링 엔진을 추가하지 않고 OCR과 연계할 수 있습니다.

공식 다운로드 페이지에서 확인한 3.x 버전은 **3.0.8**입니다. 도입 시점에 보안 패치를 다시 확인하고 버전을 고정하는 것을 권장합니다.

출처: [Apache PDFBox 공식 홈페이지](https://pdfbox.apache.org/), [공식 다운로드](https://pdfbox.apache.org/download.html)

#### 단점과 주의사항

PDF는 문서의 논리적 읽기 순서를 보장하지 않습니다. 따라서 다음과 같은 문서에서는 추출 품질이 떨어질 수 있습니다.

- 2단으로 작성된 논문
- 복잡한 표가 포함된 보고서
- 한글 폰트 인코딩이 비표준인 문서
- 이미지로만 구성된 스캔 문서

PDFBox 공식 FAQ에서도 텍스트 추출 순서와 문자 인코딩 문제를 설명하고 있습니다.

출처: [PDFBox 공식 FAQ](https://pdfbox.apache.org/3.0/faq.html)

### 2순위 — Tesseract OCR

PDFBox가 추출하지 못하는 이미지 기반 문서를 처리하기 위한 보완재입니다.

한국어와 영어가 섞인 문서를 고려해 `kor+eng` 구성을 추천합니다.

| 학습 데이터 | 특징 | 권장 용도 |
|---|---|---|
| tessdata_fast | 처리 속도가 빠름 | 기본 서비스 |
| tessdata_best | 상대적으로 정확도가 높고 느림 | 정밀 OCR이 필요한 문서 |

출처: [Tesseract 공식 학습 데이터 설명](https://github.com/tesseract-ocr/tessdoc/blob/main/Data-Files.md), [한국어 학습 데이터](https://github.com/tesseract-ocr/tessdata_fast)

모든 페이지에 OCR을 적용하면 처리 비용이 커지고 원본 텍스트보다 정확도가 낮아질 수 있습니다. **페이지별로 텍스트 추출 품질을 판단해 필요한 경우에만 OCR을 실행**하는 방식을 권장합니다.

---

## 3. 라이선스 때문에 주의해야 할 라이브러리

이번 프로젝트에서 가장 중요한 검토 항목입니다.

| 라이브러리 | 라이선스 | 판단 |
|---|---|---|
| Apache PDFBox | Apache 2.0 | ✅ 추천 |
| Tesseract | Apache 2.0 | ✅ 추천 |
| PyMuPDF | AGPL / 상용 | ⚠️ 상용 계약 없이 채택 보류 |
| MuPDF | AGPL / 상용 | ⚠️ 상용 계약 없이 채택 보류 |
| Ghostscript | AGPL / 상용 | ⚠️ 의존성으로 포함되는 경우도 검토 |

출처: [PyMuPDF 공식 라이선스](https://pymupdf.readthedocs.io/en/latest/about.html), [Artifex 공식 라이선스 정책](https://artifex.com/licensing/)

### AGPL은 특히 주의해야 합니다

AGPL은 상업적 사용 자체를 금지하지 않습니다. 다만 AGPL 프로그램을 수정해 네트워크 서비스로 제공하는 경우 제13조에 따라 원격 사용자에게 해당 버전의 대응 소스코드를 제공해야 하는 의무가 발생할 수 있습니다.

자사 코드까지 공개 대상에 포함되는지는 결합 방식과 수정 여부 등에 따라 달라집니다.

다음과 같은 판단은 위험합니다.

- SaaS이므로 소스 공개 의무가 무조건 없다고 판단하는 것
- 별도 프로세스나 Docker 컨테이너로 분리하면 무조건 해결된다고 판단하는 것
- 오픈소스 라이브러리를 직접 수정하지 않았으므로 모든 의무가 사라진다고 판단하는 것

출처: [GNU AGPL v3 전문 및 제13조](https://choosealicense.com/licenses/agpl-3.0/)

**소스 비공개가 필수 사업 조건이라면 AGPL 구성요소를 기본 설계에서 제외하는 것이 합리적입니다.** 꼭 사용해야 한다면 상용 라이선스 구매와 법무 검토를 권장합니다.

### Apache 2.0도 준수 의무가 있습니다

Apache 2.0은 자사 소스코드 공개를 일반적으로 요구하지 않지만, 소프트웨어를 재배포할 때 다음 사항을 준수해야 합니다.

- 라이선스 사본 제공
- 관련 저작권 및 고지 유지
- 수정한 파일에 변경 사실 표시
- 해당되는 NOTICE 고지 유지

향후 고객사 설치형 제품이나 Docker 이미지로 제공할 계획이 있다면 특히 중요합니다.

출처: [Apache License 2.0 제4조](https://www.apache.org/licenses/LICENSE-2.0)

### 놓치기 쉬운 하위 의존성

PDFBox 공식 문서에는 일부 이미지 형식을 지원하기 위해 별도 라이브러리가 필요하다고 명시되어 있습니다.

대표적으로 JBIG2와 JPEG 2000 이미지 지원이 있습니다.

따라서 PDFBox 자체의 라이선스만 확인하고 선택 의존성을 모두 추가하면 안 됩니다. 실제 추가하는 라이브러리의 버전과 라이선스를 개별적으로 확인해야 합니다.

출처: [PDFBox 공식 의존성 문서](https://pdfbox.apache.org/3.0/dependencies.html)

---

## 4. 추천 시스템 아키텍처

```mermaid
flowchart TD
    A[고객 PDF 업로드] --> B[파일 검증 및 격리 저장]
    B --> C[비동기 처리 큐]
    C --> D[PDFBox 페이지별 텍스트 추출]
    D --> E{텍스트 품질 양호?}
    E -->|예| H[문서 정제 및 분할]
    E -->|아니오| F[PDFBox 이미지 변환]
    F --> G[Tesseract OCR]
    G --> H
    H --> I[BGE-M3 임베딩]
    H --> J[Qwen3 문서 요약]
    I --> K[(PostgreSQL + pgvector)]
    J --> K
    L[사용자 검색 및 질문] --> M[고객사 및 문서 접근 권한 확인]
    M --> K
    K --> N[관련 문단 검색]
    N --> O[근거 기반 답변 생성]
    O --> P[답변 및 원본 페이지 표시]
```

### 핵심 설계 원칙

PDF 처리 작업은 웹 API와 분리된 비동기 워커에서 수행하는 것을 추천합니다.

문서를 분할할 때 다음 정보를 함께 보관합니다.

| 필드 | 목적 |
|---|---|
| `tenant_id` | 고객사별 데이터 격리 |
| `document_id` | 원본 문서 식별 |
| `document_version` | 문서 변경 및 재처리 관리 |
| `page_number` | 답변의 원본 페이지 표시 |
| `chunk_index` | 문단 순서 유지 |
| `content` | 추출한 텍스트 |
| `embedding` | 의미 기반 검색 |
| `extraction_method` | 일반 추출과 OCR 구분 |

특히 페이지 번호를 유지해야 AI 답변을 고객이 원본과 대조할 수 있습니다.

---

## 5. 검색 및 요약 오픈소스 선정

### 검색 — PostgreSQL + pgvector

기존에 PostgreSQL을 사용하고 있다면 우선 추천합니다.

pgvector는 벡터 유사도 검색을 지원하며 PostgreSQL의 전문 검색과 결합해 하이브리드 검색을 구현할 수 있습니다.

출처: [pgvector 공식 저장소](https://github.com/pgvector/pgvector)

검색 기능은 다음 두 가지를 결합하는 것이 좋습니다.

| 검색 방식 | 적합한 검색어 |
|---|---|
| 키워드 검색 | 계약번호, 제품코드, 설비명, 법령 번호 |
| 벡터 검색 | 계약 해지 조건, 장애 발생 원인, 유지보수 방법 |

한국어 검색 품질은 별도 검증이 필요합니다. PostgreSQL 기본 전문 검색만으로 한국어 형태소 분석 품질까지 확보된다고 가정하면 안 됩니다.

### 임베딩 — BGE-M3

- MIT 라이선스입니다.
- 100개 이상의 언어를 지원합니다.
- 다국어 문서 검색에 활용할 수 있습니다.

출처: [BGE-M3 공식 모델 카드](https://huggingface.co/BAAI/bge-m3)

한글과 영문 기술 용어가 섞여 있는 고객 문서를 대상으로 검색 정확도를 측정한 후 확정하는 것을 권장합니다.

### 요약 — Qwen3-8B

- Apache 2.0 라이선스가 명시된 모델입니다.
- 다국어 처리를 지원합니다.
- 자체 인프라에서 운영할 수 있습니다.

출처: [Qwen3-8B 공식 모델 카드](https://huggingface.co/Qwen/Qwen3-8B)

긴 PDF는 장이나 절별로 요약한 뒤 전체 요약을 생성하는 방식을 추천합니다. 요약 과정에서 금액, 날짜, 예외 조항이 누락되는지 별도로 검사해야 합니다.

모델은 아직 품질 검증 전의 추천 후보입니다. GPU 사양과 예상 동시 사용자 수가 확인되지 않았으므로 운영 비용과 처리 성능은 미확정입니다.

---

## 6. 반드시 대응해야 할 위험

### 🔴 위험 1. 고객사 간 문서 유출

멀티테넌트 SaaS에서 가장 치명적인 문제입니다.

A 고객사의 질문에 B 고객사의 문서 내용이 검색되면 안 됩니다.

- 검색 단계에서 고객사와 문서별 접근 권한을 적용합니다.
- PostgreSQL Row-Level Security를 함께 적용합니다.
- 검색 결과, 요약, 캐시에도 동일한 권한 정책을 적용합니다.
- 권한이 없는 문서가 LLM에 전달되지 않도록 합니다.

PostgreSQL에서는 테이블 소유자와 `BYPASSRLS` 권한이 있는 역할 등이 행 보안 정책을 우회할 수 있으므로 애플리케이션 계정을 분리해야 합니다.

출처: [PostgreSQL Row-Level Security 공식 문서](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)

### 🔴 위험 2. 악성 PDF에 의한 서비스 장애

PDFBox 공식 보안 문서에서도 비정상적인 PDF가 무한 루프와 과도한 자원 사용 등을 유발할 수 있다고 설명합니다.

출처: [PDFBox 공식 보안 정책 및 취약점 목록](https://pdfbox.apache.org/security.html)

다음과 같은 통제를 권장합니다.

- 업로드 용량과 페이지 수 제한
- 이미지의 최대 픽셀 수 제한
- PDF 처리 워커의 CPU와 메모리 제한
- 처리 시간 초과 시 워커 종료
- 외부 네트워크 접근 제한
- 최소 권한으로 실행
- PDF 첨부파일 자동 추출 비활성화

### 🔴 위험 3. PDF를 통한 프롬프트 인젝션

고객이 올린 PDF 내부에는 AI의 기존 지시를 무시하도록 유도하는 문장이 포함될 수 있습니다. 사람에게 보이지 않는 숨겨진 텍스트도 문제가 될 수 있습니다.

출처: [OWASP LLM Prompt Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)

문서 내용은 신뢰할 수 없는 입력으로 취급하고, 요약 모델에는 파일 시스템이나 외부 API 실행 권한을 부여하지 않는 것이 좋습니다.

### 🔴 위험 4. 고객 데이터의 외부 전송 및 삭제 누락

외부 LLM API를 사용한다면 고객과의 계약 및 개인정보 처리 조건을 먼저 확인해야 합니다.

문서 삭제 시에도 다음 데이터를 함께 삭제하거나 보존 정책에 따라 만료시켜야 합니다.

- 원본 PDF
- 렌더링 이미지와 OCR 임시 파일
- 추출한 텍스트
- 벡터 임베딩
- 생성된 요약과 검색 캐시
- 관련 로그와 백업 데이터

### 🟠 위험 5. 표와 숫자의 잘못된 요약

기술 문서나 계약서에서는 표의 열이 섞이거나 OCR 과정에서 소수점과 단위가 잘못 인식되는 문제가 치명적일 수 있습니다.

요약 결과에 원본 페이지 링크를 제공하고, 추출에 실패한 페이지가 있다면 사용자에게 알려야 합니다.

---

## 7. 도입 전 검증 체크리스트

| 검증 항목 | 권장 합격 기준 |
|---|---|
| 라이선스 | 직접·간접 의존성과 모델의 라이선스 검토 완료 |
| 보안 | 알려진 주요 취약점 조치 및 워커 격리 |
| 고객사 격리 | 다른 고객사의 검색 결과 노출 0건 |
| 한글 추출 | 실제 고객 문서에서 문자 깨짐과 누락 측정 |
| OCR | 스캔 문서의 숫자·단위·한글 인식률 측정 |
| 검색 | 정답 문단의 상위 5개 검색 결과 포함률 측정 |
| 요약 | 금액·날짜·부정문·예외 조항의 정확성 검증 |
| 출처 | 답변의 원본 페이지 추적 가능 |
| 삭제 | 원본 및 파생 데이터 삭제 검증 |
| 성능 | 페이지당 처리 시간과 문서당 원가 측정 |

최초 검증에는 실제 서비스에서 취급할 문서 유형을 반영한 50~100개의 PDF를 사용하는 것을 권장합니다.

---

## 8. 최종 의사결정

| 구분 | 결정 |
|---|---|
| PDF 처리 | **Apache PDFBox** |
| OCR | **Tesseract OCR** |
| 검색 엔진 | **PostgreSQL + pgvector** |
| 임베딩 | **BGE-M3** |
| 요약 모델 | **Qwen3-8B로 검증 시작** |
| AGPL 라이브러리 | 기본 구성에서 제외 |
| 상용 라이선스 구매 | 초기 단계에서는 불필요 |
| 자사 소스 공개 | 추천 구성의 명시된 라이선스 기준으로 불필요 |

**제 추천은 PDFBox와 Tesseract로 PDF 처리 계층을 먼저 확정하고, 검색과 요약 모델은 실제 고객 문서로 품질을 검증한 후 확정하는 것입니다.**

이 구성이 라이선스 위험, 초기 구축 비용, 고객 데이터 통제 측면에서 균형이 좋습니다. 다만 기존 백엔드 언어와 인프라가 제시되지 않아 Java 기반 PDF 처리 워커와 자체 모델 운영이 가능하다는 가정으로 선정했습니다. 상용 출시 전에는 실제 배포물 기준의 소프트웨어 구성 명세서(SBOM)와 라이선스 검토를 완료해야 합니다.