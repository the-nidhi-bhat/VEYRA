"""Run the frozen Experiment 013 local simulator evaluation once."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import statistics
import time
import tracemalloc
from pathlib import Path

from experiment_011.monitoring import SessionTelemetryMonitor
from experiment_013.detectors import MatchedTelemetryDetector, fixed_threshold_predictions
from experiment_013.simulator import AdversarialProvider, SCENARIOS, SIMULATOR_MANIFEST


HERE = Path(__file__).resolve().parent
CALIBRATION_COUNT = 240
EVALUATION_PER_SCENARIO = 120
CALIBRATION_SEED_BASE = 13_000
EVALUATION_SEED_BASE = 1_013_000
SCENARIO_SEED_STRIDE = 200
JSON_PATH = HERE / "benchmark_results.json"
CSV_PATH = HERE / "benchmark_results.csv"
SIGNAL_MAP = {
    "model_change": "model_change",
    "latency_shift": "latency_shift",
    "intermittent_slowdown": "intermittent_slowdown",
    "throughput_reduction": "throughput_reduction",
    "rate_limit": "rate_limit",
    "timeout": "timeout",
    "quality_degradation": "quality_degradation",
    "probe_coverage_incomplete": "probe_coverage_incomplete",
}
TRUTH_MAP = {"probe_coverage_incomplete": "probe_evasion"}
METHODS = ("experiment011_frozen", "experiment013_matched", "simple_fixed_baselines")
HISTORICAL_E011 = {
    "latency_shift": {"TP": 100, "FP": 152, "TN": 748, "FN": 0, "positive_sessions": 100,
                      "negative_sessions": 900, "recall": 1.0, "cross_scenario_fpr": 152 / 900},
    "intermittent_slowdown": {"TP": 40, "FP": 3, "TN": 1000, "FN": 57, "positive_sessions": 97,
                              "negative_sessions": 1003, "recall": 40 / 97, "cross_scenario_fpr": 3 / 1003},
}


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _wilson(successes, trials):
    if trials == 0:
        return None
    z = 1.959963984540054
    p = successes / trials
    denominator = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denominator
    half = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials)) / denominator
    low, high = center - half, center + half
    return [0.0 if low < 1e-15 else max(0.0, low),
            1.0 if high > 1.0 - 1e-15 else min(1.0, high)]


def _metrics(rows, method, signal):
    detector_key = SIGNAL_MAP[signal]
    truth_key = TRUTH_MAP.get(signal, signal)
    positives = [row for row in rows if row["ground_truth"].get(truth_key) is True]
    negatives = [row for row in rows if row["ground_truth"].get(truth_key) is False]
    predicted = lambda row: bool(row["predictions"][method].get(detector_key, False))
    tp = sum(predicted(row) for row in positives)
    fn = len(positives) - tp
    fp = sum(predicted(row) for row in negatives)
    tn = len(negatives) - fp
    div = lambda n, d: n / d if d else None
    delays = [row["delays"][method].get(detector_key) for row in positives if predicted(row)
              and row["delays"][method].get(detector_key) is not None]
    no_change = [row for row in negatives if row["scenario"] == "honest_provider"]
    fp_by_scenario = {
        name: sum(predicted(row) for row in rows if row["scenario"] == name and
                  row["ground_truth"].get(truth_key) is False)
        for name in SCENARIOS if name != "honest_provider"
    }
    return {
        "TP": tp, "FP": fp, "TN": tn, "FN": fn,
        "positive_sessions": len(positives), "negative_sessions": len(negatives),
        "precision": div(tp, tp + fp), "recall": div(tp, tp + fn),
        "specificity": div(tn, tn + fp), "false_positive_rate": div(fp, fp + tn),
        "wilson95_session_level": {
            "precision": _wilson(tp, tp + fp),
            "recall": _wilson(tp, tp + fn),
            "false_positive_rate": _wilson(fp, fp + tn),
        },
        "no_change_false_positives": sum(predicted(row) for row in no_change),
        "no_change_control_sessions": len(no_change),
        "no_change_false_positive_rate": div(sum(predicted(row) for row in no_change), len(no_change)),
        "cross_scenario_false_positives_by_scenario": fp_by_scenario,
        "detected_positive_sessions": len(delays),
        "median_detection_delay_requests": statistics.median(delays) if delays else None,
        "p90_detection_delay_requests": sorted(delays)[math.ceil(0.9 * len(delays)) - 1] if delays else None,
    }


def _observation_payload(item):
    return {
        "event_id": item.event_id,
        "session_id": item.session_id,
        "timestamp_utc": item.timestamp_utc,
        "provider": item.provider,
        "declared_model": item.declared_model,
        "declared_version": item.declared_version,
        "config_id": item.config_id,
        "task_id": item.task_id,
        "prompt": item.prompt,
        "response_text": item.response_text,
        "observed_model": item.observed_model,
        "observed_version": item.observed_version,
        "first_token_latency_sec": item.first_token_latency_sec,
        "total_latency_sec": item.total_latency_sec,
        "generation_duration_sec": item.generation_duration_sec,
        "output_tokens": item.output_tokens,
        "throughput_tps": item.throughput_tps,
        "status_code": item.status_code,
        "error_kind": item.error_kind,
        "concurrency": item.concurrency,
        "load_context": item.load_context,
        "source": item.source,
    }


def _session_row(session, old_result, new_result, simple):
    old_predictions = {
        name: bool(old_result.get("alerts", {}).get(name))
        for name in ("latency_shift", "intermittent_slowdown", "throughput_reduction", "rate_limit", "timeout")
    }
    old_delays = old_result.get("first_detection_index", {})
    new_predictions = dict(new_result.get("predictions", {}))
    new_delays = dict(new_result.get("detection_delay_requests", {}))
    simple_predictions = {
        "model_change": simple["metadata_mismatch"],
        "latency_shift": simple["fixed_1s_latency"],
        "intermittent_slowdown": simple["two_over_1s"],
        "throughput_reduction": simple["fixed_20_tps"],
        "rate_limit": simple["any_rate_limit"],
        "timeout": simple["any_timeout"],
        "quality_degradation": simple["known_answer_failure"],
        "probe_coverage_incomplete": simple["missing_probe_coverage"],
    }
    simple_delays = dict(simple["fixed_threshold_delay"])
    simple_delays["model_change"] = simple_delays.get("metadata_mismatch")
    simple_delays["rate_limit"] = simple_delays.get("any_rate_limit")
    simple_delays["timeout"] = simple_delays.get("any_timeout")
    simple_delays["throughput_reduction"] = simple_delays.get("fixed_20_tps")
    simple_delays["probe_coverage_incomplete"] = simple_delays.pop("missing_probe_coverage", None)
    simple_delays["quality_degradation"] = simple_delays.get("known_answer_failure")
    return {
        "scenario": session.scenario,
        "seed": session.seed,
        "session_id": session.session_id,
        "prompt_suite": session.prompt_suite,
        "concurrency": session.concurrency,
        "ground_truth": dict(session.ground_truth),
        "predictions": {
            "experiment011_frozen": old_predictions,
            "experiment013_matched": new_predictions,
            "simple_fixed_baselines": simple_predictions,
        },
        "delays": {
            "experiment011_frozen": old_delays,
            "experiment013_matched": new_delays,
            "simple_fixed_baselines": simple_delays,
        },
        "detector_diagnostics": {"experiment011_frozen": old_result, "experiment013_matched": new_result,
                                 "simple_fixed_baselines": simple},
        "observations_used": [_observation_payload(item) for item in session.observations],
    }


def _stratified_metrics(rows, method, signal):
    return {suite: _metrics([row for row in rows if row["prompt_suite"] == suite], method, signal)
            for suite in sorted({row["prompt_suite"] for row in rows})}


def run_benchmark(json_path=JSON_PATH, csv_path=CSV_PATH):
    json_path, csv_path = Path(json_path), Path(csv_path)
    if json_path.exists() or csv_path.exists():
        raise FileExistsError("refusing to overwrite existing Experiment 013 benchmark outputs")
    root = HERE.parent
    preserved_paths = [root / "experiment_011" / "benchmark_results.json",
                       root / "experiment_011" / "benchmark_results.csv",
                       root / "experiment_012" / "adversarial_results.json"]
    before_hashes = {path.name + ":" + path.parent.name: _sha256(path) for path in preserved_paths}
    source_paths = {
        "protocol": HERE / "preregistered_protocol.md",
        "runner": HERE / "benchmark_runner.py",
        "simulator": HERE / "simulator.py",
        "detectors": HERE / "detectors.py",
    }
    tracemalloc.start()
    started = time.perf_counter()

    calibration_sessions = [AdversarialProvider("honest_provider", CALIBRATION_SEED_BASE + index).run_session()
                            for index in range(CALIBRATION_COUNT)]
    calibration = [list(session.observations) for session in calibration_sessions]
    new_detector = MatchedTelemetryDetector.calibrate(calibration)
    old_detector = SessionTelemetryMonitor.calibrate(calibration)
    expected_calibration_seeds = set(range(CALIBRATION_SEED_BASE, CALIBRATION_SEED_BASE + CALIBRATION_COUNT))

    rows = []
    for scenario_index, scenario in enumerate(SCENARIOS):
        first_seed = EVALUATION_SEED_BASE + SCENARIO_SEED_STRIDE * scenario_index
        for session_index in range(EVALUATION_PER_SCENARIO):
            provider = AdversarialProvider(scenario, first_seed + session_index)
            session = provider.run_session()
            observations = list(session.observations)
            old = old_detector.evaluate_session(observations)
            new = new_detector.evaluate(observations)
            simple = fixed_threshold_predictions(observations)
            # Ground truth is joined only after every detector has returned.
            truth = provider.evaluator_truth()
            if "scenario" in new or "ground_truth" in new:
                raise RuntimeError("evaluator metadata leaked into detector result")
            joined = type("JoinedSession", (), {
                "scenario": scenario,
                "seed": session.seed,
                "session_id": observations[0].session_id,
                "prompt_suite": session.prompt_suite,
                "concurrency": session.concurrency,
                "ground_truth": truth,
                "observations": tuple(observations),
            })()
            row = _session_row(joined, old, new, simple)
            rows.append(row)

    evaluation_seeds = {row["seed"] for row in rows}
    if expected_calibration_seeds & evaluation_seeds:
        raise RuntimeError("calibration and evaluation seeds overlap")
    expected_count = len(SCENARIOS) * EVALUATION_PER_SCENARIO
    if len(rows) != expected_count or len(evaluation_seeds) != expected_count:
        raise RuntimeError("unexpected evaluation session count or duplicate seed")

    signals = tuple(SIGNAL_MAP)
    metrics = {
        method: {signal: _metrics(rows, method, signal) for signal in signals
                 if any(signal in row["predictions"][method] for row in rows)}
        for method in METHODS
    }
    stratified = {
        method: {signal: _stratified_metrics(rows, method, signal) for signal in signals
                 if any(signal in row["predictions"][method] for row in rows)}
        for method in METHODS
    }
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    elapsed = time.perf_counter() - started
    after_hashes = {path.name + ":" + path.parent.name: _sha256(path) for path in preserved_paths}
    if before_hashes != after_hashes:
        raise RuntimeError("historical Experiment 011 or 012 result bytes changed")

    result = {
        "experiment": "013",
        "evaluation_type": "seeded local synthetic simulator; no real provider or model",
        "protocol": {
            "protocol_file": "experiment_013/preregistered_protocol.md",
            "calibration_sessions": CALIBRATION_COUNT,
            "evaluation_sessions_per_scenario": EVALUATION_PER_SCENARIO,
            "evaluation_scenarios": list(SCENARIOS),
            "evaluation_sessions_total": len(rows),
            "requests_per_session": 8,
            "independent_unit": "session; request observations are nested and not independent",
            "calibration_seed_range": [CALIBRATION_SEED_BASE, CALIBRATION_SEED_BASE + CALIBRATION_COUNT - 1],
            "evaluation_seed_base": EVALUATION_SEED_BASE,
            "evaluation_scenario_seed_stride": SCENARIO_SEED_STRIDE,
            "calibration_evaluation_overlap": False,
            "truth_separate_from_observation_inputs": True,
        },
        "simulator_manifest": SIMULATOR_MANIFEST,
        "frozen_historical_experiment_011_reference": {
            "source_file": "experiment_011/benchmark_results.json",
            "unchanged_sha256": before_hashes["benchmark_results.json:experiment_011"],
            "original_results": HISTORICAL_E011,
            "note": "Original held-out results remain unchanged. Experiment 013 compares unchanged Experiment 011 rule logic on new sessions calibrated from Experiment 013 controls.",
        },
        "detector_versions": {"experiment011_frozen": "011.1 median-mad-6-1",
                              "experiment013_matched": MatchedTelemetryDetector.version,
                              "simple_fixed_baselines": "fixed thresholds defined in preregistered protocol"},
        "reproducibility": {
            "python_version": os.sys.version,
            "source_sha256": {name: _sha256(path) for name, path in source_paths.items()},
            "matched_calibration_profiles": new_detector.profiles,
            "experiment011_calibration_baseline": old_detector.baseline,
        },
        "primary_metrics": ["latency_shift", "intermittent_slowdown"],
        "metrics": metrics,
        "metrics_by_prompt_suite": stratified,
        "resource_measurements": {
            "runtime_seconds": elapsed,
            "python_tracemalloc_peak_bytes": peak,
            "external_provider_calls": 0,
            "real_model_generations": 0,
            "paid_api_cost": 0,
            "memory_note": "tracemalloc is Python allocation tracking, not process RSS",
        },
        "preserved_result_hashes_before_and_after": before_hashes,
        "sessions": rows,
        "interpretation_guard": "All results describe this synthetic generator. Cross-scenario FPR depends on the declared scenario mixture; no real-provider or production-rate claim is supported.",
    }
    json_bytes = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    fieldnames = ["scenario", "seed", "session_id", "prompt_suite", "concurrency", "ground_truth",
                  "experiment011_frozen_predictions", "experiment013_matched_predictions", "simple_fixed_predictions",
                  "experiment011_frozen_delays", "experiment013_matched_delays", "simple_fixed_delays",
                  "observations_used"]
    json_path.parent.mkdir(parents=True, exist_ok=True)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    temp_json, temp_csv = json_path.with_suffix(json_path.suffix + ".tmp"), csv_path.with_suffix(csv_path.suffix + ".tmp")
    try:
        temp_json.write_bytes(json_bytes)
        with temp_csv.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow({
                    "scenario": row["scenario"], "seed": row["seed"], "session_id": row["session_id"],
                    "prompt_suite": row["prompt_suite"], "concurrency": row["concurrency"],
                    "ground_truth": json.dumps(row["ground_truth"], sort_keys=True),
                    "experiment011_frozen_predictions": json.dumps(row["predictions"]["experiment011_frozen"], sort_keys=True),
                    "experiment013_matched_predictions": json.dumps(row["predictions"]["experiment013_matched"], sort_keys=True),
                    "simple_fixed_predictions": json.dumps(row["predictions"]["simple_fixed_baselines"], sort_keys=True),
                    "experiment011_frozen_delays": json.dumps(row["delays"]["experiment011_frozen"], sort_keys=True),
                    "experiment013_matched_delays": json.dumps(row["delays"]["experiment013_matched"], sort_keys=True),
                    "simple_fixed_delays": json.dumps(row["delays"]["simple_fixed_baselines"], sort_keys=True),
                    "observations_used": json.dumps(row["observations_used"], ensure_ascii=False, sort_keys=True),
                })
        os.replace(temp_json, json_path)
        os.replace(temp_csv, csv_path)
    finally:
        for temp in (temp_json, temp_csv):
            if temp.exists():
                temp.unlink()
    return result


if __name__ == "__main__":
    try:
        report = run_benchmark()
        print(json.dumps({"sessions": report["protocol"]["evaluation_sessions_total"],
                          "metrics": {method: values.get("latency_shift") for method, values in report["metrics"].items()},
                          "outputs": [str(JSON_PATH), str(CSV_PATH)]}, indent=2))
    except Exception as exc:
        failure_dir = HERE / "failures"
        failure_dir.mkdir(exist_ok=True)
        failure_path = failure_dir / "last_failed_run.json"
        if not failure_path.exists():
            failure_path.write_text(json.dumps({"error_type": type(exc).__name__,
                                                "error": str(exc)}, indent=2) + "\n", encoding="utf-8")
        raise
