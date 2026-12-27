import pytest
from backend.ai.factory import get_mode_provider
from backend.ai.provider import AgentProvider, StrictModelProvider

class FakeProvider:
    def __init__(self, name, response, fail=False):
        self.name, self.response, self.fail, self.calls = name, response, fail, []
    def status(self):
        return {"provider": self.name, "configured": True, "api_key_configured": True}
    def generate(self, prompt, system=""):
        self.calls.append((prompt, system))
        if self.fail: raise RuntimeError(f"{self.name} unavailable")
        return self.response

@pytest.mark.parametrize(("mode", "name"), [("fast", "openrouter-free"), ("deep", "gemini")])
def test_modes_use_assigned_provider(monkeypatch, mode, name):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    provider = get_mode_provider(mode)
    assert provider.name == name and isinstance(provider, StrictModelProvider)
    assert not isinstance(provider, AgentProvider)

def test_balanced_mode_is_removed():
    with pytest.raises(ValueError, match="mode"): get_mode_provider("balanced")

def test_agent_runs_two_models_and_synthesizes_with_gemini():
    a, b = FakeProvider("openrouter-free", "A"), FakeProvider("gemini", "B")
    assert AgentProvider(a, b).generate("question") == "B"
    assert len(a.calls) == 1 and len(b.calls) == 2
    assert "A" in b.calls[-1][0]

def test_agent_uses_openrouter_if_gemini_fails():
    a, b = FakeProvider("openrouter-free", "A final"), FakeProvider("gemini", "B", True)
    agent = AgentProvider(a, b)
    assert agent.generate("question") == "A final"
    assert agent.last_run_details["status"] == "partial"
    assert agent.last_run_details["synthesis_provider"] == "OpenRouter"
    assert len(a.calls) == 2 and len(b.calls) == 1

def test_agent_fails_if_both_models_fail():
    agent = AgentProvider(FakeProvider("openrouter", "", True), FakeProvider("gemini", "", True))
    with pytest.raises(RuntimeError, match="all assigned models failed"): agent.generate("question")

def test_unknown_mode_is_rejected():
    with pytest.raises(ValueError, match="mode"): get_mode_provider("unknown")

def test_mode_api_returns_only_three_modes(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-openrouter-key")
    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini-key")
    response = TestClient(app).get("/api/ai/modes")
    assert response.status_code == 200
    assert set(response.json()["modes"]) == {"fast", "deep", "agent"}

def test_chat_api_defaults_to_fast_and_rejects_balanced(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.api import routes
    calls = []
    monkeypatch.setattr(routes.ai_service, "respond", lambda *a, **kw: (calls.append(kw) or {"reply": "ok", "status": "ok", "sources": []}))
    client = TestClient(app)
    ok = client.post("/api/chat", json={"message": "hello"}, headers={"x-forwarded-for": "192.0.2.101"})
    assert ok.status_code == 200 and calls[-1]["ai_mode"] == "fast"
    bad = client.post("/api/chat", json={"message": "hello", "ai_mode": "balanced"}, headers={"x-forwarded-for": "192.0.2.102"})
    assert bad.status_code == 422

def test_intelligence_chat_defaults_to_fast_and_rejects_balanced(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from backend.api import intelligence
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"username": "admin", "password": "YemenAI2026!"}, headers={"x-forwarded-for": "192.0.2.151"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    captured = {}
    class Service:
        def chat(self, *a, **kw):
            captured.update(kw)
            return {"answer": "ok", "status": "ok"}
    monkeypatch.setattr(intelligence, "_svc", lambda: Service())
    headers = {"Authorization": "Bearer " + token}
    ok = client.post("/api/intelligence/chat", json={"message": "hello"}, headers=headers)
    assert ok.status_code == 200 and captured["ai_mode"] == "fast"
    bad = client.post("/api/intelligence/chat", json={"message": "hello", "ai_mode": "balanced"}, headers=headers)
    assert bad.status_code == 422
