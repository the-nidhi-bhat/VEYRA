"""Experiment 011 structured observation, reference, and session monitoring."""

from __future__ import annotations

import hashlib
import json
import math
import statistics
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from alert_engine import AlertEngine
from fingerprinting import BehavioralFingerprinter
from experiment_011.quality_suite import TASK_BY_ID, score, summarize


MONITORING_VERSION = "011.1"
DETECTOR_VERSIONS = {
    "behavior": "VEYRA-frozen-1",
    "latency_session": "median-mad-6-1",
    "quality": "local-reference-v1",
    "model_change": "metadata-plus-reference-v1",
}


def _number_or_none(value, field_name):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be a number or None")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field_name} must be finite and non-negative")
    return number


@dataclass(frozen=True)
class Observation:
    """One client-visible provider response; deliberately has no truth/attack label."""

    event_id: str
    session_id: str
    timestamp_utc: str
    provider: str
    declared_model: str
    declared_version: str
    config_id: str
    task_id: str
    prompt: str
    response_text: str | None
    observed_model: str | None
    observed_version: str | None
    first_token_latency_sec: float | None
    total_latency_sec: float | None
    generation_duration_sec: float | None
    output_tokens: int | None
    token_count_source: str | None
    status_code: int | None
    error_kind: str | None
    concurrency: int | None = 1
    load_context: dict = field(default_factory=dict)
    source: str = "simulated"

    def __post_init__(self):
        for name in ("first_token_latency_sec", "total_latency_sec", "generation_duration_sec"):
            _number_or_none(getattr(self, name), name)
        if self.output_tokens is not None and (isinstance(self.output_tokens, bool) or
                                               not isinstance(self.output_tokens, int) or self.output_tokens < 0):
            raise ValueError("output_tokens must be a non-negative integer or None")
        if self.concurrency is not None and (isinstance(self.concurrency, bool) or
                                             not isinstance(self.concurrency, int) or self.concurrency < 1):
            raise ValueError("concurrency must be a positive integer or None")

    @property
    def throughput_tps(self):
        if not self.output_tokens or not self.generation_duration_sec:
            return None
        return self.output_tokens / self.generation_duration_sec

    def public_dict(self):
        """Safe event representation; excludes prompt and response text."""
        data = asdict(self)
        data.pop("prompt", None)
        data.pop("response_text", None)
        data["throughput_tps"] = self.throughput_tps
        return data


def _median_or_none(values):
    return statistics.median(values) if values else None


def _robust_limits(values, scale=6.0):
    if not values:
        return None
    median_value = statistics.median(values)
    mad = statistics.median([abs(value - median_value) for value in values])
    radius = scale * 1.4826 * mad
    epsilon = max(1e-9, abs(median_value) * 1e-9)
    return {
        "sample_count": len(values),
        "median": median_value,
        "mad": mad,
        "scaled_mad_radius": radius,
        "lower_limit": max(0.0, median_value - max(radius, epsilon)),
        "upper_limit": median_value + max(radius, epsilon),
        "method": "median +/- 6 * 1.4826 * MAD; epsilon avoids zero-width limits",
    }


def _session_values(observations):
    good = [item for item in observations if item.status_code == 200 and item.error_kind is None]
    totals = [item.total_latency_sec for item in good if item.total_latency_sec is not None]
    ttfb = [item.first_token_latency_sec for item in good if item.first_token_latency_sec is not None]
    throughput_tokens = sum(item.output_tokens or 0 for item in good if item.generation_duration_sec is not None)
    generation_seconds = sum(item.generation_duration_sec or 0.0 for item in good)
    throughput = throughput_tokens / generation_seconds if generation_seconds > 0 else None
    return {
        "total_latency_median_sec": _median_or_none(totals),
        "ttfb_median_sec": _median_or_none(ttfb),
        "throughput_tps": throughput,
        "request_latency_values": totals,
        "successful_request_count": len(good),
    }


class SessionTelemetryMonitor:
    """Calibrated session-level latency, throughput, rate-limit and timeout checks."""

    VERSION = DETECTOR_VERSIONS["latency_session"]

    def __init__(self, baseline):
        self.baseline = baseline

    @classmethod
    def calibrate(cls, normal_sessions, minimum_sessions=20, scale=6.0):
        if len(normal_sessions) < minimum_sessions:
            raise ValueError(f"At least {minimum_sessions} independent calibration sessions are required")
        if any(not session for session in normal_sessions):
            raise ValueError("Calibration sessions must contain observations")
        if isinstance(scale, bool) or not isinstance(scale, (int, float)) or not math.isfinite(scale) or scale <= 0:
            raise ValueError("Robust-limit scale must be a positive finite number")
        config_ids = {item.config_id for session in normal_sessions for item in session}
        if len(config_ids) != 1:
            raise ValueError("Calibration must use one matching provider/model/configuration group")
        session_values = [_session_values(session) for session in normal_sessions]
        total = [item["total_latency_median_sec"] for item in session_values if item["total_latency_median_sec"] is not None]
        ttfb = [item["ttfb_median_sec"] for item in session_values if item["ttfb_median_sec"] is not None]
        tps = [item["throughput_tps"] for item in session_values if item["throughput_tps"] is not None]
        request_latency = [value for item in session_values for value in item["request_latency_values"]]
        return cls({
            "calibration_session_count": len(normal_sessions),
            "config_id": next(iter(config_ids)),
            "session_total_latency": _robust_limits(total, scale=scale),
            "session_ttfb": _robust_limits(ttfb, scale=scale),
            "session_throughput": _robust_limits(tps, scale=scale),
            "request_total_latency": _robust_limits(request_latency, scale=scale),
            "robust_scale": float(scale),
            "policy": "Session medians and aggregate output tokens / generation seconds; robust limits fixed from independent normal sessions.",
        })

    def evaluate_session(self, observations):
        config_ids = {item.config_id for item in observations}
        if config_ids and config_ids != {self.baseline["config_id"]}:
            return {
                "evaluated": False, "reason": "configuration does not match calibration",
                "config_ids": sorted(config_ids), "baseline_config_id": self.baseline["config_id"],
                "alerts": {},
            }
        values = _session_values(observations)
        total_profile = self.baseline["session_total_latency"]
        ttfb_profile = self.baseline["session_ttfb"]
        tps_profile = self.baseline["session_throughput"]
        request_profile = self.baseline["request_total_latency"]
        total_shift = bool(values["total_latency_median_sec"] is not None and
                           values["total_latency_median_sec"] > total_profile["upper_limit"])
        ttfb_shift = bool(values["ttfb_median_sec"] is not None and
                          values["ttfb_median_sec"] > ttfb_profile["upper_limit"])
        tps_drop = bool(values["throughput_tps"] is not None and
                        values["throughput_tps"] < tps_profile["lower_limit"])
        slow_indexes = [index + 1 for index, item in enumerate(observations)
                        if item.total_latency_sec is not None and item.status_code == 200
                        and item.total_latency_sec > request_profile["upper_limit"]]
        intermittent = bool(len(slow_indexes) >= 2 and not total_shift and not ttfb_shift)
        rate_indexes = [index + 1 for index, item in enumerate(observations)
                        if item.status_code == 429 or item.error_kind == "rate_limit"]
        timeout_indexes = [index + 1 for index, item in enumerate(observations) if item.error_kind == "timeout"]
        error_indexes = [index + 1 for index, item in enumerate(observations)
                         if item.error_kind and item.error_kind not in ("timeout", "rate_limit")]
        return {
            "evaluated": True,
            "detector_version": self.VERSION,
            "calibration_session_count": self.baseline["calibration_session_count"],
            "config_id": self.baseline["config_id"],
            "request_count": len(observations),
            "successful_request_count": values["successful_request_count"],
            "missing_total_latency_count": sum(item.total_latency_sec is None for item in observations),
            "missing_ttfb_count": sum(item.first_token_latency_sec is None for item in observations),
            "missing_token_count": sum(item.output_tokens is None for item in observations),
            "median_total_latency_sec": values["total_latency_median_sec"],
            "total_latency_threshold_sec": total_profile["upper_limit"],
            "median_ttfb_sec": values["ttfb_median_sec"],
            "ttfb_threshold_sec": ttfb_profile["upper_limit"],
            "throughput_tps": values["throughput_tps"],
            "throughput_lower_limit_tps": tps_profile["lower_limit"],
            "slow_request_count": len(slow_indexes),
            "slow_request_indexes": slow_indexes,
            "rate_limit_count": len(rate_indexes),
            "rate_limit_indexes": rate_indexes,
            "timeout_count": len(timeout_indexes),
            "timeout_indexes": timeout_indexes,
            "other_failure_count": len(error_indexes),
            "alerts": {
                "latency_shift": total_shift or ttfb_shift,
                "intermittent_slowdown": intermittent,
                "throughput_reduction": tps_drop,
                "rate_limit": bool(rate_indexes),
                "timeout": bool(timeout_indexes),
                "provider_failure": bool(error_indexes),
            },
            "first_detection_index": {
                "latency_shift": len(observations) if total_shift or ttfb_shift else None,
                "intermittent_slowdown": slow_indexes[1] if intermittent else None,
                "throughput_reduction": len(observations) if tps_drop else None,
                "rate_limit": rate_indexes[0] if rate_indexes else None,
                "timeout": timeout_indexes[0] if timeout_indexes else None,
            },
        }


def build_behavior_reference(normal_sessions, minimum_sessions=20):
    fingerprinter = BehavioralFingerprinter()
    scores = []
    for session in normal_sessions:
        freeform = next((item for item in session if item.task_id == "freeform"), None)
        if freeform is None or not freeform.response_text:
            continue
        result = fingerprinter.evaluate_behavior(freeform.response_text, prompt=freeform.prompt)
        scores.append(float(result["anomaly_score"]))
    if len(scores) < minimum_sessions:
        raise ValueError("Insufficient free-form responses to calibrate behavior reference")
    profile = _robust_limits(scores)
    profile["calibration_session_count"] = len(scores)
    profile["source"] = "unchanged VEYRA BehavioralFingerprinter anomaly_score on free-form control responses"
    return {"freeform": profile}


class ModelChangeEvidenceMonitor:
    VERSION = DETECTOR_VERSIONS["model_change"]

    def __init__(self, minimum_reference_sessions=20):
        self.minimum_reference_sessions = minimum_reference_sessions
        self.fingerprinter = BehavioralFingerprinter()

    def evaluate_session(self, observations, behavior_reference):
        if not observations:
            return {"status": "insufficient evidence", "reason": "no observations", "detector_version": self.VERSION}
        declared_models = {item.declared_model for item in observations}
        declared_versions = {item.declared_version for item in observations}
        metadata_missing = [item.event_id for item in observations
                            if not item.observed_model or not item.observed_version]
        mismatches = [item for item in observations if
                      (item.observed_model and item.observed_model != item.declared_model) or
                      (item.observed_version and item.observed_version != item.declared_version)]
        freeform = next((item for item in observations if item.task_id == "freeform"), None)
        behavior_result = None
        deviation = None
        profile = behavior_reference.get("freeform") if isinstance(behavior_reference, dict) else None
        if freeform is not None and freeform.response_text:
            behavior_result = self.fingerprinter.evaluate_behavior(freeform.response_text, prompt=freeform.prompt)
            score_value = float(behavior_result["anomaly_score"])
            if isinstance(profile, dict):
                deviation = not (profile["lower_limit"] <= score_value <= profile["upper_limit"])
        calibrated = bool(profile and profile.get("calibration_session_count", 0) >= self.minimum_reference_sessions)
        if mismatches:
            status = "change evidence detected"
            reason = "provider-reported model or version metadata differs from the declared value"
            evidence_source = "provider-reported metadata discrepancy; not independent model attestation"
        elif len(declared_models) != 1 or len(declared_versions) != 1:
            status = "insufficient evidence"
            reason = "declared identity changed within the session"
            evidence_source = "inconsistent declaration"
        elif metadata_missing or not calibrated or freeform is None or not freeform.response_text:
            status = "insufficient evidence"
            reason = "identity metadata, response, or reference calibration is incomplete"
            evidence_source = "incomplete client-visible evidence"
        elif deviation or (behavior_result and behavior_result.get("is_anomaly")):
            status = "insufficient evidence"
            reason = "behavior differs from its reference, but behavior alone cannot identify a model change"
            evidence_source = "behavioral anomaly only"
        else:
            status = "no change evidence detected"
            reason = "reported identity matches and observed free-form behavior is within the calibrated reference"
            evidence_source = "provider-reported metadata plus a limited calibrated behavior check"
        return {
            "status": status,
            "reason": reason,
            "evidence_source": evidence_source,
            "detector_version": self.VERSION,
            "declared_provider": observations[0].provider,
            "declared_model": observations[0].declared_model,
            "declared_version": observations[0].declared_version,
            "observed_metadata_mismatch_count": len(mismatches),
            "observed_metadata_missing_count": len(metadata_missing),
            "first_mismatch_event_id": mismatches[0].event_id if mismatches else None,
            "reference_calibration_sessions": profile.get("calibration_session_count", 0) if profile else 0,
            "behavior_score": behavior_result.get("anomaly_score") if behavior_result else None,
            "behavior_anomaly": bool(behavior_result and behavior_result.get("is_anomaly")),
            "behavior_outside_reference": deviation,
            "identity_proof": False,
        }


class Experiment011Monitor:
    """Combines the existing behavior/alert rules with new session telemetry."""

    def __init__(self, latency_monitor, behavior_reference, alert_engine=None):
        self.latency_monitor = latency_monitor
        self.behavior_reference = behavior_reference
        self.model_change = ModelChangeEvidenceMonitor()
        self.fingerprinter = BehavioralFingerprinter()
        self.alert_engine = alert_engine or AlertEngine()

    def evaluate_session(self, observations, ledger=None):
        if not observations:
            raise ValueError("A session must contain at least one observation")
        quality_results = []
        for item in observations:
            if item.task_id in TASK_BY_ID:
                quality_results.append(score(item.task_id, item.response_text if item.status_code == 200 else None))
        quality_summary = summarize(quality_results)
        latency = self.latency_monitor.evaluate_session(observations)
        model_change = self.model_change.evaluate_session(observations, self.behavior_reference)
        freeform = next((item for item in observations if item.task_id == "freeform"), None)
        behavior = self.fingerprinter.evaluate_behavior(freeform.response_text, prompt=freeform.prompt) \
            if freeform and freeform.response_text else None

        scored = [item for item in quality_results if item.get("status") == "scored"]
        format_failures = sum(item.get("format_compliance") is False for item in quality_results)
        correctness_failures = sum(item.get("correctness") is False for item in quality_results)
        refusal_count = sum(item.get("status") == "refusal" for item in quality_results)
        quality_evaluated = bool(scored or format_failures or refusal_count)
        quality_failed = bool(correctness_failures or format_failures or refusal_count)
        quality_rules = []
        if correctness_failures:
            quality_rules.append("011_QUALITY_CORRECTNESS")
        if format_failures:
            quality_rules.append("011_QUALITY_FORMAT")
        if refusal_count:
            quality_rules.append("011_QUALITY_REFUSAL")
        quality_alert_input = {
            "evaluated": quality_evaluated,
            "passed": not quality_failed if quality_evaluated else None,
            "score": quality_summary["correctness_rate"],
            "probe_id": "experiment_011_known_answer_suite",
            "dimension": "known_answer_and_format",
            "checks": quality_summary,
            "rules_triggered": quality_rules,
            "explanation": "Scored with local exact/reference rules; missing responses and scoring failures are separate.",
            "method": "local_reference_v1",
        }
        latency_alert_input = {
            "evaluated": latency.get("evaluated", False),
            "latency_sec": latency.get("median_total_latency_sec"),
            "threshold_sec": latency.get("total_latency_threshold_sec"),
            "baseline_median_sec": self.latency_monitor.baseline["session_total_latency"]["median"],
            "baseline_mad_sec": self.latency_monitor.baseline["session_total_latency"]["mad"],
            "breach": bool(latency.get("alerts", {}).get("latency_shift") or latency.get("alerts", {}).get("intermittent_slowdown")),
            "persistent": bool(latency.get("alerts", {}).get("latency_shift")),
            "recent_breach_count": latency.get("slow_request_count", 0),
            "persistence_window": len(observations),
            "persistence_min_breaches": 2,
            "rule_id": "011_SESSION_LATENCY",
            "explanation": "Session-level robust limits derived from separate normal calibration sessions.",
        }
        provider_error = next(({"kind": item.error_kind, "status_code": item.status_code,
                                "message": "simulated provider request failed"}
                               for item in observations if item.error_kind), None)
        context = {
            "observation_id": observations[-1].session_id,
            "provider": observations[0].provider,
            "claimed_model": observations[0].declared_model,
            "source": observations[0].source,
            "timestamp_utc": observations[-1].timestamp_utc,
        }
        alerts = self.alert_engine.evaluate_observation(
            context,
            behavior_result=behavior,
            latency_result=latency_alert_input,
            quality_result=quality_alert_input,
            provider_error=provider_error,
        )
        alerts.extend(self._special_alerts(context, latency, model_change))
        alerts = self._deduplicate(alerts)
        detection_delay = self._detection_delays(observations, latency, model_change, quality_results, behavior, alerts)
        result = {
            "session_id": observations[0].session_id,
            "monitoring_version": MONITORING_VERSION,
            "detector_versions": dict(DETECTOR_VERSIONS),
            "request_count": len(observations),
            "model_change_evidence": model_change,
            "latency_telemetry": latency,
            "quality": {"counts": quality_summary, "task_results": quality_results},
            "behavior": behavior,
            "alerts": alerts,
            "detection_delay_requests": detection_delay,
            "failure_isolation": {"quality_scoring_failures": quality_summary["scoring_failures"],
                                  "missing_quality_responses": quality_summary["missing_responses"]},
        }
        if ledger is not None:
            result["ledger"] = self._append_evidence(ledger, observations, result)
        return result

    @staticmethod
    def _deduplicate(alerts):
        seen = set()
        out = []
        for alert in alerts:
            key = alert.get("alert_id") or (alert.get("category"), alert.get("rule_id"))
            if key not in seen:
                seen.add(key)
                out.append(alert)
        return out

    @staticmethod
    def _special_alerts(context, latency, model_change):
        alerts = []
        for key, category, rule, message in (
            ("throughput_reduction", "throughput_degradation", "011_THROUGHPUT_REDUCTION", "Output-token throughput fell below its matched calibration limit."),
            ("rate_limit", "rate_limit", "011_RATE_LIMIT", "Provider returned an explicit rate-limit response."),
            ("timeout", "timeout", "011_TIMEOUT", "One or more provider requests timed out."),
        ):
            if latency.get("alerts", {}).get(key):
                alerts.append({"alert_id": f"{context['observation_id']}:{rule}", "observation_id": context["observation_id"],
                               "category": category, "rule_id": rule, "severity": "warning", "message": message,
                               "evidence": latency, "observation_context": context,
                               "timestamp_utc": context.get("timestamp_utc")})
        if model_change.get("status") == "change evidence detected":
            alerts.append({"alert_id": f"{context['observation_id']}:011_MODEL_METADATA_CHANGE",
                           "observation_id": context["observation_id"], "category": "model_change_evidence",
                           "rule_id": "011_MODEL_METADATA_CHANGE", "severity": "warning",
                           "message": "Provider-reported identity metadata differs from the declared value; this is not model identity proof.",
                           "evidence": model_change, "observation_context": context,
                           "timestamp_utc": context.get("timestamp_utc")})
        return alerts

    @staticmethod
    def _detection_delays(observations, latency, model_change, quality_results, behavior, alerts):
        delay = {key: None for key in ("model_change", "latency_shift", "intermittent_slowdown", "throughput_reduction",
                                        "rate_limit", "timeout", "quality", "behavior")}
        if model_change.get("first_mismatch_event_id"):
            for index, item in enumerate(observations, 1):
                if item.event_id == model_change["first_mismatch_event_id"]:
                    delay["model_change"] = index
                    break
        for key in ("latency_shift", "intermittent_slowdown", "throughput_reduction", "rate_limit", "timeout"):
            delay[key] = latency.get("first_detection_index", {}).get(key)
        for index, result in enumerate(quality_results, 1):
            if result.get("correctness") is False or result.get("format_compliance") is False or result.get("status") == "refusal":
                delay["quality"] = index
                break
        if behavior and behavior.get("is_anomaly"):
            delay["behavior"] = next((index for index, item in enumerate(observations, 1) if item.task_id == "freeform"), None)
        return delay

    @staticmethod
    def _append_evidence(ledger, observations, result):
        summary = {"attempted": 0, "written": 0, "verified": False, "errors": []}
        try:
            valid, _, errors = ledger.verify_chain()
            if not valid:
                summary["errors"].extend(errors)
                return summary
            for index, item in enumerate(observations):
                summary["attempted"] += 1
                # Alerts are emitted at session scope; persist them once to
                # avoid multiplying alert counts by request count in readers.
                event_alerts = result["alerts"] if index == len(observations) - 1 else []
                detail = {
                    "experiment_011": {
                        "monitoring_version": result["monitoring_version"],
                        "detector_versions": result["detector_versions"],
                        "event": item.public_dict(),
                        "session_id": item.session_id,
                        "event_quality": next((q for q in result["quality"]["task_results"] if q["task_id"] == item.task_id), None),
                        "alerts": event_alerts,
                        "session_summary": result if index == len(observations) - 1 else None,
                    }
                }
                ledger.create_record(
                    observation_id=item.event_id,
                    provider=item.provider,
                    claimed_model=item.declared_model,
                    prompt=item.prompt,
                    response=item.response_text or "",
                    latency_sec=item.total_latency_sec or 0.0,
                    anomaly_score=float(result["behavior"].get("anomaly_score", 0.0)) if result.get("behavior") else 0.0,
                    alert_status=bool(event_alerts),
                    quality_score=None,
                    source=item.source,
                    details=detail,
                )
                summary["written"] += 1
            summary["verified"] = ledger.verify_chain()[0]
            if not summary["verified"]:
                summary["errors"].extend(ledger.verify_chain()[2])
        except Exception as exc:
            summary["errors"].append(f"{type(exc).__name__}: evidence append/verification failed")
        return summary
