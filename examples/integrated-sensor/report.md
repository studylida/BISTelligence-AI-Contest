# 기술 검토 결정

[의사결정 요약](#tr-summary) · [함정 목록](#tr-traps) · [판정 원문](#tr-decision) · [행동과 진행 조건](#tr-actions) · [기술 근거](#tr-evidence) · [조사·실행 한계](#tr-limitations)

<a id="tr-summary"></a>

## 의사결정 요약

**권고: 검증 우선**

적용 범위: 온프레미스·유료 API 없음·개발자 2명 조건에서 기존 검사와 병행하는 경보 검증만 제안한다.

**승인 요청 범위**: 지금 할 일 3건을 승인하고, 1건은 진행 조건을 통과할 때까지 보류합니다. [할 일 목록](#tr-summary-actions)

**예상 기간·인력**: 미확인. 이 검토는 기간과 비용을 산정하지 않았습니다. 맡을 역할: 개발자 2명, 공정 담당자와 데이터 담당 개발자, 모델 담당 개발자와 품질 담당자.

**통과 기준**: 진행 조건 3개를 모두 통과해야 보류한 일을 시작합니다. [진행 조건](#tr-summary-gates)

**논문 근거**: 없음 ([이유](#tr-papers))

함정 12건이 기록되었습니다. 근거와 대응은 [함정 목록](#tr-traps)에 있습니다.

판단 기준: 입력 1 · 고정 시각 2026-12-14T05:11:38.282521Z

각 항목의 '상세' 링크에서 판단 이유, 근거, 완료 기준을 확인할 수 있습니다. 필요한 조건이 길면 여러 쪽으로 이어집니다.

### 조건과 가정

- 요구: 공정 불량 사전 예측
- 요구: 온프레미스 운영
- 요구: 유료 API 미사용
- 요구: 개발자 2명
- **확인 전 가정**: 첫 검증은 기존 검사와 병행해 내부 파일을 읽고 경보만 기록할 수 있다고 가정한다. 확인 방법: 고객에게 반출 없는 파일 접근과 조치 시간, 오경보 한도를 확인한다.

### 기능별 선택

| 기능 | 방안 | 후보 | 상세 |
|---|---|---|---|
| 시점별 입력 확정 | 수정하여 활용 | 검사 전 입력 대조 | [상세](#tr-choice-1) |
| 위험도 평가와 경보 기록 | 수정하여 활용 | scikit-learn | [상세](#tr-choice-2) |

<a id="tr-summary-actions"></a>

### 지금 할 일과 보류할 일

허용된 일에도 '먼저 할 일'이 적용됩니다. 완료 기준과 담당은 상세에 있습니다.

| 상태 | 할 일 | 먼저 할 일 | 상세 |
|---|---|---|---|
| 허용 | 검사 전에 쓸 수 있는 센서와 조치 시간을 확인한다. | 없음 | [상세](#tr-action-1) |
| 허용 | 이후 기간에서 경보가 손실을 줄이는지 비교한다. | 없음 | [상세](#tr-action-2) |
| 허용 | 두 개발자가 내부망에서 설치와 복구를 시험한다. | 없음 | [상세](#tr-action-3) |
| 진행 조건 통과 후 | 검증한 공정에 한해 고객에게 조기 경보 운영을 제안한다. | 검사 전에 쓸 수 있는 센서와 조치 시간을 확인한다, 이후 기간에서 경보가 손실을 줄이는지 비교한다, 두 개발자가 내부망에서 설치와 복구를 시험한다 | [상세](#tr-action-4) |

<a id="tr-summary-gates"></a>

### 진행하기 전에 통과해야 할 조건

- **조치할 시간이 남을 때 입력이 준비되어야 한다.** 통과 기준: 수집·수신·검사 시각, 단위, 결측 사유와 라벨 규칙을 대조하고 최소 예고 시간을 사전에 합의한다. 모든 입력이 조치 마감 전에 도착하며 미래 값 유입이 0건이어야 한다. 통과 전 보류: 검증한 공정에 한해 고객에게 조기 경보 운영을 제안한다. [상세](#tr-gate-1)
- **미래 기간에도 허용 경보 수 안에서 손실이 줄어야 한다.** 통과 기준: 92% 산출 코드와 평가 행을 확보한다. 시간순으로 로트 중복과 미확정 라벨을 배제하고 각 학습 폴드 안에서만 선택·대체·표준화와 임계값 조정을 한다. 잠근 미래 기간별로 항상 정상, 기존 검사, 단일 센서, 다변량 모델의 혼동행렬과 PR 곡선을 낸다. 합의한 재현율 하한과 교대당 오경보 상한을 지키고 미탐·오경보·운영비 합계가 기존 방식보다 작아야 한다. 통과 전 보류: 검증한 공정에 한해 고객에게 조기 경보 운영을 제안한다. [상세](#tr-gate-2)
- **두 사람이 유료 호출 없이 현장 운영과 복구를 마쳐야 한다.** 통과 기준: 외부망 차단 상태에서 설치부터 경보까지 재생한다. 외부 전송과 유료 호출 0건, 배포 고지 충족, 합의한 최대 지연과 복구 시간 이내, 재시도 중복 0건 및 두 사람의 운영 시간 한도 충족을 확인한다. 통과 전 보류: 검증한 공정에 한해 고객에게 조기 경보 운영을 제안한다. [상세](#tr-gate-3)

### 아직 답하지 못한 질문

- 조치에 필요한 시간이 확보되는가? (영향: 진행을 막음; 확인할 일: 검사 전에 쓸 수 있는 센서와 조치 시간을 확인한다). [상세](#tr-issue-1)
- 경보 비용을 포함한 손실이 줄어드는가? (영향: 진행을 막음; 확인할 일: 이후 기간에서 경보가 손실을 줄이는지 비교한다). [상세](#tr-issue-2)
- 두 사람이 내부망에서 복구까지 할 수 있는가? (영향: 진행을 막음; 확인할 일: 두 개발자가 내부망에서 설치와 복구를 시험한다). [상세](#tr-issue-3)

[결정 이유 원문](#tr-decision) · [결론을 바꿀 조건](#tr-revisit) · [조사·실행 한계 원문](#tr-limitations)

<a id="tr-traps"></a>

## 함정 목록

| 함정 | 근거 | 우리 조건에서의 영향 | 심각도 | 대응 |
|---|---|---|---|---|
| \[우리 조건에서 깨지는 지점\] SECOM 시각은 해당 검사 시점이다. | “Where –1 corresponds to a pass and 1 corresponds to a fail and the data time stamp is for that specific test point.” <https://archive.ics.uci.edu/dataset/179/secom> | 검사 때만 얻는 값이 입력되면 사전 경보가 불가능하다. | 높음 | 측정과 수신 및 라벨 확정 시각을 대조하고 조치 마감 뒤의 입력을 제외한다. |
| \[우리 조건에서 깨지는 지점\] TimeSeriesSplit은 행 인덱스로 간격을 빼며 기본 간격은 0이다. | “splits = TimeSeriesSplit(n\_splits=2, gap=2).split(X)” <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/sklearn/model_selection/tests/test_split.py#L1820-L1832> | 행 수가 실제 조치 여유 시간을 보장하지 않는다. | 높음 | 실제 시각과 라벨 지연으로 경계를 정하고 동일 로트를 분리한다. |
| \[데이터 해석\] 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다. | “\[class\_imbalance\] TRIGGERED 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다. \| stats=\{"majority\_baseline\_accuracy": 0.9336, "n": 1567, "positive\_rate": 0.066…” | 불량을 한 건도 잡지 못해도 높은 정확도가 나온다. | 높음 | 불량 재현율과 경보 정밀도, 교대당 오경보를 함께 제시한다. |
| \[데이터 해석\] 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다. | “\[multiple\_comparisons\] TRIGGERED 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다. \| stats=\{"bh\_significant": 20, "columns\_lost": \["s000", "s014", "s035", "s037", "s0…” | 우연히 선택한 센서를 원인으로 지목할 수 있다. | 높음 | 학습 구간 안에서만 다중검정을 보정하고 미래 구간에서 재확인한다. |
| \[데이터 해석\] 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279). | “\[time\_drift\] TRIGGERED 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279). \| stats=\{"excluded": 0, "p": 0.002279, "rate\_first": 0.0856, "rate\_second"…” | 불량률이 달라지면 같은 경보 기준의 현장 효용이 바뀐다. | 높음 | 기간별 불량률과 경보 비용을 나눠 보고한다. |
| \[데이터 해석\] 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위입니다. 시간과 무관하게 무작위로 반씩 나눈 20번에서는 가장 낮을 때도 10위였습니다. 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다(무작위 분할에서는 2~5개). | “\[rank\_stability\] TRIGGERED 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위입니다. 시간과 무관하게 무작위로 반씩 나눈 20번에서는 가장 낮을 때도 10위였습니다. 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다(무작위 분…” | s059 하나에 의존한 경보가 다음 기간에도 유효할지 불분명하다. | 높음 | 센서 하나와 여러 센서 모델을 같은 미래 기간에 비교한다. |
| \[데이터 해석\] 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다. | “\[time\_drift\] TRIGGERED 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다. \| stats=\{"drifting": \["s003", "s004", "s006", "s008", "s009", "s011", "s016", "s017", "s01…” | 과거 센서 분포에 맞춘 임계값이 달라진 공정에 맞지 않을 수 있다. | 높음 | 장비·레시피별 분포를 감시하고 허용 범위를 넘으면 경보를 중단한다. |
| \[데이터 해석\] 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다. | “\[causal\_leap\] TRIGGERED 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다. \| stats=\{"causal\_cues": \["원인"\], "supported\_level": "association"\}” | 연관만으로 설비를 조정하면 잘못된 조치를 유도할 수 있다. | 높음 | 공정 전문가가 설비와 레시피의 영향을 분리하고 독립적으로 검증하기 전에는 가설로만 둔다. |
| \[데이터 해석\] 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다. | “\[overclaim\] TRIGGERED 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다. \| stats=\{"claimed\_accuracy": 0.92, "majority\_baseline\_accuracy": 0.9336\}” | 92%만으로 기존 검사 대비 이득을 약속할 수 없다. | 높음 | 동일 평가 행의 혼동행렬과 현장 비용을 기준선과 비교한다. |

전체 12건을 같은 검사끼리 묶어 심각도 순 상위 9행만 보였습니다. 모든 함정은 [함정 전체 목록](#tr-all-traps)에 있습니다.

<a id="tr-appendix"></a>

## 기술 부록

아래는 요약과 동일한 판단의 상세입니다. 실행하지 않은 검증을 완료된 결과로 해석하지 않습니다.

<a id="tr-all-traps"></a>

### 함정 전체 목록

| 함정 | 근거 | 우리 조건에서의 영향 | 심각도 | 대응 |
|---|---|---|---|---|
| \[우리 조건에서 깨지는 지점\] SECOM 시각은 해당 검사 시점이다. | “Where –1 corresponds to a pass and 1 corresponds to a fail and the data time stamp is for that specific test point.” <https://archive.ics.uci.edu/dataset/179/secom> | 검사 때만 얻는 값이 입력되면 사전 경보가 불가능하다. | 높음 | 측정과 수신 및 라벨 확정 시각을 대조하고 조치 마감 뒤의 입력을 제외한다. |
| \[우리 조건에서 깨지는 지점\] TimeSeriesSplit은 행 인덱스로 간격을 빼며 기본 간격은 0이다. | “splits = TimeSeriesSplit(n\_splits=2, gap=2).split(X)” <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/sklearn/model_selection/tests/test_split.py#L1820-L1832> | 행 수가 실제 조치 여유 시간을 보장하지 않는다. | 높음 | 실제 시각과 라벨 지연으로 경계를 정하고 동일 로트를 분리한다. |
| \[데이터 해석\] 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다. | “\[class\_imbalance\] TRIGGERED 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다. \| stats=\{"majority\_baseline\_accuracy": 0.9336, "n": 1567, "positive\_rate": 0.066…” | 불량을 한 건도 잡지 못해도 높은 정확도가 나온다. | 높음 | 불량 재현율과 경보 정밀도, 교대당 오경보를 함께 제시한다. |
| \[데이터 해석\] 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다. | “\[multiple\_comparisons\] TRIGGERED 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다. \| stats=\{"bh\_significant": 20, "columns\_lost": \["s000", "s014", "s035", "s037", "s0…” | 우연히 선택한 센서를 원인으로 지목할 수 있다. | 높음 | 학습 구간 안에서만 다중검정을 보정하고 미래 구간에서 재확인한다. |
| \[데이터 해석\] 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279). | “\[time\_drift\] TRIGGERED 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279). \| stats=\{"excluded": 0, "p": 0.002279, "rate\_first": 0.0856, "rate\_second"…” | 불량률이 달라지면 같은 경보 기준의 현장 효용이 바뀐다. | 높음 | 기간별 불량률과 경보 비용을 나눠 보고한다. |
| \[데이터 해석\] 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위입니다. 시간과 무관하게 무작위로 반씩 나눈 20번에서는 가장 낮을 때도 10위였습니다. 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다(무작위 분할에서는 2~5개). | “\[rank\_stability\] TRIGGERED 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위입니다. 시간과 무관하게 무작위로 반씩 나눈 20번에서는 가장 낮을 때도 10위였습니다. 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다(무작위 분…” | s059 하나에 의존한 경보가 다음 기간에도 유효할지 불분명하다. | 높음 | 센서 하나와 여러 센서 모델을 같은 미래 기간에 비교한다. |
| \[데이터 해석\] 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다. | “\[time\_drift\] TRIGGERED 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다. \| stats=\{"drifting": \["s003", "s004", "s006", "s008", "s009", "s011", "s016", "s017", "s01…” | 과거 센서 분포에 맞춘 임계값이 달라진 공정에 맞지 않을 수 있다. | 높음 | 장비·레시피별 분포를 감시하고 허용 범위를 넘으면 경보를 중단한다. |
| \[데이터 해석\] 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다. | “\[causal\_leap\] TRIGGERED 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다. \| stats=\{"causal\_cues": \["원인"\], "supported\_level": "association"\}” | 연관만으로 설비를 조정하면 잘못된 조치를 유도할 수 있다. | 높음 | 공정 전문가가 설비와 레시피의 영향을 분리하고 독립적으로 검증하기 전에는 가설로만 둔다. |
| \[데이터 해석\] 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다. | “\[overclaim\] TRIGGERED 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다. \| stats=\{"claimed\_accuracy": 0.92, "majority\_baseline\_accuracy": 0.9336\}” | 92%만으로 기존 검사 대비 이득을 약속할 수 없다. | 높음 | 동일 평가 행의 혼동행렬과 현장 비용을 기준선과 비교한다. |
| \[라이선스·이용 조건\] SECOM을 공유할 때 CC BY 4.0 표시 조건이 따른다. | “This dataset is licensed under a Creative Commons Attribution 4.0 International (CC BY 4.0) license.” <https://archive.ics.uci.edu/dataset/179/secom> | 가공 CSV를 출처 없이 전달하면 표시 조건을 놓친다. | 중간 | McCann & Johnston (2008), SECOM, doi:10.24432/C54305와 라이선스 링크 및 열·라벨 변경을 명시한다. |
| \[라이선스·이용 조건\] 바이너리 재배포에는 고지 조건이 있다. | “\* Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or oth…” <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/COPYING#L12-L14> | 설치본의 고지 누락으로 납품 조건이 충족되지 않을 수 있다. | 중간 | 저작권, 조건과 면책문을 배포 문서에 포함한다. |
| \[실제 장애·운영 문제\] 한 건으로 계산한 평균 정밀도가 예측 점수와 무관하게 1 또는 0이 된 사례가 있다. | “When using \`average\_precision\_score\` and scoring a single sample, the metric ignores \`y\_score\` and will always produce a score of 1.0 if \`y\_true = \[1\]\` and othe…” <https://github.com/scikit-learn/scikit-learn/issues/30615> | 짧은 창에서 건별 점수를 평균하면 경보 품질을 오해한다. | 중간 | 두 클래스가 있는 기간에 위험 점수를 모아 평가하고 부족한 구간은 평가 보류로 표시한다. |

<a id="tr-decision"></a>

### 판정 원문

**권고: 검증 우선**

목적: 고객 제안에 포함할 수 있는 성능과 원인 설명의 범위를 결정한다.

적용 범위: 온프레미스·유료 API 없음·개발자 2명 조건에서 기존 검사와 병행하는 경보 검증만 제안한다.

판단 기준: 입력 1 · 고정 시각 2026-12-14T05:11:38.282521Z

결정 이유: 첨부 1,567건을 모두 정상으로 판정하면 정확도는 93.36%이고 불량 104건을 모두 놓친다. 92%는 이보다 1.36%p 낮지만 평가 표본이 미상이며 불량을 잡아 비용을 줄였을 가능성은 남는다. AUC 기준 s059의 순위는 전반 1위에서 후반 112위로 바뀌었다. 원인으로 지목하거나 성능을 보장하지 말고 내부 파일 접근이 가능하다는 가정부터 확인한다.

### 조건과 가정

- 요구: 공정 불량 사전 예측 (사용자 진술; 확정 값; 명시됨).
- 요구: 온프레미스 운영 (사용자 진술; 확정 값; 명시됨).
- 요구: 유료 API 미사용 (사용자 진술; 확정 값; 명시됨).
- 요구: 개발자 2명 (사용자 진술; 확정 값; 명시됨).
- **확인 전 가정**: 첫 검증은 기존 검사와 병행해 내부 파일을 읽고 경보만 기록할 수 있다고 가정한다. 확인 방법: 고객에게 반출 없는 파일 접근과 조치 시간, 오경보 한도를 확인한다.

가정 이유: 설비 연동 권한과 허용 지연이 미정이다.

### 기능별 선택 상세

<a id="tr-choice-1"></a>

#### C1 · 시점별 입력 확정

방안: 수정하여 활용; 후보: 검사 전 입력 대조

재사용 범위: 첨부 열 구조와 기존 검사 결과를 대조용으로 쓴다.

변경 범위: 고객별 단위와 수신 시각, 로트 식별자를 추가한다.

통합 작업: 권한을 제한한 내부 폴더에서 중복을 제거하고 늦게 들어온 라벨을 분리한다.

검증: 과거 재생 시 미래 값과 중복 로트 유입이 모두 0건이어야 한다.

선택 이유: 검사 시각만으로는 조기 입력을 확정할 수 없다.

비교 상태: 잠정 판단. 조사 범위: 검사 시각만으로는 조기 입력을 확정할 수 없다.

비교 근거: SECOM 시각은 해당 검사 시점이다.; 결측 차이는 BH 보정 후 0개이고 단일 변수 누출과 소표본 검사도 경고가 없었다. 최대 단일 AUC는 0.692였다.

- 비교 한계: 현장 시스템과 상용 설비 모듈의 보유 여부 및 비용 미확인

<a id="tr-choice-2"></a>

#### C2 · 위험도 평가와 경보 기록

방안: 수정하여 활용; 후보: scikit-learn

재사용 범위: Pipeline과 시간 분할의 학습·평가 구조를 재사용한다.

변경 범위: 실제 시각에 맞춰 분리하고 각 학습 구간 안에서 결측 대체, 표준화, 센서 선택과 로지스틱 회귀를 학습한다.

통합 작업: 내부 작업으로 위험도를 기록하고 검사 결과와 조인한다. 장애 시 기존 검사만 계속한다.

검증: 미래 기간별 기준선 대비 비용과 경보 시점을 대조한다.

선택 이유: 항상 정상 판정은 불량을 전부 놓친다. 센서 하나의 순위도 불안정하다.

비교 상태: 잠정 판단. 조사 범위: 항상 정상 판정은 불량을 전부 놓친다. 센서 하나의 순위도 불안정하다.

비교 근거: 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다.; 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위입니다. 시간과 무관하게 무작위로 반씩 나눈 20번에서는 가장 낮을 때도 10위였습니다. 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다(무작위 분할에서는 2~5개).; TimeSeriesSplit은 행 인덱스로 간격을 빼며 기본 간격은 0이다.; Pipeline.fit은 전처리 결과로 최종 추정기를 학습한다. 전처리와 SVM을 연결한 테스트가 있다.

- 비교 한계: 현장 시스템과 상용 설비 모듈의 보유 여부 및 비용 미확인

### 후보를 선택하거나 제외한 이유

- **선택 · 검사 전 입력 대조** (관련 기능: 시점별 입력 확정): 시점 대조를 먼저 적용해 검사 후 입력을 배제한다.
  판단 근거: SECOM 시각은 해당 검사 시점이다.
- **선택 · scikit-learn** (관련 기능: 위험도 평가와 경보 기록): 전처리와 학습을 한 단위로 묶을 수 있어 검증 후보로 선택한다.
  판단 근거: Pipeline.fit은 전처리 결과로 최종 추정기를 학습한다. 전처리와 SVM을 연결한 테스트가 있다.
- **제외 · 항상 정상 판정** (관련 기능: 위험도 평가와 경보 기록): 경보 기능이 없어 비교용으로만 둔다.
  판단 근거: 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다.

<a id="tr-actions"></a>

### 다음 행동 상세

<a id="tr-action-1"></a>

#### A1 · 허용

검사 전에 쓸 수 있는 센서와 조치 시간을 확인한다.

완료 기준: 수집·수신·검사 시각, 단위, 결측 사유와 라벨 규칙을 대조하고 최소 예고 시간을 사전에 합의한다. 모든 입력이 조치 마감 전에 도착하며 미래 값 유입이 0건이어야 한다.

담당: 공정 담당자와 데이터 담당 개발자; 선행: 없음

<a id="tr-action-2"></a>

#### A2 · 허용

이후 기간에서 경보가 손실을 줄이는지 비교한다.

완료 기준: 92% 산출 코드와 평가 행을 확보한다. 시간순으로 로트 중복과 미확정 라벨을 배제하고 각 학습 폴드 안에서만 선택·대체·표준화와 임계값 조정을 한다. 잠근 미래 기간별로 항상 정상, 기존 검사, 단일 센서, 다변량 모델의 혼동행렬과 PR 곡선을 낸다. 합의한 재현율 하한과 교대당 오경보 상한을 지키고 미탐·오경보·운영비 합계가 기존 방식보다 작아야 한다.

담당: 모델 담당 개발자와 품질 담당자; 선행: 없음

<a id="tr-action-3"></a>

#### A3 · 허용

두 개발자가 내부망에서 설치와 복구를 시험한다.

완료 기준: 외부망 차단 상태에서 설치부터 경보까지 재생한다. 외부 전송과 유료 호출 0건, 배포 고지 충족, 합의한 최대 지연과 복구 시간 이내, 재시도 중복 0건 및 두 사람의 운영 시간 한도 충족을 확인한다.

담당: 개발자 2명; 선행: 없음

<a id="tr-action-4"></a>

#### A4 · 진행 조건 통과 후

검증한 공정에 한해 고객에게 조기 경보 운영을 제안한다.

완료 기준: 세 조건의 측정 기록을 모두 확인하고 검증된 기간과 범위만 명시한다. 원인 확정이나 자동 제어는 제외한다.

담당: 제안 책임자; 선행: [A1](#tr-action-1), [A2](#tr-action-2), [A3](#tr-action-3)

### 진행 조건 상세

<a id="tr-gate-1"></a>

#### G1

조건: 조치할 시간이 남을 때 입력이 준비되어야 한다.

통과 기준: 수집·수신·검사 시각, 단위, 결측 사유와 라벨 규칙을 대조하고 최소 예고 시간을 사전에 합의한다. 모든 입력이 조치 마감 전에 도착하며 미래 값 유입이 0건이어야 한다.

미충족 시: 사후 분석으로 범위를 줄이고 수집 시각을 보완한다.

검증 행동: [A1](#tr-action-1); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 공정 불량 사전 예측

<a id="tr-gate-2"></a>

#### G2

조건: 미래 기간에도 허용 경보 수 안에서 손실이 줄어야 한다.

통과 기준: 92% 산출 코드와 평가 행을 확보한다. 시간순으로 로트 중복과 미확정 라벨을 배제하고 각 학습 폴드 안에서만 선택·대체·표준화와 임계값 조정을 한다. 잠근 미래 기간별로 항상 정상, 기존 검사, 단일 센서, 다변량 모델의 혼동행렬과 PR 곡선을 낸다. 합의한 재현율 하한과 교대당 오경보 상한을 지키고 미탐·오경보·운영비 합계가 기존 방식보다 작아야 한다.

미충족 시: 기존 검사를 유지하고 기간과 설비별 자료를 더 모은다.

검증 행동: [A2](#tr-action-2); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 공정 불량 사전 예측

<a id="tr-gate-3"></a>

#### G3

조건: 두 사람이 유료 호출 없이 현장 운영과 복구를 마쳐야 한다.

통과 기준: 외부망 차단 상태에서 설치부터 경보까지 재생한다. 외부 전송과 유료 호출 0건, 배포 고지 충족, 합의한 최대 지연과 복구 시간 이내, 재시도 중복 0건 및 두 사람의 운영 시간 한도 충족을 확인한다.

미충족 시: 자동 연동을 보류하고 허용된 내부 분석만 유지한다.

검증 행동: [A3](#tr-action-3); 제한 행동: [A4](#tr-action-4)

검증할 요구조건: 온프레미스 운영; 유료 API 미사용; 개발자 2명

### 위험과 미확인 상세

<a id="tr-issue-1"></a>

#### U1 · 조치에 필요한 시간이 확보되는가?

영향: 진행을 막음; 이유: 사후 분석으로 범위를 줄이고 수집 시각을 보완한다.

후속 행동: [A1](#tr-action-1)

<a id="tr-issue-2"></a>

#### U2 · 경보 비용을 포함한 손실이 줄어드는가?

영향: 진행을 막음; 이유: 기존 검사를 유지하고 기간과 설비별 자료를 더 모은다.

후속 행동: [A2](#tr-action-2)

<a id="tr-issue-3"></a>

#### U3 · 두 사람이 내부망에서 복구까지 할 수 있는가?

영향: 진행을 막음; 이유: 자동 연동을 보류하고 허용된 내부 분석만 유지한다.

후속 행동: [A3](#tr-action-3)

<a id="tr-revisit"></a>

### 결론을 바꿀 조건

- 고객 공정의 전향적 검증이 세 조건을 충족하거나 장비·레시피와 불량률이 바뀌면 재검토한다.

<a id="tr-limitations"></a>

### 조사·실행 범위

- UCI 원자료 설명에는 591개 특성이라는 표기가 있으나 이번 검사는 첨부 센서 590개만 사용했다. 변환 내역과 고객 공정 대표성은 미확인이다.
- GitHub 1.5.1 코드와 테스트, 이슈, BSD와 CC BY 조건, PLOS 논문을 호스트가 읽고 발췌했다. 코어가 원문 일치를 인증하지 않았다. 상용 제품과 고객 보유 모듈은 비교하지 않았다.
- Docker가 없어 격리 실험은 불가했다. CSV 진단만 실행했고 원래 모델, 폴드별 전처리와 시간 분할, 현장 지연은 미확인이다. 그룹 열이 없어 집단별 역전 검사는 수행하지 않았다.

<a id="tr-papers"></a>

### 논문 근거

이번 검토는 논문을 근거로 쓰지 않았습니다. 논문 수치에 기대는 주장이 없었거나 논문 조사를 하지 않았습니다.

<a id="tr-evidence"></a>

### 핵심 근거

- 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다. — 적용 조건: 첨부 CSV 전체, fail=1, timestamp 순서, data-check 0.2.0
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 235:428 · user\_supplied
- 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다. — 적용 조건: 첨부 CSV 전체, fail=1, timestamp 순서, data-check 0.2.0
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 516:1240 · user\_supplied
- 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279). — 적용 조건: 첨부 CSV 전체, fail=1, timestamp 순서, data-check 0.2.0
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 1241:1410 · user\_supplied
- 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위입니다. 시간과 무관하게 무작위로 반씩 나눈 20번에서는 가장 낮을 때도 10위였습니다. 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다(무작위 분할에서는 2~5개). — 적용 조건: 첨부 CSV 전체, fail=1, timestamp 순서, data-check 0.2.0
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 1411:1972 · user\_supplied
- 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다. — 적용 조건: 첨부 CSV 전체, fail=1, timestamp 순서, data-check 0.2.0
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 1973:4120 · user\_supplied
- 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다. — 적용 조건: 첨부 CSV 전체, fail=1, timestamp 순서, data-check 0.2.0
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 4261:4404 · user\_supplied
- 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다. — 적용 조건: 첨부 CSV 전체, fail=1, timestamp 순서, data-check 0.2.0
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 4405:4549 · user\_supplied
- 결측 차이는 BH 보정 후 0개이고 단일 변수 누출과 소표본 검사도 경고가 없었다. 최대 단일 AUC는 0.692였다. — 적용 조건: 첨부 CSV 1,567행, 센서 590개
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 0:234 · user\_supplied
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 429:515 · user\_supplied
  출처: source_50e7b030-6aa5-4214-8479-8f9b74a0bef5 · normalized characters 4121:4260 · user\_supplied
- SECOM 시각은 해당 검사 시점이다. — 적용 조건: UCI 원자료 설명
  출처: <https://archive.ics.uci.edu/dataset/179/secom> · normalized characters 0:115 · imported\_host\_record
- SECOM을 공유할 때 CC BY 4.0 표시 조건이 따른다. — 적용 조건: 고객에게 가공 데이터를 제공할 때
  출처: <https://creativecommons.org/licenses/by/4.0/> · normalized characters 0:99 · imported\_host\_record
  출처: <https://archive.ics.uci.edu/dataset/179/secom> · normalized characters 0:100 · imported\_host\_record
- 바이너리 재배포에는 고지 조건이 있다. — 적용 조건: scikit-learn 1.5.1을 고객 설치본에 포함할 때
  출처: <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/COPYING#L12-L14> · normalized characters 0:204 · imported\_host\_record
- 한 건으로 계산한 평균 정밀도가 예측 점수와 무관하게 1 또는 0이 된 사례가 있다. — 적용 조건: GitHub #30615, 1.5.1 단일 표본
  출처: <https://github.com/scikit-learn/scikit-learn/issues/30615> · normalized characters 0:191 · imported\_host\_record
  출처: <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/sklearn/metrics/_ranking.py#L227-L236> · normalized characters 0:504 · imported\_host\_record
- TimeSeriesSplit은 행 인덱스로 간격을 빼며 기본 간격은 0이다. — 적용 조건: 1.5.1, gap=2 테스트는 행 위치를 비교한다.
  출처: <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/sklearn/model_selection/_split.py#L1261> · normalized characters 0:28 · imported\_host\_record
  출처: <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/sklearn/model_selection/_split.py#L1183> · normalized characters 0:78 · imported\_host\_record
  출처: <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/sklearn/model_selection/tests/test_split.py#L1820-L1832> · normalized characters 0:357 · imported\_host\_record
- Pipeline.fit은 전처리 결과로 최종 추정기를 학습한다. 전처리와 SVM을 연결한 테스트가 있다. — 적용 조건: scikit-learn 1.5.1
  출처: <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/sklearn/pipeline.py#L469-L473> · normalized characters 0:328 · imported\_host\_record
  출처: <https://github.com/scikit-learn/scikit-learn/blob/1.5.1/sklearn/tests/test_pipeline.py#L415-L421> · normalized characters 0:268 · imported\_host\_record
- 불량이 드물 때 경보 중 실제 불량 비율을 평가할 지표를 고르기 위해 Saito와 Rehmsmeier(2015)를 확인했다. 정밀도·재현율 곡선은 양성 예측 중 참양성 비율을 보여준다. 인용 수 확인 못 함. 공식 구현 확인 못 함. — 적용 조건: PLOS ONE, 불균형 모의자료와 MiRFinder 재분석
  출처: <https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0118432> · normalized characters 0:72 · imported\_host\_record

### 요구조건 평가

| 요구 | 대상 | 결과 | 판단 근거 |
|---|---|---|---|
| 공정 불량 사전 예측 | 검사 전 입력 대조 | unknown | 예고 시간과 미래 구간의 오경보·미탐 비용을 측정하지 않았다. |
| 온프레미스 운영 | 검사 전 입력 대조 | unknown | 내부 파일과 로컬 학습으로 설계했으나 차단망 설치와 접근권한을 확인하지 않았다. |
| 유료 API 미사용 | 검사 전 입력 대조 | unknown | 설계에 유료 호출은 없으나 고객 연결 도구의 계약과 배포 의존성은 미확인이다. |
| 개발자 2명 | 검사 전 입력 대조 | unknown | 지연 라벨과 분포 변화, 장애 복구를 두 사람이 감당할지 측정해야 한다. |
| 공정 불량 사전 예측 | scikit-learn | unknown | 예고 시간과 미래 구간의 오경보·미탐 비용을 측정하지 않았다. |
| 온프레미스 운영 | scikit-learn | unknown | 내부 파일과 로컬 학습으로 설계했으나 차단망 설치와 접근권한을 확인하지 않았다. |
| 유료 API 미사용 | scikit-learn | unknown | 설계에 유료 호출은 없으나 고객 연결 도구의 계약과 배포 의존성은 미확인이다. |
| 개발자 2명 | scikit-learn | unknown | 지연 라벨과 분포 변화, 장애 복구를 두 사람이 감당할지 측정해야 한다. |
| 공정 불량 사전 예측 | 기존 검사를 유지하는 내부 경보 검증 | unknown | 예고 시간과 미래 구간의 오경보·미탐 비용을 측정하지 않았다. |
| 온프레미스 운영 | 기존 검사를 유지하는 내부 경보 검증 | unknown | 내부 파일과 로컬 학습으로 설계했으나 차단망 설치와 접근권한을 확인하지 않았다. |
| 유료 API 미사용 | 기존 검사를 유지하는 내부 경보 검증 | unknown | 설계에 유료 호출은 없으나 고객 연결 도구의 계약과 배포 의존성은 미확인이다. |
| 개발자 2명 | 기존 검사를 유지하는 내부 경보 검증 | unknown | 지연 라벨과 분포 변화, 장애 복구를 두 사람이 감당할지 측정해야 한다. |

### 실험 관측

이번 판단 자료에 실제 실험 실행 기록 없음.

### 검토 기록

- semantic: accept · host_self_review · 양성률과 기준선
- semantic: accept · host_self_review · 다중검정
- semantic: accept · host_self_review · 시간별 불량률
- semantic: accept · host_self_review · s059의 순위 안정성
- semantic: accept · host_self_review · 센서 분포
- semantic: accept · host_self_review · 원인 해석
- semantic: accept · host_self_review · PoC 정확도
- semantic: accept · host_self_review · 미경고 항목
- semantic: accept · host_self_review · SECOM 시각
- semantic: accept · host_self_review · SECOM 공유 조건
- semantic: accept · host_self_review · 설치본 고지
- semantic: accept · host_self_review · 단건 평균 정밀도
- semantic: accept · host_self_review · 시간 분할 간격
- semantic: accept · host_self_review · 전처리 연결
- semantic: accept · host_self_review · 정밀도와 재현율
- semantic: accept · host_self_review · 입력 대조의 조기 경보 유용성
- semantic: accept · host_self_review · 입력 대조의 내부망 운영
- semantic: accept · host_self_review · 입력 대조의 유료 API 미사용
- semantic: accept · host_self_review · 입력 대조의 2인 운영
- semantic: accept · host_self_review · scikit-learn 1.5.1의 조기 경보 유용성
- semantic: accept · host_self_review · scikit-learn 1.5.1의 내부망 운영
- semantic: accept · host_self_review · scikit-learn 1.5.1의 유료 API 미사용
- semantic: accept · host_self_review · scikit-learn 1.5.1의 2인 운영
- semantic: accept · host_self_review · 전체 경보 경로의 조기 경보 유용성
- semantic: accept · host_self_review · 전체 경보 경로의 내부망 운영
- semantic: accept · host_self_review · 전체 경보 경로의 유료 API 미사용
- semantic: accept · host_self_review · 전체 경보 경로의 2인 운영
- decision: accept · host_self_review · 네 필수 조건과 세 검증 조건 및 제안 범위
- counterevidence: accept · host_self_review · 모델이 유용할 가능성과 도입을 막는 반대 근거

고정된 판단·근거·검토 상태에서 생성한 보고서입니다. 형식 검사는 사실의 정확성이나 독립 검증 완료를 의미하지 않습니다.
