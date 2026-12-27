import pytest

from backend.ai.factory import get_mode_provider
from backend.ai.provider import AgentProvider, StrictModelProvider


class FakeProvider:
    def __init__(self, name, response, fail=False):
        self.name = name
        self.response = response
        self.fail = fail
        self.calls = []

    def status(self):
        return {"provider": self.name, "configured": True, "api_key_configured": True}

    def generate(self, prompt, system=""):
        self.calls.append((prompt, system))
        if self.fail:
            raise RuntimeError(f"{self.name} unavailable")
        return self.response


@pytest.mark.parametrize(
    ("mode", "provider_name"),
    [
        ("fast", "openrouter-free"),
        ("balanced", "mistral"),
        ("deep", "gemini"),
    ],
)
def test_single_model_modes_select_exact_provider(monkeypatch, mode, provider_name):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("MISTRAL_API_KEY", "test-mistral-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")

    provider = get_mode_provider(mode)

    assert provider.name == provider_name
    assert isinstance(provider, StrictModelProvider)
    assert not isinstance(provider, AgentProvider)


def test_openrouter_mode_requires_its_own_key(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    provider = get_mode_provider("fast")

    assert provider.status()["configured"] is False
    with pytest.raises(RuntimeError, match="OpenRouter"):
        provider.generate("question")


def test_balanced_mode_stays_disabled_without_explicit_no_cost_entitlement(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-mistral-key")
    monkeypatch.delenv("MISTRAL_API_ENABLED", raising=False)
    provider = get_mode_provider("balanced")
    assert provider.name == "mistral"
    assert provider.status()["configured"] is False
    assert provider.status()["enabled"] is False
    with pytest.raises(RuntimeError, match="disabled"):
        provider.generate("question")


def test_balanced_mode_can_be_enabled_only_by_explicit_configuration(monkeypatch):
    monkeypatch.setenv("MISTRAL_API_KEY", "test-mistral-key")
    monkeypatch.setenv("MISTRAL_API_ENABLED", "true")
    provider = get_mode_provider("balanced")
    assert provider.status()["configured"] is True
    assert provider.status()["enabled"] is True
    assert provider.name == "mistral"


def test_deep_mode_uses_configured_gemini_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    provider = get_mode_provider("deep")
    assert provider.status()["configured"] is True
    assert provider.name == "gemini"


def test_agent_calls_all_three_models_and_returns_one_gemini_synthesis():
    openrouter = FakeProvider("openrouter-free", "OpenRouter assessment")
    mistral = FakeProvider("mistral", "Mistral assessment")
    gemini = FakeProvider("gemini", "Gemini final synthesis")
    agent = AgentProvider(openrouter, mistral, gemini)

    answer = agent.generate("question", system="system")

    assert answer == "Gemini final synthesis"
    assert len(openrouter.calls) == 1
    assert len(mistral.calls) == 1
    assert len(gemini.calls) == 2
    synthesis_prompt = gemini.calls[-1][0]
    assert "OpenRouter assessment" in synthesis_prompt
    assert "Mistral assessment" in synthesis_prompt


def test_agent_uses_successful_assessments_when_one_model_fails():
    openrouter = FakeProvider("openrouter-free", "OpenRouter assessment")
    mistral = FakeProvider("mistral", "Mistral assessment", fail=True)
    gemini = FakeProvider("gemini", "Gemini synthesis")
    agent = AgentProvider(openrouter, mistral, gemini)

    assert agent.generate("question") == "Gemini synthesis"
    assert agent.last_run_details["status"] == "partial"
    assert agent.last_run_details["successful_models"] == ["OpenRouter", "Gemini"]
    assert agent.last_run_details["failed_models"]["Mistral"] == "RuntimeError"
    assert len(openrouter.calls) == 1
    assert len(mistral.calls) == 1
    assert len(gemini.calls) == 2


def test_agent_fails_clearly_when_all_models_fail():
    providers = [
        FakeProvider("openrouter-free", "", fail=True),
        FakeProvider("mistral", "", fail=True),
        FakeProvider("gemini", "", fail=True),
    ]
    agent = AgentProvider(*providers)

    with pytest.raises(RuntimeError, match="all assigned models failed"):
        agent.generate("question")
    assert agent.last_run_details["status"] == "failed"
    assert len(agent.last_run_details["failed_models"]) == 3


def test_unknown_mode_is_rejected():
    with pytest.raises(ValueError, match="mode"):
        get_mode_provider("unknown")


def test_provider_status_does_not_expose_keys_or_internal_model_ids(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "private-model-id")
    status = get_mode_provider("fast").status()
    assert status["configured"] is True
    assert "secret-test-key" not in repr(status)
    assert "private-model-id" not in repr(status)


def test_chat_api_defaults_to_balanced_and_forwards_mode(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api import routes

    captured = {}
    def fake_respond(*args, **kwargs):
        captured.update(kwargs)
        return {"reply": "test answer", "status": "ok", "sources": []}

    monkeypatch.setattr(routes.ai_service, "respond", fake_respond)
    response = TestClient(app).post(
        "/api/chat", json={"message": "hello"},
        headers={"x-forwarded-for": "192.0.2.101"},
    )
    assert response.status_code == 200
    assert captured["ai_mode"] == "balanced"


def test_chat_api_rejects_unknown_mode_before_provider_invocation(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api import routes

    calls = []
    monkeypatch.setattr(routes.ai_service, "respond", lambda *args, **kwargs: calls.append(kwargs))
    response = TestClient(app).post(
        "/api/chat", json={"message": "hello", "ai_mode": "paid-fallback"},
        headers={"x-forwarded-for": "192.0.2.102"},
    )
    assert response.status_code == 422
    assert calls == []


def test_chat_api_returns_503_without_local_or_canned_fallback(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api import routes

    monkeypatch.setattr(routes.ai_service, "respond", lambda *args, **kwargs: {
        "reply": "", "status": "error",
        "error_message": "AI provider is unavailable",
    })
    response = TestClient(app).post(
        "/api/chat", json={"message": "hello", "ai_mode": "fast"},
        headers={"x-forwarded-for": "192.0.2.103"},
    )
    assert response.status_code == 503
    assert response.json()["detail"] == "AI provider is unavailable"


@pytest.mark.parametrize("mode", ["fast", "balanced", "deep"])
def test_single_model_modes_make_exactly_one_provider_request(monkeypatch, mode):
    import backend.ai.provider as provider_module

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("MISTRAL_API_KEY", "test-mistral-key")
    monkeypatch.setenv("MISTRAL_API_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "paid-model-must-be-ignored")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "https://paid-provider.example/v1")
    calls = []

    class Response:
        def raise_for_status(self):
            return None
        def json(self):
            return {"choices": [{"message": {"content": "model answer"}}]}

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return Response()

    monkeypatch.setattr(provider_module.httpx, "post", fake_post)
    provider = get_mode_provider(mode)
    assert provider.generate("question") == "model answer"
    assert len(calls) == 1
    assert calls[0][1]["headers"]["Authorization"].startswith("Bearer test-")
    expected_urls = {
        "fast": "https://openrouter.ai/api/v1/chat/completions",
        "balanced": "https://api.mistral.ai/v1/chat/completions",
        "deep": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    }
    assert calls[0][0] == expected_urls[mode]
    if mode == "fast":
        assert calls[0][1]["json"]["model"] == "openrouter/free"


def test_agent_starts_all_three_provider_calls_concurrently():
    import threading

    barrier = threading.Barrier(3, timeout=3)

    class ParallelFake(FakeProvider):
        def generate(self, prompt, system=""):
            first_call = not self.calls
            self.calls.append((prompt, system))
            if first_call:
                barrier.wait()
            return self.response

    openrouter = ParallelFake("openrouter-free", "A")
    mistral = ParallelFake("mistral", "B")
    gemini = ParallelFake("gemini", "C")
    agent = AgentProvider(openrouter, mistral, gemini)

    assert agent.generate("question") == "C"
    assert [len(item.calls) for item in (openrouter, mistral, gemini)] == [1, 1, 2]


def test_agent_mode_requires_all_three_provider_keys(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("MISTRAL_API_KEY", "test-mistral-key")
    monkeypatch.setenv("MISTRAL_API_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    agent = get_mode_provider("agent")
    assert agent.status()["configured"] is True


def test_mode_availability_endpoint_exposes_only_safe_mode_flags(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("MISTRAL_API_KEY", "test-mistral-key")
    monkeypatch.setenv("MISTRAL_API_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    response = TestClient(app).get("/api/ai/modes")
    assert response.status_code == 200
    modes = response.json()["modes"]
    assert set(modes) == {"fast", "balanced", "deep", "agent"}
    for state in modes.values():
        assert set(state) == {"enabled", "configured"}
    assert modes["fast"] == {"enabled": True, "configured": True}
    assert modes["balanced"] == {"enabled": True, "configured": True}
    assert modes["deep"] == {"enabled": True, "configured": True}
    assert modes["agent"] == {"enabled": True, "configured": True}
    assert "api_key" not in response.text.lower()
    assert "model" not in response.text.lower()


def test_authenticated_intelligence_chat_defaults_to_balanced_and_forwards_mode(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from backend.api import intelligence

    client = TestClient(app)
    login = client.post(
        "/api/auth/login", json={"username": "admin", "password": "YemenAI2026!"},
        headers={"x-forwarded-for": "192.0.2.151"},
    )
    assert login.status_code == 200
    captured = {}

    class FakeService:
        def chat(self, *args, **kwargs):
            captured.update(kwargs)
            return {"answer": "test answer", "status": "ok"}

    monkeypatch.setattr(intelligence, "_svc", lambda: FakeService())
    response = client.post(
        "/api/intelligence/chat", json={"message": "hello"},
        headers={"Authorization": "Bearer " + login.json()["access_token"]},
    )
    assert response.status_code == 200
    assert captured["ai_mode"] == "balanced"


@pytest.mark.parametrize(
    ("failed_names", "expected_synthesizer"),
    [
        ({"Mistral", "Gemini"}, "OpenRouter"),
        ({"OpenRouter", "Gemini"}, "Mistral"),
        ({"OpenRouter", "Mistral"}, "Gemini"),
    ],
)
def test_agent_succeeds_when_two_assigned_models_fail(failed_names, expected_synthesizer):
    providers = {
        "OpenRouter": FakeProvider("openrouter-free", "OpenRouter assessment", fail="OpenRouter" in failed_names),
        "Mistral": FakeProvider("mistral", "Mistral assessment", fail="Mistral" in failed_names),
        "Gemini": FakeProvider("gemini", "Gemini assessment", fail="Gemini" in failed_names),
    }
    agent = AgentProvider(providers["OpenRouter"], providers["Mistral"], providers["Gemini"])

    assert agent.generate("question") == f"{expected_synthesizer} assessment"
    assert agent.last_run_details["status"] == "partial"
    assert agent.last_run_details["successful_models"] == [expected_synthesizer]
    assert set(agent.last_run_details["failed_models"]) == failed_names
    assert agent.last_run_details["synthesis_provider"] == expected_synthesizer
    for name, provider in providers.items():
        expected_calls = 2 if name == expected_synthesizer else 1
        assert len(provider.calls) == expected_calls
