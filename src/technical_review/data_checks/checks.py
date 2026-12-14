"""Deterministic checks for common pitfalls in interpreting CSV data."""

import csv
import hashlib
import json
import math
import random
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path

from technical_review import __version__

_MISSING = {"", "na", "n/a", "null", "none", "nan"}


def wilson_interval(k, n, z=1.96):
    if not n:
        return 0.0, 1.0
    p = k / n
    scale = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / scale
    radius = z * math.sqrt((p * (1 - p) + z**2 / (4 * n)) / n) / scale
    return max(0.0, center - radius), min(1.0, center + radius)


def two_proportion_p(k1, n1, k2, n2):
    if not n1 or not n2:
        return 1.0
    pooled = (k1 + k2) / (n1 + n2)
    variance = pooled * (1 - pooled) * (1 / n1 + 1 / n2)
    return math.erfc(abs(k1 / n1 - k2 / n2) / math.sqrt(2 * variance)) if variance > 0 else 1.0


def mann_whitney(x, y):
    n1, n2 = len(x), len(y)
    if not n1 or not n2:
        return 0.5, 1.0
    ordered = sorted([(v, 1) for v in x] + [(v, 0) for v in y])
    n = n1 + n2
    start = ties = rank_sum = 0
    while start < n:
        end = start + 1
        while end < n and ordered[end][0] == ordered[start][0]:
            end += 1
        size = end - start
        ties += size**3 - size
        rank_sum += sum(label for _, label in ordered[start:end]) * (start + 1 + end) / 2
        start = end
    pairs = n1 * n2
    u = rank_sum - n1 * (n1 + 1) / 2
    variance = pairs / 12 * (n + 1 - ties / (n * (n - 1)))
    p = math.erfc(abs(u - pairs / 2) / math.sqrt(2 * variance)) if variance > 0 else 1.0
    return u / pairs, p


def pearson(x, y):
    try:
        return statistics.correlation(x, y)
    except statistics.StatisticsError:
        return None


def benjamini_hochberg(pvalues):
    n = len(pvalues)
    order = sorted(range(n), key=pvalues.__getitem__)
    adjusted = [1.0] * n
    bound = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        bound = adjusted[i] = min(bound, pvalues[i] * n / rank)
    return adjusted


def _column(values):
    try:
        return [float(v) if v is not None else None for v in values], True
    except ValueError:
        return values, False


def _timestamp(value):
    if value is None:
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except ValueError:
        try:
            date = datetime.fromisoformat(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return (date - datetime(1970, 1, 1, tzinfo=timezone.utc)).total_seconds()
        except ValueError:
            return None


def _rounded(value, key=None):
    if isinstance(value, dict):
        return {k: _rounded(v, k) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_rounded(v) for v in value]
    if not isinstance(value, float):
        return value
    # Keep tiny p-values visible: four significant figures instead of four decimals.
    return float(f"{value:.4g}") if key in ("p", "q", "q_min") else round(value, 4)


def _compare(features, first, second, minimum):
    for name, values in features.items():
        x = [values[i] for i in first if values[i] is not None]
        y = [values[i] for i in second if values[i] is not None]
        if min(len(x), len(y)) >= minimum:
            yield name, min(len(x), len(y)), *mann_whitney(x, y)


def _adjust(tests):
    return dict(zip(tests, benjamini_hochberg(list(tests.values())), strict=True))


def _rates(k1, n1, k2, n2):
    p = two_proportion_p(k1, n1, k2, n2)
    triggered = p < 0.01 and 10 * abs(k1 * n2 - k2 * n1) >= n1 * n2
    return triggered, p


def _binary_checks(add, features, labels, groups):
    pos = [i for i, v in enumerate(labels) if v == 1]
    neg = [i for i, v in enumerate(labels) if v == 0]
    a, b = len(pos), len(neg)
    n = a + b
    baseline = max(a, b) / n
    minority = min(a, b) / n
    add("class_imbalance", minority < 0.20, "high" if minority < 0.05 else "medium",
        dict(n=n, positive_rate=a / n, majority_baseline_accuracy=baseline, wilson_ci=wilson_interval(a, n)),
        f"{n}건 중 양성은 {a / n:.2%}이며 다수 클래스만 항상 예측해도 정확도가 {baseline:.2%}입니다.",
        "정확도가 소수 클래스의 오류를 가릴 수 있습니다.", "클래스별 재현율과 정밀도를 함께 보고하세요.")

    tests = {}
    aucs = {}
    for name, count, auc, p in _compare(features, pos, neg, 5):
        tests[name] = p
        if count >= 10:
            aucs[name] = auc
    leaks = [name for name, auc in aucs.items() if max(auc, 1 - auc) >= 0.98]
    impact = "결과가 반영된 변수는 성능을 부풀릴 수 있습니다."
    mitigation = "예측 시점에 알 수 있는 값인지 확인하세요."
    for name in leaks:
        add("leakage", True, "high", dict(column=name, auc=aucs[name]),
            f"{name} 단일 변수의 양성 구분 AUC는 {aucs[name]:.4f}입니다.", impact, mitigation)
    if not leaks:
        best = max(aucs, key=aucs.get, default=None)
        message = (f"단일 변수 중 최대 AUC는 {best}의 {aucs[best]:.4f}입니다."
                   if best is not None else "AUC를 계산할 수 있는 변수가 없습니다.")
        add("leakage", False, "high", dict(column=best, auc=aucs.get(best)), message, impact, mitigation)
    if len(features) >= 5:
        adjusted = _adjust(tests)
        raw = [name for name, p in tests.items() if p < 0.05]
        lost = [name for name in raw if adjusted[name] >= 0.05]
        kept = len(raw) - len(lost)
        add("multiple_comparisons", bool(lost), "medium",
            dict(features_tested=len(tests), raw_significant=len(raw), bh_significant=kept,
                 columns_lost=lost),
            f"{len(tests)}개 변수 중 유의한 변수는 BH 보정 전 {len(raw)}개, 보정 후 {kept}개입니다.",
            "반복 검정으로 우연한 차이가 나타날 수 있습니다.", "BH 보정 결과를 사용하고 별도 표본에서 검증하세요.")

    if len(groups) < 2:
        return
    compared = 0
    reversal = False
    impact = "그룹 구성에 따라 전체 관계가 뒤집힐 수 있습니다."
    mitigation = "그룹별 관계와 그룹 비중을 함께 확인하세요."
    for name, values in features.items():
        def correlation(indices, data=values):
            valid = [i for i in indices if data[i] is not None and labels[i] is not None]
            if len(valid) >= 10:
                return pearson([data[i] for i in valid], [labels[i] for i in valid])
            return None

        overall = correlation(range(len(labels)))
        within = {g: r for g, ids in groups.items() if (r := correlation(ids)) is not None}
        if overall is not None and len(within) >= 2:
            compared += 1
            opposite = sum(r * overall < 0 for r in within.values())
            if abs(overall) < 0.10 or opposite * 2 <= len(within):
                continue
            reversal = True
            add("simpson", True, "high",
                dict(column=name, overall_r=overall, group_r=within),
                f"{name}의 전체 상관계수는 {overall:.4f}이며 {len(within)}개 그룹 중 {opposite}개에서 부호가 반대입니다.",
                impact, mitigation)
    if not reversal:
        add("simpson", False, "high", dict(features_compared=compared),
            f"{compared}개 변수의 전체 상관계수와 그룹별 상관계수를 비교했습니다.", impact, mitigation)


def _ranking(features, labels, ids):
    """Features ordered by single-feature separation, max(AUC, 1 - AUC), within the given rows."""
    pos = [i for i in ids if labels[i] == 1]
    neg = [i for i in ids if labels[i] == 0]
    strength = {name: max(auc, 1 - auc) for name, count, auc, _ in _compare(features, pos, neg, 5) if count >= 10}
    return sorted(strength, key=lambda name: (-strength[name], name)), strength


def _rank_stability(add, features, labels, first, second, top_k=10, null_reps=20):
    """Compare the time-ordered halves with random halves of the same rows, so ordinary sampling noise sets the bar."""
    if len(features) < 2 * top_k:
        return
    overall, strength = _ranking(features, labels, range(len(labels)))
    halves = [_ranking(features, labels, ids)[0] for ids in (first, second)]
    if not overall or any(len(order) < top_k for order in halves):
        return
    best = overall[0]

    def measure(orders):
        ranks = [order.index(best) + 1 if best in order else None for order in orders]
        worst = max(len(features) + 1 if rank is None else rank for rank in ranks)
        return ranks, worst, len(set(orders[0][:top_k]) & set(orders[1][:top_k]))

    ranks, worst, kept = measure(halves)
    rng = random.Random(0)
    rows = [*first, *second]
    null_worst, null_kept = [], []
    for _ in range(null_reps):
        shuffled = rows[:]
        rng.shuffle(shuffled)
        orders = [_ranking(features, labels, ids)[0] for ids in (shuffled[:len(first)], shuffled[len(first):])]
        _, w, k = measure(orders)
        null_worst.append(w)
        null_kept.append(k)
    triggered = worst > max(null_worst) or kept < min(null_kept)
    shown = ["제외" if rank is None else f"{rank}위" for rank in ranks]
    add("rank_stability", triggered, "high",
        dict(column=best, auc=strength[best], rank_first=ranks[0], rank_second=ranks[1],
             top_first=halves[0][:top_k], top_second=halves[1][:top_k], top_overlap=kept,
             random_splits=null_reps, random_worst_rank_max=max(null_worst),
             random_overlap_min=min(null_kept), random_overlap_median=sorted(null_kept)[null_reps // 2]),
        f"전체에서 가장 강한 변수 {best}는 시간순 전반부 {shown[0]}, 후반부 {shown[1]}입니다. "
        f"시간과 무관하게 무작위로 반씩 나눈 {null_reps}번에서는 가장 낮을 때도 {max(null_worst)}위였습니다. "
        f"전반부 상위 {top_k}개 중 후반부 상위 {top_k}개에 남은 변수는 {kept}개입니다"
        f"(무작위 분할에서는 {min(null_kept)}~{max(null_kept)}개).",
        "가장 강한 변수가 무작위로 나눌 때보다 시간순으로 나눌 때 크게 바뀌면 공정이나 수집 조건이 시기에 따라 달라졌다는 "
        "신호이며, 그 변수를 원인이나 핵심 지표로 볼 근거가 약합니다.",
        "시간순으로 나눈 구간마다 상위 변수가 유지되는지 확인한 뒤 해석하고, 바뀐 변수는 공정 지식으로 따로 검증하세요.")

def _drift(add, notes, features, labels, times):
    pairs = sorted((t, i) for i, v in enumerate(times) if (t := _timestamp(v)) is not None)
    ordered = [i for _, i in pairs]
    mid = len(ordered) // 2
    first, second = ordered[:mid], ordered[mid:]
    excluded = len(times) - len(ordered)
    if len(ordered) < 20 or 2 * len(ordered) < len(times):
        notes.append(f"시간 값 {len(times)}개 중 {len(ordered)}개만 해석되어 시간 변화와 순위 안정성 검사를 생략했습니다. "
                     "숫자(유닉스 시각)나 ISO 8601 형식(예: 2008-07-19 11:55:00)을 사용하세요.")
        return
    mitigation = "무작위 교차 검증 대신 시간순으로 데이터를 나누고 분포 변화 후 다시 검증하세요."
    if labels:
        def counts(ids):
            known = [labels[i] for i in ids if labels[i] is not None]
            return sum(known), len(known)

        k1, n1 = counts(first)
        k2, n2 = counts(second)
        triggered, p = _rates(k1, n1, k2, n2)
        # A rare outcome can halve without moving 10 points; flag a 1.5x relative change too.
        lo, hi = sorted((k1 * n2, k2 * n1))
        triggered = triggered or (p < 0.01 and 2 * hi >= 3 * lo)
        add("time_drift", triggered, "high",
            dict(excluded=excluded, rate_first=k1 / n1 if n1 else None,
                 rate_second=k2 / n2 if n2 else None, p=p),
            f"시간 오류 {excluded}건을 제외한 전반부 양성 건수는 {k1}/{n1}건, 후반부는 {k2}/{n2}건입니다(p={p:.4g}).",
            "시간에 따라 양성 비율이 달라지면 기존 예측 기준이 맞지 않을 수 있습니다.", mitigation)
        _rank_stability(add, features, labels, first, second)
    tests = {name: p for name, _, _, p in _compare(features, first, second, 1)}
    drifting = [name for name, q in _adjust(tests).items() if q < 0.01]
    add("time_drift", bool(drifting), "medium",
        dict(excluded=excluded, features_tested=len(tests), drifting=drifting),
        f"시간 오류 {excluded}건을 제외하고 검사한 변수 {len(tests)}개 중 {len(drifting)}개에서 분포가 변했습니다.",
        "미래 데이터에서 모델 성능이 달라질 수 있습니다.", mitigation)


_POSITIVE_WORDS = {"1", "1.0", "true", "yes", "y", "fail", "failed", "failure", "defect", "defective", "positive",
                   "abnormal", "불량", "실패", "이상", "양성", "결함"}
# A cue followed (Korean) or preceded (English) by one of these is a denial, not a causal claim.
_NEGATION_AFTER = ("아니", "아님", "없", "않", "모르")
_NEGATION_BEFORE = ("not ", "no ", "n't ", "never ")


def _same_number(value, text):
    try:
        return float(text) == value
    except ValueError:
        return False


def _shown_value(value):
    return f"'{int(value) if isinstance(value, float) and value.is_integer() else value}'"


def _asserted_cues(text):
    cues = []
    for cue in _CAUSAL_CUES:
        for match in re.finditer(re.escape(cue), text):
            after = text[match.end():match.end() + 12]
            before = text[max(0, match.start() - 20):match.start()]
            if not any(word in after for word in _NEGATION_AFTER) and not any(word in before for word in _NEGATION_BEFORE):
                cues.append(cue)
                break
    return cues


_CAUSAL_CUES = ("원인", "때문", "영향을 준", "영향을 미", "유발", "일으키", "결정한다",
                "cause", "because", "leads to", "drives", "results in")
_ACCURACY = re.compile(r"(?:정확도|accuracy)\D{0,12}?(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%\s*(?:의\s*)?(?:정확도|accuracy)",
                       re.IGNORECASE)


def _claim_checks(add, claim, labels):
    """Compare the strength of the claim's wording with what an observational table can show."""
    lowered = claim.lower()
    cues = _asserted_cues(lowered)
    add("causal_leap", bool(cues), "high", dict(causal_cues=cues, supported_level="association"),
        (f"주장에 인과 표현({', '.join(repr(c) for c in cues)})이 있지만 관찰 데이터인 이 CSV로는 연관까지만 보일 수 있습니다."
         if cues else "주장에 인과 표현이 없어 관찰 데이터로 다룰 수 있는 연관 수준입니다."),
        "상관이 높은 변수를 원인으로 보고 조치하면 효과가 없거나 진짜 원인을 놓칠 수 있습니다.",
        "원인이라고 말하려면 통제 실험이나 조건을 바꾼 전후 비교 같은 개입 근거를 확보하고, 그 전에는 '관련이 있다'로 표현하세요.")
    match = _ACCURACY.search(claim)
    if match and labels:
        claimed = float(match.group(1) or match.group(2)) / 100
        known = [v for v in labels if v is not None]
        baseline = max(known.count(0), known.count(1)) / len(known)
        add("overclaim", claimed <= baseline, "high",
            dict(claimed_accuracy=claimed, majority_baseline_accuracy=baseline),
            (f"주장한 정확도 {claimed:.2%}는 항상 다수 클래스로 예측하는 기준선 {baseline:.2%} 이하입니다."
             if claimed <= baseline else
             f"주장한 정확도 {claimed:.2%}는 다수 클래스 기준선 {baseline:.2%}보다 높습니다."),
            "정확도 수치만으로는 모델이 아무것도 학습하지 못했는지 구별할 수 없습니다.",
            "기준선과 함께 소수 클래스의 재현율·정밀도를 보고하고, 시간순으로 분리한 검증 데이터에서 측정하세요.")


def run_checks(csv_path: Path, claim: str, target: str | None = None, time: str | None = None,
               group: str | None = None, positive: str | None = None) -> dict:
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        names = reader.fieldnames or []
        for name in (target, time, group):
            if name is not None and name not in names:
                raise ValueError(f"CSV column does not exist: {name}")
        columns = {name: [] for name in names}
        if len(columns) != len(names):
            raise ValueError("CSV column names must be unique.")
        for row in reader:
            for name, values in columns.items():
                value = (row[name] or "").strip()
                values.append(None if value.lower() in _MISSING else value)
    n = len(columns[names[0]]) if names else 0
    if n < 2:
        raise ValueError("CSV requires at least 2 data rows.")
    with csv_path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()

    notes, findings, traps, lines = [], [], [], []

    def add(check, triggered, severity, stats, message, impact, mitigation):
        stats = _rounded(stats)
        message = message.replace("\r", "\\r").replace("\n", "\\n")
        status = "TRIGGERED" if triggered else "ok"
        line = f"[{check}] {status} {message} | stats={json.dumps(stats, ensure_ascii=False, sort_keys=True)}"
        lines.append(line)
        findings.append(dict(check=check, triggered=triggered, severity=severity, statistics=stats,
                             message=message, impact=impact, mitigation=mitigation))
        if triggered:
            traps.append(dict(category="data_interpretation", severity=severity, statement=message,
                              impact=impact, mitigation=mitigation, evidence_line=line))

    labels = []
    if target is not None:
        values, _ = _column(columns[target])
        classes = sorted(set(values) - {None}, key=str)
        if len(classes) == 2:
            if positive is None:
                known = [c for c in classes if str(c).strip().lower() in _POSITIVE_WORDS]
                chosen = known[0] if len(known) == 1 else classes[1]
            else:
                matches = [c for c in classes if str(c) == positive or (isinstance(c, float) and _same_number(c, positive))]
                if not matches:
                    raise ValueError(f"Positive label {positive!r} is not one of the target values: {', '.join(map(str, classes))}.")
                chosen = matches[0]
            labels = [None if v is None else int(v == chosen) for v in values]
            notes.append(f"{target}의 양성 값은 {_shown_value(chosen)}(으)로 보았습니다. 다르면 --positive로 지정하세요.")
        else:
            notes.append(f"{target}의 결측 제외 값이 {len(classes)}종이므로 이진 클래스 검사를 생략했습니다.")
    features = {}
    for name in names:
        if name not in (target, time, group):
            values, numeric = _column(columns[name])
            if numeric:
                features[name] = values
    groups = {}
    if group is not None:
        for i, key in enumerate(columns[group]):
            if key is not None:
                groups.setdefault(key, []).append(i)

    rates = {name: values.count(None) / n for name, values in columns.items()}
    impact = "결측 여부 자체가 예측에 영향을 줄 수 있습니다."
    mitigation = "클래스별 수집 절차와 결측 처리 방식을 확인하세요."
    a, b = labels.count(1), labels.count(0)
    if min(a, b) >= 20:
        tests, candidates = {}, {}
        for name, values in features.items():
            missing = [labels[i] for i, value in enumerate(values) if value is None]
            k1, k2 = missing.count(1), missing.count(0)
            triggered, p = _rates(k1, a, k2, b)
            tests[name] = p
            if triggered:
                candidates[name] = (k1, k2, p)
        q = _adjust(tests)
        for name, (k1, k2, p) in candidates.items():
            if q[name] < 0.05:
                add("missingness", True, "high", dict(column=name, rate_pos=k1 / a, rate_neg=k2 / b, p=p, q=q[name]),
                    f"{name}의 양성 결측률은 {k1 / a:.2%}, 음성 결측률은 {k2 / b:.2%}입니다(BH 보정 q={q[name]:.4g}).",
                    impact, mitigation)
        if candidates and not findings:
            add("missingness", False, "medium",
                dict(features_tested=len(tests), raw_candidates=sorted(candidates), q_min=min(q[n] for n in candidates)),
                f"결측률이 클래스별로 다른 변수는 보정 전 {len(candidates)}개였지만 {len(tests)}개 변수에 대한 "
                f"BH 보정 후에는 0개입니다(최소 q={min(q[n] for n in candidates):.4g}). 탐색 후보로만 보세요.",
                impact, mitigation)
    if not findings:
        highest = max(rates, key=rates.get)
        add("missingness", False, "high", dict(column=highest, max_missing_rate=rates[highest]),
            f"전체 열 중 최대 결측률은 {highest}의 {rates[highest]:.2%}입니다.", impact, mitigation)
    if labels:
        _binary_checks(add, features, labels, groups)
    if time is not None:
        _drift(add, notes, features, labels, columns[time])

    small = {key: len(ids) for key, ids in groups.items() if len(ids) < 30}
    widths = []
    if labels:
        for ids in [range(n), *groups.values()]:
            known = [labels[i] for i in ids if labels[i] is not None]
            if known:
                low, high = wilson_interval(sum(known), len(known))
                widths.append(high - low)
    width = max(widths, default=None)
    detail = f", 양성률 신뢰구간의 최대 폭은 {width:.4f}" if widths else ""
    add("small_sample", n < 30 or bool(small) or (width is not None and width > 0.20), "medium",
        dict(n=n, small_groups=small, max_ci_width=width),
        f"전체 표본은 {n}건이고 30건 미만인 그룹은 {len(small)}개{detail}입니다.",
        "표본이 적으면 추정치의 불확실성이 커집니다.", "표본을 추가하고 신뢰구간을 함께 보고하세요.")
    _claim_checks(add, claim, labels)

    return {
        "tool": "tech-review data-check", "version": __version__, "claim": claim,
        "dataset": {"path": str(csv_path), "sha256": digest, "rows": n, "columns": names},
        "parameters": {"target": target, "time": time, "group": group, "positive": positive},
        "findings": findings, "traps": traps, "report_lines": lines, "notes": notes,
    }
