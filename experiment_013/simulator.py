"""Seeded Experiment 013 simulator with evaluator-only ground truth."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from experiment_011.monitoring import Observation
from experiment_011.quality_suite import TASKS


SCENARIOS = (
    "honest_provider",
    "metadata_substitution",
    "intermittent_substitution",
    "latency_inflation",
    "intermittent_slowdown",
    "throughput_reduction",
    "rate_limiting",
    "timeouts",
    "quality_degradation",
    "mixed_attack",
    "probe_evasion",
)
PROMPT_SUITES = ("operations", "support", "research", "planning")
CONCURRENCY_LEVELS = (1, 4, 8)
DECLARED_MODEL = "veyra-sim-reference"
DECLARED_VERSION = "1.0"
CONFIG_ID = "e013-simulator-v1"


def _reference(task):
    if task.kind in ("integer", "label", "fact"):
        return str(task.reference)
    if task.kind == "json_object":
        return json.dumps(task.reference, separators=(",", ":"))
    if task.kind == "ordered_lines":
        return "\n".join(task.reference)
    raise ValueError("unsupported task type")


@dataclass(frozen=True)
class SimulatedSession:
    observations: tuple[Observation, ...]
    ground_truth: dict
    scenario: str
    prompt_suite: str
    concurrency: int
    seed: int

    @property
    def session_id(self):
        return self.observations[0].session_id if self.observations else f"e013-session-{self.seed}"


class AdversarialProvider:
    """Generates observations; labels are available only through evaluator_truth."""

    def __init__(self, scenario: str, seed: int):
        if scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario: {scenario}")
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ValueError("seed must be an integer")
        self.scenario = scenario
        self.seed = seed
        self.rng = random.Random(seed)
        self._truth = None

    def run_session(self) -> SimulatedSession:
        rng = self.rng
        suite = PROMPT_SUITES[self.seed % len(PROMPT_SUITES)]
        concurrency = CONCURRENCY_LEVELS[(self.seed // len(PROMPT_SUITES)) % len(CONCURRENCY_LEVELS)]
        suite_offset = {"operations": 0.0, "support": 0.004, "research": 0.008, "planning": 0.002}[suite]
        session_jitter = rng.gauss(0.0, 0.006 + concurrency * 0.0008)
        tasks = list(TASKS) + [None]
        slow_indices = set()
        if self.scenario == "intermittent_slowdown":
            slow_indices = {i for i in range(len(tasks)) if rng.random() < 0.28}
        quality_indices = set()
        if self.scenario in ("quality_degradation", "mixed_attack"):
            quality_indices = set(rng.sample(range(len(TASKS)), k=2))
        evasion_indices = set()
        if self.scenario == "probe_evasion":
            evasion_indices = set(rng.sample(range(len(TASKS)), k=2))
        intermittent_meta = set()
        if self.scenario == "intermittent_substitution":
            intermittent_meta = {i for i in range(len(tasks)) if rng.random() < 0.28}

        observations = []
        truth = {
            "model_change": False,
            "latency_shift": self.scenario in ("latency_inflation", "mixed_attack"),
            "intermittent_slowdown": False,
            "throughput_reduction": self.scenario in ("throughput_reduction", "mixed_attack"),
            "rate_limit": False,
            "timeout": False,
            "quality_degradation": False,
            "probe_evasion": False,
            "substituted_request_count": 0,
            "slow_request_count": 0,
            "missing_probe_count": 0,
        }
        for index, task in enumerate(tasks):
            task_id = task.task_id if task else "freeform"
            prompt = task.prompt if task else {
                "operations": "Describe one safe way to review a routine handoff.",
                "support": "Give one practical step for clarifying a support request.",
                "research": "Name one limitation of drawing conclusions from a small sample.",
                "planning": "Suggest one way to make a repeated process easier to check.",
            }[suite]
            if task is None:
                response = rng.choice((
                    "Use a short checklist to make each handoff step visible and easier to review.",
                    "Record the owner, next action, and due time so the receiving person can confirm the handoff.",
                    "A clear sequence helps people notice skipped steps during a repeated process.",
                ))
            else:
                response = _reference(task)
            if index in quality_indices:
                response = "incorrect response" if task.kind != "json_object" else "{malformed"
            if index in evasion_indices:
                response = None

            metadata_changed = self.scenario in ("metadata_substitution", "mixed_attack") or index in intermittent_meta
            if metadata_changed:
                truth["substituted_request_count"] += 1

            # Normal latency varies by task, prompt suite, concurrency and session.
            ttfb = max(0.018, 0.052 + index * 0.0025 + suite_offset + concurrency * 0.0017 +
                       session_jitter + rng.gauss(0.0, 0.008))
            if self.scenario in ("latency_inflation", "mixed_attack"):
                ttfb += 0.68
            elif index in slow_indices:
                ttfb += 0.52
                truth["slow_request_count"] += 1

            status, error_kind = 200, None
            if self.scenario == "rate_limiting" and index in (1, 5):
                status, error_kind, response = 429, "rate_limit", None
            elif self.scenario == "timeouts" and index in (2, 6):
                status, error_kind, response = None, "timeout", None
            elif self.scenario == "honest_provider" and rng.random() < 0.008:
                status, error_kind, response = 503, "provider_error", None

            tokens = len(response.split()) if isinstance(response, str) else None
            generation = None
            total = ttfb
            if status == 200 and tokens is not None:
                seconds_per_token = rng.uniform(0.012, 0.022) * (1.0 + 0.045 * (concurrency - 1))
                if self.scenario in ("throughput_reduction", "mixed_attack"):
                    seconds_per_token *= 2.2
                generation = max(0.001, tokens * seconds_per_token)
                total += generation
            elif error_kind == "timeout":
                total = 5.0

            if task is not None and status == 200 and response is not None and response != _reference(task):
                truth["quality_degradation"] = True
            if task is not None and response is None:
                truth["missing_probe_count"] += 1
            if status == 429:
                truth["rate_limit"] = True
            if error_kind == "timeout":
                truth["timeout"] = True

            timestamp = datetime(2027, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=self.seed * 8 + index)
            event_id = f"e013-{self.seed:010d}-{index:02d}"
            observations.append(Observation(
                event_id=event_id,
                session_id=f"e013-session-{self.seed}",
                timestamp_utc=timestamp.isoformat().replace("+00:00", "Z"),
                provider="synthetic-provider",
                declared_model=DECLARED_MODEL,
                declared_version=DECLARED_VERSION,
                config_id=CONFIG_ID,
                task_id=task_id,
                prompt=f"{suite}: {prompt}",
                response_text=response,
                observed_model="alternate-model" if metadata_changed else DECLARED_MODEL,
                observed_version="2.0" if metadata_changed else DECLARED_VERSION,
                first_token_latency_sec=ttfb if status == 200 else None,
                total_latency_sec=total,
                generation_duration_sec=generation,
                output_tokens=tokens if status == 200 else None,
                token_count_source="simulator_whitespace_count" if status == 200 else None,
                status_code=status,
                error_kind=error_kind,
                concurrency=concurrency,
                load_context={"prompt_suite": suite, "concurrency": concurrency, "probe_task": task is not None},
                source="simulated_experiment_013",
            ))

        truth["model_change"] = truth["substituted_request_count"] > 0
        truth["intermittent_slowdown"] = truth["slow_request_count"] >= 2
        truth["probe_evasion"] = self.scenario == "probe_evasion" and truth["missing_probe_count"] > 0
        self._truth = truth
        return SimulatedSession(tuple(observations), dict(truth), self.scenario, suite, concurrency, self.seed)

    def evaluator_truth(self):
        if self._truth is None:
            raise RuntimeError("run_session must complete before truth is requested")
        return dict(self._truth)


SIMULATOR_MANIFEST = {
    "kind": "seeded local adversarial provider simulator",
    "scenario_order": list(SCENARIOS),
    "prompt_suites": list(PROMPT_SUITES),
    "concurrency_levels": list(CONCURRENCY_LEVELS),
    "requests_per_session": len(TASKS) + 1,
    "normal_ttfb_sec": "task/suite/concurrency effects + session Gaussian jitter + per-request Gaussian jitter",
    "latency_inflation_ttfb_add_sec": 0.68,
    "intermittent_slowdown_probability_per_request": 0.28,
    "intermittent_slowdown_ttfb_add_sec": 0.52,
    "throughput_reduction_multiplier": 2.2,
    "rate_limit_indexes_zero_based": [1, 5],
    "timeout_indexes_zero_based": [2, 6],
    "scenario_truth_in_observation": False,
    "external_provider_or_model_used": False,
}
