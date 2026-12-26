"""Measure the local Experiment 014 application on temporary synthetic fixtures."""

from __future__ import annotations

import ctypes
import datetime as dt
import http.client
import json
import platform
import statistics
import sys
import threading
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app_service import VeyraApplication
from veyra_app import create_server


def percentile(values, fraction):
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((len(ordered) - 1) * fraction + 0.999999)))
    return ordered[index]


def working_set_bytes():
    if sys.platform != "win32":
        return None

    class ProcessMemoryCountersEx(ctypes.Structure):
        _fields_ = [
            ("cb", ctypes.c_ulong),
            ("PageFaultCount", ctypes.c_ulong),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
            ("PrivateUsage", ctypes.c_size_t),
        ]

    counters = ProcessMemoryCountersEx()
    counters.cb = ctypes.sizeof(counters)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = (
        ctypes.c_void_p, ctypes.POINTER(ProcessMemoryCountersEx), ctypes.c_ulong
    )
    psapi.GetProcessMemoryInfo.restype = ctypes.c_int
    process = kernel32.GetCurrentProcess()
    ok = psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb)
    return int(counters.WorkingSetSize) if ok else None


def http_json(port, path, payload=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    started = time.perf_counter()
    connection.request("GET" if payload is None else "POST", path, body=body, headers=headers)
    response = connection.getresponse()
    content = response.read()
    elapsed = time.perf_counter() - started
    status = response.status
    connection.close()
    return status, json.loads(content) if content else None, elapsed


def main():
    overall_start = time.perf_counter()
    app = VeyraApplication()
    server = create_server(app, port=0)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    startup_seconds = time.perf_counter() - overall_start
    rss_after_startup = working_set_bytes()

    try:
        http_latencies = []
        for _ in range(30):
            status, body, elapsed = http_json(server.server_port, "/api/status")
            if status != 200 or not body.get("verified"):
                raise RuntimeError("local HTTP status endpoint did not verify its empty ledger")
            http_latencies.append(elapsed)

        request_latencies = []
        for index in range(10):
            status, body, elapsed = http_json(server.server_port, "/api/monitor", {
                "provider_id": "mock",
                "prompt": f"Provide a short neutral local test response number {index}.",
                "mode": "normal",
                "model": "DEMO-MOCK",
            })
            if status != 200 or not body.get("request_id"):
                raise RuntimeError("local synthetic observation failed")
            request_latencies.append(elapsed)

        ledger_latencies = []
        for _ in range(30):
            started = time.perf_counter()
            if not app.status().get("verified"):
                raise RuntimeError("local ledger verification failed")
            ledger_latencies.append(time.perf_counter() - started)

        rss_before_export = working_set_bytes()
        tracemalloc.start()
        started = time.perf_counter()
        exported = app.export_evidence()
        export_seconds = time.perf_counter() - started
        _, traced_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        bundle = app.export_artifact(exported["export_id"], "evidence-bundle.zip")

        verification_times = []
        for _ in range(10):
            started = time.perf_counter()
            result = app.verify_export(exported["export_id"])
            verification_times.append(time.perf_counter() - started)
            if not result.get("verified"):
                raise RuntimeError("signed evidence verification failed")

        tamper_started = time.perf_counter()
        tamper = app.tamper_export_copy(exported["export_id"])
        tamper_seconds = time.perf_counter() - tamper_started
        if tamper.get("verified") is not False:
            raise RuntimeError("the altered copy was not rejected")

        demo_started = time.perf_counter()
        demo = app.run_demo(scenario="honest_provider", seed=814014)
        demo_seconds = time.perf_counter() - demo_started
        if not demo["valid_verification"].get("verified") or demo["tampered_verification"].get("verified") is not False:
            raise RuntimeError("judge demo did not verify the original and reject the changed copy")

        result = {
            "experiment": "014",
            "fixture": "local synthetic provider and honest Experiment 013 simulator scenario",
            "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "runtime": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "external_calls": 0,
                "model_downloads": 0,
            },
            "sample_counts": {
                "http_status_reads": len(http_latencies),
                "synthetic_monitor_requests": len(request_latencies),
                "ledger_verifications": len(ledger_latencies),
                "signed_bundle_verifications": len(verification_times),
                "judge_demo_sessions": 1,
                "judge_demo_observations": len(demo["observations"]),
            },
            "timings_seconds": {
                "application_and_server_startup": startup_seconds,
                "http_status_median": statistics.median(http_latencies),
                "http_status_p95": percentile(http_latencies, 0.95),
                "synthetic_observation_median": statistics.median(request_latencies),
                "synthetic_observation_p95": percentile(request_latencies, 0.95),
                "ledger_verification_median": statistics.median(ledger_latencies),
                "ledger_verification_p95": percentile(ledger_latencies, 0.95),
                "signed_bundle_export": export_seconds,
                "signed_bundle_verification_median": statistics.median(verification_times),
                "signed_bundle_verification_p95": percentile(verification_times, 0.95),
                "tamper_copy_and_rejection": tamper_seconds,
                "judge_demo_end_to_end": demo_seconds,
            },
            "evidence": {
                "signed_bundle_bytes": bundle.stat().st_size,
                "signed_bundle_records": exported["record_count"],
                "original_verified": True,
                "altered_copy_rejected": True,
            },
            "memory": {
                "process_rss_after_startup_bytes": rss_after_startup,
                "process_rss_before_export_bytes": rss_before_export,
                "process_rss_after_all_work_bytes": working_set_bytes(),
                "python_tracemalloc_peak_during_export_bytes": traced_peak,
                "note": "Windows process working set is process RSS-like usage; tracemalloc covers Python allocations only.",
            },
        }
        print(json.dumps(result, indent=2, sort_keys=True))
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
        app.close()


if __name__ == "__main__":
    main()
