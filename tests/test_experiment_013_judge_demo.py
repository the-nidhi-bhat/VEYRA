import json
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from experiment_013.judge_demo import create_server


class Experiment013JudgeDemoTests(unittest.TestCase):
    def test_local_dashboard_runs_real_detector_and_signed_verification_flow(self):
        with tempfile.TemporaryDirectory() as temp:
            server = create_server(port=0, output_root=temp)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urlopen(base + "/", timeout=5) as response:
                    page = response.read().decode("utf-8")
                    self.assertEqual(response.status, 200)
                    self.assertIn("Randomize hidden behavior", page)
                    self.assertIn("Reveal evaluator ground truth", page)
                request = Request(base + "/api/run", data=json.dumps({"scenario": "latency_inflation"}).encode(),
                                  headers={"Content-Type": "application/json"}, method="POST")
                with urlopen(request, timeout=20) as response:
                    result = json.loads(response.read())
                    self.assertEqual(response.status, 200)
                self.assertTrue(result["analysis"]["predictions"]["latency_shift"])
                self.assertEqual(result["ground_truth"]["latency_shift"], True)
                self.assertTrue(result["valid_verification"]["verified"])
                self.assertEqual(result["tampered_exit_code"], 2)
                self.assertEqual(result["tampered_verification"]["code"], "CHAIN_INVALID")
                self.assertEqual(len(result["observations"]), 8)
                self.assertEqual(len(result["downloads"]), 3)
                run_id = result["run_id"]
                with urlopen(base + f"/artifacts/{run_id}/evidence-bundle.zip", timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    self.assertTrue(response.read().startswith(b"PK"))
                with urlopen(base + f"/artifacts/{run_id}/trusted-public.pem", timeout=5) as response:
                    self.assertEqual(response.status, 200)
                    self.assertIn(b"BEGIN PUBLIC KEY", response.read())
                with self.assertRaises(HTTPError) as denied:
                    urlopen(base + f"/artifacts/{run_id}/private-demo-ledger.jsonl", timeout=5)
                self.assertEqual(denied.exception.code, 404)

                for scenario, seed in (("honest_provider", 1013000), ("probe_evasion", 1015000)):
                    request = Request(base + "/api/run", data=json.dumps({"scenario": scenario, "seed": seed}).encode(),
                                      headers={"Content-Type": "application/json"}, method="POST")
                    with urlopen(request, timeout=20) as response:
                        outcome = json.loads(response.read())
                    if scenario == "honest_provider":
                        self.assertFalse(any(outcome["analysis"]["predictions"].values()))
                        self.assertEqual(outcome["evidence"]["alerts"], [])
                    else:
                        self.assertTrue(outcome["analysis"]["predictions"]["probe_coverage_incomplete"])
                        self.assertTrue(outcome["analysis"]["statuses"]["probe_coverage_incomplete"].startswith("inconclusive"))
                        self.assertTrue(outcome["evidence"]["alerts"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

    def test_judge_demo_refuses_non_loopback_binding(self):
        with self.assertRaises(SystemExit):
            from experiment_013.judge_demo import main
            main(["--host", "0.0.0.0", "--port", "0"])


if __name__ == "__main__":
    unittest.main()
