import http.client
import json
import socket
import threading

import pytest

from app_service import VeyraApplication
from veyra_app import create_server


@pytest.fixture
def application(tmp_path):
    app = VeyraApplication(data_dir=tmp_path)
    yield app
    app.close()


@pytest.fixture
def running_server(application):
    server = create_server(application, port=0)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def request(server, method, path, body=None, headers=None):
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=30)
    request_headers = dict(headers or {})
    payload = None
    if body is not None:
        payload = json.dumps(body).encode("utf-8") if isinstance(body, dict) else body
        request_headers.setdefault("Content-Type", "application/json")
    connection.request(method, path, body=payload, headers=request_headers)
    response = connection.getresponse()
    data = response.read()
    result = (response.status, dict(response.getheaders()), data)
    connection.close()
    return result


def test_local_monitor_persists_safe_telemetry_and_detects_profile_change(application):
    first = application.monitor("mock", "Summarize a simple topic.")
    assert first["request_id"]
    assert first["source"] == "synthetic"
    second = application.monitor("mock", "Summarize a simple topic.", model="different-claim")
    assert second["configuration_change_evidence"]["changed"] is True
    assert second["configuration_change_evidence"]["recalibration_required"] is True
    third = application.monitor("mock", "A related request.", model="different-claim")
    assert second["provider_session_id"] != first["provider_session_id"]
    assert third["provider_session_id"] == second["provider_session_id"]
    assert third["session_sequence"] == 2
    status = application.status()
    assert status["verified"] is True
    assert status["observation_count"] == 3
    assert status["session_count"] == 2
    assert status["last_successful"]["observation_id"] == third["request_id"]
    raw = application.ledger_path.read_text(encoding="utf-8")
    assert "Summarize a simple topic." not in raw
    assert first["response_text"]


def test_alert_projection_withholds_prompt_terms_and_labels_confidence():
    safe = VeyraApplication._safe_alert({
        "category": "behavioral_anomaly",
        "rule_id": "BEHAVIOR_PROMPT_INCONSISTENT",
        "severity": "warning",
        "message": "prompt keywords=['account-number-9081']",
        "evidence": {"keywords": ["account-number-9081"], "ttr": 0.25, "threshold": 0.4},
    })
    assert "account-number-9081" not in json.dumps(safe)
    assert safe["evidence"] == {"ttr": 0.25, "threshold": 0.4}
    assert "not a calibrated probability" in safe["confidence_status"]


def test_signed_export_verifies_and_tamper_test_changes_only_copy(application):
    application.monitor("mock", "Check evidence export.")
    exported = application.export_evidence()
    assert exported["verification"]["verified"] is True
    assert exported["private_key_exposed"] is False
    assert application.verify_export(exported["export_id"])["verified"] is True
    tampered = application.tamper_export_copy(exported["export_id"])
    assert tampered["verified"] is False
    assert tampered["original_unchanged"] is True
    assert application.verify_export(exported["export_id"])["verified"] is True


def test_status_withholds_records_when_ledger_verification_fails(application):
    application.monitor("mock", "A local observation.")
    with application.ledger_path.open("ab") as stream:
        stream.write(b"not-a-valid-record\n")
    status = application.status()
    assert status["verified"] is False
    assert status["recent"] == []
    assert status["observation_count"] is None


def test_demo_keeps_truth_out_of_initial_result(application):
    result = application.run_demo(scenario="honest_provider", seed=814001)
    assert "ground_truth" not in result
    assert result["valid_verification"]["verified"] is True
    assert result["tampered_verification"]["verified"] is False
    truth = application.reveal_demo_truth(result["run_id"])
    assert truth["scenario"] == "honest_provider"
    assert truth["seed"] == 814001


def test_http_serves_local_app_and_enforces_origin_and_payload_limits(running_server):
    status, headers, body = request(running_server, "GET", "/")
    assert status == 200
    assert b"VEYRA" in body
    assert "Content-Security-Policy" in headers
    assert "script-src 'self'" in headers["Content-Security-Policy"]

    status, _, body = request(running_server, "GET", "/api/status")
    assert status == 200 and json.loads(body)["verified"] is True

    status, _, body = request(
        running_server,
        "POST",
        "/api/monitor",
        {"provider_id": "mock", "prompt": "safe local test"},
        {"Origin": "https://attacker.invalid"},
    )
    assert status == 403
    assert "same-origin" in json.loads(body)["error"]

    status, _, body = request(
        running_server,
        "POST",
        "/api/monitor",
        b"{" + b" " * 8200 + b"}",
        {"Content-Type": "application/json"},
    )
    assert status == 400
    assert "8192" in json.loads(body)["error"]

    status, _, _ = request(running_server, "GET", "/artifacts/../../.env")
    assert status == 404


def test_http_demo_route_withholds_truth_until_reveal(running_server):
    status, _, body = request(
        running_server,
        "POST",
        "/api/demo/run",
        {"scenario": "honest_provider", "seed": 814002},
    )
    assert status == 200
    result = json.loads(body)
    assert "ground_truth" not in result
    status, _, body = request(
        running_server,
        "POST",
        "/api/demo/reveal",
        {"run_id": result["run_id"]},
    )
    assert status == 200
    assert json.loads(body)["scenario"] == "honest_provider"


def test_http_server_returns_503_when_request_capacity_is_reached():
    entered = threading.Event()
    release = threading.Event()

    class BlockingApplication:
        def monitor(self, *_args, **_kwargs):
            entered.set()
            release.wait(timeout=5)
            return {"ok": True}

    server = create_server(BlockingApplication(), port=0, max_concurrent_requests=1)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    first_result = {}

    def first_request():
        first_result["response"] = request(
            server, "POST", "/api/monitor", {"prompt": "bounded request"}
        )

    client_thread = threading.Thread(target=first_request, daemon=True)
    try:
        client_thread.start()
        assert entered.wait(timeout=2)
        status, headers, body = request(
            server, "POST", "/api/monitor", {"prompt": "over capacity"}
        )
        assert status == 503
        assert headers["Retry-After"] == "1"
        assert json.loads(body) == {"error": "server is busy"}
    finally:
        release.set()
        client_thread.join(timeout=3)
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=2)
    assert not client_thread.is_alive()
    assert first_result["response"][0] == 200


def test_http_server_returns_408_for_an_incomplete_timed_request():
    class BlockingApplication:
        def monitor(self, *_args, **_kwargs):
            return {"ok": True}

    server = create_server(
        BlockingApplication(), port=0, max_concurrent_requests=1, request_timeout_sec=0.2
    )
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    client = socket.create_connection(("127.0.0.1", server.server_port), timeout=2)
    try:
        client.sendall(
            b"POST /api/monitor HTTP/1.1\r\n"
            + f"Host: 127.0.0.1:{server.server_port}\r\n".encode("ascii")
            + b"Content-Type: application/json\r\nContent-Length: 20\r\n\r\n{"
        )
        with client.makefile("rb") as response_stream:
            response = response_stream.read()
        assert response.startswith(b"HTTP/1.0 408")
        assert b'"request timed out"' in response
    finally:
        client.close()
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=2)


def test_http_server_rejects_invalid_resource_limits(application):
    for value in (True, 0, 129, "8"):
        with pytest.raises(ValueError, match="max_concurrent_requests"):
            create_server(application, max_concurrent_requests=value)
    for value in (True, 0, -1, 301, "10"):
        with pytest.raises(ValueError, match="request_timeout_sec"):
            create_server(application, request_timeout_sec=value)


def test_status_after_quality_alert(application):
    application.monitor("mock", "Explain what photosynthesis is in two or three sentences.",
                        mode="degraded_quality")
    status = application.status()
    assert status["verified"]
    assert status["recent"][0]["alerts"]
    assert status["alert_count"] > 0


def test_projection_only_exposes_known_quality_and_change_states():
    record = {"details": {"quality": {"evaluated": True, "passed": False, "prompt": "private"},
                          "experiment_014": {"session_summary": {"model_change_evidence": {"status": "private"}}}}}
    safe = VeyraApplication._safe_record(record)
    assert safe["quality_passed"] is False
    assert safe["change_assessment"] == "insufficient evidence"
    assert "private" not in json.dumps(safe)
    assert VeyraApplication._safe_record({})["quality_passed"] is None


def test_icon_is_local(running_server):
    status, headers, body = request(running_server, "GET", "/favicon.ico")
    assert status == 200
    assert headers["Content-Type"] == "image/svg+xml"
    assert b"<svg" in body


def test_product_experience_v3_serves_local_map_and_contextual_tour(running_server):
    status, headers, page = request(running_server, "GET", "/")
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    for marker in (b'id="world-map"', b'id="workspace-map"', b'id="tour-tip"',
                   b'id="quick-tour"', b'id="own-pace"', b'data-help="latency"'):
        assert marker in page

    status, headers, script = request(running_server, "GET", "/static/map.js")
    assert status == 200
    assert headers["Content-Type"].startswith("text/javascript")
    assert b"prefers-reduced-motion" in script
    assert b"dataset.dotCount" in script
    assert b"IntersectionObserver" in script


@pytest.mark.parametrize("code", ["SIGNATURE_INVALID", "CHAIN_INVALID", "CHECKPOINT_MISMATCH"])
def test_export_failure_exposes_only_reason_code(application, monkeypatch, code):
    from experiment_012.verifier import VerificationFailure
    application.monitor("mock", "Check evidence export.")
    export_id = application.export_evidence()["export_id"]

    def reject(*args):
        raise VerificationFailure(code, "private diagnostic")

    monkeypatch.setattr("app_service.verify_bundle", reject)
    assert application.verify_export(export_id) == {"verified": False, "code": code}
