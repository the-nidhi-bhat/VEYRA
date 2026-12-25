"""Latency baseline calibration and degradation detection.

The default threshold calibration is demo-calibrated from synthetic normal
observations and is not validated for or generalizable to real APIs.
"""
import json
import math
from pathlib import Path
import statistics

DEFAULT_LATENCY_CONFIG = {
    "min_baseline_samples": 3,
    "min_threshold_sec": 0.5,
    "median_multiplier": 3.0,
    "mad_multiplier": 6.0,
    "persistence_window": 3,
    "persistence_min_breaches": 2,
}

BASELINE_NOTE = (
    "Demo-calibrated threshold from synthetic normal observations; "
    "NOT validated for or generalizable to real APIs."
)


def _non_negative_number(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a finite non-negative number." % name)
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError("%s must be a finite non-negative number." % name)
    return number


def build_baseline(normal_latencies, config=None) -> dict:
    merged_config = dict(DEFAULT_LATENCY_CONFIG)
    if config:
        merged_config.update(config)

    if isinstance(normal_latencies, (str, bytes)) or not hasattr(normal_latencies, "__iter__"):
        raise ValueError("normal_latencies must be an iterable of numeric latency values in seconds.")
    samples = [
        _non_negative_number(value, "latency sample")
        for value in normal_latencies
    ]

    min_samples = int(merged_config["min_baseline_samples"])
    if min_samples < 1:
        raise ValueError("min_baseline_samples must be at least 1.")
    if len(samples) < min_samples:
        raise ValueError(
            "At least %d normal latency samples are required; got %d." % (min_samples, len(samples))
        )

    median_sec = float(statistics.median(samples))
    mad_sec = float(statistics.median([abs(sample - median_sec) for sample in samples]))

    min_threshold_sec = _non_negative_number(merged_config["min_threshold_sec"], "min_threshold_sec")
    median_multiplier = _non_negative_number(merged_config["median_multiplier"], "median_multiplier")
    mad_multiplier = _non_negative_number(merged_config["mad_multiplier"], "mad_multiplier")

    absolute_threshold = merged_config.get("absolute_threshold_sec")
    if absolute_threshold is not None:
        threshold_sec = _non_negative_number(absolute_threshold, "absolute_threshold_sec")
    else:
        threshold_sec = max(
            min_threshold_sec,
            median_sec * median_multiplier,
            median_sec + mad_multiplier * mad_sec,
        )

    return {
        "sample_count": len(samples),
        "samples_sec": samples,
        "median_sec": median_sec,
        "mad_sec": mad_sec,
        "threshold_sec": float(threshold_sec),
        "config": merged_config,
        "note": BASELINE_NOTE,
    }


def save_baseline(baseline, path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(baseline, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target


def load_baseline(path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Latency baseline file must contain a JSON object.")
    return data


class LatencyMonitor:
    RULE_ID = "LATENCY_DEGRADATION"

    def __init__(self, baseline=None, config=None):
        self.baseline = baseline
        self._explicit_config = dict(config) if config else {}

        effective_config = dict(DEFAULT_LATENCY_CONFIG)
        if isinstance(baseline, dict) and isinstance(baseline.get("config"), dict):
            effective_config.update(baseline["config"])
        effective_config.update(self._explicit_config)
        self.config = effective_config

        self._persistence_window = int(effective_config["persistence_window"])
        self._persistence_min_breaches = int(effective_config["persistence_min_breaches"])
        if self._persistence_window < 1:
            raise ValueError("persistence_window must be at least 1.")
        if self._persistence_min_breaches < 1:
            raise ValueError("persistence_min_breaches must be at least 1.")

        self._threshold_sec = None
        self._baseline_median_sec = None
        self._baseline_mad_sec = None
        if baseline is not None:
            if not isinstance(baseline, dict) or baseline.get("threshold_sec") is None:
                raise ValueError("Latency baseline must be a dict containing 'threshold_sec'.")
            threshold_sec = _non_negative_number(baseline["threshold_sec"], "baseline threshold_sec")
            if (
                "absolute_threshold_sec" in self._explicit_config
                and self._explicit_config["absolute_threshold_sec"] is not None
            ):
                threshold_sec = _non_negative_number(
                    self._explicit_config["absolute_threshold_sec"], "absolute_threshold_sec"
                )
            self._threshold_sec = float(threshold_sec)
            if baseline.get("median_sec") is not None:
                self._baseline_median_sec = _non_negative_number(
                    baseline["median_sec"], "baseline median_sec"
                )
            if baseline.get("mad_sec") is not None:
                self._baseline_mad_sec = _non_negative_number(baseline["mad_sec"], "baseline mad_sec")

    @staticmethod
    def _fmt(value) -> str:
        if value is None:
            return "n/a"
        return "%.4fs" % float(value)

    def evaluate(self, latency_sec, prior_breaches=None) -> dict:
        latency = _non_negative_number(latency_sec, "latency_sec")
        if self.baseline is None:
            return {
                "evaluated": False,
                "latency_sec": latency,
                "threshold_sec": None,
                "baseline_median_sec": None,
                "baseline_mad_sec": None,
                "breach": False,
                "persistent": False,
                "recent_breach_count": 0,
                "persistence_window": self._persistence_window,
                "persistence_min_breaches": self._persistence_min_breaches,
                "rule_id": None,
                "explanation": "Latency baseline not calibrated; latency not evaluated.",
            }

        threshold = self._threshold_sec
        breach = bool(latency > threshold)
        prior = [bool(value) for value in (prior_breaches or [])]
        combined = prior + [breach]
        recent_window = combined[-self._persistence_window:]
        recent_breach_count = sum(1 for value in recent_window if value)
        persistent = bool(breach and recent_breach_count >= self._persistence_min_breaches)
        rule_id = self.RULE_ID if breach else None

        median_text = self._fmt(self._baseline_median_sec)
        mad_text = self._fmt(self._baseline_mad_sec)
        if not breach:
            explanation = (
                "Observed latency %s is at or below calibrated threshold %s "
                "(baseline median %s, MAD %s); no latency degradation (persistent: false)."
                % (self._fmt(latency), self._fmt(threshold), median_text, mad_text)
            )
        elif persistent:
            explanation = (
                "%s (persistent): observed latency %s exceeds calibrated threshold %s "
                "(baseline median %s, MAD %s); persistent degradation because %d of the last %d "
                "monitored observations breached (requires >= %d)."
                % (
                    self.RULE_ID,
                    self._fmt(latency),
                    self._fmt(threshold),
                    median_text,
                    mad_text,
                    recent_breach_count,
                    self._persistence_window,
                    self._persistence_min_breaches,
                )
            )
        else:
            explanation = (
                "%s: observed latency %s exceeds calibrated threshold %s "
                "(baseline median %s, MAD %s); not persistent (%d breach(es) in the last %d "
                "monitored observation(s), requires >= %d)."
                % (
                    self.RULE_ID,
                    self._fmt(latency),
                    self._fmt(threshold),
                    median_text,
                    mad_text,
                    recent_breach_count,
                    self._persistence_window,
                    self._persistence_min_breaches,
                )
            )

        return {
            "evaluated": True,
            "latency_sec": float(latency),
            "threshold_sec": float(threshold),
            "baseline_median_sec": self._baseline_median_sec,
            "baseline_mad_sec": self._baseline_mad_sec,
            "breach": breach,
            "persistent": persistent,
            "recent_breach_count": int(recent_breach_count),
            "persistence_window": int(self._persistence_window),
            "persistence_min_breaches": int(self._persistence_min_breaches),
            "rule_id": rule_id,
            "explanation": explanation,
        }
