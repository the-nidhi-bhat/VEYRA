import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError

from experiment_010.run_experiment import _health_check, post


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class Experiment010HttpBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.redirect_enabled = False

        class Handler(BaseHTTPRequestHandler):
            def do_GET(inner_self):
                self.requests.append(("GET", inner_self.path, None))
                inner_self.send_response(200)
                inner_self.end_headers()

            def do_POST(inner_self):
                size = int(inner_self.headers.get("Content-Length", "0"))
                body = inner_self.rfile.read(size)
                self.requests.append(("POST", inner_self.path, json.loads(body)))
                if self.redirect_enabled:
                    inner_self.send_response(302)
                    inner_self.send_header("Location", "http://127.0.0.1:1/completion")
                    inner_self.end_headers()
                    return
                inner_self.send_response(200 if inner_self.path == "/completion" else 404)
                inner_self.send_header("Content-Type", "application/json")
                inner_self.end_headers()
                inner_self.wfile.write(b'{"content":"ok"}')

            def log_message(inner_self, *_args):
                return

        self.server = _Server(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_post_uses_only_expected_loopback_path(self):
        result = post(self.url + "/completion", {"prompt": "fixture"}, timeout=2)
        self.assertEqual(result, {"content": "ok"})
        self.assertEqual(self.requests, [("POST", "/completion", {"prompt": "fixture"})])

    def test_health_check_uses_loopback_health_path(self):
        self.assertTrue(_health_check(self.server.server_port, timeout=2))
        self.assertEqual(self.requests, [("GET", "/health", None)])

    def test_post_rejects_non_loopback_and_ambiguous_urls_before_connecting(self):
        invalid = (
            "https://127.0.0.1:1234/completion",
            "http://localhost:1234/completion",
            "http://127.0.0.1/completion",
            "http://127.0.0.1:0/completion",
            "http://127.0.0.1:65536/completion",
            "http://user@127.0.0.1:1234/completion",
            "http://127.0.0.1:1234/other",
            "http://127.0.0.1:1234/completion?next=/",
            "file:///completion",
        )
        for url in invalid:
            with self.subTest(url=url), self.assertRaises(ValueError):
                post(url, {})
        self.assertEqual(self.requests, [])

    def test_post_does_not_follow_redirects(self):
        self.redirect_enabled = True
        with self.assertRaises(HTTPError):
            post(self.url + "/completion", {"prompt": "fixture"}, timeout=2)
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(self.requests[0][1], "/completion")

    def test_health_check_rejects_invalid_ports(self):
        for port in (True, 0, -1, 65536, "1234"):
            with self.subTest(port=port), self.assertRaises(ValueError):
                _health_check(port)


if __name__ == "__main__":
    unittest.main()
