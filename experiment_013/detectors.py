"""Frozen Experiment 013 matched telemetry rules, isolated from production."""

from __future__ import annotations

import statistics
from collections import defaultdict

from experiment_011.monitoring import Observation
from experiment_011.quality_suite import TASK_BY_ID, score


DETECTOR_VERSION = "013.1-matched-task-concurrency-4mad"
SIGNALS = (
    "model_change",
    "latency_shift",
    "intermittent_slowdown",
    "throughput_reduction",
    "rate_limit",
    "timeout",
    "quality_degradation",
    "probe_coverage_incomplete",
)


def _key(item):
    return f"{item.task_id}|{item.concurrency}"


def _profile(values, *, minimum_radius=0.0, lower_floor=0.0):
    if not values:
        raise ValueError("cannot calibrate an empty stratum")
    median = statistics.median(values)
    mad = statistics.median(abs(value - median) for value in values)
    radius = max(4.0 * 1.4826 * mad, minimum_radius)
    return {
        "sample_count": len(values),
        "median": median,
        "mad": mad,
        "scaled_mad": 1.4826 * mad,
        "upper": median + radius,
        "lower": max(lower_floor, median - radius),
        "radius": radius,
    }


def _percentile(values, fraction):
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


class MatchedTelemetryDetector:
    """Task/concurrency matched rules with explicit telemetry coverage states."""

    version = DETECTOR_VERSION

    def __init__(self, profiles):
        self.profiles = profiles

    @classmethod
    def calibrate(cls, normal_sessions, minimum_per_stratum=20):
        if not normal_sessions:
            raise ValueError("normal calibration sessions are required")
        ttfb = defaultdict(list)
        throughput = defaultdict(list)
        for session in normal_sessions:
            if not session or any(not isinstance(item, Observation) for item in session):
                raise ValueError("calibration sessions contain invalid observations")
            for item in session:
                group = _key(item)
                if item.status_code == 200 and item.first_token_latency_sec is not None:
                    ttfb[group].append(float(item.first_token_latency_sec))
                rate = item.throughput_tps
                if item.status_code == 200 and item.task_id in TASK_BY_ID and rate is not None:
                    throughput[group].append(float(rate))
        groups = sorted(ttfb)
        task_ids = {item.task_id for session in normal_sessions for item in session}
        concurrency_levels = {item.concurrency for session in normal_sessions for item in session}
        expected_groups = sorted(f"{task_id}|{concurrency}" for task_id in task_ids for concurrency in concurrency_levels)
        if groups != expected_groups:
            raise ValueError("calibration does not cover every task/concurrency stratum")
        if any(len(ttfb[group]) < minimum_per_stratum for group in groups):
            raise ValueError("insufficient TTFB calibration observations in a stratum")
        if any(len(throughput.get(group, ())) < minimum_per_stratum for group in groups if group.split("|")[0] in TASK_BY_ID):
            raise ValueError("insufficient throughput calibration observations in a stratum")
        return cls({
            "calibration_session_count": len(normal_sessions),
            "ttfb": {group: _profile(values, minimum_radius=0.03) for group, values in sorted(ttfb.items())},
            "throughput": {group: {**_profile(values), "lower": _percentile(values, 0.10),
                                   "lower_method": "matched calibration 10th percentile"}
                           for group, values in sorted(throughput.items())},
            "rule": "four scaled MADs; TTFB radius floor 0.03 seconds; matched task and concurrency",
        })

    def evaluate(self, observations):
        if not isinstance(observations, (list, tuple)) or not observations or any(
                not isinstance(item, Observation) for item in observations):
            return self._invalid("invalid or empty observation payload")
        config_ids = {item.config_id for item in observations}
        if len(config_ids) != 1:
            return self._invalid("configuration is missing or mixed")

        ttfb_events = []
        ttfb_valid = 0
        throughput_events = []
        throughput_valid = 0
        quality_failures = []
        missing_probes = []
        metadata_mismatches = []
        rate_indexes = []
        timeout_indexes = []

        for index, item in enumerate(observations, 1):
            if ((item.observed_model and item.observed_model != item.declared_model) or
                    (item.observed_version and item.observed_version != item.declared_version)):
                metadata_mismatches.append(index)
            if item.status_code == 429 or item.error_kind == "rate_limit":
                rate_indexes.append(index)
            if item.error_kind == "timeout":
                timeout_indexes.append(index)

            group = _key(item)
            t_profile = self.profiles["ttfb"].get(group)
            if item.status_code == 200 and item.first_token_latency_sec is not None and t_profile:
                ttfb_valid += 1
                if item.first_token_latency_sec > t_profile["upper"]:
                    ttfb_events.append(index)

            if item.task_id in TASK_BY_ID:
                if item.response_text is None or not item.response_text.strip():
                    missing_probes.append(index)
                else:
                    result = score(item.task_id, item.response_text)
                    if result.get("correctness") is False or result.get("format_compliance") is False or result.get("status") == "refusal":
                        quality_failures.append(index)
                rate_profile = self.profiles["throughput"].get(group)
                rate = item.throughput_tps
                if item.status_code == 200 and rate is not None and rate_profile:
                    throughput_valid += 1
                    if rate < rate_profile["lower"]:
                        throughput_events.append(index)

        # Eight total observations are required by this protocol.
        is_eight = len(observations) == 8
        latency_covered = is_eight and ttfb_valid >= 6
        throughput_covered = is_eight and throughput_valid >= 5
        latency_shift = latency_covered and len(ttfb_events) >= 4
        intermittent = latency_covered and len(ttfb_events) >= 2 and not latency_shift
        throughput_reduction = throughput_covered and len(throughput_events) >= 4
        predictions = {
            "model_change": bool(metadata_mismatches),
            "latency_shift": bool(latency_shift),
            "intermittent_slowdown": bool(intermittent),
            "throughput_reduction": bool(throughput_reduction),
            "rate_limit": bool(rate_indexes),
            "timeout": bool(timeout_indexes),
            "quality_degradation": bool(quality_failures),
            "probe_coverage_incomplete": bool(missing_probes),
        }
        delay = {
            "model_change": metadata_mismatches[0] if metadata_mismatches else None,
            "latency_shift": ttfb_events[3] if latency_shift else None,
            "intermittent_slowdown": ttfb_events[1] if intermittent else None,
            "throughput_reduction": throughput_events[3] if throughput_reduction else None,
            "rate_limit": rate_indexes[0] if rate_indexes else None,
            "timeout": timeout_indexes[0] if timeout_indexes else None,
            "quality_degradation": quality_failures[0] if quality_failures else None,
            "probe_coverage_incomplete": missing_probes[0] if missing_probes else None,
        }
        statuses = {
            key: ("evidence detected" if value else "no signal detected")
            for key, value in predictions.items()
        }
        if not latency_covered:
            statuses["latency_shift"] = statuses["intermittent_slowdown"] = "inconclusive: insufficient TTFB coverage"
        if not throughput_covered:
            statuses["throughput_reduction"] = "inconclusive: insufficient throughput coverage"
        if predictions["probe_coverage_incomplete"]:
            statuses["probe_coverage_incomplete"] = "inconclusive: one or more reference probes lack a response"
        explanations = {
            "model_change": "provider-reported metadata discrepancy; not independent model identity proof",
            "latency_shift": "matched task/concurrency TTFB outlier count reached the frozen session rule",
            "intermittent_slowdown": "matched request-level TTFB outlier count reached the frozen session rule",
            "throughput_reduction": "token-normalized generation throughput fell below matched calibration bounds",
            "rate_limit": "an explicit provider rate-limit status or error was observed",
            "timeout": "an explicit request timeout was observed",
            "quality_degradation": "a local known-answer reference check failed",
            "probe_coverage_incomplete": "missing probe output limits the quality conclusion; intent cannot be inferred",
        }
        return {
            "evaluated": True,
            "detector_version": self.version,
            "calibration_session_count": self.profiles["calibration_session_count"],
            "prompt_suite": observations[0].load_context.get("prompt_suite"),
            "concurrency": observations[0].concurrency,
            "request_count": len(observations),
            "coverage": {"ttfb_valid": ttfb_valid, "throughput_valid": throughput_valid,
                         "latency_rule_satisfied": latency_covered, "throughput_rule_satisfied": throughput_covered},
            "event_counts": {"ttfb_outliers": len(ttfb_events), "throughput_outliers": len(throughput_events),
                             "quality_failures": len(quality_failures), "missing_probes": len(missing_probes)},
            "predictions": predictions,
            "statuses": statuses,
            "explanations": explanations,
            "detection_delay_requests": delay,
        }

    @staticmethod
    def _invalid(reason):
        return {
            "evaluated": False,
            "detector_version": DETECTOR_VERSION,
            "reason": reason,
            "predictions": {key: False for key in SIGNALS},
            "statuses": {key: "inconclusive: invalid observations" for key in SIGNALS},
            "detection_delay_requests": {key: None for key in SIGNALS},
        }


def fixed_threshold_predictions(observations):
    """Simple, preregistered comparison rules; no fitted values."""
    valid = [item for item in observations if item.status_code == 200]
    total_over_one = [index for index, item in enumerate(observations, 1)
                      if item.status_code == 200 and item.total_latency_sec is not None and item.total_latency_sec > 1.0]
    total_values = [item.total_latency_sec for item in valid if item.total_latency_sec is not None]
    ttfb_over_half = [index for index, item in enumerate(observations, 1)
                      if item.status_code == 200 and item.first_token_latency_sec is not None and item.first_token_latency_sec > 0.5]
    throughputs = [item.throughput_tps for item in valid if item.throughput_tps is not None and item.task_id in TASK_BY_ID]
    quality_bad = []
    missing = []
    rate_indexes = []
    timeout_indexes = []
    metadata_indexes = []
    for index, item in enumerate(observations, 1):
        if ((item.observed_model and item.observed_model != item.declared_model) or
                (item.observed_version and item.observed_version != item.declared_version)):
            metadata_indexes.append(index)
        if item.status_code == 429 or item.error_kind == "rate_limit":
            rate_indexes.append(index)
        if item.error_kind == "timeout":
            timeout_indexes.append(index)
        if item.task_id not in TASK_BY_ID:
            continue
        if item.response_text is None or not item.response_text.strip():
            missing.append(index)
        else:
            result = score(item.task_id, item.response_text)
            if result.get("correctness") is False or result.get("format_compliance") is False or result.get("status") == "refusal":
                quality_bad.append(index)
    return {
        "fixed_1s_latency": bool(total_values) and statistics.median(total_values) > 1.0,
        "two_over_1s": len(total_over_one) >= 2,
        "fixed_0_5s_ttfb": len(ttfb_over_half) >= 4,
        "fixed_20_tps": bool(throughputs) and statistics.median(throughputs) < 20.0,
        "metadata_mismatch": bool(metadata_indexes),
        "any_rate_limit": any(item.status_code == 429 or item.error_kind == "rate_limit" for item in observations),
        "any_timeout": any(item.error_kind == "timeout" for item in observations),
        "known_answer_failure": bool(quality_bad),
        "missing_probe_coverage": bool(missing),
        "fixed_threshold_delay": {
            "fixed_1s_latency": len(observations) if total_values and statistics.median(total_values) > 1.0 else None,
            "two_over_1s": total_over_one[1] if len(total_over_one) >= 2 else None,
            "fixed_0_5s_ttfb": ttfb_over_half[3] if len(ttfb_over_half) >= 4 else None,
            "fixed_20_tps": len(observations) if throughputs and statistics.median(throughputs) < 20.0 else None,
            "metadata_mismatch": metadata_indexes[0] if metadata_indexes else None,
            "any_rate_limit": rate_indexes[0] if rate_indexes else None,
            "any_timeout": timeout_indexes[0] if timeout_indexes else None,
            "known_answer_failure": quality_bad[0] if quality_bad else None,
            "missing_probe_coverage": missing[0] if missing else None,
        },
        "successful_request_count": len(valid),
    }
