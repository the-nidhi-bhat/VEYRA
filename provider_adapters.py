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

    def _timeout_error(self) -> ProviderError:
        return ProviderError(
            "timeout", "Request timed out after %s seconds" % self.timeout_sec
        )

    def generate(self, prompt: str, model_name=None) -> dict:
        if not self.approved:
            raise ProviderError("approval_required", HTTP_APPROVAL_MESSAGE)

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
                request_headers = {"Content-Type": "application/json"}
                request_headers.update(self.headers)
            if secret and not any(
                str(key).lower() == "authorization" for key in request_headers
            ):
                request_headers["Authorization"] = "Bearer " + secret
            body = json.dumps(payload).encode("utf-8")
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
        try:
            with opener.open(request, timeout=self.timeout_sec) as response:
                raw = response.read(self.max_response_bytes + 1)
        except ProviderError:
            raise
        except urllib.error.HTTPError as exc:
            code = exc.code
            try:
                exc.close()
            except Exception:
                pass
            raise ProviderError(
                "http_error", "HTTP %s from provider" % code, status_code=code
            ) from None
        except urllib.error.URLError as exc:
            reason = exc.reason
            reason_text = str(reason)
            if (
                isinstance(reason, (socket.timeout, TimeoutError))
                or "timed out" in reason_text.lower()
                or "timeout" in reason_text.lower()
            ):
                raise self._timeout_error() from None
            detail = _sanitize_text(reason_text, secrets)
            message = (
                "Network error contacting provider: " + detail
                if detail
                else "Network error contacting provider"
            )
            raise ProviderError("network_error", message) from None
        except (socket.timeout, TimeoutError):
            raise self._timeout_error() from None
        except Exception as exc:
            exc_text = str(exc)
            if "timed out" in exc_text.lower() or "timeout" in exc_text.lower():
                raise self._timeout_error() from None
            detail = _sanitize_text(
                "%s: %s" % (type(exc).__name__, exc_text), secrets
            )
            raise ProviderError(
                "network_error", "Network error contacting provider: " + detail
            ) from None
        elapsed = max(0.0, time.perf_counter() - start_time)

        if len(raw) > self.max_response_bytes:
            raise ProviderError(
                "response_too_large",
                "Provider response exceeded the %d-byte limit." % self.max_response_bytes,
            )
        try:
            response_body = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ProviderError(
                "invalid_response", "Provider response was not valid UTF-8."
            ) from None
        try:
            data = json.loads(response_body)
        except (json.JSONDecodeError, ValueError):
            raise ProviderError(
                "invalid_response", "Provider response was not valid JSON."
            ) from None
        if not isinstance(data, dict):
            raise ProviderError(
                "invalid_response", "Provider response JSON must be an object."
            )

        try:
            if self.response_parser is not None:
                response_text = self.response_parser(data)
            else:
                response_text = data["choices"][0]["message"]["content"]
        except ProviderError as exc:
            raise ProviderError(
                exc.kind, _sanitize_text(exc.message, secrets), exc.status_code
            ) from None
        except (KeyError, TypeError, IndexError, AttributeError, ValueError):
            raise ProviderError(
                "invalid_response",
                "Provider response did not match the expected response schema.",
            ) from None
        if not isinstance(response_text, str):
            raise ProviderError(
                "invalid_response", "Provider response content was not a string."
            )

        usage = data.get("usage")
        total_tokens = usage.get("total_tokens") if isinstance(usage, dict) else None
        if isinstance(total_tokens, bool) or not isinstance(total_tokens, int):
            total_tokens = len(response_text.split())

        return {
            "provider_name": self.provider_name,
            "model": model,
            "response_text": response_text,
            "latency_sec": elapsed,
            "tokens_used": int(total_tokens),
        }
