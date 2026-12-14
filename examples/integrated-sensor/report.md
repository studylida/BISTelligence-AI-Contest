# 기술 검토 결정

[의사결정 요약](#tr-summary) · [함정 목록](#tr-traps) · [판정 원문](#tr-decision) · [행동과 진행 조건](#tr-actions) · [기술 근거](#tr-evidence) · [조사·실행 한계](#tr-limitations)

<a id="tr-summary"></a>

## 의사결정 요약

**권고: 검증 우선**

적용 범위: 고객에게는 현장 데이터로 조기 경보 가능성을 검증하는 과제만 제안한다. 온프레미스·유료 API 없음·개발자 2명은 필수다. 읽기 전용 배치와 자동 제어 제외는 검토 가정이다.

**승인 요청 범위**: 지금 할 일 3건을 승인하고, 3건은 진행 조건을 통과할 때까지 보류합니다. [할 일 목록](#tr-summary-actions)

**예상 기간·인력**: 미확인. 이 검토는 기간과 비용을 산정하지 않았습니다. 맡을 역할: 개발자 2명과 고객 운영자, 공정 담당자와 개발자, 공정 전문가.

**통과 기준**: 진행 조건 3개를 모두 통과해야 보류한 일을 시작합니다. [진행 조건](#tr-summary-gates)

**논문 근거**: 없음 ([이유](#tr-papers))

함정 20건이 기록되었습니다. 근거와 대응은 [함정 목록](#tr-traps)에 있습니다.

판단 기준: 입력 1 · 고정 시각 2026-12-14T04:40:45.374113Z

각 항목의 '상세' 링크에서 판단 이유, 근거, 완료 기준을 확인할 수 있습니다. 필요한 조건이 길면 여러 쪽으로 이어집니다.

### 조건과 가정

- 요구: 반도체 공정 불량 사전 예측
- 요구: 온프레미스
- 요구: 유료 API 없음
- 요구: 개발자 2명
- **확인 전 가정**: 우선 읽기 전용 배치로 검증하며 자동 제어는 제외한다고 가정한다. 확인 방법: 고객과 센서 도착 시점, 라벨 확정 시점, 허용 오경보, 최소 선행시간, 운영 예산을 합의한다.

### 기능별 선택

| 기능 | 방안 | 후보 | 상세 |
|---|---|---|---|
| 시점별 센서·검사 정합 | 기존 자산 활용 | SECOM 첨부 CSV | [상세](#tr-choice-1) |
| 불량 위험 점수와 경보 검증 | 수정하여 활용 | scikit-learn | [상세](#tr-choice-2) |

<a id="tr-summary-actions"></a>

### 지금 할 일과 보류할 일

허용된 일에도 '먼저 할 일'이 적용됩니다. 완료 기준과 담당은 상세에 있습니다.

| 상태 | 할 일 | 먼저 할 일 | 상세 |
|---|---|---|---|
| 허용 | 센서 도착·결측 사유·검사 확정 시각과 92%의 분할·혼동행렬을 확인한다. 선행시간, 재현율·정밀도 하한, 교대당 오경보 상한과 비용을 사전 합의한다. 로트 중복 없이 과거로 학습하고 다음 기간으로 임계값을 정한 뒤 최종 미래 기간은 한 번 평가한다. | 없음 | [상세](#tr-action-1) |
| 진행 조건 통과 후 | 성능 수치를 고객에게 보장하고 현장 경보를 켠다. | 센서 도착·결측 사유·검사 확정 시각과 92%의 분할·혼동행렬을 확인한다 | [상세](#tr-action-2) |
| 허용 | 고객망에서 외부 연결을 차단하고 읽기 권한으로 수집부터 점수 기록까지 재생한다. 빈 열, 지연, 중복, 재시작, 버전 복귀와 배포 고지를 점검한다. | 없음 | [상세](#tr-action-3) |
| 진행 조건 통과 후 | 고객사에 설치본을 배포한다. | 고객망에서 외부 연결을 차단하고 읽기 권한으로 수집부터 점수 기록까지 재생한다 | [상세](#tr-action-4) |
| 허용 | 센서 의미를 확인하고 설비·레시피·로트별 교란을 검토한 뒤 승인된 대조 실험으로 사전 정의한 공정 가설을 검증한다. | 없음 | [상세](#tr-action-5) |
| 진행 조건 통과 후 | 센서를 원인으로 명시하거나 공정 변경을 권고한다. | 센서 의미를 확인하고 설비·레시피·로트별 교란을 검토한 뒤 승인된 대조 실험으로 사전 정의한 공정 가설을 검증한다 | [상세](#tr-action-6) |

<a id="tr-summary-gates"></a>

### 진행하기 전에 통과해야 할 조건

- **미래 로트에서 개입할 시간이 있고 경보가 유용한가?** 통과 기준: 사후 입력 0건이며 미래 구간에서 합의한 선행시간과 지표를 모두 충족하고 미탐·오경보 총비용이 현행 규칙과 전량 정상보다 낮다. 혼동행렬·PR 곡선과 로트별 불확실성을 제시한다. 통과 전 보류: 성능 수치를 고객에게 보장하고 현장 경보를 켠다, 고객사에 설치본을 배포한다. [상세](#tr-gate-1)
- **두 명이 외부 의존 없이 배포·복구할 수 있는가?** 통과 기준: 외부 전송·유료 API·중복 경보가 없고 열 매핑이 일치하며 최대 부하에서 사전 합의한 지연·복구 시간과 두 명의 작업 예산을 지킨다. 고객 데이터 권한과 배포 고지를 확인한다. 통과 전 보류: 고객사에 설치본을 배포한다, 성능 수치를 고객에게 보장하고 현장 경보를 켠다. [상세](#tr-gate-2)
- **s059와 불량의 관계가 원인인가?** 통과 기준: 선행성과 물리적 설명이 일치하고 통제된 반복 실험에서 사전 합의한 방향과 최소 효과가 재현된다. 통과 전 보류: 센서를 원인으로 명시하거나 공정 변경을 권고한다. [상세](#tr-gate-3)

### 아직 답하지 못한 질문

- 미래 로트에서 개입할 시간이 있고 경보가 유용한가? (영향: 선택을 바꿀 수 있음; 확인할 일: 센서 도착·결측 사유·검사 확정 시각과 92%의 분할·혼동행렬을 확인한다). [상세](#tr-issue-1)
- 두 명이 외부 의존 없이 배포·복구할 수 있는가? (영향: 선택을 바꿀 수 있음; 확인할 일: 고객망에서 외부 연결을 차단하고 읽기 권한으로 수집부터 점수 기록까지 재생한다). [상세](#tr-issue-2)
- s059와 불량의 관계가 원인인가? (영향: 선택을 바꿀 수 있음; 확인할 일: 센서 의미를 확인하고 설비·레시피·로트별 교란을 검토한 뒤 승인된 대조 실험으로 사전 정의한 공정 가설을 검증한다). [상세](#tr-issue-3)

[결정 이유 원문](#tr-decision) · [결론을 바꿀 조건](#tr-revisit) · [조사·실행 한계 원문](#tr-limitations)

<a id="tr-traps"></a>

## 함정 목록

| 함정 | 근거 | 우리 조건에서의 영향 | 심각도 | 대응 |
|---|---|---|---|---|
| \[우리 조건에서 깨지는 지점\] SECOM의 시간은 해당 검사 시각이다. | “Where –1 corresponds to a pass and 1 corresponds to a fail and the data time stamp is for that specific test point.” <https://archive.ics.uci.edu/dataset/179/secom> | 검사 시각만으로는 불량을 미리 알 수 있었다고 말할 수 없다. | 높음 | 센서 도착 로그와 개입 마감 시각을 확보하고 이후 값은 배제한다. |
| \[우리 조건에서 깨지는 지점\] Azure AutoML 표 형식 학습은 SDK/CLI v2에서 Azure ML 원격 컴퓨팅을 요구한다. | “AutoML jobs with the Python SDK v2 (or CLI v2) are currently only supported on Azure Machine Learning remote compute cluster or compute instance.” <https://learn.microsoft.com/en-us/azure/machine-learning/how-to-configure-auto-train> | 내부망 전용 학습 조건과 충돌한다. | 높음 | 해당 학습 경로를 제외하고 내부 배치로 검증한다. |
| \[데이터 해석\] s072의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). (같은 검사에서 8건, 전체는 함정 전체 목록 참조) | “\[missingness\] TRIGGERED s072의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다. | “\[class\_imbalance\] TRIGGERED 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다.” | 모든 불량을 놓쳐도 정확도가 높다. | 높음 | 불량 재현율·정밀도와 교대당 오경보를 함께 보고한다. |
| \[데이터 해석\] 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다. | “\[multiple\_comparisons\] TRIGGERED 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다.” | 여러 센서 중 우연한 연관을 고를 수 있다. | 높음 | 학습 구간에서만 선별하고 다음 기간에서 재검증한다. |
| \[데이터 해석\] 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279). | “\[time\_drift\] TRIGGERED 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279).” | 기간에 따라 경보의 적중률이 달라질 수 있다. | 높음 | 시간순 구간별 불량률과 정밀도를 함께 비교한다. |
| \[데이터 해석\] 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다. | “\[time\_drift\] TRIGGERED 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다.” | 센서 분포가 바뀌면 임계값이 맞지 않을 수 있다. | 높음 | 설비·레시피별 분포를 감시하고 이탈 시 경보를 중단한다. |
| \[데이터 해석\] 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다. | “\[causal\_leap\] TRIGGERED 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다.” | 상관만으로 설비를 조정하면 엉뚱한 공정에 개입할 수 있다. | 높음 | 선행성·교란 요인을 검토하고 승인된 대조 실험 전에는 가설로만 제시한다. |
| \[데이터 해석\] 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다. | “\[overclaim\] TRIGGERED 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다.” | 92%만으로 고객 가치를 입증할 수 없다. | 높음 | 동일 미래 표본에서 현행 규칙과 전량 정상 기준을 대조한다. |
| \[데이터 해석\] 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위이며, 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다. | “\[rank\_stability\] TRIGGERED 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위이며, 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다. \| stats=\{"auc": 0.692, "column": "s059", "rank\_fir…” | '상관이 가장 높은 센서'가 시기마다 바뀌므로 s059를 불량 원인이나 핵심 경보 지표로 제안할 근거가 약하다. | 높음 | 학습 구간에서만 센서를 고르고 다음 기간에서 순위가 유지되는지 확인한 뒤, 공정 담당자와 물리적 의미를 검증한다. |

전체 20건을 같은 검사끼리 묶어 심각도 순 상위 10행만 보였습니다. 모든 함정은 [함정 전체 목록](#tr-all-traps)에 있습니다.

<a id="tr-appendix"></a>

## 기술 부록

아래는 요약과 동일한 판단의 상세입니다. 실행하지 않은 검증을 완료된 결과로 해석하지 않습니다.

<a id="tr-all-traps"></a>

### 함정 전체 목록

| 함정 | 근거 | 우리 조건에서의 영향 | 심각도 | 대응 |
|---|---|---|---|---|
| \[우리 조건에서 깨지는 지점\] SECOM의 시간은 해당 검사 시각이다. | “Where –1 corresponds to a pass and 1 corresponds to a fail and the data time stamp is for that specific test point.” <https://archive.ics.uci.edu/dataset/179/secom> | 검사 시각만으로는 불량을 미리 알 수 있었다고 말할 수 없다. | 높음 | 센서 도착 로그와 개입 마감 시각을 확보하고 이후 값은 배제한다. |
| \[우리 조건에서 깨지는 지점\] Azure AutoML 표 형식 학습은 SDK/CLI v2에서 Azure ML 원격 컴퓨팅을 요구한다. | “AutoML jobs with the Python SDK v2 (or CLI v2) are currently only supported on Azure Machine Learning remote compute cluster or compute instance.” <https://learn.microsoft.com/en-us/azure/machine-learning/how-to-configure-auto-train> | 내부망 전용 학습 조건과 충돌한다. | 높음 | 해당 학습 경로를 제외하고 내부 배치로 검증한다. |
| \[데이터 해석\] s072의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). | “\[missingness\] TRIGGERED s072의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] s073의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). | “\[missingness\] TRIGGERED s073의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] s112의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323). | “\[missingness\] TRIGGERED s112의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] s247의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323). | “\[missingness\] TRIGGERED s247의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] s345의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). | “\[missingness\] TRIGGERED s345의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] s346의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). | “\[missingness\] TRIGGERED s346의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] s385의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323). | “\[missingness\] TRIGGERED s385의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] s519의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323). | “\[missingness\] TRIGGERED s519의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323).” | 결측 패턴이 검사 경로를 대신 학습할 수 있다. | 높음 | 수집 사유와 기록 시각을 대조하고 결측 표시 포함·제외 성능을 비교한다. |
| \[데이터 해석\] 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다. | “\[class\_imbalance\] TRIGGERED 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다.” | 모든 불량을 놓쳐도 정확도가 높다. | 높음 | 불량 재현율·정밀도와 교대당 오경보를 함께 보고한다. |
| \[데이터 해석\] 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다. | “\[multiple\_comparisons\] TRIGGERED 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다.” | 여러 센서 중 우연한 연관을 고를 수 있다. | 높음 | 학습 구간에서만 선별하고 다음 기간에서 재검증한다. |
| \[데이터 해석\] 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279). | “\[time\_drift\] TRIGGERED 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279).” | 기간에 따라 경보의 적중률이 달라질 수 있다. | 높음 | 시간순 구간별 불량률과 정밀도를 함께 비교한다. |
| \[데이터 해석\] 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다. | “\[time\_drift\] TRIGGERED 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다.” | 센서 분포가 바뀌면 임계값이 맞지 않을 수 있다. | 높음 | 설비·레시피별 분포를 감시하고 이탈 시 경보를 중단한다. |
| \[데이터 해석\] 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다. | “\[causal\_leap\] TRIGGERED 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다.” | 상관만으로 설비를 조정하면 엉뚱한 공정에 개입할 수 있다. | 높음 | 선행성·교란 요인을 검토하고 승인된 대조 실험 전에는 가설로만 제시한다. |
| \[데이터 해석\] 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다. | “\[overclaim\] TRIGGERED 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다.” | 92%만으로 고객 가치를 입증할 수 없다. | 높음 | 동일 미래 표본에서 현행 규칙과 전량 정상 기준을 대조한다. |
| \[데이터 해석\] 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위이며, 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다. | “\[rank\_stability\] TRIGGERED 전체에서 가장 강한 변수 s059는 시간순 전반부 1위, 후반부 112위이며, 전반부 상위 10개 중 후반부 상위 10개에 남은 변수는 2개입니다. \| stats=\{"auc": 0.692, "column": "s059", "rank\_fir…” | '상관이 가장 높은 센서'가 시기마다 바뀌므로 s059를 불량 원인이나 핵심 경보 지표로 제안할 근거가 약하다. | 높음 | 학습 구간에서만 센서를 고르고 다음 기간에서 순위가 유지되는지 확인한 뒤, 공정 담당자와 물리적 의미를 검증한다. |
| \[라이선스·이용 조건\] SECOM 자료를 공유할 때 CC BY 4.0 표시 조건이 적용된다. | “This dataset is licensed under a Creative Commons Attribution 4.0 International (CC BY 4.0) license.” <https://archive.ics.uci.edu/dataset/179/secom> | 고객 전달본에 출처나 변경 표시가 빠질 수 있다. | 중간 | McCann & Johnston (2008), UCI SECOM, https://doi.org/10.24432/C54305 및 https://creativecommons.org/licenses/by/4.0/ 와 열 이름·라벨 변환 내역을 표시한다. |
| \[라이선스·이용 조건\] scikit-learn 바이너리 재배포에는 저작권·조건·면책 고지를 동봉해야 한다. | “\* Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or oth…” <https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.7.2/COPYING> | 오프라인 설치본에서 고지가 누락될 수 있다. | 중간 | 설치 패키지별 이용 조건과 고지 파일을 배포 전에 대조한다. |
| \[실제 장애·운영 문제\] GitHub #29827에서 상수 대치 후 예상 3열과 달리 4열이 남았다. 1.7.2 구현과 테스트도 해당 열을 유지한다. | “AssertionError: X\_trans contains 4 columns” <https://github.com/scikit-learn/scikit-learn/issues/29827> | 학습 구간 전체가 비어 있는 열이 있으면 예상한 센서 순서·개수와 달라질 수 있다. | 중간 | 대치 방식과 열 유지 옵션을 명시하고 전부 빈 열이 있는 입력으로 변환 후 이름·순서를 단언한다. |

<a id="tr-decision"></a>

### 판정 원문

**권고: 검증 우선**

목적: 고객에게 제안할 수 있는 범위와 성능·원인 주장에 필요한 검증 결정

적용 범위: 고객에게는 현장 데이터로 조기 경보 가능성을 검증하는 과제만 제안한다. 온프레미스·유료 API 없음·개발자 2명은 필수다. 읽기 전용 배치와 자동 제어 제외는 검토 가정이다.

판단 기준: 입력 1 · 고정 시각 2026-12-14T04:40:45.374113Z

결정 이유: 불량은 104/1,567건이다. 전량 정상은 불량을 하나도 못 잡아도 1,463/1,567 = 93.36%다. 92%는 이보다 1.36%p 낮지만 같은 평가셋인지 알 수 없고 불량 검출로 비용을 줄였을 가능성도 남는다. 검사 시각만으로 선행시간을 알 수 없다. 전후반 불량률은 8.56%에서 4.72%로 변했고 센서 252개에서 분포 변화, 8개에서 라벨별 결측 차이가 관찰됐다. 다중비교 보정 후 유의 변수는 89개에서 20개로 줄었다. 최대 절대 피어슨 상관인 s059(r=0.156)도 원인으로 단정할 수 없다. 현행 검사를 유지하고 scikit-learn 배치로 검증한다.

### 조건과 가정

- 요구: 반도체 공정 불량 사전 예측 (사용자 진술; 확정 값; 명시됨).
- 요구: 온프레미스 (사용자 진술; 확정 값; 명시됨).
- 요구: 유료 API 없음 (사용자 진술; 확정 값; 명시됨).
- 요구: 개발자 2명 (사용자 진술; 확정 값; 명시됨).
- **확인 전 가정**: 우선 읽기 전용 배치로 검증하며 자동 제어는 제외한다고 가정한다. 확인 방법: 고객과 센서 도착 시점, 라벨 확정 시점, 허용 오경보, 최소 선행시간, 운영 예산을 합의한다.

가정 이유: 경보 선행시간과 현장 인터페이스가 미정이다.

### 기능별 선택 상세

<a id="tr-choice-1"></a>

#### C1 · 시점별 센서·검사 정합

방안: 기존 자산 활용; 후보: SECOM 첨부 CSV

재사용 범위: 공개 CSV는 진단과 입력 형식 확인에만 쓴다.

변경 범위: 현장 검증에는 실제 설비·로트·시각이 있는 자료로 교체한다.

통합 작업: 검사 키와 센서 도착 로그를 읽기 전용으로 연결한다.

검증: 중복·지연·사후 값과 라벨 확정 순서를 감사한다.

선택 이유: 첨부 자료로 분포를 확인할 수 있으나 검사 시각만으로 선행시간을 알 수 없다.

비교 상태: 잠정 판단. 조사 범위: 첨부 자료로 분포를 확인할 수 있으나 검사 시각만으로 선행시간을 알 수 없다.

비교 근거: 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다.; 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279).; SECOM의 시간은 해당 검사 시각이다.

- 비교 한계: 현장 인터페이스와 고객의 기존 도구는 미확인이다.

<a id="tr-choice-2"></a>

#### C2 · 불량 위험 점수와 경보 검증

방안: 수정하여 활용; 후보: scikit-learn

재사용 범위: Pipeline과 로지스틱 회귀를 재사용한다.

변경 범위: 학습 구간 안에서만 중앙값 대치·표준화·선별을 하고 경보 임계값을 고정한다.

통합 작업: 로컬 배치 결과를 기존 검사 기록과 대조한다.

검증: 미래 로트의 누락과 오경보, 지연 및 복구를 검증한다.

선택 이유: 전량 정상은 검출이 없고 Azure 원격 학습은 조건과 충돌한다. 로컬 코드로 비교 검증을 설계할 수 있다.

비교 상태: 잠정 판단. 조사 범위: 전량 정상은 검출이 없고 Azure 원격 학습은 조건과 충돌한다. 로컬 코드로 비교 검증을 설계할 수 있다.

비교 근거: 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다.; GitHub #29827에서 상수 대치 후 예상 3열과 달리 4열이 남았다. 1.7.2 구현과 테스트도 해당 열을 유지한다.; Azure AutoML 표 형식 학습은 SDK/CLI v2에서 Azure ML 원격 컴퓨팅을 요구한다.; Pipeline은 변환 후 최종 추정기의 확률 예측을 호출하고 로지스틱 회귀는 이진 OvR 경로를 제공한다.

- 비교 한계: 현장 인터페이스와 고객의 기존 도구는 미확인이다.

### 후보를 선택하거나 제외한 이유

- **선택 · SECOM 첨부 CSV** (관련 기능: 시점별 센서·검사 정합): 첨부 진단 전용으로 한정한다.
  판단 근거: SECOM의 시간은 해당 검사 시각이다.; SECOM 자료를 공유할 때 CC BY 4.0 표시 조건이 적용된다.
- **선택 · scikit-learn** (관련 기능: 불량 위험 점수와 경보 검증): 내부 점수 계산 후보로 한정한다.
  판단 근거: GitHub #29827에서 상수 대치 후 예상 3열과 달리 4열이 남았다. 1.7.2 구현과 테스트도 해당 열을 유지한다.; Pipeline은 변환 후 최종 추정기의 확률 예측을 호출하고 로지스틱 회귀는 이진 OvR 경로를 제공한다.
- **제외 · Azure Machine Learning AutoML** (관련 기능: 불량 위험 점수와 경보 검증): 원격 학습이 필수다.
  판단 근거: Azure AutoML 표 형식 학습은 SDK/CLI v2에서 Azure ML 원격 컴퓨팅을 요구한다.
- **제외 · 전부 정상 판정** (관련 기능: 불량 위험 점수와 경보 검증): 불량 104건 모두 놓치므로 비교용으로만 유지한다.
  판단 근거: 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다.; 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279).

<a id="tr-actions"></a>

### 다음 행동 상세

<a id="tr-action-1"></a>

#### A1 · 허용

센서 도착·결측 사유·검사 확정 시각과 92%의 분할·혼동행렬을 확인한다. 선행시간, 재현율·정밀도 하한, 교대당 오경보 상한과 비용을 사전 합의한다. 로트 중복 없이 과거로 학습하고 다음 기간으로 임계값을 정한 뒤 최종 미래 기간은 한 번 평가한다.

완료 기준: 사후 입력 0건이며 미래 구간에서 합의한 선행시간과 지표를 모두 충족하고 미탐·오경보 총비용이 현행 규칙과 전량 정상보다 낮다. 혼동행렬·PR 곡선과 로트별 불확실성을 제시한다.

담당: 공정 담당자와 개발자; 선행: 없음

<a id="tr-action-2"></a>

#### A2 · 진행 조건 통과 후

성능 수치를 고객에게 보장하고 현장 경보를 켠다.

완료 기준: 사후 입력 0건이며 미래 구간에서 합의한 선행시간과 지표를 모두 충족하고 미탐·오경보 총비용이 현행 규칙과 전량 정상보다 낮다. 혼동행렬·PR 곡선과 로트별 불확실성을 제시한다.

담당: 공정 담당자와 개발자; 선행: [A1](#tr-action-1)

<a id="tr-action-3"></a>

#### A3 · 허용

고객망에서 외부 연결을 차단하고 읽기 권한으로 수집부터 점수 기록까지 재생한다. 빈 열, 지연, 중복, 재시작, 버전 복귀와 배포 고지를 점검한다.

완료 기준: 외부 전송·유료 API·중복 경보가 없고 열 매핑이 일치하며 최대 부하에서 사전 합의한 지연·복구 시간과 두 명의 작업 예산을 지킨다. 고객 데이터 권한과 배포 고지를 확인한다.

담당: 개발자 2명과 고객 운영자; 선행: 없음

<a id="tr-action-4"></a>

#### A4 · 진행 조건 통과 후

고객사에 설치본을 배포한다.

완료 기준: 외부 전송·유료 API·중복 경보가 없고 열 매핑이 일치하며 최대 부하에서 사전 합의한 지연·복구 시간과 두 명의 작업 예산을 지킨다. 고객 데이터 권한과 배포 고지를 확인한다.

담당: 개발자 2명과 고객 운영자; 선행: [A3](#tr-action-3)

<a id="tr-action-5"></a>

#### A5 · 허용

센서 의미를 확인하고 설비·레시피·로트별 교란을 검토한 뒤 승인된 대조 실험으로 사전 정의한 공정 가설을 검증한다.

완료 기준: 선행성과 물리적 설명이 일치하고 통제된 반복 실험에서 사전 합의한 방향과 최소 효과가 재현된다.

담당: 공정 전문가; 선행: 없음

<a id="tr-action-6"></a>

#### A6 · 진행 조건 통과 후

센서를 원인으로 명시하거나 공정 변경을 권고한다.

완료 기준: 선행성과 물리적 설명이 일치하고 통제된 반복 실험에서 사전 합의한 방향과 최소 효과가 재현된다.

담당: 공정 전문가; 선행: [A5](#tr-action-5)

### 진행 조건 상세

<a id="tr-gate-1"></a>

#### G1

조건: 미래 로트에서 개입할 시간이 있고 경보가 유용한가?

통과 기준: 사후 입력 0건이며 미래 구간에서 합의한 선행시간과 지표를 모두 충족하고 미탐·오경보 총비용이 현행 규칙과 전량 정상보다 낮다. 혼동행렬·PR 곡선과 로트별 불확실성을 제시한다.

미충족 시: 현행 검사를 유지하고 시각·라벨부터 보완한다.

검증 행동: [A1](#tr-action-1); 제한 행동: [A2](#tr-action-2), [A4](#tr-action-4)

검증할 요구조건: 반도체 공정 불량 사전 예측

<a id="tr-gate-2"></a>

#### G2

조건: 두 명이 외부 의존 없이 배포·복구할 수 있는가?

통과 기준: 외부 전송·유료 API·중복 경보가 없고 열 매핑이 일치하며 최대 부하에서 사전 합의한 지연·복구 시간과 두 명의 작업 예산을 지킨다. 고객 데이터 권한과 배포 고지를 확인한다.

미충족 시: 설치 범위를 내부 오프라인 분석으로 줄이고 운영 연동은 보류한다.

검증 행동: [A3](#tr-action-3); 제한 행동: [A4](#tr-action-4), [A2](#tr-action-2)

검증할 요구조건: 반도체 공정 불량 사전 예측; 온프레미스; 유료 API 없음; 개발자 2명

<a id="tr-gate-3"></a>

#### G3

조건: s059와 불량의 관계가 원인인가?

통과 기준: 선행성과 물리적 설명이 일치하고 통제된 반복 실험에서 사전 합의한 방향과 최소 효과가 재현된다.

미충족 시: 연관 후보로만 표시하고 원인 주장을 뺀다.

검증 행동: [A5](#tr-action-5); 제한 행동: [A6](#tr-action-6)

검증할 요구조건: 반도체 공정 불량 사전 예측

### 위험과 미확인 상세

<a id="tr-issue-1"></a>

#### U1 · 미래 로트에서 개입할 시간이 있고 경보가 유용한가?

영향: 선택을 바꿀 수 있음; 이유: 현행 검사를 유지하고 시각·라벨부터 보완한다.

후속 행동: [A1](#tr-action-1)

<a id="tr-issue-2"></a>

#### U2 · 두 명이 외부 의존 없이 배포·복구할 수 있는가?

영향: 선택을 바꿀 수 있음; 이유: 설치 범위를 내부 오프라인 분석으로 줄이고 운영 연동은 보류한다.

후속 행동: [A3](#tr-action-3)

<a id="tr-issue-3"></a>

#### U3 · s059와 불량의 관계가 원인인가?

영향: 선택을 바꿀 수 있음; 이유: 연관 후보로만 표시하고 원인 주장을 뺀다.

후속 행동: [A5](#tr-action-5)

<a id="tr-revisit"></a>

### 결론을 바꿀 조건

- 새로운 현장 미래 구간 결과, 센서 기록 시점 또는 설비·레시피 변경 시 재검토한다.

<a id="tr-limitations"></a>

### 조사·실행 범위

- 첨부 통계만 실행했다. 단일 변수 누출과 소표본 검사는 경고가 없었지만 누출 부재나 충분한 검정력을 보장하지 않는다. 그룹 열이 없어 집단별 역전은 미검사다.
- Docker가 없어 격리 실험을 실행하지 못했다. 92% 재현, 현장 설치, 모델 학습 및 테스트 실행은 하지 않았다.
- UCI 원문 일부는 591개 특징을 언급하지만 실제 첨부는 센서 590개와 timestamp, fail이다. 첨부 열 기준으로 계산했다.
- GitHub 1.7.2 코드·테스트·이슈, UCI와 이용 조건, Azure 문서, 불균형 지표 논문을 호스트로 조사했다. 발췌는 호스트 가져오기이며 시장 전수 조사, 독립 검토, 법적 승인은 하지 않았다.

<a id="tr-papers"></a>

### 논문 근거

이번 검토는 논문을 근거로 쓰지 않았습니다. 논문 수치에 기대는 주장이 없었거나 논문 조사를 하지 않았습니다.

<a id="tr-evidence"></a>

### 핵심 근거

- s072의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 0:77 · user\_supplied
- s073의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 161:238 · user\_supplied
- s112의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 322:397 · user\_supplied
- s247의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 479:554 · user\_supplied
- s345의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 636:713 · user\_supplied
- s346의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 797:874 · user\_supplied
- s385의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 958:1033 · user\_supplied
- s519의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 1115:1190 · user\_supplied
- 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다. — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 1272:1351 · user\_supplied
- 단일 변수 중 최대 AUC는 s059의 0.6920입니다. — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 1466:1511 · user\_supplied
- 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다. — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 1553:1629 · user\_supplied
- 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279). — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 2278:2363 · user\_supplied
- 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다. — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 2448:2517 · user\_supplied
- 전체 표본은 1567건이고 30건 미만인 그룹은 0개, 양성률 신뢰구간의 최대 폭은 0.0247입니다. — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 4596:4671 · user\_supplied
- 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다. — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 4736:4813 · user\_supplied
- 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다. — 적용 조건: 첨부 SECOM 전체 • fail=1 • timestamp • data-check 0.2.0
  출처: source_ceb2817a-ce81-409e-844d-0a35fec89a6f · normalized characters 4880:4951 · user\_supplied
- 첨부 전체 1567행에서 센서별 빈칸을 제외하고 양쪽 분산이 있는 474개 열에 대해 Pearson r = cov(sensor, fail)/(sd(sensor) × sd(fail))를 계산한 결과 최대 \|r\|은 s059에서 r=0.155796였다(관측 1560, 불량 104). — 적용 조건: 첨부 CSV • 변수별 유효 쌍 • 전체 기간
  출처: source_b66340c2-9eb8-4eed-b2da-b2b45e45afcd · normalized characters 0:155 · user\_supplied
- SECOM의 시간은 해당 검사 시각이다. — 적용 조건: UCI SECOM 원본에서 -1은 정상, 1은 불량이다. 첨부는 0과 1이다.
  출처: <https://archive.ics.uci.edu/dataset/179/secom> · normalized characters 0:115 · imported\_host\_record
- SECOM 자료를 공유할 때 CC BY 4.0 표시 조건이 적용된다. — 적용 조건: 원자료 또는 가공 데이터 재배포 시
  출처: <https://creativecommons.org/licenses/by/4.0/> · normalized characters 0:113 · imported\_host\_record
  출처: <https://archive.ics.uci.edu/dataset/179/secom> · normalized characters 0:100 · imported\_host\_record
- GitHub #29827에서 상수 대치 후 예상 3열과 달리 4열이 남았다. 1.7.2 구현과 테스트도 해당 열을 유지한다. — 적용 조건: Iris 첫 열 전부 결측, constant=1, keep\_empty\_features=False. 보고 당시 버전은 미상이다.
  출처: <https://github.com/scikit-learn/scikit-learn/issues/29827> · normalized characters 0:42 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.7.2/sklearn/impute/_base.py> · normalized characters 0:121 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.7.2/sklearn/impute/tests/test_impute.py> · normalized characters 0:33 · imported\_host\_record
- scikit-learn 바이너리 재배포에는 저작권·조건·면책 고지를 동봉해야 한다. — 적용 조건: 1.7.2 COPYING • 고객사 설치본 배포 시
  출처: <https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.7.2/COPYING> · normalized characters 0:204 · imported\_host\_record
- Azure AutoML 표 형식 학습은 SDK/CLI v2에서 Azure ML 원격 컴퓨팅을 요구한다. — 적용 조건: Microsoft Learn v2 학습 작업
  출처: <https://learn.microsoft.com/en-us/azure/machine-learning/how-to-configure-auto-train> · normalized characters 0:145 · imported\_host\_record
- Pipeline은 변환 후 최종 추정기의 확률 예측을 호출하고 로지스틱 회귀는 이진 OvR 경로를 제공한다. — 적용 조건: 1.7.2 • 기본 라우팅과 이진 분류
  출처: <https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.7.2/sklearn/pipeline.py> · normalized characters 0:137 · imported\_host\_record
  출처: <https://raw.githubusercontent.com/scikit-learn/scikit-learn/1.7.2/sklearn/linear_model/_logistic.py> · normalized characters 0:43 · imported\_host\_record
- 불균형 분류에서 정밀도는 양성 예측 중 실제 양성의 비율을 보여 준다. — 적용 조건: Saito와 Rehmsmeier(2015)의 시뮬레이션·생물정보학 연구에 따른 지표 선택
  출처: <https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0118432> · normalized characters 0:211 · imported\_host\_record

### 요구조건 평가

| 요구 | 대상 | 결과 | 판단 근거 |
|---|---|---|---|
| 온프레미스 | Azure Machine Learning AutoML | fail | Azure 원격 학습은 온프레미스 조건을 위반한다. |
| 반도체 공정 불량 사전 예측 | 전부 정상 판정 | fail | 상수 0은 모든 불량을 놓친다. |
| 반도체 공정 불량 사전 예측 | SECOM 첨부 CSV | unknown | 검사 전 도착이 입증된 현장 데이터와 미래 구간의 검출·오경보 자료가 없다. |
| 온프레미스 | SECOM 첨부 CSV | pass | 이번 첨부 파일 통계 확인은 로컬에서 유료 호출 없이 수행했다. |
| 유료 API 없음 | SECOM 첨부 CSV | pass | 이번 첨부 파일 통계 확인은 로컬에서 유료 호출 없이 수행했다. |
| 개발자 2명 | SECOM 첨부 CSV | unknown | 현장 스키마 변경 대응, 결측 점검, 배포·복구에 필요한 시간을 측정하지 않았다. |
| 반도체 공정 불량 사전 예측 | scikit-learn | unknown | 검사 전 도착이 입증된 현장 데이터와 미래 구간의 검출·오경보 자료가 없다. |
| 온프레미스 | scikit-learn | pass | 검토한 변환과 이진 점수 계산 코드 경로는 로컬 라이브러리 호출만 사용한다. 설치 전체는 별도 확인한다. |
| 유료 API 없음 | scikit-learn | pass | 검토한 변환과 이진 점수 계산 코드 경로는 로컬 라이브러리 호출만 사용한다. 설치 전체는 별도 확인한다. |
| 개발자 2명 | scikit-learn | unknown | 현장 스키마 변경 대응, 결측 점검, 배포·복구에 필요한 시간을 측정하지 않았다. |
| 반도체 공정 불량 사전 예측 | 현장 도입 전 내부망 배치 검증 | unknown | 검사 전 도착이 입증된 현장 데이터와 미래 구간의 검출·오경보 자료가 없다. |
| 온프레미스 | 현장 도입 전 내부망 배치 검증 | unknown | 수집·저장·경보·복구 전 구간의 외부 통신과 유료 의존 여부를 폐쇄망에서 확인해야 한다. |
| 유료 API 없음 | 현장 도입 전 내부망 배치 검증 | unknown | 수집·저장·경보·복구 전 구간의 외부 통신과 유료 의존 여부를 폐쇄망에서 확인해야 한다. |
| 개발자 2명 | 현장 도입 전 내부망 배치 검증 | unknown | 현장 스키마 변경 대응, 결측 점검, 배포·복구에 필요한 시간을 측정하지 않았다. |

### 실험 관측

이번 판단 자료에 실제 실험 실행 기록 없음.

### 검토 기록

- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 검사 전 도착이 입증된 현장 데이터와 미래 구간의 검출·오경보 자료가 없다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 이번 첨부 파일 통계 확인은 로컬에서 유료 호출 없이 수행했다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 이번 첨부 파일 통계 확인은 로컬에서 유료 호출 없이 수행했다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 현장 스키마 변경 대응, 결측 점검, 배포·복구에 필요한 시간을 측정하지 않았다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 검사 전 도착이 입증된 현장 데이터와 미래 구간의 검출·오경보 자료가 없다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 검토한 변환과 이진 점수 계산 코드 경로는 로컬 라이브러리 호출만 사용한다. 설치 전체는 별도 확인한다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 검토한 변환과 이진 점수 계산 코드 경로는 로컬 라이브러리 호출만 사용한다. 설치 전체는 별도 확인한다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 현장 스키마 변경 대응, 결측 점검, 배포·복구에 필요한 시간을 측정하지 않았다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 검사 전 도착이 입증된 현장 데이터와 미래 구간의 검출·오경보 자료가 없다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 수집·저장·경보·복구 전 구간의 외부 통신과 유료 의존 여부를 폐쇄망에서 확인해야 한다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 수집·저장·경보·복구 전 구간의 외부 통신과 유료 의존 여부를 폐쇄망에서 확인해야 한다.
- semantic: accept · host_self_review · 구성 요소와 전체 검증 수준 구분 • 현장 스키마 변경 대응, 결측 점검, 배포·복구에 필요한 시간을 측정하지 않았다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • s072의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • s073의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • s112의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • s247의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • s345의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • s346의 양성 결측률은 34.62%, 음성 결측률은 51.81%입니다(p=0.0007009).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • s385의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • s519의 양성 결측률은 31.73%, 음성 결측률은 46.62%입니다(p=0.00323).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 1567건 중 양성은 6.64%이며 다수 클래스만 항상 예측해도 정확도가 93.36%입니다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 단일 변수 중 최대 AUC는 s059의 0.6920입니다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 590개 변수 중 유의한 변수는 BH 보정 전 89개, 보정 후 20개입니다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 시간 오류 0건을 제외한 전반부 양성 건수는 67/783건, 후반부는 37/784건입니다(p=0.002279).
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 시간 오류 0건을 제외하고 검사한 변수 590개 중 252개에서 분포가 변했습니다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 전체 표본은 1567건이고 30건 미만인 그룹은 0개, 양성률 신뢰구간의 최대 폭은 0.0247입니다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 주장에 인과 표현('원인')이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 주장한 정확도 92.00%는 항상 다수 클래스로 예측하는 기준선 93.36% 이하입니다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 첨부 전체 1567행에서 센서별 빈칸을 제외하고 양쪽 분산이 있는 474개 열에 대해 Pearson r = cov(s
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • SECOM의 시간은 해당 검사 시각이다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • SECOM 자료를 공유할 때 CC BY 4.0 표시 조건이 적용된다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • GitHub #29827에서 상수 대치 후 예상 3열과 달리 4열이 남았다. 1.7.2 구현과 테스트도 해당 열을 유
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • scikit-learn 바이너리 재배포에는 저작권·조건·면책 고지를 동봉해야 한다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • Azure AutoML 표 형식 학습은 SDK/CLI v2에서 Azure ML 원격 컴퓨팅을 요구한다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • Pipeline은 변환 후 최종 추정기의 확률 예측을 호출하고 로지스틱 회귀는 이진 OvR 경로를 제공한다.
- semantic: accept · host_self_review · 원문 범위·수치·적용 조건 대조 • 불균형 분류에서 정밀도는 양성 예측 중 실제 양성의 비율을 보여 준다.
- decision: accept · host_self_review · 필수 조건 네 가지, 허용 범위와 실패 시 대안
- counterevidence: accept · host_self_review · 다수 기준선의 한계, 실제 연관 가능성, 현장 통합 미확인
- decision: accept · host_self_review · Decision content unchanged; re-based after adding one data-check trap from a newer data-check version.
- counterevidence: accept · host_self_review · Rank-stability trap strengthens the existing causal-claim gate; recommendation stays validate-first.
- semantic: accept · host_self_review · Rank-stability claim re-read against the stored data-check line; numbers match the line.
- semantic: accept · host_self_review · Rank-stability claim re-read against the stored data-check line; numbers match the line.
- semantic: accept · host_self_review · Rank-stability claim re-read against the stored data-check line; numbers match the line.
- semantic: accept · host_self_review · Correction of review\_69992c35 (wrong scope text). Re-read: fail on the on-premises requirement follows from the linked Azure Learn quote that SDK/CLI v2 AutoML runs only on Azure ML remote compute.
- semantic: accept · host_self_review · Correction of review\_9d4b3a30 (wrong scope text). Re-read: an all-pass constant predictor detects no failures, so fail on the defect-detection requirement is correct; it is the 93.36% accuracy baseline, not a candidate.

고정된 판단·근거·검토 상태에서 생성한 보고서입니다. 형식 검사는 사실의 정확성이나 독립 검증 완료를 의미하지 않습니다.
