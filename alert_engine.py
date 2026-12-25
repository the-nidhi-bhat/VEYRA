"""Unified alert engine for monitoring findings.

Every alert names its category, triggering rule, and the measured values or
thresholds from the supporting observation. Behavioral alerts describe
heuristic anomaly indicators only and never claim proof of model substitution
or model identity. Integrity-failure alerts are produced for live surfacing
only and are never appended to the evidence ledger.
"""
import copy

ALERT_CATEGORIES = (
    "behavioral_anomaly",
    "latency_degradation",
    "quality_degradation",
    "provider_error",
    "evidence_integrity_failure",
)

BEHAVIOR_RULES = (
    ("ttr", "BEHAVIOR_TTR_LOW"),
    ("length", "BEHAVIOR_RESPONSE_TOO_SHORT"),
    ("repetition", "BEHAVIOR_REPETITIVE_OUTPUT"),
    ("prompt_consistency", "BEHAVIOR_PROMPT_INCONSISTENT"),
)

QUALITY_RULE_IDS = (
    "QUALITY_FACTUAL_INCORRECT",
    "QUALITY_INSTRUCTION_NOT_FOLLOWED",
    "QUALITY_JSON_INVALID",
)


def _format_number(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    return "%.4f" % float(value)


def _format_seconds(value) -> str:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    return "%.4fs" % float(value)


class AlertEngine:
    def _behavior_alert(self, observation_id, observation_context, timestamp_utc, check_name, rule_id, check):
        evidence = copy.deepcopy(check)
        evidence["check"] = check_name
        evidence["observation_id"] = observation_id

        if check_name == "ttr":
            message = (
                "%s: response type-token ratio %s is below threshold %s (check 'ttr')."
                % (
                    rule_id,
                    _format_number(check.get("ttr")),
                    _format_number(check.get("threshold")),
                )
            )
        elif check_name == "length":
            message = (
                "%s: response word count %s is below minimum %s (check 'length')."
                % (
                    rule_id,
                    check.get("word_count"),
                    check.get("min_words", check.get("threshold")),
                )
            )
        elif check_name == "repetition":
            message = (
                "%s: repetition ratio %s exceeds maximum %s (check 'repetition')."
                % (
                    rule_id,
                    _format_number(check.get("repetition_ratio")),
                    _format_number(check.get("max_repetition_ratio", check.get("threshold"))),
                )
            )
        else:
            message = (
                "%s: response has no keyword overlap with prompt keywords %s (check 'prompt_consistency')."
                % (rule_id, check.get("keywords", []))
            )

        return {
            "alert_id": "%s:%s" % (observation_id, rule_id),
            "observation_id": observation_id,
            "category": "behavioral_anomaly",
            "rule_id": rule_id,
            "severity": "warning",
            "message": message,
            "evidence": evidence,
            "observation_context": dict(observation_context),
            "timestamp_utc": timestamp_utc,
        }

    def _latency_alert(self, observation_id, observation_context, timestamp_utc, latency_result):
        persistent = bool(latency_result.get("persistent"))
        rule_id = latency_result.get("rule_id") or "LATENCY_DEGRADATION"
        evidence = {
            "evaluated": bool(latency_result.get("evaluated", True)),
            "latency_sec": latency_result.get("latency_sec"),
            "threshold_sec": latency_result.get("threshold_sec"),
            "baseline_median_sec": latency_result.get("baseline_median_sec"),
            "baseline_mad_sec": latency_result.get("baseline_mad_sec"),
            "breach": bool(latency_result.get("breach")),
            "persistent": persistent,
            "recent_breach_count": latency_result.get("recent_breach_count"),
            "persistence_window": latency_result.get("persistence_window"),
            "persistence_min_breaches": latency_result.get("persistence_min_breaches"),
            "explanation": latency_result.get("explanation"),
        }
        if persistent:
            message = (
                "%s (persistent): observed latency %s exceeded threshold %s; %s of the last %s "
                "observations breached (requires >= %s)."
                % (
                    rule_id,
                    _format_seconds(latency_result.get("latency_sec")),
                    _format_seconds(latency_result.get("threshold_sec")),
                    latency_result.get("recent_breach_count"),
                    latency_result.get("persistence_window"),
                    latency_result.get("persistence_min_breaches"),
                )
            )
        else:
            message = (
                "%s: observed latency %s exceeded threshold %s; not persistent (%s breach(es) in "
                "the last %s observation(s), requires >= %s)."
                % (
                    rule_id,
                    _format_seconds(latency_result.get("latency_sec")),
                    _format_seconds(latency_result.get("threshold_sec")),
                    latency_result.get("recent_breach_count"),
                    latency_result.get("persistence_window"),
                    latency_result.get("persistence_min_breaches"),
                )
            )
        return {
            "alert_id": "%s:%s" % (observation_id, rule_id),
            "observation_id": observation_id,
            "category": "latency_degradation",
            "rule_id": rule_id,
            "severity": "critical" if persistent else "warning",
            "message": message,
            "evidence": evidence,
            "observation_context": dict(observation_context),
            "timestamp_utc": timestamp_utc,
        }

    def _quality_alert(self, observation_id, observation_context, timestamp_utc, quality_result, rule_id):
        evidence = {
            "evaluated": True,
            "passed": False,
            "probe_id": quality_result.get("probe_id"),
            "dimension": quality_result.get("dimension"),
            "score": quality_result.get("score"),
            "checks": copy.deepcopy(quality_result.get("checks", {})),
            "rules_triggered": copy.deepcopy(list(quality_result.get("rules_triggered", []))),
            "explanation": quality_result.get("explanation"),
            "method": quality_result.get("method"),
        }
        message = (
            "%s: quality probe '%s' (%s) failed with score %s. %s"
            % (
                rule_id,
                quality_result.get("probe_id"),
                quality_result.get("dimension"),
                quality_result.get("score"),
                quality_result.get("explanation", ""),
            )
        )
        return {
            "alert_id": "%s:%s" % (observation_id, rule_id),
            "observation_id": observation_id,
            "category": "quality_degradation",
            "rule_id": rule_id,
            "severity": "warning",
            "message": message,
            "evidence": evidence,
            "observation_context": dict(observation_context),
            "timestamp_utc": timestamp_utc,
        }

    def _provider_error_alert(self, observation_id, observation_context, timestamp_utc, provider_error):
        if isinstance(provider_error, dict):
            kind = str(provider_error.get("kind", "unknown"))
            message_text = str(provider_error.get("message", ""))
            status_code = provider_error.get("status_code")
        else:
            kind = "unknown"
            message_text = str(provider_error)
            status_code = None
        evidence = {
            "kind": kind,
            "message": message_text,
            "provider": observation_context.get("provider"),
            "claimed_model": observation_context.get("claimed_model"),
            "source": observation_context.get("source"),
        }
        if status_code is not None:
            evidence["status_code"] = status_code
        message = (
            "PROVIDER_ERROR: provider '%s' (model '%s', source '%s') failed with %s: %s"
            % (
                observation_context.get("provider"),
                observation_context.get("claimed_model"),
                observation_context.get("source"),
                kind,
                message_text,
            )
        )
        return {
            "alert_id": "%s:PROVIDER_ERROR" % observation_id,
            "observation_id": observation_id,
            "category": "provider_error",
            "rule_id": "PROVIDER_ERROR",
            "severity": "critical",
            "message": message,
            "evidence": evidence,
            "observation_context": dict(observation_context),
            "timestamp_utc": timestamp_utc,
        }

    def evaluate_observation(
        self,
        observation,
        behavior_result=None,
        latency_result=None,
        quality_result=None,
        provider_error=None,
    ) -> list:
        observation = observation or {}
        observation_id = observation.get("observation_id")
        if observation_id is None or observation_id == "":
            observation_id = "unknown"
        observation_context = {
            "provider": observation.get("provider"),
            "claimed_model": observation.get("claimed_model"),
            "source": observation.get("source"),
        }
        timestamp_utc = observation.get("timestamp_utc")

        alerts = []
        seen_alert_ids = set()

        def add(alert):
            if alert["alert_id"] not in seen_alert_ids:
                seen_alert_ids.add(alert["alert_id"])
                alerts.append(alert)

        if isinstance(behavior_result, dict):
            checks = behavior_result.get("checks")
            if isinstance(checks, dict):
                for check_name, rule_id in BEHAVIOR_RULES:
                    check = checks.get(check_name)
                    if isinstance(check, dict) and check.get("triggered"):
                        add(
                            self._behavior_alert(
                                observation_id,
                                observation_context,
                                timestamp_utc,
                                check_name,
                                rule_id,
                                check,
                            )
                        )

        if isinstance(latency_result, dict) and latency_result.get("breach"):
            add(
                self._latency_alert(
                    observation_id,
                    observation_context,
                    timestamp_utc,
                    latency_result,
                )
            )

        if isinstance(quality_result, dict) and quality_result.get("evaluated") is True:
            if quality_result.get("passed") is False:
                rules = quality_result.get("rules_triggered") or []
                for rule_id in rules:
                    add(
                        self._quality_alert(
                            observation_id,
                            observation_context,
                            timestamp_utc,
                            quality_result,
                            rule_id,
                        )
                    )

        if provider_error:
            add(
                self._provider_error_alert(
                    observation_id,
                    observation_context,
                    timestamp_utc,
                    provider_error,
                )
            )

        return alerts

    def evaluate_integrity(self, valid, errors, observation_id=None) -> list:
        if valid:
            return []
        if errors is None:
            error_list = []
        elif isinstance(errors, str):
            error_list = [errors]
        else:
            error_list = [str(error) for error in errors]
        base_id = observation_id if observation_id is not None else "evidence_ledger"
        rule_id = "EVIDENCE_INTEGRITY_FAILURE"
        message = (
            "%s: evidence ledger verification failed with %d violation(s): %s. "
            "This alert is surfaced live only and is not appended to the invalid ledger."
            % (rule_id, len(error_list), ", ".join(error_list) if error_list else "no details")
        )
        alert = {
            "alert_id": "%s:%s" % (base_id, rule_id),
            "observation_id": observation_id,
            "category": "evidence_integrity_failure",
            "rule_id": rule_id,
            "severity": "critical",
            "message": message,
            "evidence": {
                "verified": False,
                "errors": error_list,
            },
            "observation_context": {
                "provider": None,
                "claimed_model": None,
                "source": "evidence_ledger",
            },
            "timestamp_utc": None,
        }
        return [alert]
