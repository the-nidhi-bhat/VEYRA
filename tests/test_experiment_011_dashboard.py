import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

from evidence_ledger import EvidenceLedger
from experiment_011.dashboard import make_handler, read_dashboard_data, render_page
from experiment_011.monitoring import Experiment011Monitor, SessionTelemetryMonitor, build_behavior_reference
from experiment_011.simulator import SimulatedProvider


class Experiment011DashboardTests(unittest.TestCase):
    def make_monitor(self):
        calibration = [SimulatedProvider("no_change_control", 91000 + i, i).run_session() for i in range(25)]
        return Experiment011Monitor(SessionTelemetryMonitor.calibrate(calibration), build_behavior_reference(calibration))

    def test_charts_use_persisted_values_and_hide_tampered_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.jsonl"
            ledger = EvidenceLedger(path)
            session = SimulatedProvider("latency_inflation", 95001).run_session()
            evaluated = self.make_monitor().evaluate_session(session, ledger=ledger)
            data = read_dashboard_data(path)
            self.assertTrue(data["verified"])
            self.assertEqual(data["latency"], [record["latency_sec"] for record in ledger._read()])
            self.assertEqual(len(data["alerts"]), len(evaluated["alerts"]))
            self.assertIn("Latency timeline", render_page(data))
            raw = path.read_bytes()
            path.write_bytes(raw.replace(b"local-simulator", b"local-simulat0r", 1))
            tampered = read_dashboard_data(path)
            self.assertFalse(tampered["verified"])
            self.assertEqual(tampered["latency"], [])
            self.assertIn("Charts suppressed", render_page(tampered))

    def test_http_status_and_empty_dashboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "http.jsonl"
            EvidenceLedger(path)
            server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(path))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urlopen(base + "/api/status", timeout=3) as response:
                    status = json.load(response)
                with urlopen(base + "/", timeout=3) as response:
                    page = response.read().decode()
                self.assertTrue(status["verified"])
                self.assertEqual(status["event_count"], 0)
                self.assertIn("No verified persisted values", page)
            finally:
                server.shutdown()
                thread.join(timeout=3)
                server.server_close()


if __name__ == "__main__":
    unittest.main()
