# 시연 결과물

2026-12-14에 실제로 실행한 결과입니다. 검토는 Codex CLI(gpt-6.3-astra, medium)가 이 저장소의 Skill을 따라 수행했고, 보고서는 코어가 고정 스냅샷에서 생성했습니다.

| 폴더 | 내용 |
|---|---|
| [integrated-sensor](integrated-sensor/) | 아이디어와 PoC 데이터를 함께 검토: 센서 기반 불량 예측 서비스 제안 + SECOM CSV |
| [pdf-saas](pdf-saas/report.md) | 고객 PDF 요약·검색 기능을 상용 비공개 SaaS에 추가하는 검토 (AGPL 함정) |
| [manual-qa](manual-qa/report.md) | 사내 한국어 매뉴얼·점검표 Q&A 검토 |
| [secom-data-check](secom-data-check/) | `tech-review data-check` 출력, 독립 재계산·심화 분석 스크립트, 데이터 다운로드 스크립트 |
| [baseline](baseline/comparison.md) | 같은 요청을 스킬 없이 물은 답과 비교표 |

센서 통합 사례는 Codex가 검토를 마친 뒤에 `rank_stability` 검사가 추가되었습니다. 그래서 같은 케이스를 이어서, 새 버전 `data-check`의 출력 한 줄을 출처로 가져와 함정 1건을 추가했습니다. 판정을 다시 제출하고 필수 검토(호스트 자체 검토로 표시)를 거쳐 보고서를 다시 내보냈습니다.

## 데이터 출처

SECOM: McCann, M. & Johnston, A. (2008). SECOM [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C54305 — CC BY 4.0.
원본 데이터는 저장소에 포함하지 않습니다. [download_secom.py](secom-data-check/download_secom.py)로 받아 CSV로 변환하면 출력의 SHA-256(`495e7b91…`)과 같은 파일이 만들어집니다.

## 심화 분석 재현

[analyze_secom.py](secom-data-check/analyze_secom.py)는 README의 보조 사례(변수 선택 후 교차검증 누수)와 상관계수 기준 순위 변화를 계산합니다. numpy, pandas, scipy, scikit-learn이 필요하며 프로젝트 의존성에는 넣지 않았습니다.

```bash
python secom-data-check/download_secom.py data
python secom-data-check/analyze_secom.py data/secom.csv
```

`data-check`는 순위를 단변수 AUC(순위 기반)로 매기고, 분석 스크립트는 피어슨 상관계수로 매깁니다. 그래서 s059의 후반부 순위가 112위(AUC)와 66위(상관계수)로 다르지만, 전반부 1위가 후반부에 상위권에서 사라진다는 결론은 같습니다.
