"""Tests for provider adapters (loopback HTTP server only; no external calls)."""
import hashlib
import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from evidence_ledger import EvidenceLedger
from fingerprinting import BehavioralFingerprinter
from latency_monitor import build_baseline
from monitoring_pipeline import MonitoringPipeline
from provider_adapters import (
    HttpProviderAdapter,
    MockProvider,
    ProviderError,
)
from quality_monitor import QUALITY_PROBES, ResponseQualityMonitor

FACTUAL_PROMPT = QUALITY_PROBES["factual_photosynthesis"]["prompt"]
MISSING_KEY_ENV = "PS7_TEST_UNSET_KEY_ENV_7F3A"
TEST_KEY_ENV = "PS7_TEST_API_KEY_ENV"


class LoopbackHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002 - silence test server logs
        pass

    def _send(self, status, body, content_type="application/json", extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b""
        self.server.requests.append(
            {
                "path": self.path,
                "body": raw,
                "headers": {k.lower(): v for k, v in self.headers.items()},
            }
        )
        try:
            if self.path == "/error":
                body = b'{"error": "secret-body-value"}'
                self._send(500, body)
            elif self.path == "/rate-limit":
                self._send(429, b"provider detail must not be forwarded")
            elif self.path == "/badjson":
                self._send(200, b"not-json-secret-body")
            elif self.path == "/wrongshape":
                self._send(200, b'{"unexpected": "shape-secret-body"}')
            elif self.path == "/nousage":
                body = json.dumps(
                    {
                        "model": "test-model",
                        "choices": [{"message": {"content": "no usage response"}}],
                    }
                ).encode("utf-8")
                self._send(200, body)
            elif self.path == "/redirect":
                self._send(302, b"", extra_headers={"Location": "/ok"})
            elif self.path == "/slow":
                time.sleep(0.5)
                body = json.dumps(
                    {
                        "model": "slow-model",
                        "choices": [{"message": {"content": "late response"}}],
                        "usage": {"total_tokens": 2},
                    }
                ).encode("utf-8")
                self._send(200, body)
            elif self.path == "/stream":
                body = b"".join([
                    b'data: {"choices":[{"delta":{"content":"stream "}}]}\n\n',
                    b'data: {"choices":[{"delta":{"content":"response"}}]}\n\n',
                    b'data: {"choices":[],"usage":{"total_tokens":4}}\n\n',
                    b"data: [DONE]\n\n",
                ])
                self._send(200, body, content_type="text/event-stream", extra_headers={"X-Request-ID": "local-server-id"})
            elif self.path == "/retry-once":
                self.server.retry_requests += 1
                if self.server.retry_requests == 1:
                    self._send(503, b"untrusted provider body")
                else:
                    body = json.dumps({
                        "model": "test-model",
                        "choices": [{"message": {"content": "retry succeeded"}}],
                        "usage": {"total_tokens": 2},
                    }).encode("utf-8")
                    self._send(200, body)
            else:
                body = json.dumps(
                    {
                        "model": "test-model",
                        "choices": [{"message": {"content": "loopback ok response"}}],
                        "usage": {"total_tokens": 7},
                    }
                ).encode("utf-8")
                self._send(200, body)
        except OSError:
            # Client disconnected early (e.g., timeout test); suppress noise.
            pass


class ProviderAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), LoopbackHandler)
        cls.server.requests = []
        cls.server.retry_requests = 0
        cls.port = cls.server.server_address[1]
        cls.base_url = "http://127.0.0.1:%d" % cls.port
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
        )
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.server.requests.clear()
        self.server.retry_requests = 0

    def test_mock_requires_no_api_key(self):
        # The mock needs no API key environment variable and makes no calls.
        provider = MockProvider("normal")
        self.assertEqual(provider.provider_name, "SyntheticMock")
        self.assertEqual(MockProvider.provider_name, "SyntheticMock")

        started = time.perf_counter()
        result = provider.generate(FACTUAL_PROMPT, "DEMO-MOCK")
        elapsed = time.perf_counter() - started
        self.assertEqual(
            set(result.keys()), {"model", "response_text", "latency_sec", "tokens_used"}
        )
        self.assertEqual(result["model"], "DEMO-MOCK")
        self.assertGreaterEqual(result["latency_sec"], 0.05)
        self.assertLess(elapsed, 2.0)
        self.assertEqual(
            result["tokens_used"], len(result["response_text"].split())
        )

        behavior = BehavioralFingerprinter().evaluate_behavior(
            result["response_text"], prompt=FACTUAL_PROMPT
        )
        self.assertEqual(behavior["is_anomaly"], 0)
        self.assertEqual(behavior["rules_triggered"], [])
        quality = ResponseQualityMonitor().evaluate(
            FACTUAL_PROMPT, result["response_text"]
        )
        self.assertTrue(quality["evaluated"])
        self.assertIs(quality["passed"], True)
        self.assertEqual(quality["score"], 1.0)

        # Legacy prompt path remains recognized for existing demo/integration code.
        legacy = provider.generate("Photosynthesis", "DEMO-MOCK")
        self.assertEqual(
            ResponseQualityMonitor().evaluate_correctness(
                "Photosynthesis", legacy["response_text"]
            ),
            1.0,
        )
        legacy_behavior = BehavioralFingerprinter().evaluate_behavior(
            legacy["response_text"], prompt="Photosynthesis"
        )
        self.assertEqual(legacy_behavior["is_anomaly"], 0)

        # ProviderError contract and sanitized dictionary shape.
        error = ProviderError("sample_kind", "sample message", status_code=503)
        self.assertEqual(error.kind, "sample_kind")
        self.assertEqual(error.message, "sample message")
        self.assertEqual(error.status_code, 503)
        self.assertEqual(str(error), "sample message")
        self.assertEqual(
            error.as_dict(),
            {"kind": "sample_kind", "message": "sample message", "status_code": 503},
        )
        self.assertEqual(
            ProviderError("other", "msg").as_dict(),
            {"kind": "other", "message": "msg", "status_code": None},
        )

        for mode in (
            "normal",
            "degraded_behavior",
            "throttled",
            "degraded_quality",
            "combined_degradation",
            "provider_error",
        ):
            self.assertEqual(MockProvider(mode).provider_name, "SyntheticMock")

    def test_external_call_blocked_without_explicit_approval(self):
        adapter = HttpProviderAdapter(
            self.base_url + "/v1/chat/completions",
            model_name="test-model",
        )
        self.assertFalse(adapter.approved)
        with self.assertRaises(ProviderError) as ctx:
            adapter.generate("hello", "test-model")
        self.assertEqual(ctx.exception.kind, "approval_required")
        self.assertIn("approved=True", ctx.exception.message)
        self.assertIn("no request was sent", ctx.exception.message)
        self.assertIsNone(ctx.exception.status_code)
        self.assertEqual(self.server.requests, [])
        self.assertEqual(
            ctx.exception.as_dict(),
            {
                "kind": "approval_required",
                "message": (
                    "External HTTP provider calls require explicit approval "
                    "(approved=True); no request was sent."
                ),
                "status_code": None,
            },
        )

        # Approval refusal happens before any API-key environment access.
        old = os.environ.pop(MISSING_KEY_ENV, None)
        try:
            blocked = HttpProviderAdapter(
                self.base_url + "/v1/chat/completions",
                model_name="test-model",
                api_key_env=MISSING_KEY_ENV,
                approved=False,
            )
            with self.assertRaises(ProviderError) as missing_ctx:
                blocked.generate("hello", "test-model")
            self.assertEqual(missing_ctx.exception.kind, "approval_required")
            self.assertEqual(self.server.requests, [])
        finally:
            if old is not None:
                os.environ[MISSING_KEY_ENV] = old

    def test_http_adapter_roundtrip_local_server(self):
        adapter = HttpProviderAdapter(
            self.base_url + "/v1/chat/completions",
            model_name="test-model",
            timeout_sec=5.0,
            approved=True,
        )
        result = adapter.generate("Hello loopback", None)
        self.assertEqual(result["response_text"], "loopback ok response")
        self.assertEqual(result["tokens_used"], 7)
        self.assertEqual(result["model"], "test-model")
        self.assertEqual(result["provider_name"], "HttpProvider")
        self.assertGreaterEqual(result["latency_sec"], 0.0)
        self.assertLess(result["latency_sec"], 5.0)

        self.assertEqual(len(self.server.requests), 1)
        seen = self.server.requests[0]
        self.assertEqual(seen["path"], "/v1/chat/completions")
        payload = json.loads(seen["body"].decode("utf-8"))
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(payload["messages"], [{"role": "user", "content": "Hello loopback"}])
        self.assertEqual(payload["temperature"], 0)
        self.assertEqual(seen["headers"].get("content-type"), "application/json")
        self.assertNotIn("authorization", seen["headers"])

        # Configured custom headers and environment-supplied key are sent.
        os.environ[TEST_KEY_ENV] = "super-secret-token-value"
        try:
            authed = HttpProviderAdapter(
                self.base_url + "/v1/chat/completions",
                model_name="test-model",
                api_key_env=TEST_KEY_ENV,
                headers={"X-Custom-Header": "custom-value"},
                approved=True,
            )
            authed_result = authed.generate("Authed prompt", "override-model")
            self.assertEqual(authed_result["response_text"], "loopback ok response")
            self.assertEqual(authed_result["model"], "override-model")
            seen_authed = self.server.requests[-1]
            self.assertEqual(seen_authed["headers"].get("x-custom-header"), "custom-value")
            self.assertEqual(
                seen_authed["headers"].get("authorization"),
                "Bearer super-secret-token-value",
            )
            self.assertEqual(
                json.loads(seen_authed["body"].decode("utf-8"))["model"],
                "override-model",
            )
        finally:
            os.environ.pop(TEST_KEY_ENV, None)

        # Responses without usable usage counts fall back to whitespace words.
        custom = HttpProviderAdapter(
            self.base_url + "/nousage",
            model_name="test-model",
            approved=True,
            response_parser=lambda data: data["choices"][0]["message"]["content"],
        )
        custom_result = custom.generate("Hello again", None)
        self.assertEqual(custom_result["response_text"], "no usage response")
        self.assertEqual(custom_result["tokens_used"], 3)

    def test_http_adapter_propagates_request_correlation_id(self):
        request_id = "e014-local-request-123"
        adapter = HttpProviderAdapter(self.base_url + "/ok", approved=True)
        result = adapter.generate("short prompt", "test-model", request_id=request_id)
        self.assertEqual(result["request_id"], request_id)
        self.assertEqual(self.server.requests[-1]["headers"]["x-request-id"], request_id)
        self.assertEqual(result["status_code"], 200)

    def test_openai_sse_stream_tracks_first_token_and_usage(self):
        adapter = HttpProviderAdapter(self.base_url + "/stream", approved=True, streaming=True)
        result = adapter.generate("short prompt", "test-model", request_id="stream-test")
        self.assertEqual(result["response_text"], "stream response")
        self.assertEqual(result["tokens_used"], 4)
        self.assertEqual(result["token_count_source"], "provider_usage")
        self.assertIsNotNone(result["first_token_latency_sec"])
        self.assertGreaterEqual(result["generation_duration_sec"], 0)
        self.assertEqual(result["provider_request_id"], "local-server-id")
        self.assertTrue(json.loads(self.server.requests[-1]["body"])["stream"])

    def test_bounded_retry_is_opt_in_and_does_not_expose_error_body(self):
        adapter = HttpProviderAdapter(
            self.base_url + "/retry-once", approved=True, max_retries=1, retry_backoff_sec=0
        )
        result = adapter.generate("short prompt", "test-model", request_id="retry-test")
        self.assertEqual(self.server.retry_requests, 2)
        self.assertEqual(result["retry_count"], 1)
        self.assertEqual(result["response_text"], "retry succeeded")
        self.assertNotIn("untrusted provider body", str(result))

    def test_http_adapter_bounds_request_payload(self):
        adapter = HttpProviderAdapter(
            self.base_url + "/ok", approved=True, max_request_bytes=80
        )
        with self.assertRaises(ProviderError) as caught:
            adapter.generate("x" * 200, "test-model")
        self.assertEqual(caught.exception.kind, "request_too_large")
        self.assertEqual(self.server.requests, [])

    def test_monitoring_pipeline_records_safe_provider_telemetry(self):
        with tempfile.TemporaryDirectory() as temp:
            ledger = EvidenceLedger(Path(temp) / "ledger.jsonl")
            pipeline = MonitoringPipeline(ledger, store_previews=False, monitoring_version="014.1")
            adapter = HttpProviderAdapter(self.base_url + "/ok", approved=True, streaming=True)
            outcome = pipeline.run_observation(
                adapter,
                "A private test prompt",
                model_name="claimed-model",
                source="external_http",
                configuration_id="sha256:fixture-configuration",
                store_previews=False,
            )
            event = outcome["record"]["details"]["experiment_014"]["event"]
            self.assertEqual(event["declared_model"], "claimed-model")
            self.assertEqual(event["observed_model"], "test-model")
            self.assertEqual(event["status_code"], 200)
            self.assertEqual(event["request_id"], outcome["observation_id"])
            self.assertNotIn("prompt_preview", outcome["record"]["details"])
            self.assertNotIn("response_preview", outcome["record"]["details"])
            self.assertTrue(ledger.verify_chain()[0])

    def test_rate_limit_has_stable_error_category(self):
        adapter = HttpProviderAdapter(self.base_url + "/rate-limit", approved=True)
        with self.assertRaises(ProviderError) as caught:
            adapter.generate("short prompt", "test-model")
        self.assertEqual(caught.exception.kind, "rate_limit")
        self.assertEqual(caught.exception.status_code, 429)
        self.assertNotIn("provider detail", str(caught.exception))

    def test_timeout_enforced(self):
        adapter = HttpProviderAdapter(
            self.base_url + "/slow",
            model_name="slow-model",
            timeout_sec=0.15,
            approved=True,
        )
        started = time.perf_counter()
        with self.assertRaises(ProviderError) as ctx:
            adapter.generate("slow prompt", "slow-model")
        elapsed = time.perf_counter() - started
        self.assertEqual(ctx.exception.kind, "timeout")
        self.assertEqual(ctx.exception.message, "Request timed out after 0.15 seconds")
        self.assertIsNone(ctx.exception.status_code)
        self.assertLess(elapsed, 2.0)
        self.assertEqual(len(self.server.requests), 1)

    def test_errors_sanitized_and_provider_alert_emitted(self):
        secret_value = "super-secret-token-value"
        remote_body_secret = "secret-body-value"
        os.environ[TEST_KEY_ENV] = secret_value
        try:
            adapter = HttpProviderAdapter(
                self.base_url + "/error",
                model_name="error-model",
                api_key_env=TEST_KEY_ENV,
                approved=True,
            )
            with self.assertRaises(ProviderError) as ctx:
                adapter.generate("hello", "error-model")
            error = ctx.exception
            self.assertEqual(error.kind, "http_error")
            self.assertEqual(error.status_code, 500)
            self.assertEqual(error.message, "HTTP 500 from provider")
            self.assertNotIn(secret_value, error.message)
            self.assertNotIn(remote_body_secret, error.message)
            self.assertNotIn("Authorization", error.message)
            self.assertEqual(
                error.as_dict(),
                {
                    "kind": "http_error",
                    "message": "HTTP 500 from provider",
                    "status_code": 500,
                },
            )
            self.assertEqual(len(self.server.requests), 1)

            # Missing API key is refused before any network request is sent.
            old = os.environ.pop(MISSING_KEY_ENV, None)
            try:
                missing = HttpProviderAdapter(
                    self.base_url + "/v1/chat/completions",
                    model_name="error-model",
                    api_key_env=MISSING_KEY_ENV,
                    approved=True,
                )
                before = len(self.server.requests)
                with self.assertRaises(ProviderError) as missing_ctx:
                    missing.generate("hello", "error-model")
                self.assertEqual(missing_ctx.exception.kind, "missing_api_key")
                self.assertIn(MISSING_KEY_ENV, missing_ctx.exception.message)
                self.assertNotIn(secret_value, missing_ctx.exception.message)
                self.assertEqual(len(self.server.requests), before)
            finally:
                if old is not None:
                    os.environ[MISSING_KEY_ENV] = old

            # Provider error flows through the pipeline into a persisted alert.
            with tempfile.TemporaryDirectory() as tmp:
                ledger = EvidenceLedger(Path(tmp) / "ledger.jsonl")
                pipeline = MonitoringPipeline(
                    ledger, baseline=build_baseline([0.1, 0.101, 0.099])
                )
                outcome = pipeline.run_observation(
                    MockProvider("provider_error"),
                    FACTUAL_PROMPT,
                    model_name="DEMO-MOCK",
                    mode="provider_error",
                )
                self.assertEqual(
                    outcome["error"]["kind"], "simulated_provider_failure"
                )
                self.assertEqual(len(outcome["alerts"]), 1)
                alert = outcome["alerts"][0]
                self.assertEqual(alert["category"], "provider_error")
                self.assertEqual(alert["rule_id"], "PROVIDER_ERROR")
                self.assertEqual(alert["observation_id"], outcome["observation_id"])
                record = outcome["record"]
                self.assertEqual(record["alert_status"], 1)
                self.assertEqual(record["details"]["alerts"], outcome["alerts"])
                self.assertIn("PROVIDER_ERROR", record["details"]["alert_rules"])
                self.assertEqual(record["details"]["error"], outcome["error"])
                self.assertEqual(
                    record["response_hash"], hashlib.sha256(b"").hexdigest()
                )
                self.assertTrue(ledger.verify_chain()[0])

                # Sanitized HTTP failure through pipeline stores no secrets/body.
                real_outcome = pipeline.run_observation(
                    adapter,
                    "hello over http",
                    model_name="error-model",
                    source="real",
                )
                self.assertEqual(real_outcome["error"]["kind"], "http_error")
                self.assertEqual(real_outcome["error"]["status_code"], 500)
                self.assertEqual(
                    [a["rule_id"] for a in real_outcome["alerts"]], ["PROVIDER_ERROR"]
                )
                raw_ledger = ledger.filepath.read_text("utf-8")
                self.assertNotIn(secret_value, raw_ledger)
                self.assertNotIn(remote_body_secret, raw_ledger)
                self.assertNotIn("Bearer", raw_ledger)
                self.assertTrue(ledger.verify_chain()[0])
        finally:
            os.environ.pop(TEST_KEY_ENV, None)

    def test_http_adapter_invalid_json_and_endpoint_validation(self):
        bad = HttpProviderAdapter(self.base_url + "/badjson", approved=True)
        with self.assertRaises(ProviderError) as bad_ctx:
            bad.generate("prompt", "model")
        self.assertEqual(bad_ctx.exception.kind, "invalid_response")
        self.assertNotIn("secret-body", bad_ctx.exception.message)

        wrong = HttpProviderAdapter(self.base_url + "/wrongshape", approved=True)
        with self.assertRaises(ProviderError) as wrong_ctx:
            wrong.generate("prompt", "model")
        self.assertEqual(wrong_ctx.exception.kind, "invalid_response")
        self.assertNotIn("shape-secret-body", wrong_ctx.exception.message)

        too_small = HttpProviderAdapter(
            self.base_url + "/ok", approved=True, max_response_bytes=10
        )
        with self.assertRaises(ProviderError) as small_ctx:
            too_small.generate("prompt", "model")
        self.assertEqual(small_ctx.exception.kind, "response_too_large")

        redirect = HttpProviderAdapter(self.base_url + "/redirect", approved=True)
        before = len(self.server.requests)
        with self.assertRaises(ProviderError) as redirect_ctx:
            redirect.generate("prompt", "model")
        self.assertEqual(redirect_ctx.exception.kind, "http_error")
        self.assertEqual(redirect_ctx.exception.status_code, 302)
        self.assertEqual(len(self.server.requests), before + 1)
        self.assertEqual(self.server.requests[-1]["path"], "/redirect")

        for kwargs in (
            {"endpoint": "ftp://127.0.0.1/x"},
            {"endpoint": "not-a-url"},
            {"endpoint": "http://user:pass@127.0.0.1:8000/x"},
            {"endpoint": "http:///nohost"},
            {"endpoint": ""},
            {"endpoint": self.base_url + "/x", "timeout_sec": 0},
            {"endpoint": self.base_url + "/x", "timeout_sec": -1},
            {"endpoint": self.base_url + "/x", "timeout_sec": float("nan")},
            {"endpoint": self.base_url + "/x", "max_response_bytes": 0},
        ):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                HttpProviderAdapter(**kwargs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
