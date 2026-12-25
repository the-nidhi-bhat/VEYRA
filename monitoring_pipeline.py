"""End-to-end monitoring pipeline: provider -> monitors -> alerts -> ledger.

Calibration observations are written to the ledger with
evaluation_role='baseline' and their latency is deliberately not evaluated so
they never enter breach history. Baseline thresholds are demo-calibrated from
synthetic normal observations and are not validated for real APIs.
"""
import math
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from alert_engine import AlertEngine
from fingerprinting import BehavioralFingerprinter
from latency_monitor import (
    LatencyMonitor,
    build_baseline,
    load_baseline,
    save_baseline,
)
from provider_adapters import ProviderError
from quality_monitor import QUALITY_PROBES, ResponseQualityMonitor

DEFAULT_CALIBRATION_PROMPT = QUALITY_PROBES["factual_photosynthesis"]["prompt"]
PROBE_METHOD = "deterministic_probes_v1"


class MonitoringPipeline:
    def __init__(
        self,
        ledger,
        baseline=None,
        behavior=None,
        quality=None,
        alerts=None,
        latency_config=None,
        store_previews=True,
        monitoring_version="007.1",
    ):
        self.ledger = ledger
        self.baseline = baseline
        self.behavior = behavior if behavior is not None else BehavioralFingerprinter()
        self.quality = quality if quality is not None else ResponseQualityMonitor()
        self.alerts = alerts if alerts is not None else AlertEngine()
        self.latency_config = dict(latency_config) if latency_config else None
        self.latency = LatencyMonitor(baseline, latency_config)
        self.store_previews = store_previews
        self.monitoring_version = monitoring_version
        self._breach_history = self._load_breach_history()

    def _load_breach_history(self) -> list:
        history = []
        try:
            records = self.ledger._read()
        except Exception:
            return history
        for record in records:
            if not isinstance(record, dict):
                continue
            details = record.get("details")
            if not isinstance(details, dict):
                continue
            latency = details.get("latency")
            if isinstance(latency, dict) and latency.get("evaluated") is True:
                history.append(bool(latency.get("breach")))
        return history[-20:]

    def run_observation(
        self,
        provider,
        prompt,
        model_name=None,
        source="synthetic",
        probe_id=None,
        mode=None,
        provider_name=None,
        evaluation_role="monitored",
        store_previews=None,
        configuration_id=None,
        previous_configuration_id=None,
        provider_id=None,
        provider_session_id=None,
        session_sequence=None,
    ) -> dict:
        if configuration_id is not None and (
            not isinstance(configuration_id, str) or not configuration_id or len(configuration_id) > 128
        ):
            raise ValueError("configuration_id must be a nonempty string of at most 128 characters")
        observation_id = str(uuid.uuid4())
        timestamp_utc = datetime.now(timezone.utc).isoformat()
        provider_label = (
            provider_name
            or getattr(provider, "provider_name", None)
            or provider.__class__.__name__
        )
        model_label = model_name or getattr(provider, "model_name", None) or "unspecified"

        effective_previews = (
            self.store_previews if source == "synthetic" else False
        ) if store_previews is None else bool(store_previews)

        start_time = time.perf_counter()
        provider_error = None
        result = None
        try:
            if getattr(provider, "supports_request_id", False):
                result = provider.generate(prompt, model_label, request_id=observation_id)
            else:
                result = provider.generate(prompt, model_label)
        except ProviderError as exc:
            provider_error = exc.as_dict()
        except Exception as exc:
            provider_error = {
                "kind": "unexpected_error",
                "message": "%s: provider raised an unexpected error; details were suppressed" % type(exc).__name__,
                "status_code": None,
            }
        measured_latency = max(0.0, time.perf_counter() - start_time)

        response_text = ""
        latency = measured_latency
        behavior_result = None
        latency_result = None
        context = {
            "observation_id": observation_id,
            "provider": provider_label,
            "claimed_model": model_label,
            "source": source,
            "timestamp_utc": timestamp_utc,
        }

        if provider_error is None:
            if not isinstance(result, dict):
                provider_error = {
                    "kind": "unexpected_error",
                    "message": "TypeError: Provider result must be a dict",
                    "status_code": None,
                }
            else:
                raw_text = result.get("response_text", "")
                if isinstance(raw_text, str):
                    response_text = raw_text
                elif raw_text is None:
                    response_text = ""
                else:
                    response_text = str(raw_text)
                raw_latency = result.get("latency_sec")
                if (
                    not isinstance(raw_latency, bool)
                    and isinstance(raw_latency, (int, float))
                    and math.isfinite(float(raw_latency))
                    and float(raw_latency) >= 0
                ):
                    latency = float(raw_latency)

        pending_breach = None
        if provider_error is not None:
            response_text = ""
            behavior_result = None
            latency_result = None
            latency = measured_latency
            quality_result = {
                "evaluated": False,
                "passed": None,
                "score": None,
                "probe_id": probe_id,
                "dimension": None,
                "checks": {},
                "rules_triggered": [],
                "explanation": "Not evaluated: provider error.",
                "method": PROBE_METHOD,
            }
            alerts = self.alerts.evaluate_observation(
                context,
                behavior_result=None,
                latency_result=None,
                quality_result=quality_result,
                provider_error=provider_error,
            )
            quality_score = None
            anomaly_score = 0.0
            alert_status = 1 if alerts else 0
        else:
            behavior_result = self.behavior.evaluate_behavior(
                response_text, prompt=prompt
            )
            latency_result = self.latency.evaluate(
                latency, prior_breaches=list(self._breach_history)
            )
            quality_result = self.quality.evaluate(
                prompt, response_text, probe_id=probe_id
            )
            alerts = self.alerts.evaluate_observation(
                context,
                behavior_result=behavior_result,
                latency_result=latency_result,
                quality_result=quality_result,
                provider_error=None,
            )
            if latency_result.get("evaluated"):
                pending_breach = bool(latency_result.get("breach"))
            alert_status = 1 if alerts else 0
            quality_score = (
                quality_result["score"] if quality_result.get("evaluated") else None
            )
            anomaly_score = behavior_result["anomaly_score"]

        details = {
            "monitoring_version": self.monitoring_version,
            "evaluation_role": evaluation_role,
            "probe_id": quality_result.get("probe_id"),
            "mode_label": mode,
            "behavior": behavior_result,
            "latency": latency_result,
            "quality": quality_result,
            "alerts": alerts,
            "alert_rules": [alert["rule_id"] for alert in alerts],
            "error": provider_error,
            "previews_included": bool(effective_previews),
        }
        if configuration_id is not None:
            provider_data = result if isinstance(result, dict) else {}
            telemetry = {
                "event_id": observation_id,
                "provider": provider_label,
                "provider_id": provider_id or provider_label,
                "provider_session_id": provider_session_id,
                "session_sequence": session_sequence,
                "declared_model": model_label,
                "declared_version": None,
                "observed_model": provider_data.get("provider_reported_model") or provider_data.get("model"),
                "observed_version": provider_data.get("version"),
                "config_id": configuration_id,
                "task_id": probe_id or "freeform",
                "first_token_latency_sec": provider_data.get("first_token_latency_sec"),
                "total_latency_sec": latency,
                "generation_duration_sec": provider_data.get("generation_duration_sec"),
                "output_tokens": provider_data.get("tokens_used"),
                "token_count_source": provider_data.get("token_count_source", "adapter_reported"),
                "throughput_tps": (
                    provider_data.get("tokens_used") / provider_data.get("generation_duration_sec")
                    if isinstance(provider_data.get("tokens_used"), int)
                    and not isinstance(provider_data.get("tokens_used"), bool)
                    and isinstance(provider_data.get("generation_duration_sec"), (int, float))
                    and provider_data["generation_duration_sec"] > 0
                    else None
                ),
                "status_code": provider_data.get("status_code") or (provider_error or {}).get("status_code"),
                "error_kind": (provider_error or {}).get("kind"),
                "concurrency": 1,
                "request_id": provider_data.get("request_id", observation_id),
                "provider_request_id": provider_data.get("provider_request_id"),
            }
            details["experiment_014"] = {
                "monitoring_version": self.monitoring_version,
                "detector_versions": {
                    "behavior": "VEYRA-frozen-1",
                    "latency": "median-mad-6-1",
                    "quality": PROBE_METHOD,
                },
                "event": telemetry,
                "alerts": alerts,
                "session_summary": {
                    "model_change_evidence": {"status": "insufficient evidence"},
                    "note": "Single-request product observation; exact model identity is not established.",
                },
                "configuration_change_evidence": {
                    "changed": previous_configuration_id is not None and previous_configuration_id != configuration_id,
                    "previous_configuration_id": previous_configuration_id,
                    "current_configuration_id": configuration_id,
                    "status": (
                        "configuration change observed"
                        if previous_configuration_id is not None and previous_configuration_id != configuration_id
                        else "no prior configuration baseline"
                        if previous_configuration_id is None
                        else "configuration unchanged"
                    ),
                    "recalibration_required": previous_configuration_id is not None and previous_configuration_id != configuration_id,
                },
            }
        if effective_previews:
            prompt_text = "" if prompt is None else str(prompt)
            details["prompt_preview"] = prompt_text[:160]
            details["response_preview"] = response_text[:160]
            details["previews_truncated"] = bool(
                len(prompt_text) > 160 or len(response_text) > 160
            )

        record = self.ledger.create_record(
            observation_id=observation_id,
            provider=provider_label,
            claimed_model=model_label,
            prompt="" if prompt is None else prompt,
            response=response_text,
            latency_sec=float(latency),
            anomaly_score=float(anomaly_score),
            alert_status=alert_status,
            quality_score=quality_score,
            source=source,
            details=details,
        )
        if pending_breach is not None:
            self._breach_history = (self._breach_history + [pending_breach])[-20:]

        return {
            "observation_id": observation_id,
            "record": record,
            "alerts": alerts,
            "behavior": behavior_result,
            "latency": latency_result,
            "quality": quality_result,
            "error": provider_error,
            "source": source,
            "mode": mode,
            "probe_id": quality_result.get("probe_id"),
            "response_text": response_text,
        }

    def calibrate_baseline(
        self,
        provider,
        count=3,
        model_name="DEMO-MOCK",
        prompt=DEFAULT_CALIBRATION_PROMPT,
        persist_path="monitoring_baseline.json",
        source="synthetic",
        force=False,
        configuration_id=None,
        provider_id=None,
    ) -> dict:
        """Calibrate a demo baseline from normal synthetic observations only.

        Intended for a deterministic normal provider (such as
        MockProvider('normal')). Existing persisted baselines are reused unless
        force=True. Calibration records are written with
        evaluation_role='baseline' and latency left unevaluated.
        """
        if persist_path and Path(persist_path).exists() and not force:
            baseline = load_baseline(persist_path)
            self.baseline = baseline
            self.latency = LatencyMonitor(baseline, self.latency_config)
            return baseline

        original_latency = self.latency
        original_baseline = self.baseline
        temp_latency = LatencyMonitor(None, self.latency_config)
        min_required = int(temp_latency.config["min_baseline_samples"])
        self.latency = temp_latency
        accepted_samples = []
        calibration_ids = []
        attempts = 0
        max_attempts = max(1, int(count) * 2)
        completed = False
        try:
            while len(accepted_samples) < count and attempts < max_attempts:
                attempts += 1
                outcome = self.run_observation(
                    provider,
                    prompt,
                    model_name=model_name,
                    source=source,
                    probe_id="factual_photosynthesis",
                    mode="normal",
                    evaluation_role="baseline",
                    configuration_id=configuration_id,
                    provider_id=provider_id,
                )
                if outcome.get("error") is not None:
                    continue
                if outcome.get("alerts"):
                    continue
                behavior = outcome.get("behavior") or {}
                quality = outcome.get("quality") or {}
                if behavior.get("is_anomaly"):
                    continue
                if not (quality.get("evaluated") and quality.get("passed") is True):
                    continue
                record = outcome.get("record") or {}
                sample = record.get("latency_sec")
                if (
                    isinstance(sample, bool)
                    or not isinstance(sample, (int, float))
                    or not math.isfinite(float(sample))
                    or float(sample) < 0
                ):
                    continue
                accepted_samples.append(float(sample))
                calibration_ids.append(outcome["observation_id"])

            if len(accepted_samples) < min_required:
                raise ValueError(
                    "Baseline calibration failed: insufficient normal observations"
                )

            baseline = build_baseline(accepted_samples, self.latency_config)
            baseline["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
            baseline["source"] = source
            baseline["probe_id"] = "factual_photosynthesis"
            baseline["calibration_observation_ids"] = calibration_ids
            if persist_path:
                save_baseline(baseline, persist_path)
            self.baseline = baseline
            self.latency = LatencyMonitor(baseline, self.latency_config)
            completed = True
            return baseline
        finally:
            if not completed:
                self.baseline = original_baseline
                self.latency = original_latency
