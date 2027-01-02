from datetime import datetime, timedelta, timezone

import pytest
from email.utils import format_datetime

from backend.ai.circuit_breaker import CircuitBreaker, parse_retry_after
from backend.ai.provider import HybridProvider


class _Clock:
    def __init__(self):
        self.value = 100.0

    def __call__(self):
        return self.value


class _Cloud:
    name = "fake-cloud"

    def __init__(self, error=None):
        self.error = error
        self.calls = 0

    def status(self):
        return {"provider": self.name, "configured": True, "api_key_configured": True}

    def generate(self, prompt, system=""):
        self.calls += 1
        if self.error:
            raise self.error
        return "cloud answer"


class _Local:
    name = "fake-local"

    def __init__(self):
        self.calls = 0

    def status(self):
        return {"provider": self.name, "configured": True}

    def generate(self, prompt, system=""):
        self.calls += 1
        return "local answer"


def test_circuit_opens_after_threshold_and_recovers_with_single_half_open_probe():
    clock = _Clock()
    breaker = CircuitBreaker(failure_threshold=2, reset_timeout=10, clock=clock)
    breaker.record_failure(RuntimeError("first"))
    assert breaker.allow_request()
    breaker.record_failure(RuntimeError("second"))
    assert not breaker.allow_request()
    assert breaker.status()["state"] == "open"

    clock.value += 11
    assert breaker.allow_request()
    assert breaker.status()["state"] == "half_open"
    assert not breaker.allow_request(), "only one caller may probe after cooldown"

    breaker.record_success()
    assert breaker.allow_request()
    assert breaker.status()["state"] == "closed"


def test_failed_half_open_probe_reopens_circuit_for_cooldown():
    clock = _Clock()
    breaker = CircuitBreaker(failure_threshold=3, reset_timeout=10, clock=clock)
    breaker.record_failure(RuntimeError("quota"), immediate=True)
    clock.value += 11

    assert breaker.allow_request()
    assert breaker.status()["state"] == "half_open"
    breaker.record_failure(RuntimeError("still unavailable"))

    assert breaker.status()["state"] == "open"
    assert breaker.status()["retry_after_seconds"] == 10
    assert not breaker.allow_request()


def test_http_429_opens_immediately_and_honors_retry_after():
    clock = _Clock()
    breaker = CircuitBreaker(failure_threshold=3, reset_timeout=10, clock=clock)
    breaker.record_failure(RuntimeError("quota"), retry_after="45", immediate=True)
    assert not breaker.allow_request()
    assert breaker.status()["retry_after_seconds"] == 45


def test_retry_after_supports_http_date_and_invalid_values():
    assert parse_retry_after("12") == 12
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    retry_at = format_datetime(now + timedelta(seconds=30), usegmt=True)
    assert parse_retry_after(retry_at, now=now) == 30
    assert parse_retry_after("not-a-date") is None


def test_hybrid_provider_uses_local_fallback_while_cloud_circuit_is_open():
    error = RuntimeError("rate limited")
    error.code = 429
    error.headers = {"Retry-After": "60"}
    cloud = _Cloud(error)
    local = _Local()
    provider = HybridProvider(cloud_provider=cloud, local_provider=local)

    assert provider.generate("question") == "local answer"
    assert provider.generate("question again") == "local answer"
    assert cloud.calls == 1
    assert local.calls == 2
    assert provider.status()["cloud_circuit"]["state"] == "open"


def test_hybrid_provider_resets_circuit_after_success():
    cloud = _Cloud()
    local = _Local()
    provider = HybridProvider(cloud_provider=cloud, local_provider=local)

    assert provider.generate("question") == "cloud answer"
    assert provider.status()["cloud_circuit"]["state"] == "closed"
    assert cloud.calls == 1
    assert local.calls == 0


def test_provider_endpoint_requires_http_scheme_and_rejects_embedded_credentials():
    import pytest

    from backend.ai.provider import _validated_http_url

    assert _validated_http_url("http://127.0.0.1:11434") == "http://127.0.0.1:11434"
    with pytest.raises(RuntimeError):
        _validated_http_url("file:///etc/passwd")
    with pytest.raises(RuntimeError):
        _validated_http_url("https://user:secret@example.com")


def test_ollama_provider_uses_validated_httpx_endpoint(monkeypatch):
    import backend.ai.provider as provider_module

    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"response": "local answer"}

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setenv("YEMEN_AI_PROVIDER_TIMEOUT", "120")
    monkeypatch.setattr(provider_module.httpx, "post", fake_post)
    provider = provider_module.OllamaProvider(
        base_url="http://127.0.0.1:11434/",
        model="small-local-model",
    )

    assert provider.generate("question") == "local answer"
    assert calls[0][0] == "http://127.0.0.1:11434/api/generate"
    assert calls[0][1]["timeout"] == 120
    assert calls[0][1]["json"]["stream"] is False


def test_openai_compatible_provider_uses_validated_httpx_endpoint(monkeypatch):
    import backend.ai.provider as provider_module

    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "cloud answer"}}]}

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setenv("YEMEN_AI_PROVIDER_TIMEOUT", "120")
    monkeypatch.setattr(provider_module.httpx, "post", fake_post)
    provider = provider_module.OpenAICompatibleProvider(
        base_url="https://api.example.test/v1/",
        api_key="test-key",
        model="test-model",
    )

    assert provider.generate("question") == "cloud answer"
    assert calls[0][0] == "https://api.example.test/v1/chat/completions"
    assert calls[0][1]["headers"]["Authorization"] == "Bearer test-key"
    assert calls[0][1]["timeout"] == 120


@pytest.mark.parametrize("status_code", [401, 403, 429])
def test_http_provider_does_not_retry_client_auth_or_quota_errors(monkeypatch, status_code):
    import httpx
    import backend.ai.provider as provider_module

    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        response = httpx.Response(
            status_code,
            request=httpx.Request("POST", url),
        )
        return response

    monkeypatch.setattr(provider_module.httpx, "post", fake_post)
    monkeypatch.setattr(provider_module.time, "sleep", lambda *_: None)

    with pytest.raises(httpx.HTTPStatusError):
        provider_module._httpx_post_with_retry(
            "https://provider.example.test/v1/chat/completions",
            json={"model": "test"},
            retries=2,
        )

    assert len(calls) == 1


def test_http_provider_retries_transient_timeout_then_succeeds(monkeypatch):
    import httpx
    import backend.ai.provider as provider_module

    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        if len(calls) < 3:
            raise httpx.TimeoutException("simulated timeout")
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "verified answer"}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(provider_module.httpx, "post", fake_post)
    monkeypatch.setattr(provider_module.time, "sleep", lambda *_: None)

    response = provider_module._httpx_post_with_retry(
        "https://provider.example.test/v1/chat/completions",
        json={"model": "test"},
        retries=2,
    )

    assert response.status_code == 200
    assert len(calls) == 3


def test_http_provider_retries_server_errors_but_not_beyond_limit(monkeypatch):
    import httpx
    import backend.ai.provider as provider_module

    calls = []

    def fake_post(url, **kwargs):
        calls.append(url)
        status = 503 if len(calls) == 1 else 200
        return httpx.Response(
            status,
            json={"choices": [{"message": {"content": "ok"}}]} if status == 200 else None,
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(provider_module.httpx, "post", fake_post)
    monkeypatch.setattr(provider_module.time, "sleep", lambda *_: None)

    response = provider_module._httpx_post_with_retry(
        "https://provider.example.test/v1/chat/completions",
        json={"model": "test"},
        retries=1,
    )

    assert response.status_code == 200
    assert len(calls) == 2


def test_hybrid_provider_fails_closed_when_cloud_and_local_models_are_unavailable():
    import pytest

    class BrokenLocal(_Local):
        def generate(self, prompt, system=""):
            self.calls += 1
            raise RuntimeError("local model unavailable")

    provider = HybridProvider(
        cloud_provider=_Cloud(RuntimeError("cloud model unavailable")),
        local_provider=BrokenLocal(),
    )

    with pytest.raises(RuntimeError, match="No AI provider is currently available"):
        provider.generate("question")

    assert provider.status()["last_fallback_reason"].endswith("+local_error")
    assert provider.status()["fallback_count"] >= 1
