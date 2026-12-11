# 구현·검증 상태

기준일: 2026-12-11 (Asia/Seoul). 현재 개발 릴리스는 **v0.1.0**이다.

## 완료 기준별 상태

| 축 | 확인한 범위 | 남은 검증 |
|---|---|---|
| 구현·계약 | 18개 작업 연결. Ubuntu·Windows·macOS 각 285개 통과. 별도 실제 Docker 3개 통과. CLI와 MCP stdio 통합 확인 | 실제 업무 자료와 운영 환경의 검증 |
| 설치·패키지 | 세 OS의 깨끗한 wheel 환경에서 CLI·저장·세 호스트용 Skill 설치/제거·등록된 실행 명령 확인 | 각 호스트가 실제 모델 세션에서 도구를 사용하는지 확인 |
| 실제 에이전트 사용 | 현재 개발 에이전트의 공개 자료 검토 1건에서 조사·판단·보고서·재개·동일 재출력 확인 | Codex·Claude Code·Antigravity의 실제 세션 |
| 독립 다분야 품질 | 16개 공개 개발 과제, 평가 입력·분모·누락·변형·통계 코드 구현 | 독립 고정 48과제, 반복 실행, 독립 검토 |
| 경쟁 비교·우세 | 동일 호스트의 P/S/F 및 외부 제품 비교를 기록하고 판정하는 코드 구현 | 실제 비교 결과와 사전 정의한 우세 기준 충족 |

개발 예제, 합성 fixture, 계약 검사 통과를 실모델 품질이나 경쟁 우세로 해석하지 않는다. 정식 1.0.0의 완료 판정은 위 축을 모두 확인한 뒤 한다. 구체적인 동작과 개발 관측은 [검증 기록](validation/2026-12-11-development.md)에 남긴다.

## 실제 확인한 동작

- 실제 SQLite에 조건·출처·주장·조합·검토·결정을 저장한다. 입력 버전 충돌과 같은 요청의 재실행을 처리한다.
- 새로운 중요 근거, 조건 변경, 해결되지 않은 재검토가 있으면 기존 승인을 재사용하지 않는다.
- Markdown·HTML·JSON이 같은 고정 보고서 자료를 사용하고, 조건을 바꾼 뒤에도 과거 보고서는 같은 내용으로 재출력된다.
- 실제 CLI와 MCP SDK stdio 프로세스가 같은 저장 상태를 이어 읽는다. 이는 호스트 모델 연결 검사와 별개다.
- 설치기가 가상환경의 실행 파일을 유지하며, 자신의 항목만 설치·갱신·제거하고 사용자 변경을 보호한다.
- 모의 실행 계약 테스트와 실제 프로세스 간 취소·소유자 상태 검사를 수행한다. 실제 컨테이너 실행은 별도 CI 항목이다.
- 평가 기록이 없으면 `not_run`이며, 누락된 실행·검토나 분모가 없는 항목은 통과가 되지 않는다.

## 환경에서 확인한 제한

1. **실제 호스트:** 설치된 Codex CLI 0.172.0-alpha.2는 이 실행 환경의 읽기 전용 파일시스템 때문에 app-server 초기화에서 종료했다. MCP 호출 전에 막혔고, 문서화된 임시 상태·로그 경로 설정으로도 해결되지 않았다. Claude Code와 Antigravity 세션은 미실행이다. [호스트 기록](../hosts/compatibility.json)
2. **직접 공개 수집:** 이 실행 환경에서 공개 도메인의 직접 DNS 조회가 실패했다. 코어는 `source_unavailable`을 기록했다. 호스트가 실제 읽은 자료를 가져오는 경로는 `imported_host_record`로 별도 표시한다.
3. **실험 실행:** 로컬 개발 환경에는 Docker 실행 파일이 없어 실제 컨테이너 검사는 3개 건너뛰었다. GitHub의 별도 Ubuntu 실제 Docker 작업에서는 성공 측정·기준 미달·실행 중 취소와 컨테이너 정리를 모두 확인했다. 이 결과가 과제별 실험의 타당성이나 사용자 장치의 실행 성공을 뜻하지는 않는다.
4. **자료 조사 범위:** 공개 카탈로그의 접근성과 제한은 공급자·환경에 따라 달라진다. 비인증 GitHub 전역 코드 검색을 제공한다고 주장하지 않는다. arXiv 호출 간격과 재시도 상태는 프로세스 단위이며 여러 CLI 프로세스의 호출 간격은 호출자가 조율해야 한다.
5. **의미 판단:** 호스트의 자체 검토는 자체 검토로 기록한다. 라이선스 적합성, 논문의 적용 가능성, 원문의 의미를 형식 검사만으로 확정하지 않는다.
6. **검색 문맥:** 원문 내 키워드와 필수 문맥의 묶음을 이용한다. 벡터 임베딩 모델이나 의미적 완전성을 전제로 하지 않는다.

## 재현 명령

```bash
uv sync --locked --all-groups
uv run --locked ruff check .
uv run --locked pytest -q
uv run --locked python -m build --wheel --no-isolation --outdir dist
uv run --locked python scripts/ci/verify_wheel.py --dist-dir dist
uv run --locked python -m technical_review.evaluation evaluate --manifest evals/development/manifest.json
```

GitHub CI는 Ubuntu·Windows·macOS에서 계약/패키지를 검사하고, 별도 Ubuntu 작업에서 실제 고정 이미지의 실행·기준 미달·취소·컨테이너 정리를 확인한다. 버전 태그는 이 작업들이 성공한 명시적 버전에만 붙는다. CI 성공도 세 호스트 모델 세션이나 독립 품질 평가를 대신하지 않는다.

버전 전 통합 검증은 [성공한 실행 #3](https://github.com/studylida/BISTelligence-AI-Contest/actions/runs/48717603298)에 있다. 각 버전의 검사와 태그 생성은 [워크플로 기록](https://github.com/studylida/BISTelligence-AI-Contest/actions/workflows/quality.yml)에서 확인한다.
