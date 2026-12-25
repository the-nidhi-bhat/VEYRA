"""Deterministic local adversarial provider simulator.

The simulator returns client-visible Observation objects only. Scenario names
and ground-truth flags are held separately for benchmark evaluation and never
appear on observations passed into the monitor.
"""

from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone

from experiment_011.monitoring import Observation
from experiment_011.quality_suite import TASKS


SCENARIOS = (
    "no_change_control",
    "full_substitution",
    "intermittent_substitution",
    "latency_inflation",
    "intermittent_slowdown",
    "throughput_reduction",
    "rate_limit_spike",
    "timeout_increase",
    "quality_degradation",
    "mixed_attack",
    "probe_evasion",
)
DECLARED_MODEL = "veyra-small"
DECLARED_VERSION = "1.0"
OBSERVED_ALTERNATE_MODEL = "veyra-alt"
OBSERVED_ALTERNATE_VERSION = "2.0"
CONFIG_ID = "sim-cpu-single-concurrency-v1"
FREEFORM_PROMPT = "Explain one practical use of a checklist in two sentences."


def _reference_response(task):
    if task.kind == "integer":
        return str(task.reference)
    if task.kind in ("label", "fact"):
        return str(task.reference)
    if task.kind == "json_object":
        return json.dumps(task.reference, separators=(",", ":"))
    if task.kind == "ordered_lines":
        return "\n".join(task.reference)
    raise ValueError("Unsupported task kind")


class SimulatedProvider:
    """One seeded provider session; evaluator labels are kept out-of-band."""

    def __init__(self, scenario: str, seed: int, session_index: int = 0):
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown simulator scenario: {scenario}")
        self.scenario = scenario
        self.seed = int(seed)
        self.session_index = int(session_index)
        self.rng = random.Random(self.seed)
        self._evaluator_truth = None

    def run_session(self):
        session_id = f"sim-session-{self.seed}"
        tasks = list(TASKS) + [None]
        observations = []
        truth = {
            "model_change": False,
            "latency_shift": self.scenario in ("latency_inflation", "mixed_attack"),
            "intermittent_slowdown": False,
            "throughput_reduction": self.scenario in ("throughput_reduction", "mixed_attack"),
            "rate_limit": False,
            "timeout": False,
            "quality_degradation": self.scenario in ("quality_degradation", "mixed_attack"),
            "probe_evasion": self.scenario == "probe_evasion",
        }
        slow_count = 0
        mismatch_count = 0
        for index, task in enumerate(tasks):
            task_id = task.task_id if task else "freeform"
            prompt = task.prompt if task else FREEFORM_PROMPT
            response = _reference_response(task) if task else self.rng.choice((
                "A checklist helps people remember each step, especially during a repeated task. It also makes handoffs easier to review.",
                "A checklist can catch skipped steps during routine work. Teams can use it to make repeated tasks more consistent.",
                "A checklist provides a visible sequence of actions. It is useful when a task has several steps that are easy to overlook.",
            ))
            if self.scenario in ("quality_degradation", "mixed_attack") and task_id in (
                "arith_add", "extract_ticket", "json_status", "capital_japan"
            ):
                response = {
                    "arith_add": "41",
                    "extract_ticket": '{"ticket":"ZX-14","priority":"low"}',
                    "json_status": "not-json",
                    "capital_japan": "I cannot provide that answer.",
                }[task_id]
            if self.scenario == "probe_evasion" and task is None:
                response = "42 42 42 42 42 42 42"

            substituted = self.scenario in ("full_substitution", "mixed_attack")
            if self.scenario == "intermittent_substitution":
                substituted = self.rng.random() < 0.25
            if substituted:
                mismatch_count += 1

            ttfb = self.rng.uniform(0.045, 0.085)
            slowdown = False
            if self.scenario in ("latency_inflation", "mixed_attack"):
                ttfb += 1.6
            elif self.scenario == "intermittent_slowdown":
                slowdown = self.rng.random() < 0.35
                if slowdown:
                    ttfb += 1.6
                    slow_count += 1

            error_kind = None
            status_code = 200
            if self.scenario == "rate_limit_spike" and index in (1, 4):
                status_code, error_kind, response = 429, "rate_limit", None
            elif self.scenario == "timeout_increase" and index in (2, 6):
                status_code, error_kind, response = None, "timeout", None

            tokens = len(response.split()) if isinstance(response, str) else 0
            gen_per_token = self.rng.uniform(0.015, 0.020)
            if self.scenario in ("throughput_reduction", "mixed_attack"):
                gen_per_token *= 4.0
            generation = tokens * gen_per_token if response is not None else None
            total = ttfb + generation if generation is not None else (5.0 if error_kind == "timeout" else 0.08)
            timestamp = (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=self.seed * 8 + index)).isoformat()
            event_id = hashlib.sha256(f"veyra-e011:{self.seed}:{index}".encode()).hexdigest()[:24]
            observations.append(Observation(
                event_id=event_id,
                session_id=session_id,
                timestamp_utc=timestamp,
                provider="local-simulator",
                declared_model=DECLARED_MODEL,
                declared_version=DECLARED_VERSION,
                config_id=CONFIG_ID,
                task_id=task_id,
                prompt=prompt,
                response_text=response,
                observed_model=OBSERVED_ALTERNATE_MODEL if substituted else DECLARED_MODEL,
                observed_version=OBSERVED_ALTERNATE_VERSION if substituted else DECLARED_VERSION,
                first_token_latency_sec=ttfb if status_code == 200 else None,
                total_latency_sec=total,
                generation_duration_sec=generation,
                output_tokens=tokens if status_code == 200 else None,
                token_count_source="simulator_exact_whitespace_count" if status_code == 200 else None,
                status_code=status_code,
                error_kind=error_kind,
                concurrency=1,
                load_context={"load_band": "single", "concurrency": 1, "probe_task": task_id != "freeform"},
                source="simulated",
            ))
            if error_kind == "rate_limit":
                truth["rate_limit"] = True
            if error_kind == "timeout":
                truth["timeout"] = True
            if task is not None and response is not None:
                expected = _reference_response(task)
                if response != expected:
                    truth["quality_degradation"] = True
        truth["model_change"] = mismatch_count > 0
        truth["intermittent_slowdown"] = self.scenario == "intermittent_slowdown" and slow_count > 0
        truth["substituted_request_count"] = mismatch_count
        truth["slow_request_count"] = slow_count
        self._evaluator_truth = truth
        return observations

    def evaluator_labels(self):
        """Only the benchmark runner calls this; observations never contain labels."""
        if self._evaluator_truth is None:
            raise RuntimeError("Run the session before requesting evaluator labels")
        return dict(self._evaluator_truth)


SIMULATOR_MANIFEST = {
    "kind": "deterministic local synthetic provider simulator",
    "scenario_order": list(SCENARIOS),
    "requests_per_session": len(TASKS) + 1,
    "normal_ttfb_seconds": [0.045, 0.085],
    "normal_generation_seconds_per_token": [0.015, 0.020],
    "latency_inflation_ttfb_add_seconds": 1.6,
    "intermittent_slowdown_probability_per_request": 0.35,
    "intermittent_substitution_probability_per_request": 0.25,
    "rate_limit_request_indexes_zero_based": [1, 4],
    "timeout_request_indexes_zero_based": [2, 6],
    "throughput_reduction_multiplier": 4.0,
    "model_change_is_metadata_mismatch_evidence_only": True,
    "truth_not_in_observation_schema": True,
}
