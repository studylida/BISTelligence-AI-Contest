"""Stratified paired case-cluster bootstrap; repetitions remain in their case."""

from __future__ import annotations

import math
import random
from collections import defaultdict
from statistics import fmean


def percentile(values: list[float], probability: float) -> float:
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def paired_case_bootstrap(clusters: list[dict], *, iterations: int = 10000, seed: int = 20261211, multiplicity: int = 8) -> dict:
    """Cluster fields: case_id, domain, quality_product/baseline, time_product/baseline.

    Values are per-case means across all predeclared repetitions. Time values
    already include the predeclared cap for failed/unusable runs. Time is a ratio
    of arithmetic means, not the average of individual case ratios.
    """
    if not clusters or iterations < 100 or multiplicity < 1:
        raise ValueError("Nonempty paired cases, at least 100 resamples, and positive multiplicity are required.")
    if len({item["case_id"] for item in clusters}) != len(clusters):
        raise ValueError("A case may appear only once as a bootstrap cluster.")
    grouped = defaultdict(list)
    for item in clusters:
        grouped[item["domain"]].append(item)
    all_time = all(item.get("time_product") is not None and item.get("time_baseline") is not None for item in clusters)
    quality_point = fmean(item["quality_product"] - item["quality_baseline"] for item in clusters)
    baseline_time = fmean(item["time_baseline"] for item in clusters) if all_time else None
    time_point = fmean(item["time_product"] for item in clusters) / baseline_time if all_time and baseline_time > 0 else None
    rng = random.Random(seed)
    quality_samples = []
    time_samples = []
    for _ in range(iterations):
        sampled = [values[rng.randrange(len(values))] for values in grouped.values() for _ in values]
        quality_samples.append(fmean(item["quality_product"] - item["quality_baseline"] for item in sampled))
        if time_point is not None:
            denominator = fmean(item["time_baseline"] for item in sampled)
            if denominator <= 0:
                # A zero-duration denominator makes time-ratio inference undefined;
                # it is not repaired by epsilon or dropping that resample.
                time_samples = []
                time_point = None
            elif time_point is not None:
                time_samples.append(fmean(item["time_product"] for item in sampled) / denominator)
    alpha = 0.05 / multiplicity

    def intervals(point, samples):
        if point is None or len(samples) != iterations:
            return {"point": point, "descriptive_95": None, "simultaneous": None, "status": "not_estimable"}
        return {"point": point,
                "descriptive_95": [percentile(samples, 0.025), percentile(samples, 0.975)],
                "simultaneous": [percentile(samples, alpha / 2), percentile(samples, 1 - alpha / 2)],
                "status": "estimated"}

    return {"method": "stratified_paired_case_cluster_percentile_bootstrap",
            "case_clusters": len(clusters), "domain_counts": {key: len(value) for key, value in grouped.items()},
            "iterations": iterations, "seed": seed, "multiplicity": multiplicity,
            "simultaneous_confidence": 1 - alpha,
            "quality_difference": intervals(quality_point, quality_samples),
            "review_time_ratio": intervals(time_point, time_samples),
            "limitations": ["Repetitions are grouped within cases; they are not independent cases.",
                            "Percentile bootstrap intervals from a small case set do not guarantee population-wide performance."]}
