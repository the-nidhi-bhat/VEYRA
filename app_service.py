"""Application services shared by the VEYRA loopback UI and its tests."""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import threading
import uuid
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from evidence_ledger import EvidenceLedger
from experiment_012.crypto_signing import public_key_pem
from experiment_012.exporter import export_ledger
from experiment_012.verifier import VerificationFailure, verify_bundle
from experiment_013.judge_demo import run_case
from experiment_013.simulator import SCENARIOS
from monitoring_pipeline import MonitoringPipeline
from latency_monitor import load_baseline
from provider_adapters import MockProvider


MOCK_MODES = frozenset({"normal", "degraded_behavior", "throttled", "degraded_quality", "combined_degradation", "provider_error"})
EXPORT_FILES = frozenset({"evidence-bundle.zip", "trusted-public.pem", "independent-checkpoint.json"})


class VeyraApplication:
    """Own per-run services and temporary artifacts; never touches research ledgers."""

    def __init__(self, *, data_dir=None, external_provider=None, external_model=None):
        self._temporary = None
        if data_dir is None:
            self._temporary = tempfile.TemporaryDirectory(prefix="veyra-e014-")
            self.root = Path(self._temporary.name)
        else:
            self.root = Path(data_dir).expanduser().resolve()
            self.root.mkdir(parents=True, exist_ok=True)
        self.ledger_path = self.root / "evidence_ledger.jsonl"
        self.ledger = EvidenceLedger(self.ledger_path)
        self.external_provider = external_provider
        self.external_model = (external_model or "unspecified")[:128]
        self.signing_key = Ed25519PrivateKey.generate()
        self._guard = threading.RLock()
        self._pipelines = {}
        self._pipeline_provider = {}
        self._previous_configuration = {}
        self._monitor_sessions = {}
        self._demo_detector = None
        self._demo_truth = {}
        self._demo_artifacts = {}
        self._exports = {}
        self._closed = False
        self._restore_last_configurations()

    @property
    def external_enabled(self):
        return self.external_provider is not None

    def close(self):
        with self._guard:
            self._closed = True
            self._demo_truth.clear()
            if self._temporary is not None:
                self._temporary.cleanup()
                self._temporary = None

    def _restore_last_configurations(self):
        try:
            for record in self.ledger.read_verified_snapshot():
                details = record.get("details") if isinstance(record, dict) else None
                e014 = details.get("experiment_014") if isinstance(details, dict) else None
                event = e014.get("event") if isinstance(e014, dict) else None
                if isinstance(event, dict):
                    provider_id = event.get("provider_id")
                    config_id = event.get("config_id")
                    if isinstance(provider_id, str) and isinstance(config_id, str):
                        self._previous_configuration[provider_id] = config_id
        except Exception:
            # Status will report an unverified ledger and withhold these rows.
            self._previous_configuration.clear()

    def _provider(self, provider_id, mode="normal"):
        if provider_id == "mock":
            if mode not in MOCK_MODES:
                raise ValueError("unknown local provider mode")
            return MockProvider(mode), "DEMO-MOCK", "synthetic"
        if provider_id == "openai_compatible" and self.external_provider is not None:
            return self.external_provider, self.external_model, "external_http"
        raise ValueError("provider is not enabled")

    @staticmethod
    def _config_id(provider_id, provider, model):
        endpoint = getattr(provider, "endpoint", "")
        options = {
            "provider": provider_id,
            "model": model,
            "endpoint_sha256": hashlib.sha256(str(endpoint).encode("utf-8")).hexdigest() if endpoint else None,
            "streaming": bool(getattr(provider, "streaming", False)),
        }
        return hashlib.sha256(json.dumps(options, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

    def _pipeline(self, provider_id, config_id):
        with self._guard:
            if config_id in self._pipelines:
                return self._pipelines[config_id]
            baseline_path = self.root / "baselines" / (config_id + ".json")
            baseline = load_baseline(baseline_path) if baseline_path.exists() else None
            pipeline = MonitoringPipeline(
                self.ledger,
                baseline=baseline,
                store_previews=False,
                monitoring_version="014.1",
            )
            self._pipelines[config_id] = pipeline
            self._pipeline_provider[config_id] = provider_id
            return pipeline

    @staticmethod
    def _safe_alert(alert):
        evidence = alert.get("evidence") if isinstance(alert.get("evidence"), dict) else {}
        allowed = {
            "evaluated", "passed", "ttr", "threshold", "word_count", "min_words",
            "repetition_ratio", "max_repetition_ratio", "latency_sec", "threshold_sec",
            "baseline_median_sec", "baseline_mad_sec", "breach", "persistent",
            "recent_breach_count", "persistence_window", "persistence_min_breaches",
            "score", "dimension", "kind", "status_code", "explanation", "method",
        }
        safe_evidence = {
            key: value for key, value in evidence.items()
            if key in allowed and isinstance(value, (str, int, float, bool, type(None)))
        }
        rule_id = str(alert.get("rule_id", "ALERT"))[:100]
        category = str(alert.get("category", "unknown"))[:80]
        explanations = {
            "BEHAVIOR_PROMPT_INCONSISTENT": "The response did not overlap with the prompt terms. Prompt terms are withheld.",
            "PROVIDER_ERROR": "The provider request failed; inspect the sanitized status and error classification.",
        }
        message = explanations.get(rule_id)
        if message is None:
            message = str(alert.get("message", "Measured rule condition met."))[:500]
        return {
            "category": category,
            "rule_id": rule_id,
            "severity": str(alert.get("severity", "warning"))[:40],
            "message": message,
            "evidence": safe_evidence,
            "confidence_status": "rule-based signal; not a calibrated probability",
        }

    def calibrate(self, provider_id, *, mode="normal", external_confirmed=False):
        if provider_id == "openai_compatible" and not external_confirmed:
            raise PermissionError("external calibration requires explicit confirmation")
        provider, model, source = self._provider(provider_id, mode)
        config_id = self._config_id(provider_id, provider, model)
        pipeline = self._pipeline(provider_id, config_id)
        baseline_path = self.root / "baselines" / (config_id + ".json")
        with self._guard:
            baseline = pipeline.calibrate_baseline(
                provider,
                count=20,
                model_name=model,
                source=source,
                persist_path=baseline_path,
                configuration_id=config_id,
                provider_id=provider_id,
            )
        return {
            "provider_id": provider_id,
            "model": model,
            "configuration_id": config_id,
            "sample_count": baseline.get("sample_count", 0),
            "baseline": baseline,
            "note": "Calibration applies only to this provider/model/configuration. It does not attest model identity.",
        }

    def monitor(self, provider_id, prompt, *, mode="normal", model=None, external_confirmed=False):
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 4000:
            raise ValueError("prompt must contain 1 to 4000 characters")
        if "\x00" in prompt:
            raise ValueError("prompt contains a disallowed control character")
        if provider_id == "openai_compatible" and not external_confirmed:
            raise PermissionError("external request requires explicit confirmation")
        provider, default_model, source = self._provider(provider_id, mode)
        chosen_model = default_model if model is None else model
        if not isinstance(chosen_model, str) or not chosen_model.strip() or len(chosen_model) > 128 or any(ord(ch) < 32 for ch in chosen_model):
            raise ValueError("model must contain 1 to 128 printable characters")
        config_id = self._config_id(provider_id, provider, chosen_model)
        pipeline = self._pipeline(provider_id, config_id)
        with self._guard:
            previous = self._previous_configuration.get(provider_id)
            session_key = (provider_id, config_id)
            session = self._monitor_sessions.get(session_key)
            if session is None:
                session = {"session_id": uuid.uuid4().hex, "observation_count": 0}
                self._monitor_sessions[session_key] = session
            session["observation_count"] += 1
            outcome = pipeline.run_observation(
                provider,
                prompt,
                model_name=chosen_model,
                source=source,
                mode=mode if provider_id == "mock" else None,
                store_previews=False,
                configuration_id=config_id,
                previous_configuration_id=previous,
                provider_id=provider_id,
                provider_session_id=session["session_id"],
                session_sequence=session["observation_count"],
            )
            self._previous_configuration[provider_id] = config_id

        event = outcome["record"]["details"].get("experiment_014", {}).get("event", {})
        configuration_change = outcome["record"]["details"].get("experiment_014", {}).get("configuration_change_evidence", {})
        return {
            "request_id": outcome["observation_id"],
            "provider_session_id": session["session_id"],
            "session_sequence": session["observation_count"],
            "provider_id": provider_id,
            "provider": outcome["record"]["provider"],
            "claimed_model": chosen_model,
            "observed_model": event.get("observed_model"),
            "configuration_id": config_id,
            "configuration_change_evidence": configuration_change,
            "status_code": event.get("status_code"),
            "error": outcome.get("error"),
            "latency": outcome.get("latency"),
            "quality": outcome.get("quality"),
            "behavior": outcome.get("behavior"),
            "alerts": [self._safe_alert(alert) for alert in outcome.get("alerts", [])],
            "detector_versions": outcome["record"].get("details", {}).get("experiment_014", {}).get("detector_versions", {}),
            "observation_completeness": {
                "status_code_available": event.get("status_code") is not None,
                "first_token_latency_available": event.get("first_token_latency_sec") is not None,
                "output_token_count_available": event.get("output_tokens") is not None,
                "provider_reported_model_available": event.get("observed_model") is not None,
            },
            "telemetry": {
                "first_token_latency_sec": event.get("first_token_latency_sec"),
                "total_latency_sec": event.get("total_latency_sec"),
                "output_tokens": event.get("output_tokens"),
                "token_count_source": event.get("token_count_source"),
                "throughput_tps": event.get("throughput_tps"),
                "status_code": event.get("status_code"),
                "request_id": event.get("request_id"),
            },
            "response_text": outcome.get("response_text", "")[:12_000],
            "calibrated": pipeline.baseline is not None,
            "source": source,
        }

    @staticmethod
    def _safe_record(record):
        details = record.get("details") if isinstance(record.get("details"), dict) else {}
        e014 = details.get("experiment_014") if isinstance(details.get("experiment_014"), dict) else {}
        event = e014.get("event") if isinstance(e014.get("event"), dict) else {}
        alerts = e014.get("alerts") if isinstance(e014.get("alerts"), list) else details.get("alerts", [])
        summary = e014.get("session_summary") or {}
        change = summary.get("model_change_evidence") if isinstance(summary, dict) else None
        assessment = change.get("status") if isinstance(change, dict) else None
        if assessment not in ("change evidence detected", "no change evidence detected"):
            assessment = "insufficient evidence"
        quality = details.get("quality")
        passed = quality.get("passed") if isinstance(quality, dict) and quality.get("evaluated") else None
        safe_alerts = [VeyraApplication._safe_alert(alert) for alert in alerts if isinstance(alert, dict)]
        detector_versions = e014.get("detector_versions") if isinstance(e014.get("detector_versions"), dict) else {}
        return {
            "observation_id": record.get("observation_id"),
            "provider_session_id": event.get("provider_session_id"),
            "session_sequence": event.get("session_sequence"),
            "timestamp_utc": record.get("timestamp_utc"),
            "provider": record.get("provider"),
            "claimed_model": record.get("claimed_model"),
            "latency_sec": record.get("latency_sec"),
            "source": record.get("source"),
            "observed_model": event.get("observed_model"),
            "configuration_id": event.get("config_id"),
            "first_token_latency_sec": event.get("first_token_latency_sec"),
            "output_tokens": event.get("output_tokens"),
            "throughput_tps": event.get("throughput_tps"),
            "status_code": event.get("status_code"),
            "error_kind": event.get("error_kind"),
            "detector_versions": detector_versions,
            "alerts": safe_alerts,
            "quality_passed": passed if isinstance(passed, bool) else None,
            "change_assessment": assessment,
        }

    def status(self):
        try:
            records = self.ledger.read_verified_snapshot()
        except Exception:
            return {
                "verified": False,
                "verification_note": "Ledger verification failed; persisted records are withheld.",
                "observation_count": None,
                "alert_count": None,
                "recent": [],
                "last_successful": None,
                "sessions": [],
                "session_count": None,
                "providers": [],
                "demo_scenarios": sorted(SCENARIOS),
            }
        safe = [self._safe_record(record) for record in records]
        alerts = [alert for record in safe for alert in record["alerts"]]
        last_successful = next((record for record in reversed(safe)
                                if not record.get("error_kind") and record.get("latency_sec") is not None), None)
        session_index = {}
        for record in safe:
            session_id = record.get("provider_session_id")
            if not isinstance(session_id, str) or not session_id:
                continue
            session = session_index.setdefault(session_id, {
                "session_id": session_id,
                "provider": record.get("provider"),
                "claimed_model": record.get("claimed_model"),
                "configuration_id": record.get("configuration_id"),
                "started_at": record.get("timestamp_utc"),
                "last_observation_at": record.get("timestamp_utc"),
                "observation_count": 0,
                "last_sequence": None,
            })
            session["observation_count"] += 1
            session["last_sequence"] = record.get("session_sequence")
            session["last_observation_at"] = record.get("timestamp_utc")
        sessions = sorted(session_index.values(), key=lambda item: item["last_observation_at"] or "", reverse=True)
        providers = [{"id": "mock", "model": "DEMO-MOCK", "enabled": True, "calibrated": any(
            self._pipeline_provider.get(key) == "mock" and pipeline.baseline is not None
            for key, pipeline in self._pipelines.items()
        )}]
        if self.external_enabled:
            providers.append({"id": "openai_compatible", "model": self.external_model, "enabled": True,
                              "calibrated": any(
                                  self._pipeline_provider.get(key) == "openai_compatible" and pipeline.baseline is not None
                                  for key, pipeline in self._pipelines.items()
                              )})
        return {
            "verified": True,
            "verification_note": "Local HMAC chain and adjacent anchor verified; independent custody is not established.",
            "observation_count": len(records),
            "alert_count": len(alerts),
            "recent": list(reversed(safe[-50:])),
            "last_successful": last_successful,
            "sessions": sessions[:50],
            "session_count": len(sessions),
            "alerts": list(reversed(alerts[-100:])),
            "providers": providers,
            "demo_scenarios": sorted(SCENARIOS),
            "external_calls_enabled": self.external_enabled,
        }

    def _get_demo_detector(self):
        with self._guard:
            if self._demo_detector is None:
                from experiment_013.judge_demo import calibrate_detector
                self._demo_detector = calibrate_detector()
            return self._demo_detector

    def run_demo(self, *, scenario=None, randomize=False, seed=None):
        if randomize and scenario is not None:
            raise ValueError("choose a scenario or randomize, not both")
        if not randomize and scenario not in SCENARIOS:
            raise ValueError("unknown simulator scenario")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2_147_483_647):
            raise ValueError("seed is out of range")
        result = run_case(
            self._get_demo_detector(),
            scenario,
            randomize=randomize,
            output_root=self.root / "demo_artifacts",
            seed=seed,
        )
        run_id = result["run_id"]
        self._demo_truth[run_id] = {
            "scenario": result["scenario"],
            "seed": result["seed"],
            "ground_truth": result["ground_truth"],
            "prompt_suite": result["prompt_suite"],
            "concurrency": result["concurrency"],
        }
        self._demo_artifacts[run_id] = self.root / "demo_artifacts" / run_id
        return {
            "run_id": run_id,
            "analysis": result["analysis"],
            "observations": result["observations"],
            "evidence": result["evidence"],
            "valid_verification": result["valid_verification"],
            "tampered_exit_code": result["tampered_exit_code"],
            "tampered_verification": result["tampered_verification"],
            "prompt_suite": result["prompt_suite"],
            "concurrency": result["concurrency"],
            "downloads": [
                {"label": "Portable evidence bundle (.zip)", "url": f"/artifacts/{run_id}/evidence-bundle.zip"},
                {"label": "Trusted public key", "url": f"/artifacts/{run_id}/trusted-public.pem"},
                {"label": "Independent checkpoint", "url": f"/artifacts/{run_id}/independent-checkpoint.json"},
            ],
        }

    def reveal_demo_truth(self, run_id):
        if run_id not in self._demo_truth:
            raise ValueError("demo session is unavailable")
        return dict(self._demo_truth[run_id])

    def demo_artifact(self, run_id, filename):
        if filename not in EXPORT_FILES or run_id not in self._demo_artifacts:
            raise FileNotFoundError("artifact not found")
        path = self._demo_artifacts[run_id] / filename
        if not path.is_file() or path.is_symlink():
            raise FileNotFoundError("artifact not found")
        return path

    def export_evidence(self):
        export_id = uuid.uuid4().hex
        folder = self.root / "exports" / export_id
        folder.mkdir(parents=True, exist_ok=False)
        bundle = folder / "evidence-bundle"
        public_key = folder / "trusted-public.pem"
        checkpoint = folder / "independent-checkpoint.json"
        public_key.write_bytes(public_key_pem(self.signing_key.public_key()))
        result = export_ledger(self.ledger_path, self.signing_key, bundle, checkpoint_copy_path=checkpoint)
        verification = verify_bundle(bundle, public_key, checkpoint)
        zip_path = folder / "evidence-bundle.zip"
        with zipfile.ZipFile(zip_path, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(bundle.iterdir()):
                if path.is_symlink() or not path.is_file():
                    raise ValueError("export contains an unexpected filesystem entry")
                archive.write(path, arcname="evidence-bundle/" + path.name)
        self._exports[export_id] = {
            "bundle": bundle,
            "public_key": public_key,
            "checkpoint": checkpoint,
            "zip": zip_path,
        }
        return {
            "export_id": export_id,
            "verification": verification,
            "downloads": [
                {"label": "Portable evidence bundle (.zip)", "url": f"/artifacts/{export_id}/evidence-bundle.zip"},
                {"label": "Trusted public key", "url": f"/artifacts/{export_id}/trusted-public.pem"},
                {"label": "Independent checkpoint", "url": f"/artifacts/{export_id}/independent-checkpoint.json"},
            ],
            "trust_note": verification["trust_note"],
            "private_key_exposed": False,
            "record_count": result["record_count"],
        }

    def verify_export(self, export_id):
        value = self._exports.get(export_id)
        if value is None:
            raise ValueError("export is unavailable")
        try:
            return verify_bundle(value["bundle"], value["public_key"], value["checkpoint"])
        except VerificationFailure as exc:
            return {"verified": False, "code": exc.code}

    def tamper_export_copy(self, export_id):
        value = self._exports.get(export_id)
        if value is None:
            raise ValueError("export is unavailable")
        copy_dir = value["bundle"].parent / "tampered-copy"
        if copy_dir.exists():
            raise ValueError("tampered copy already exists")
        shutil.copytree(value["bundle"], copy_dir)
        record_path = copy_dir / "records.jsonl"
        lines = record_path.read_bytes().splitlines()
        if not lines:
            raise ValueError("bundle contains no records")
        record = json.loads(lines[0])
        old = record["measurements"].get("total_latency_seconds")
        record["measurements"]["total_latency_seconds"] = "1" if old is None else str(float(old) + 1.0)
        lines[0] = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        record_path.write_bytes(b"\n".join(lines) + b"\n")
        try:
            verify_bundle(copy_dir, value["public_key"], value["checkpoint"])
        except VerificationFailure as exc:
            return {"verified": False, "code": exc.code, "original_unchanged": True}
        raise RuntimeError("tampered copy unexpectedly verified")

    def export_artifact(self, export_id, filename):
        if filename not in EXPORT_FILES:
            raise FileNotFoundError("artifact not found")
        value = self._exports.get(export_id)
        if value is None:
            raise FileNotFoundError("artifact not found")
        key = {
            "evidence-bundle.zip": "zip",
            "trusted-public.pem": "public_key",
            "independent-checkpoint.json": "checkpoint",
        }[filename]
        path = value[key]
        if not path.is_file() or path.is_symlink():
            raise FileNotFoundError("artifact not found")
        return path
