# 시연 결과물

## 2026년 12월 15일 AI Skills 시연

[Idea Grill의 가상 제조 사례](idea-grill.md)에서 관계와 단위를 정하는 과정을 볼 수 있습니다. [검색 결정 메모](search-decision.md)에는 가상 매뉴얼 실험과 조건이 바뀐 뒤의 판단을 담았습니다. 저장소 루트에서 아래 두 파일을 실행하세요. Python 표준 라이브러리와 FTS5 trigram을 지원하는 SQLite가 필요하며 인터넷은 필요 없습니다.

```powershell
python -B -X utf8 examples/search_demo.py
python -B -X utf8 examples/search_limits.py
```

## 이전 코어 시연

2026-12-14에 실제로 실행한 결과입니다. 검토는 Codex CLI(gpt-6.3-astra, medium)가 이 저장소의 Skill을 따라 수행했고, 보고서는 코어가 고정 스냅샷에서 생성했습니다.

| 폴더 | 내용 |
|---|---|
| [integrated-sensor](integrated-sensor/) | 아이디어와 PoC 데이터를 함께 검토: 센서 기반 불량 예측 서비스 제안 + SECOM CSV |
| [pdf-saas](pdf-saas/report.md) | 고객 PDF 요약·검색 기능을 상용 비공개 SaaS에 추가하는 검토 (AGPL 함정) |
| [manual-qa](manual-qa/report.md) | 사내 한국어 매뉴얼·점검표 Q&A 검토 |
| [secom-data-check](secom-data-check/) | `tech-review data-check` 출력, 독립 재계산·심화 분석 스크립트, 데이터 다운로드 스크립트 |
| [baseline](baseline/comparison.md) | 같은 요청을 스킬 없이 물은 답과 비교표 |

센서 통합 사례는 적대적 검토로 `data-check`를 고친 뒤(순위 안정성은 무작위 분할 기준선과 비교, 정보성 결측은 BH 보정 후 남는 것만 함정으로) 새 케이스로 다시 실행한 결과입니다. Codex가 현재 버전 `data-check`를 직접 돌리고 그 출력만 함정으로 기록했습니다. 첫 실행은 판정 제출 중 Codex 자신의 입력 실수로 멈춰서, 같은 케이스를 이어서 판정·필수 자체 검토·내보내기를 마쳤습니다(토큰 63,480 + 53,270, 권한 문제로 멈춘 재시도 30,382).

## 데이터 출처

SECOM: McCann, M. & Johnston, A. (2008). SECOM [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C54305 — [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). 변경 사항: 두 원본 파일을 한 CSV로 합치고, 라벨을 불량=1·정상=0으로, 시각을 ISO 8601로, `NaN`을 빈 칸으로 바꾸고, 센서 열에 `s000`~`s589` 이름을 붙였습니다.
원본 데이터는 저장소에 포함하지 않습니다. [download_secom.py](secom-data-check/download_secom.py)로 받아 CSV로 변환하면 출력의 SHA-256(`495e7b91…`)과 같은 파일이 만들어집니다.

## 심화 분석 재현

[analyze_secom.py](secom-data-check/analyze_secom.py)는 README의 보조 사례(변수 선택 후 교차검증 누수)와 상관계수 기준 순위 변화를 계산합니다. numpy, pandas, scipy, scikit-learn이 필요하며 프로젝트 의존성에는 넣지 않았습니다. 2026-12-14 실행 출력과 패키지 버전은 [analyze-output.txt](secom-data-check/analyze-output.txt)에 있습니다. 저장소 최상위 폴더에서 실행합니다.

```powershell
uv run python examples/secom-data-check/download_secom.py data
uv run --with numpy --with pandas --with scipy --with scikit-learn python examples/secom-data-check/analyze_secom.py data/secom.csv
```

`data-check`는 순위를 단변수 AUC(순위 기반)로 매기고, 분석 스크립트는 피어슨 상관계수로 매깁니다. 그래서 s059의 후반부 순위가 112위(AUC)와 66위(상관계수)로 다르지만, 전반부 1위가 후반부에 상위권에서 사라진다는 결론은 같습니다.
