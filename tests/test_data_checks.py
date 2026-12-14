"""Synthetic test data only."""

import csv
import json
import random
from datetime import date, timedelta

import pytest
from typer.testing import CliRunner

from technical_review.data_checks import run_checks
from technical_review.interfaces.cli import app

CLAIM = "Features predict the target."


def write_csv(tmp_path, header, rows):
    path = tmp_path / "synthetic.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def detected(result, check):
    finding, = [f for f in result["findings"] if f["check"] == check and f["triggered"]]
    assert any(
        trap["category"] == "data_interpretation" and trap["statement"] == finding["message"]
        and trap["evidence_line"].startswith(f"[{check}] TRIGGERED ")
        for trap in result["traps"]
    )
    return finding


def test_informative_missingness(tmp_path):
    rng = random.Random(1)
    rows = [(y, None if i < (40 if y else 5) else rng.random()) for y in (0, 1) for i in range(100)]
    path = write_csv(tmp_path, ["target", "lab"], rows)
    stats = detected(run_checks(path, CLAIM, target="target"), "missingness")["statistics"]
    assert (stats["column"], stats["rate_pos"], stats["rate_neg"]) == ("lab", 0.4, 0.05)
    # p-values keep significant figures instead of collapsing to 0.0.
    assert 0 < stats["p"] < 1e-5


def test_class_imbalance(tmp_path):
    labels = [1] * 6 + [0] * 194
    random.Random(2).shuffle(labels)
    path = write_csv(tmp_path, ["target"], [(y,) for y in labels])
    finding = detected(run_checks(path, CLAIM, target="target"), "class_imbalance")
    assert finding["severity"] == "high"
    assert finding["statistics"]["majority_baseline_accuracy"] == 0.97


def test_leakage(tmp_path):
    rng = random.Random(3)
    rows = [(y, y * 10 + rng.random() / 10, rng.random()) for y in [0, 1] * 100]
    path = write_csv(tmp_path, ["target", "leak", "noise"], rows)
    result = run_checks(path, CLAIM, target="target")
    stats = detected(result, "leakage")["statistics"]
    assert stats["column"] == "leak"
    assert stats["auc"] >= 0.98
    assert sum(f["check"] == "leakage" for f in result["findings"]) == 1


def test_multiple_comparisons(tmp_path):
    rng = random.Random(42)
    features = [f"noise{i}" for i in range(40)]
    rows = [[i % 2, *(rng.random() for _ in features)] for i in range(60)]
    path = write_csv(tmp_path, ["target", *features], rows)
    stats = detected(run_checks(path, CLAIM, target="target"), "multiple_comparisons")["statistics"]
    assert stats["features_tested"] == 40
    assert stats["raw_significant"] > 0
    assert stats["bh_significant"] < stats["raw_significant"]


def test_simpson(tmp_path):
    rng = random.Random(4)
    rows = []
    for group, offset, positives in [("A", 0, 90), ("B", 10, 10)]:
        for i in range(100):
            y = int(i < positives)
            rows.append((y, group, offset + y + rng.random(), i))
    path = write_csv(tmp_path, ["target", "group", "score", "index"], rows)
    result = run_checks(path, CLAIM, target="target", group="group")
    stats = detected(result, "simpson")["statistics"]
    assert stats["column"] == "score"
    assert stats["overall_r"] <= -0.10
    assert all(stats["group_r"][g] > 0 for g in ("A", "B"))
    assert sum(f["check"] == "simpson" for f in result["findings"]) == 1


def iso_day(i):
    return (date(2024, 1, 1) + timedelta(days=i)).isoformat()


def test_time_drift(tmp_path):
    rows = [(int(i % 100 < (20 if i < 100 else 60)), iso_day(i)) for i in range(200)]
    random.Random(5).shuffle(rows)
    path = write_csv(tmp_path, ["target", "date"], rows)
    stats = detected(run_checks(path, CLAIM, target="target", time="date"), "time_drift")["statistics"]
    assert (stats["rate_first"], stats["rate_second"]) == (0.2, 0.6)


def test_time_drift_of_rare_outcome(tmp_path):
    # Synthetic: the positive rate halves (8% -> 4%), a 4-point change.
    rows = [(int(i % 100 < (8 if i < 1000 else 4)), iso_day(i)) for i in range(2000)]
    path = write_csv(tmp_path, ["target", "date"], rows)
    stats = detected(run_checks(path, CLAIM, target="target", time="date"), "time_drift")["statistics"]
    assert (stats["rate_first"], stats["rate_second"]) == (0.08, 0.04)


def test_small_sample(tmp_path):
    rng = random.Random(6)
    path = write_csv(tmp_path, ["target", "x"], [(i % 2, rng.random()) for i in range(12)])
    assert detected(run_checks(path, CLAIM, target="target"), "small_sample")["statistics"]["n"] == 12


def test_clean_data_has_one_summary_per_check(tmp_path):
    rng = random.Random(7)
    rows = [(i % 2, i // 100, iso_day(i), rng.random(), rng.random(), rng.random()) for i in range(300)]
    path = write_csv(tmp_path, ["target", "group", "date", "x", "y", "z"], rows)
    result = run_checks(path, CLAIM, target="target", group="group", time="date")
    assert result["traps"] == []
    leakage, simpson = [f for f in result["findings"] if f["check"] in ("leakage", "simpson")]
    assert leakage["statistics"]["column"] in ("x", "y", "z")
    assert simpson["statistics"]["features_compared"] == 3
    for summary in (leakage, simpson):
        check = summary["check"]
        assert not summary["triggered"]
        assert sum(line.startswith(f"[{check}] ok ") for line in result["report_lines"]) == 1


def _ranked_rows(signal_first, signal_second, seed):
    # Synthetic: 25 noise features; listed features separate the classes in the given half only.
    rng = random.Random(seed)
    rows = []
    for i in range(400):
        y = i % 4 == 0
        active = signal_first if i < 200 else signal_second
        values = [rng.gauss(0, 1) + (2.0 - 0.1 * active.index(j) if y and j in active else 0) for j in range(25)]
        rows.append((int(y), iso_day(i), *values))
    return rows


def test_rank_stability_flags_a_top_feature_that_fades(tmp_path):
    rows = _ranked_rows(list(range(0, 10)), list(range(10, 20)), 12)
    path = write_csv(tmp_path, ["target", "date", *[f"x{j:02d}" for j in range(25)]], rows)
    stats = detected(run_checks(path, CLAIM, target="target", time="date"), "rank_stability")["statistics"]
    low, high = sorted((stats["rank_first"], stats["rank_second"]))
    assert low <= 10 < high
    assert stats["top_overlap"] == 0 < stats["random_overlap_min"]
    assert stats["random_splits"] == 20


def test_rank_stability_is_quiet_on_pure_noise_without_a_time_effect(tmp_path):
    # Synthetic: the same weak signal in both halves plus noise, so time order means nothing.
    rows = _ranked_rows([0, 1, 2], [0, 1, 2], 21)
    rows = [(y, d, *[v * 0.2 if j < 3 else v for j, v in enumerate(vals)]) for y, d, *vals in rows]
    path = write_csv(tmp_path, ["target", "date", *[f"x{j:02d}" for j in range(25)]], rows)
    finding, = [f for f in run_checks(path, CLAIM, target="target", time="date")["findings"]
                if f["check"] == "rank_stability"]
    assert not finding["triggered"]


def test_rank_stability_is_quiet_when_the_top_features_hold(tmp_path):
    rows = _ranked_rows(list(range(10)), list(range(10)), 13)
    path = write_csv(tmp_path, ["target", "date", *[f"x{j:02d}" for j in range(25)]], rows)
    finding, = [f for f in run_checks(path, CLAIM, target="target", time="date")["findings"]
                if f["check"] == "rank_stability"]
    assert not finding["triggered"]
    assert finding["statistics"]["rank_first"] <= 10 and finding["statistics"]["rank_second"] <= 10


def test_causal_wording_and_accuracy_below_baseline(tmp_path):
    rng = random.Random(10)
    path = write_csv(tmp_path, ["target", "x"], [(int(i % 10 == 0), rng.random()) for i in range(200)])
    claim = "x로 불량을 85% 정확도로 예측할 수 있고, x가 불량 원인이다."
    result = run_checks(path, claim, target="target")
    assert detected(result, "causal_leap")["statistics"]["causal_cues"] == ["원인"]
    stats = detected(result, "overclaim")["statistics"]
    assert (stats["claimed_accuracy"], stats["majority_baseline_accuracy"]) == (0.85, 0.9)


def test_associational_wording_is_not_a_leap(tmp_path):
    rng = random.Random(11)
    path = write_csv(tmp_path, ["target", "x"], [(i % 2, rng.random()) for i in range(200)])
    for claim in ("센서 x와 불량 여부의 관계를 탐색한다.", "x is correlated with the target at 95% accuracy."):
        result = run_checks(path, claim, target="target")
        assert not [f for f in result["findings"] if f["check"] in ("causal_leap", "overclaim") and f["triggered"]]


def test_unknown_column(tmp_path):
    path = write_csv(tmp_path, ["target"], [(0,), (1,)])
    with pytest.raises(ValueError, match="unknown"):
        run_checks(path, CLAIM, target="unknown")


def test_single_row(tmp_path):
    path = write_csv(tmp_path, ["target"], [(1,)])
    with pytest.raises(ValueError, match="at least 2"):
        run_checks(path, CLAIM, target="target")


def test_determinism(tmp_path):
    rng = random.Random(8)
    path = write_csv(tmp_path, ["target", "x"], [(i % 2, rng.random()) for i in range(200)])
    assert run_checks(path, CLAIM, target="target") == run_checks(path, CLAIM, target="target")


def test_data_check_cli(tmp_path):
    rng = random.Random(9)
    path = write_csv(tmp_path, ["target", "x"], [(i % 2, rng.random()) for i in range(200)])
    output = tmp_path / "report.json"
    result = CliRunner().invoke(app, [
        "data-check", "--csv", str(path), "--claim", CLAIM, "--target", "target", "--output", str(output),
    ])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    report = output.with_suffix(".txt")
    assert output.is_file() and report.is_file()
    assert json.loads(output.read_text(encoding="utf-8")) == payload
    assert report.read_text(encoding="utf-8").splitlines() == payload["report_lines"]


def test_missingness_that_does_not_survive_correction_is_only_a_candidate(tmp_path):
    rng = random.Random(3)
    rows = []
    for y in (0, 1):
        for i in range(200):
            row = [y, None if i < (34 if y else 14) else rng.random()]
            row += [rng.random() for _ in range(300)]
            rows.append(row)
    path = write_csv(tmp_path, ["target", "weak", *[f"n{k}" for k in range(300)]], rows)
    result = run_checks(path, CLAIM, target="target")
    weak = [f for f in result["findings"] if f["check"] == "missingness"]
    assert len(weak) == 1 and not weak[0]["triggered"]
    assert weak[0]["statistics"]["raw_candidates"] == ["weak"] and weak[0]["statistics"]["q_min"] >= 0.05


def test_unreadable_time_skips_time_checks_instead_of_passing(tmp_path):
    rows = [(i % 2, f"day {i}", i) for i in range(60)]
    path = write_csv(tmp_path, ["target", "when", "x"], rows)
    result = run_checks(path, CLAIM, target="target", time="when")
    assert not [f for f in result["findings"] if f["check"] in ("time_drift", "rank_stability")]
    assert any("0개만 해석되어" in note for note in result["notes"])


@pytest.mark.parametrize("positive", [None, "불량"])
def test_named_failure_label_is_the_positive_class(tmp_path, positive):
    rows = [("불량" if i < 10 else "정상", i) for i in range(100)]
    path = write_csv(tmp_path, ["result", "x"], rows)
    stats = detected(run_checks(path, CLAIM, target="result", positive=positive), "class_imbalance")["statistics"]
    assert stats["positive_rate"] == 0.1


def test_unknown_positive_label_is_rejected(tmp_path):
    path = write_csv(tmp_path, ["result", "x"], [("불량", 1), ("정상", 2)] * 20)
    with pytest.raises(ValueError, match="Positive label"):
        run_checks(path, CLAIM, target="result", positive="fail")


@pytest.mark.parametrize("claim", ["s059는 불량의 원인이 아니다", "We do not claim x causes failures"])
def test_denied_causation_is_not_a_leap(tmp_path, claim):
    path = write_csv(tmp_path, ["target", "x"], [(i % 2, i) for i in range(40)])
    leap, = [f for f in run_checks(path, claim, target="target")["findings"] if f["check"] == "causal_leap"]
    assert not leap["triggered"]
