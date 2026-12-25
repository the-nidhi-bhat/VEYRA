"""Append a few deterministic Experiment 011 simulator sessions to a local ledger."""

from __future__ import annotations

from pathlib import Path
import tempfile

from evidence_ledger import EvidenceLedger
from experiment_011.monitoring import Experiment011Monitor, SessionTelemetryMonitor, build_behavior_reference
from experiment_011.simulator import SimulatedProvider


LEDGER_PATH = Path(tempfile.gettempdir()) / "veyra-experiment-011-demo" / "evidence_ledger.jsonl"


def run_demo(ledger_path=LEDGER_PATH):
    calibration = [SimulatedProvider("no_change_control", 81000 + i, i).run_session() for i in range(30)]
    telemetry = SessionTelemetryMonitor.calibrate(calibration)
    behavior = build_behavior_reference(calibration)
    monitor = Experiment011Monitor(telemetry, behavior)
    ledger = EvidenceLedger(ledger_path, create=True)
    output = []
    for index, scenario in enumerate(("no_change_control", "latency_inflation", "quality_degradation",
                                      "full_substitution", "rate_limit_spike", "timeout_increase")):
        provider = SimulatedProvider(scenario, 82000 + index, index)
        observations = provider.run_session()
        evaluated = monitor.evaluate_session(observations, ledger=ledger)
        output.append({"scenario_for_demo_only": scenario,
                       "evidence_status": evaluated["model_change_evidence"]["status"],
                       "alert_rules": [a["rule_id"] for a in evaluated["alerts"]],
                       "ledger": evaluated["ledger"]})
    return output


if __name__ == "__main__":
    for result in run_demo():
        print(result)
    print(f"Local private demo ledger: {LEDGER_PATH}")
    print("Start separately with: python -m experiment_011.dashboard")
