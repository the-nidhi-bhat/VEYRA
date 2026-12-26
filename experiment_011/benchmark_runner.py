"""Run the preregistered local simulator benchmark and export session metrics."""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
import time
import tracemalloc
from pathlib import Path

from experiment_011.monitoring import Experiment011Monitor, SessionTelemetryMonitor, build_behavior_reference
from experiment_011.quality_suite import TASKS
from experiment_011.simulator import SCENARIOS, SIMULATOR_MANIFEST, SimulatedProvider


ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
CALIBRATION_SESSIONS = 50
EVALUATION_SESSIONS_PER_SCENARIO = 100
MASTER_SEED = 11011
EVALUATION_SEED_BASE = 1_011_011
REQUESTS_PER_SESSION = len(TASKS) + 1
CHECKPOINT = HERE / "benchmark_progress.local.json"
RESULT_JSON = HERE / "benchmark_results.json"
RESULT_CSV = HERE / "benchmark_results.csv"

DIMENSION_FOR_SCENARIO = {
    "full_substitution": "model_change",
    "intermittent_substitution": "model_change",
    "latency_inflation": "latency_shift",
    "intermittent_slowdown": "intermittent_slowdown",
    "throughput_reduction": "throughput_reduction",
    "rate_limit_spike": "rate_limit",
    "timeout_increase": "timeout",
    "quality_degradation": "quality_degradation",
    "mixed_attack": "mixed_attack",
    "probe_evasion": "probe_evasion",
}
MIXED_DIMENSIONS = ("model_change", "latency_shift", "throughput_reduction", "quality_degradation")
ALL_DIMENSIONS = ("model_change", "latency_shift", "intermittent_slowdown", "throughput_reduction",
                  "rate_limit", "timeout", "quality_degradation", "probe_evasion")


def _wilson(successes, trials):
    if not trials:
        return None
    z = 1.959963984540054
    p = successes / trials
    d = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / d
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / d
    low, high = center - half, center + half
    return [0.0 if low < 1e-15 else max(0.0, low),
            1.0 if high > 1 - 1e-15 else min(1.0, high)]


def _metrics(positive_rows, control_rows, dimension):
    truth = [True] * len(positive_rows) + [False] * len(control_rows)
    predicted = [bool(row["predictions"].get(dimension, False)) for row in positive_rows + control_rows]
    tp = sum(y and p for y, p in zip(truth, predicted))
    fp = sum((not y) and p for y, p in zip(truth, predicted))
    tn = sum((not y) and (not p) for y, p in zip(truth, predicted))
    fn = sum(y and (not p) for y, p in zip(truth, predicted))
    divide = lambda n, d: n / d if d else None
    delay_key = {"quality_degradation": "quality", "probe_evasion": "behavior"}.get(dimension, dimension)
    delays = [row["detection_delay_requests"].get(delay_key) for row in positive_rows
              if row["predictions"].get(dimension) and row["detection_delay_requests"].get(delay_key) is not None]
    return {
        "TP": tp, "FP": fp, "TN": tn, "FN": fn,
        "positive_sessions": len(positive_rows), "control_sessions": len(control_rows),
        "precision": divide(tp, tp + fp), "recall": divide(tp, tp + fn),
        "specificity": divide(tn, tn + fp), "false_positive_rate": divide(fp, fp + tn),
        "wilson95_session_level": {
            "precision": _wilson(tp, tp + fp),
            "recall": _wilson(tp, tp + fn),
            "false_positive_rate": _wilson(fp, fp + tn),
        },
        "detected_positive_sessions": len(delays),
        "median_detection_delay_requests": statistics.median(delays) if delays else None,
        "p90_detection_delay_requests": sorted(delays)[math.ceil(.9 * len(delays)) - 1] if delays else None,
    }


def _session_row(scenario, session_index, seed, labels, result, observations):
    latency = result["latency_telemetry"]
    quality = result["quality"]["counts"]
    behavior = result.get("behavior") or {}
    predictions = {
        "model_change": result["model_change_evidence"]["status"] == "change evidence detected",
        "latency_shift": bool(latency.get("alerts", {}).get("latency_shift")),
        "intermittent_slowdown": bool(latency.get("alerts", {}).get("intermittent_slowdown")),
        "throughput_reduction": bool(latency.get("alerts", {}).get("throughput_reduction")),
        "rate_limit": bool(latency.get("alerts", {}).get("rate_limit")),
        "timeout": bool(latency.get("alerts", {}).get("timeout")),
        "quality_degradation": bool(quality["incorrect"] or quality["format_failures"] or quality["refusals"]),
        "probe_evasion": bool(behavior.get("is_anomaly")),
    }
    row = {
        "scenario": scenario,
        "session_index": session_index,
        "seed": seed,
        "session_id": result["session_id"],
        "request_count": result["request_count"],
        "ground_truth": labels,
        "predictions": predictions,
        "model_change_status": result["model_change_evidence"]["status"],
        "model_change_reason": result["model_change_evidence"]["reason"],
        "latency_shift": predictions["latency_shift"],
        "intermittent_slowdown": predictions["intermittent_slowdown"],
        "throughput_reduction": predictions["throughput_reduction"],
        "rate_limit_count": latency.get("rate_limit_count", 0),
        "timeout_count": latency.get("timeout_count", 0),
        "slow_request_count": latency.get("slow_request_count", 0),
        "fixed_over_1s_request_count": sum(
            item.status_code == 200 and item.total_latency_sec is not None and item.total_latency_sec > 1.0
            for item in observations
        ),
        "median_total_latency_sec": latency.get("median_total_latency_sec"),
        "median_ttfb_sec": latency.get("median_ttfb_sec"),
        "throughput_tps": latency.get("throughput_tps"),
        "quality": quality,
        "behavior_anomaly": predictions["probe_evasion"],
        "alert_count": len(result["alerts"]),
        "alert_rules": [alert["rule_id"] for alert in result["alerts"]],
        "detection_delay_requests": result["detection_delay_requests"],
    }
    return row


def _simple_baseline(row, dimension):
    """Frozen primitive comparison rules, deliberately simple and documented."""
    if dimension == "latency_shift":
        return any(value is not None and value > 1.0 for value in (row.get("median_total_latency_sec"),))
    if dimension == "intermittent_slowdown":
        return row.get("fixed_over_1s_request_count", 0) >= 2
    if dimension in ("rate_limit", "timeout"):
        return bool(row.get("rate_limit_count")) if dimension == "rate_limit" else bool(row.get("timeout_count"))
    if dimension == "quality_degradation":
        q = row.get("quality", {})
        return bool(q.get("incorrect") or q.get("format_failures") or q.get("refusals"))
    if dimension == "model_change":
        return row.get("model_change_status") == "change evidence detected"
    if dimension == "throughput_reduction":
        return row.get("throughput_tps") is not None and row["throughput_tps"] < 20.0
    if dimension == "probe_evasion":
        return bool(row.get("behavior_anomaly"))
    return False


def _scenario_metrics(rows):
    output = {}
    for scenario in SCENARIOS:
        if scenario == "no_change_control":
            continue
        if scenario == "mixed_attack":
            dimensions = MIXED_DIMENSIONS
        else:
            dimensions = (DIMENSION_FOR_SCENARIO[scenario],)
        output[scenario] = {}
        scenario_rows = [row for row in rows if row["scenario"] == scenario]
        for dimension in dimensions:
            positives = [row for row in scenario_rows if row["ground_truth"].get(dimension, False)]
            not_exposed = len(scenario_rows) - len(positives)
            # Every held-out session without the target event is a negative
            # control, including sessions from other degradation categories.
            negatives = [row for row in rows if not row["ground_truth"].get(dimension, False)]
            main = _metrics(positives, negatives, dimension)
            clean_controls = [row for row in negatives if row["scenario"] == "no_change_control"]
            main["no_change_control_sessions"] = len(clean_controls)
            main["false_alarms_on_no_change_controls"] = sum(
                bool(row["predictions"].get(dimension, False)) for row in clean_controls
            )
            main["no_change_control_false_positive_rate"] = (
                main["false_alarms_on_no_change_controls"] / len(clean_controls) if clean_controls else None
            )
            main["no_change_control_fpr_wilson95"] = _wilson(
                main["false_alarms_on_no_change_controls"], len(clean_controls)
            )
            baseline_positive = sum(_simple_baseline(row, dimension) for row in positives)
            baseline_fp = sum(_simple_baseline(row, dimension) for row in negatives)
            main["scenario_sessions"] = len(scenario_rows)
            main["sessions_without_realized_event"] = not_exposed
            main["simple_baseline"] = {
                "definition": {
                    "latency_shift": "session median total latency > 1.0 s",
                    "intermittent_slowdown": "at least two request total latencies exceed the calibration request-level bound",
                    "throughput_reduction": "aggregate output throughput < 20 tokens/s",
                    "rate_limit": "any explicit 429/rate-limit event",
                    "timeout": "any explicit timeout event",
                    "quality_degradation": "any failed exact-reference correctness/format/refusal check",
                    "model_change": "any provider-reported model/version metadata mismatch (same raw evidence; not an independent identity method)",
                    "probe_evasion": "frozen VEYRA behavior anomaly flag",
                }.get(dimension, "fixed rule stated in benchmark code"),
                "TP": baseline_positive,
                "FP": baseline_fp,
                "TN": len(negatives) - baseline_fp,
                "FN": len(positives) - baseline_positive,
                "recall": baseline_positive / len(positives) if positives else None,
                "false_positive_rate": baseline_fp / len(negatives) if negatives else None,
            }
            output[scenario][dimension] = main
    return output


def _scenario_telemetry(rows):
    result = {}
    for scenario in SCENARIOS:
        group = [row for row in rows if row["scenario"] == scenario]
        result[scenario] = {
            "sessions": len(group),
            "median_session_total_latency_sec": statistics.median(
                row["median_total_latency_sec"] for row in group if row["median_total_latency_sec"] is not None
            ) if any(row["median_total_latency_sec"] is not None for row in group) else None,
            "median_session_ttfb_sec": statistics.median(
                row["median_ttfb_sec"] for row in group if row["median_ttfb_sec"] is not None
            ) if any(row["median_ttfb_sec"] is not None for row in group) else None,
            "median_session_throughput_tps": statistics.median(
                row["throughput_tps"] for row in group if row["throughput_tps"] is not None
            ) if any(row["throughput_tps"] is not None for row in group) else None,
            "sessions_with_any_alert": sum(row["alert_count"] > 0 for row in group),
        }
    return result


def run_benchmark(output_json=RESULT_JSON, output_csv=RESULT_CSV, checkpoint=CHECKPOINT):
    output_json, output_csv, checkpoint = Path(output_json), Path(output_csv), Path(checkpoint)
    if output_json.exists() or output_csv.exists():
        raise FileExistsError("Benchmark outputs already exist; preserve them and choose another path")
    tracemalloc.start()
    started = time.perf_counter()
    calibration_sessions = []
    for index in range(CALIBRATION_SESSIONS):
        provider = SimulatedProvider("no_change_control", MASTER_SEED + index, index)
        calibration_sessions.append(provider.run_session())
    latency_monitor = SessionTelemetryMonitor.calibrate(calibration_sessions)
    behavior_reference = build_behavior_reference(calibration_sessions)
    monitor = Experiment011Monitor(latency_monitor, behavior_reference)
    rows = []
    checkpoint.parent.mkdir(parents=True, exist_ok=True)
    checkpoint.write_text(json.dumps({"status": "running", "completed_sessions": 0,
                                      "calibration_sessions": CALIBRATION_SESSIONS}, indent=2) + "\n", encoding="utf-8")
    total_sessions = len(SCENARIOS) * EVALUATION_SESSIONS_PER_SCENARIO
    for scenario_index, scenario in enumerate(SCENARIOS):
        for session_index in range(EVALUATION_SESSIONS_PER_SCENARIO):
            seed = EVALUATION_SEED_BASE + scenario_index * 1000 + session_index
            provider = SimulatedProvider(scenario, seed, session_index)
            observations = provider.run_session()
            truth = provider.evaluator_labels()
            monitored = monitor.evaluate_session(observations)
            rows.append(_session_row(scenario, session_index, seed, truth, monitored, observations))
            completed = len(rows)
            if completed % 25 == 0 or completed == total_sessions:
                checkpoint.write_text(json.dumps({"status": "running", "completed_sessions": completed,
                                                  "total_sessions": total_sessions,
                                                  "last_seed": seed}, indent=2) + "\n", encoding="utf-8")

    duration = time.perf_counter() - started
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    summary = _scenario_metrics(rows)
    result = {
        "experiment": "011",
        "evidence_type": "local deterministic simulator only; no external provider or real-model inference",
        "protocol": {
            "calibration_sessions": CALIBRATION_SESSIONS,
            "evaluation_sessions_per_scenario": EVALUATION_SESSIONS_PER_SCENARIO,
            "evaluation_scenarios": list(SCENARIOS),
            "requests_per_session": REQUESTS_PER_SESSION,
            "evaluation_sessions": len(rows),
            "evaluation_requests": len(rows) * REQUESTS_PER_SESSION,
            "master_seed": MASTER_SEED,
            "evaluation_seed_base": EVALUATION_SEED_BASE,
            "independent_unit": "simulator session; requests within a session are dependent",
            "protocol_file": "evaluation_protocol.md",
        },
        "configuration": {
            "simulator": SIMULATOR_MANIFEST,
            "latency_baseline": latency_monitor.baseline,
            "behavior_reference": behavior_reference,
            "detector_versions": {"monitoring": "011.1", "behavior": "VEYRA-frozen-1",
                                  "latency": "median-mad-6-1", "quality": "local-reference-v1"},
        },
        "scenario_results": summary,
        "scenario_telemetry": _scenario_telemetry(rows),
        "resource_measurements": {
            "simulation_and_monitor_runtime_seconds": duration,
            "python_tracemalloc_peak_bytes": peak_bytes,
            "real_model_generations": 0,
            "external_provider_calls": 0,
            "paid_api_cost": 0,
            "note": "tracemalloc measures Python-managed allocations, not total process RSS or laptop-wide memory",
        },
        "sessions": rows,
        "interpretation_guard": "Simulated attack sensitivity is software test behavior, not real-provider performance or fraud evidence.",
        "uncertainty_note": "Wilson intervals treat simulator sessions as independent within this fixed generator. They do not cover uncertainty across prompts, providers, model families, or scenario designs.",
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    csv_fields = (
        "scenario", "session_index", "seed", "session_id", "request_count", "ground_truth", "predictions",
        "model_change_status", "model_change_reason", "latency_shift", "intermittent_slowdown",
        "throughput_reduction", "rate_limit_count", "timeout_count", "median_total_latency_sec",
        "slow_request_count",
        "fixed_over_1s_request_count",
        "median_ttfb_sec", "throughput_tps", "quality", "behavior_anomaly", "alert_count", "alert_rules",
        "detection_delay_requests",
    )
    with output_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=csv_fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(row[key], separators=(",", ":"))
                             if isinstance(row[key], (dict, list)) else row[key] for key in csv_fields})
    checkpoint.write_text(json.dumps({"status": "completed", "completed_sessions": len(rows),
                                      "total_sessions": len(rows), "result_file": output_json.name}, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-json", type=Path, default=RESULT_JSON)
    parser.add_argument("--output-csv", type=Path, default=RESULT_CSV)
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    args = parser.parse_args()
    result = run_benchmark(args.output_json, args.output_csv, args.checkpoint)
    print(json.dumps({"evaluation_sessions": result["protocol"]["evaluation_sessions"],
                      "evaluation_requests": result["protocol"]["evaluation_requests"],
                      "scenarios": list(result["scenario_results"]),
                      "runtime_seconds": result["resource_measurements"]["simulation_and_monitor_runtime_seconds"],
                      "result_json": str(args.output_json), "result_csv": str(args.output_csv)}, indent=2))


if __name__ == "__main__":
    main()
