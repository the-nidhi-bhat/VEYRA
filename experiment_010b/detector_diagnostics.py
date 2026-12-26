"""Cluster-aware diagnostics for pairwise black-box response signals.

All feature discovery on Experiment 010's held-out clusters is post hoc. This
module reports descriptive ROC/PR and calibration-threshold results; it does
not turn those observations into a confirmatory detector claim.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from statistics import mean, median, pstdev


BOOTSTRAP_REPLICATES = 5000
BOOTSTRAP_SEED = 101010
OPERATING_QUANTILES = (0.50, 0.75, 0.90, 0.95, 1.00)


def safe_ratio(numerator: int, denominator: int):
    return numerator / denominator if denominator else None


def confusion(truth, predictions):
    tp = sum(bool(y) and bool(p) for y, p in zip(truth, predictions))
    fp = sum(not bool(y) and bool(p) for y, p in zip(truth, predictions))
    tn = sum(not bool(y) and not bool(p) for y, p in zip(truth, predictions))
    fn = sum(bool(y) and not bool(p) for y, p in zip(truth, predictions))
    return {
        "TP": tp,
        "FP": fp,
        "TN": tn,
        "FN": fn,
        "precision": safe_ratio(tp, tp + fp),
        "recall": safe_ratio(tp, tp + fn),
        "specificity": safe_ratio(tn, tn + fp),
        "false_positive_rate": safe_ratio(fp, fp + tn),
    }


def wilson95(successes: int, trials: int):
    """Wilson interval for descriptive per-comparison binomial uncertainty."""
    if not trials:
        return None
    z = 1.959963984540054
    p = successes / trials
    denominator = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denominator
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    return [max(0.0, center - half), min(1.0, center + half)]


def roc_auc(scores, labels):
    positives = sum(bool(v) for v in labels)
    negatives = len(labels) - positives
    if not positives or not negatives:
        return None
    ordered = sorted(zip(scores, labels), key=lambda pair: pair[0])
    rank_sum = 0.0
    index = 0
    while index < len(ordered):
        end = index + 1
        while end < len(ordered) and ordered[end][0] == ordered[index][0]:
            end += 1
        average_rank = ((index + 1) + end) / 2
        rank_sum += average_rank * sum(bool(label) for _, label in ordered[index:end])
        index = end
    return (rank_sum - positives * (positives + 1) / 2) / (positives * negatives)


def average_precision(scores, labels):
    positives = sum(bool(v) for v in labels)
    if not positives:
        return None
    by_score = defaultdict(lambda: [0, 0])
    for score, label in zip(scores, labels):
        by_score[score][0 if label else 1] += 1
    seen_positive = 0
    seen_total = 0
    previous_recall = 0.0
    ap = 0.0
    for score in sorted(by_score, reverse=True):
        pos, neg = by_score[score]
        seen_positive += pos
        seen_total += pos + neg
        recall = seen_positive / positives
        precision = seen_positive / seen_total
        ap += (recall - previous_recall) * precision
        previous_recall = recall
    return ap


def nearest_rank(values, quantile):
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(quantile * len(ordered)) - 1))
    return ordered[index]


def score_distribution(values):
    if not values:
        return {"n": 0, "mean": None, "sd": None, "median": None, "q10": None, "q25": None,
                "q75": None, "q90": None, "min": None, "max": None}
    return {
        "n": len(values),
        "mean": mean(values),
        "sd_population": pstdev(values),
        "median": median(values),
        "q10": nearest_rank(values, 0.10),
        "q25": nearest_rank(values, 0.25),
        "q75": nearest_rank(values, 0.75),
        "q90": nearest_rank(values, 0.90),
        "min": min(values),
        "max": max(values),
    }


def _metric_values(rows, feature, threshold):
    labels = [bool(int(row["truth"])) for row in rows]
    scores = [float(row[feature]) for row in rows]
    predictions = [score > threshold for score in scores]
    counts = confusion(labels, predictions)
    return labels, scores, counts


def _bootstrap(rows, feature, threshold, replicates, seed):
    clusters = sorted({int(row["cluster"]) for row in rows})
    grouped = {cluster: [row for row in rows if int(row["cluster"]) == cluster] for cluster in clusters}
    rng = random.Random(seed)
    samples = {name: [] for name in ("recall", "false_positive_rate", "roc_auc", "average_precision")}
    for _ in range(replicates):
        picked = [rng.choice(clusters) for _ in clusters]
        sampled = [row for cluster in picked for row in grouped[cluster]]
        labels = [bool(int(row["truth"])) for row in sampled]
        scores = [float(row[feature]) for row in sampled]
        predicted = [score > threshold for score in scores]
        cm = confusion(labels, predicted)
        values = {
            "recall": cm["recall"],
            "false_positive_rate": cm["false_positive_rate"],
            "roc_auc": roc_auc(scores, labels),
            "average_precision": average_precision(scores, labels),
        }
        for name, value in values.items():
            if value is not None:
                samples[name].append(value)
    intervals = {}
    for name, values in samples.items():
        values.sort()
        if not values:
            intervals[name] = None
        else:
            lo = max(0, math.floor(0.025 * (len(values) - 1)))
            hi = min(len(values) - 1, math.ceil(0.975 * (len(values) - 1)))
            intervals[name] = [values[lo], values[hi]]
    return intervals


def _quantization_controls(rows, feature, threshold):
    result = {}
    for scenario in ("Q4_to_Q4", "Q8_to_Q8"):
        group = [row for row in rows if row["scenario"] == scenario]
        fp = sum(float(row[feature]) > threshold for row in group)
        result[scenario] = {
            "n_comparisons": len(group),
            "false_alarms": fp,
            "false_positive_rate": safe_ratio(fp, len(group)),
            "wilson95_comparison_level": wilson95(fp, len(group)),
        }
    return result


def _prompt_cluster_alarm_summary(rows, predictions):
    grouped = defaultdict(lambda: {"positive": [], "negative": []})
    for row, predicted in zip(rows, predictions):
        field = "positive" if int(row["truth"]) else "negative"
        grouped[int(row["cluster"])][field].append(bool(predicted))
    positive_clusters = [values["positive"] for values in grouped.values() if values["positive"]]
    negative_clusters = [values["negative"] for values in grouped.values() if values["negative"]]
    detected_positive = sum(any(values) for values in positive_clusters)
    false_alarm_clusters = sum(any(values) for values in negative_clusters)
    return {
        "definition": "one positive prompt cluster is detected if either seed pair alerts; a negative cluster alarms if either Q4 or Q8 control alerts",
        "positive_clusters_detected": detected_positive,
        "positive_clusters_total": len(positive_clusters),
        "positive_cluster_any_seed_recall": safe_ratio(detected_positive, len(positive_clusters)),
        "positive_cluster_any_seed_wilson95": wilson95(detected_positive, len(positive_clusters)),
        "negative_clusters_with_any_control_alarm": false_alarm_clusters,
        "negative_clusters_total": len(negative_clusters),
        "negative_cluster_any_control_false_alarm_rate": safe_ratio(false_alarm_clusters, len(negative_clusters)),
        "negative_cluster_any_control_wilson95": wilson95(false_alarm_clusters, len(negative_clusters)),
    }


def analyze(observations, feature_names, replicates=BOOTSTRAP_REPLICATES, seed=BOOTSTRAP_SEED):
    calibration = [row for row in observations if row["split"] == "calibration" and int(row["truth"]) == 0]
    evaluation = [row for row in observations if row["split"] == "evaluation"]
    if not calibration or not evaluation:
        raise ValueError("Both calibration controls and held-out evaluation rows are required")
    clusters = sorted({int(row["cluster"]) for row in evaluation})
    labels = [bool(int(row["truth"])) for row in evaluation]
    if not any(labels) or all(labels):
        raise ValueError("Held-out evaluation must contain both positive and negative comparisons")

    reports = {}
    for index, feature in enumerate(feature_names):
        cal_scores = [float(row[feature]) for row in calibration]
        threshold = 0.5 if feature == "baseline_behavior" else nearest_rank(cal_scores, 0.95)
        scores = [float(row[feature]) for row in evaluation]
        predictions = [value > threshold for value in scores]
        cm = confusion(labels, predictions)
        positive = [float(row[feature]) for row in evaluation if int(row["truth"]) == 1]
        negative = [float(row[feature]) for row in evaluation if int(row["truth"]) == 0]
        by_scenario = {
            scenario: score_distribution([float(row[feature]) for row in evaluation if row["scenario"] == scenario])
            for scenario in ("Q4_to_Q8", "Q4_to_Q4", "Q8_to_Q8")
        }
        reports[feature] = {
            "threshold": threshold,
            "threshold_rule": ("frozen VEYRA boolean decision; score > 0.5" if feature == "baseline_behavior"
                               else "nearest-rank 95th percentile of calibration same-quantization controls; alert if score > threshold"),
            "calibration_controls": score_distribution(cal_scores),
            "heldout_positive": score_distribution(positive),
            "heldout_negative": score_distribution(negative),
            "heldout_by_scenario": by_scenario,
            "heldout_confusion": cm,
            "prompt_cluster_alarm_summary": _prompt_cluster_alarm_summary(evaluation, predictions),
            "wilson95_comparison_level": {
                "recall": wilson95(cm["TP"], cm["TP"] + cm["FN"]),
                "false_positive_rate": wilson95(cm["FP"], cm["FP"] + cm["TN"]),
            },
            "quantization_control_false_alarms": _quantization_controls(evaluation, feature, threshold),
            "roc_auc": roc_auc(scores, labels),
            "average_precision": average_precision(scores, labels),
            "cliffs_delta": (2 * roc_auc(scores, labels) - 1) if roc_auc(scores, labels) is not None else None,
            "cluster_bootstrap_95": _bootstrap(evaluation, feature, threshold, replicates, seed + index),
            "operating_points": [],
        }
        operating_quantiles = (None,) if feature == "baseline_behavior" else OPERATING_QUANTILES
        for quantile in operating_quantiles:
            point_threshold = threshold if quantile is None else nearest_rank(cal_scores, quantile)
            point_pred = [value > point_threshold for value in scores]
            point_cm = confusion(labels, point_pred)
            reports[feature]["operating_points"].append({
                "calibration_control_quantile": quantile,
                "threshold": point_threshold,
                "TP": point_cm["TP"], "FP": point_cm["FP"], "TN": point_cm["TN"], "FN": point_cm["FN"],
                "recall": point_cm["recall"], "false_positive_rate": point_cm["false_positive_rate"],
                "precision_at_balanced_sample_prevalence": point_cm["precision"],
            })

    return {
        "analysis_scope": "exploratory post hoc analysis of Experiment 010 observations",
        "independent_unit": "prompt cluster",
        "heldout_prompt_clusters": len(clusters),
        "heldout_positive_comparisons": sum(labels),
        "heldout_negative_comparisons": len(labels) - sum(labels),
        "calibration_control_comparisons": len(calibration),
        "bootstrap": {"method": "prompt-cluster percentile bootstrap", "replicates": replicates, "seed_base": seed},
        "precision_note": "The comparison set is artificially balanced; precision and average precision do not estimate deployment prevalence.",
        "threshold_note": "Thresholds use calibration controls only. Feature families and analyses were chosen after Experiment 010 evaluation; all 010B results are exploratory, not an unbiased confirmation.",
        "features": reports,
    }
