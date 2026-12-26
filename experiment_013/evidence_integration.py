"""Persist Experiment 013 detector inputs and explanations using the local ledger."""

from __future__ import annotations

from evidence_ledger import EvidenceLedger
from experiment_011.quality_suite import score


DETECTOR_RULES = {
    "model_change": ("identity_evidence", "013_METADATA_MISMATCH"),
    "latency_shift": ("latency_degradation", "013_LATENCY_SHIFT"),
    "intermittent_slowdown": ("latency_degradation", "013_INTERMITTENT_SLOWDOWN"),
    "throughput_reduction": ("throughput_degradation", "013_THROUGHPUT_REDUCTION"),
    "rate_limit": ("rate_limit", "013_RATE_LIMIT"),
    "timeout": ("timeout", "013_TIMEOUT"),
    "quality_degradation": ("quality_degradation", "013_QUALITY_REFERENCE"),
    "probe_coverage_incomplete": ("probe_coverage", "013_PROBE_COVERAGE_INCOMPLETE"),
}


def result_alerts(analysis):
    alerts = []
    predictions = analysis.get("predictions", {})
    explanations = analysis.get("explanations", {})
    for signal, (category, rule_id) in DETECTOR_RULES.items():
        if not predictions.get(signal):
            continue
        alerts.append({
            "category": category,
            "rule_id": rule_id,
            "severity": "info" if signal == "probe_coverage_incomplete" else "warning",
            "message": explanations.get(signal, "A detector signal was observed."),
        })
    return alerts


def append_session_evidence(ledger: EvidenceLedger, observations, analysis):
    """Append only observed records and predictions. Evaluator labels are never accepted."""
    if not isinstance(ledger, EvidenceLedger):
        raise TypeError("ledger must be an EvidenceLedger")
    if not observations or not isinstance(analysis, dict) or not analysis.get("evaluated"):
        raise ValueError("evaluated observations are required")
    alerts = result_alerts(analysis)
    model_status = ("change evidence detected" if analysis.get("predictions", {}).get("model_change")
                    else "no change evidence detected")
    summary = {
        "session_id": observations[0].session_id,
        "monitoring_version": analysis.get("detector_version"),
        "detector_versions": {"matched_telemetry": analysis.get("detector_version")},
        "model_change_evidence": {
            "status": model_status,
            "reason": analysis.get("explanations", {}).get("model_change"),
            "evidence_source": "provider-reported metadata discrepancy only; not independent identity attestation",
        },
        "detector_analysis": analysis,
        "alerts": alerts,
    }
    written = 0
    for index, item in enumerate(observations):
        quality = score(item.task_id, item.response_text) if item.task_id != "freeform" else None
        detail = {
            "experiment_013": {
                "monitoring_version": analysis.get("detector_version"),
                "detector_versions": {"matched_telemetry": analysis.get("detector_version")},
                "event": item.public_dict(),
                "event_quality": quality,
                "alerts": alerts if index == len(observations) - 1 else [],
                "session_summary": summary if index == len(observations) - 1 else None,
            }
        }
        ledger.create_record(
            observation_id=item.event_id,
            provider=item.provider,
            claimed_model=item.declared_model,
            prompt=item.prompt,
            response=item.response_text or "",
            latency_sec=item.total_latency_sec or 0.0,
            anomaly_score=0.0,
            alert_status=bool(alerts and index == len(observations) - 1),
            quality_score=quality.get("correctness") if quality else None,
            source=item.source,
            details=detail,
        )
        written += 1
    verified = ledger.verify_chain()[0]
    if not verified:
        raise ValueError("Experiment 013 demo ledger failed its existing verification")
    return {"attempted": len(observations), "written": written, "verified": verified, "alerts": alerts}
