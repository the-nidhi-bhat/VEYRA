"""Run the integrated VEYRA loopback application."""

from __future__ import annotations

import argparse
import json
import os
import socket
from threading import BoundedSemaphore
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app_service import VeyraApplication
from provider_adapters import HttpProviderAdapter


VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parent
STATIC_ROOT = ROOT / "static"
MAX_BODY_BYTES = 8192
MAX_CONCURRENT_REQUESTS = 8
REQUEST_SOCKET_TIMEOUT_SEC = 10.0


class _BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Bound handler threads and reject overload without blocking accept."""

    def __init__(self, server_address, handler_class, *, max_concurrent_requests, request_timeout_sec):
        self.request_timeout_sec = request_timeout_sec
        self._request_slots = BoundedSemaphore(max_concurrent_requests)
        super().__init__(server_address, handler_class)

    def process_request(self, request, client_address):
        if not self._request_slots.acquire(blocking=False):
            try:
                self._reject_busy_connection(request)
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._request_slots.release()
            raise

    @staticmethod
    def _reject_busy_connection(request):
        request.settimeout(1.0)
        content_length = 0
        header_bytes = 0
        with request.makefile("rb") as incoming:
            request_line = incoming.readline(4097)
            if not request_line.endswith(b"\r\n") or len(request_line) > 4096:
                return
            seen_length = False
            while True:
                line = incoming.readline(4097)
                header_bytes += len(line)
                if not line or len(line) > 4096 or header_bytes > 16_384:
                    return
                if line in (b"\r\n", b"\n"):
                    break
                name, separator, value = line.partition(b":")
                if not separator:
                    return
                name = name.strip().lower()
                if name == b"transfer-encoding" or name == b"expect":
                    return
                if name == b"content-length":
                    if seen_length or not value.strip().isdigit():
                        return
                    content_length = int(value.strip())
                    if content_length > MAX_BODY_BYTES:
                        return
                    seen_length = True
            if content_length and len(incoming.read(content_length)) != content_length:
                return
        request.sendall(
            b"HTTP/1.1 503 Service Unavailable\r\n"
            b"Content-Type: application/json; charset=utf-8\r\n"
            b"Content-Length: 26\r\n"
            b"Retry-After: 1\r\n"
            b"Connection: close\r\n\r\n"
            b'{"error":"server is busy"}'
        )

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_slots.release()


def _reject_constant(value):
    raise ValueError("non-finite JSON numbers are not accepted")


def create_server(application, *, host="127.0.0.1", port=8765,
                  max_concurrent_requests=MAX_CONCURRENT_REQUESTS,
                  request_timeout_sec=REQUEST_SOCKET_TIMEOUT_SEC):
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("VEYRA binds to loopback only")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535")
    if (isinstance(max_concurrent_requests, bool) or not isinstance(max_concurrent_requests, int)
            or not 1 <= max_concurrent_requests <= 128):
        raise ValueError("max_concurrent_requests must be an integer between 1 and 128")
    if (isinstance(request_timeout_sec, bool) or not isinstance(request_timeout_sec, (int, float))
            or not 0 < request_timeout_sec <= 300):
        raise ValueError("request_timeout_sec must be greater than 0 and at most 300")

    class Handler(BaseHTTPRequestHandler):
        server_version = "VEYRA/" + VERSION
        sys_version = ""

        def setup(self):
            super().setup()
            self.connection.settimeout(self.server.request_timeout_sec)

        def log_message(self, format, *args):  # noqa: A002
            return

        def _write(self, status, body, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
            if self.close_connection:
                self.send_header("Connection", "close")
            self.end_headers()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _json(self, status, value):
            body = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
            self._write(status, body, "application/json; charset=utf-8")

        def _local_host(self):
            host_header = self.headers.get("Host", "")
            try:
                parsed = urlsplit("http://" + host_header)
                return parsed.hostname in {"127.0.0.1", "localhost", "::1"} and parsed.port == self.server.server_port
            except ValueError:
                return False

        def _same_origin(self):
            origin = self.headers.get("Origin")
            if origin is None:
                return True
            try:
                parsed = urlsplit(origin)
                host = self.headers.get("Host", "")
                return parsed.scheme == "http" and parsed.netloc.lower() == host.lower()
            except ValueError:
                return False

        def _read_json(self):
            lengths = self.headers.get_all("Content-Length") or []
            if len(lengths) != 1 or not lengths[0].isdigit():
                raise ValueError("one valid Content-Length header is required")
            size = int(lengths[0])
            if size < 1 or size > MAX_BODY_BYTES:
                raise ValueError("request body must be between 1 and 8192 bytes")
            if self.headers.get("Transfer-Encoding"):
                raise ValueError("Transfer-Encoding is not supported")
            if self.headers.get_content_type() != "application/json":
                raise ValueError("Content-Type must be application/json")
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("request body was incomplete")
            payload = json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)
            if not isinstance(payload, dict):
                raise ValueError("request JSON must be an object")
            return payload

        def do_GET(self):
            if not self._local_host():
                self._json(403, {"error": "loopback Host required"})
                return
            path = urlsplit(self.path).path
            if path == "/":
                target, content_type = STATIC_ROOT / "index.html", "text/html; charset=utf-8"
            elif path == "/favicon.ico":
                target, content_type = STATIC_ROOT / "mark.svg", "image/svg+xml"
            elif path == "/static/app.css":
                target, content_type = STATIC_ROOT / "app.css", "text/css; charset=utf-8"
            elif path in ("/static/theme.js", "/static/pipeline.js", "/static/map.js"):
                target, content_type = STATIC_ROOT / path.rsplit("/", 1)[1], "text/javascript; charset=utf-8"
            elif path == "/static/app.js":
                target, content_type = STATIC_ROOT / "app.js", "text/javascript; charset=utf-8"
            elif path == "/api/status":
                self._json(200, application.status())
                return
            elif path.startswith("/artifacts/"):
                parts = path.split("/")
                if len(parts) != 4:
                    self._json(404, {"error": "not found"})
                    return
                _, _, artifact_id, filename = parts
                try:
                    target = application.demo_artifact(artifact_id, filename)
                except FileNotFoundError:
                    try:
                        target = application.export_artifact(artifact_id, filename)
                    except FileNotFoundError:
                        self._json(404, {"error": "not found"})
                        return
                content_type = "application/octet-stream"
                try:
                    body = target.read_bytes()
                except OSError:
                    self._json(404, {"error": "not found"})
                    return
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Content-Disposition", f'attachment; filename="{target.name}"')
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                return
            else:
                self._json(404, {"error": "not found"})
                return
            if target.is_symlink() or not target.is_file():
                self._json(404, {"error": "not found"})
                return
            try:
                self._write(200, target.read_bytes(), content_type)
            except OSError:
                self._json(500, {"error": "local application resource unavailable"})

        def do_POST(self):
            if not self._local_host() or not self._same_origin():
                lengths = self.headers.get_all("Content-Length") or []
                if (len(lengths) == 1 and lengths[0].isdigit()
                        and 0 <= int(lengths[0]) <= MAX_BODY_BYTES
                        and not self.headers.get("Transfer-Encoding")):
                    try:
                        self.connection.settimeout(1.0)
                        self.rfile.read(int(lengths[0]))
                    except (OSError, socket.timeout):
                        pass
                self.close_connection = True
                self._json(403, {"error": "same-origin loopback request required"})
                return
            try:
                payload = self._read_json()
                path = urlsplit(self.path).path
                if path == "/api/monitor":
                    result = application.monitor(
                        payload.get("provider_id", "mock"),
                        payload.get("prompt"),
                        mode=payload.get("mode", "normal"),
                        model=payload.get("model"),
                        external_confirmed=payload.get("external_confirmed") is True,
                    )
                elif path == "/api/calibrate":
                    result = application.calibrate(
                        payload.get("provider_id", "mock"),
                        external_confirmed=payload.get("external_confirmed") is True,
                    )
                elif path == "/api/demo/run":
                    result = application.run_demo(
                        scenario=payload.get("scenario"),
                        randomize=payload.get("randomize") is True,
                        seed=payload.get("seed"),
                    )
                elif path == "/api/demo/reveal":
                    result = application.reveal_demo_truth(payload.get("run_id"))
                elif path == "/api/evidence/export":
                    result = application.export_evidence()
                elif path == "/api/evidence/verify":
                    result = application.verify_export(payload.get("export_id"))
                elif path == "/api/evidence/tamper-copy":
                    result = application.tamper_export_copy(payload.get("export_id"))
                else:
                    self._json(404, {"error": "not found"})
                    return
                self._json(200, result)
            except PermissionError as exc:
                self._json(403, {"error": str(exc)})
            except socket.timeout:
                self.close_connection = True
                self._json(408, {"error": "request timed out"})
            except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._json(400, {"error": str(exc)[:300]})
            except Exception:
                self._json(500, {"error": "request failed safely; inspect the local application status"})

        def do_PUT(self):
            self._json(405, {"error": "method not allowed"})

        def do_DELETE(self):
            self._json(405, {"error": "method not allowed"})

        def do_OPTIONS(self):
            self._json(405, {"error": "method not allowed"})

    server = _BoundedThreadingHTTPServer(
        (host, port), Handler,
        max_concurrent_requests=max_concurrent_requests,
        request_timeout_sec=float(request_timeout_sec),
    )
    server.daemon_threads = True
    server.block_on_close = True
    server.application = application
    return server


def _external_provider_from_environment():
    endpoint = os.environ.get("VEYRA_OPENAI_COMPATIBLE_URL", "").strip()
    if not endpoint:
        raise ValueError("VEYRA_OPENAI_COMPATIBLE_URL must be set when --allow-external is used")
    try:
        timeout = float(os.environ.get("VEYRA_HTTP_TIMEOUT_SEC", "10"))
        retries = int(os.environ.get("VEYRA_HTTP_RETRIES", "0"))
    except ValueError:
        raise ValueError("HTTP timeout or retry configuration is invalid") from None
    streaming = os.environ.get("VEYRA_HTTP_STREAMING", "false").strip().lower() in {"1", "true", "yes"}
    key_environment_name = os.environ.get("VEYRA_API_KEY_ENV", "VEYRA_API_KEY").strip()
    return HttpProviderAdapter(
        endpoint,
        model_name=os.environ.get("VEYRA_MODEL", "unspecified"),
        api_key_env=key_environment_name or None,
        timeout_sec=timeout,
        approved=True,
        streaming=streaming,
        max_retries=retries,
        max_request_bytes=65_536,
        max_response_bytes=1_000_000,
        provider_name="OpenAI-compatible endpoint",
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", type=Path, help="explicit persistent application data directory; default is safe temporary storage")
    parser.add_argument("--allow-external", action="store_true", help="enable the configured OpenAI-compatible endpoint; no request is sent until a user action is confirmed in the UI")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("port must be between 0 and 65535")
    try:
        provider = _external_provider_from_environment() if args.allow_external else None
        application = VeyraApplication(
            data_dir=args.data_dir,
            external_provider=provider,
            external_model=os.environ.get("VEYRA_MODEL", "unspecified"),
        )
        server = create_server(application, port=args.port)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"VEYRA {VERSION} local application: http://127.0.0.1:{server.server_port}")
    print("Synthetic/local mode. No external inference request is sent unless enabled and confirmed in the UI.")
    print("Stop with Ctrl+C; temporary demo artifacts are removed at shutdown.")
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        print("Stopping VEYRA cleanly.")
    finally:
        server.shutdown()
        server.server_close()
        application.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
