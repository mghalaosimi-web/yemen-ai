import concurrent.futures

import pytest

from backend.ai.factory import get_mode_provider
from backend.ai.provider import AgentProvider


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
    assert not isinstance(provider, AgentProvider)


def test_single_model_mode_requires_its_own_key(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)

    provider = get_mode_provider("balanced")

    assert provider.status()["configured"] is False
    with pytest.raises(RuntimeError, match="Mistral"):
        provider.generate("question")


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


def test_agent_fails_closed_when_any_required_model_is_unavailable():
    openrouter = FakeProvider("openrouter-free", "OpenRouter assessment")
    mistral = FakeProvider("mistral", "Mistral assessment", fail=True)
    gemini = FakeProvider("gemini", "Gemini synthesis")
    agent = AgentProvider(openrouter, mistral, gemini)

    with pytest.raises(RuntimeError, match="required model"):
        agent.generate("question")


def test_unknown_mode_is_rejected():
    with pytest.raises(ValueError, match="mode"):
        get_mode_provider("unknown")
