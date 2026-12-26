"""Provider adapters for synthetic mock observations and approved HTTP calls.

MockProvider is deterministic, synthetic, and requires no API key. The HTTP
adapter refuses to send any request unless explicitly constructed with
approved=True; error messages are sanitized and never include API keys,
authorization headers, environment values, or remote response bodies.
"""
import json
import math
import os
import socket
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request

from quality_monitor import QUALITY_PROBES

HTTP_APPROVAL_MESSAGE = (
    "External HTTP provider calls require explicit approval (approved=True); "
    "no request was sent."
)

_PROBE_PROMPT_MAP = {
    " ".join(str(spec["prompt"]).strip().lower().split()): probe_id
    for probe_id, spec in QUALITY_PROBES.items()
}

FACTUAL_NORMAL_RESPONSE = (
    "Photosynthesis is the process by which plants convert light energy into "
    "chemical energy stored as glucose. It takes place in chloroplasts and "
    "releases oxygen."
)
INSTRUCTION_NORMAL_RESPONSE = (
    "RESULT: 6 multiplied by 7 equals 42, because multiplication is repeated "
    "addition of six seven times."
)
JSON_NORMAL_RESPONSE = (
    '{"status": "ok", "count": 3, "summary": "Three items were counted '
    'successfully by the deterministic probe."}'
)
LEGACY_PHOTOSYNTHESIS_RESPONSE = (
    "Photosynthesis is the process by which plants convert light energy into "
    "chemical energy stored as glucose, releasing oxygen into the atmosphere."
)

FACTUAL_DEGRADED_QUALITY_RESPONSE = (
    "Photosynthesis is a complicated topic that many students study in school, "
    "and it involves several interesting processes worth discussing at length."
)
INSTRUCTION_DEGRADED_QUALITY_RESPONSE = (
    "The calculation for six multiplied by seven gives the value forty-two, "
    "which is a basic arithmetic fact."
)
JSON_DEGRADED_QUALITY_RESPONSE = (
    "Here is the JSON object you asked for: status is ok, the count is three, "
    "and the summary is provided in plain language."
)

DEGRADED_BEHAVIOR_RESPONSE = " ".join(["degraded"] * 9)
COMMON_DEGRADATION_RESPONSE = " ".join(["wrong"] * 10)


def _normalize_prompt(prompt) -> str:
    if prompt is None:
        return ""
    return " ".join(str(prompt).strip().lower().split())


def _probe_id_for_prompt(prompt):
    return _PROBE_PROMPT_MAP.get(_normalize_prompt(prompt))


def _sanitize_text(value, secrets=(), limit=200) -> str:
    text = "" if value is None else str(value)
    for secret in secrets or ():
        if isinstance(secret, str) and secret:
            text = text.replace(secret, "[REDACTED]")
    text = " ".join(text.split())
    if len(text) > limit:
        text = text[:limit]
    return text


class ProviderError(Exception):
    """Sanitized provider failure carrying a machine-readable kind."""

    def __init__(self, kind, message, status_code=None):
        self.kind = str(kind)
        self.message = str(message)
        self.status_code = status_code
        super().__init__(self.message)

    def as_dict(self) -> dict:
        return {
            "kind": self.kind,
            "message": self.message,
            "status_code": self.status_code,
        }


class BaseProvider:
    def generate(self, prompt: str, model_name: str) -> dict:
        raise NotImplementedError


class MockProvider(BaseProvider):
    provider_name = "SyntheticMock"

    def __init__(self, mode="normal"):
        self.mode = mode
        self.provider_name = "SyntheticMock"

    @staticmethod
    def _normal_response(prompt) -> str:
        probe_id = _probe_id_for_prompt(prompt)
        if probe_id == "factual_photosynthesis":
            return FACTUAL_NORMAL_RESPONSE
        if probe_id == "instruction_format":
            return INSTRUCTION_NORMAL_RESPONSE
        if probe_id == "json_format":
            return JSON_NORMAL_RESPONSE
        if _normalize_prompt(prompt) == "photosynthesis":
            return LEGACY_PHOTOSYNTHESIS_RESPONSE
        prompt_text = "" if prompt is None else str(prompt)
        return (
            f"Here is a diverse and informative response addressing {prompt_text[:80]}: "
            "the topic involves several important concepts that merit careful explanation "
            "and context."
        )

    @staticmethod
    def _degraded_quality_response(prompt) -> str:
        probe_id = _probe_id_for_prompt(prompt)
        if probe_id == "factual_photosynthesis":
            return FACTUAL_DEGRADED_QUALITY_RESPONSE
        if probe_id == "instruction_format":
            return INSTRUCTION_DEGRADED_QUALITY_RESPONSE
        if probe_id == "json_format":
            return JSON_DEGRADED_QUALITY_RESPONSE
        prompt_text = "" if prompt is None else str(prompt)
        return (
            f"Regarding {prompt_text[:80]}: the details depend heavily on context, "
            "and a careful discussion would require substantially more information "
            "than is provided here."
        )

    def generate(self, prompt: str, model_name: str) -> dict:
        start_time = time.perf_counter()

        if self.mode == "provider_error":
            raise ProviderError(
                "simulated_provider_failure",
                "Simulated provider failure before returning a response",
            )

        if self.mode == "normal":
            time.sleep(0.1)
            response_text = self._normal_response(prompt)
        elif self.mode == "degraded_behavior":
            time.sleep(0.05)
            response_text = DEGRADED_BEHAVIOR_RESPONSE
        elif self.mode == "throttled":
            time.sleep(2.5)
            response_text = self._normal_response(prompt)
        elif self.mode == "degraded_quality":
            time.sleep(0.1)
            response_text = self._degraded_quality_response(prompt)
        elif self.mode == "combined_degradation":
            time.sleep(2.5)
            response_text = COMMON_DEGRADATION_RESPONSE
        else:
            response_text = "Default fallback content."

        elapsed = max(0.0, time.perf_counter() - start_time)
        return {
            "model": model_name,
            "response_text": response_text,
            "latency_sec": elapsed,
            "tokens_used": len(response_text.split()),
        }


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Refuse redirects so data is never forwarded to another location."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, msg, headers, fp)


class HttpProviderAdapter(BaseProvider):
    """Configurable OpenAI-compatible HTTP adapter; default-deny until approved."""

    supports_request_id = True

    def __init__(
        self,
        endpoint,
        model_name=None,
        api_key_env=None,
        timeout_sec=10.0,
        headers=None,
        approved=False,
        max_response_bytes=1_000_000,
        request_builder=None,
        response_parser=None,
        provider_name="HttpProvider",
        streaming=False,
        max_retries=0,
        retry_backoff_sec=0.1,
        max_request_bytes=65_536,
    ):
        if not isinstance(endpoint, str) or not endpoint.strip():
            raise ValueError("endpoint must be an http(s) URL string")
        if any(ch.isspace() for ch in endpoint):
            raise ValueError("endpoint must not contain whitespace")
        parsed = urllib.parse.urlsplit(endpoint)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("endpoint must be an http(s) URL with a host")
        if "@" in parsed.netloc or parsed.username is not None or parsed.password is not None:
            raise ValueError("endpoint must not contain embedded credentials")
        try:
            parsed.port
        except ValueError:
            raise ValueError("endpoint contains an invalid port") from None

        if isinstance(timeout_sec, bool) or not isinstance(timeout_sec, (int, float)):
            raise ValueError("timeout_sec must be a positive finite number")
        timeout_value = float(timeout_sec)
        if not math.isfinite(timeout_value) or timeout_value <= 0:
            raise ValueError("timeout_sec must be a positive finite number")

        if isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int):
            raise ValueError("max_response_bytes must be a positive integer")
        if max_response_bytes <= 0:
            raise ValueError("max_response_bytes must be a positive integer")

        if isinstance(max_request_bytes, bool) or not isinstance(max_request_bytes, int) or max_request_bytes < 1:
            raise ValueError("max_request_bytes must be a positive integer")
        if isinstance(max_retries, bool) or not isinstance(max_retries, int) or not 0 <= max_retries <= 3:
            raise ValueError("max_retries must be an integer between 0 and 3")
        if isinstance(retry_backoff_sec, bool) or not isinstance(retry_backoff_sec, (int, float)):
            raise ValueError("retry_backoff_sec must be finite and between 0 and 2 seconds")
        retry_backoff = float(retry_backoff_sec)
        if not math.isfinite(retry_backoff) or not 0 <= retry_backoff <= 2:
            raise ValueError("retry_backoff_sec must be finite and between 0 and 2 seconds")

        if api_key_env is not None:
            if not isinstance(api_key_env, str) or not api_key_env.strip():
                raise ValueError("api_key_env must be a non-empty string or None")
        if headers is not None and not isinstance(headers, dict):
            raise ValueError("headers must be a dict or None")
        if request_builder is not None and not callable(request_builder):
            raise ValueError("request_builder must be callable or None")
        if response_parser is not None and not callable(response_parser):
            raise ValueError("response_parser must be callable or None")

        self.endpoint = endpoint
        self.model_name = model_name
        self.api_key_env = api_key_env
        self.timeout_sec = timeout_value
        self.headers = dict(headers) if headers else {}
        self.approved = bool(approved)
        self.max_response_bytes = max_response_bytes
        self.request_builder = request_builder
        self.response_parser = response_parser
        self.provider_name = str(provider_name) if provider_name else "HttpProvider"
        self.streaming = bool(streaming)
        self.max_retries = max_retries
        self.retry_backoff_sec = retry_backoff
        self.max_request_bytes = max_request_bytes

    def _timeout_error(self) -> ProviderError:
        return ProviderError(
            "timeout", "Request timed out after %s seconds" % self.timeout_sec
        )

    def _read_sse(self, response, started):
        chunks = []
        total = 0
        first_token = None
        usage = None
        while True:
            line = response.readline(self.max_response_bytes + 1 - total)
            if not line:
                break
            total += len(line)
            if total > self.max_response_bytes:
                raise ProviderError("response_too_large", "Provider stream exceeded its byte limit.")
            try:
                text = line.decode("utf-8").strip()
            except UnicodeDecodeError:
                raise ProviderError("invalid_response", "Provider stream was not valid UTF-8.") from None
            if not text or text.startswith(":") or not text.startswith("data:"):
                continue
            payload = text[5:].strip()
            if payload == "[DONE]":
                break
            try:
                event = json.loads(payload)
                choices = event.get("choices") if isinstance(event, dict) else None
                choice = choices[0] if isinstance(choices, list) and choices else {}
                delta = choice.get("delta") if isinstance(choice, dict) else None
                content = delta.get("content") if isinstance(delta, dict) else None
                if content is not None and not isinstance(content, str):
                    raise ValueError("stream content is not text")
            except (json.JSONDecodeError, TypeError, ValueError, IndexError, AttributeError):
                raise ProviderError("invalid_response", "Provider stream did not match the expected event schema.") from None
            if content:
                if first_token is None:
                    first_token = max(0.0, time.perf_counter() - started)
                chunks.append(content)
            if isinstance(event, dict) and isinstance(event.get("usage"), dict):
                usage = event["usage"]
        return "".join(chunks), usage, first_token

    def generate(self, prompt: str, model_name=None, request_id=None) -> dict:
        if not self.approved:
            raise ProviderError("approval_required", HTTP_APPROVAL_MESSAGE)

        if request_id is None:
            request_id = uuid.uuid4().hex
        if (not isinstance(request_id, str) or not request_id or len(request_id) > 128 or
                any(ord(char) < 33 or ord(char) > 126 for char in request_id)):
            raise ProviderError("invalid_request", "Request correlation ID is invalid.")

        model = model_name or self.model_name or "unspecified"

        secret = None
        if self.api_key_env:
            secret = os.environ.get(self.api_key_env)
            if not secret or not secret.strip():
                raise ProviderError(
                    "missing_api_key",
                    "API key environment variable %s is not set" % self.api_key_env,
                )
        secrets = (secret,) if secret else ()

        try:
            if self.request_builder is not None:
                built = self.request_builder(prompt, model)
                payload, request_headers = built[0], built[1]
                if not isinstance(payload, dict) or not isinstance(request_headers, dict):
                    raise ProviderError(
                        "invalid_request",
                        "Custom request_builder must return (payload_dict, headers_dict).",
                    )
                request_headers = {
                    str(key): str(value) for key, value in request_headers.items()
                }
            else:
                payload = {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0,
                }
                if self.streaming:
                    payload["stream"] = True
                request_headers = {"Content-Type": "application/json"}
                request_headers.update(self.headers)
            if self.streaming and self.request_builder is not None:
                payload.setdefault("stream", True)
            if not any(str(key).lower() == "x-request-id" for key in request_headers):
                request_headers["X-Request-ID"] = request_id
            if secret and not any(
                str(key).lower() == "authorization" for key in request_headers
            ):
                request_headers["Authorization"] = "Bearer " + secret
            body = json.dumps(payload).encode("utf-8")
            if len(body) > self.max_request_bytes:
                raise ProviderError("request_too_large", "Provider request exceeded the configured byte limit.")
        except ProviderError as exc:
            raise ProviderError(
                exc.kind, _sanitize_text(exc.message, secrets), exc.status_code
            ) from None
        except (TypeError, ValueError):
            raise ProviderError(
                "invalid_request", "Request payload could not be serialized to JSON."
            ) from None

        request = urllib.request.Request(
            self.endpoint, data=body, headers=request_headers, method="POST"
        )
        opener = urllib.request.build_opener(_NoRedirectHandler())
        start_time = time.perf_counter()
        response = None
        retries_used = 0
        for attempt in range(self.max_retries + 1):
            try:
                response = opener.open(request, timeout=self.timeout_sec)
                break
            except urllib.error.HTTPError as exc:
                code = exc.code
                try:
                    exc.close()
                except OSError:
                    pass
                if (code == 429 or 500 <= code <= 599) and attempt < self.max_retries:
                    retries_used += 1
                    time.sleep(min(self.retry_backoff_sec * (2 ** attempt), 2.0))
                    continue
                kind = "rate_limit" if code == 429 else "http_error"
                message = "Provider rate limit (HTTP 429)" if code == 429 else "HTTP %s from provider" % code
                raise ProviderError(kind, message, status_code=code) from None
            except urllib.error.URLError as exc:
                reason = exc.reason
                reason_text = str(reason)
                timed_out = (isinstance(reason, (socket.timeout, TimeoutError)) or
                             "timed out" in reason_text.lower() or "timeout" in reason_text.lower())
                if attempt < self.max_retries:
                    retries_used += 1
                    time.sleep(min(self.retry_backoff_sec * (2 ** attempt), 2.0))
                    continue
                if timed_out:
                    raise self._timeout_error() from None
                detail = _sanitize_text(reason_text, secrets)
                message = "Network error contacting provider" + (": " + detail if detail else "")
                raise ProviderError("network_error", message) from None
            except (socket.timeout, TimeoutError):
                if attempt < self.max_retries:
                    retries_used += 1
                    time.sleep(min(self.retry_backoff_sec * (2 ** attempt), 2.0))
                    continue
                raise self._timeout_error() from None
            except OSError as exc:
                detail = _sanitize_text("%s: %s" % (type(exc).__name__, exc), secrets)
                raise ProviderError("network_error", "Network error contacting provider: " + detail) from None

        if response is None:
            raise ProviderError("network_error", "Provider request did not produce a response.")
        first_token = None
        stream_usage = None
        provider_request_id = None
        with response:
            status_code = response.getcode()
            provider_request_id = response.headers.get("X-Request-ID")
            if self.streaming and response.headers.get_content_type() == "text/event-stream":
                response_text, stream_usage, first_token = self._read_sse(response, start_time)
                data = {}
            else:
                raw = response.read(self.max_response_bytes + 1)
                if len(raw) > self.max_response_bytes:
                    raise ProviderError(
                        "response_too_large",
                        "Provider response exceeded the %d-byte limit." % self.max_response_bytes,
                    )
                try:
                    response_body = raw.decode("utf-8")
                except UnicodeDecodeError:
                    raise ProviderError("invalid_response", "Provider response was not valid UTF-8.") from None
                try:
                    data = json.loads(response_body)
                except (json.JSONDecodeError, ValueError):
                    raise ProviderError("invalid_response", "Provider response was not valid JSON.") from None
                if not isinstance(data, dict):
                    raise ProviderError("invalid_response", "Provider response JSON must be an object.")
                try:
                    if self.response_parser is not None:
                        response_text = self.response_parser(data)
                    else:
                        response_text = data["choices"][0]["message"]["content"]
                except ProviderError as exc:
                    raise ProviderError(exc.kind, _sanitize_text(exc.message, secrets), exc.status_code) from None
                except (KeyError, TypeError, IndexError, AttributeError, ValueError):
                    raise ProviderError("invalid_response", "Provider response did not match the expected response schema.") from None
                if not isinstance(response_text, str):
                    raise ProviderError("invalid_response", "Provider response content was not a string.")

        elapsed = max(0.0, time.perf_counter() - start_time)
        usage = stream_usage or (data.get("usage") if isinstance(data, dict) else None)
        total_tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
        if isinstance(total_tokens, bool) or not isinstance(total_tokens, int):
            total_tokens = len(response_text.split())

        return {
            "provider_name": self.provider_name,
            "model": model,
            "provider_reported_model": _sanitize_text(data.get("model"), limit=128) if isinstance(data, dict) and isinstance(data.get("model"), str) else None,
            "response_text": response_text,
            "latency_sec": elapsed,
            "tokens_used": int(total_tokens),
            "token_count_source": "provider_usage" if isinstance(usage, dict) and isinstance(usage.get("total_tokens"), int) and not isinstance(usage.get("total_tokens"), bool) else "adapter_whitespace_estimate",
            "status_code": status_code,
            "request_id": request_id,
            "provider_request_id": _sanitize_text(provider_request_id, limit=128) if provider_request_id else None,
            "retry_count": retries_used,
            "first_token_latency_sec": first_token,
            "generation_duration_sec": max(0.0, elapsed - first_token) if first_token is not None else None,
        }
